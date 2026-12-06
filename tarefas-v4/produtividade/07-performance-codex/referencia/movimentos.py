from bisect import bisect_left, bisect_right


def contar_janelas(instantes, janelas):
    ordenados = sorted(instantes)
    return [
        bisect_right(ordenados, fim) - bisect_left(ordenados, inicio)
        if inicio <= fim else 0
        for inicio, fim in janelas
    ]
