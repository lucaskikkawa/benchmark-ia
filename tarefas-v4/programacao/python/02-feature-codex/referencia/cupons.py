"""Elegibilidade, cálculo de desconto e rateio em centavos."""


class Cupom:
    def __init__(self, percentual, minimo_centavos=0, *, prefixo=None,
                 teto_centavos=None, por_unidade=False, excluidos=(), max_unidades=None):
        if type(percentual) is not int or not 1 <= percentual <= 100:
            raise ValueError('percentual inválido')
        if type(minimo_centavos) is not int or minimo_centavos < 0:
            raise ValueError('mínimo inválido')
        for opcional in (teto_centavos, max_unidades):
            if opcional is not None and (type(opcional) is not int or opcional < 0):
                raise ValueError('limite inválido')
        if prefixo is not None and (not isinstance(prefixo, str) or not prefixo):
            raise ValueError('prefixo inválido')
        if type(por_unidade) is not bool:
            raise ValueError('modo inválido')

        self._percentual = percentual
        self._minimo = minimo_centavos
        self._prefixo = prefixo
        self._teto = teto_centavos
        self._por_unidade = por_unidade
        self._excluidos = frozenset(excluidos)
        self._max_unidades = max_unidades

    def _elegiveis(self, itens):
        for sku, (preco, quantidade) in itens.items():
            if sku in self._excluidos:
                continue
            if self._prefixo is not None and not sku.startswith(self._prefixo):
                continue
            if self._max_unidades is not None:
                quantidade = min(quantidade, self._max_unidades)
            yield sku, preco, quantidade

    def descontos(self, itens):
        descontos = dict.fromkeys(itens, 0)
        pesos = {}
        subtotal_elegivel = 0
        for sku, preco, quantidade in self._elegiveis(itens):
            subtotal_elegivel += preco * quantidade
            por_unidade = preco * self._percentual // 100
            pesos[sku] = (por_unidade if self._por_unidade else preco) * quantidade

        if subtotal_elegivel < self._minimo:
            return descontos

        soma_pesos = sum(pesos.values())
        desconto = soma_pesos if self._por_unidade else soma_pesos * self._percentual // 100
        if self._teto is not None:
            desconto = min(desconto, self._teto)
        if desconto == 0:
            return descontos

        restos = {}
        for sku, peso in pesos.items():
            descontos[sku], restos[sku] = divmod(desconto * peso, soma_pesos)
        faltam = desconto - sum(descontos.values())
        for sku in sorted(restos, key=lambda sku: (-restos[sku], sku))[:faltam]:
            descontos[sku] += 1

        return descontos
