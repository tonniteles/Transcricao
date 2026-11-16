from dataclasses import dataclass

import numpy as np
import torch
from pyannote.audio import Pipeline

from app.audio import SAMPLE_RATE
from app.config import settings


@dataclass
class Turno:
    start: float
    end: float
    speaker: str


class Diarizador:
    def __init__(self) -> None:
        if not settings.hf_token:
            raise RuntimeError("HF_TOKEN não definido no .env (necessário para baixar o modelo pyannote).")
        try:  # pyannote.audio >= 4
            self.pipeline = Pipeline.from_pretrained(settings.diarization_model, token=settings.hf_token)
        except TypeError:  # pyannote.audio 3.x
            self.pipeline = Pipeline.from_pretrained(settings.diarization_model, use_auth_token=settings.hf_token)
        if self.pipeline is None:
            raise RuntimeError(
                f"Não foi possível carregar {settings.diarization_model}. "
                "Aceite os termos do modelo no Hugging Face e confira o token."
            )
        self.pipeline.to(torch.device(settings.device))

    def diarizar(
        self,
        audio: np.ndarray,
        num_speakers: int | None = None,
        min_speakers: int | None = None,
        max_speakers: int | None = None,
    ) -> list[Turno]:
        kwargs = {}
        if num_speakers:
            kwargs["num_speakers"] = num_speakers
        else:
            if min_speakers or settings.min_speakers:
                kwargs["min_speakers"] = min_speakers or settings.min_speakers
            if max_speakers or settings.max_speakers:
                kwargs["max_speakers"] = max_speakers or settings.max_speakers

        # Passa a forma de onda em memória (evita depender do decodificador de arquivos do pyannote)
        entrada = {"waveform": torch.from_numpy(audio).unsqueeze(0), "sample_rate": SAMPLE_RATE}
        saida = self.pipeline(entrada, **kwargs)
        # pyannote 4 retorna DiarizeOutput; 3.x retorna Annotation diretamente
        anotacao = getattr(saida, "speaker_diarization", saida)

        return [
            Turno(seg.start, seg.end, speaker)
            for seg, _, speaker in anotacao.itertracks(yield_label=True)
        ]
