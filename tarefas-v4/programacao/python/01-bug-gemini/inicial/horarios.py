import calendar
from datetime import date


def para_minutos(hhmm: str) -> int:
    # BUG: não valida formato ASCII HH:MM nem aceita "24:00"
    partes = hhmm.split(":")
    if len(partes) != 2:
        raise ValueError(f"Formato de horário inválido: {hhmm}")
    h, mn = int(partes[0]), int(partes[1])
    if not (0 <= h <= 23 and 0 <= mn <= 59):
        raise ValueError(f"Horário fora da faixa: {hhmm}")
    return h * 60 + mn


def para_hhmm(minutos: int) -> str:
    # BUG: não valida bool nem faixa 0..1440
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def validar_data(valor: str, campo: str = "data") -> str:
    # BUG: não exige dígitos ASCII nem 2 dígitos em mês/dia
    partes = str(valor).split("-")
    if len(partes) != 3:
        raise ValueError(f"{campo} inválida: {valor}")
    date(int(partes[0]), int(partes[1]), int(partes[2]))
    return str(valor)


def normalizar_nome(valor: str, campo: str = "nome") -> tuple[str, str]:
    # BUG: não aplica Unicode NFC, não colapsa espaços internos e usa lower() em vez de casefold()
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"{campo} deve ser string não vazia")
    limpo = valor.strip()
    return limpo, limpo.lower()


def normalizar_chave_idempotencia(chave: str | None) -> str | None:
    # BUG: não aplica NFC e força lower() (deveria ser sensível a caixa)
    if chave is None:
        return None
    if not isinstance(chave, str) or not chave.strip():
        raise ValueError("chave_idempotencia inválida")
    return chave.strip().lower()


def gerar_datas_mensais(data_inicial: str, repeticoes: int) -> list[str]:
    # BUG: perde o dia-alvo original após clamping em mês curto e não checa limite de ano 9999
    ano, mes, dia = (int(p) for p in validar_data(data_inicial, "data_inicial").split("-"))
    if repeticoes < 1:
        raise ValueError("repeticoes deve ser >= 1")
    datas: list[str] = []
    for _ in range(repeticoes):
        ultimo = calendar.monthrange(ano, mes)[1]
        dia = min(dia, ultimo)
        datas.append(f"{ano:04d}-{mes:02d}-{dia:02d}")
        mes += 1
        if mes > 12:
            mes = 1
            ano += 1
    return datas


def intervalos_sobrepoem(
    inicio_a: int, fim_a: int, inicio_b: int, fim_b: int, buffer_min: int = 0
) -> bool:
    # BUG: usa <= (bloqueia adjacentes) e aplica buffer apenas de um lado (assimétrico)
    if inicio_a >= fim_a or inicio_b >= fim_b or buffer_min < 0:
        raise ValueError("Intervalo inválido")
    return inicio_a <= fim_b + buffer_min and inicio_b <= fim_a


def gerar_slots(inicio_exp: int, fim_exp: int, duracao_min: int, passo_min: int) -> list[int]:
    # BUG: permite t + duracao_min > fim_exp
    if inicio_exp >= fim_exp or duracao_min < 1 or passo_min < 1:
        raise ValueError("Parâmetros inválidos para gerar slots")
    slots: list[int] = []
    t = inicio_exp
    while t <= fim_exp:
        slots.append(t)
        t += passo_min
    return slots
