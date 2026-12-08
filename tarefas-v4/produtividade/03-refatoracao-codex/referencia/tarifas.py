"""Valores de tarifa em centavos, sem formatação ou estado de lote."""


def _validar(peso_g, cupom_centavos, expresso, remoto, fragil, retirada):
    if type(peso_g) is not int or peso_g <= 0:
        raise ValueError('peso inválido')
    if type(cupom_centavos) is not int or cupom_centavos < 0:
        raise ValueError('cupom inválido')
    if any(type(opcao) is not bool for opcao in (expresso, remoto, fragil, retirada)):
        raise ValueError('indicador inválido')
    if retirada and (expresso or remoto):
        raise ValueError('modalidades incompatíveis')


def _tarifa_peso(peso_g, retirada):
    excedente = max(0, peso_g - 1000)
    blocos = (excedente + 499) // 500
    return 750 + 225 * blocos - (125 if retirada else 0)


def detalhar_frete(
    peso_g, expresso=False, cupom_centavos=0, *, remoto=False, fragil=False, retirada=False
):
    """Calcule o valor a pagar e a parcela efetiva de cupom."""
    _validar(peso_g, cupom_centavos, expresso, remoto, fragil, retirada)
    subtotal = _tarifa_peso(peso_g, retirada)
    if remoto:
        subtotal += (subtotal + 9) // 10
    if expresso:
        subtotal += 480
    elif fragil:
        subtotal += 275

    piso = 275 if fragil else 0
    abatimento = min(cupom_centavos, subtotal - piso)
    if remoto:
        abatimento = min(abatimento, subtotal // 2)

    return {
        'subtotal_centavos': subtotal,
        'cupom_usado_centavos': abatimento,
        'total_centavos': subtotal - abatimento,
    }
