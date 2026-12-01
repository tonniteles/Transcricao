import os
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

# Formatos (demuxers) que o ffmpeg pode abrir. Deixa de fora playlists e formatos que abrem
# outros arquivos (hls, concat/ffconcat, dash, image2...): um upload com esse conteúdo, mesmo
# com nome .mp3, faria o ffmpeg ler outros arquivos do servidor.
FORMATOS_PERMITIDOS = ",".join([
    "mp3", "wav", "w64", "aiff", "caf", "flac", "ogg", "aac", "ac3", "eac3", "dts", "truehd", "mlp",
    "amr", "wv", "tta", "ape", "au", "gsm", "mpc", "mpc8", "dsf", "xwma", "asf",
    "mov", "mp4", "m4a", "3gp", "matroska", "webm", "avi", "flv", "mpegts", "mpeg", "rm",
])

# Extensões repassadas ao ffmpeg como dica de formato; as demais são descartadas
EXTENSOES_CONHECIDAS = {
    ".mp3", ".wav", ".w64", ".aif", ".aiff", ".caf", ".flac", ".ogg", ".oga", ".opus", ".aac",
    ".ac3", ".eac3", ".dts", ".amr", ".wv", ".tta", ".ape", ".au", ".gsm", ".mpc", ".dsf", ".wma",
    ".m4a", ".mp4", ".m4v", ".mov", ".3gp", ".mkv", ".mka", ".webm", ".avi", ".flv", ".ts", ".mts",
    ".mpg", ".mpeg", ".rm", ".ra",
}


class AudioInvalido(ValueError):
    """Áudio recusado. str(e) é a mensagem para o cliente; `detalhe` (ex.: saída do ffmpeg) só vai para o log."""

    def __init__(self, mensagem: str, detalhe: str = "") -> None:
        super().__init__(mensagem)
        self.detalhe = detalhe


def extensao_segura(nome: str | None) -> str:
    """Extensão do nome enviado pelo cliente, só se for de um formato de áudio/vídeo conhecido."""
    sufixo = os.path.splitext(nome or "")[1].lower()
    return sufixo if sufixo in EXTENSOES_CONHECIDAS else ""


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
        # Só lê o arquivo local (nada de http, tcp...) e só nos formatos de áudio/vídeo permitidos
        "-protocol_whitelist", "file",
        "-format_whitelist", FORMATOS_PERMITIDOS,
        "-i", caminho,
        "-t", str(max_segundos + 1),  # para de decodificar logo após o limite
        "-f", "s16le", "-acodec", "pcm_s16le",
        "-ac", "1", "-ar", str(SAMPLE_RATE),
        "-",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=settings.ffmpeg_timeout_s)
    except subprocess.TimeoutExpired:
        raise AudioInvalido("A decodificação do áudio demorou demais (arquivo inválido ou malformado).") from None
    if proc.returncode != 0:
        raise AudioInvalido(
            "Não foi possível decodificar o arquivo: formato não suportado, corrompido ou sem trilha de áudio.",
            detalhe=proc.stderr.decode(errors="ignore").strip()[-2000:],
        )

    if len(proc.stdout) > max_segundos * SAMPLE_RATE * 2:  # 2 bytes por amostra (int16)
        raise AudioInvalido(f"Áudio maior que o limite de {settings.max_duracao_min} minutos.")

    audio = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    if audio.size == 0:
        raise AudioInvalido("Arquivo de áudio vazio ou sem trilha de áudio.")
    return audio
