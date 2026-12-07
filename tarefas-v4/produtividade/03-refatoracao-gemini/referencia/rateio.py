from decimal import Decimal
from normalizacao import arredondar_centavos, centavos_para_reais, validar_decimal, validar_inteiro

_ZERO = Decimal("0")
_CRITERIOS = {"indice", "maior_peso"}


def validar_criterio(criterio: str) -> str:
    if not isinstance(criterio, str) or criterio not in _CRITERIOS:
        raise ValueError("criterio_desempate deve ser 'indice' ou 'maior_peso'")
    return criterio


def ratear_centavos(
    total_centavos: int, pesos_com_chave: list[tuple[Decimal | int | float, int]],
    criterio_desempate: str = "indice",
) -> list[int]:
    """Rateia total_centavos pelos Maiores Restos em O(N log N) com desempate configurável."""
    total = validar_inteiro(total_centavos, "total_centavos")
    criterio = validar_criterio(criterio_desempate)
    if not isinstance(pesos_com_chave, list) or not pesos_com_chave:
        raise ValueError("pesos_com_chave deve ser lista não vazia")
    validados, soma = [], _ZERO
    for entrada in pesos_com_chave:
        if not isinstance(entrada, tuple) or len(entrada) != 2:
            raise ValueError("Elemento de pesos_com_chave deve ser tupla (peso, chave)")
        p_dec = validar_decimal(entrada[0], "peso")
        chave = validar_inteiro(entrada[1], "chave", minimo=None)
        soma += p_dec
        validados.append((p_dec, chave))
    if soma <= _ZERO:
        raise ValueError("Soma dos pesos deve ser > 0")

    cotas, restos = [], []
    for pos, (p_dec, chave) in enumerate(validados):
        exato = (Decimal(total) * p_dec) / soma
        piso = int(exato)
        cotas.append(piso)
        restos.append((exato - Decimal(piso), p_dec, chave, pos))
    restos.sort(key=(lambda t: (-t[0], -t[1], t[2])) if criterio == "maior_peso" else (lambda t: (-t[0], t[2])))
    for k in range(total - sum(cotas)):
        cotas[restos[k][3]] += 1
    return cotas


def dividir_conta(
    total: float, pessoas: int, pesos: list[float] | None = None,
    criterio_desempate: str = "indice", arredondamento: str = "half_up",
) -> list[float]:
    """Divide o valor total entre pessoas em centavos exatos (igualitária ou ponderada)."""
    criterio = validar_criterio(criterio_desempate)
    total_centavos = arredondar_centavos(validar_decimal(total, "total"), arredondamento)
    n_pessoas = validar_inteiro(pessoas, "pessoas", 1)
    if pesos is None:
        base, resto = divmod(total_centavos, n_pessoas)
        return [centavos_para_reais(base + (1 if i < resto else 0)) for i in range(n_pessoas)]
    if not isinstance(pesos, list) or len(pesos) != n_pessoas:
        raise ValueError("pesos deve ser lista com tamanho igual a pessoas")
    cotas = ratear_centavos(total_centavos, [(p, i) for i, p in enumerate(pesos)], criterio)
    return [centavos_para_reais(c) for c in cotas]
