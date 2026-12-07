"""Etapa 4: painel que encadeia registros -> disponibilidade -> ranking, e CLI.

python painel.py LOG.csv [--dias 1,5,-3] [--limite N] [--top K]
"""

import argparse
import json
import sys

from disponibilidade import ativos_por_dia, dias_acima, pico
from ranking import mais_emprestados, mais_tempo_emprestado, por_biblioteca
from registros import ler_log


def gerar_painel(linhas, dias: list[int], limite: int = 0, top: int = 3) -> dict:
    """Painel completo; empréstimos viram intervalos (inicio, fim) de 1 cópia.

    O pico de cada biblioteca usa só os intervalos dela; "ultimo_dia" é o maior dia (de saída
    ou devolução) entre os empréstimos aceitos.
    """
    emprestimos, rejeitadas = ler_log(linhas)
    intervalos = [(inicio, fim) for _, _, inicio, fim in emprestimos]
    maximo, dia_maximo = pico(intervalos)
    ativos = []
    for dia in dias:
        ativos.append(ativos_por_dia(intervalos, [dia])[0])
    bibliotecas = por_biblioteca(emprestimos)
    for biblioteca in bibliotecas:
        grupo = [(e[2], e[3]) for e in emprestimos if e[0] == biblioteca]
        bibliotecas[biblioteca]["pico"] = list(pico(grupo))
    ultimo = None
    for e in emprestimos:
        for d in (e[2], e[3]):
            if d is not None and (ultimo is None or d > ultimo):
                ultimo = d
    return {
        "emprestimos": len(emprestimos),
        "rejeitadas": rejeitadas,
        "ativos": ativos,
        "pico": [maximo, dia_maximo],
        "dias_acima": dias_acima(intervalos, limite),
        "top": [[livro, n] for livro, n in mais_emprestados(emprestimos, top)],
        "ultimo_dia": ultimo,
        "top_tempo": [] if ultimo is None else
                     [[livro, d] for livro, d in mais_tempo_emprestado(emprestimos, ultimo, top)],
        "bibliotecas": bibliotecas,
    }


def _dias(texto: str) -> list[int]:
    return [int(p) for p in texto.split(",")] if texto.strip() else []


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Painel de empréstimos.")
    parser.add_argument("log")
    parser.add_argument("--dias", default="")
    parser.add_argument("--limite", type=int, default=0)
    parser.add_argument("--top", type=int, default=3)
    args = parser.parse_args(argv)
    try:
        with open(args.log, encoding="utf-8-sig") as f:
            linhas = f.read().splitlines()
        painel = gerar_painel(linhas, _dias(args.dias), args.limite, args.top)
    except (OSError, ValueError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    print(json.dumps(painel, ensure_ascii=False))
    return 1 if painel["rejeitadas"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
