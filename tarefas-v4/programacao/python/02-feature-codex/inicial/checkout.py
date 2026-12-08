def finalizar(carrinho, *, frete_centavos=0, frete_gratis_a_partir=None, parcelas=1):
    # Simulação anterior ao detalhamento e aos cupons.
    subtotal = carrinho.subtotal()
    frete = 0 if frete_gratis_a_partir is not None and subtotal >= frete_gratis_a_partir else frete_centavos
    total = subtotal + frete
    return {
        'itens': [],
        'subtotal_centavos': subtotal,
        'desconto_centavos': 0,
        'frete_centavos': frete,
        'total_centavos': total,
        'parcelas': [total],
    }
