"""Etapa 3: relatório final e CSV."""

from decimal import Decimal


def aproveitamento(pontos: int, jogos: int) -> Decimal:
    raise NotImplementedError


def formas(jogos: list[tuple[str, int, int, str]], limite: int = 5) -> dict[str, str]:
    raise NotImplementedError


def gerar_relatorio(tabela: list[dict], jogos: list[tuple[str, int, int, str]], rebaixados: int = 2) -> dict:
    raise NotImplementedError


def para_csv(relatorio: dict) -> str:
    raise NotImplementedError
