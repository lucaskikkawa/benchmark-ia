from collections import Counter
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP

from sensores import POLUENTES_CANONICOS, validar_data, validar_janela_datas
from subindices import CLASSIFICACOES, classificar_iqa

_CATEGORIAS = frozenset(cat for _, cat, _ in CLASSIFICACOES)
_CHAVES_REQ = ("estacao", "iqa", "categoria", "poluente_dominante", "poluentes_empatados")


class DadosInsuficientesError(ValueError):
    """Levantada quando dados válidos são insuficientes para avaliação ou resumo."""


def validar_min_poluentes(min_poluentes: int) -> int:
    if isinstance(min_poluentes, bool) or not isinstance(min_poluentes, int) or min_poluentes < 1:
        raise ValueError("min_poluentes deve ser inteiro >= 1")
    return min_poluentes


def _chave_gravidade(par: tuple[int, dict]) -> tuple[int, int, str, str, str, int]:
    idx, a = par
    return (-a["iqa"], -len(a["poluentes_empatados"]), a["poluente_dominante"], a["estacao"].casefold(), a.get("data", ""), idx)


def _validar_avaliacao_item(aval: dict) -> None:
    if not isinstance(aval, dict) or not all(k in aval for k in _CHAVES_REQ):
        raise ValueError("Item de avaliação inválido")
    iqa_val, emp = aval["iqa"], aval["poluentes_empatados"]
    if not isinstance(aval["estacao"], str) or not aval["estacao"].strip():
        raise ValueError("estacao inválida")
    if isinstance(iqa_val, bool) or not isinstance(iqa_val, int) or not (0 <= iqa_val <= 500):
        raise ValueError("iqa inválido")
    if aval["categoria"] not in _CATEGORIAS or aval["poluente_dominante"] not in POLUENTES_CANONICOS:
        raise ValueError("categoria ou poluente_dominante inválido")
    if not isinstance(emp, list) or not emp or not all(isinstance(p, str) and p in POLUENTES_CANONICOS for p in emp):
        raise ValueError("poluentes_empatados inválido")
    if "data" in aval:
        validar_data(aval["data"])


def montar_avaliacao(subindices: dict[str, int], min_poluentes: int = 1) -> dict:
    min_p = validar_min_poluentes(min_poluentes)
    if not isinstance(subindices, dict):
        raise ValueError("subindices deve ser um dicionário")
    for pol, val in subindices.items():
        if not isinstance(pol, str) or pol not in POLUENTES_CANONICOS:
            raise ValueError(f"Poluente inválido em subindices: {pol}")
        if isinstance(val, bool) or not isinstance(val, int) or not (0 <= val <= 500):
            raise ValueError(f"Subíndice inválido para {pol}: {val}")
    if len(subindices) < min_p:
        raise DadosInsuficientesError("Número insuficiente de medições válidas")
    iqa_val = max(subindices.values())
    empatados = sorted(p for p, v in subindices.items() if v == iqa_val)
    cl = classificar_iqa(iqa_val)
    return {
        "iqa": iqa_val, "categoria": cl["categoria"], "risco": cl["risco"],
        "poluente_dominante": empatados[0], "poluentes_empatados": empatados, "subindices": dict(subindices),
    }


def filtrar_e_ordenar(
    avaliacoes: list[dict], ordenar_por_gravidade: bool = False,
    data_inicio: str | None = None, data_fim: str | None = None,
) -> list[dict]:
    if not isinstance(avaliacoes, list) or not isinstance(ordenar_por_gravidade, bool):
        raise ValueError("Parâmetros inválidos")
    di, df = validar_janela_datas(data_inicio, data_fim)
    filtrar = di is not None or df is not None
    indexados: list[tuple[int, dict]] = []
    for idx, aval in enumerate(avaliacoes):
        _validar_avaliacao_item(aval)
        if filtrar and ((dt := aval.get("data")) is None or (di is not None and dt < di) or (df is not None and dt > df)):
            continue
        indexados.append((idx, aval))
    if ordenar_por_gravidade:
        indexados.sort(key=_chave_gravidade)
    return [aval for _, aval in indexados]


def _na_pos(freq: list[int], pos: int) -> int:
    for iqa_val, qtd in enumerate(freq):
        if pos < qtd:
            return iqa_val
        pos -= qtd
    return 500


def resumir_avaliacoes(avaliacoes: list[dict]) -> dict:
    if not isinstance(avaliacoes, list):
        raise ValueError("avaliacoes deve ser lista")
    for aval in avaliacoes:
        _validar_avaliacao_item(aval)
    if not avaliacoes:
        raise DadosInsuficientesError("Nenhum registro válido disponível para resumo")

    _, critica = min(enumerate(avaliacoes), key=_chave_gravidade)
    total = len(avaliacoes)
    freq = [0] * 501
    contagem = {cat: 0 for _, cat, _ in CLASSIFICACOES}
    freq_dom: Counter[str] = Counter()
    for aval in avaliacoes:
        freq[aval["iqa"]] += 1
        contagem[aval["categoria"]] += 1
        freq_dom[aval["poluente_dominante"]] += 1

    media = (Decimal(sum(i * q for i, q in enumerate(freq))) / Decimal(total)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    mediana = int((Decimal(_na_pos(freq, (total - 1) // 2) + _na_pos(freq, total // 2)) / 2).quantize(Decimal("1"), rounding=ROUND_HALF_EVEN))
    taxa = (Decimal(sum(freq[151:]) * 100) / Decimal(total)).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
    pol_freq = min(freq_dom.items(), key=lambda par: (-par[1], par[0]))[0]
    return {
        "total_estacoes": total, "iqa_maximo": critica["iqa"], "iqa_medio": float(media),
        "iqa_mediano": mediana, "taxa_alerta_pct": float(taxa), "estacao_critica": critica["estacao"],
        "contagem_categorias": contagem, "poluente_mais_frequente": pol_freq,
    }
