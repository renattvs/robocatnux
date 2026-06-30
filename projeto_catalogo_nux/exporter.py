# =============================================================================
# exporter.py — Geração dos Arquivos de Saída
# =============================================================================
# ESTE ARQUIVO GERA TODOS OS ARQUIVOS DE SAÍDA DO PROJETO:
# - CSV consolidado limpo
# - CSV de erros para revisão humana
# - CSVs divididos em lotes de 10.000 linhas
# - Base master em Parquet (para releitura rápida)
#
# ALTERE AQUI: para mudar o tamanho do lote, vá em config.py → TAMANHO_BLOCO_CSV
# ALTERE AQUI: para mudar o separador ou encoding, vá em config.py
# =============================================================================

import os
import csv
import pandas as pd
from config import (
    ARQUIVO_CSV_LIMPO,
    ARQUIVO_CSV_ERROS,
    ARQUIVO_PARQUET,
    PREFIXO_BLOCO_CSV,
    TAMANHO_BLOCO_CSV,
    CSV_ENCODING,
    CSV_SEPARADOR,
    PASTA_SAIDA,
)

# Cabeçalho completo das colunas de saída
CABECALHO_SAIDA = [
    "id_registro",
    "Marcas", "Organizacoes", "Paises", "Nivel1", "Nivel2_PT", "Nivel3_PT",
    "Nivel4_PT", "Nivel5_PT", "Nivel6_PT", "Nivel7_PT", "Instrucoes_PT",
    "Nivel2_ES", "Nivel3_ES", "Nivel4_ES", "Nivel5_ES", "Nivel6_ES",
    "Nivel7_ES", "Instrucoes_ES", "Nivel2_EN", "Nivel3_EN", "Nivel4_EN",
    "Nivel5_EN", "Nivel6_EN", "Nivel7_EN", "Instrucoes_EN", "Visivel_Usuarios",
    "Peso", "Grupo", "Grupo_MI",
    "origem_arquivo",
    "subpasta_origem",
    "nome_aba",
    "linha_origem",
    "status_processamento",
    "detalhe_erro",
    "data_processamento",
    "hora_processamento",
]

CABECALHO_ERROS = CABECALHO_SAIDA  # mesmo cabeçalho, filtrado por status = Falha


def inicializar_csvs() -> None:
    """
    Cria os arquivos CSV de saída com cabeçalho.
    Chamado no início de cada execução (não de retomada).
    """
    os.makedirs(PASTA_SAIDA, exist_ok=True)

    # CSV limpo
    if not os.path.exists(ARQUIVO_CSV_LIMPO):
        _escrever_cabecalho(ARQUIVO_CSV_LIMPO, CABECALHO_SAIDA)

    # CSV de erros
    if not os.path.exists(ARQUIVO_CSV_ERROS):
        _escrever_cabecalho(ARQUIVO_CSV_ERROS, CABECALHO_ERROS)


def _escrever_cabecalho(caminho: str, cabecalho: list) -> None:
    with open(caminho, "w", newline="", encoding=CSV_ENCODING) as f:
        writer = csv.writer(f, delimiter=CSV_SEPARADOR)
        writer.writerow(cabecalho)


def gravar_registros_csv(registros_limpos: list, registros_erros: list) -> None:
    """
    Grava um lote de registros nos CSVs de saída correspondentes.
    Usa modo 'append' para não sobrescrever o que já foi gravado.

    Parâmetros:
        registros_limpos: linhas com status Correto ou Ajustar
        registros_erros:  linhas com status Falha
    """
    if registros_limpos:
        with open(ARQUIVO_CSV_LIMPO, "a", newline="", encoding=CSV_ENCODING) as f:
            writer = csv.DictWriter(f, fieldnames=CABECALHO_SAIDA, delimiter=CSV_SEPARADOR)
            writer.writerows(registros_limpos)

    # ESTE BLOCO GERA O CSV DE ERROS PARA REVISÃO HUMANA
    # Todas as linhas com Status = "Falha" vão para catalogo_erros_revisao.csv
    if registros_erros:
        with open(ARQUIVO_CSV_ERROS, "a", newline="", encoding=CSV_ENCODING) as f:
            writer = csv.DictWriter(f, fieldnames=CABECALHO_ERROS, delimiter=CSV_SEPARADOR)
            writer.writerows(registros_erros)


def exportar_blocos_10k() -> int:
    """
    Lê o CSV consolidado limpo e o divide em arquivos de TAMANHO_BLOCO_CSV linhas.
    Retorna a quantidade de blocos gerados.

    Chamado ao final do processamento completo.
    """
    if not os.path.exists(ARQUIVO_CSV_LIMPO):
        print("⚠️  CSV limpo não encontrado para dividir em blocos.")
        return 0

    print(f"\n📦 Dividindo CSV limpo em blocos de {TAMANHO_BLOCO_CSV} linhas...")

    df = pd.read_csv(ARQUIVO_CSV_LIMPO, sep=CSV_SEPARADOR, encoding=CSV_ENCODING, dtype=str)
    total_linhas = len(df)
    num_blocos = 0

    for i, inicio in enumerate(range(0, total_linhas, TAMANHO_BLOCO_CSV)):
        fim = inicio + TAMANHO_BLOCO_CSV
        bloco = df.iloc[inicio:fim]
        if not bloco.empty:
            nome_bloco = f"{PREFIXO_BLOCO_CSV}{i + 1}.csv"
            bloco.to_csv(nome_bloco, index=False, sep=CSV_SEPARADOR, encoding=CSV_ENCODING)
            num_blocos += 1
            print(f"   ✅ Bloco {i + 1}: {len(bloco)} linhas → {os.path.basename(nome_bloco)}")

    print(f"📦 {num_blocos} blocos gerados com sucesso.")
    return num_blocos


def exportar_parquet() -> None:
    """
    Gera a base master em formato Parquet para releitura rápida.
    Você pode recarregar esta base sem precisar reler as 800 planilhas.

    Para recarregar no VS Code:
        import pandas as pd
        df = pd.read_parquet(r"C:\\...\\saida\\base_master_tratada.parquet")
        print(df.head(100))
    """
    if not os.path.exists(ARQUIVO_CSV_LIMPO):
        print("⚠️  CSV limpo não encontrado para gerar Parquet.")
        return

    print("\n💾 Gerando base master em Parquet...")
    df = pd.read_csv(ARQUIVO_CSV_LIMPO, sep=CSV_SEPARADOR, encoding=CSV_ENCODING, dtype=str)
    df.to_parquet(ARQUIVO_PARQUET, index=False)
    print(f"✅ Parquet gerado: {ARQUIVO_PARQUET}")
    print(f"   Total de registros: {len(df):,}")
