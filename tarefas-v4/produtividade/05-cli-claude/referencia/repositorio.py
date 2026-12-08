"""Camada de persistência: lê e grava o acervo em JSON, validando o formato."""

import json
import os

from modelo import ErroArquivo

VERSAO = 1


def estado_vazio() -> dict:
    return {"versao": VERSAO, "livros": []}


def _livro_valido(livro: object) -> bool:
    if not isinstance(livro, dict) or set(livro) != {"isbn", "titulo", "autor", "usuario", "fila"}:
        return False
    isbn, usuario, fila = livro["isbn"], livro["usuario"], livro["fila"]
    return (isinstance(isbn, str) and isbn.isascii() and isbn.isdigit()
            and all(isinstance(livro[c], str) and livro[c].strip() for c in ("titulo", "autor"))
            and (usuario is None or (isinstance(usuario, str) and usuario.strip() != ""))
            and isinstance(fila, list) and all(isinstance(u, str) and u.strip() for u in fila)
            and (usuario is not None or not fila))


def validar(dados: object) -> dict:
    """Devolve `dados` se estiver no formato do programa; senão ErroArquivo."""
    if not isinstance(dados, dict) or dados.get("versao") != VERSAO or set(dados) != {"versao", "livros"}:
        raise ErroArquivo("arquivo inválido: formato desconhecido")
    livros = dados["livros"]
    if not isinstance(livros, list) or not all(_livro_valido(l) for l in livros):
        raise ErroArquivo("arquivo inválido: livro fora do formato")
    if len({l["isbn"] for l in livros}) != len(livros):
        raise ErroArquivo("arquivo inválido: ISBN repetido")
    return dados


def carregar(caminho: str) -> dict:
    """Arquivo inexistente -> estado vazio; ilegível ou fora do formato -> ErroArquivo."""
    if not os.path.exists(caminho):
        return estado_vazio()
    try:
        with open(caminho, encoding="utf-8") as f:
            dados = json.load(f)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ErroArquivo(f"arquivo inválido: {e}") from e
    return validar(dados)


def serializar(estado: dict) -> str:
    """Forma canônica: livros ordenados por ISBN, chaves ordenadas, indent 2, UTF-8 legível."""
    canonico = {"versao": VERSAO, "livros": sorted(estado["livros"], key=lambda l: l["isbn"])}
    return json.dumps(canonico, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def salvar(caminho: str, estado: dict) -> None:
    """Grava de forma atômica (arquivo temporário + os.replace)."""
    temporario = caminho + ".tmp"
    with open(temporario, "w", encoding="utf-8") as f:
        f.write(serializar(estado))
    os.replace(temporario, caminho)
