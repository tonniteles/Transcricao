from dataclasses import dataclass

import numpy as np
from faster_whisper import WhisperModel

from app.config import settings


@dataclass
class Palavra:
    start: float
    end: float
    text: str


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
            language=idioma or settings.language or None,
            beam_size=settings.beam_size,
            word_timestamps=True,
            vad_filter=True,
        )
        palavras: list[Palavra] = []
        for seg in segments:  # gerador: a transcrição acontece aqui
            for w in seg.words or []:
                palavras.append(Palavra(w.start, w.end, w.word))
        return palavras, info.language
