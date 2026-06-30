# =============================================================================
# checkpoint.py — Controle de Progresso e Retomada do Processamento
# =============================================================================
# ESTE ARQUIVO CONTROLA A RETOMADA DO PROCESSAMENTO.
# Ele salva e carrega o estado atual em um arquivo JSON.
# Se o script for interrompido, na próxima execução ele retoma deste ponto.
#
# ALTERE AQUI: para reiniciar do zero, chame limpar_checkpoint()
# ou defina FORCAR_REPROCESSAMENTO_TOTAL = True no config.py
# =============================================================================

import json
import os
from datetime import datetime
from config import ARQUIVO_CHECKPOINT


def criar_checkpoint_inicial(total_arquivos: int, lista_arquivos: list) -> dict:
    """
    Cria um checkpoint novo do zero.
    Chamado apenas quando não existe checkpoint anterior ou quando
    FORCAR_REPROCESSAMENTO_TOTAL = True.
    """
    checkpoint = {
        "execucao_id":           f"exec_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        "arquivo_atual":         "",
        "indice_arquivo_atual":  0,
        "total_arquivos":        total_arquivos,
        "lista_arquivos":        lista_arquivos,
        "arquivos_concluidos":   [],
        "subpasta_atual":        "",
        "aba_atual":             "",
        "linha_atual":           0,
        "ultima_linha_valida":   0,
        "ultimo_id_processado":  0,
        "arquivos_pendentes":    total_arquivos,
        "status_execucao":       "em_andamento",
        "mensagem_status":       "Iniciado",
        "data_hora_checkpoint":  datetime.now().isoformat(),
    }
    salvar_checkpoint(checkpoint)
    print(f"✅ Checkpoint criado: {checkpoint['execucao_id']}")
    return checkpoint


def carregar_checkpoint() -> dict | None:
    """
    Tenta carregar o checkpoint salvo em disco.
    Retorna o dicionário com o estado ou None se não existir.

    ESTE BLOCO CONTROLA A RETOMADA DO PROCESSAMENTO:
    Se retornar um dict, o main.py vai retomar de onde parou.
    Se retornar None, o main.py vai começar do zero.
    """
    if not os.path.exists(ARQUIVO_CHECKPOINT):
        return None
    try:
        with open(ARQUIVO_CHECKPOINT, "r", encoding="utf-8") as f:
            cp = json.load(f)
        print(f"📂 Checkpoint encontrado: {cp.get('execucao_id', 'desconhecido')}")
        print(f"   Status: {cp.get('status_execucao')} | "
              f"Arquivos concluídos: {len(cp.get('arquivos_concluidos', []))} / {cp.get('total_arquivos', '?')}")
        return cp
    except (json.JSONDecodeError, KeyError) as e:
        print(f"⚠️  Checkpoint corrompido ou inválido ({e}). Será ignorado.")
        return None


def salvar_checkpoint(checkpoint: dict) -> None:
    """
    Grava o estado atual do checkpoint no arquivo JSON.

    ESTE BLOCO SALVA O PROGRESSO ANTES DE ENCERRAR OU A CADA X LINHAS.
    """
    checkpoint["data_hora_checkpoint"] = datetime.now().isoformat()
    os.makedirs(os.path.dirname(ARQUIVO_CHECKPOINT), exist_ok=True)
    with open(ARQUIVO_CHECKPOINT, "w", encoding="utf-8") as f:
        json.dump(checkpoint, f, ensure_ascii=False, indent=2)


def atualizar_checkpoint_progresso(
    checkpoint: dict,
    arquivo_atual: str,
    indice_arquivo: int,
    subpasta: str,
    aba: str,
    linha_atual: int,
    ultima_linha_valida: int,
    ultimo_id: int,
) -> dict:
    """
    Atualiza os campos de progresso durante a execução.
    Chamado a cada N linhas e a cada troca de planilha.
    """
    checkpoint["arquivo_atual"]        = arquivo_atual
    checkpoint["indice_arquivo_atual"] = indice_arquivo
    checkpoint["subpasta_atual"]       = subpasta
    checkpoint["aba_atual"]            = aba
    checkpoint["linha_atual"]          = linha_atual
    checkpoint["ultima_linha_valida"]  = ultima_linha_valida
    checkpoint["ultimo_id_processado"] = ultimo_id
    checkpoint["arquivos_pendentes"]   = (
        checkpoint["total_arquivos"] - len(checkpoint["arquivos_concluidos"])
    )
    checkpoint["status_execucao"]      = "em_andamento"
    salvar_checkpoint(checkpoint)
    return checkpoint


def marcar_arquivo_concluido(checkpoint: dict, nome_arquivo: str) -> dict:
    """
    Registra que um arquivo foi processado com sucesso.

    ESTE BLOCO DEFINE COMO PULAR ARQUIVOS JÁ PROCESSADOS:
    O script verifica esta lista no início para saber por onde continuar.
    """
    if nome_arquivo not in checkpoint["arquivos_concluidos"]:
        checkpoint["arquivos_concluidos"].append(nome_arquivo)
    checkpoint["arquivos_pendentes"] = (
        checkpoint["total_arquivos"] - len(checkpoint["arquivos_concluidos"])
    )
    salvar_checkpoint(checkpoint)
    return checkpoint


def marcar_checkpoint_como_pausado(checkpoint: dict, motivo: str = "Pausado pelo usuário") -> dict:
    """Marca a execução como pausada (via endpoint /pausar ou interrupção manual)."""
    checkpoint["status_execucao"] = "pausado"
    checkpoint["mensagem_status"] = motivo
    salvar_checkpoint(checkpoint)
    print(f"⏸️  Execução pausada: {motivo}")
    return checkpoint


def marcar_checkpoint_como_concluido(checkpoint: dict) -> dict:
    """Marca a execução como concluída com sucesso."""
    checkpoint["status_execucao"] = "concluido"
    checkpoint["mensagem_status"] = "Todos os arquivos foram processados com sucesso."
    salvar_checkpoint(checkpoint)
    print("🏁 Execução marcada como concluída.")
    return checkpoint


def limpar_checkpoint() -> None:
    """
    Apaga o arquivo de checkpoint para forçar uma nova execução do zero.

    ALTERE AQUI: se quiser reiniciar do zero manualmente, chame esta função
    ou delete o arquivo checkpoint.json da pasta 'saida'.
    """
    if os.path.exists(ARQUIVO_CHECKPOINT):
        os.remove(ARQUIVO_CHECKPOINT)
        print("🗑️  Checkpoint apagado. O próximo processamento começará do zero.")
    else:
        print("ℹ️  Nenhum checkpoint encontrado para apagar.")


def arquivo_ja_processado(checkpoint: dict, nome_arquivo: str) -> bool:
    """
    Verifica se um arquivo já foi processado e está na lista de concluídos.

    ESTE BLOCO DEFINE COMO PULAR ARQUIVOS JÁ PROCESSADOS:
    SE VOCÊ JÁ PROCESSOU 25 PLANILHAS E QUER CONTINUAR DA 26,
    este método garante que as 25 primeiras sejam puladas automaticamente.
    """
    return nome_arquivo in checkpoint.get("arquivos_concluidos", [])
