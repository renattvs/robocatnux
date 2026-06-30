# =============================================================================
# api.py — Endpoints FastAPI para Monitoramento e Controle
# =============================================================================
# ESTE ARQUIVO SOBE UM SERVIDOR HTTP LOCAL PARA VOCÊ MONITORAR O PROCESSAMENTO.
#
# Como subir a API (Terminal 2, enquanto main.py roda no Terminal 1):
#   uvicorn api:app --host 0.0.0.0 --port 8000 --reload
#
# Endpoints disponíveis:
#   GET  http://localhost:8000/status          → progresso geral
#   GET  http://localhost:8000/status/{id}     → execução específica
#   POST http://localhost:8000/pausar          → pausa o processamento
#   POST http://localhost:8000/retomar         → retoma o processamento
#   GET  http://localhost:8000/checkpoint      → ponto exato de parada
#   GET  http://localhost:8000/docs            → documentação automática (Swagger)
# =============================================================================

import os
import json
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from config import ARQUIVO_CHECKPOINT

app = FastAPI(
    title="Catálogo NUX — Monitor de Processamento",
    description="API para monitorar e controlar o robô de validação de catálogo.",
    version="1.0.0",
)

# Variável de controle de pausa (compartilhada em memória)
# O main.py consulta esta flag periodicamente
_estado_pausa = {"pausar": False}


def _ler_checkpoint() -> dict:
    """Lê o checkpoint do disco e retorna o conteúdo."""
    if not os.path.exists(ARQUIVO_CHECKPOINT):
        return {}
    try:
        with open(ARQUIVO_CHECKPOINT, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _salvar_status_pausa(pausar: bool) -> None:
    """Salva a flag de pausa no checkpoint."""
    cp = _ler_checkpoint()
    if cp:
        cp["status_execucao"] = "pausado" if pausar else "em_andamento"
        cp["mensagem_status"] = (
            f"Pausa solicitada via endpoint às {datetime.now().strftime('%H:%M:%S')}"
            if pausar
            else f"Retomada solicitada via endpoint às {datetime.now().strftime('%H:%M:%S')}"
        )
        cp["data_hora_checkpoint"] = datetime.now().isoformat()
        with open(ARQUIVO_CHECKPOINT, "w", encoding="utf-8") as f:
            json.dump(cp, f, ensure_ascii=False, indent=2)
    _estado_pausa["pausar"] = pausar


def deve_pausar() -> bool:
    """
    Função chamada pelo main.py para verificar se deve pausar.
    O main.py chama esta função a cada N linhas.
    """
    cp = _ler_checkpoint()
    return cp.get("status_execucao") == "pausado"


# =============================================================================
# ENDPOINTS
# =============================================================================

@app.get("/status", summary="Status geral do processamento")
def get_status():
    """
    Retorna o status atual do processamento com percentual de conclusão.
    """
    cp = _ler_checkpoint()
    if not cp:
        return JSONResponse(content={
            "status": "Nenhum processamento encontrado.",
            "dica": "Execute 'python main.py' para iniciar o processamento."
        })

    total     = cp.get("total_arquivos", 0)
    concluidos = len(cp.get("arquivos_concluidos", []))
    percentual = round((concluidos / total * 100), 1) if total > 0 else 0

    return JSONResponse(content={
        "execucao_id":       cp.get("execucao_id"),
        "status":            cp.get("status_execucao"),
        "mensagem":          cp.get("mensagem_status"),
        "arquivo_atual":     cp.get("arquivo_atual"),
        "subpasta_atual":    cp.get("subpasta_atual"),
        "linha_atual":       cp.get("linha_atual"),
        "total_arquivos":    total,
        "concluidos":        concluidos,
        "pendentes":         cp.get("arquivos_pendentes", 0),
        "percentual":        f"{percentual}%",
        "ultimo_id":         cp.get("ultimo_id_processado"),
        "ultima_atualizacao":cp.get("data_hora_checkpoint"),
    })


@app.get("/status/{execucao_id}", summary="Detalhes de uma execução específica")
def get_status_por_id(execucao_id: str):
    """
    Retorna detalhes de uma execução específica pelo ID.
    """
    cp = _ler_checkpoint()
    if not cp or cp.get("execucao_id") != execucao_id:
        raise HTTPException(
            status_code=404,
            detail=f"Execução '{execucao_id}' não encontrada no checkpoint atual."
        )
    return JSONResponse(content=cp)


@app.post("/pausar", summary="Pausa o processamento de forma segura")
def pausar():
    """
    Sinaliza ao main.py para pausar o processamento na próxima iteração.
    O script salvará o checkpoint antes de parar.
    """
    _salvar_status_pausa(True)
    return JSONResponse(content={
        "acao":    "pausar",
        "status":  "Pausa solicitada. O script irá pausar na próxima verificação.",
        "horario": datetime.now().strftime("%H:%M:%S"),
    })


@app.post("/retomar", summary="Retoma o processamento do último checkpoint")
def retomar():
    """
    Sinaliza ao main.py para retomar o processamento.
    Execute 'python main.py' após chamar este endpoint.
    """
    _salvar_status_pausa(False)
    return JSONResponse(content={
        "acao":    "retomar",
        "status":  "Checkpoint marcado para retomada. Execute 'python main.py' para continuar.",
        "horario": datetime.now().strftime("%H:%M:%S"),
    })


@app.get("/checkpoint", summary="Mostra o ponto exato de parada")
def get_checkpoint():
    """
    Mostra exatamente em qual arquivo, aba, linha e ID o script está parado.
    """
    cp = _ler_checkpoint()
    if not cp:
        return JSONResponse(content={
            "status": "Nenhum checkpoint encontrado.",
        })

    return JSONResponse(content={
        "arquivo_atual":      cp.get("arquivo_atual"),
        "indice_arquivo":     cp.get("indice_arquivo_atual"),
        "total_arquivos":     cp.get("total_arquivos"),
        "subpasta_atual":     cp.get("subpasta_atual"),
        "aba_atual":          cp.get("aba_atual"),
        "linha_atual":        cp.get("linha_atual"),
        "ultima_linha_valida":cp.get("ultima_linha_valida"),
        "ultimo_id":          cp.get("ultimo_id_processado"),
        "status":             cp.get("status_execucao"),
        "atualizado_em":      cp.get("data_hora_checkpoint"),
    })


@app.get("/", summary="Bem-vindo")
def raiz():
    return JSONResponse(content={
        "projeto":  "Catálogo NUX — Robô de Validação",
        "versao":   "1.0.0",
        "endpoints": ["/status", "/checkpoint", "/pausar", "/retomar", "/docs"],
    })
