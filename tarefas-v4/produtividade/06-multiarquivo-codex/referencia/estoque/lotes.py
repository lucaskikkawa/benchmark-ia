def indexar(lotes):
    indice = {}
    for lote in lotes:
        indice.setdefault(lote['sku'], []).append(lote.copy())
    for grupo in indice.values():
        grupo.sort(key=lambda lote: (lote['validade'], lote['lote']))
    return indice
