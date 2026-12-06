def ratear_desconto(valores, desconto):
    total = sum(valores)
    if total == 0:
        return [0] * len(valores)

    efetivo = min(total, desconto)
    fracoes = [divmod(efetivo * valor, total) for valor in valores]
    rateio = [inteira for inteira, _ in fracoes]
    restante = efetivo - sum(rateio)
    prioridade = sorted(range(len(valores)), key=lambda i: (-fracoes[i][1], i))
    for indice in prioridade[:restante]:
        rateio[indice] += 1
    return rateio
