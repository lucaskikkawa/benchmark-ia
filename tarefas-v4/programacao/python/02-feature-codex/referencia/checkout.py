"""Simulação de cobrança sem alteração do carrinho."""

from carrinho import calcular_devolucoes
from pagamentos import aplicar_creditos, estornar_parcelas, parcelar


def _validar(frete_centavos, frete_gratis_a_partir, parcelas):
    if type(frete_centavos) is not int or frete_centavos < 0:
        raise ValueError('frete inválido')
    if frete_gratis_a_partir is not None:
        if type(frete_gratis_a_partir) is not int or frete_gratis_a_partir < 0:
            raise ValueError('limiar inválido')
    if type(parcelas) is not int or parcelas < 1:
        raise ValueError('quantidade de parcelas inválida')


def finalizar(carrinho, *, frete_centavos=0, frete_gratis_a_partir=None, parcelas=1):
    """Concilie mercadorias, descontos, entrega e parcelas."""
    _validar(frete_centavos, frete_gratis_a_partir, parcelas)
    itens = carrinho.detalhar()

    subtotal = sum(item['subtotal_centavos'] for item in itens)
    desconto = sum(item['desconto_centavos'] for item in itens)
    mercadoria = subtotal - desconto
    frete = frete_centavos
    if frete_gratis_a_partir is not None and mercadoria >= frete_gratis_a_partir:
        frete = 0
    total = mercadoria + frete

    return {
        'itens': itens,
        'subtotal_centavos': subtotal,
        'desconto_centavos': desconto,
        'frete_centavos': frete,
        'total_centavos': total,
        'parcelas': parcelar(total, parcelas),
    }


def finalizar_pagamentos(
    carrinho, creditos, *, frete_centavos=0, frete_gratis_a_partir=None, parcelas=1
):
    """Calcule a cobrança e simule o uso de créditos sobre os seus componentes."""
    resultado = finalizar(
        carrinho,
        frete_centavos=frete_centavos,
        frete_gratis_a_partir=frete_gratis_a_partir,
        parcelas=parcelas,
    )
    mercadoria = resultado['subtotal_centavos'] - resultado['desconto_centavos']
    resultado['pagamento'] = aplicar_creditos(
        mercadoria,
        resultado['frete_centavos'],
        creditos,
        parcelas=parcelas,
    )
    return resultado


def estornar_compra(compra, devolucoes):
    itens = calcular_devolucoes(compra['itens'], devolucoes)
    quantidade_original = sum(item['quantidade'] for item in compra['itens'])
    quantidade_devolvida = sum(item['quantidade'] for item in itens)
    integral = quantidade_original > 0 and quantidade_original == quantidade_devolvida
    frete = compra['frete_centavos'] if integral else 0
    total = frete + sum(item['total_centavos'] for item in itens)
    return {
        'itens': itens,
        'frete_centavos': frete,
        'total_centavos': total,
        'parcelas': estornar_parcelas(compra['parcelas'], total),
    }


def finalizar_com_devolucao(
    carrinho, devolucoes, *, frete_centavos=0, frete_gratis_a_partir=None, parcelas=1
):
    compra = finalizar(
        carrinho, frete_centavos=frete_centavos,
        frete_gratis_a_partir=frete_gratis_a_partir, parcelas=parcelas,
    )
    return {'compra': compra, 'estorno': estornar_compra(compra, devolucoes)}
