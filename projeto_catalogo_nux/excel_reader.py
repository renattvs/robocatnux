# =============================================================================
# excel_reader.py — Leitura das Planilhas Excel
# =============================================================================
# ESTE ARQUIVO É RESPONSÁVEL POR:
# - Localizar todos os arquivos .xlsx e .xlsm nas subpastas
# - Abrir cada workbook com openpyxl
# - Identificar e validar a aba correta
# - Determinar a última linha válida pela coluna R
# - Ler o intervalo R:AT linha a linha
#
# ALTERE AQUI: para mudar a aba processada, vá em config.py → ABA_PROCESSADA
# ALTERE AQUI: para mudar o intervalo de colunas, vá em config.py
# =============================================================================

import os
import re
import unicodedata
from pathlib import Path
from typing import Generator
import openpyxl
from config import (
    PASTA_RAIZ,
    ABA_PROCESSADA,
    ABAS_IGNORADAS,
    LINHA_INICIO_LEITURA,
    COLUNA_R_INDEX,
    COLUNA_AT_INDEX,
)


def localizar_arquivos_excel() -> list[dict]:
    """
    Percorre a pasta raiz e todas as subpastas recursivamente,
    retornando uma lista de dicionários com caminho, nome e subpasta
    de cada arquivo .xlsx ou .xlsm encontrado.
    """
    arquivos = []
    pasta = Path(PASTA_RAIZ)

    if not pasta.exists():
        print(f"❌ A pasta raiz não existe: {PASTA_RAIZ}")
        print("   Crie a pasta e coloque as planilhas dentro.")
        return []

    # Busca recursiva por .xlsx e .xlsm
    for extensao in ("*.xlsx", "*.xlsm"):
        for caminho in pasta.rglob(extensao):
            # Ignora arquivos temporários do Excel (começam com ~$)
            if caminho.name.startswith("~$"):
                continue
            subpasta = str(caminho.parent.relative_to(pasta))
            arquivos.append({
                "caminho":   str(caminho),
                "nome":      caminho.name,
                "subpasta":  subpasta if subpasta != "." else "raiz",
            })

    arquivos.sort(key=lambda x: x["caminho"])
    return arquivos


def abrir_workbook(caminho_arquivo: str):
    """
    Abre um arquivo Excel com openpyxl em modo read-only para economizar memória.
    Retorna o workbook ou None em caso de erro.
    """
    try:
        wb = openpyxl.load_workbook(caminho_arquivo, read_only=True, data_only=True)
        return wb
    except Exception as e:
        return None, str(e)


def _normalizar_nome_aba(nome: str) -> str:
    """Normaliza nomes de abas para comparação tolerante a acentos, pontuação e espaços."""
    if not nome:
        return ""
    nome = unicodedata.normalize("NFKD", str(nome))
    nome = nome.encode("ascii", "ignore").decode("ascii")
    nome = nome.lower()
    return re.sub(r"[^a-z0-9]+", "", nome)


def obter_aba_catalogo_use_aqui(workbook):
    """
    Verifica se a aba configurada existe no workbook.
    Retorna a worksheet ou None se não encontrada.
    """
    nomes_abas = workbook.sheetnames
    alvo = _normalizar_nome_aba(ABA_PROCESSADA)

    for nome in nomes_abas:
        if _normalizar_nome_aba(nome) == alvo:
            return workbook[nome]

    return None


def obter_ultima_linha_valida_coluna_r(worksheet) -> int:
    """
    Determina a última linha preenchida com base na COLUNA R.
    Percorre de baixo para cima até encontrar um valor não-vazio.

    A coluna R é a referência oficial de encerramento do processamento:
    mesmo que outras colunas tenham conteúdo abaixo, paramos aqui.
    """
    ultima_linha = 0

    # openpyxl em modo read_only não tem max_row confiável,
    # então iteramos as células da coluna R
    for row in worksheet.iter_rows(
        min_row=LINHA_INICIO_LEITURA,
        min_col=COLUNA_R_INDEX,
        max_col=COLUNA_R_INDEX,
    ):
        celula = row[0]
        valor = celula.value
        if valor is not None and str(valor).strip() != "":
            ultima_linha = celula.row

    return ultima_linha


def ler_dados_intervalo_r_at(worksheet, ultima_linha: int) -> Generator:
    """
    Gera (linha_numero, lista_de_valores) para cada linha do intervalo R:AT,
    da linha 3 até a última linha válida identificada pela coluna R.

    Também lê a linha inteira (colunas A em diante) para permitir validações
    de colunas que estão fora do recorte R:AT (como País e AC).
    """
    for row in worksheet.iter_rows(
        min_row=LINHA_INICIO_LEITURA,
        max_row=ultima_linha,
    ):
        # Converte todas as células da linha inteira para lista de valores
        valores_linha_completa = [
            (cel.value if cel.value is not None else "") for cel in row
        ]

        # Extrai somente o recorte R:AT (índice 0-based: R=17, AT=45)
        # openpyxl usa índice 1-based internamente, mas iter_rows já retorna
        # na ordem correta; ajustamos para pegar R até AT (17 a 45)
        r_idx  = COLUNA_R_INDEX - 1   # 17 (0-based)
        at_idx = COLUNA_AT_INDEX       # 46 (exclusive slice)

        recorte_r_at = valores_linha_completa[r_idx:at_idx]

        numero_linha = row[0].row

        yield numero_linha, recorte_r_at, valores_linha_completa


def linha_totalmente_vazia(valores: list) -> bool:
    """
    Retorna True se todos os valores da linha estiverem vazios.
    Linhas totalmente vazias são ignoradas silenciosamente.
    """
    return all(
        v is None or str(v).strip() == ""
        for v in valores
    )
