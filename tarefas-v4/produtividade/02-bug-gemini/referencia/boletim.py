from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP
from leitor import normalizar_texto

_ZERO, _MEIO, _TRES, _CINCO, _SEIS, _SETE, _DEZ, _CEM = (
    Decimal("0"), Decimal("0.5"), Decimal("3.0"), Decimal("5.0"),
    Decimal("6.0"), Decimal("7.0"), Decimal("10.0"), Decimal("100"),
)
_FREQ_MIN, _FREQ_BONUS = Decimal("75.00"), Decimal("95.00")
MODOS_ARREDONDAMENTO = {"half_up": ROUND_HALF_UP, "half_even": ROUND_HALF_EVEN}


def _para_decimal(valor, nome: str) -> Decimal:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise ValueError(f"{nome} deve ser numérico")
    if isinstance(valor, float) and (valor != valor or valor in (float("inf"), float("-inf"))):
        raise ValueError(f"{nome} inválido")
    return Decimal(str(valor))


def _arredondar(valor: Decimal, casas: str, modo: str) -> Decimal:
    return valor.quantize(Decimal(casas), rounding=modo)


def _validar_int(valor, nome: str, minimo: int, maximo: int | None = None) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < minimo:
        raise ValueError(f"{nome} inválido")
    if maximo is not None and valor > maximo:
        raise ValueError(f"{nome} acima do máximo")
    return valor


def _calcular_media(itens: list[dict], bonus_aplicado: bool, modo: str) -> Decimal:
    soma_pond = sum((it["nota_efetiva"] * it["peso"] for it in itens), _ZERO)
    soma_pesos = sum((it["peso"] for it in itens), _ZERO)
    media = _arredondar(soma_pond / soma_pesos, "0.1", modo)
    return min(_DEZ, media + _MEIO) if bonus_aplicado else media


def _tem_pendencia(itens: list[dict]) -> bool:
    return any(it["obrigatoria"] and it["nota_efetiva"] < _TRES for it in itens)


def avaliar_aluno(
    avaliacoes: list[dict], presencas: int, total_aulas: int, nota_recuperacao: float | None = None,
    faltas_abonadas: int = 0, descartar_menor: bool = False, bonus_assiduidade: bool = False,
    teto_recuperacao: float | None = None, arredondamento: str = "half_up",
) -> dict:
    """Calcula frequência, médias, bônus, recuperação e situação final do aluno."""
    if not isinstance(avaliacoes, list) or not avaliacoes:
        raise ValueError("avaliacoes deve ser lista não vazia")
    if not isinstance(arredondamento, str) or arredondamento not in MODOS_ARREDONDAMENTO:
        raise ValueError("arredondamento inválido")
    modo = MODOS_ARREDONDAMENTO[arredondamento]

    total_aulas = _validar_int(total_aulas, "total_aulas", 1)
    presencas = _validar_int(presencas, "presencas", 0, total_aulas)
    faltas_abonadas = _validar_int(faltas_abonadas, "faltas_abonadas", 0, total_aulas - presencas)
    if not isinstance(descartar_menor, bool) or not isinstance(bonus_assiduidade, bool):
        raise ValueError("Flags booleanas inválidas")

    rec_dec = None if nota_recuperacao is None else _para_decimal(nota_recuperacao, "nota_recuperacao")
    if rec_dec is not None and (rec_dec < _ZERO or rec_dec > _DEZ):
        raise ValueError("nota_recuperacao fora de [0, 10]")
    teto_dec = None if teto_recuperacao is None else _para_decimal(teto_recuperacao, "teto_recuperacao")
    if teto_dec is not None and (teto_dec < _ZERO or teto_dec > _DEZ):
        raise ValueError("teto_recuperacao fora de [0, 10]")

    itens, codigos_vistos, soma_pesos = [], set(), _ZERO
    for idx, av in enumerate(avaliacoes):
        if not isinstance(av, dict) or "nota" not in av or "peso" not in av:
            raise ValueError("Avaliação deve conter 'nota' e 'peso'")
        nota, peso = _para_decimal(av["nota"], "nota"), _para_decimal(av["peso"], "peso")
        if nota < _ZERO or nota > _DEZ or peso < _ZERO:
            raise ValueError("nota ou peso fora do intervalo")
        obrig, recup = av.get("obrigatoria", False), av.get("recuperavel", True)
        if not isinstance(obrig, bool) or not isinstance(recup, bool):
            raise ValueError("obrigatoria e recuperavel devem ser bool")
        dias_atraso = _validar_int(av.get("dias_atraso", 0), "dias_atraso", 0)
        penalidade = _para_decimal(av.get("penalidade_atraso_dia", 0.5), "penalidade_atraso_dia")
        if penalidade < _ZERO:
            raise ValueError("penalidade_atraso_dia deve ser >= 0")
        if (cod_raw := av.get("codigo")) is not None:
            cod_key = normalizar_texto(cod_raw).casefold()
            if cod_key in codigos_vistos:
                raise ValueError("codigo duplicado")
            codigos_vistos.add(cod_key)

        soma_pesos += peso
        itens.append({
            "idx": idx, "peso": peso, "obrigatoria": obrig, "recuperavel": recup,
            "dias_atraso": dias_atraso, "nota_efetiva": max(_ZERO, nota - Decimal(dias_atraso) * penalidade),
        })

    if soma_pesos <= _ZERO:
        raise ValueError("Soma dos pesos deve ser > 0")

    ativos = list(itens)
    if descartar_menor:
        elegiveis = [
            (it["nota_efetiva"], -it["peso"], it["idx"], pos)
            for pos, it in enumerate(ativos)
            if not it["obrigatoria"] and it["peso"] > _ZERO and (soma_pesos - it["peso"]) > _ZERO
        ]
        if elegiveis:
            ativos.pop(min(elegiveis)[3])

    freq_real = _arredondar((Decimal(presencas) / Decimal(total_aulas)) * _CEM, "0.01", modo)
    freq = _arredondar((Decimal(presencas + faltas_abonadas) / Decimal(total_aulas)) * _CEM, "0.01", modo)
    bonus_aplicado = bonus_assiduidade and freq_real >= _FREQ_BONUS and not any(it["dias_atraso"] > 0 for it in ativos)

    media_ini = _calcular_media(ativos, bonus_aplicado, modo)
    media_fin, rec_aplicada, pend_ini = media_ini, False, _tem_pendencia(ativos)

    if freq < _FREQ_MIN:
        situacao = "reprovado_falta"
    elif media_ini >= _SETE and not pend_ini:
        situacao = "aprovado"
    elif rec_dec is None:
        situacao = "recuperacao" if media_ini >= _CINCO else "reprovado_nota"
    else:
        finais = [dict(it) for it in ativos]
        if pend_ini:
            cands = [p for p, it in enumerate(finais) if it["obrigatoria"] and it["nota_efetiva"] < _TRES and it["recuperavel"]]
        else:
            cands = [p for p, it in enumerate(finais) if it["peso"] > _ZERO and it["recuperavel"]]
        if cands:
            alvo = min(cands, key=lambda p: (finais[p]["nota_efetiva"], -finais[p]["peso"], finais[p]["idx"]))
            if rec_dec > finais[alvo]["nota_efetiva"]:
                finais[alvo]["nota_efetiva"] = rec_dec
                rec_aplicada = True
                media_rec = _calcular_media(finais, bonus_aplicado, modo)
                media_fin = (
                    max(media_ini, min(media_rec, _arredondar(teto_dec, "0.1", modo)))
                    if teto_dec is not None else media_rec
                )
        situacao = "aprovado_recuperacao" if media_fin >= _SEIS and not _tem_pendencia(finais) else "reprovado_nota"

    return {
        "media_inicial": float(media_ini), "media_final": float(media_fin),
        "frequencia": float(freq), "situacao": situacao,
        "bonus_aplicado": bonus_aplicado, "recuperacao_aplicada": rec_aplicada,
    }
