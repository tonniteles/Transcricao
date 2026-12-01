import shutil
import subprocess
import sys

import numpy as np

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
    """Decodifica qualquer formato suportado pelo ffmpeg para float32 mono 16 kHz."""
    verificar_ffmpeg()

    cmd = [
        "ffmpeg", "-nostdin", "-v", "error",
        "-i", caminho,
        "-f", "s16le", "-acodec", "pcm_s16le",
        "-ac", "1", "-ar", str(SAMPLE_RATE),
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0:
        raise ValueError(f"Falha ao decodificar o áudio: {proc.stderr.decode(errors='ignore').strip()}")

    audio = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    if audio.size == 0:
        raise ValueError("Arquivo de áudio vazio ou sem trilha de áudio.")
    return audio
