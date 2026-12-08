# Código legado com problemas estruturais e bugs

CUPONS_USADOS = set()


def dividir_conta(
    total: float,
    pessoas: int,
    pesos: list[float] | None = None,
    criterio_desempate: str = "indice",
    arredondamento: str = "half_up",
) -> list[float]:
    if pessoas <= 0:
        raise ValueError("pessoas inválido")
    if pesos is None:
        # BUG: divisão em float perde centavos (ex: 100/3 -> [33.33, 33.33, 33.33])
        parte = round(total / pessoas, 2)
        return [parte for _ in range(pessoas)]
    soma = sum(pesos)
    return [round(total * p / soma, 2) for p in pesos]


def fechar_comanda(
    itens: list[dict],
    taxa_servico_pct: float = 10.0,
    cupom: dict | None = None,
    pessoas: int = 1,
    couvert_por_pessoa: float = 0.0,
    pesos: list[float] | None = None,
    pessoas_isentas_couvert: int = 0,
    taxa_servico_sobre_couvert: bool = False,
    criterio_desempate: str = "indice",
    arredondamento: str = "half_up",
) -> dict:
    # BUG: lógica monolítica, muta itens, usa estado global e ignora cancelados,
    # isento_taxa, nao_cumulativo, valor_minimo, min_quantidade_elegivel, categorias,
    # teto_desconto, pessoas_isentas_couvert, taxa_servico_sobre_couvert e arredondamento
    bruto = 0.0
    desc_itens = 0.0
    for it in itens:
        t = it["preco_unitario"] * it["quantidade"]
        it["total_item"] = t  # mutação indevida
        bruto += t
        if it.get("desconto_pct", 0) > 0:
            desc_itens += t * (it["desconto_pct"] / 100.0)

    taxa = round(bruto * (taxa_servico_pct / 100.0), 2)

    desc_cupom = 0.0
    cupom_aplicado = False
    if cupom is not None:
        chave = (cupom.get("tipo"), cupom.get("valor"), cupom.get("categoria"))
        if chave in CUPONS_USADOS:
            raise ValueError("Cupom já utilizado")
        CUPONS_USADOS.add(chave)
        if cupom["tipo"] == "percentual":
            desc_cupom = (bruto - desc_itens) * (cupom["valor"] / 100.0)
        elif cupom["tipo"] == "valor_fixo":
            desc_cupom = cupom["valor"]
        cupom_aplicado = desc_cupom > 0

    couvert_total = round(couvert_por_pessoa * pessoas, 2)
    total = round(bruto - desc_itens - desc_cupom + taxa + couvert_total, 2)
    return {
        "subtotal_bruto": round(bruto, 2),
        "desconto_itens": round(desc_itens, 2),
        "desconto_cupom": round(desc_cupom, 2),
        "taxa_servico": taxa,
        "couvert_total": couvert_total,
        "total": total,
        "itens_cancelados": 0,
        "cupom_aplicado": cupom_aplicado,
        "divisao": dividir_conta(total, pessoas, pesos=pesos),
    }
