# =============================================================================
# main.py — Orquestrador Central do Projeto Catálogo NUX
# =============================================================================
# ESTE É O ARQUIVO PRINCIPAL. EXECUTE COM:
#   python main.py
#
# O que este arquivo faz:
# 1. Verifica e carrega o checkpoint (retomada automática)
# 2. Localiza todas as planilhas Excel nas subpastas
# 3. Para cada planilha: lê, transforma, valida e grava os dados
# 4. Salva checkpoint a cada N linhas e a cada troca de arquivo
# 5. Ao final: gera Parquet, divide em CSVs de 10k e executa CHECKPOINT DuckDB
#
# PARA REINICIAR DO ZERO: defina FORCAR_REPROCESSAMENTO_TOTAL = True em config.py
# PARA PAUSAR: use o endpoint POST http://localhost:8000/pausar
# PARA MONITORAR: GET http://localhost:8000/status
# =============================================================================

import os
import sys
from datetime import datetime

# Importa todos os módulos do projeto
from config import (
    PASTA_RAIZ,
    PASTA_SAIDA,
    ABA_PROCESSADA,
    FORCAR_REPROCESSAMENTO_TOTAL,
    FREQUENCIA_CHECKPOINT_LINHAS,
    ARQUIVO_INICIAL_MANUAL,
    LINHA_INICIAL_MANUAL,
    ARQUIVO_DUCKDB,
    ARQUIVO_CSV_LIMPO,
    ARQUIVO_CSV_ERROS,
    ARQUIVO_PARQUET,
    ARQUIVO_LOG_CSV,
)
from checkpoint import (
    criar_checkpoint_inicial,
    carregar_checkpoint,
    atualizar_checkpoint_progresso,
    marcar_arquivo_concluido,
    marcar_checkpoint_como_concluido,
    marcar_checkpoint_como_pausado,
    limpar_checkpoint,
    arquivo_ja_processado,
)
from excel_reader import (
    localizar_arquivos_excel,
    abrir_workbook,
    obter_aba_catalogo_use_aqui,
    obter_ultima_linha_valida_coluna_r,
    ler_dados_intervalo_r_at,
    linha_totalmente_vazia,
)
from transformer import (
    aplicar_regras_de_transformacao,
    classificar_status_linha,
)
from database import (
    obter_conexao,
    criar_tabelas_duckdb,
    inserir_registros_duckdb,
    inserir_log_arquivo,
    executar_checkpoint_duckdb,
    fechar_conexao,
)
from logger_execucao import inicializar_log, registrar_log_arquivo
from exporter import (
    inicializar_csvs,
    gravar_registros_csv,
    exportar_blocos_10k,
    exportar_parquet,
)


# =============================================================================
# FUNÇÃO PRINCIPAL DE PROCESSAMENTO DE UM ARQUIVO
# =============================================================================

def processar_arquivo(
    info_arquivo: dict,
    checkpoint: dict,
    conn,
    id_global: int,
    linha_inicio_manual: int | None = None,
) -> tuple[int, int, int, int]:
    """
    Processa uma planilha completa: lê, transforma, valida e grava.

    Retorna:
        (id_global_atualizado, linhas_processadas, celulas_ajustadas, linhas_com_falha)
    """
    caminho    = info_arquivo["caminho"]
    nome       = info_arquivo["nome"]
    subpasta   = info_arquivo["subpasta"]
    indice     = info_arquivo.get("indice", 0)
    total      = info_arquivo.get("total", 0)

    print(f"\n{'='*60}")
    print(f"[{indice}/{total}] 📄 {nome}")
    print(f"    Subpasta: {subpasta}")

    linhas_processadas = 0
    celulas_ajustadas  = 0
    linhas_com_falha   = 0

    # --- Abre o workbook ---
    resultado = abrir_workbook(caminho)
    if isinstance(resultado, tuple):  # retornou (None, mensagem_erro)
        _, erro = resultado
        print(f"    ❌ Erro ao abrir: {erro}")
        registrar_log_arquivo(nome, subpasta, "Corrompido")
        return id_global, 0, 0, 0

    wb = resultado

    # --- Obtém a aba correta ---
    ws = obter_aba_catalogo_use_aqui(wb)
    if ws is None:
        print(f"    ⚠️  Aba '{ABA_PROCESSADA}' não encontrada. Pulando.")
        registrar_log_arquivo(nome, subpasta, "Aba não encontrada")
        wb.close()
        return id_global, 0, 0, 0

    # --- Determina a última linha válida pela coluna R ---
    ultima_linha = obter_ultima_linha_valida_coluna_r(ws)
    if ultima_linha == 0:
        print(f"    ⚠️  Planilha vazia (nenhuma linha preenchida na coluna R).")
        registrar_log_arquivo(nome, subpasta, "Vazio")
        wb.close()
        return id_global, 0, 0, 0

    print(f"    Última linha válida (col R): {ultima_linha}")

    # Atualiza checkpoint no início do arquivo
    atualizar_checkpoint_progresso(
        checkpoint, nome, indice, subpasta, ABA_PROCESSADA,
        linha_inicio_manual or 3, ultima_linha, id_global
    )

    # --- Lê e processa linha a linha ---
    lote_limpos = []
    lote_erros  = []
    lote_db     = []
    agora       = datetime.now()

    for num_linha, recorte_r_at, linha_completa in ler_dados_intervalo_r_at(ws, ultima_linha):

        # Pula linhas antes do ponto de retomada manual
        if linha_inicio_manual and num_linha < linha_inicio_manual:
            continue

        # Ignora linhas totalmente em branco
        if linha_totalmente_vazia(recorte_r_at):
            continue

        # --- Transforma os dados ---
        valores_limpos, ajustes, houve_ajuste = aplicar_regras_de_transformacao(recorte_r_at)

        # --- Classifica o status da linha ---
        status, detalhe_erro = classificar_status_linha(
            valores_limpos, ajustes, houve_ajuste
        )

        # --- Gera ID_Registro ---
        id_registro = f"{id_global:08d}"
        id_global += 1

        # Monta o dicionário do registro
        nomes_colunas = [
            "Marcas", "Organizacoes", "Paises", "Nivel1", "Nivel2_PT", "Nivel3_PT",
            "Nivel4_PT", "Nivel5_PT", "Nivel6_PT", "Nivel7_PT", "Instrucoes_PT",
            "Nivel2_ES", "Nivel3_ES", "Nivel4_ES", "Nivel5_ES", "Nivel6_ES",
            "Nivel7_ES", "Instrucoes_ES", "Nivel2_EN", "Nivel3_EN", "Nivel4_EN",
            "Nivel5_EN", "Nivel6_EN", "Nivel7_EN", "Instrucoes_EN", "Visivel_Usuarios",
            "Peso", "Grupo", "Grupo_MI",
        ]
        registro = {"id_registro": id_registro}
        for i, nome_col in enumerate(nomes_colunas):
            registro[nome_col] = valores_limpos[i] if i < len(valores_limpos) else ""

        registro.update({
            "origem_arquivo":       nome,
            "subpasta_origem":      subpasta,
            "nome_aba":             ABA_PROCESSADA,
            "linha_origem":         num_linha,
            "status_processamento": status,
            "detalhe_erro":         detalhe_erro,
            "data_processamento":   agora.strftime("%Y-%m-%d"),
            "hora_processamento":   agora.strftime("%H:%M:%S"),
        })

        # Separa em limpos vs erros para CSV
        if status == "Falha":
            lote_erros.append(registro)
            linhas_com_falha += 1
        else:
            lote_limpos.append(registro)
            if houve_ajuste:
                celulas_ajustadas += len(ajustes)

        lote_db.append(registro)
        linhas_processadas += 1

        # --- Progresso no terminal ---
        if linhas_processadas % 100 == 0:
            total_linhas_arq = ultima_linha - 2
            pct = round(num_linha / ultima_linha * 100, 1) if ultima_linha > 0 else 0
            print(f"    ↳ Linha {num_linha}/{ultima_linha} ({pct}%) | "
                  f"ID atual: {id_registro} | "
                  f"Falhas: {linhas_com_falha}")

        # --- Salva checkpoint e grava no banco a cada N linhas ---
        if linhas_processadas % FREQUENCIA_CHECKPOINT_LINHAS == 0:
            # Grava no DuckDB
            inserir_registros_duckdb(conn, lote_db)
            lote_db.clear()

            # Grava nos CSVs
            gravar_registros_csv(lote_limpos, lote_erros)
            lote_limpos.clear()
            lote_erros.clear()

            # Atualiza checkpoint
            atualizar_checkpoint_progresso(
                checkpoint, nome, indice, subpasta, ABA_PROCESSADA,
                num_linha, ultima_linha, id_global
            )

            # Verifica se deve pausar (sinalizado pela API)
            from api import deve_pausar
            if deve_pausar():
                marcar_checkpoint_como_pausado(checkpoint, "Pausa solicitada via API")
                wb.close()
                print("\n⏸️  Processamento pausado. Execute 'python main.py' para retomar.")
                sys.exit(0)

    # --- Grava o restante do lote ---
    if lote_db:
        inserir_registros_duckdb(conn, lote_db)
    if lote_limpos or lote_erros:
        gravar_registros_csv(lote_limpos, lote_erros)

    wb.close()

    status_arquivo = "Lido com sucesso" if linhas_com_falha < linhas_processadas else "Com erros"
    registrar_log_arquivo(nome, subpasta, status_arquivo, linhas_processadas, celulas_ajustadas, linhas_com_falha)
    inserir_log_arquivo(conn, nome, subpasta, status_arquivo, linhas_processadas, celulas_ajustadas, linhas_com_falha)

    print(f"    ✅ Concluído | Linhas: {linhas_processadas} | "
          f"Ajustadas: {celulas_ajustadas} | Falhas: {linhas_com_falha}")

    return id_global, linhas_processadas, celulas_ajustadas, linhas_com_falha


# =============================================================================
# FUNÇÃO MAIN — ORQUESTRADOR
# =============================================================================

def main():
    print("\n" + "="*60)
    print("🤖 ROBÔ DE VALIDAÇÃO DE CATÁLOGO NUX — Iniciando...")
    print("="*60)
    print(f"   Pasta raiz: {PASTA_RAIZ}")
    print(f"   Pasta saída: {PASTA_SAIDA}")

    os.makedirs(PASTA_SAIDA, exist_ok=True)

    # --- ESTE BLOCO CONTROLA A RETOMADA DO PROCESSAMENTO ---
    # Se FORCAR_REPROCESSAMENTO_TOTAL = True, apaga o checkpoint e começa do zero.
    # Se houver um checkpoint concluído de uma execução anterior, também iniciamos
    # um novo ciclo para garantir que os artefatos de saída sejam reconstruídos.
    checkpoint_existente = carregar_checkpoint()
    deve_reprocessar_do_zero = FORCAR_REPROCESSAMENTO_TOTAL

    if checkpoint_existente and checkpoint_existente.get("status_execucao") == "concluido":
        print("\n⚠️  Checkpoint anterior já concluído. Reprocessando do zero para atualizar os artefatos de saída...")
        deve_reprocessar_do_zero = True

    if deve_reprocessar_do_zero:
        limpar_checkpoint()
        for arq in [ARQUIVO_CSV_LIMPO, ARQUIVO_CSV_ERROS, ARQUIVO_PARQUET, ARQUIVO_LOG_CSV, ARQUIVO_DUCKDB]:
            if os.path.exists(arq):
                os.remove(arq)
        checkpoint_existente = None

    # --- Localiza todos os arquivos ---
    print("\n🔍 Localizando planilhas...")
    todos_arquivos = localizar_arquivos_excel()
    if not todos_arquivos:
        print("❌ Nenhuma planilha encontrada. Verifique PASTA_RAIZ em config.py")
        return

    total = len(todos_arquivos)
    print(f"   Encontradas: {total} planilhas")

    # --- Inicializa ou retoma checkpoint ---
    if checkpoint_existente:
        checkpoint = checkpoint_existente
        id_global = checkpoint.get("ultimo_id_processado", 1)
        print(f"\n▶️  Retomando processamento (ID atual: {id_global:08d})")
    else:
        lista_nomes = [a["nome"] for a in todos_arquivos]
        checkpoint = criar_checkpoint_inicial(total, lista_nomes)
        id_global = 1
        # Inicializa arquivos de saída
        inicializar_log()
        inicializar_csvs()

    # --- Conecta ao DuckDB ---
    print("\n🗄️  Conectando ao DuckDB...")
    conn = obter_conexao()
    criar_tabelas_duckdb(conn)

    # --- Loop principal de processamento ---
    total_geral_linhas   = 0
    total_geral_ajustes  = 0
    total_geral_falhas   = 0
    inicio_execucao      = datetime.now()

    for idx, info in enumerate(todos_arquivos, start=1):
        nome = info["nome"]

        # ESTE BLOCO DEFINE COMO PULAR ARQUIVOS JÁ PROCESSADOS
        if arquivo_ja_processado(checkpoint, nome):
            print(f"[{idx}/{total}] ⏭️  Pulando (já processado): {nome}")
            continue

        # SE VOCÊ DEFINIU UM ARQUIVO INICIAL MANUAL, pula os anteriores
        # ALTERE AQUI: defina ARQUIVO_INICIAL_MANUAL em config.py
        if ARQUIVO_INICIAL_MANUAL and nome != ARQUIVO_INICIAL_MANUAL:
            if not any(a["nome"] == ARQUIVO_INICIAL_MANUAL for a in todos_arquivos[:idx]):
                print(f"[{idx}/{total}] ⏭️  Aguardando arquivo inicial manual: {nome}")
                continue

        # Define linha de início (manual ou padrão)
        linha_inicio = None
        if (LINHA_INICIAL_MANUAL and
                nome == checkpoint.get("arquivo_atual") and
                checkpoint.get("status_execucao") in ("pausado", "em_andamento")):
            linha_inicio = checkpoint.get("linha_atual", None)

        info["indice"] = idx
        info["total"]  = total

        id_global, linhas, ajustes, falhas = processar_arquivo(
            info, checkpoint, conn, id_global, linha_inicio
        )

        total_geral_linhas  += linhas
        total_geral_ajustes += ajustes
        total_geral_falhas  += falhas

        # Marca arquivo como concluído no checkpoint
        marcar_arquivo_concluido(checkpoint, nome)

        # Progresso geral
        concluidos = len(checkpoint["arquivos_concluidos"])
        pct_geral  = round(concluidos / total * 100, 1)
        tempo_decorrido = datetime.now() - inicio_execucao
        print(f"\n📊 Progresso geral: {concluidos}/{total} ({pct_geral}%) | "
              f"Tempo: {str(tempo_decorrido).split('.')[0]}")

    # --- Finalização ---
    print("\n" + "="*60)
    print("🏁 PROCESSAMENTO CONCLUÍDO!")
    print("="*60)
    print(f"   Total de linhas processadas: {total_geral_linhas:,}")
    print(f"   Total de células ajustadas:  {total_geral_ajustes:,}")
    print(f"   Total de linhas com falha:   {total_geral_falhas:,}")

    # ESTE BLOCO EXECUTA O CHECKPOINT FINAL NO DUCKDB
    executar_checkpoint_duckdb(conn)
    fechar_conexao(conn)

    # Gera Parquet e divide em blocos de 10k
    exportar_parquet()
    exportar_blocos_10k()

    # Marca execução como concluída
    marcar_checkpoint_como_concluido(checkpoint)

    duracao = datetime.now() - inicio_execucao
    print(f"\n⏱️  Duração total: {str(duracao).split('.')[0]}")
    print(f"📁 Arquivos de saída em: {PASTA_SAIDA}")
    print("\nArquivos gerados:")
    for arq in [ARQUIVO_CSV_LIMPO, ARQUIVO_CSV_ERROS, ARQUIVO_PARQUET, ARQUIVO_LOG_CSV, ARQUIVO_DUCKDB]:
        if os.path.exists(arq):
            tamanho = os.path.getsize(arq) / 1024
            print(f"   ✅ {os.path.basename(arq)} ({tamanho:.1f} KB)")


if __name__ == "__main__":
    main()
