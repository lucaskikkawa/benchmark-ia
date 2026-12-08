"""Transforme consultas avulsas em um relatório conciliado."""

from collections.abc import Iterable
import csv
from decimal import Decimal
from io import StringIO
from dataclasses import dataclass, field
from typing import TypedDict

from entradas import ConsultaCanal, ContagemCanal, ler_eventos
from movimentos import comparar_por_canal, contar_por_canal


class Relatorio(TypedDict):
    consultas: list[ContagemCanal]
    totais: dict[str, int]
    total: int


@dataclass
class _Parcial:
    consultas: list[ContagemCanal] = field(default_factory=list)
    totais: dict[str, int] = field(default_factory=dict)
    total: int = 0

    def incluir(self, linha: ContagemCanal) -> None:
        copia = linha.copy()
        canal = copia['canal']
        contagem = copia['contagem']
        self.consultas.append(copia)
        self.totais[canal] = self.totais.get(canal, 0) + contagem
        self.total += contagem

    def resultado(self) -> Relatorio:
        return {
            'consultas': self.consultas,
            'totais': self.totais,
            'total': self.total,
        }


def consolidar(linhas: Iterable[ContagemCanal]) -> Relatorio:
    """Reconcilie as contagens prontas sem voltar ao histórico."""
    parcial = _Parcial()
    for linha in linhas:
        parcial.incluir(linha)
    return parcial.resultado()


def relatar(eventos_csv: str, consultas: Iterable[ConsultaCanal]) -> Relatorio:
    """Leia, execute e consolide por meio dos contratos intermediários."""
    eventos = ler_eventos(eventos_csv)
    linhas = contar_por_canal(eventos, consultas)
    return consolidar(linhas)


def exportar_csv(linhas: Iterable[ContagemCanal]) -> str:
    """Publique as contagens sem perder aspas ou delimitadores nos IDs."""
    buffer = StringIO(newline='')
    escritor = csv.writer(buffer, lineterminator='\r\n')
    escritor.writerow(('id', 'canal', 'contagem'))

    for linha in linhas:
        escritor.writerow((
            linha['id'],
            linha['canal'],
            Decimal(linha['contagem']),
        ))

    return buffer.getvalue()


def consolidar_variacoes(linhas: Iterable[dict]) -> dict:
    consultas = []
    totais = {}
    geral = dict.fromkeys(('antes', 'depois', 'comuns', 'entraram', 'sairam'), 0)
    for linha in linhas:
        consultas.append(linha.copy())
        acumulado = totais.setdefault(linha['canal'], dict.fromkeys(geral, 0))
        for campo in geral:
            acumulado[campo] += linha[campo]
            geral[campo] += linha[campo]

    return {'consultas': consultas, 'totais': totais, 'total': geral}


def relatar_variacao(eventos_csv: str, consultas: Iterable[dict]) -> dict:
    eventos = ler_eventos(eventos_csv)
    return consolidar_variacoes(comparar_por_canal(eventos, consultas))
