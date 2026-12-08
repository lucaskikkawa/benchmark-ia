"""Fachada para sugestão e relatório de uma remessa."""

from collections.abc import Iterable
import csv
from decimal import Decimal
from io import StringIO
from typing import TypedDict

from alocacao import Decisao, Distribuicao, distribuir, repartir_rodadas
from restricoes import Item, preparar


class Sugestao(TypedDict):
    sku: str
    quantidade: int


class Plano(TypedDict):
    sugestoes: list[Sugestao]
    itens: list[Decisao]
    saldo: int | None
    total: int


def _consolidar(distribuicao: Distribuicao) -> Plano:
    sugestoes: list[Sugestao] = []
    total = 0
    for item in distribuicao['itens']:
        quantidade = item['quantidade']
        if quantidade <= 0:
            continue

        sugestoes.append({
            'sku': item['sku'],
            'quantidade': quantidade,
        })
        total += quantidade

    return {
        'sugestoes': sugestoes,
        'itens': distribuicao['itens'],
        'saldo': distribuicao['saldo'],
        'total': total,
    }


def planejar(
    itens: Iterable[Item],
    teto_por_item: int | None = None,
    *,
    orcamento: int | None = None,
) -> Plano:
    """Derive candidatos, distribua a verba e publique um retrato conciliado."""
    candidatos = preparar(itens, teto_por_item)
    distribuicao = distribuir(candidatos, orcamento)
    return _consolidar(distribuicao)


def sugerir(itens: Iterable[Item], teto_por_item: int | None = None) -> list[Sugestao]:
    """Mantenha a consulta abreviada para quem não usa verba compartilhada."""
    return planejar(itens, teto_por_item)['sugestoes']


def formatar_ordem(sugestoes: Iterable[Sugestao]) -> str:
    """Emita a ordem de compra a partir de quantidades já concedidas."""
    buffer = StringIO(newline='')
    escritor = csv.writer(buffer, lineterminator='\r\n')
    escritor.writerow(('sku', 'quantidade'))
    for sugestao in sugestoes:
        sku = sugestao['sku']
        quantidade = Decimal(sugestao['quantidade'])
        escritor.writerow((sku, quantidade))

    return buffer.getvalue()


def pedido_csv(
    itens: Iterable[Item],
    teto_por_item: int | None = None,
    *,
    orcamento: int | None = None,
) -> str:
    """Gere a ordem diretamente do inventário e suas restrições."""
    plano = planejar(
        itens,
        teto_por_item=teto_por_item,
        orcamento=orcamento,
    )
    return formatar_ordem(plano['sugestoes'])


def planejar_rodadas(
    itens: Iterable[Item],
    orcamentos: Iterable[int],
    teto_por_item: int | None = None,
) -> dict:
    candidatos = preparar(itens, teto_por_item)
    rodadas = repartir_rodadas(candidatos, orcamentos)
    total_por_sku = dict.fromkeys((item['sku'] for item in candidatos), 0)
    planos = []
    for rodada in rodadas:
        planos.append(_consolidar(rodada))
        for decisao in rodada['itens']:
            total_por_sku[decisao['sku']] += decisao['quantidade']

    return {'rodadas': planos, 'total_por_sku': total_por_sku,
            'saldo': planos[-1]['saldo'] if planos else 0}
