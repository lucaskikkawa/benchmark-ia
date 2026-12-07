"""Calcule a falta e os tetos de compra a partir do cadastro."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import NotRequired, TypedDict


class Item(TypedDict):
    sku: str
    saldo: int
    minimo: int
    em_transito: NotRequired[int]
    multiplo: NotRequired[int]
    teto: NotRequired[int | None]
    maximo_estoque: NotRequired[int | None]
    minimo_compra: NotRequired[int]
    prioridade: NotRequired[int]


class Candidato(TypedDict):
    sku: str
    falta: int
    multiplo: int
    maximo: int | None
    minimo_compra: int
    prioridade: int


@dataclass(frozen=True)
class _Disponibilidade:
    saldo: int
    transito: int

    @property
    def previsto(self) -> int:
        return self.saldo + self.transito

    def necessidade(self, minimo: int) -> int:
        return max(0, minimo - self.previsto)

    def capacidade(self, maximo: int | None) -> int | None:
        return None if maximo is None else max(0, maximo - self.previsto)


def _menor_teto(*tetos: int | None) -> int | None:
    return min((teto for teto in tetos if teto is not None), default=None)


def _configurar(item: Item, teto_por_item: int | None) -> Candidato:
    disponibilidade = _Disponibilidade(item['saldo'], item.get('em_transito', 0))
    espaco = disponibilidade.capacidade(item.get('maximo_estoque'))
    maximo = _menor_teto(teto_por_item, item.get('teto'), espaco)

    return {
        'sku': item['sku'],
        'falta': disponibilidade.necessidade(item['minimo']),
        'multiplo': item.get('multiplo', 1),
        'maximo': maximo,
        'minimo_compra': item.get('minimo_compra', 0),
        'prioridade': item.get('prioridade', 0),
    }


def preparar(itens: Iterable[Item], teto_por_item: int | None = None) -> list[Candidato]:
    """Derive os limites independentes do orçamento sem modificar os itens."""
    return [_configurar(item, teto_por_item) for item in itens]
