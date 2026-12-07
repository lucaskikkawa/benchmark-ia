from datetime import date
from decimal import Decimal
import math
import re
import unicodedata

RE_DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")

CAMPOS_NUMERICOS_OBRIGATORIOS = ("spo2", "fc", "pa_sistolica", "temperatura", "dor")
FLAGS_OPCIONAIS = (
    "alteracao_consciencia",
    "dor_toracica",
    "sangramento_ativo",
    "imunossuprimido",
    "gestante",
)


class ErroValidacao(ValueError):
    """Erro de validação ou normalização de dados de entrada da triagem."""


def _validar_int(valor, nome: str, minimo: int, maximo: int | None = None) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise ErroValidacao(f"{nome} deve ser inteiro")
    if valor < minimo or (maximo is not None and valor > maximo):
        raise ErroValidacao(f"{nome} fora do intervalo permitido")
    return valor


def _validar_num(
    valor,
    nome: str,
    minimo: float,
    maximo: float,
    *,
    exclusivo_min: bool = False,
) -> float:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise ErroValidacao(f"{nome} deve ser numérico")
    v = float(valor)
    if not math.isfinite(v):
        raise ErroValidacao(f"{nome} deve ser finito")
    if exclusivo_min:
        if not (minimo < v <= maximo):
            raise ErroValidacao(f"{nome} fora do intervalo ({minimo}, {maximo}]")
    else:
        if not (minimo <= v <= maximo):
            raise ErroValidacao(f"{nome} fora do intervalo [{minimo}, {maximo}]")
    return v


def _validar_flag(paciente: dict, nome: str) -> bool:
    valor = paciente.get(nome, False)
    if not isinstance(valor, bool):
        raise ErroValidacao(f"{nome} deve ser booleano")
    return valor


def _validar_data(valor, nome: str) -> date:
    if not isinstance(valor, str):
        raise ErroValidacao(f"{nome} deve ser string YYYY-MM-DD")
    limpo = valor.strip()
    if not RE_DATA.match(limpo):
        raise ErroValidacao(f"{nome} deve seguir o formato YYYY-MM-DD")
    ano, mes, dia = int(limpo[0:4]), int(limpo[5:7]), int(limpo[8:10])
    try:
        return date(ano, mes, dia)
    except ValueError as exc:
        raise ErroValidacao(f"{nome} inválida no calendário") from exc


def normalizar_id(valor) -> str:
    if not isinstance(valor, str):
        raise ErroValidacao("id obrigatório deve ser string não vazia")
    nfc = unicodedata.normalize("NFC", valor)
    normalizado = " ".join(nfc.split())
    if not normalizado:
        raise ErroValidacao("id obrigatório deve ser string não vazia")
    return normalizado


def calcular_idade_por_datas(data_nascimento: str, data_referencia: str) -> int:
    nasc = _validar_data(data_nascimento, "data_nascimento")
    ref = _validar_data(data_referencia, "data_referencia")
    if nasc > ref:
        raise ErroValidacao("data_nascimento não pode ser posterior a data_referencia")
    dia_aniv = 28 if (nasc.month, nasc.day) == (2, 29) else nasc.day
    idade = ref.year - nasc.year - (1 if (ref.month, ref.day) < (nasc.month, dia_aniv) else 0)
    return _validar_int(idade, "idade", 0, 130)


def _extrair_idade(paciente: dict) -> int:
    tem_idade = "idade" in paciente
    tem_nasc = "data_nascimento" in paciente
    tem_ref = "data_referencia" in paciente

    if tem_idade and (tem_nasc or tem_ref):
        raise ErroValidacao("informe idade ou o par data_nascimento/data_referencia, nunca ambos")
    if tem_idade:
        return _validar_int(paciente["idade"], "idade", 0, 130)
    if tem_nasc and tem_ref:
        return calcular_idade_por_datas(paciente["data_nascimento"], paciente["data_referencia"])
    raise ErroValidacao("idade ou o par data_nascimento/data_referencia é obrigatório")


def normalizar_paciente(paciente: dict) -> dict:
    if not isinstance(paciente, dict):
        raise ErroValidacao("paciente deve ser um dicionário")
    for campo in CAMPOS_NUMERICOS_OBRIGATORIOS:
        if campo not in paciente:
            raise ErroValidacao(f"Campo obrigatório ausente: {campo}")

    idade = _extrair_idade(paciente)
    spo2 = _validar_num(paciente["spo2"], "spo2", 0.0, 100.0)
    _validar_num(paciente["fc"], "fc", 0.0, 300.0, exclusivo_min=True)
    _validar_num(paciente["pa_sistolica"], "pa_sistolica", 0.0, 300.0, exclusivo_min=True)
    temperatura = _validar_num(paciente["temperatura"], "temperatura", 25.0, 45.0)
    dor = _validar_int(paciente["dor"], "dor", 0, 10)

    flags = {nome: _validar_flag(paciente, nome) for nome in FLAGS_OPCIONAIS}
    if flags["gestante"] and not (10 <= idade <= 60):
        raise ErroValidacao("gestante só é válido para idade entre 10 e 60 anos")

    return {
        "idade": idade,
        "spo2": spo2,
        "fc": Decimal(str(paciente["fc"])),
        "pa_sistolica": Decimal(str(paciente["pa_sistolica"])),
        "temperatura": temperatura,
        "dor": dor,
        **flags,
    }
