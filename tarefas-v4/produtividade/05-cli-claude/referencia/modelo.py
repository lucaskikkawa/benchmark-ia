"""Camada de modelo: erros, normalização e validação de valores."""

MAX_EMPRESTIMOS_POR_USUARIO = 3


class ErroRegra(Exception):
    """Violação de regra de negócio (código de saída 1)."""


class ErroArquivo(ErroRegra):
    """Arquivo de dados ilegível ou fora do formato (também código de saída 1)."""


def texto_obrigatorio(valor: str, campo: str) -> str:
    """Sem espaços nas pontas; vazio -> ErroRegra."""
    valor = valor.strip()
    if not valor:
        raise ErroRegra(f"{campo} não pode ser vazio")
    return valor


def normalizar_isbn(valor: str) -> str:
    """Sem espaços nas pontas e sem hífens; precisa sobrar ao menos um dígito, só 0-9."""
    isbn = valor.strip().replace("-", "")
    if not isbn or not (isbn.isascii() and isbn.isdigit()):
        raise ErroRegra(f"ISBN inválido: {valor!r}")
    return isbn


def chave_usuario(nome: str) -> str:
    """Identidade do usuário: sem espaços nas pontas e casefold ("  Ana " e "ANA" são a mesma)."""
    return nome.strip().casefold()


def novo_livro(isbn: str, titulo: str, autor: str) -> dict:
    """Registro de livro no formato persistido."""
    return {"isbn": normalizar_isbn(isbn), "titulo": texto_obrigatorio(titulo, "título"),
            "autor": texto_obrigatorio(autor, "autor"), "usuario": None, "fila": []}
