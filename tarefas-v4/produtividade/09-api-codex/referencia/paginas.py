"""Seleção de itens e paginação sobre listas prontas."""

from collections.abc import Mapping
from decimal import Decimal
from hashlib import sha256
import json
from typing import TypedDict

from parametros import Consulta, ParametroInvalido, ler_limite


ParEstoque = tuple[str, int]


class Item(TypedDict):
    sku: str
    saldo: int


class Pagina(TypedDict):
    itens: list[Item]
    total: int
    proximo: str | None


def _compativel(sku: str, saldo: int, consulta: Consulta) -> bool:
    if saldo < consulta.minimo:
        return False
    if consulta.maximo is not None and saldo > consulta.maximo:
        return False
    return consulta.prefixo is None or sku.startswith(consulta.prefixo)


def selecionar(estoque: Mapping[str, int], consulta: Consulta) -> list[ParEstoque]:
    """Filtre o estoque sem alterar ordem ou saldos do mapa fornecido."""
    itens = [
        (sku, saldo)
        for sku, saldo in estoque.items()
        if _compativel(sku, saldo, consulta)
    ]

    if consulta.ordem == 'saldo':
        itens.sort(key=lambda item: (-item[1], item[0]))
    elif consulta.ordem == 'menor_saldo':
        itens.sort(key=lambda item: (item[1], item[0]))
    else:
        itens.sort()

    return itens


def _localizar(itens: list[ParEstoque], cursor: str, nome: str) -> int:
    for posicao, (sku, _) in enumerate(itens):
        if sku == cursor:
            return posicao

    raise ParametroInvalido(nome)


def paginar(itens: list[ParEstoque], consulta: Consulta) -> Pagina:
    """Consuma o cursor na ordem recebida e limite a página depois dele."""
    inicio = 0 if consulta.depois is None else _localizar(itens, consulta.depois, 'depois') + 1
    limite = ler_limite(consulta.limites)
    total = len(itens)
    fim = total if limite is None else min(total, inicio + limite)
    trecho = itens[inicio:fim]
    proximo = trecho[-1][0] if trecho and fim < total else None

    return {
        'itens': [{'sku': sku, 'saldo': saldo} for sku, saldo in trecho],
        'total': total,
        'proximo': proximo,
    }


def assinar_itens(itens: list[ParEstoque]) -> str:
    """Identifique o resultado filtrado inteiro, independente do tamanho da página."""
    pares = [[sku, str(Decimal(saldo))] for sku, saldo in itens]
    dados = json.dumps(pares, separators=(',', ':'), ensure_ascii=True).encode('utf-8')
    return sha256(dados).hexdigest()


class PaginaReversa(Pagina):
    anterior: str | None


def paginar_reverso(itens: list[ParEstoque], consulta: Consulta) -> PaginaReversa:
    if consulta.antes is None or consulta.depois is not None:
        raise ParametroInvalido('antes')
    fim = _localizar(itens, consulta.antes, 'antes')
    limite = ler_limite(consulta.limites)
    inicio = 0 if limite is None else max(0, fim - limite)
    trecho = itens[inicio:fim]
    return {
        'itens': [{'sku': sku, 'saldo': saldo} for sku, saldo in trecho],
        'total': len(itens),
        'anterior': trecho[0][0] if trecho and inicio > 0 else None,
        'proximo': trecho[-1][0] if trecho else None,
    }
