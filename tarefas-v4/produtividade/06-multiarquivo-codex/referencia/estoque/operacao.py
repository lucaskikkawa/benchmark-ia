from .lotes import indexar
from .reserva import reservar


def planejar(lotes, pedidos):
    indice = indexar(lotes)
    return [
        {'id': pedido['id'], 'lotes': reservar(indice, pedido['sku'], pedido['quantidade'])}
        for pedido in pedidos
    ]
