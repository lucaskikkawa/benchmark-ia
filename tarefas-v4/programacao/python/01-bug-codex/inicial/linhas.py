def preparar(valores, desconto, *, limites=None, prioridades=None, fixos=None):
    # O código antigo ignorava os limites das linhas.
    return {
        'valores': valores, 'capacidades': valores,
        'prioridades': prioridades or [0]*len(valores),
        'fixos': fixos or [0]*len(valores), 'efetivo': desconto,
    }
