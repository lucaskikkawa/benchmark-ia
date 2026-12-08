from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP
from normalizador import ErroDadosLeitura, normalizar_estacao_id

QUANT_2 = Decimal("0.01")


def resumir_leituras_decimal(estacao_id: str, leituras: list[dict]) -> dict:
    if not isinstance(estacao_id, str) or estacao_id != normalizar_estacao_id(estacao_id):
        raise ValueError("estacao_id deve estar previamente normalizado")
    if not isinstance(leituras, list):
        raise ValueError("leituras deve ser uma lista")
    valores: list[Decimal] = []
    for item in leituras:
        if not isinstance(item, dict):
            raise ErroDadosLeitura("Item de leitura deve ser dict")
        v_raw = item.get("valor")
        if v_raw is None:
            continue
        if isinstance(v_raw, bool) or not isinstance(v_raw, (int, float, Decimal)):
            raise ErroDadosLeitura(f"Valor inválido: {v_raw}")
        v_dec = v_raw if isinstance(v_raw, Decimal) else Decimal(str(v_raw))
        if not v_dec.is_finite():
            raise ErroDadosLeitura("Valor não finito")
        valores.append(v_dec)

    n = len(valores)
    if n == 0:
        return {"estacao_id": estacao_id, "total_leituras": len(leituras), "leituras_validas": 0,
                "soma": 0.0, "media": None, "mediana": None, "minimo": None, "maximo": None}
    valores.sort()
    soma = sum(valores, Decimal("0"))
    meio = n // 2
    mediana = valores[meio] if n % 2 == 1 else (valores[meio - 1] + valores[meio]) / Decimal("2")
    return {
        "estacao_id": estacao_id, "total_leituras": len(leituras), "leituras_validas": n,
        "soma": float(soma.quantize(QUANT_2, rounding=ROUND_HALF_UP)),
        "media": float((soma / Decimal(n)).quantize(QUANT_2, rounding=ROUND_HALF_UP)),
        "mediana": float(mediana.quantize(QUANT_2, rounding=ROUND_HALF_EVEN)),
        "minimo": float(valores[0].quantize(QUANT_2, rounding=ROUND_HALF_UP)),
        "maximo": float(valores[-1].quantize(QUANT_2, rounding=ROUND_HALF_UP)),
    }
