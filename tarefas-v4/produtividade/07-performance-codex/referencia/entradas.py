"""Ingestão de movimentações por canal."""

import csv
from decimal import Decimal
from io import StringIO
import re
from typing import TypedDict


class ConsultaCanal(TypedDict):
    id: str
    canal: str
    janela: tuple


class ContagemCanal(TypedDict):
    id: str
    canal: str
    contagem: int


COLUNAS = ['canal', 'instante']
INSTANTE_ASCII = re.compile(r'-?[0-9]+')


def _ler_linha(linha: list[str]) -> tuple[str, int]:
    if len(linha) != len(COLUNAS):
        raise ValueError('largura inválida')

    canal, instante = (campo.strip() for campo in linha)
    if not canal:
        raise ValueError('canal vazio')
    if not INSTANTE_ASCII.fullmatch(instante):
        raise ValueError('instante inválido')

    return canal, int(Decimal(instante))


def ler_eventos(texto: str) -> dict[str, list[int]]:
    """Agrupe a entrada sem ordenar nem descartar repetições."""
    leitor = csv.reader(StringIO(texto, newline=''), strict=True)
    eventos: dict[str, list[int]] = {}

    try:
        if next(leitor, None) != COLUNAS:
            raise ValueError('cabeçalho inválido')

        for linha in leitor:
            canal, instante = _ler_linha(linha)
            eventos.setdefault(canal, []).append(instante)
    except csv.Error as erro:
        raise ValueError('CSV inválido') from erro

    return eventos
