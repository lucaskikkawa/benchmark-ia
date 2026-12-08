"""Fachada de rateio e fechamento do pedido."""

from collections.abc import Iterable
from typing import TypedDict

from linhas import LinhaPedido, preparar, preparar_grupos
from rateio import distribuir, distribuir_grupos


class LinhaFechada(TypedDict):
    id: str
    valor: int
    desconto: int
    liquido: int


class Fechamento(TypedDict):
    linhas: list[LinhaFechada]
    subtotal: int
    desconto_efetivo: int
    frete_centavos: int
    total: int


def ratear_desconto(
    valores: list[int],
    desconto: int,
    *,
    limites: list[int] | None = None,
    prioridades: list[int] | None = None,
    fixos: list[int] | None = None,
) -> list[int]:
    dados = preparar(
        valores,
        desconto,
        limites=limites,
        prioridades=prioridades,
        fixos=fixos,
    )
    return distribuir(dados)


def _validar_ids(itens: list[LinhaPedido]) -> None:
    vistos = set()
    for item in itens:
        id_ = item.get('id')
        if not isinstance(id_, str) or not id_ or id_ in vistos:
            raise ValueError('ID ausente ou repetido')
        vistos.add(id_)


def _linhas(itens: list[LinhaPedido], descontos: list[int]) -> Iterable[LinhaFechada]:
    for item, desconto in zip(itens, descontos):
        valor = item['valor']
        yield {
            'id': item['id'],
            'valor': valor,
            'desconto': desconto,
            'liquido': valor - desconto,
        }


def fechar_pedido(
    itens: list[LinhaPedido],
    desconto: int,
    *,
    frete_centavos: int = 0,
    tetos_grupo: dict[str, int] | None = None,
) -> Fechamento:
    """Rateie o desconto nas mercadorias e some o frete ao líquido."""
    if type(frete_centavos) is not int or frete_centavos < 0:
        raise ValueError('frete inválido')
    _validar_ids(itens)
    valores = [item['valor'] for item in itens]
    dados = preparar(
        valores,
        desconto,
        limites=[item.get('limite', item['valor']) for item in itens],
        prioridades=[item.get('prioridade', 0) for item in itens],
        fixos=[item.get('fixo', 0) for item in itens],
    )
    if tetos_grupo is None:
        descontos = distribuir(dados)
    else:
        grupos = preparar_grupos(dados, [item.get('grupo') for item in itens], tetos_grupo)
        descontos = distribuir_grupos(dados, grupos)

    subtotal = sum(valores)
    desconto_efetivo = sum(descontos)
    linhas = list(_linhas(itens, descontos))
    return {
        'linhas': linhas,
        'subtotal': subtotal,
        'desconto_efetivo': desconto_efetivo,
        'frete_centavos': frete_centavos,
        'total': subtotal - desconto_efetivo + frete_centavos,
    }
