"""Pré-carrega cuBLAS/cuDNN (CUDA 12) instalados via pip, no Linux.

O CTranslate2 (faster-whisper) procura libcublas.so.12 / libcudnn*.so.9 apenas no
LD_LIBRARY_PATH. As libs instaladas por pip (nvidia-cublas-cu12, nvidia-cudnn-cu12)
ficam em site-packages/nvidia/*/lib e não estão nesse caminho. Carregá-las aqui com
RTLD_GLOBAL faz o dlopen do CTranslate2 reutilizá-las, sem precisar exportar variáveis.
"""

import ctypes
import glob
import os
import site
import sys

PADROES = [
    "nvidia/cuda_runtime/lib/libcudart.so.12",
    "nvidia/cublas/lib/libcublasLt.so.12",
    "nvidia/cublas/lib/libcublas.so.12",
    "nvidia/cudnn/lib/libcudnn*.so.9",
]


def carregar() -> None:
    if not sys.platform.startswith("linux"):
        return

    pastas = site.getsitepackages() + [site.getusersitepackages()]
    arquivos = [
        arq
        for padrao in PADROES
        for pasta in pastas
        for arq in sorted(glob.glob(os.path.join(pasta, padrao)))
    ]

    # Carrega repetindo até não haver progresso (resolve dependências entre as libs)
    pendentes = arquivos
    while pendentes:
        falhas = []
        for arq in pendentes:
            try:
                ctypes.CDLL(arq, mode=ctypes.RTLD_GLOBAL)
            except OSError:
                falhas.append(arq)
        if len(falhas) == len(pendentes):
            break
        pendentes = falhas
