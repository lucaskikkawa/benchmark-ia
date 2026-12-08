def financiar(total_centavos, entrada_centavos=0, multiplo=1):
    if total_centavos < 0:
        raise ValueError('total negativo')
    if not 0 <= entrada_centavos <= total_centavos:
        raise ValueError('entrada inválida')
    if multiplo <= 0:
        raise ValueError('múltiplo inválido')
    unidades, resto = divmod(total_centavos - entrada_centavos, multiplo)
    if resto:
        raise ValueError('valor não divisível')
    return unidades
