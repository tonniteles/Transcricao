from dataclasses import asdict, dataclass

from app.diarizer import Turno
from app.transcriber import Palavra


@dataclass
class Fala:
    speaker: str
    start: float
    end: float
    text: str

    def to_dict(self) -> dict:
        d = asdict(self)
        d["start"] = round(self.start, 2)
        d["end"] = round(self.end, 2)
        return d


def _locutor_da_palavra(p: Palavra, turnos: list[Turno]) -> str | None:
    """Locutor com maior sobreposição; se nenhuma, o turno mais próximo."""
    melhor, maior = None, 0.0
    for t in turnos:
        sobreposicao = min(p.end, t.end) - max(p.start, t.start)
        if sobreposicao > maior:
            melhor, maior = t.speaker, sobreposicao
    if melhor is None and turnos:
        meio = (p.start + p.end) / 2
        melhor = min(turnos, key=lambda t: min(abs(meio - t.start), abs(meio - t.end))).speaker
    return melhor


def juntar(palavras: list[Palavra], turnos: list[Turno]) -> list[Fala]:
    falas: list[Fala] = []
    for p in palavras:
        speaker = _locutor_da_palavra(p, turnos) or "SPEAKER_00"
        if falas and falas[-1].speaker == speaker:
            falas[-1].end = p.end
            falas[-1].text += p.text
        else:
            falas.append(Fala(speaker, p.start, p.end, p.text))
    for f in falas:
        f.text = f.text.strip()
    return [f for f in falas if f.text]
