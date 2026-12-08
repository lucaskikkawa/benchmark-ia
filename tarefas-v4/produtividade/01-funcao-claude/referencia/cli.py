"""Etapa 4: linha de comando que encadeia placares -> tabela -> relatório."""

import argparse
import json
import sys

from placares import ErroEntrada, ler_placares, ler_punicoes
from relatorio import gerar_relatorio, para_csv
from tabela import montar_tabela


def _ler_texto(caminho: str) -> str:
    with open(caminho, encoding="utf-8-sig") as f:
        return f.read()


def _ler_punicoes(caminho: str | None) -> dict[str, int]:
    if not caminho:
        return {}
    try:
        dados = json.loads(_ler_texto(caminho))
    except json.JSONDecodeError as e:
        raise ErroEntrada(f"JSON de punições inválido: {e}") from e
    return ler_punicoes(dados)


def executar(caminho_partidas: str, caminho_punicoes: str | None = None, rebaixados: int = 2) -> dict:
    """Orquestra as três etapas e devolve o relatório."""
    jogos = ler_placares(_ler_texto(caminho_partidas).splitlines())
    punicoes = _ler_punicoes(caminho_punicoes)
    return gerar_relatorio(montar_tabela(jogos, punicoes), jogos, rebaixados)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Tabela de classificação de um campeonato.")
    parser.add_argument("partidas")
    parser.add_argument("--punicoes")
    parser.add_argument("--formato", choices=("json", "csv"), default="json")
    parser.add_argument("--rebaixados", type=int, default=2)
    parser.add_argument("--saida")
    args = parser.parse_args(argv)
    try:
        relatorio = executar(args.partidas, args.punicoes, args.rebaixados)
    except (OSError, ValueError) as e:  # ErroEntrada é ValueError
        print(f"erro: {e}", file=sys.stderr)
        return 2
    if args.formato == "csv":
        texto = para_csv(relatorio)
    else:
        texto = json.dumps(relatorio, ensure_ascii=False) + "\n"
    if args.saida:
        with open(args.saida, "w", encoding="utf-8", newline="") as f:
            f.write(texto)
    else:
        sys.stdout.write(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
