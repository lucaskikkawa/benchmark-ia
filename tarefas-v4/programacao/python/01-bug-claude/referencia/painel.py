"""Painel das próximas partidas de todas as linhas; CLI:

python painel.py GRADE.txt --agora HH:MM [--n 3] [--cancelamentos ARQ] [--janela HH:MM-HH:MM]
                  [--formato json|texto]
Erros (arquivo, ErroGrade, horário/janela/n inválidos): mensagem no stderr, código 2.
"""

import argparse
import json
import sys

import consultas
from grade import aplicar_cancelamentos, ler_cancelamentos, ler_grade
from relogio import formatar, para_minutos


def montar_painel(grade: dict[str, list[int]], agora: int, n: int = 3,
                  janela: tuple[int, int] | None = None) -> list[dict]:
    """Um item por linha de ônibus: {"linha", "proximas": ["HH:MM", ...], "espera": int | None}
    e, se houver janela (inicio, fim), "intervalo_medio": str com 1 casa ou None.
    Ordem: menor espera primeiro, linhas sem partidas (espera None) no fim; empate pelo código."""
    itens = []
    for codigo, minutos in grade.items():
        item = {"linha": codigo, "proximas": [formatar(m) for m in consultas.proximas(minutos, agora, n)],
                "espera": consultas.espera(minutos, agora)}
        if janela is not None:
            media = consultas.intervalo_medio(minutos, *janela)
            item["intervalo_medio"] = None if media is None else str(media)
        itens.append(item)
    itens.sort(key=lambda i: (i["espera"] is None, i["espera"] or 0, i["linha"]))
    return itens


def para_texto(painel: list[dict]) -> str:
    """Uma linha por item: "<linha>: HH:MM HH:MM (em <espera> min)" ou "<linha>: sem partidas"."""
    linhas = []
    for item in painel:
        if item["espera"] is None:
            linhas.append(f"{item['linha']}: sem partidas")
        else:
            linhas.append(f"{item['linha']}: {' '.join(item['proximas'])} (em {item['espera']} min)")
    return "\n".join(linhas) + ("\n" if linhas else "")


def _linhas(caminho: str) -> list[str]:
    with open(caminho, encoding="utf-8-sig") as f:
        return f.read().splitlines()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Painel de partidas.")
    parser.add_argument("grade")
    parser.add_argument("--agora", required=True)
    parser.add_argument("--n", type=int, default=3)
    parser.add_argument("--cancelamentos")
    parser.add_argument("--janela")
    parser.add_argument("--formato", choices=("json", "texto"), default="json")
    args = parser.parse_args(argv)
    try:
        grade = ler_grade(_linhas(args.grade))
        if args.cancelamentos:
            grade = aplicar_cancelamentos(grade, ler_cancelamentos(_linhas(args.cancelamentos)))
        janela = None
        if args.janela is not None:
            inicio, _, fim = args.janela.partition("-")
            janela = (para_minutos(inicio), para_minutos(fim))
        painel = montar_painel(grade, para_minutos(args.agora), args.n, janela)
    except (OSError, ValueError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    if args.formato == "texto":
        sys.stdout.write(para_texto(painel))
    else:
        print(json.dumps(painel, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
