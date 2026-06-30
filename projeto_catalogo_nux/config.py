# =============================================================================
# config.py — Configurações Centrais do Projeto Catálogo NUX
# =============================================================================
# ESTE ARQUIVO É O PAINEL DE CONTROLE DO PROJETO.
# Todas as configurações que você precisará alterar estão aqui.
# Nunca altere os outros arquivos para mudar um caminho ou nome —
# faça sempre neste arquivo.
# =============================================================================

import os

# -----------------------------------------------------------------------------
# CAMINHOS DE PASTAS
# -----------------------------------------------------------------------------

# ALTERE AQUI: caminho da pasta raiz com as subpastas das planilhas
# Exemplo: r"C:\Users\SeuNome\Desktop\planilhas_brutas"
PASTA_RAIZ = r"C:\Users\renato.ottengy\Desktop\projeto_catalogo_nux\sanitizados\teste"

# ALTERE AQUI: pasta onde todos os arquivos de saída serão gravados
PASTA_SAIDA = r"C:\Users\renato.ottengy\Desktop\projeto_catalogo_nux\sanitizados\tratados"

# -----------------------------------------------------------------------------
# CONFIGURAÇÕES DA PLANILHA
# -----------------------------------------------------------------------------

# ALTERE AQUI: nome exato da aba que será processada (respeitando acentos)
ABA_PROCESSADA = "(Catálogo Use Aqui)"

# Abas que devem ser completamente ignoradas
ABAS_IGNORADAS = ["Orientações", "Catálogo Exemplo"]

# ALTERE AQUI: linha de início da leitura (linha 3 = índice 2 no openpyxl, pois começa em 1)
LINHA_INICIO_LEITURA = 3

# Coluna R = índice 18 no openpyxl (A=1, B=2, ... R=18, ... AT=46)
COLUNA_R_INDEX = 18   # Referência de início e de encerramento
COLUNA_AT_INDEX = 46  # Referência de fim das colunas lidas

# -----------------------------------------------------------------------------
# CONFIGURAÇÕES DO BANCO DE DADOS
# -----------------------------------------------------------------------------

# ALTERE AQUI: nome do arquivo do banco DuckDB local
ARQUIVO_DUCKDB = os.path.join(PASTA_SAIDA, "catalogo_nux.duckdb")

# ALTERE AQUI: nome da tabela principal que receberá os dados tratados
NOME_TABELA_PRINCIPAL = "catalogo_tratado"

# Nome da tabela de log por arquivo
NOME_TABELA_LOG = "log_execucao"

# -----------------------------------------------------------------------------
# ARQUIVOS DE SAÍDA
# -----------------------------------------------------------------------------

ARQUIVO_CSV_LIMPO   = os.path.join(PASTA_SAIDA, "catalogo_consolidado_limpo.csv")
ARQUIVO_CSV_ERROS   = os.path.join(PASTA_SAIDA, "catalogo_erros_revisao.csv")
ARQUIVO_PARQUET     = os.path.join(PASTA_SAIDA, "base_master_tratada.parquet")
ARQUIVO_LOG_CSV     = os.path.join(PASTA_SAIDA, "log_execucao.csv")
ARQUIVO_CHECKPOINT  = os.path.join(PASTA_SAIDA, "checkpoint.json")

# Tamanho máximo de linhas por arquivo CSV no split
TAMANHO_BLOCO_CSV = 10000

# Prefixo dos arquivos divididos
PREFIXO_BLOCO_CSV = os.path.join(PASTA_SAIDA, "dados_limpos_parte_")

# -----------------------------------------------------------------------------
# CONFIGURAÇÕES DE EXECUÇÃO E CHECKPOINT
# -----------------------------------------------------------------------------

# ALTERE AQUI: defina True para ignorar o checkpoint e começar do zero
# ATENÇÃO: isso apagará o checkpoint e reprocessará TUDO desde o início
FORCAR_REPROCESSAMENTO_TOTAL = False

# ALTERE AQUI: frequência de salvamento do checkpoint (a cada N linhas)
FREQUENCIA_CHECKPOINT_LINHAS = 50

# ALTERE AQUI: se quiser começar a partir de um arquivo específico, defina o nome aqui
# Deixe None para usar o comportamento automático do checkpoint
# Exemplo: ARQUIVO_INICIAL_MANUAL = "planilha_squad_rh.xlsx"
ARQUIVO_INICIAL_MANUAL = None

# ALTERE AQUI: se quiser começar a partir de uma linha específica dentro do arquivo
# Deixe None para usar o comportamento automático do checkpoint
# Exemplo: LINHA_INICIAL_MANUAL = 121
LINHA_INICIAL_MANUAL = None

# -----------------------------------------------------------------------------
# REGRAS DE TRANSFORMAÇÃO (configurações ajustáveis)
# -----------------------------------------------------------------------------

# ALTERE AQUI: define se conectores ficam em minúsculo no Title Case
# True  = "Central de Atendimento" (conectores em minúsculo)
# False = "Central De Atendimento" (todas as iniciais maiúsculas)
CONECTORES_MINUSCULOS = True

# Lista de conectores que ficam em minúsculo quando CONECTORES_MINUSCULOS = True
CONECTORES_PT = {"de", "da", "do", "dos", "das", "e", "ou", "a", "o", "em", "no", "na", "para", "com"}

# ALTERE AQUI: limite máximo de caracteres por célula
LIMITE_CARACTERES = 71

# Siglas conhecidas que devem ser sempre maiúsculas
SIGLAS_FIXAS = {
    "TOTVS", "SAP", "CRM", "TI", "RH", "CPF", "PIS", "ONU",
    "INSS", "COFINS", "CNPJ", "CEP", "SLA", "ERP", "API",
    "SQL", "XML", "PDF", "CSV", "VPN", "URL", "HTTP", "HTTPS"
}

# Mapa de correção de nomes de países (versão sem acento → com acento PT-BR)
MAPA_PAISES = {
    "colombia": "Colômbia",
    "colombia": "Colômbia",
    "mexico":   "México",
    "panama":   "Panamá",
    "peru":     "Peru",
    "equador":  "Equador",
    "argentina":"Argentina",
    "chile":    "Chile",
    "brasil":   "Brasil",
    "brazil":   "Brasil",
    "uruguai":  "Uruguai",
    "paraguai": "Paraguai",
    "bolivia":  "Bolívia",
    "venezuela":"Venezuela",
}

# Campos obrigatórios — índice dentro do recorte (0-28)
COLUNAS_OBRIGATORIAS = {
    0:  "Marcas",
    3:  "Nivel1",
    4:  "Nivel2_PT",
    5:  "Nivel3_PT",
    25: "Visivel_Usuarios",
    26: "Peso",
    27: "Grupo",
}

# Índice da coluna Visivel_Usuarios dentro do recorte (posição 25)
COLUNA_VISIVEL_RELATIVA = 25

# Índice da coluna Paises dentro do recorte (posição 2)
COLUNA_PAIS_RELATIVA = 2

# Índice da coluna Grupo_MI dentro do recorte (posição 28)
COLUNA_GRUPO_MI_RELATIVA = 28

# Codificação e separador dos CSVs de saída
CSV_ENCODING  = "utf-8-sig"
CSV_SEPARADOR = ";"
