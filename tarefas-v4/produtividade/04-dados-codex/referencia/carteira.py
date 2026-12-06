import csv
import re
from datetime import date
from decimal import Decimal
from io import StringIO


def resumir(csv_texto):
    lancamentos = csv.reader(StringIO(csv_texto))
    next(lancamentos, None)
    vistos = set()
    grupos = {}
    for linha in lancamentos:
        if len(linha) != 5:
            continue
        id_, dia, categoria, tipo, valor = (campo.strip() for campo in linha)
        if not id_ or id_ in vistos or not categoria or tipo not in ('credito', 'debito'):
            continue
        if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', dia) or not re.fullmatch(r'[0-9]+', valor):
            continue
        try:
            date.fromisoformat(dia)
        except ValueError:
            continue
        centavos = int(Decimal(valor))
        if centavos == 0:
            continue
        vistos.add(id_)
        totais = grupos.setdefault((dia[:7], categoria), {'credito': 0, 'debito': 0})
        totais[tipo] += centavos
    return [
        {'mes': mes, 'categoria': categoria, **totais, 'saldo': totais['credito'] - totais['debito']}
        for (mes, categoria), totais in sorted(grupos.items())
    ]
