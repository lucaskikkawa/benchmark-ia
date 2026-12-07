import argparse
import json
from pathlib import Path

from boletim import avaliar_aluno
from leitor import carregar_turma


def fechar_turma(
    caminho_csv: str | Path,
    *,
    descartar_menor: bool = False,
    bonus_assiduidade: bool = False,
    teto_recuperacao: float | None = None,
    arredondamento: str = "half_up",
) -> dict:
    """Versão legada com bugs de consolidação e ranking da turma."""
    registros = carregar_turma(caminho_csv)
    avaliados: list[dict] = []
    contagem: dict[str, int] = {}

    for reg in registros:
        res = avaliar_aluno(
            reg["avaliacoes"],
            presencas=reg["presencas"],
            total_aulas=reg["total_aulas"],
            nota_recuperacao=reg["nota_recuperacao"],
            faltas_abonadas=reg["faltas_abonadas"],
            descartar_menor=descartar_menor,
            bonus_assiduidade=bonus_assiduidade,
            teto_recuperacao=teto_recuperacao,
            arredondamento=arredondamento,
        )
        avaliados.append({"aluno": reg["aluno"], **res})
        # BUG: omite situações com contagem 0
        contagem[res["situacao"]] = contagem.get(res["situacao"], 0) + 1

    # BUG: ordena apenas por media_final crescente
    avaliados.sort(key=lambda a: a["media_final"])

    total = len(avaliados)
    # BUG: usa media_inicial e float round; taxa_aprovacao ignora aprovado_recuperacao
    media_turma = round(sum(a["media_inicial"] for a in avaliados) / total, 2) if total else None
    aprovados = [a for a in avaliados if a["situacao"] == "aprovado"]
    taxa_aprovacao = round((len(aprovados) / total) * 100, 2) if total else None
    # BUG: escolhe primeiro aluno mesmo se reprovado_falta e ignora desempate de bônus
    destaque = avaliados[0]["aluno"] if avaliados else None

    return {
        "alunos": avaliados,
        "resumo": {
            "total_alunos": total,
            "media_turma": media_turma,
            "taxa_aprovacao": taxa_aprovacao,
            "contagem_situacoes": contagem,
            "destaque": destaque,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("csv")
    parser.add_argument("--descartar-menor", action="store_true")
    parser.add_argument("--bonus", action="store_true")
    parser.add_argument("--teto-recuperacao", type=float, default=None)
    parser.add_argument("--arredondamento", default="half_up")
    parser.add_argument("--saida", default=None)
    args = parser.parse_args(argv)

    # BUG: ignora --teto-recuperacao e --arredondamento, e não trata erros retornando 1
    resultado = fechar_turma(
        args.csv,
        descartar_menor=args.descartar_menor,
        bonus_assiduidade=args.bonus,
    )
    texto = json.dumps(resultado, ensure_ascii=False)
    if args.saida:
        Path(args.saida).write_text(texto, encoding="utf-8")
    else:
        print(texto)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
