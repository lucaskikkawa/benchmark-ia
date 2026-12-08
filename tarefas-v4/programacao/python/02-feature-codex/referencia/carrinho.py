"""Estado do carrinho e detalhamento corrente de mercadorias."""

from cupons import Cupom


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

    def aplicar_cupom(self, percentual, minimo_centavos=0, *, prefixo=None,
                      teto_centavos=None, por_unidade=False, excluidos=(), max_unidades=None):
        self._cupom = Cupom(
            percentual,
            minimo_centavos,
            prefixo=prefixo,
            teto_centavos=teto_centavos,
            por_unidade=por_unidade,
            excluidos=excluidos,
            max_unidades=max_unidades,
        )

    def limpar_cupom(self):
        self._cupom = None

    def detalhar(self):
        descontos = {} if self._cupom is None else self._cupom.descontos(self._itens)
        linhas = []
        for sku, (preco, quantidade) in sorted(self._itens.items()):
            subtotal = preco * quantidade
            desconto = descontos.get(sku, 0)
            linhas.append({
                'sku': sku,
                'preco_centavos': preco,
                'quantidade': quantidade,
                'subtotal_centavos': subtotal,
                'desconto_centavos': desconto,
                'total_centavos': subtotal - desconto,
            })
        return linhas

    def total(self):
        return sum(linha['total_centavos'] for linha in self.detalhar())


def calcular_devolucoes(itens, devolucoes):
    """Reutilize o desconto da compra sem recalcular a elegibilidade do cupom."""
    por_sku = {item['sku']: item for item in itens}
    for sku, quantidade in devolucoes.items():
        if sku not in por_sku or type(quantidade) is not int:
            raise ValueError('devolução inválida')
        if not 0 <= quantidade <= por_sku[sku]['quantidade']:
            raise ValueError('quantidade fora da compra')

    resultado = []
    for item in itens:
        sku = item['sku']
        quantidade = devolucoes.get(sku, 0)
        if quantidade == 0:
            continue
        base, sobra = divmod(item['desconto_centavos'], item['quantidade'])
        bruto = item['preco_centavos'] * quantidade
        desconto = base * quantidade + min(sobra, quantidade)
        resultado.append({
            'sku': sku,
            'quantidade': quantidade,
            'subtotal_centavos': bruto,
            'desconto_centavos': desconto,
            'total_centavos': bruto - desconto,
        })
    return resultado
