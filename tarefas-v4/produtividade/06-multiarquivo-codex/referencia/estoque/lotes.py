"""Modelo e índice de lotes por SKU."""

from collections.abc import Iterable
from typing import NotRequired, TypedDict


class Lote(TypedDict):
    sku: str
    lote: str
    validade: str
    quantidade: int
    prioridade: NotRequired[int]
    bloqueado: NotRequired[bool]
    fracionavel: NotRequired[bool]


Indice = dict[str, list[Lote]]


def _ordem(lote: Lote) -> tuple[str, int, str]:
    return (
        lote['validade'],
        -lote.get('prioridade', 0),
        lote['lote'],
    )


def indexar(lotes: Iterable[Lote]) -> Indice:
    """Agrupe cópias dos lotes e preserve identidade e configuração."""
    indice: Indice = {}
    for lote in lotes:
        sku = lote['sku']
        registro = lote.copy()
        indice.setdefault(sku, []).append(registro)

    for grupo in indice.values():
        grupo.sort(key=_ordem)

    return indice


def saldos(indice: Indice) -> dict[str, int]:
    """Some o saldo físico, independentemente da elegibilidade para reserva."""
    return {
        sku: sum(lote['quantidade'] for lote in grupo)
        for sku, grupo in indice.items()
    }
