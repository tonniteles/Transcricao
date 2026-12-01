from bisect import bisect_left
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


class _IndiceTurnos:
    """Busca por tempo nos turnos, sem percorrer a lista inteira a cada palavra.

    Mantém o mesmo resultado da busca linear: maior sobreposição (empate -> turno que
    vem primeiro) e, sem sobreposição, o turno com a borda mais próxima do meio da palavra.
    """

    def __init__(self, turnos: list[Turno]) -> None:
        # Ordena por início guardando a posição original (usada no desempate)
        self.turnos = sorted(enumerate(turnos), key=lambda it: (it[1].start, it[0]))
        self.inicios = [t.start for _, t in self.turnos]
        # Maior fim entre os turnos [0..i]: permite parar a varredura para trás
        self.max_fim: list[float] = []
        maior = float("-inf")
        for _, t in self.turnos:
            maior = max(maior, t.end)
            self.max_fim.append(maior)
        # Bordas (início e fim) de todos os turnos, ordenadas, para o turno mais próximo
        self.bordas = sorted(
            (tempo, idx) for idx, t in enumerate(turnos) for tempo in (t.start, t.end)
        )
        self.tempos_bordas = [b[0] for b in self.bordas]
        self.originais = turnos

    def por_sobreposicao(self, p: Palavra) -> str | None:
        melhor, maior, idx_melhor = None, 0.0, -1
        # Só turnos que começam antes do fim da palavra podem se sobrepor a ela
        i = bisect_left(self.inicios, p.end) - 1
        while i >= 0 and self.max_fim[i] > p.start:
            idx, t = self.turnos[i]
            sobreposicao = min(p.end, t.end) - max(p.start, t.start)
            if sobreposicao > maior or (sobreposicao == maior and melhor is not None and idx < idx_melhor):
                melhor, maior, idx_melhor = t.speaker, sobreposicao, idx
            i -= 1
        return melhor

    def mais_proximo(self, p: Palavra) -> str | None:
        if not self.bordas:
            return None
        meio = (p.start + p.end) / 2
        i = bisect_left(self.tempos_bordas, meio)
        distancia = min(
            abs(meio - self.tempos_bordas[j]) for j in (i - 1, i) if 0 <= j < len(self.bordas)
        )
        # Entre bordas à mesma distância, vence o turno que vem primeiro
        candidatos = []
        j = i - 1
        while j >= 0 and abs(meio - self.tempos_bordas[j]) == distancia:
            candidatos.append(self.bordas[j][1])
            j -= 1
        j = i
        while j < len(self.bordas) and abs(meio - self.tempos_bordas[j]) == distancia:
            candidatos.append(self.bordas[j][1])
            j += 1
        return self.originais[min(candidatos)].speaker

    def locutor(self, p: Palavra) -> str | None:
        return self.por_sobreposicao(p) or self.mais_proximo(p)


def juntar(palavras: list[Palavra], turnos: list[Turno]) -> list[Fala]:
    indice = _IndiceTurnos(turnos)
    falas: list[Fala] = []
    for p in palavras:
        speaker = indice.locutor(p) or "SPEAKER_00"
        if falas and falas[-1].speaker == speaker:
            falas[-1].end = p.end
            falas[-1].text += p.text
        else:
            falas.append(Fala(speaker, p.start, p.end, p.text))
    for f in falas:
        f.text = f.text.strip()
    return [f for f in falas if f.text]
