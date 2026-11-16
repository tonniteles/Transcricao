import os
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import PlainTextResponse

from app.formatters import to_srt, to_txt
from app.pipeline import Processador

estado: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    estado["processador"] = Processador()
    yield
    estado.clear()


app = FastAPI(title="Transcrição + Diarização", lifespan=lifespan)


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
):
    sufixo = Path(arquivo.filename or "").suffix
    with tempfile.NamedTemporaryFile(delete=False, suffix=sufixo) as tmp:
        while bloco := await arquivo.read(1024 * 1024):
            tmp.write(bloco)
        caminho = tmp.name

    try:
        resultado = await run_in_threadpool(
            estado["processador"].processar,
            caminho, idioma, num_speakers, min_speakers, max_speakers,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        os.remove(caminho)

    if formato == "txt":
        return PlainTextResponse(to_txt(resultado))
    if formato == "srt":
        return PlainTextResponse(to_srt(resultado), media_type="application/x-subrip")
    return resultado
