import threading
import time

from app.audio import SAMPLE_RATE, carregar_audio
from app.diarizer import Diarizador
from app.merge import juntar
from app.transcriber import Transcritor


class Processador:
    """Carrega os modelos uma única vez e processa um áudio por vez (evita estourar a VRAM)."""

    def __init__(self) -> None:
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
            palavras, idioma_detectado = self.transcritor.transcrever(audio, idioma)
            turnos = self.diarizador.diarizar(audio, num_speakers, min_speakers, max_speakers)
            tempo = time.perf_counter() - inicio

        falas = juntar(palavras, turnos)
        return {
            "duracao": round(len(audio) / SAMPLE_RATE, 2),
            "tempo_processamento": round(tempo, 2),
            "idioma": idioma_detectado,
            "locutores": sorted({f.speaker for f in falas}),
            "falas": [f.to_dict() for f in falas],
        }
