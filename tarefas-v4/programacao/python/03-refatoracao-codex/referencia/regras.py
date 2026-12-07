"""Regras de abertura e fechamento sem responsabilidades de busca."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date


DIAS_UTEIS = (0, 1, 2, 3, 4)


def _semana(dias: Iterable[int]) -> frozenset[int]:
    habilitados = frozenset(dias)
    if not habilitados:
        raise ValueError('habilite pelo menos um dia')

    if not habilitados.issubset(range(7)):
        raise ValueError('dia da semana fora da faixa')

    return habilitados


@dataclass(frozen=True, init=False)
class DiasColeta:
    _dias_da_semana: frozenset[int]
    _feriados: frozenset[date]
    _aberturas: frozenset[date]
    _fechamentos: frozenset[date]

    def __init__(
        self,
        dias_semana: Iterable[int] = DIAS_UTEIS,
        feriados: Iterable[date] = (),
        *,
        aberturas: Iterable[date] = (),
        fechamentos: Iterable[date] = (),
    ) -> None:
        object.__setattr__(self, '_dias_da_semana', _semana(dias_semana))
        object.__setattr__(self, '_feriados', frozenset(feriados))
        object.__setattr__(self, '_aberturas', frozenset(aberturas))
        object.__setattr__(self, '_fechamentos', frozenset(fechamentos))

    def disponivel(self, dia: date) -> bool:
        """Escalone exceções de data antes da configuração semanal."""
        if dia in self._fechamentos:
            return False
        if dia in self._aberturas:
            return True

        return dia.weekday() in self._dias_da_semana and dia not in self._feriados
