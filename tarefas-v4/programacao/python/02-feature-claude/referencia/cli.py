"""CLI da biblioteca: python cli.py [--arquivo ARQ] <comando> [opções]."""

import argparse
import json
import sys

from armazenamento import carregar, salvar
from biblioteca import LivroDesconhecido, LivroIndisponivel

ALTERAM = {"adicionar", "emprestar", "devolver", "reservar", "cancelar", "passar-dia"}


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Biblioteca com fila de reservas.")
    p.add_argument("--arquivo", default="biblioteca.json")
    sub = p.add_subparsers(dest="comando", required=True)
    s = sub.add_parser("adicionar")
    s.add_argument("--isbn", required=True)
    s.add_argument("--quantidade", type=int, default=1)
    for nome in ("emprestar", "devolver", "reservar", "cancelar"):
        s = sub.add_parser(nome)
        s.add_argument("--isbn", required=True)
        s.add_argument("--usuario", required=True)
        if nome == "reservar":
            s.add_argument("--prioritario", action="store_true")
    sub.add_parser("fila").add_argument("--isbn", required=True)
    sub.add_parser("passar-dia").add_argument("--dias", type=int, default=1)
    sub.add_parser("situacao").add_argument("--isbn")
    return p


def situacao(biblioteca, isbn: str | None) -> dict:
    """{isbn: {"disponiveis", "emprestados", "fila", "separados"}} (todos os ISBNs ou só um)."""
    estado = biblioteca.exportar()["livros"]
    if isbn is not None:
        biblioteca.disponiveis(isbn)  # LivroDesconhecido se não existe
        estado = {isbn: estado[isbn]}
    return {i: {"disponiveis": biblioteca.disponiveis(i), "emprestados": len(l["emprestimos"]),
                "fila": l["fila"], "separados": sorted(l["separados"])} for i, l in estado.items()}


def executar(args, b) -> list[str]:
    if args.comando == "adicionar":
        b.adicionar_exemplares(args.isbn, args.quantidade)
    elif args.comando == "emprestar":
        b.emprestar(args.isbn, args.usuario)
    elif args.comando == "devolver":
        b.devolver(args.isbn, args.usuario)
    elif args.comando == "reservar":
        return [str(b.reservar(args.isbn, args.usuario, args.prioritario))]
    elif args.comando == "cancelar":
        b.cancelar_reserva(args.isbn, args.usuario)
    elif args.comando == "fila":
        separados = set(b.exportar()["livros"].get(args.isbn, {}).get("separados", {}))
        return [u + (" (separado)" if u in separados else "") for u in b.fila(args.isbn)]
    elif args.comando == "passar-dia":
        b.passar_dia(args.dias)
    else:
        return [json.dumps(situacao(b, args.isbn), ensure_ascii=False, sort_keys=True)]
    return []


def main(argv: list[str]) -> int:
    args = _parser().parse_args(argv)
    try:
        b = carregar(args.arquivo)
        linhas = executar(args, b)
        if args.comando in ALTERAM:
            salvar(args.arquivo, b)
    except (ValueError, TypeError, LivroDesconhecido, LivroIndisponivel) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    for linha in linhas:
        print(linha)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
