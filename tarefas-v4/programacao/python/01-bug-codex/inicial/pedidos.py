def ratear_desconto(valores, desconto):
    total = sum(valores)
    if total == 0:
        return [0] * len(valores)
    return [round(desconto * valor / total) for valor in valores]
