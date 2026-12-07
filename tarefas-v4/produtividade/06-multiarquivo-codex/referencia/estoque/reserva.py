"""Consumo e devolução de unidades em um índice já ordenado."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import NotRequired, TypedDict

from .lotes import Indice, Lote


class Parte(TypedDict):
    lote: str
    quantidade: int


@dataclass(frozen=True)
class _Alocacao:
    lote: Lote
    quantidade: int

    def aplicar(self) -> None:
        self.lote['quantidade'] -= self.quantidade

    def parte(self) -> Parte:
        return {
            'lote': self.lote['lote'],
            'quantidade': self.quantidade,
        }


def _elegiveis(lotes: Iterable[Lote], a_partir: str | None) -> Iterable[Lote]:
    for lote in lotes:
        if lote.get('bloqueado', False):
            continue
        if a_partir is not None and lote['validade'] < a_partir:
            continue
        yield lote


def _planejar_consumo(
    lotes: Iterable[Lote],
    quantidade: int,
    lote_unico: bool,
) -> list[_Alocacao] | None:
    restante = quantidade
    alocacoes = []
    for lote in lotes:
        saldo = lote['quantidade']
        if not saldo or (lote_unico and saldo < restante):
            continue
        if saldo > restante and not lote.get('fracionavel', True):
            continue

        retirada = min(saldo, restante)
        alocacoes.append(_Alocacao(lote, retirada))
        restante -= retirada

        if restante == 0:
            return alocacoes

    return None


def reservar(
    indice: Indice,
    sku: str,
    quantidade: int,
    *,
    a_partir: str | None = None,
    lote_unico: bool = False,
) -> list[Parte] | None:
    """Aplique apenas planos completos, sem modificar lotes pulados."""
    lotes = _elegiveis(indice.get(sku, ()), a_partir)
    alocacoes = _planejar_consumo(lotes, quantidade, lote_unico)
    if alocacoes is None:
        return None

    for alocacao in alocacoes:
        alocacao.aplicar()

    return [alocacao.parte() for alocacao in alocacoes]


def devolver(indice: Indice, sku: str, partes: Iterable[Parte]) -> None:
    """Reponha exatamente os lotes consumidos por uma reserva válida."""
    por_codigo = {lote['lote']: lote for lote in indice[sku]}
    for parte in partes:
        por_codigo[parte['lote']]['quantidade'] += parte['quantidade']


def redimensionar(
    indice: Indice,
    sku: str,
    partes: Iterable[Parte],
    quantidade: int,
    *,
    a_partir: str | None = None,
    lote_unico: bool = False,
) -> list[Parte] | None:
    """Libere a reserva antiga apenas no estado que está sendo avaliado."""
    originais = indice[sku]
    provisoria = {sku: [lote.copy() for lote in originais]}
    devolver(provisoria, sku, partes)
    novas = reservar(provisoria, sku, quantidade, a_partir=a_partir, lote_unico=lote_unico)
    if novas is None:
        return None

    for original, atualizado in zip(originais, provisoria[sku]):
        original['quantidade'] = atualizado['quantidade']
    return novas


class PedidoRecomposicao(TypedDict):
    sku: str
    quantidade: int
    a_partir: NotRequired[str | None]
    lote_unico: NotRequired[bool]


def recompor(
    indice: Indice, antigas: list[tuple[str, list[Parte]]], novas: list[PedidoRecomposicao]
) -> list[list[Parte]] | None:
    """Reponha todas as partes da troca antes de testar as novas reservas."""
    afetados = {sku for sku, _ in antigas} | {pedido['sku'] for pedido in novas}
    provisoria = {sku: [lote.copy() for lote in indice[sku]] for sku in afetados if sku in indice}
    for sku, partes in antigas:
        devolver(provisoria, sku, partes)

    resultados = []
    for pedido in novas:
        partes = reservar(provisoria, pedido['sku'], pedido['quantidade'],
                          a_partir=pedido.get('a_partir'), lote_unico=pedido.get('lote_unico', False))
        if partes is None:
            return None
        resultados.append(partes)

    for sku, lotes in provisoria.items():
        for original, atualizado in zip(indice[sku], lotes):
            original['quantidade'] = atualizado['quantidade']
    return resultados
