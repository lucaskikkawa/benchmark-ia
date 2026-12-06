class Carrinho:
    def __init__(self):
        self._itens = {}
        self._cupom = None

    def adicionar(self, sku, preco_centavos, quantidade=1):
        self._itens[sku] = preco_centavos, quantidade

    def remover(self, sku):
        self._itens.pop(sku, None)

    def subtotal(self):
        return sum(preco * quantidade for preco, quantidade in self._itens.values())


    def aplicar_cupom(self, percentual, minimo_centavos=0):
        if not 1 <= percentual <= 100 or minimo_centavos < 0:
            raise ValueError('cupom fora dos limites')
        self._cupom = percentual, minimo_centavos

    def limpar_cupom(self):
        self._cupom = None

    def total(self):
        subtotal = self.subtotal()
        if self._cupom is None:
            return subtotal
        percentual, minimo = self._cupom
        if subtotal < minimo:
            return subtotal
        return subtotal - subtotal * percentual // 100
