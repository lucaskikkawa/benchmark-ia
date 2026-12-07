def distribuir(unidades, numero, *, sobra_no_fim=False, carencia=0):
    if numero == 0: return []
    if unidades < 0 or numero < 1 or not 0 <= carencia < numero:
        raise ValueError('distribuição inválida')
    pagantes = numero - carencia
    base, sobra = divmod(unidades, pagantes)
    inicio = pagantes - sobra if sobra_no_fim else 0
    return [0] * carencia + [
        base + int(inicio <= i < inicio + sobra) for i in range(pagantes)
    ]
