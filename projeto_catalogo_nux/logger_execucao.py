# =============================================================================
# logger_execucao.py — Registro de Log de Execução por Arquivo
# =============================================================================
# ESTE ARQUIVO GRAVA O LOG DE EXECUÇÃO EM CSV.
# Cada arquivo processado gera uma linha no log_execucao.csv.
# Você pode abrir este arquivo no Excel para ver o status de cada planilha.
# =============================================================================

import csv
import os
from datetime import datetime
from config import ARQUIVO_LOG_CSV, CSV_ENCODING, CSV_SEPARADOR

# Cabeçalho do arquivo de log
CABECALHO_LOG = [
    "nome_arquivo",
    "subpasta_origem",
    "status_arquivo",
    "linhas_processadas",
    "celulas_ajustadas",
    "linhas_com_falha",
    "data_processamento",
    "hora_processamento",
]


def inicializar_log() -> None:
    """
    Cria o arquivo de log com cabeçalho se ainda não existir.
    Se já existir, não sobrescreve (mantém o histórico).
    """
    os.makedirs(os.path.dirname(ARQUIVO_LOG_CSV), exist_ok=True)
    if not os.path.exists(ARQUIVO_LOG_CSV):
        with open(ARQUIVO_LOG_CSV, "w", newline="", encoding=CSV_ENCODING) as f:
            writer = csv.writer(f, delimiter=CSV_SEPARADOR)
            writer.writerow(CABECALHO_LOG)


def registrar_log_arquivo(
    nome_arquivo: str,
    subpasta: str,
    status: str,
    linhas_processadas: int = 0,
    celulas_ajustadas: int = 0,
    linhas_com_falha: int = 0,
) -> None:
    """
    Adiciona uma linha ao log de execução para o arquivo processado.

    Status possíveis:
    - "Lido com sucesso"
    - "Erro de formato"
    - "Corrompido"
    - "Vazio"
    - "Aba não encontrada"
    """
    agora = datetime.now()
    with open(ARQUIVO_LOG_CSV, "a", newline="", encoding=CSV_ENCODING) as f:
        writer = csv.writer(f, delimiter=CSV_SEPARADOR)
        writer.writerow([
            nome_arquivo,
            subpasta,
            status,
            linhas_processadas,
            celulas_ajustadas,
            linhas_com_falha,
            agora.strftime("%Y-%m-%d"),
            agora.strftime("%H:%M:%S"),
        ])
