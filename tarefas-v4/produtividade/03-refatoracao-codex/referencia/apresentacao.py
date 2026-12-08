"""Representações de recibo e de lote sem cálculos de negócio."""

import csv
from decimal import Decimal
from io import StringIO

_COLUNAS = ('id', 'subtotal_centavos', 'cupom_usado_centavos', 'total_centavos')


def formatar_frete(centavos):
    """Produza o texto do recibo individual."""
    reais, resto = divmod(centavos, 100)
    return f'Frete: R$ {Decimal(reais):f},{resto:02d}'


def formatar_csv(remessas):
    """Serialize as linhas emitidas, inclusive quando não houver remessas."""
    saida = StringIO(newline='')
    escritor = csv.writer(saida, lineterminator='\r\n')
    escritor.writerow(_COLUNAS)
    for remessa in remessas:
        escritor.writerow([
            remessa['id'],
            *(format(Decimal(remessa[coluna]), 'f') for coluna in _COLUNAS[1:]),
        ])
    return saida.getvalue()
