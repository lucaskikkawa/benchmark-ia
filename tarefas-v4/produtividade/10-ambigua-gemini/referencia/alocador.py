from decimal import Decimal, localcontext, ROUND_FLOOR
from validacao import ZERO, exigir_decimal, normalizar_nome

_CHAVES_DADOS = ("orcamento", "unidade", "disciplinas")
_CHAVES_DISC = ("nome", "peso", "defasagem", "congelada", "horas_min", "horas_max")


def _validar_juncao(disciplinas: list[dict], unidade: Decimal, orcamento: Decimal) -> Decimal:
    if not isinstance(disciplinas, list):
        raise TypeError("disciplinas deve ser list")
    vistos: set[str] = set()
    soma_min = ZERO
    for idx, item in enumerate(disciplinas):
        if not isinstance(item, dict):
            raise TypeError(f"disciplinas[{idx}] deve ser dict")
        if any(k not in item for k in _CHAVES_DISC):
            raise ValueError(f"chaves ausentes em disciplinas[{idx}]")
        nome, cong = item["nome"], item["congelada"]
        if not isinstance(nome, str) or not isinstance(cong, bool):
            raise TypeError("nome deve ser str e congelada bool")
        peso = exigir_decimal(item["peso"], "peso")
        defasagem = exigir_decimal(item["defasagem"], "defasagem", nao_neg=True)
        h_min = exigir_decimal(item["horas_min"], "horas_min", nao_neg=True)
        h_max = None if item["horas_max"] is None else exigir_decimal(item["horas_max"], "horas_max", nao_neg=True)
        if not nome or normalizar_nome(nome) != nome or nome.casefold() in vistos:
            raise ValueError(f"nome não normalizado ou duplicado: {nome!r}")
        vistos.add(nome.casefold())
        if peso <= ZERO or h_min % unidade != 0 or (h_max is not None and (h_max % unidade != 0 or h_min > h_max)):
            raise ValueError("atributos ou limites inválidos na junção")
        if cong and h_min > ZERO:
            raise ValueError("disciplina congelada com horas_min > 0")
        soma_min += ZERO if cong else h_min
    if soma_min > orcamento:
        raise ValueError("soma de horas_min excede orçamento")
    return soma_min


def quantizar_maiores_restos(
    disciplinas: list[dict], cotas_continuas: list[Decimal], alvo_total: Decimal, unidade: Decimal,
) -> list[Decimal]:
    if not isinstance(disciplinas, list) or not isinstance(cotas_continuas, list):
        raise TypeError("disciplinas e cotas_continuas devem ser listas")
    alvo = exigir_decimal(alvo_total, "alvo_total", nao_neg=True)
    unid = exigir_decimal(unidade, "unidade")
    if unid <= ZERO or alvo % unid != 0 or len(disciplinas) != len(cotas_continuas):
        raise ValueError("parâmetros inconsistentes em quantizar_maiores_restos")

    with localcontext() as ctx:
        ctx.prec = 50
        pisos: list[Decimal] = []
        restos: list[Decimal] = []
        for idx, (disc, cota) in enumerate(zip(disciplinas, cotas_continuas)):
            if not isinstance(disc, dict):
                raise TypeError(f"disciplinas[{idx}] deve ser dict")
            c = exigir_decimal(cota, f"cotas_continuas[{idx}]", nao_neg=True)
            piso = ((c / unid).to_integral_value(rounding=ROUND_FLOOR) * unid).quantize(unid)
            pisos.append(piso)
            restos.append(c - piso)

        soma_pisos = sum(pisos, ZERO)
        if soma_pisos > alvo:
            raise ValueError("soma dos pisos excede alvo_total")
        sobra = int((alvo - soma_pisos) // unid)
        if sobra > 0:
            elegiveis = [
                i for i, d in enumerate(disciplinas)
                if not d["congelada"] and (d["horas_max"] is None or pisos[i] + unid <= d["horas_max"])
            ]
            if len(elegiveis) < sobra:
                raise ValueError("disciplinas elegíveis insuficientes para sobras")
            elegiveis.sort(key=lambda i: (
                -restos[i], -disciplinas[i]["defasagem"], -disciplinas[i]["peso"],
                disciplinas[i]["nome"].casefold(), disciplinas[i]["nome"],
            ))
            for i in elegiveis[:sobra]:
                pisos[i] = (pisos[i] + unid).quantize(unid)
        return pisos


def _water_filling(disciplinas: list[dict], restante: Decimal) -> list[Decimal]:
    aloc = [ZERO if d["congelada"] else d["horas_min"] for d in disciplinas]
    ativas = [i for i, d in enumerate(disciplinas) if not d["congelada"] and (d["horas_max"] is None or aloc[i] < d["horas_max"])]
    while restante > ZERO and ativas:
        escores = [disciplinas[i]["peso"] * disciplinas[i]["defasagem"] for i in ativas]
        soma_esc = sum(escores, ZERO)
        if soma_esc == ZERO:
            escores = [disciplinas[i]["peso"] for i in ativas]
            soma_esc = sum(escores, ZERO)
        deltas = [(restante * esc) / soma_esc for esc in escores]
        saturadas = [
            i for i, delta in zip(ativas, deltas)
            if disciplinas[i]["horas_max"] is not None and aloc[i] + delta >= disciplinas[i]["horas_max"]
        ]
        if saturadas:
            sat_set = set(saturadas)
            consumido = sum((disciplinas[i]["horas_max"] - aloc[i] for i in saturadas), ZERO)
            for i in saturadas:
                aloc[i] = disciplinas[i]["horas_max"]
            restante = max(ZERO, restante - consumido)
            ativas = [i for i in ativas if i not in sat_set]
        else:
            for i, delta in zip(ativas, deltas):
                aloc[i] += delta
            restante = ZERO
    return aloc


def alocar_horas(dados_validados: dict) -> dict:
    if not isinstance(dados_validados, dict):
        raise TypeError("dados_validados deve ser dict")
    if any(k not in dados_validados for k in _CHAVES_DADOS):
        raise ValueError("chaves obrigatórias ausentes em dados_validados")

    with localcontext() as ctx:
        ctx.prec = 50
        orcamento = exigir_decimal(dados_validados["orcamento"], "orcamento", nao_neg=True)
        unidade = exigir_decimal(dados_validados["unidade"], "unidade")
        if unidade <= ZERO or orcamento % unidade != 0:
            raise ValueError("orcamento ou unidade inválidos")
        disciplinas = dados_validados["disciplinas"]
        soma_min = _validar_juncao(disciplinas, unidade, orcamento)

        zero_q = ZERO.quantize(unidade)
        if not disciplinas:
            return {"total_horas": zero_q, "horas_nao_alocadas": orcamento.quantize(unidade), "itens": []}

        todas_finitas = all(d["congelada"] or d["horas_max"] is not None for d in disciplinas)
        cap_total = sum((zero_q if d["congelada"] else d["horas_max"] for d in disciplinas), zero_q) if todas_finitas else None

        if cap_total is not None and cap_total <= orcamento:
            horas_finais = [zero_q if d["congelada"] else d["horas_max"].quantize(unidade) for d in disciplinas]
            total_dec, nao_aloc = cap_total.quantize(unidade), (orcamento - cap_total).quantize(unidade)
        else:
            cotas = _water_filling(disciplinas, orcamento - soma_min)
            horas_finais = quantizar_maiores_restos(disciplinas, cotas, orcamento, unidade)
            total_dec, nao_aloc = orcamento.quantize(unidade), zero_q

    return {
        "total_horas": total_dec,
        "horas_nao_alocadas": nao_aloc,
        "itens": [
            {"nome": d["nome"], "horas": horas_finais[i], "defasagem": d["defasagem"], "peso": d["peso"], "congelada": d["congelada"]}
            for i, d in enumerate(disciplinas)
        ],
    }
