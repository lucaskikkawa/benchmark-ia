"""Etapa 2: regras de tarifa (integração, pico, tipo de cartão e teto diário)."""

TARIFAS = {"onibus": 500, "metro": 550, "trem": 550}
FATOR_TIPO = {"comum": (1, 1), "estudante": (1, 2), "idoso": (0, 1)}  # (numerador, denominador)
JANELA_INTEGRACAO = 120  # minutos
MAX_INTEGRACOES = 2
TETO_DIARIO = 2000  # centavos
PICOS = ((6 * 60, 9 * 60), (17 * 60, 20 * 60))  # [início, fim) em minutos
ACRESCIMO_PICO_PCT = 10
NOTURNO = (0, 5 * 60)  # [início, fim) em minutos
DESCONTO_NOTURNO_PCT = 20


def em_pico(minuto: int) -> bool:
    return any(inicio <= minuto < fim for inicio, fim in PICOS)


def preco_base(modo: str, minuto: int) -> int:
    """Preço do modo (TARIFAS) no horário: +ACRESCIMO_PICO_PCT % no pico (acréscimo arredondado
    para cima); -DESCONTO_NOTURNO_PCT % na madrugada (desconto arredondado para baixo)."""
    if modo not in TARIFAS:
        raise ValueError(f"modo inválido: {modo!r}")
    preco = TARIFAS[modo]
    if em_pico(minuto):
        preco += -(-preco * ACRESCIMO_PICO_PCT // 100)
    elif NOTURNO[0] <= minuto < NOTURNO[1]:
        preco -= preco * DESCONTO_NOTURNO_PCT // 100
    return preco


def aplicar_tipo(valor: int, tipo: str) -> int:
    """Valor pelo tipo de cartão (estudante: metade, divisão inteira; idoso: 0)."""
    if tipo not in FATOR_TIPO:
        raise ValueError(f"tipo inválido: {tipo!r}")
    numerador, denominador = FATOR_TIPO[tipo]
    return valor * numerador // denominador


def aplicar_teto(acumulado: int, valor: int) -> int:
    """Quanto de `valor` ainda cabe até TETO_DIARIO; nunca negativo."""
    return max(0, min(valor, TETO_DIARIO - acumulado))


def tarifar(viagens: list[dict], pago_antes: dict[str, int] | None = None) -> list[dict]:
    """Uma cobrança por viagem, na mesma ordem:
    {"cartao", "minuto", "modo", "valor": int, "cheio": int, "integracao": bool}, em que
    "cheio" = aplicar_tipo(preco_base) (sem integração nem teto). Não modifica `viagens`.

    Integração: o cartão tem viagem cheia anterior, a atual ocorre até JANELA_INTEGRACAO
    minutos depois dela (diferença <= janela, pode ser negativa), houve menos de
    MAX_INTEGRACOES integrações desde ela e o modo difere do da última viagem do cartão;
    paga max(0, preço atual - preço da cheia). Senão, a viagem vira a nova cheia.

    `pago_antes` ({cartao: centavos} já pagos em processamentos anteriores do dia) entra no
    acumulado do teto, mas não no "valor". Não é modificado.
    """
    pago_antes = pago_antes or {}
    estado: dict[str, dict] = {}
    cobrancas = []
    for v in viagens:
        e = estado.setdefault(v["cartao"], {"pago": pago_antes.get(v["cartao"], 0), "cheia": None,
                                            "integracoes": 0, "ultimo_modo": None})
        preco = preco_base(v["modo"], v["minuto"])
        cheia = e["cheia"]
        integra = (cheia is not None and v["minuto"] - cheia["minuto"] <= JANELA_INTEGRACAO
                   and e["integracoes"] < MAX_INTEGRACOES and v["modo"] != e["ultimo_modo"])
        if integra:
            valor = max(0, preco - cheia["preco"])
            e["integracoes"] += 1
        else:
            valor = preco
            e["cheia"] = {"minuto": v["minuto"], "preco": preco}
            e["integracoes"] = 0
        e["ultimo_modo"] = v["modo"]
        valor = aplicar_teto(e["pago"], aplicar_tipo(valor, v["tipo"]))
        e["pago"] += valor
        cobrancas.append({"cartao": v["cartao"], "minuto": v["minuto"], "modo": v["modo"], "valor": valor,
                          "cheio": aplicar_tipo(preco, v["tipo"]), "integracao": integra})
    return cobrancas
