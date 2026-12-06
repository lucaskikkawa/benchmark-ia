"""CLI do acervo de uma biblioteca: livros e empréstimos persistidos em JSON."""

import argparse
import json
import os
import sys


class ErroRegra(Exception):
    """Violação de regra de negócio (código de saída 1)."""


def carregar(caminho: str) -> dict:
    if not os.path.exists(caminho):
        return {"livros": {}}
    try:
        with open(caminho, encoding="utf-8") as f:
            dados = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        raise ErroRegra(f"arquivo inválido: {e}") from e
    if not isinstance(dados, dict) or not isinstance(dados.get("livros"), dict):
        raise ErroRegra("arquivo inválido: formato desconhecido")
    return dados


def salvar(caminho: str, dados: dict) -> None:
    temporario = caminho + ".tmp"
    with open(temporario, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)
    os.replace(temporario, caminho)


def texto(valor: str, nome: str) -> str:
    valor = valor.strip()
    if not valor:
        raise ErroRegra(f"{nome} não pode ser vazio")
    return valor


def livro_existente(dados: dict, isbn: str) -> dict:
    livro = dados["livros"].get(isbn)
    if livro is None:
        raise ErroRegra(f"ISBN {isbn} não encontrado")
    return livro


def cmd_adicionar(dados: dict, args) -> bool:
    isbn = texto(args.isbn, "isbn")
    if isbn in dados["livros"]:
        raise ErroRegra(f"ISBN {isbn} já cadastrado")
    dados["livros"][isbn] = {"titulo": texto(args.titulo, "titulo"), "autor": texto(args.autor, "autor"),
                             "usuario": None}
    print(f"livro {isbn} adicionado")
    return True


def cmd_emprestar(dados: dict, args) -> bool:
    livro = livro_existente(dados, texto(args.isbn, "isbn"))
    usuario = texto(args.usuario, "usuario")
    if livro["usuario"] is not None:
        raise ErroRegra("livro já emprestado")
    livro["usuario"] = usuario
    return True


def cmd_devolver(dados: dict, args) -> bool:
    livro = livro_existente(dados, texto(args.isbn, "isbn"))
    if livro["usuario"] is None:
        raise ErroRegra("livro não está emprestado")
    livro["usuario"] = None
    return True


def cmd_listar(dados: dict, args) -> bool:
    trecho = args.autor.casefold() if args.autor is not None else None
    itens = sorted(dados["livros"].items(), key=lambda kv: (kv[1]["titulo"], kv[0]))
    for isbn, livro in itens:
        if trecho is not None and trecho not in livro["autor"].casefold():
            continue
        if args.disponiveis and livro["usuario"] is not None:
            continue
        status = "disponivel" if livro["usuario"] is None else f"emprestado:{livro['usuario']}"
        print(f"{isbn};{livro['titulo']};{livro['autor']};{status}")
    return False


def cmd_estatisticas(dados: dict, args) -> bool:
    emprestados = sum(1 for l in dados["livros"].values() if l["usuario"] is not None)
    print(f"total={len(dados['livros'])} emprestados={emprestados}")
    return False


def criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="acervo", description="Acervo de biblioteca em JSON.")
    parser.add_argument("--arquivo", default="acervo.json")
    sub = parser.add_subparsers(dest="comando", required=True)
    p = sub.add_parser("adicionar")
    p.add_argument("--isbn", required=True)
    p.add_argument("--titulo", required=True)
    p.add_argument("--autor", required=True)
    p.set_defaults(funcao=cmd_adicionar)
    p = sub.add_parser("emprestar")
    p.add_argument("--isbn", required=True)
    p.add_argument("--usuario", required=True)
    p.set_defaults(funcao=cmd_emprestar)
    p = sub.add_parser("devolver")
    p.add_argument("--isbn", required=True)
    p.set_defaults(funcao=cmd_devolver)
    p = sub.add_parser("listar")
    p.add_argument("--autor")
    p.add_argument("--disponiveis", action="store_true")
    p.set_defaults(funcao=cmd_listar)
    p = sub.add_parser("estatisticas")
    p.set_defaults(funcao=cmd_estatisticas)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = criar_parser().parse_args(argv)
    try:
        dados = carregar(args.arquivo)
        if args.funcao(dados, args):  # True = houve alteração
            salvar(args.arquivo, dados)
    except ErroRegra as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
