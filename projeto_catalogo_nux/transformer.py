# =============================================================================
# transformer.py — Regras de Limpeza, Padronização e Validação
# =============================================================================
# ESTE ARQUIVO CONTÉM TODAS AS REGRAS DE TRANSFORMAÇÃO DE DADOS.
# Para adicionar, remover ou ajustar uma regra, edite as funções abaixo.
#
# Regras implementadas:
#  1. TRIM (espaços à esq/dir e duplos)
#  2. Remoção de quebras de linha (Alt+Enter)
#  3. Remoção de caracteres invisíveis/fantasmas
#  4. Remoção de caracteres proibidos (#, $, %, *)
#  5. Title Case com conectores em minúsculo (configurável)
#  6. Siglas fixas sempre em maiúsculo (SAP, CRM, TOTVS, etc.)
#  7. TOTVS sempre em maiúsculo (regra de ouro)
#  8. Normalização de países (acento PT-BR, separação por vírgula)
#  9. Validação de limite de 71 caracteres
# 10. Validação de campos obrigatórios
# 11. Validação da coluna Visivel_Usuarios (Sim / Não)
# 12. Validação de dependência País → Grupo_MI
# =============================================================================

import re
from config import (
    CONECTORES_MINUSCULOS,
    CONECTORES_PT,
    SIGLAS_FIXAS,
    LIMITE_CARACTERES,
    MAPA_PAISES,
    COLUNAS_OBRIGATORIAS,
    COLUNA_VISIVEL_RELATIVA,
    COLUNA_PAIS_RELATIVA,
    COLUNA_GRUPO_MI_RELATIVA,
)


# =============================================================================
# FUNÇÕES DE LIMPEZA DE TEXTO
# =============================================================================

def limpar_espacos(valor: str) -> str:
    """
    Regra 1 e 2: Remove espaços à esquerda/direita, duplos espaços
    e quebras de linha dentro da célula (Alt+Enter).
    """
    # Remove quebras de linha (Alt+Enter no Excel = \n ou \r\n)
    valor = valor.replace("\n", " ").replace("\r", " ")
    # Colapsa múltiplos espaços em um único
    valor = re.sub(r"\s+", " ", valor)
    # Remove espaços nas bordas
    return valor.strip()


def remover_caracteres_fantasmas(valor: str) -> str:
    """
    Regra 3: Remove caracteres invisíveis e de controle que vêm
    de cópias de PDFs ou sistemas legados.
    Mantém: letras normais, acentos latinos (ÀÿÇç), pontuação e números.
    """
    # Mantém: espaço (0x20) a til (0x7E) + caracteres acentuados latinos (0xC0-0xFF)
    valor = re.sub(r"[^\x20-\x7E\xC0-\xFF]", "", valor)
    return valor


def remover_caracteres_proibidos(valor: str) -> tuple[str, list]:
    """
    Regra 4: Remove caracteres proibidos (#, $, %, *) e sinaliza
    se algum foi encontrado para o log de ajustes.
    Retorna (valor_limpo, lista_de_avisos).
    """
    avisos = []
    chars_proibidos = r"[#$%*]"
    if re.search(chars_proibidos, valor):
        avisos.append("Caractere especial inválido detectado e removido")
        valor = re.sub(chars_proibidos, "", valor)
    return valor.strip(), avisos


def aplicar_title_case(valor: str) -> str:
    """
    Regra 5: Aplica Title Case respeitando conectores e siglas fixas.
    - Cada palavra principal começa com maiúscula
    - Conectores (de, da, do, e, ou...) ficam em minúsculo SE configurado
    - Siglas fixas (TOTVS, SAP, CRM...) são preservadas em maiúsculo
    - Não aplica title case "puro" para evitar quebrar siglas no meio da palavra
    """
    if not valor:
        return valor

    palavras = valor.split(" ")
    resultado = []

    for i, palavra in enumerate(palavras):
        if not palavra:
            continue

        palavra_lower = palavra.lower()

        # Verifica se é uma sigla fixa conhecida
        palavra_upper = palavra.upper()
        if palavra_upper in SIGLAS_FIXAS:
            resultado.append(palavra_upper)
            continue

        # Verifica se é um conector (apenas se não for a primeira palavra)
        if CONECTORES_MINUSCULOS and i > 0 and palavra_lower in CONECTORES_PT:
            resultado.append(palavra_lower)
            continue

        # Aplica Title Case: primeira letra maiúscula, restante minúsculo
        # MAS só muda o primeiro caractere para evitar quebrar "S-1005" ou "TAFA278"
        # Lógica: se a palavra tem letras misturadas de forma incorreta, corrige
        if palavra.isupper() and len(palavra) > 3 and palavra_upper not in SIGLAS_FIXAS:
            # Ex: "FINANCEIRO" → "Financeiro"
            resultado.append(palavra.capitalize())
        elif not palavra[0].isupper():
            # Ex: "financeiro" → "Financeiro"
            resultado.append(palavra[0].upper() + palavra[1:])
        else:
            # Já começa com maiúscula — mantém como está para não quebrar nomes compostos
            resultado.append(palavra)

    return " ".join(resultado)


def forcar_siglas_maiusculas(valor: str) -> str:
    """
    Regra 6 e 7 (REGRA DE OURO DO TOTVS):
    Percorre o texto e força todas as siglas conhecidas para maiúsculo.
    TOTVS é sempre forçado independentemente do contexto.
    """
    for sigla in SIGLAS_FIXAS:
        # Substitui a sigla em qualquer formato (Totvs, totvs, TOTVS) pelo correto
        padrao = re.compile(r"\b" + re.escape(sigla) + r"\b", re.IGNORECASE)
        valor = padrao.sub(sigla, valor)
    return valor


def normalizar_paises(valor: str) -> tuple[str, list]:
    """
    Regra 8: Normaliza nomes de países conforme PT-BR.
    - Corrige acentuação (Colombia → Colômbia)
    - Substitui separação por "e" por vírgula+espaço
    - Se o catálogo for global, a célula deve ser deixada em branco (tratado pelo validador)
    """
    avisos = []

    if not valor.strip():
        return valor, avisos

    # Substitui " e " entre países por ", "
    valor_orig = valor
    valor = re.sub(r"\s+e\s+", ", ", valor, flags=re.IGNORECASE)
    if valor != valor_orig:
        avisos.append("Separação de países com 'e' substituída por vírgula")

    # Corrige cada país individualmente
    partes = [p.strip() for p in valor.split(",")]
    partes_corrigidas = []
    for parte in partes:
        chave = parte.lower().strip()
        if chave in MAPA_PAISES:
            parte_corrigida = MAPA_PAISES[chave]
            if parte_corrigida != parte:
                avisos.append(f"País corrigido: '{parte}' → '{parte_corrigida}'")
            partes_corrigidas.append(parte_corrigida)
        else:
            # Aplica Title Case mesmo para países desconhecidos
            partes_corrigidas.append(parte.title() if parte else parte)

    return ", ".join(partes_corrigidas), avisos


# =============================================================================
# FUNÇÃO PRINCIPAL DE TRANSFORMAÇÃO
# =============================================================================

def aplicar_regras_de_transformacao(valores_recorte: list) -> tuple[list, list, bool]:
    """
    Aplica todas as regras de limpeza e padronização no recorte R:AT.

    Parâmetros:
        valores_recorte: lista com os valores das colunas R até AT (29 posições)

    Retorna:
        (valores_limpos, lista_de_ajustes_aplicados, houve_ajuste)

    ALTERE AQUI: para adicionar ou remover uma regra de transformação,
    edite o bloco de processamento de cada célula abaixo.
    """
    valores_limpos = []
    ajustes_aplicados = []
    houve_ajuste = False

    for idx, valor_bruto in enumerate(valores_recorte):
        valor_str = str(valor_bruto) if valor_bruto is not None else ""
        valor_original = valor_str

        # --- REGRA ESPECIAL: Coluna Visivel_Usuarios (visibilidade) ---
        # A coluna Visivel_Usuarios (índice 25 no recorte) aceita apenas "Sim" ou "Não"
        # A validação crítica é feita em classificar_status_linha()
        # Aqui apenas normalizamos o espaçamento
        if idx == COLUNA_VISIVEL_RELATIVA:
            valor_str = valor_str.strip()
            if valor_str.lower() in ("sim", "sim "):
                valor_str = "Sim"
            elif valor_str.lower() in ("não", "nao", "não ", "nao "):
                valor_str = "Não"
            valores_limpos.append(valor_str)
            if valor_str != valor_original:
                ajustes_aplicados.append(f"Col Z normalizada: '{valor_original}' → '{valor_str}'")
                houve_ajuste = True
            continue

        # --- PIPELINE DE LIMPEZA PARA COLUNAS TEXTUAIS ---

        if not valor_str.strip():
            valores_limpos.append("")
            continue

        # 1. Remove caracteres fantasmas/invisíveis
        valor_str = remover_caracteres_fantasmas(valor_str)

        # 2. Limpa espaços e quebras de linha
        valor_str = limpar_espacos(valor_str)

        # 3. Remove caracteres proibidos
        valor_str, av_chars = remover_caracteres_proibidos(valor_str)
        ajustes_aplicados.extend(av_chars)

        # 4. Aplica Title Case
        valor_str = aplicar_title_case(valor_str)

        # 5. Força siglas fixas (inclui TOTVS — REGRA DE OURO)
        valor_str = forcar_siglas_maiusculas(valor_str)

        # 6. Limpeza final de espaços após transformações
        valor_str = limpar_espacos(valor_str)

        if valor_str != valor_original and valor_original.strip():
            ajustes_aplicados.append(f"Col {idx}: '{valor_original}' → '{valor_str}'")
            houve_ajuste = True

        valores_limpos.append(valor_str)

    return valores_limpos, ajustes_aplicados, houve_ajuste


# =============================================================================
# FUNÇÃO PRINCIPAL DE VALIDAÇÃO
# =============================================================================

def classificar_status_linha(
    valores_recorte: list,
    ajustes_aplicados: list,
    houve_ajuste: bool,
) -> tuple[str, str]:
    """
    Classifica cada linha em:
    - "Correto": sem inconsistências e sem ajustes
    - "Ajustar": ajustes automáticos foram aplicados (mas sem erro crítico)
    - "Falha":   erro crítico — campo obrigatório vazio, >71 chars, coluna Visivel_Usuarios inválida, etc.

    Retorna:
        (status, detalhe_erro)
    """
    erros_criticos = []
    avisos = list(ajustes_aplicados)  # cópia dos ajustes já aplicados

    # --- VALIDAÇÃO 1: Campos Obrigatórios no recorte R:AT ---
    for idx_relativo, nome_coluna in COLUNAS_OBRIGATORIAS.items():
        if idx_relativo < len(valores_recorte):
            val = str(valores_recorte[idx_relativo]).strip()
            if not val:
                erros_criticos.append(f"Campo obrigatório vazio: coluna {nome_coluna}")

    # --- VALIDAÇÃO 2: Limite de 71 caracteres ---
    for idx, val in enumerate(valores_recorte):
        val_str = str(val).strip()
        if len(val_str) > LIMITE_CARACTERES:
            erros_criticos.append(
                f"Texto acima de {LIMITE_CARACTERES} caracteres na posição {idx} "
                f"(total: {len(val_str)} chars)"
            )

    # --- VALIDAÇÃO 3: Coluna Visivel_Usuarios — somente "Sim" ou "Não" ---
    if COLUNA_VISIVEL_RELATIVA < len(valores_recorte):
        val_visivel = str(valores_recorte[COLUNA_VISIVEL_RELATIVA]).strip()
        if val_visivel and val_visivel not in ("Sim", "Não"):
            erros_criticos.append(
                f"Coluna Visivel_Usuarios inválida: '{val_visivel}'. Deve ser 'Sim' ou 'Não'"
            )

    # --- VALIDAÇÃO 4: Dependência País → Grupo_MI ---
    if COLUNA_PAIS_RELATIVA < len(valores_recorte) and COLUNA_GRUPO_MI_RELATIVA < len(valores_recorte):
        val_pais = str(valores_recorte[COLUNA_PAIS_RELATIVA]).strip()
        val_grupo_mi = str(valores_recorte[COLUNA_GRUPO_MI_RELATIVA]).strip()

        if val_pais and val_pais.lower() != "brasil":
            if not val_grupo_mi:
                erros_criticos.append(
                    f"País estrangeiro '{val_pais}' exige campo Grupo_MI preenchido"
                )

    # --- CLASSIFICAÇÃO FINAL ---
    if erros_criticos:
        detalhe = " | ".join(erros_criticos)
        return "Falha", detalhe

    if houve_ajuste or avisos:
        detalhe = " | ".join(avisos) if avisos else "Ajustes automáticos aplicados"
        return "Ajustar", detalhe

    return "Correto", ""
