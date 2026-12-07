"""CLI do acervo: python acervo.py [--arquivo CAMINHO] <comando> [opções]."""

import argparse
import sys

import operacoes
import repositorio
from modelo import ErroArquivo, ErroRegra

ALTERAM = {"adicionar", "emprestar", "reservar", "cancelar", "devolver", "remover", "lote"}


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Acervo da biblioteca de bairro.")
    p.add_argument("--arquivo", default="acervo.json")
    sub = p.add_subparsers(dest="comando", required=True)
    s = sub.add_parser("adicionar")
    for opcao in ("--isbn", "--titulo", "--autor"):
        s.add_argument(opcao, required=True)
    for nome in ("emprestar", "reservar", "cancelar"):
        s = sub.add_parser(nome)
        s.add_argument("--isbn", required=True)
        s.add_argument("--usuario", required=True)
    for nome in ("devolver", "remover"):
        sub.add_parser(nome).add_argument("--isbn", required=True)
    s = sub.add_parser("listar")
    s.add_argument("--autor")
    s.add_argument("--disponiveis", action="store_true")
    s.add_argument("--usuario")
    sub.add_parser("estatisticas")
    sub.add_parser("lote").add_argument("lote")
    return p


def executar(args: argparse.Namespace, estado: dict) -> list[str]:
    """Aplica o comando ao estado e devolve as linhas a imprimir."""
    if args.comando == "adicionar":
        livro = operacoes.adicionar(estado, args.isbn, args.titulo, args.autor)
        return [f"adicionado {livro['isbn']}"]
    if args.comando == "emprestar":
        operacoes.emprestar(estado, args.isbn, args.usuario)
        return ["emprestado"]
    if args.comando == "reservar":
        return [f"posição na fila: {operacoes.reservar(estado, args.isbn, args.usuario)}"]
    if args.comando == "cancelar":
        return [f"fila: {operacoes.cancelar_reserva(estado, args.isbn, args.usuario)}"]
    if args.comando == "lote":
        try:
            with open(args.lote, encoding="utf-8") as f:
                linhas = f.read().splitlines()
        except OSError as e:
            raise ErroArquivo(f"lote ilegível: {e}") from e
        return [f"aplicadas={operacoes.aplicar_lote(estado, linhas)}"]
    if args.comando == "devolver":
        novo = operacoes.devolver(estado, args.isbn)
        return ["disponível" if novo is None else f"emprestado para {novo}"]
    if args.comando == "remover":
        operacoes.remover(estado, args.isbn)
        return ["removido"]
    if args.comando == "listar":
        return operacoes.listar(estado, args.autor, args.disponiveis, args.usuario)
    e = operacoes.estatisticas(estado)
    return [f"total={e['total']} emprestados={e['emprestados']} usuarios={e['usuarios']} reservas={e['reservas']}"]


def main(argv: list[str]) -> int:
    args = _parser().parse_args(argv)  # erro de uso: argparse sai com código 2
    try:
        estado = repositorio.carregar(args.arquivo)
        linhas = executar(args, estado)
        if args.comando in ALTERAM:
            repositorio.salvar(args.arquivo, estado)
    except ErroRegra as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    for linha in linhas:
        print(linha)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
