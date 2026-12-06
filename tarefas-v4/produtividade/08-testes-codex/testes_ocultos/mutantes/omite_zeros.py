def parcelar(total_centavos, numero, entrada_centavos=0):
    if total_centavos < 0:
        raise ValueError('total negativo')
    if numero < 1:
        raise ValueError('número de parcelas inválido')
    if not 0 <= entrada_centavos <= total_centavos:
        raise ValueError('entrada fora dos limites')
    base, sobra = divmod(total_centavos - entrada_centavos, numero)
    return [base + int(i < sobra) for i in range(numero) if base + int(i < sobra) > 0]
