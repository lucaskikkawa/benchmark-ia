import math

NIVEIS = {
    "emergencia": ("vermelho", 0),
    "muito_urgente": ("laranja", 10),
    "urgente": ("amarelo", 60),
    "pouco_urgente": ("verde", 120),
    "nao_urgente": ("azul", 240),
}


def _validar_int(valor, nome: str, minimo: int, maximo: int) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise ValueError(f"{nome} deve ser inteiro")
    if not (minimo <= valor <= maximo):
        raise ValueError(f"{nome} fora do intervalo [{minimo}, {maximo}]")
    return valor


def _validar_num(valor, nome: str, minimo: float, maximo: float, *, exclusivo_min: bool = False) -> float:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise ValueError(f"{nome} deve ser numérico")
    v = float(valor)
    if not math.isfinite(v):
        raise ValueError(f"{nome} deve ser finito")
    if exclusivo_min:
        if not (minimo < v <= maximo):
            raise ValueError(f"{nome} fora do intervalo ({minimo}, {maximo}]")
    else:
        if not (minimo <= v <= maximo):
            raise ValueError(f"{nome} fora do intervalo [{minimo}, {maximo}]")
    return v


def _validar_flag(paciente: dict, nome: str) -> bool:
    valor = paciente.get(nome, False)
    if not isinstance(valor, bool):
        raise ValueError(f"{nome} deve ser booleano")
    return valor


def classificar_triagem(paciente: dict) -> dict:
    if not isinstance(paciente, dict):
        raise ValueError("paciente deve ser um dicionário")
    for campo in ("idade", "spo2", "fc", "pa_sistolica", "temperatura", "dor"):
        if campo not in paciente:
            raise ValueError(f"Campo obrigatório ausente: {campo}")

    idade = _validar_int(paciente["idade"], "idade", 0, 130)
    spo2 = _validar_num(paciente["spo2"], "spo2", 0.0, 100.0)
    fc = _validar_num(paciente["fc"], "fc", 0.0, 300.0, exclusivo_min=True)
    pa = _validar_num(paciente["pa_sistolica"], "pa_sistolica", 0.0, 300.0, exclusivo_min=True)
    temp = _validar_num(paciente["temperatura"], "temperatura", 25.0, 45.0)
    dor = _validar_int(paciente["dor"], "dor", 0, 10)

    alt_consciencia = _validar_flag(paciente, "alteracao_consciencia")
    dor_toracica = _validar_flag(paciente, "dor_toracica")
    sangramento = _validar_flag(paciente, "sangramento_ativo")

    if (
        alt_consciencia
        or spo2 < 90.0
        or fc < 40.0
        or fc > 140.0
        or pa < 80.0
        or pa >= 200.0
    ):
        nivel = "emergencia"
    elif (
        dor_toracica
        or sangramento
        or spo2 < 94.0
        or fc < 50.0
        or fc > 120.0
        or temp >= 40.0
        or temp < 35.0
        or dor >= 8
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
        elif nivel == "urgente":
            nivel = "muito_urgente"
            ajuste_idade = True

    cor, tempo_max = NIVEIS[nivel]
    return {
        "nivel": nivel,
        "cor": cor,
        "tempo_max_min": tempo_max,
        "ajuste_idade": ajuste_idade,
    }
