"""CLI: python cli.py COMANDOS.txt — imprime as respostas de comandos.processar, uma por linha.

Código de saída: 0; 1 se alguma resposta começa com "ERRO"; 2 se o arquivo não pode ser lido
(mensagem no stderr, nada no stdout).
"""

import sys

import comandos


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("uso: python cli.py COMANDOS.txt", file=sys.stderr)
        return 2
    try:
        with open(argv[0], encoding="utf-8-sig") as f:
            linhas = f.read().splitlines()
    except OSError as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    respostas = comandos.processar(linhas)
    for resposta in respostas:
        print(resposta)
    return 1 if any(r.startswith("ERRO") for r in respostas) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
