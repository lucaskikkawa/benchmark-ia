def recibo(peso_g, expresso=False, cupom_centavos=0):
    if peso_g <= 0 or cupom_centavos < 0:
        raise ValueError('peso ou cupom fora do limite')
    blocos = (max(0, peso_g - 1000) + 499) // 500
    centavos = max(0, 750 + 225 * blocos + (480 if expresso else 0) - cupom_centavos)
    return f'Frete: R$ {centavos // 100},{centavos % 100:02d}'
