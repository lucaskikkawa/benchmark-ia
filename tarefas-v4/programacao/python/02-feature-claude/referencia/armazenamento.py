"""Persistência do estado da biblioteca em JSON (formato versão 2, lê também a versão 1)."""

import json
import os

from biblioteca import Biblioteca

VERSAO = 2


class ArquivoInvalido(ValueError):
    """Arquivo ilegível ou fora do formato."""


def _lista_de_nomes(valor) -> bool:
    return isinstance(valor, list) and all(isinstance(u, str) and u for u in valor)


def _validar(dados) -> dict:
    """Confere o formato v1 ({"versao": 1, "livros": {isbn: {"exemplares", "emprestimos"}}}) ou
    v2 (+ "dia" na raiz e "fila", "prioritarios", "separados" em cada livro)."""
    if not isinstance(dados, dict) or dados.get("versao") not in (1, 2) or not isinstance(dados.get("livros"), dict):
        raise ArquivoInvalido("formato desconhecido")
    v2 = dados["versao"] == 2
    if v2 and (type(dados.get("dia")) is not int or dados["dia"] < 0):
        raise ArquivoInvalido("dia inválido")
    for livro in dados["livros"].values():
        if not isinstance(livro, dict) or type(livro.get("exemplares")) is not int \
                or not _lista_de_nomes(livro.get("emprestimos")):
            raise ArquivoInvalido("livro inválido")
        if v2 and not (_lista_de_nomes(livro.get("fila")) and _lista_de_nomes(livro.get("prioritarios"))
                       and isinstance(livro.get("separados"), dict)
                       and all(type(d) is int for d in livro["separados"].values())):
            raise ArquivoInvalido("reservas inválidas")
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
    """Grava SEMPRE no formato v2 (sort_keys, indent 2), de forma atômica."""
    dados = {"versao": VERSAO, **biblioteca.exportar()}
    temporario = caminho + ".tmp"
    with open(temporario, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2, sort_keys=True)
    os.replace(temporario, caminho)
