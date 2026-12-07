from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import json

from repositorio import ErroUso

QUANT_EXIBICAO = Decimal("0.0001")


def arredondar_exibicao(valor: Decimal) -> float:
    return float(valor.quantize(QUANT_EXIBICAO, rounding=ROUND_HALF_UP))


def gerar_relatorio(estado: dict, *, apenas_abaixo_minimo: bool = False, data_ref: date | None = None, apenas_vencendo_em: int | None = None) -> dict:
    if data_ref is not None and type(data_ref) is not date:
        raise ErroUso("data_ref deve ser datetime.date ou None")
    if apenas_vencendo_em is not None and (isinstance(apenas_vencendo_em, bool) or not isinstance(apenas_vencendo_em, int) or apenas_vencendo_em < 0 or data_ref is None):
        raise ErroUso("--apenas-vencendo-em requer inteiro >= 0 e --data-ref")
    registros = []
    for nome, reg in estado["itens"].items():
        qtd, minimo, val = reg["quantidade"], reg["minimo"], reg.get("validade")
        abaixo = minimo > 0 and qtd < minimo
        dias = (val - data_ref).days if (data_ref is not None and val is not None) else None
        if (apenas_abaixo_minimo and not abaixo) or (apenas_vencendo_em is not None and (dias is None or dias > apenas_vencendo_em)):
            continue
        registros.append((nome, reg["unidade"], qtd, minimo, abaixo, val, dias, bool(dias is not None and dias < 0), max(Decimal("0"), minimo - qtd)))
    if apenas_abaixo_minimo:
        registros.sort(key=(lambda r: (-r[8], r[6] is None, r[6] or 0, r[0])) if data_ref else (lambda r: (-r[8], r[0])))
    elif apenas_vencendo_em is not None:
        registros.sort(key=lambda r: (r[6], -r[8], r[0]))
    else:
        registros.sort(key=lambda r: r[0])
    itens = [
        {
            "item": n, "quantidade": arredondar_exibicao(q), "unidade": u, "minimo": arredondar_exibicao(m),
            "abaixo_minimo": ab, "validade": v.isoformat() if v else None,
            **({"dias_para_vencer": d, "vencido": vc} if data_ref is not None else {}),
        }
        for n, u, q, m, ab, v, d, vc, _ in registros
    ]
    return {"itens": itens, "resumo": {"total_itens": len(itens), "abaixo_minimo": sum(it["abaixo_minimo"] for it in itens), "vencidos": sum(it.get("vencido", False) for it in itens)}}


def formatar_resultado(comando: str, dados: dict, formato: str) -> str:
    if formato not in ("texto", "json"):
        raise ErroUso(f"Formato inválido: {formato}")
    s = {k: arredondar_exibicao(v) if isinstance(v, Decimal) else v for k, v in dados.items()}
    if formato == "json":
        return json.dumps(s, ensure_ascii=False, default=lambda v: arredondar_exibicao(v) if isinstance(v, Decimal) else str(v))
    if comando in ("entrada", "saida"):
        return f"{s['item']}: {s['quantidade']} {s['unidade']}"
    if comando == "definir-minimo":
        return f"{s['item']}: minimo {s['minimo']} {s['unidade']}"
    if comando == "relatorio":
        return "Estoque vazio." if not s["itens"] else "\n".join(
            f"{it['item']}: {it['quantidade']} {it['unidade']} (min: {it['minimo']})" + (" [ABAIXO DO MINIMO]" if it["abaixo_minimo"] else "")
            for it in s["itens"]
        )
    if comando == "importar-csv":
        return f"Lote '{s['lote_id']}' já importado (0 operações)." if s["ja_importado"] else f"Importadas {s['processadas']} operações."
    raise ErroUso(f"Comando desconhecido: {comando}")
