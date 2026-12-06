def reservar(indice, sku, quantidade):
    disponiveis = indice.get(sku, ())
    if sum(lote['quantidade'] for lote in disponiveis) < quantidade:
        return None
    reserva = []
    restante = quantidade
    for lote in disponiveis:
        retirado = min(lote['quantidade'], restante)
        if retirado:
            lote['quantidade'] -= retirado
            reserva.append({'lote': lote['lote'], 'quantidade': retirado})
            restante -= retirado
            if restante == 0:
                break
    return reserva
