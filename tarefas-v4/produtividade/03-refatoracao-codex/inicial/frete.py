import csv
from io import StringIO


def recibo(peso_g, expresso=False, cupom_centavos=0, *, remoto=False, fragil=False, retirada=False):
    if peso_g <= 0 or cupom_centavos < 0:
        raise ValueError('peso ou cupom fora do limite')
    blocos = (max(0, peso_g - 1000) + 499) // 500
    centavos = max(0, 750 + 225 * blocos + (480 if expresso else 0) - cupom_centavos)
    return f'Frete: R$ {centavos // 100},{centavos % 100:02d}'


def emitir_lote(remessas, teto_cupons=None):
    # A emissão legada repete parte do cálculo e consome o cupom solicitado.
    buffer = StringIO(newline='')
    escritor = csv.writer(buffer)
    escritor.writerow(['id', 'subtotal_centavos', 'cupom_usado_centavos', 'total_centavos'])
    linhas = []
    saldo = teto_cupons
    for remessa in remessas:
        peso = remessa['peso_g']
        blocos = (max(0, peso - 1000) + 499) // 500
        subtotal = 750 + 225 * blocos + (480 if remessa.get('expresso') else 0)
        cupom = remessa.get('cupom_centavos', 0)
        if saldo is not None:
            cupom = min(cupom, saldo)
            saldo -= cupom
        linha = {
            'id': remessa['id'],
            'subtotal_centavos': subtotal,
            'cupom_usado_centavos': cupom,
            'total_centavos': max(0, subtotal - cupom),
        }
        linhas.append(linha)
        escritor.writerow(linha.values())
    return {
        'remessas': linhas,
        'total_centavos': sum(linha['total_centavos'] for linha in linhas),
        'cupom_usado_centavos': sum(linha['cupom_usado_centavos'] for linha in linhas),
        'saldo_cupons_centavos': saldo,
        'csv': buffer.getvalue(),
    }
