"""Fachada de fechamento e apresentação de saldos por competência."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
import re
from typing import TypedDict

from leitura import Lancamento, ler
from livro import Conciliacao, Evento, Livro, conciliar


class Totais(TypedDict):
    credito: int
    debito: int
    saldo: int


class Grupo(Totais):
    mes: str
    categoria: str


class Fechamento(TypedDict):
    grupos: list[Grupo]
    eventos: list[Evento]
    totais: Totais


class FechamentoLote(Fechamento):
    aplicado: bool


@dataclass
class _Somador:
    credito: int = 0
    debito: int = 0

    def incluir(self, lancamento: Lancamento) -> None:
        if lancamento.tipo == 'credito':
            self.credito += lancamento.centavos
        else:
            self.debito += lancamento.centavos

    def resultado(self) -> Totais:
        return {
            'credito': self.credito,
            'debito': self.debito,
            'saldo': self.credito - self.debito,
        }


def _validar_mes(mes: str | None) -> None:
    if mes is None:
        return
    if not isinstance(mes, str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}', mes):
        raise ValueError('mês fora do formato AAAA-MM')

    # A data valida ano e mês, inclusive o limite inferior do calendário.
    date.fromisoformat(mes + '-01')


def agrupar(ativos: Iterable[Lancamento], mes: str | None = None) -> list[Grupo]:
    """Use a competência do lançamento, sem aplicar estornos novamente."""
    _validar_mes(mes)
    somas: dict[tuple[str, str], _Somador] = {}
    for lancamento in ativos:
        competencia = lancamento.data.isoformat()[:7]
        if mes is not None and competencia != mes:
            continue

        chave = competencia, lancamento.categoria
        if chave not in somas:
            somas[chave] = _Somador()
        somas[chave].incluir(lancamento)

    return [
        {'mes': competencia, 'categoria': categoria, **totais.resultado()}
        for (competencia, categoria), totais in sorted(somas.items())
    ]


def _totalizar(grupos: list[Grupo]) -> Totais:
    credito = sum(grupo['credito'] for grupo in grupos)
    debito = sum(grupo['debito'] for grupo in grupos)
    return _Somador(credito, debito).resultado()


def _montar_fechamento(conciliacao: Conciliacao, mes: str | None) -> Fechamento:
    grupos = agrupar(conciliacao['ativos'], mes)
    return {
        'grupos': grupos,
        'eventos': conciliacao['eventos'],
        'totais': _totalizar(grupos),
    }


def fechar(csv_texto: str, *, mes: str | None = None) -> Fechamento:
    """Concilie o histórico completo antes de aplicar o recorte do relatório."""
    return _montar_fechamento(conciliar(ler(csv_texto)), mes)


def fechar_lotes(
    textos: Iterable[str], *, mes: str | None = None, atomico: bool = False
) -> list[FechamentoLote]:
    _validar_mes(mes)
    livro = Livro()
    saida = []
    for texto in textos:
        conciliacao = livro.aplicar_lote(ler(texto), atomico=atomico)
        fechamento = _montar_fechamento(conciliacao, mes)
        saida.append({**fechamento, 'aplicado': conciliacao['aplicado']})
    return saida


def resumir(csv_texto: str) -> list[Grupo]:
    return fechar(csv_texto)['grupos']
