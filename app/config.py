import os
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# .env na raiz do projeto, independente do diretório de onde o programa é executado
PROJETO = Path(__file__).resolve().parent.parent
ENV_FILE = PROJETO / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")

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

    # API
    tokens_file: Path = PROJETO / "tokens.json"  # clientes autorizados (ver app/auth.py)
    max_upload_mb: int = 500
    max_fila: int = 4  # requisições em andamento (1 processando + as que aguardam a GPU)
    max_duracao_min: int = 240  # duração máxima do áudio (vale também para o CLI)
    ffmpeg_timeout_s: int = 900
    docs_habilitados: bool = False  # Swagger em /docs (deixe desligado se a API estiver na internet)


settings = Settings()

# Expõe o token do .env para o huggingface_hub (downloads do Whisper e do pyannote)
if settings.hf_token:
    os.environ.setdefault("HF_TOKEN", settings.hf_token)
