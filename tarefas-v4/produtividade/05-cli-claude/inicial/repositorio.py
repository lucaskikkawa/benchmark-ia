"""Camada de persistência: lê e grava o acervo em JSON, validando o formato."""

VERSAO = 1


def estado_vazio() -> dict:
    raise NotImplementedError


def validar(dados: object) -> dict:
    raise NotImplementedError


def carregar(caminho: str) -> dict:
    raise NotImplementedError


def serializar(estado: dict) -> str:
    raise NotImplementedError


def salvar(caminho: str, estado: dict) -> None:
    raise NotImplementedError
