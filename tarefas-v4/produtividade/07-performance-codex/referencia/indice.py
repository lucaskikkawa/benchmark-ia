"""Índice imutável de frequências para intervalos com filtros combináveis."""

from bisect import bisect_left, bisect_right
from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class _Consulta:
    inicio: int
    fim: int
    resto: int | None
    distintos: bool
    excluir_fim: bool

    @classmethod
    def interpretar(cls, janela: tuple) -> '_Consulta':
        tamanho = len(janela)
        if tamanho == 2:
            inicio, fim = janela
            return cls(inicio, fim, None, False, False)

        if tamanho not in (4, 5):
            raise ValueError('formato de janela inválido')

        inicio, fim, resto, distintos = janela[:4]
        if resto is not None and resto not in range(4):
            raise ValueError('resto inválido')
        excluir_fim = tamanho == 5 and janela[4]
        return cls(inicio, fim, resto, distintos, excluir_fim)


def _separar(valores: Iterable[int]) -> tuple[list[int], ...]:
    classes: tuple[list[int], ...] = ([], [], [], [])
    for instante in valores:
        classes[instante % 4].append(instante)
    return classes


class IndiceInstantes:
    def __init__(self, instantes: Iterable[int]):
        todos = sorted(instantes)
        distintos = list(dict.fromkeys(todos))
        self._todos = todos
        self._distintos = distintos
        self._classes = _separar(todos)
        self._classes_distintas = _separar(distintos)

    def _serie(self, consulta: _Consulta) -> list[int]:
        if consulta.resto is None:
            return self._distintos if consulta.distintos else self._todos

        classes = self._classes_distintas if consulta.distintos else self._classes
        return classes[consulta.resto]

    def contar(self, janela: tuple) -> int:
        """Resolva os dois pontos de corte depois de selecionar a série."""
        consulta = _Consulta.interpretar(janela)
        return self._contar(consulta)

    def _contar(self, consulta: _Consulta) -> int:
        if consulta.inicio > consulta.fim:
            return 0

        serie = self._serie(consulta)
        inicio = bisect_left(serie, consulta.inicio)
        limite_direito = bisect_left if consulta.excluir_fim else bisect_right
        fim = limite_direito(serie, consulta.fim)

        return fim - inicio


    def comparar(self, antes: tuple, depois: tuple) -> dict[str, int]:
        anterior = _Consulta.interpretar(antes)
        atual = _Consulta.interpretar(depois)
        if (anterior.resto, anterior.distintos) != (atual.resto, atual.distintos):
            raise ValueError('filtros de comparação incompatíveis')

        inicio = max(anterior.inicio, atual.inicio)
        fim = min(anterior.fim, atual.fim)
        excluir_fim = any(q.fim == fim and q.excluir_fim for q in (anterior, atual))
        comuns = self._contar(_Consulta(inicio, fim, anterior.resto, anterior.distintos, excluir_fim))
        total_anterior = self._contar(anterior)
        total_atual = self._contar(atual)
        return {
            'antes': total_anterior,
            'depois': total_atual,
            'comuns': comuns,
            'entraram': total_atual - comuns,
            'sairam': total_anterior - comuns,
        }
