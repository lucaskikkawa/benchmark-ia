"""Fachada de fretes individuais e emissão sequencial de um lote."""

from apresentacao import formatar_csv, formatar_frete
from tarifas import detalhar_frete
from lote_csv import ler_remessas, resumir_servicos


def calcular_frete(
    peso_g, expresso=False, cupom_centavos=0, *, remoto=False, fragil=False, retirada=False
):
    tarifa = detalhar_frete(
        peso_g,
        expresso,
        cupom_centavos,
        remoto=remoto,
        fragil=fragil,
        retirada=retirada,
    )
    return tarifa['total_centavos']


def recibo(
    peso_g, expresso=False, cupom_centavos=0, *, remoto=False, fragil=False, retirada=False
):
    centavos = calcular_frete(
        peso_g,
        expresso,
        cupom_centavos,
        remoto=remoto,
        fragil=fragil,
        retirada=retirada,
    )
    return formatar_frete(centavos)


def _dados_remessa(remessa, ids):
    id_remessa = remessa.get('id')
    if not isinstance(id_remessa, str) or not id_remessa or id_remessa in ids:
        raise ValueError('identificador inválido ou repetido')
    if 'peso_g' not in remessa:
        raise ValueError('peso ausente')
    cupom = remessa.get('cupom_centavos', 0)
    if type(cupom) is not int or cupom < 0:
        raise ValueError('cupom inválido')
    ids.add(id_remessa)
    return id_remessa, cupom


def emitir_lote(remessas, teto_cupons=None):
    """Emita remessas em ordem, debitando apenas descontos concedidos."""
    if teto_cupons is not None and (type(teto_cupons) is not int or teto_cupons < 0):
        raise ValueError('teto de cupons inválido')

    ids = set()
    linhas = []
    saldo = teto_cupons
    cupom_usado = 0
    total = 0
    for remessa in remessas:
        id_remessa, pedido = _dados_remessa(remessa, ids)
        autorizado = pedido if saldo is None else min(pedido, saldo)
        tarifa = detalhar_frete(
            remessa['peso_g'],
            remessa.get('expresso', False),
            autorizado,
            remoto=remessa.get('remoto', False),
            fragil=remessa.get('fragil', False),
            retirada=remessa.get('retirada', False),
        )
        linhas.append({'id': id_remessa, **tarifa})
        gasto = tarifa['cupom_usado_centavos']
        total += tarifa['total_centavos']
        cupom_usado += gasto
        if saldo is not None:
            saldo -= gasto

    return {
        'remessas': linhas,
        'total_centavos': total,
        'cupom_usado_centavos': cupom_usado,
        'saldo_cupons_centavos': saldo,
        'csv': formatar_csv(linhas),
    }


def emitir_lote_csv(texto, teto_cupons=None):
    remessas = ler_remessas(texto)
    resultado = emitir_lote(remessas, teto_cupons)
    resultado['servicos'] = resumir_servicos(remessas, resultado['remessas'])
    return resultado
