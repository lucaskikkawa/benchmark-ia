"""Entrada textual e consolidação das tarifas emitidas."""

import csv
from io import StringIO
from typing import TypedDict


class Remessa(TypedDict):
    id: str
    peso_g: int
    cupom_centavos: int
    expresso: bool
    remoto: bool
    fragil: bool
    retirada: bool


class Indicador(TypedDict):
    modalidade: str
    quantidade: int
    subtotal_centavos: int
    cupom_usado_centavos: int
    total_centavos: int


INDICADORES = ('expresso', 'remoto', 'fragil', 'retirada')
OBRIGATORIOS = {'id', 'peso_g'}


def _inteiro(texto, minimo):
    texto = texto.strip()
    if not texto or not texto.isascii() or not texto.isdecimal() or len(texto) > 18:
        raise ValueError('valor decimal inválido')
    valor = int(texto)
    if valor < minimo:
        raise ValueError('valor abaixo do mínimo')
    return valor


def _indicador(texto):
    texto = texto.strip().lower()
    if texto in ('', 'nao'):
        return False
    if texto == 'sim':
        return True
    raise ValueError('indicador inválido')


def ler_remessas(texto: str) -> list[Remessa]:
    fonte = StringIO(texto.removeprefix('\ufeff'), newline='')
    leitor = csv.reader(fonte, strict=True)
    remessas = []
    usados = set()
    try:
        cabecalho = next(leitor, [])
        nomes = set(cabecalho)
        if not OBRIGATORIOS <= nomes or len(nomes) != len(cabecalho) or '' in nomes:
            raise ValueError('colunas inválidas')

        for campos in leitor:
            if not campos:
                continue
            if len(campos) != len(cabecalho):
                raise ValueError('largura inválida')

            dados = dict(zip(cabecalho, campos))
            id_remessa = dados['id']
            if not id_remessa or id_remessa in usados:
                raise ValueError('identificador inválido ou repetido')
            usados.add(id_remessa)
            cupom = dados.get('cupom_centavos', '').strip()
            linhas = {chave: _indicador(dados.get(chave, '')) for chave in INDICADORES}
            if linhas['retirada'] and (linhas['expresso'] or linhas['remoto']):
                raise ValueError('modalidades incompatíveis')

            remessas.append({
                'id': id_remessa,
                'peso_g': _inteiro(dados['peso_g'], 1),
                'cupom_centavos': _inteiro(cupom, 0) if cupom else 0,
                **linhas,
            })
    except csv.Error as erro:
        raise ValueError('CSV inválido') from erro

    return remessas


def modalidade(remessa: Remessa) -> str:
    if remessa['retirada']:
        return 'retirada'
    if remessa['expresso']:
        return 'expresso'
    return 'normal'


def resumir_servicos(remessas: list[Remessa], emitidas: list[dict]) -> list[Indicador]:
    por_id = {remessa['id']: modalidade(remessa) for remessa in remessas}
    acumulados = {}
    for linha in emitidas:
        servico = por_id[linha['id']]
        grupo = acumulados.setdefault(servico, {
            'modalidade': servico,
            'quantidade': 0,
            'subtotal_centavos': 0,
            'cupom_usado_centavos': 0,
            'total_centavos': 0,
        })
        grupo['quantidade'] += 1
        for chave in ('subtotal_centavos', 'cupom_usado_centavos', 'total_centavos'):
            grupo[chave] += linha[chave]

    return [acumulados[servico] for servico in sorted(acumulados)]
