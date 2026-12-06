def calcular_frete(peso_g, expresso=False, cupom_centavos=0):
    if peso_g <= 0 or cupom_centavos < 0:
        raise ValueError('peso ou cupom fora do limite')
    blocos = (max(0, peso_g - 1000) + 499) // 500
    tarifa = 750 + 225 * blocos + (480 if expresso else 0)
    return max(0, tarifa - cupom_centavos)


def formatar_frete(centavos):
    reais, resto = divmod(centavos, 100)
    return f'Frete: R$ {reais},{resto:02d}'


def recibo(peso_g, expresso=False, cupom_centavos=0):
    return formatar_frete(calcular_frete(peso_g, expresso, cupom_centavos))
