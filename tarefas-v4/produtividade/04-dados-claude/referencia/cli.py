"""Etapa 4: linha de comando — python cli.py CATALOGO VENDAS [--cupons ARQ] [--formato json|csv] [--saida ARQ]."""

import argparse
import json
import sys

from catalogo import carregar_catalogo, carregar_cupons
from relatorio import montar_relatorio, para_csv
from vendas import processar_vendas


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Relatório de vendas da bilheteria.")
    parser.add_argument("catalogo")
    parser.add_argument("vendas")
    parser.add_argument("--cupons")
    parser.add_argument("--formato", choices=("json", "csv"), default="json")
    parser.add_argument("--saida")
    args = parser.parse_args(argv)
    try:
        catalogo = carregar_catalogo(args.catalogo)
        cupons = carregar_cupons(args.cupons) if args.cupons else None
        relatorio = montar_relatorio(catalogo, processar_vendas(args.vendas, catalogo, cupons))
    except (OSError, ValueError) as erro:
        print(f"erro: {erro}", file=sys.stderr)
        return 2
    if args.formato == "csv":
        texto = para_csv(relatorio)
    else:
        texto = json.dumps(relatorio, ensure_ascii=False, indent=2) + "\n"
    if args.saida:
        with open(args.saida, "w", encoding="utf-8", newline="") as saida:
            saida.write(texto)
    else:
        sys.stdout.write(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
