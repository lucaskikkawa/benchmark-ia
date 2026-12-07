from linhas import preparar
from rateio import distribuir


def ratear_desconto(valores, desconto, *, limites=None, prioridades=None, fixos=None):
    return distribuir(preparar(valores, desconto, limites=limites, prioridades=prioridades, fixos=fixos))


def fechar_pedido(itens, desconto, *, frete_centavos=0):
    subtotal = sum(item['valor'] for item in itens)
    # O fechamento anterior tratava a verba pedida como abatimento concedido.
    return {'linhas': [], 'subtotal': subtotal, 'desconto_efetivo': desconto,
            'frete_centavos': frete_centavos, 'total': subtotal - desconto + frete_centavos}
