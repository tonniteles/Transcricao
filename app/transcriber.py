from dataclasses import dataclass

import numpy as np

from app import cuda_libs

cuda_libs.carregar()  # precisa vir antes de importar o faster-whisper

from faster_whisper import WhisperModel  # noqa: E402

from app.config import settings  # noqa: E402


@dataclass
class Palavra:
    start: float
    end: float
    text: str


def normalizar_idioma(idioma: str | None) -> str | None:
    """'pt-BR', 'pt_BR', 'PT', 'pt_BR.UTF-8:en' -> 'pt'; vazio -> None (detecção automática)."""
    if not idioma or not idioma.strip():
        return None
    codigo = idioma.strip().split(":")[0].split(".")[0].replace("-", "_").split("_")[0].lower()
    return codigo or None


class Transcritor:
    def __init__(self) -> None:
        self.model = WhisperModel(
            settings.model_name,
            device=settings.device,
            compute_type=settings.compute_type,
        )

    def transcrever(self, audio: np.ndarray, idioma: str | None = None) -> tuple[list[Palavra], str]:
        segments, info = self.model.transcribe(
            audio,
            language=normalizar_idioma(idioma or settings.language),
            beam_size=settings.beam_size,
            word_timestamps=True,
            vad_filter=True,
        )
        palavras: list[Palavra] = []
        for seg in segments:  # gerador: a transcrição acontece aqui
            for w in seg.words or []:
                palavras.append(Palavra(w.start, w.end, w.word))
        return palavras, info.language
