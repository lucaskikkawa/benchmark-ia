"""Valide e congele o contrato de entrada para o rateio."""

from typing import NotRequired, TypedDict


class LinhaPedido(TypedDict):
    id: str
    valor: int
    limite: NotRequired[int]
    prioridade: NotRequired[int]
    fixo: NotRequired[int]
    grupo: NotRequired[str]


class DadosRateio(TypedDict):
    valores: list[int]
    capacidades: list[int]
    prioridades: list[int]
    fixos: list[int]
    efetivo: int


def _opcional(valores: list[int] | None, padrao: list[int], nome: str) -> list[int]:
    if valores is None:
        return padrao
    if len(valores) != len(padrao):
        raise ValueError(f'comprimento inválido para {nome}')
    return list(valores)


def _validar_vetor(vetor: list[int], nome: str, *, permite_negativo: bool = False) -> None:
    for valor in vetor:
        if type(valor) is not int:
            raise ValueError(f'{nome} aceita apenas inteiros')
        if not permite_negativo and valor < 0:
            raise ValueError(f'{nome} não aceita valores negativos')


def _validar_basicos(valores: list[int], desconto: int) -> None:
    if type(desconto) is not int or desconto < 0:
        raise ValueError('desconto inválido')
    _validar_vetor(valores, 'valores')


def _capacidades(valores: list[int], limites: list[int] | None) -> list[int]:
    permitidos = _opcional(limites, valores, 'limites')
    _validar_vetor(permitidos, 'limites')

    return [min(valor, limite) for valor, limite in zip(valores, permitidos)]


def _validar_fixos(fixos: list[int], capacidades: list[int], efetivo: int) -> None:
    if any(not 0 <= fixo <= capacidade for fixo, capacidade in zip(fixos, capacidades)):
        raise ValueError('fixo fora da capacidade')
    if sum(fixos) > efetivo:
        raise ValueError('fixos excedem o desconto')


def preparar(
    valores: list[int],
    desconto: int,
    *,
    limites: list[int] | None = None,
    prioridades: list[int] | None = None,
    fixos: list[int] | None = None,
) -> DadosRateio:
    """Forneça todos os vetores alinhados e o desconto já limitado."""
    _validar_basicos(valores, desconto)
    capacidades = _capacidades(valores, limites)
    n = len(valores)
    criterios = _opcional(prioridades, [0] * n, 'prioridades')
    parcelas_fixas = _opcional(fixos, [0] * n, 'fixos')
    _validar_vetor(criterios, 'prioridades', permite_negativo=True)
    _validar_vetor(parcelas_fixas, 'fixos')
    efetivo = min(desconto, sum(capacidades))
    _validar_fixos(parcelas_fixas, capacidades, efetivo)

    return {
        'valores': list(valores),
        'capacidades': capacidades,
        'prioridades': criterios,
        'fixos': parcelas_fixas,
        'efetivo': efetivo,
    }


class GruposRateio(TypedDict):
    indices: list[list[int]]
    dados: DadosRateio


def preparar_grupos(dados: DadosRateio, grupos: list[str], tetos: dict[str, int]) -> GruposRateio:
    if len(grupos) != len(dados['valores']):
        raise ValueError('grupo ausente')
    indices: dict[str, list[int]] = {}
    for i, grupo in enumerate(grupos):
        if not isinstance(grupo, str) or not grupo:
            raise ValueError('grupo inválido')
        indices.setdefault(grupo, []).append(i)
    if any(grupo not in indices or type(teto) is not int or teto < 0 for grupo, teto in tetos.items()):
        raise ValueError('teto de grupo inválido')

    valores, limites, prioridades, fixos = [], [], [], []
    for grupo, membros in indices.items():
        valores.append(sum(dados['valores'][i] for i in membros))
        capacidade = sum(dados['capacidades'][i] for i in membros)
        limites.append(min(capacidade, tetos.get(grupo, capacidade)))
        prioridades.append(max(dados['prioridades'][i] for i in membros))
        fixos.append(sum(dados['fixos'][i] for i in membros))

    resumo = preparar(valores, dados['efetivo'], limites=limites, prioridades=prioridades, fixos=fixos)
    return {'indices': list(indices.values()), 'dados': resumo}
