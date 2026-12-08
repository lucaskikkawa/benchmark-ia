"""Converta linhas de CSV em registros prontos para a conciliação."""

import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from io import StringIO
import re
from unicodedata import normalize


COLUNAS = ('id', 'data', 'categoria', 'tipo', 'centavos')
DATA_ISO = re.compile(r'[0-9]{4}-[0-9]{2}-[0-9]{2}')
DIGITOS = re.compile(r'[0-9]+')
ESPACOS = re.compile(r' +')


@dataclass(frozen=True)
class Lancamento:
    id: str
    data: date
    categoria: str
    tipo: str
    centavos: int
    alvo: str | None = None


def _categoria(valor: str) -> str:
    return normalize('NFC', ESPACOS.sub(' ', valor))


def _tipo(valor: str) -> tuple[str, str | None] | None:
    if valor in ('credito', 'debito'):
        return valor, None

    prefixo, _, alvo = valor.partition(':')
    if prefixo in ('estorno', 'estorno_parcial') and alvo:
        return prefixo, alvo

    return None


def _data(valor: str) -> date | None:
    if not DATA_ISO.fullmatch(valor):
        return None
    try:
        return date.fromisoformat(valor)
    except ValueError:
        return None


def _centavos(valor: str) -> int | None:
    if not DIGITOS.fullmatch(valor):
        return None
    # Decimal evita o limite de dígitos da conversão direta de str para int.
    centavos = int(Decimal(valor))
    return centavos if centavos > 0 else None


def _interpretar(linha: list[str]) -> Lancamento | None:
    if len(linha) != len(COLUNAS):
        return None

    identificador, dia, categoria, tipo, valor = (campo.strip() for campo in linha)
    if not identificador or not categoria:
        return None

    data = _data(dia)
    operacao = _tipo(tipo)
    centavos = _centavos(valor)
    if data is None or operacao is None or centavos is None:
        return None

    nome, alvo = operacao
    return Lancamento(identificador, data, _categoria(categoria), nome, centavos, alvo)


def ler(csv_texto: str) -> list[Lancamento]:
    """Valide o cabeçalho e mantenha as linhas sintaticamente válidas."""
    leitor = csv.reader(StringIO(csv_texto, newline=''))
    cabecalho = next(leitor, None)
    if cabecalho is None:
        return []
    if tuple(cabecalho) != COLUNAS:
        raise ValueError('cabeçalho inválido')

    lancamentos = []
    for linha in leitor:
        lancamento = _interpretar(linha)
        if lancamento is not None:
            lancamentos.append(lancamento)

    return lancamentos
