"""Camada de modelo: erros, normalização e validação de valores."""

MAX_EMPRESTIMOS_POR_USUARIO = 3


class ErroRegra(Exception):
    """Violação de regra de negócio (código de saída 1)."""


class ErroArquivo(ErroRegra):
    """Arquivo de dados ilegível ou fora do formato (também código de saída 1)."""


def texto_obrigatorio(valor: str, campo: str) -> str:
    raise NotImplementedError


def normalizar_isbn(valor: str) -> str:
    raise NotImplementedError


def chave_usuario(nome: str) -> str:
    raise NotImplementedError


def novo_livro(isbn: str, titulo: str, autor: str) -> dict:
    raise NotImplementedError
