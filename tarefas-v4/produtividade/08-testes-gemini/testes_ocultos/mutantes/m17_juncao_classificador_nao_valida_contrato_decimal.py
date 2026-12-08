from decimal import Decimal, ROUND_HALF_UP
import math

from validacao import FLAGS_OPCIONAIS, normalizar_paciente

ORDEM_NIVEIS = (
    "nao_urgente",
    "pouco_urgente",
    "urgente",
    "muito_urgente",
    "emergencia",
)

PRIORIDADE = {nome: idx for idx, nome in enumerate(ORDEM_NIVEIS)}

NIVEIS = {
    "emergencia": ("vermelho", 0),
    "muito_urgente": ("laranja", 10),
    "urgente": ("amarelo", 60),
    "pouco_urgente": ("verde", 120),
    "nao_urgente": ("azul", 240),
}

QUANT_CHOQUE = Decimal("0.01")
CHAVES_NORMALIZADO = (
    "idade",
    "spo2",
    "fc",
    "pa_sistolica",
    "temperatura",
    "dor",
    *FLAGS_OPCIONAIS,
)


class ErroClassificacao(ValueError):
    """Erro de contrato ou cálculo na camada de classificação clínica."""


def _validar_decimal_positivo(valor, nome: str) -> Decimal:
    if not isinstance(valor, bool) and isinstance(valor, (int, float)):
        valor = Decimal(str(valor))
    if not isinstance(valor, Decimal) or not valor.is_finite() or valor <= 0:
        raise ErroClassificacao(f"{nome} deve ser Decimal finito positivo")
    return valor


def calcular_choque(fc: Decimal, pa_sistolica: Decimal) -> tuple[Decimal, float]:
    fc_dec = _validar_decimal_positivo(fc, "fc")
    pa_dec = _validar_decimal_positivo(pa_sistolica, "pa_sistolica")
    choque_exato = fc_dec / pa_dec
    escore_choque = float(choque_exato.quantize(QUANT_CHOQUE, rounding=ROUND_HALF_UP))
    return choque_exato, escore_choque


def _validar_contrato_normalizado(dados: dict) -> None:
    if not isinstance(dados, dict):
        raise ErroClassificacao("dados normalizados devem ser um dicionário")
    for chave in CHAVES_NORMALIZADO:
        if chave not in dados:
            raise ErroClassificacao(f"Chave obrigatória ausente no contrato normalizado: {chave}")
    for chave in ("idade", "dor"):
        v = dados[chave]
        if isinstance(v, bool) or not isinstance(v, int):
            raise ErroClassificacao(f"{chave} normalizado deve ser int")
    for chave in ("spo2", "temperatura"):
        v = dados[chave]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)):
            raise ErroClassificacao(f"{chave} normalizado deve ser float finito")
    _validar_decimal_positivo(dados["fc"], "fc")
    _validar_decimal_positivo(dados["pa_sistolica"], "pa_sistolica")
    for chave in FLAGS_OPCIONAIS:
        if not isinstance(dados[chave], bool):
            raise ErroClassificacao(f"{chave} normalizado deve ser bool")


def classificar_normalizado(dados: dict) -> dict:
    _validar_contrato_normalizado(dados)

    idade = dados["idade"]
    spo2 = float(dados["spo2"])
    fc_dec = _validar_decimal_positivo(dados["fc"], "fc")
    pa_dec = _validar_decimal_positivo(dados["pa_sistolica"], "pa_sistolica")
    temp = float(dados["temperatura"])
    dor = dados["dor"]

    alt_consciencia = dados["alteracao_consciencia"]
    dor_toracica = dados["dor_toracica"]
    sangramento = dados["sangramento_ativo"]
    imunossuprimido = dados["imunossuprimido"]
    gestante = dados["gestante"]

    choque_exato, escore_choque = calcular_choque(fc_dec, pa_dec)

    if (
        alt_consciencia
        or spo2 < 90.0
        or fc_dec < Decimal("40")
        or fc_dec > Decimal("140")
        or pa_dec < Decimal("80")
        or pa_dec >= Decimal("200")
    ):
        nivel = "emergencia"
    elif (
        dor_toracica
        or sangramento
        or spo2 < 94.0
        or fc_dec < Decimal("50")
        or fc_dec > Decimal("120")
        or temp >= 40.0
        or temp < 35.0
        or dor >= 8
        or fc_dec >= pa_dec
        or (imunossuprimido and temp >= 37.8)
        or (gestante and pa_dec >= Decimal("160"))
    ):
        nivel = "muito_urgente"
    elif temp >= 38.5 or dor >= 5:
        nivel = "urgente"
    elif dor >= 2:
        nivel = "pouco_urgente"
    else:
        nivel = "nao_urgente"

    ajuste_idade = False
    if idade < 2 or idade >= 75:
        if nivel == "nao_urgente":
            nivel = "pouco_urgente"
            ajuste_idade = True
        elif nivel == "pouco_urgente":
            nivel = "urgente"
            ajuste_idade = True

    ajuste_gestante = False
    if gestante:
        if nivel == "nao_urgente":
            nivel = "pouco_urgente"
            ajuste_gestante = True
        elif nivel == "pouco_urgente":
            nivel = "urgente"
            ajuste_gestante = True
        elif nivel == "urgente":
            nivel = "muito_urgente"
            ajuste_gestante = True

    cor, tempo_max = NIVEIS[nivel]
    return {
        "nivel": nivel,
        "cor": cor,
        "tempo_max_min": tempo_max,
        "ajuste_idade": ajuste_idade,
        "ajuste_gestante": ajuste_gestante,
        "escore_choque": escore_choque,
        "choque_exato": choque_exato,
    }


def classificar_triagem(paciente: dict) -> dict:
    dados = normalizar_paciente(paciente)
    resultado = classificar_normalizado(dados)
    return {chave: valor for chave, valor in resultado.items() if chave != "choque_exato"}
