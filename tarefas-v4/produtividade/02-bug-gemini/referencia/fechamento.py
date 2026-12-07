import argparse
from decimal import Decimal
import json
from pathlib import Path
import sys

from boletim import MODOS_ARREDONDAMENTO, avaliar_aluno
from leitor import carregar_turma

SITUACOES_PADRAO = (
    "aprovado", "aprovado_recuperacao", "recuperacao", "reprovado_nota", "reprovado_falta",
)
_APROVADAS = {"aprovado", "aprovado_recuperacao"}
_CEM = Decimal("100")


def fechar_turma(
    caminho_csv: str | Path,
    *,
    descartar_menor: bool = False,
    bonus_assiduidade: bool = False,
    teto_recuperacao: float | None = None,
    arredondamento: str = "half_up",
) -> dict:
    """Processa o CSV da turma, avalia cada aluno e consolida estatísticas."""
    if not isinstance(arredondamento, str) or arredondamento not in MODOS_ARREDONDAMENTO:
        raise ValueError("arredondamento deve ser 'half_up' ou 'half_even'")
    modo = MODOS_ARREDONDAMENTO[arredondamento]

    avaliados: list[dict] = []
    contagem = {sit: 0 for sit in SITUACOES_PADRAO}
    for reg in carregar_turma(caminho_csv):
        res = avaliar_aluno(
            reg["avaliacoes"], reg["presencas"], reg["total_aulas"],
            nota_recuperacao=reg["nota_recuperacao"], faltas_abonadas=reg["faltas_abonadas"],
            descartar_menor=descartar_menor, bonus_assiduidade=bonus_assiduidade,
            teto_recuperacao=teto_recuperacao, arredondamento=arredondamento,
        )
        avaliados.append({"aluno": reg["aluno"], **res})
        contagem[res["situacao"]] += 1

    avaliados.sort(key=lambda a: (-a["media_final"], -a["frequencia"], a["aluno"].casefold(), a["aluno"]))
    total = len(avaliados)
    if total == 0:
        media_turma, taxa_aprovacao, destaque = None, None, None
    else:
        soma_medias = sum((Decimal(str(a["media_final"])) for a in avaliados), Decimal("0"))
        media_turma = float((soma_medias / Decimal(total)).quantize(Decimal("0.01"), rounding=modo))
        aprovados = [a for a in avaliados if a["situacao"] in _APROVADAS]
        taxa_aprovacao = float(((Decimal(len(aprovados)) / Decimal(total)) * _CEM).quantize(Decimal("0.01"), rounding=modo))
        destaque = (
            min(aprovados, key=lambda a: (-a["media_final"], -a["frequencia"], 0 if a["bonus_aplicado"] else 1, a["aluno"].casefold(), a["aluno"]))["aluno"]
            if aprovados else None
        )

    return {
        "alunos": avaliados,
        "resumo": {
            "total_alunos": total, "media_turma": media_turma, "taxa_aprovacao": taxa_aprovacao,
            "contagem_situacoes": contagem, "destaque": destaque,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fechamento de boletim escolar de turma.")
    parser.add_argument("csv")
    parser.add_argument("--descartar-menor", action="store_true")
    parser.add_argument("--bonus", action="store_true")
    parser.add_argument("--teto-recuperacao", type=float, default=None)
    parser.add_argument("--arredondamento", default="half_up")
    parser.add_argument("--saida", default=None)
    args = parser.parse_args(argv)
    try:
        res = fechar_turma(
            args.csv, descartar_menor=args.descartar_menor, bonus_assiduidade=args.bonus,
            teto_recuperacao=args.teto_recuperacao, arredondamento=args.arredondamento,
        )
        texto = json.dumps(res, ensure_ascii=False, indent=2)
        if args.saida:
            Path(args.saida).write_text(texto, encoding="utf-8")
        else:
            print(texto)
        return 0
    except (ValueError, OSError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
