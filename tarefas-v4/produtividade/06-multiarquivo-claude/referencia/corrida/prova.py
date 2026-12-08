"""Prova: inscrições, chegadas, penalidades, desclassificações e classificação."""

from .modelo import Atleta, categoria as categoria_de, formatar_tempo, ler_tempo


class Prova:
    def __init__(self, ano: int, tempo_limite: str | None = None) -> None:
        self.ano = ano
        self._limite = None if tempo_limite is None else ler_tempo(tempo_limite)
        self._atletas: dict[int, Atleta] = {}
        self._tempos: dict[int, int] = {}
        self._penalidades: dict[int, int] = {}
        self._desclassificados: set[int] = set()

    def _inscrito(self, numero: int) -> None:
        if numero not in self._atletas:
            raise ValueError(f"número {numero} não inscrito")

    def inscrever(self, atleta: Atleta) -> None:
        if atleta.numero in self._atletas:
            raise ValueError(f"número {atleta.numero} já inscrito")
        self._atletas[atleta.numero] = atleta

    def registrar_chegada(self, numero: int, tempo: str) -> None:
        self._inscrito(numero)
        if numero in self._tempos:
            raise ValueError(f"número {numero} já chegou")
        if numero in self._desclassificados:
            raise ValueError(f"número {numero} desclassificado")
        self._tempos[numero] = ler_tempo(tempo)

    def penalizar(self, numero: int, segundos: int) -> None:
        """Soma `segundos` (> 0) ao tempo final do atleta; vale antes ou depois da chegada."""
        self._inscrito(numero)
        if segundos <= 0:
            raise ValueError("penalidade deve ser positiva")
        self._penalidades[numero] = self._penalidades.get(numero, 0) + segundos

    def desclassificar(self, numero: int) -> None:
        self._inscrito(numero)
        if numero in self._desclassificados:
            raise ValueError(f"número {numero} já desclassificado")
        self._desclassificados.add(numero)

    def atletas(self) -> list[Atleta]:
        """Inscritos em ordem de número."""
        return [self._atletas[n] for n in sorted(self._atletas)]

    def situacao(self, numero: int) -> str:
        """'desclassificado' > 'sem_chegada' > 'acima_do_limite' > 'classificado'."""
        self._inscrito(numero)
        if numero in self._desclassificados:
            return "desclassificado"
        if numero not in self._tempos:
            return "sem_chegada"
        final = self._tempos[numero] + self._penalidades.get(numero, 0)
        if self._limite is not None and final > self._limite:
            return "acima_do_limite"
        return "classificado"

    def classificacao(self, categoria: str | None = None) -> list[tuple[int, Atleta, str]]:
        """(posição, atleta, tempo final) por tempo e número; tempos iguais dividem a posição."""
        alvo = None if categoria is None else categoria.strip().upper()
        chegadas = []
        for numero, segundos in self._tempos.items():
            if self.situacao(numero) != "classificado":
                continue
            if alvo is not None and categoria_de(self._atletas[numero], self.ano) != alvo:
                continue
            chegadas.append((segundos + self._penalidades.get(numero, 0), numero))
        chegadas.sort()
        resultado = []
        posicao = 0
        for i, (segundos, numero) in enumerate(chegadas):
            if i == 0 or segundos != chegadas[i - 1][0]:
                posicao = i + 1
            resultado.append((posicao, self._atletas[numero], formatar_tempo(segundos)))
        return resultado
