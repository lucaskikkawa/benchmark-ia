"""Regras de negócio sobre o estado em memória."""


def adicionar(estado: dict, isbn: str, titulo: str, autor: str) -> dict:
    raise NotImplementedError


def emprestar(estado: dict, isbn: str, usuario: str) -> None:
    raise NotImplementedError


def reservar(estado: dict, isbn: str, usuario: str) -> int:
    raise NotImplementedError


def devolver(estado: dict, isbn: str) -> str | None:
    raise NotImplementedError


def cancelar_reserva(estado: dict, isbn: str, usuario: str) -> int:
    raise NotImplementedError


def remover(estado: dict, isbn: str) -> None:
    raise NotImplementedError


def listar(estado: dict, autor: str | None = None, disponiveis: bool = False,
           usuario: str | None = None) -> list[str]:
    raise NotImplementedError


def estatisticas(estado: dict) -> dict:
    raise NotImplementedError


def aplicar_lote(estado: dict, linhas: list[str]) -> int:
    raise NotImplementedError
