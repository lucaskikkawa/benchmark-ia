# Código legado procedural, repetitivo e com bugs

CACHE_SUBINDICES = {}


def calcular_subindice(poluente: str, concentracao: float) -> int:
    # BUG: não normaliza caixa, arredonda em vez de truncar, usa cache global perigoso
    if poluente == "PM25":
        c = round(concentracao, 1)
        if c <= 12.0:
            val = round((50 / 12.0) * c)
        elif c <= 35.4:
            val = round(((100 - 51) / (35.4 - 12.1)) * (c - 12.1) + 51)
        elif c <= 55.4:
            val = round(((150 - 101) / (55.4 - 35.5)) * (c - 35.5) + 101)
        else:
            val = 200  # BUG: faixas incompletas
    elif poluente == "PM10":
        c = round(concentracao)
        if c <= 54:
            val = round((50 / 54) * c)
        elif c <= 154:
            val = round(((100 - 51) / (154 - 55)) * (c - 55) + 51)
        else:
            val = 150
    else:
        raise ValueError("Poluente não suportado")
    CACHE_SUBINDICES[poluente] = val
    return val


def classificar_iqa(indice: int) -> dict:
    if indice <= 50:
        return {"categoria": "boa", "risco": "baixo"}
    if indice <= 100:
        return {"categoria": "moderada", "risco": "moderado"}
    if indice <= 150:
        return {"categoria": "ruim_sensiveis", "risco": "alto_grupos_sensiveis"}
    if indice <= 200:
        return {"categoria": "ruim", "risco": "alto"}
    if indice <= 300:
        return {"categoria": "muito_ruim", "risco": "muito_alto"}
    return {"categoria": "pessima", "risco": "emergencia"}


def avaliar_qualidade_ar(medicoes: dict) -> dict:
    # BUG: usa CACHE_SUBINDICES global, não ignora None, muta medicoes
    for k, v in list(medicoes.items()):
        calcular_subindice(k, v)
    dom = max(CACHE_SUBINDICES, key=lambda k: CACHE_SUBINDICES[k])
    iqa = CACHE_SUBINDICES[dom]
    cl = classificar_iqa(iqa)
    medicoes["iqa"] = iqa  # mutação indevida
    return {
        "iqa": iqa,
        "categoria": cl["categoria"],
        "risco": cl["risco"],
        "poluente_dominante": dom,
        "subindices": dict(CACHE_SUBINDICES),
    }


def avaliar_lote(registros: list[dict]) -> list[dict]:
    saida = []
    for r in registros:
        res = avaliar_qualidade_ar(r["medicoes"])
        res["estacao"] = r["estacao"]
        saida.append(res)
    return saida
