from decimal import Decimal
import normalizacao as norm
from rateio import ratear_centavos, validar_criterio

_ZERO, _CEM = Decimal("0"), Decimal("100")


def _exigir_cat_norm(cat, campo: str) -> str:
    if not isinstance(cat, str) or cat != norm.normalizar_texto(cat, campo).casefold():
        raise ValueError(f"{campo} deve chegar normalizada (NFC, espaços colapsados e casefold)")
    return cat


def _exigir_decimal(valor, campo: str, maximo: Decimal | None = None) -> Decimal:
    if not isinstance(valor, Decimal):
        raise ValueError(f"{campo} deve ser Decimal")
    return norm.validar_decimal(valor, campo, _ZERO, maximo)


def _validar_itens_ativos(itens_ativos: list[dict]) -> dict[int, dict]:
    if not isinstance(itens_ativos, list):
        raise ValueError("itens_ativos deve ser lista")
    por_idx: dict[int, dict] = {}
    for item in itens_ativos:
        if not isinstance(item, dict):
            raise ValueError("Item ativo deve ser dict")
        idx = norm.validar_inteiro(item.get("idx"), "idx")
        if idx in por_idx:
            raise ValueError("idx duplicado em itens_ativos")
        _exigir_cat_norm(item.get("categoria"), "categoria")
        norm.validar_inteiro(item.get("quantidade"), "quantidade", 1)
        norm.validar_inteiro(item.get("liquido_centavos"), "liquido_centavos")
        _exigir_decimal(item.get("desconto_pct"), "desconto_pct", _CEM)
        norm.validar_bool(item.get("isento_taxa"), "isento_taxa")
        por_idx[idx] = item
    return por_idx


def _validar_cupom_normalizado(cupom: dict) -> None:
    if not isinstance(cupom, dict) or cupom.get("tipo") not in ("percentual", "valor_fixo"):
        raise ValueError("cupom_normalizado inválido")
    _exigir_decimal(cupom.get("valor"), "valor", _CEM if cupom["tipo"] == "percentual" else None)
    cats = cupom.get("categorias")
    if cats is not None:
        if not isinstance(cats, frozenset) or not cats:
            raise ValueError("categorias deve ser frozenset não vazio ou None")
        for c in cats:
            _exigir_cat_norm(c, "categorias")
    norm.validar_inteiro(cupom.get("valor_minimo_centavos"), "valor_minimo_centavos")
    norm.validar_inteiro(cupom.get("min_quantidade_elegivel"), "min_quantidade_elegivel")
    if cupom.get("teto_centavos") is not None:
        norm.validar_inteiro(cupom["teto_centavos"], "teto_centavos")
    norm.validar_bool(cupom.get("nao_cumulativo"), "nao_cumulativo")


def aplicar_cupom(
    itens_ativos: list[dict], cupom_normalizado: dict | None,
    criterio_desempate: str = "indice", arredondamento: str = "half_up",
) -> dict:
    """Aplica cupom normalizado aos itens ativos e rateia o desconto entre elegíveis."""
    norm.obter_modo(arredondamento)
    criterio = validar_criterio(criterio_desempate)
    _validar_itens_ativos(itens_ativos)
    vazio = {"desconto_cupom_centavos": 0, "cupom_aplicado": False, "rateio_por_idx": {}}
    if cupom_normalizado is None:
        return vazio
    _validar_cupom_normalizado(cupom_normalizado)
    cats = cupom_normalizado["categorias"]
    elegiveis = [
        it for it in itens_ativos
        if (cats is None or it["categoria"] in cats)
        and (not cupom_normalizado["nao_cumulativo"] or it["desconto_pct"] == _ZERO)
    ]
    base = sum(it["liquido_centavos"] for it in elegiveis)
    qtd = sum(it["quantidade"] for it in elegiveis)
    if base < cupom_normalizado["valor_minimo_centavos"] or qtd < cupom_normalizado["min_quantidade_elegivel"]:
        return vazio
    desc = (
        norm.arredondar_inteiro(Decimal(base) * cupom_normalizado["valor"] / _CEM, arredondamento)
        if cupom_normalizado["tipo"] == "percentual"
        else norm.arredondar_centavos(cupom_normalizado["valor"], arredondamento)
    )
    if cupom_normalizado["teto_centavos"] is not None:
        desc = min(desc, cupom_normalizado["teto_centavos"])
    desconto = min(base, desc)
    if desconto <= 0:
        return vazio
    rateios = ratear_centavos(desconto, [(Decimal(it["liquido_centavos"]), it["idx"]) for it in elegiveis], criterio)
    return {
        "desconto_cupom_centavos": desconto, "cupom_aplicado": True,
        "rateio_por_idx": {it["idx"]: val for it, val in zip(elegiveis, rateios)},
    }


def calcular_encargos(
    itens_ativos: list[dict], rateio_por_idx: dict[int, int], taxa_servico_pct: float = 10.0,
    pessoas: int = 1, couvert_por_pessoa: float = 0.0, pessoas_isentas_couvert: int = 0,
    taxa_servico_sobre_couvert: bool = False, arredondamento: str = "half_up",
) -> dict:
    """Calcula couvert artístico e taxa de serviço seletiva após rateio de cupom."""
    norm.obter_modo(arredondamento)
    taxa_pct = norm.validar_decimal(taxa_servico_pct, "taxa_servico_pct", _ZERO, _CEM)
    n_pessoas = norm.validar_inteiro(pessoas, "pessoas", 1)
    couvert_dec = norm.validar_decimal(couvert_por_pessoa, "couvert_por_pessoa")
    isentas = norm.validar_inteiro(pessoas_isentas_couvert, "pessoas_isentas_couvert", 0, n_pessoas)
    norm.validar_bool(taxa_servico_sobre_couvert, "taxa_servico_sobre_couvert")
    por_idx = _validar_itens_ativos(itens_ativos)
    if not isinstance(rateio_por_idx, dict):
        raise ValueError("rateio_por_idx deve ser dict")
    for idx, desc in rateio_por_idx.items():
        if isinstance(idx, bool) or idx not in por_idx:
            raise ValueError("idx inexistente em itens_ativos")
        norm.validar_inteiro(desc, "rateio", 0, por_idx[idx]["liquido_centavos"])
    couvert_total = norm.arredondar_centavos(couvert_dec * Decimal(n_pessoas - isentas), arredondamento) if itens_ativos else 0
    base_taxa = sum(
        it["liquido_centavos"] - rateio_por_idx.get(it["idx"], 0)
        for it in itens_ativos if not it["isento_taxa"]
    ) + (couvert_total if taxa_servico_sobre_couvert else 0)
    return {
        "couvert_total_centavos": couvert_total, "base_taxa_centavos": base_taxa,
        "taxa_servico_centavos": norm.arredondar_inteiro(Decimal(base_taxa) * taxa_pct / _CEM, arredondamento),
    }
