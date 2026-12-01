import logging
import os
import tempfile
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth import Tokens
from app.config import settings
from app.formatters import to_srt, to_txt
from app.pipeline import GpuSemMemoria, Processador

log = logging.getLogger("uvicorn.error")
estado: dict = {"em_andamento": 0}
LIMITE_BYTES = settings.max_upload_mb * 1024 * 1024
ROTAS_PROTEGIDAS = {"/transcrever"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    estado["tokens"] = Tokens(settings.tokens_file)  # antes dos modelos: falha rápido se faltar
    estado["processador"] = Processador()
    yield
    estado.pop("processador", None)


app = FastAPI(title="Transcrição + Diarização", lifespan=lifespan)
bearer = HTTPBearer(auto_error=False, description="Token do cliente cadastrado em tokens.json")


NAO_AUTORIZADO = "Token ausente ou inválido."
CABECALHO_401 = {"WWW-Authenticate": "Bearer"}


@app.middleware("http")
async def barrar_antes_do_upload(request: Request, call_next):
    """Recusa token inválido, arquivo grande e fila cheia ANTES de receber o corpo da requisição."""
    if request.method == "POST" and request.url.path in ROTAS_PROTEGIDAS:
        esquema, _, token = request.headers.get("authorization", "").partition(" ")
        if esquema.lower() != "bearer" or estado["tokens"].cliente(token.strip()) is None:
            return JSONResponse(status_code=401, content={"detail": NAO_AUTORIZADO}, headers=CABECALHO_401)

        tamanho = request.headers.get("content-length")
        if tamanho is None:
            return JSONResponse(status_code=411, content={"detail": "Header Content-Length obrigatório."})
        if not tamanho.isdigit() or int(tamanho) > LIMITE_BYTES:
            return JSONResponse(
                status_code=413,
                content={"detail": f"Arquivo maior que o limite de {settings.max_upload_mb} MB."},
            )

        # Cada requisição na fila guarda o arquivo em disco até ser processada: limita quantas
        # podem estar em andamento (processando + aguardando a GPU) ao mesmo tempo
        if estado["em_andamento"] >= settings.max_fila:
            return JSONResponse(
                status_code=503,
                content={"detail": "Servidor ocupado: fila de processamento cheia. Tente novamente em instantes."},
                headers={"Retry-After": "60"},
            )
        estado["em_andamento"] += 1
        try:
            return await call_next(request)
        finally:
            estado["em_andamento"] -= 1
    return await call_next(request)


def autenticar(cred: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    cliente = estado["tokens"].cliente(cred.credentials if cred else None)
    if cliente is None:
        raise HTTPException(status_code=401, detail=NAO_AUTORIZADO, headers=CABECALHO_401)
    return cliente


@app.get("/health")
def health():
    return {"status": "ok", "modelos_carregados": "processador" in estado}


@app.post("/transcrever")
async def transcrever(
    arquivo: UploadFile = File(...),
    idioma: str | None = Form(None),
    num_speakers: int | None = Form(None),
    min_speakers: int | None = Form(None),
    max_speakers: int | None = Form(None),
    formato: Literal["json", "txt", "srt"] = Form("json"),
    cliente: str = Depends(autenticar),
):
    sufixo = Path(arquivo.filename or "").suffix
    with tempfile.NamedTemporaryFile(delete=False, suffix=sufixo) as tmp:
        while bloco := await arquivo.read(1024 * 1024):
            tmp.write(bloco)
        caminho = tmp.name
    await arquivo.close()  # libera já a cópia temporária do upload (senão ficam duas até o fim)

    try:
        resultado = await run_in_threadpool(
            estado["processador"].processar,
            caminho, idioma, num_speakers, min_speakers, max_speakers,
        )
    except ValueError as e:
        log.warning("cliente=%s arquivo=%s erro=%s", cliente, arquivo.filename, e)
        raise HTTPException(status_code=400, detail=str(e))
    except GpuSemMemoria as e:
        log.error("cliente=%s arquivo=%s GPU sem memória: %s", cliente, arquivo.filename, e)
        raise HTTPException(
            status_code=503,
            detail="GPU sem memória para processar este áudio. Tente novamente em instantes; "
                   "se persistir, envie um áudio mais curto ou avise o administrador.",
            headers={"Retry-After": "30"},
        )
    except Exception:
        codigo = uuid.uuid4().hex[:8]
        log.exception("cliente=%s arquivo=%s erro interno codigo=%s", cliente, arquivo.filename, codigo)
        raise HTTPException(
            status_code=500,
            detail=f"Erro interno ao processar o áudio (código {codigo}). "
                   "Informe esse código ao administrador.",
        )
    finally:
        os.remove(caminho)

    log.info(
        "cliente=%s arquivo=%s duracao=%ss processamento=%ss",
        cliente, arquivo.filename, resultado["duracao"], resultado["tempo_processamento"],
    )
    if formato == "txt":
        return PlainTextResponse(to_txt(resultado))
    if formato == "srt":
        return PlainTextResponse(to_srt(resultado), media_type="application/x-subrip")
    return resultado
