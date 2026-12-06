def sugerir(itens, teto_por_item=None):
    sugestoes = []
    for item in itens:
        falta = item['minimo'] - item['saldo']
        if teto_por_item is not None:
            falta = min(falta, teto_por_item)
        if falta > 0:
            sugestoes.append({'sku': item['sku'], 'quantidade': falta})
    return sugestoes
