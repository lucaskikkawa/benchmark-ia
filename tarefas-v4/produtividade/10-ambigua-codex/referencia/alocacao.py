"""Distribua o orçamento sem alterar as restrições preparadas."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal, TypedDict

from restricoes import Candidato


Estado = Literal['sem_falta', 'restrito', 'parcial', 'comprado']


class Decisao(TypedDict):
    sku: str
    falta: int
    quantidade: int
    estado: Estado


class Distribuicao(TypedDict):
    itens: list[Decisao]
    saldo: int | None


@dataclass
class _Verba:
    saldo: int | None

    def quantidade_possivel(self, desejada: int, maximo: int | None, multiplo: int) -> int:
        permitido = desejada
        if maximo is not None:
            permitido = min(permitido, maximo)
        if self.saldo is not None:
            permitido = min(permitido, self.saldo)
        return permitido // multiplo * multiplo

    def debitar(self, quantidade: int) -> None:
        if self.saldo is not None:
            self.saldo -= quantidade


def _decidir(candidato: Candidato, verba: _Verba) -> Decisao:
    falta = candidato['falta']
    multiplo = candidato['multiplo']
    desejada = (falta + multiplo - 1) // multiplo * multiplo
    quantidade = verba.quantidade_possivel(desejada, candidato['maximo'], multiplo)

    if falta == 0:
        estado = 'sem_falta'
    elif quantidade == 0 or quantidade < candidato['minimo_compra']:
        estado = 'restrito'
        quantidade = 0
    elif quantidade < desejada:
        estado = 'parcial'
    else:
        estado = 'comprado'

    verba.debitar(quantidade)
    return {
        'sku': candidato['sku'],
        'falta': falta,
        'quantidade': quantidade,
        'estado': estado,
    }


def distribuir(
    candidatos: Iterable[Candidato],
    orcamento: int | None = None,
) -> Distribuicao:
    """Conceda compras em ordem, olhando apenas o saldo ainda disponível."""
    ordenados = sorted(candidatos, key=lambda item: (-item['prioridade'], item['sku']))
    verba = _Verba(orcamento)
    itens = [_decidir(candidato, verba) for candidato in ordenados]
    return {
        'itens': itens,
        'saldo': verba.saldo,
    }


def repartir_rodadas(candidatos: Iterable[Candidato], orcamentos: Iterable[int]) -> list[Distribuicao]:
    """Reutilize a sobra financeira e desconte apenas compras confirmadas."""
    pendentes = {candidato['sku']: candidato.copy() for candidato in candidatos}
    verbas = list(orcamentos)
    if any(type(verba) is not int or verba < 0 for verba in verbas):
        raise ValueError('orçamento de rodada inválido')

    rodadas = []
    saldo = 0
    for verba in verbas:
        distribuicao = distribuir(pendentes.values(), verba + saldo)
        rodadas.append(distribuicao)
        saldo = distribuicao['saldo']

        for decisao in distribuicao['itens']:
            candidato = pendentes[decisao['sku']]
            quantidade = decisao['quantidade']
            candidato['falta'] = max(0, candidato['falta'] - quantidade)
            if candidato['maximo'] is not None:
                candidato['maximo'] -= quantidade

    return rodadas
