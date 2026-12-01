import gc
import threading
import time

import torch

from app.audio import SAMPLE_RATE, carregar_audio, verificar_ffmpeg
from app.diarizer import Diarizador
from app.merge import juntar
from app.transcriber import Transcritor


class GpuSemMemoria(Exception):
    """A GPU ficou sem memória durante o processamento."""


def _falta_de_memoria(e: Exception) -> bool:
    # torch levanta OutOfMemoryError; CTranslate2/cuBLAS/cuDNN levantam RuntimeError com o texto
    if isinstance(e, torch.cuda.OutOfMemoryError):
        return True
    msg = str(e).lower()
    return isinstance(e, RuntimeError) and ("out of memory" in msg or "alloc_failed" in msg)


def _liberar_vram() -> None:
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


class Processador:
    """Carrega os modelos uma única vez e processa um áudio por vez (evita estourar a VRAM)."""

    def __init__(self) -> None:
        verificar_ffmpeg()  # falha já na inicialização, antes de carregar os modelos
        self.transcritor = Transcritor()
        self.diarizador = Diarizador()
        self._lock = threading.Lock()

    def processar(
        self,
        caminho: str,
        idioma: str | None = None,
        num_speakers: int | None = None,
        min_speakers: int | None = None,
        max_speakers: int | None = None,
    ) -> dict:
        audio = carregar_audio(caminho)
        with self._lock:
            inicio = time.perf_counter()
            try:
                palavras, idioma_detectado = self.transcritor.transcrever(audio, idioma)
                turnos = self.diarizador.diarizar(audio, num_speakers, min_speakers, max_speakers)
            except Exception as e:
                if _falta_de_memoria(e):
                    _liberar_vram()  # ainda dentro do lock: a próxima requisição encontra a VRAM livre
                    raise GpuSemMemoria(str(e)) from e
                raise
            tempo = time.perf_counter() - inicio

        falas = juntar(palavras, turnos)
        return {
            "duracao": round(len(audio) / SAMPLE_RATE, 2),
            "tempo_processamento": round(tempo, 2),
            "idioma": idioma_detectado,
            "locutores": sorted({f.speaker for f in falas}),
            "falas": [f.to_dict() for f in falas],
        }
