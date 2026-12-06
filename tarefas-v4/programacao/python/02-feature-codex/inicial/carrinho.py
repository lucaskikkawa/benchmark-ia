class Carrinho:
    def __init__(self):
        self._itens = {}

    def adicionar(self, sku, preco_centavos, quantidade=1):
        self._itens[sku] = preco_centavos, quantidade

    def remover(self, sku):
        self._itens.pop(sku, None)

    def subtotal(self):
        return sum(preco * quantidade for preco, quantidade in self._itens.values())
