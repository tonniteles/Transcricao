import argparse
import sys
from pathlib import Path

from app.audio import AudioInvalido
from app.formatters import FORMATADORES
from app.pipeline import Processador


def main() -> None:
    parser = argparse.ArgumentParser(description="Transcreve e diariza um arquivo de áudio na GPU local.")
    parser.add_argument("audio", help="Caminho do arquivo de áudio (mp3, wav, m4a, ogg, ...)")
    parser.add_argument("--idioma", help="Código do idioma (ex.: pt, en). Padrão: valor do .env")
    parser.add_argument("--speakers", type=int, help="Número exato de locutores, se conhecido")
    parser.add_argument("--min-speakers", type=int)
    parser.add_argument("--max-speakers", type=int)
    parser.add_argument("--formato", choices=[*FORMATADORES, "todos"], default="txt")
    parser.add_argument("--saida", default="saidas", help="Pasta de saída (padrão: saidas)")
    args = parser.parse_args()

    try:
        resultado = Processador().processar(
            args.audio, args.idioma, args.speakers, args.min_speakers, args.max_speakers
        )
    except AudioInvalido as e:
        sys.exit(f"Erro: {e}\n{e.detalhe}".rstrip())

    pasta = Path(args.saida)
    pasta.mkdir(parents=True, exist_ok=True)
    formatos = list(FORMATADORES) if args.formato == "todos" else [args.formato]
    for fmt in formatos:
        destino = pasta / f"{Path(args.audio).stem}.{fmt}"
        destino.write_text(FORMATADORES[fmt](resultado), encoding="utf-8")
        print(f"Salvo: {destino}")

    print(
        f"Duração {resultado['duracao']}s | processado em {resultado['tempo_processamento']}s | "
        f"idioma {resultado['idioma']} | locutores: {', '.join(resultado['locutores'])}"
    )


if __name__ == "__main__":
    main()
