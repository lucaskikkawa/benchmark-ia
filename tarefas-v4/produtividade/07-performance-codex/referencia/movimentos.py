"""Execução em lote sem reconstrução de índices a cada consulta."""

from collections.abc import Iterable, Mapping

from entradas import ConsultaCanal, ContagemCanal
from indice import IndiceInstantes


def contar_janelas(instantes: list[int], janelas: list[tuple]) -> list[int]:
    """Preserve a entrada legada para um único conjunto de instantes."""
    indice = IndiceInstantes(instantes)
    return [indice.contar(janela) for janela in janelas]


def _validar_id(consulta: ConsultaCanal, vistos: set[str]) -> str:
    identificador = consulta['id']
    if not isinstance(identificador, str) or not identificador or identificador in vistos:
        raise ValueError('id inválido ou repetido')
    vistos.add(identificador)
    return identificador


class _IndicesPorCanal:
    """Carregue sob demanda os canais efetivamente consultados."""

    def __init__(self, eventos: Mapping[str, list[int]]):
        self._eventos = eventos
        self._indices: dict[str, IndiceInstantes] = {}
        self._vazio = IndiceInstantes(())

    def obter(self, canal: str) -> IndiceInstantes:
        if canal not in self._eventos:
            return self._vazio

        if canal not in self._indices:
            self._indices[canal] = IndiceInstantes(self._eventos[canal])

        return self._indices[canal]


def contar_por_canal(
    eventos: Mapping[str, list[int]],
    consultas: Iterable[ConsultaCanal],
) -> list[ContagemCanal]:
    """Associe cada consulta ao mesmo índice enquanto durar o lote."""
    indices = _IndicesPorCanal(eventos)
    vistos: set[str] = set()
    recebidas = []

    for consulta in consultas:
        identificador = _validar_id(consulta, vistos)
        canal = consulta['canal']
        janela = consulta['janela']
        contagem = indices.obter(canal).contar(janela)

        recebidas.append({
            'id': identificador,
            'canal': canal,
            'contagem': contagem,
        })

    return recebidas


def comparar_por_canal(eventos, consultas) -> list[dict]:
    indices = _IndicesPorCanal(eventos)
    vistos: set[str] = set()
    linhas = []
    for consulta in consultas:
        identificador = _validar_id(consulta, vistos)
        canal = consulta['canal']
        contagens = indices.obter(canal).comparar(consulta['antes'], consulta['depois'])
        linhas.append({'id': identificador, 'canal': canal, **contagens})
    return linhas
