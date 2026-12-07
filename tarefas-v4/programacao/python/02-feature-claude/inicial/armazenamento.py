"""Persistência do estado da biblioteca em JSON (formato versão 1)."""

import json
import os

from biblioteca import Biblioteca

VERSAO = 1


class ArquivoInvalido(ValueError):
    """Arquivo ilegível ou fora do formato."""


def _lista_de_nomes(valor) -> bool:
    return isinstance(valor, list) and all(isinstance(u, str) and u for u in valor)


def _validar(dados) -> dict:
    """Confere o formato v1: {"versao": 1, "livros": {isbn: {"exemplares", "emprestimos"}}}."""
    if not isinstance(dados, dict) or dados.get("versao") != 1 or not isinstance(dados.get("livros"), dict):
        raise ArquivoInvalido("formato desconhecido")
    for livro in dados["livros"].values():
        if not isinstance(livro, dict) or type(livro.get("exemplares")) is not int \
                or not _lista_de_nomes(livro.get("emprestimos")):
            raise ArquivoInvalido("livro inválido")
    return dados


def carregar(caminho: str) -> Biblioteca:
    """Arquivo inexistente -> Biblioteca vazia; inválido -> ArquivoInvalido."""
    if not os.path.exists(caminho):
        return Biblioteca()
    try:
        with open(caminho, encoding="utf-8") as f:
            dados = json.load(f)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ArquivoInvalido(str(e)) from e
    return Biblioteca.importar(_validar(dados))


def salvar(caminho: str, biblioteca: Biblioteca) -> None:
    """Grava no formato v1 (sort_keys, indent 2), de forma atômica."""
    dados = {"versao": VERSAO, **biblioteca.exportar()}
    temporario = caminho + ".tmp"
    with open(temporario, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2, sort_keys=True)
    os.replace(temporario, caminho)
