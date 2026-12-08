from datetime import timedelta


def proxima_coleta(dia, feriados=()):
    while dia.weekday() >= 5 or dia in feriados:
        dia += timedelta(days=1)
    return dia


def datas_de_coleta(inicio, fim, feriados=()):
    dias = []
    while inicio <= fim:
        if inicio.weekday() < 5 and inicio not in feriados:
            dias.append(inicio)
        inicio += timedelta(days=1)
    return dias
