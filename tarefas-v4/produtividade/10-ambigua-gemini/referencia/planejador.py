from decimal import Decimal
from alocador import alocar_horas
from validacao import ZERO, exigir_decimal, validar_entrada

_CHAVES_ALOC = ("total_horas", "horas_nao_alocadas", "itens")
_CHAVES_ITEM = ("nome", "horas", "defasagem", "peso", "congelada")


def _classificar_prioridade(defasagem: Decimal, congelada: bool) -> str:
    if congelada:
        return "congelada"
    if defasagem >= Decimal("3"):
        return "alta"
    return "media" if defasagem > ZERO else "manutencao"


def _para_float(valor: Decimal) -> float:
    return 0.0 if valor == ZERO else float(valor)


def montar_plano(alocacao: dict) -> dict:
    if not isinstance(alocacao, dict):
        raise TypeError("alocacao deve ser dict")
    if any(k not in alocacao for k in _CHAVES_ALOC):
        raise ValueError("chaves obrigatórias ausentes em alocacao")

    total = exigir_decimal(alocacao["total_horas"], "total_horas", nao_neg=True)
    nao_aloc = exigir_decimal(alocacao["horas_nao_alocadas"], "horas_nao_alocadas", nao_neg=True)
    itens = alocacao["itens"]
    if not isinstance(itens, list):
        raise TypeError("itens deve ser list")

    registros: list[tuple[Decimal, str, str, str]] = []
    soma = ZERO
    for idx, item in enumerate(itens):
        if not isinstance(item, dict):
            raise TypeError(f"itens[{idx}] deve ser dict")
        if any(k not in item for k in _CHAVES_ITEM):
            raise ValueError(f"chaves ausentes em itens[{idx}]")
        nome, cong = item["nome"], item["congelada"]
        if not isinstance(nome, str) or not isinstance(cong, bool):
            raise TypeError("nome deve ser str e congelada bool")
        if not nome.strip():
            raise ValueError("nome não pode ser vazio")
        horas = exigir_decimal(item["horas"], "horas", nao_neg=True)
        defasagem = exigir_decimal(item["defasagem"], "defasagem", nao_neg=True)
        peso = exigir_decimal(item["peso"], "peso", nao_neg=True)
        if peso <= ZERO:
            raise ValueError("peso deve ser > 0")
        soma += horas
        registros.append((horas, nome.casefold(), nome, _classificar_prioridade(defasagem, cong)))

    if soma != total:
        raise ValueError("soma das horas diverge de total_horas")

    registros.sort(key=lambda r: (-r[0], r[1], r[2]))
    return {
        "total_horas": _para_float(total),
        "horas_nao_alocadas": _para_float(nao_aloc),
        "alocacoes": [
            {"nome": nome, "horas": _para_float(horas), "prioridade": prio}
            for horas, _, nome, prio in registros
        ],
    }


def gerar_plano_estudos(disciplinas: list[dict], horas_disponiveis: float, *, casas_decimais: int = 2) -> dict:
    dados = validar_entrada(disciplinas, horas_disponiveis, casas_decimais=casas_decimais)
    return montar_plano(alocar_horas(dados))
