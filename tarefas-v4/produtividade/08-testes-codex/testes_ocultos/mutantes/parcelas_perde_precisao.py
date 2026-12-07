from credito import financiar
from distribuicao import distribuir


def parcelar(total_centavos, numero, entrada_centavos=0, *, teto_centavos=None,
             sobra_no_fim=False, multiplo=1, carencia=0):
    if teto_centavos is not None and teto_centavos < 0:
        raise ValueError('teto negativo')
    unidades = int(float(financiar(total_centavos, entrada_centavos, multiplo)))
    valores = distribuir(unidades, numero, sobra_no_fim=sobra_no_fim, carencia=carencia)
    centavos = [v * multiplo for v in valores]
    if teto_centavos is not None and max(centavos) > teto_centavos:
        raise ValueError('parcela excede o teto')
    return centavos
