from normalizacao import centavos_para_reais, normalizar_cupom, preparar_itens
from precificacao import aplicar_cupom, calcular_encargos
from rateio import dividir_conta


def fechar_comanda(
    itens: list[dict], taxa_servico_pct: float = 10.0, cupom: dict | None = None,
    pessoas: int = 1, couvert_por_pessoa: float = 0.0, pesos: list[float] | None = None,
    pessoas_isentas_couvert: int = 0, taxa_servico_sobre_couvert: bool = False,
    criterio_desempate: str = "indice", arredondamento: str = "half_up",
) -> dict:
    """Orquestra normalização, cupom, encargos e divisão da comanda sem mutar entradas."""
    dados = preparar_itens(itens, arredondamento=arredondamento)
    cupom_norm = normalizar_cupom(cupom, arredondamento=arredondamento)
    res_cupom = aplicar_cupom(dados["ativos"], cupom_norm, criterio_desempate, arredondamento)
    encargos = calcular_encargos(
        dados["ativos"], res_cupom["rateio_por_idx"], taxa_servico_pct, pessoas,
        couvert_por_pessoa, pessoas_isentas_couvert, taxa_servico_sobre_couvert, arredondamento,
    )
    total_centavos = (
        dados["subtotal_apos_itens_centavos"] - res_cupom["desconto_cupom_centavos"]
        + encargos["taxa_servico_centavos"] + encargos["couvert_total_centavos"]
    )
    divisao = dividir_conta(
        centavos_para_reais(total_centavos), pessoas, pesos, criterio_desempate, arredondamento
    )
    return {
        "subtotal_bruto": centavos_para_reais(dados["subtotal_bruto_centavos"]),
        "desconto_itens": centavos_para_reais(dados["desconto_itens_centavos"]),
        "desconto_cupom": centavos_para_reais(res_cupom["desconto_cupom_centavos"]),
        "taxa_servico": centavos_para_reais(encargos["taxa_servico_centavos"]),
        "couvert_total": centavos_para_reais(encargos["couvert_total_centavos"]),
        "total": centavos_para_reais(total_centavos),
        "itens_cancelados": dados["itens_cancelados"],
        "cupom_aplicado": res_cupom["cupom_aplicado"],
        "divisao": divisao,
    }


__all__ = ["dividir_conta", "fechar_comanda"]
