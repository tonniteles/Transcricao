from dataclasses import dataclass

import numpy as np
import torch
from huggingface_hub.errors import GatedRepoError, HfHubHTTPError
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
        try:
            self.pipeline = self._carregar()
        except (GatedRepoError, HfHubHTTPError) as e:
            status = getattr(getattr(e, "response", None), "status_code", None)
            if isinstance(e, GatedRepoError) or status in (401, 403):
                raise RuntimeError(
                    f"Acesso negado ao modelo {settings.diarization_model} no Hugging Face.\n"
                    f"  1. Logado na MESMA conta do HF_TOKEN, aceite os termos em "
                    f"https://huggingface.co/{settings.diarization_model}\n"
                    "  2. Use um token do tipo 'Read' (ou 'Fine-grained' com a opção "
                    "'Read access to contents of all public gated repos you can access').\n"
                    "  3. Confira se o HF_TOKEN no .env está correto (começa com 'hf_')."
                ) from None
            raise
        if self.pipeline is None:
            raise RuntimeError(
                f"Não foi possível carregar {settings.diarization_model}. "
                "Aceite os termos do modelo no Hugging Face e confira o token."
            )
        self.pipeline.to(torch.device(settings.device))

    @staticmethod
    def _carregar() -> Pipeline:
        try:  # pyannote.audio >= 4
            return Pipeline.from_pretrained(settings.diarization_model, token=settings.hf_token)
        except TypeError:  # pyannote.audio 3.x
            return Pipeline.from_pretrained(settings.diarization_model, use_auth_token=settings.hf_token)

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
