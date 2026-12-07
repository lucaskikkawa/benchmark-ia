"""Converta o formato externo em registros de estoque completos."""

import csv
from decimal import Decimal
from pathlib import Path
import re
from typing import TypedDict


class Item(TypedDict):
    sku: str
    saldo: int
    minimo: int
    multiplo: int


COLUNAS = ('sku', 'saldo', 'minimo')
COLUNAS_COM_MULTIPLO = (*COLUNAS, 'multiplo')
ALGARISMOS = re.compile(r'[0-9]+')


def inteiro(texto: str) -> int:
    """Leia um inteiro decimal sem sinais ou separadores."""
    if not ALGARISMOS.fullmatch(texto):
        raise ValueError('inteiro inválido')
    return int(Decimal(texto))


def _registro(linha: list[str], tem_multiplo: bool) -> Item:
    largura = 4 if tem_multiplo else 3
    if len(linha) != largura:
        raise ValueError('largura de linha inválida')

    sku, saldo, minimo = linha[:3]
    if not sku or sku != sku.strip() or '\r' in sku or '\n' in sku:
        raise ValueError('SKU inválido')
    multiplo = inteiro(linha[3]) if tem_multiplo else 1
    if multiplo == 0:
        raise ValueError('múltiplo local deve ser positivo')

    return {
        'sku': sku,
        'saldo': inteiro(saldo),
        'minimo': inteiro(minimo),
        'multiplo': multiplo,
    }


def _registros(leitor) -> list[Item]:
    cabecalho = tuple(next(leitor, ()))
    if cabecalho not in (COLUNAS, COLUNAS_COM_MULTIPLO):
        raise ValueError('cabeçalho inválido')

    tem_multiplo = cabecalho == COLUNAS_COM_MULTIPLO
    itens = []
    vistos = set()
    for linha in leitor:
        item = _registro(linha, tem_multiplo)
        sku = item['sku']
        if sku in vistos:
            raise ValueError('SKU repetido')
        vistos.add(sku)
        itens.append(item)

    return itens


def ler_estoque(caminho: str | Path) -> list[Item]:
    """Leia e valide tudo antes de devolver qualquer registro."""
    with Path(caminho).open(encoding='utf-8-sig', newline='') as arquivo:
        try:
            return _registros(csv.reader(arquivo, strict=True))
        except csv.Error as erro:
            raise ValueError('CSV inválido') from erro
