def distribuir(dados):
    valores = dados['valores']
    total = sum(valores)
    if not total:
        return [0] * len(valores)
    return [round(dados['efetivo'] * valor / total) for valor in valores]
