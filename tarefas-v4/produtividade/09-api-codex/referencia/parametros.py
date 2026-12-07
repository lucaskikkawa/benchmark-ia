"""Contratos e validação da query pública de estoque."""

from dataclasses import dataclass
from decimal import Decimal
import re
from urllib.parse import parse_qs


_DIGITOS = r'[0-9]+'
_SKU = r'[A-Za-z0-9_-]+'
_ORDENS = r'sku|saldo|menor_saldo'


class ParametroInvalido(ValueError):
    def __init__(self, nome: str):
        super().__init__(nome)
        self.nome = nome


@dataclass(frozen=True)
class Consulta:
    minimo: int = 0
    maximo: int | None = None
    ordem: str = 'sku'
    prefixo: str | None = None
    depois: str | None = None
    limites: tuple[str, ...] = ()
    antes: str | None = None


def _unico(nome: str, valores: tuple[str, ...], padrao: str) -> str | None:
    if not valores:
        return None
    if len(valores) != 1 or not re.fullmatch(padrao, valores[0]):
        raise ParametroInvalido(nome)
    return valores[0]


def _numero(nome: str, valores: tuple[str, ...]) -> int | None:
    valor = _unico(nome, valores, _DIGITOS)
    return None if valor is None else int(Decimal(valor))


def ler_limite(limites: tuple[str, ...]) -> int | None:
    """Valide o limite só depois que a seleção tiver resolvido o cursor."""
    return _numero('limite', limites)


def ler_query(query: str) -> Consulta:
    """Decodifique a URL e preserve a precedência dos filtros."""
    parametros = parse_qs(query, keep_blank_values=True)

    def ocorrencias(nome):
        return tuple(parametros.get(nome, ()))

    minimo = _numero('minimo', ocorrencias('minimo')) or 0
    maximo = _numero('maximo', ocorrencias('maximo'))
    if maximo is not None and maximo < minimo:
        raise ParametroInvalido('maximo')

    ordem = _unico('ordem', ocorrencias('ordem'), _ORDENS)
    prefixo = _unico('prefixo', ocorrencias('prefixo'), _SKU)
    depois = _unico('depois', ocorrencias('depois'), _SKU)
    antes = _unico('antes', ocorrencias('antes'), _SKU)
    if antes is not None and depois is not None:
        raise ParametroInvalido('antes')

    return Consulta(
        minimo=minimo,
        maximo=maximo,
        ordem=ordem or 'sku',
        prefixo=prefixo,
        depois=depois,
        limites=ocorrencias('limite'),
        antes=antes,
    )


def ler_retrato(query: str) -> str | None:
    parametros = parse_qs(query, keep_blank_values=True)
    return _unico('retrato', tuple(parametros.get('retrato', ())), r'[0-9a-f]{64}')
