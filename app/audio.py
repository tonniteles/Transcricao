import shutil
import subprocess
import sys

import numpy as np

from app.config import settings

SAMPLE_RATE = 16000

if sys.platform == "win32":
    _COMO_INSTALAR_FFMPEG = "winget install Gyan.FFmpeg"
elif sys.platform == "darwin":
    _COMO_INSTALAR_FFMPEG = "brew install ffmpeg"
else:
    _COMO_INSTALAR_FFMPEG = "sudo apt install ffmpeg (Debian/Ubuntu) ou o gerenciador de pacotes da sua distro"


def verificar_ffmpeg() -> None:
    if shutil.which("ffmpeg") is None:
        raise RuntimeError(f"ffmpeg não encontrado no PATH. Instale com: {_COMO_INSTALAR_FFMPEG}")


def carregar_audio(caminho: str) -> np.ndarray:
    """Decodifica qualquer formato suportado pelo ffmpeg para float32 mono 16 kHz.

    A decodificação é cortada em MAX_DURACAO_MIN: um arquivo pequeno e muito comprimido
    (ex.: 30 MB de Opus = 24 h de áudio) viraria vários GB de RAM.
    """
    verificar_ffmpeg()

    max_segundos = settings.max_duracao_min * 60
    cmd = [
        "ffmpeg", "-nostdin", "-v", "error",
        "-i", caminho,
        "-t", str(max_segundos + 1),  # para de decodificar logo após o limite
        "-f", "s16le", "-acodec", "pcm_s16le",
        "-ac", "1", "-ar", str(SAMPLE_RATE),
        "-",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=settings.ffmpeg_timeout_s)
    except subprocess.TimeoutExpired:
        raise ValueError("A decodificação do áudio demorou demais (arquivo inválido ou malformado).") from None
    if proc.returncode != 0:
        raise ValueError(f"Falha ao decodificar o áudio: {proc.stderr.decode(errors='ignore').strip()}")

    if len(proc.stdout) > max_segundos * SAMPLE_RATE * 2:  # 2 bytes por amostra (int16)
        raise ValueError(f"Áudio maior que o limite de {settings.max_duracao_min} minutos.")

    audio = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    if audio.size == 0:
        raise ValueError("Arquivo de áudio vazio ou sem trilha de áudio.")
    return audio
