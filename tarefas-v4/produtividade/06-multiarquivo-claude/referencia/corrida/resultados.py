"""Prova: inscrições, chegadas e classificação."""

from .atletas import Atleta, categoria as categoria_de
from .tempos import formatar_tempo, ler_tempo


class Prova:
    def __init__(self, ano: int) -> None:
        self.ano = ano
        self._atletas: dict[int, Atleta] = {}
        self._tempos: dict[int, int] = {}

    def inscrever(self, atleta: Atleta) -> None:
        if atleta.numero in self._atletas:
            raise ValueError(f"número {atleta.numero} já inscrito")
        self._atletas[atleta.numero] = atleta

    def registrar_chegada(self, numero: int, tempo: str) -> None:
        if numero not in self._atletas:
            raise ValueError(f"número {numero} não inscrito")
        if numero in self._tempos:
            raise ValueError(f"número {numero} já chegou")
        self._tempos[numero] = ler_tempo(tempo)

    def classificacao(self, categoria: str | None = None) -> list[tuple[int, Atleta, str]]:
        """(posição, atleta, tempo) por tempo e número; tempos iguais dividem a posição."""
        chegadas = sorted((segundos, numero) for numero, segundos in self._tempos.items()
                          if categoria is None
                          or categoria_de(self._atletas[numero], self.ano) == categoria)
        resultado = []
        posicao = 0
        for i, (segundos, numero) in enumerate(chegadas):
            if i == 0 or segundos != chegadas[i - 1][0]:
                posicao = i + 1
            resultado.append((posicao, self._atletas[numero], formatar_tempo(segundos)))
        return resultado
