"""Rateio inteiro com saturação antes de distribuir os restos."""

from dataclasses import dataclass

from linhas import DadosRateio, GruposRateio, preparar


@dataclass
class _Distribuicao:
    valores: list[int]
    capacidades: list[int]
    prioridades: list[int]
    descontos: list[int]
    restante: int
    ativos: list[int]
    peso: int

    @classmethod
    def de_dados(cls, dados: DadosRateio) -> '_Distribuicao':
        fixos = dados['fixos']
        capacidades = [c - f for c, f in zip(dados['capacidades'], fixos)]
        ativos = [i for i, capacidade in enumerate(capacidades) if capacidade > 0]
        pesos = dados['valores']
        return cls(
            pesos,
            capacidades,
            dados['prioridades'],
            list(fixos),
            dados['efetivo'] - sum(fixos),
            ativos,
            sum(pesos[i] for i in ativos),
        )

    def saturar(self) -> None:
        # Compare todos os candidatos com o mesmo saldo nesta rodada.
        # Retirar um durante a comparação mudaria a cota dos seguintes.

        while self.ativos and self.restante:
            saturadas = {
                i for i in self.ativos
                if self.restante * self.valores[i] >= self.capacidades[i] * self.peso
            }
            if not saturadas:
                break

            for i in saturadas:
                capacidade = self.capacidades[i]
                self.descontos[i] += capacidade
                self.restante -= capacidade
                self.peso -= self.valores[i]

            self.ativos = [i for i in self.ativos if i not in saturadas]

    def finalizar(self) -> list[int]:
        if self.restante == 0:
            return self.descontos

        sobra = self.restante
        ordem = []
        for i in self.ativos:
            inteiro, resto = divmod(self.restante * self.valores[i], self.peso)
            self.descontos[i] += inteiro
            sobra -= inteiro
            ordem.append((-resto, -self.prioridades[i], i))

        ordem.sort()
        for _, _, i in ordem[:sobra]:
            self.descontos[i] += 1

        return self.descontos


def distribuir(dados: DadosRateio) -> list[int]:
    """Sature antes de dividir; a ordem da entrada resolve o último empate."""
    rateio = _Distribuicao.de_dados(dados)
    rateio.saturar()
    return rateio.finalizar()


def distribuir_grupos(dados: DadosRateio, grupos: GruposRateio) -> list[int]:
    cotas = distribuir(grupos['dados'])
    resultado = [0] * len(dados['valores'])
    for membros, cota in zip(grupos['indices'], cotas):
        def subvetor(campo):
            return [dados[campo][indice] for indice in membros]

        local = preparar(
            subvetor('valores'), cota,
            limites=subvetor('capacidades'),
            prioridades=subvetor('prioridades'),
            fixos=subvetor('fixos'),
        )
        for indice, desconto in zip(membros, distribuir(local)):
            resultado[indice] = desconto

    return resultado
