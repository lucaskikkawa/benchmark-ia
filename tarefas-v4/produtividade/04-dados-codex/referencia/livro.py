"""Concilie operadores e IDs sem misturar apresentação com o estado."""

from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from typing import Literal, TypedDict

from leitura import Lancamento


Estado = Literal['duplicado', 'aceito', 'sem_origem', 'incompativel', 'estornado', 'estornado_parcial']


class Evento(TypedDict):
    id: str
    estado: Estado


class Conciliacao(TypedDict):
    ativos: list[Lancamento]
    eventos: list[Evento]


class ResultadoLote(Conciliacao):
    aplicado: bool


@dataclass
class Livro:
    """Estado de uma execução, com IDs aceitos separados dos ativos."""

    consumidos: set[str] = field(default_factory=set)
    ativos: dict[str, Lancamento] = field(default_factory=dict)

    def _aceitar_lancamento(self, lancamento: Lancamento) -> Estado:
        self.ativos[lancamento.id] = lancamento
        self.consumidos.add(lancamento.id)
        return 'aceito'

    @staticmethod
    def _compativel(estorno: Lancamento, origem: Lancamento) -> bool:
        dias = (estorno.data - origem.data).days
        return (
            0 <= dias <= 30
            and estorno.categoria == origem.categoria
            and (
                estorno.centavos <= origem.centavos
                if estorno.tipo == 'estorno_parcial'
                else estorno.centavos == origem.centavos
            )
        )

    def _estornar(self, lancamento: Lancamento) -> Estado:
        origem = self.ativos.get(lancamento.alvo)
        if origem is None:
            return 'sem_origem'
        if not self._compativel(lancamento, origem):
            return 'incompativel'

        self.consumidos.add(lancamento.id)
        residual = origem.centavos - lancamento.centavos
        if residual:
            self.ativos[origem.id] = replace(origem, centavos=residual)
            return 'estornado_parcial'
        del self.ativos[origem.id]
        return 'estornado'

    def aplicar(self, lancamento: Lancamento) -> Evento:
        if lancamento.id in self.consumidos:
            estado = 'duplicado'
        elif lancamento.tipo in ('estorno', 'estorno_parcial'):
            estado = self._estornar(lancamento)
        else:
            estado = self._aceitar_lancamento(lancamento)

        return {'id': lancamento.id, 'estado': estado}


    def aplicar_lote(
        self, lancamentos: Iterable[Lancamento], *, atomico: bool = False
    ) -> ResultadoLote:
        provisoria = Livro(self.consumidos.copy(), self.ativos.copy()) if atomico else self
        eventos = [provisoria.aplicar(lancamento) for lancamento in lancamentos]
        aplicado = not atomico or all(
            evento['estado'] not in ('sem_origem', 'incompativel') for evento in eventos
        )

        if aplicado and atomico:
            self.consumidos = provisoria.consumidos
            self.ativos = provisoria.ativos

        return {'aplicado': aplicado, 'ativos': list(self.ativos.values()), 'eventos': eventos}


def conciliar(lancamentos: Iterable[Lancamento]) -> Conciliacao:
    """Processe em ordem sem dar efeito contábil às tentativas recusadas."""
    lote = Livro().aplicar_lote(lancamentos)
    return {'ativos': lote['ativos'], 'eventos': lote['eventos']}
