import calendar
from datetime import date
import re
import unicodedata

_HHMM_RE = re.compile(r"^(\d{2}):(\d{2})$", re.ASCII)
_DATA_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$", re.ASCII)

def _int_faixa(valor: int, campo: str, minimo: int, maximo: int | None = None) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < minimo:
        raise ValueError(f"{campo} deve ser inteiro >= {minimo}")
    if maximo is not None and valor > maximo:
        raise ValueError(f"{campo} deve ser inteiro <= {maximo}")
    return valor

def para_minutos(hhmm: str) -> int:
    m = _HHMM_RE.match(hhmm) if isinstance(hhmm, str) else None
    if not m:
        raise ValueError(f"Formato de horário inválido: {hhmm}")
    h, mn = int(m.group(1)), int(m.group(2))
    if h == 24 and mn == 0:
        return 1440
    if not (0 <= h <= 23 and 0 <= mn <= 59):
        raise ValueError(f"Horário fora da faixa: {hhmm}")
    return h * 60 + mn

def para_hhmm(minutos: int) -> str:
    m = _int_faixa(minutos, "minutos", 0, 1440)
    return f"{m // 60:02d}:{m % 60:02d}"

def validar_data(valor: str, campo: str = "data") -> str:
    m = _DATA_RE.match(valor) if isinstance(valor, str) else None
    if not m:
        raise ValueError(f"{campo} em formato inválido: {valor}")
    try:
        date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError as exc:
        raise ValueError(f"{campo} inválida no calendário: {valor}") from exc
    return valor

def normalizar_nome(valor: str, campo: str = "nome") -> tuple[str, str]:
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"{campo} deve ser string não vazia")
    norm = unicodedata.normalize("NFC", " ".join(valor.split()))
    return norm, norm.casefold()

def normalizar_chave_idempotencia(chave: str | None) -> str | None:
    if chave is None:
        return None
    if not isinstance(chave, str) or not chave.strip():
        raise ValueError("chave_idempotencia deve ser None ou string não vazia")
    return unicodedata.normalize("NFC", chave.strip())

def gerar_datas_mensais(data_inicial: str, repeticoes: int) -> list[str]:
    ano, mes, dia_alvo = (int(p) for p in validar_data(data_inicial, "data_inicial").split("-"))
    reps = _int_faixa(repeticoes, "repeticoes", 1)
    base = ano * 12 + (mes - 1)
    datas: list[str] = []
    for desloc in range(reps):
        novo_ano, novo_mes0 = divmod(base + desloc, 12)
        if novo_ano > 9999:
            raise ValueError("Data resultante ultrapassa o ano 9999")
        dia = min(dia_alvo, calendar.monthrange(novo_ano, novo_mes0 + 1)[1])
        datas.append(f"{novo_ano:04d}-{novo_mes0 + 1:02d}-{dia:02d}")
    return datas

def intervalos_sobrepoem(
    inicio_a: int, fim_a: int, inicio_b: int, fim_b: int, buffer_min: int = 0
) -> bool:
    ia, fa = _int_faixa(inicio_a, "inicio_a", 0), _int_faixa(fim_a, "fim_a", 1)
    ib, fb = _int_faixa(inicio_b, "inicio_b", 0), _int_faixa(fim_b, "fim_b", 1)
    buf = _int_faixa(buffer_min, "buffer_min", 0)
    if ia >= fa or ib >= fb:
        raise ValueError("Intervalo inválido: início deve ser menor que fim")
    return ia < fb + buf and ib < fa + buf

def gerar_slots(inicio_exp: int, fim_exp: int, duracao_min: int, passo_min: int) -> list[int]:
    ini, fim = _int_faixa(inicio_exp, "inicio_exp", 0, 1440), _int_faixa(fim_exp, "fim_exp", 0, 1440)
    if ini >= fim:
        raise ValueError("inicio_exp deve ser anterior a fim_exp")
    return list(range(ini, fim - _int_faixa(duracao_min, "duracao_min", 1) + 1, _int_faixa(passo_min, "passo_min", 1)))
