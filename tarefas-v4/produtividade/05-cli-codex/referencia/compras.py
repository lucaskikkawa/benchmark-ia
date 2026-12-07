"""Planeje lotes de compra sobre os registros já validados."""

from dataclasses import dataclass
from math import lcm
from typing import TypedDict

from estoque_csv import Item


class Compra(TypedDict):
    sku: str
    falta: int
    quantidade: int


class Plano(TypedDict):
    itens: list[Compra]
    comprado: int
    saldo_orcamento: int | None


@dataclass(frozen=True)
class _Candidato:
    sku: str
    falta: int
    multiplo: int

    def desejado(self) -> int:
        return (self.falta + self.multiplo - 1) // self.multiplo * self.multiplo

    def alocar(self, disponivel: int | None) -> int:
        desejado = self.desejado()
        if disponivel is None:
            return desejado
        maximo = disponivel // self.multiplo * self.multiplo
        return min(desejado, maximo)


def _selecionar(estoque: list[Item], multiplo: int, prefixo: str | None) -> list[_Candidato]:
    candidatos = []
    for item in estoque:
        sku = item['sku']
        if prefixo is not None and not sku.startswith(prefixo):
            continue
        falta = item['minimo'] - item['saldo']
        if falta > 0:
            candidatos.append(_Candidato(sku, falta, lcm(multiplo, item['multiplo'])))

    return sorted(candidatos, key=lambda candidato: (-candidato.falta, candidato.sku))


def planejar(
    estoque: list[Item],
    *,
    limite: int | None = None,
    multiplo: int = 1,
    orcamento: int | None = None,
    prefixo: str | None = None,
) -> Plano:
    """Considere cada opção em ordem até emitir a quantidade de linhas pedida."""
    candidatos = _selecionar(estoque, multiplo, prefixo)
    saldo = orcamento
    compras: list[Compra] = []
    comprado = 0

    for candidato in candidatos:
        if limite is not None and len(compras) == limite:
            break

        quantidade = candidato.alocar(saldo)
        if quantidade == 0:
            continue

        compras.append({
            'sku': candidato.sku,
            'falta': candidato.falta,
            'quantidade': quantidade,
        })
        comprado += quantidade
        if saldo is not None:
            saldo -= quantidade

    return {
        'itens': compras,
        'comprado': comprado,
        'saldo_orcamento': saldo,
    }
