import os

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Transcrição (faster-whisper)
    model_name: str = "large-v3-turbo"
    device: str = "cuda"
    compute_type: str = "float16"
    # Não usa LANGUAGE: no Linux essa variável é do locale do sistema (ex.: "en_US:en")
    language: str | None = Field("pt", validation_alias="WHISPER_LANGUAGE")  # vazio = detecção automática
    beam_size: int = 5

    # Diarização (pyannote)
    hf_token: str | None = None
    diarization_model: str = "pyannote/speaker-diarization-community-1"
    min_speakers: int | None = None
    max_speakers: int | None = None


settings = Settings()

# Expõe o token do .env para o huggingface_hub (downloads do Whisper e do pyannote)
if settings.hf_token:
    os.environ.setdefault("HF_TOKEN", settings.hf_token)
