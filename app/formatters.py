import json


def _hms(segundos: float) -> str:
    s = int(segundos)
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def _srt_tempo(segundos: float) -> str:
    ms = int(round(segundos * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def to_json(resultado: dict) -> str:
    return json.dumps(resultado, ensure_ascii=False, indent=2)


def to_txt(resultado: dict) -> str:
    return "\n".join(
        f"[{_hms(f['start'])}] {f['speaker']}: {f['text']}" for f in resultado["falas"]
    ) + "\n"


def to_srt(resultado: dict) -> str:
    blocos = []
    for i, f in enumerate(resultado["falas"], 1):
        blocos.append(
            f"{i}\n{_srt_tempo(f['start'])} --> {_srt_tempo(f['end'])}\n[{f['speaker']}] {f['text']}\n"
        )
    return "\n".join(blocos)


FORMATADORES = {"json": to_json, "txt": to_txt, "srt": to_srt}
