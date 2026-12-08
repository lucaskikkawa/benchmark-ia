"""Aplicação de créditos sobre uma cobrança já calculada."""

from typing import TypedDict


class Aplicacao(TypedDict):
    codigo: str
    mercadoria_centavos: int
    frete_centavos: int
    saldo_centavos: int


class Pagamento(TypedDict):
    aplicacoes: list[Aplicacao]
    saldo_mercadoria_centavos: int
    saldo_frete_centavos: int
    total_a_cobrar_centavos: int
    parcelas: list[int]


def _validar_centavos(valor):
    if type(valor) is not int or valor < 0:
        raise ValueError('centavos inválidos')


def parcelar(total, quantidade):
    _validar_centavos(total)
    if type(quantidade) is not int or quantidade <= 0:
        raise ValueError('quantidade de parcelas inválida')

    base, resto = divmod(total, quantidade)
    return [base + int(indice < resto) for indice in range(quantidade)]


def _ler_credito(credito, usados):
    if not isinstance(credito, dict):
        raise ValueError('crédito inválido')

    codigo = credito.get('codigo')
    if not isinstance(codigo, str) or not codigo or codigo in usados:
        raise ValueError('código inválido ou repetido')

    valor = credito.get('valor_centavos')
    _validar_centavos(valor)
    destino = credito.get('destino', 'livre')
    if destino not in ('mercadoria', 'frete', 'livre'):
        raise ValueError('destino inválido')

    usados.add(codigo)
    return codigo, valor, destino


def aplicar_creditos(
    mercadoria_centavos: int,
    frete_centavos: int,
    creditos,
    *,
    parcelas: int = 1,
) -> Pagamento:
    _validar_centavos(mercadoria_centavos)
    _validar_centavos(frete_centavos)
    if type(parcelas) is not int or parcelas <= 0:
        raise ValueError('quantidade de parcelas inválida')

    mercadoria = mercadoria_centavos
    frete = frete_centavos
    usados = set()
    aplicacoes = []

    for credito in creditos:
        codigo, valor, destino = _ler_credito(credito, usados)
        saldo = valor

        usado_mercadoria = 0
        if destino in ('mercadoria', 'livre'):
            usado_mercadoria = min(saldo, mercadoria)
            mercadoria -= usado_mercadoria
            saldo -= usado_mercadoria

        usado_frete = 0
        if destino in ('frete', 'livre'):
            usado_frete = min(saldo, frete)
            frete -= usado_frete
            saldo -= usado_frete

        aplicacoes.append({
            'codigo': codigo,
            'mercadoria_centavos': usado_mercadoria,
            'frete_centavos': usado_frete,
            'saldo_centavos': saldo,
        })

    total_a_cobrar = mercadoria + frete
    return {
        'aplicacoes': aplicacoes,
        'saldo_mercadoria_centavos': mercadoria,
        'saldo_frete_centavos': frete,
        'total_a_cobrar_centavos': total_a_cobrar,
        'parcelas': parcelar(total_a_cobrar, parcelas),
    }


def estornar_parcelas(parcelas, valor_centavos):
    """Credite primeiro as parcelas com posição mais alta."""
    _validar_centavos(valor_centavos)
    for parcela in parcelas:
        _validar_centavos(parcela)
    if valor_centavos > sum(parcelas):
        raise ValueError('estorno acima da cobrança')

    creditos = [0] * len(parcelas)
    saldo = valor_centavos
    for i in range(len(parcelas) - 1, -1, -1):
        creditos[i] = min(parcelas[i], saldo)
        saldo -= creditos[i]
        if saldo == 0:
            break
    return creditos
