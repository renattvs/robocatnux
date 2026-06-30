# =============================================================================
# database.py — Conexão e Operações com DuckDB
# =============================================================================
# ESTE ARQUIVO GERENCIA O BANCO DE DADOS LOCAL (DuckDB).
# O banco é um único arquivo .duckdb na pasta 'saida'.
#
# ALTERE AQUI: para mudar o nome do banco, vá em config.py → ARQUIVO_DUCKDB
# ALTERE AQUI: para mudar o nome da tabela, vá em config.py → NOME_TABELA_PRINCIPAL
# =============================================================================

import os
import duckdb
from datetime import datetime
from config import ARQUIVO_DUCKDB, NOME_TABELA_PRINCIPAL, NOME_TABELA_LOG, PASTA_SAIDA


def obter_conexao():
    """
    Abre e retorna a conexão com o banco DuckDB local.
    Cria o arquivo do banco se não existir.
    """
    os.makedirs(PASTA_SAIDA, exist_ok=True)
    conn = duckdb.connect(ARQUIVO_DUCKDB)
    return conn


def criar_tabelas_duckdb(conn) -> None:
    """
    Cria as tabelas necessárias no DuckDB caso ainda não existam.
    Seguro de rodar várias vezes (usa CREATE TABLE IF NOT EXISTS).

    Tabelas criadas:
    - catalogo_tratado: dados processados com metadados
    - log_execucao: registro por arquivo processado
    """

    # Tabela principal com os dados tratados
    # As colunas representam as 29 posições do recorte R:AT
    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS {NOME_TABELA_PRINCIPAL} (
            id_registro          VARCHAR,
            Marcas               VARCHAR,
            Organizacoes         VARCHAR,
            Paises               VARCHAR,
            Nivel1               VARCHAR,
            Nivel2_PT            VARCHAR,
            Nivel3_PT            VARCHAR,
            Nivel4_PT            VARCHAR,
            Nivel5_PT            VARCHAR,
            Nivel6_PT            VARCHAR,
            Nivel7_PT            VARCHAR,
            Instrucoes_PT        VARCHAR,
            Nivel2_ES            VARCHAR,
            Nivel3_ES            VARCHAR,
            Nivel4_ES            VARCHAR,
            Nivel5_ES            VARCHAR,
            Nivel6_ES            VARCHAR,
            Nivel7_ES            VARCHAR,
            Instrucoes_ES        VARCHAR,
            Nivel2_EN            VARCHAR,
            Nivel3_EN            VARCHAR,
            Nivel4_EN            VARCHAR,
            Nivel5_EN            VARCHAR,
            Nivel6_EN            VARCHAR,
            Nivel7_EN            VARCHAR,
            Instrucoes_EN        VARCHAR,
            Visivel_Usuarios     VARCHAR,
            Peso                 VARCHAR,
            Grupo                VARCHAR,
            Grupo_MI             VARCHAR,
            origem_arquivo       VARCHAR,
            subpasta_origem      VARCHAR,
            nome_aba             VARCHAR,
            linha_origem         INTEGER,
            status_processamento VARCHAR,
            detalhe_erro         VARCHAR,
            data_processamento   VARCHAR,
            hora_processamento   VARCHAR
        )
    """)

    # Tabela de log por arquivo
    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS {NOME_TABELA_LOG} (
            nome_arquivo         VARCHAR,
            subpasta_origem      VARCHAR,
            status_arquivo       VARCHAR,
            linhas_processadas   INTEGER,
            celulas_ajustadas    INTEGER,
            linhas_com_falha     INTEGER,
            data_processamento   VARCHAR,
            hora_processamento   VARCHAR
        )
    """)

    conn.commit()
    print("✅ Tabelas DuckDB verificadas/criadas com sucesso.")


def inserir_registros_duckdb(conn, registros: list[dict]) -> None:
    """
    Insere um lote de registros na tabela principal do DuckDB.
    Usa INSERT em lote para melhor performance.

    Parâmetros:
        conn: conexão DuckDB
        registros: lista de dicionários com os dados de cada linha
    """
    if not registros:
        return

    colunas = list(registros[0].keys())
    placeholders = ", ".join(["?" for _ in colunas])
    colunas_str = ", ".join(colunas)

    sql = f"INSERT INTO {NOME_TABELA_PRINCIPAL} ({colunas_str}) VALUES ({placeholders})"

    lote_valores = [
        [str(reg.get(col, "")) for col in colunas]
        for reg in registros
    ]

    conn.executemany(sql, lote_valores)
    conn.commit()


def inserir_log_arquivo(
    conn,
    nome_arquivo: str,
    subpasta: str,
    status: str,
    linhas_processadas: int,
    celulas_ajustadas: int,
    linhas_com_falha: int,
) -> None:
    """
    Registra o resultado do processamento de um arquivo na tabela de log.
    """
    agora = datetime.now()
    conn.execute(
        f"""
        INSERT INTO {NOME_TABELA_LOG}
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            nome_arquivo,
            subpasta,
            status,
            linhas_processadas,
            celulas_ajustadas,
            linhas_com_falha,
            agora.strftime("%Y-%m-%d"),
            agora.strftime("%H:%M:%S"),
        ],
    )
    conn.commit()


def executar_checkpoint_duckdb(conn) -> None:
    """
    ESTE BLOCO EXECUTA O CHECKPOINT FINAL NO DUCKDB.
    Garante que todos os dados estão sincronizados no arquivo do banco
    antes de encerrar o script. Importante para segurança dos dados.
    """
    try:
        conn.execute("CHECKPOINT")
        print("✅ CHECKPOINT DuckDB executado — banco sincronizado.")
    except Exception as e:
        print(f"⚠️  Erro ao executar CHECKPOINT DuckDB: {e}")


def fechar_conexao(conn) -> None:
    """Fecha a conexão com o banco de forma segura."""
    try:
        conn.close()
    except Exception:
        pass
