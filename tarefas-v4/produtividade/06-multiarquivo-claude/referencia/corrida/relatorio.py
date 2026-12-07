"""Relatório final da prova e linha de comando (python -m corrida)."""

import argparse
import json
import sys

from .importacao import aplicar_eventos, ler_inscricoes
from .modelo import categoria
from .prova import Prova


def _item(posicao, atleta, tempo, ano) -> dict:
    return {"posicao": posicao, "numero": atleta.numero, "nome": atleta.nome,
            "categoria": categoria(atleta, ano), "tempo": tempo}


def gerar_relatorio(prova: Prova, rejeitadas: list[int]) -> dict:
    """{"ano", "geral", "categorias", "nao_classificados", "eventos_rejeitados"}."""
    geral = [_item(p, a, t, prova.ano) for p, a, t in prova.classificacao()]
    nomes = sorted({item["categoria"] for item in geral})
    categorias = {c: [_item(p, a, t, prova.ano) for p, a, t in prova.classificacao(c)] for c in nomes}
    fora = {"sem_chegada": [], "desclassificados": [], "acima_do_limite": []}
    chave = {"sem_chegada": "sem_chegada", "desclassificado": "desclassificados",
             "acima_do_limite": "acima_do_limite"}
    for atleta in prova.atletas():
        situacao = prova.situacao(atleta.numero)
        if situacao != "classificado":
            fora[chave[situacao]].append(atleta.numero)
    return {"ano": prova.ano, "geral": geral, "categorias": categorias,
            "nao_classificados": fora, "eventos_rejeitados": list(rejeitadas)}


def _linhas(caminho: str) -> list[str]:
    with open(caminho, encoding="utf-8-sig", newline="") as f:
        return f.read().splitlines()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="python -m corrida")
    parser.add_argument("inscricoes")
    parser.add_argument("eventos")
    parser.add_argument("--ano", type=int, required=True)
    parser.add_argument("--limite")
    args = parser.parse_args(argv)
    try:
        prova = Prova(args.ano, args.limite)
        for atleta in ler_inscricoes(_linhas(args.inscricoes)):
            prova.inscrever(atleta)
        rejeitadas = aplicar_eventos(prova, _linhas(args.eventos))
    except (OSError, ValueError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    print(json.dumps(gerar_relatorio(prova, rejeitadas), ensure_ascii=False))
    return 1 if rejeitadas else 0
