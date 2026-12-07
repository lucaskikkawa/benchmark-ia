"""Etapa 4: linha de comando que encadeia placares -> tabela -> relatório."""

import sys


def executar(caminho_partidas: str, caminho_punicoes: str | None = None, rebaixados: int = 2) -> dict:
    raise NotImplementedError


def main(argv: list[str]) -> int:
    raise NotImplementedError


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
