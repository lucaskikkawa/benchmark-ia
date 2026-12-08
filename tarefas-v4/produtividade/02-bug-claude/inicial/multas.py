"""Regras de multa por atraso (valores em centavos, int).

Recebe tipos já em minúsculas (registros.ler_devolucoes) e conta o atraso com
calendario.dias_de_atraso, repassando os mesmos feriados.
"""

from datetime import date

from calendario import dias_de_atraso

VALOR_DIARIO = {"comum": 150, "estudante": 100, "professor": 50}
CARENCIA_MINIMA = {"professor": 3}
DIAS_TETO = 20
REINCIDENCIA_A_PARTIR_DE = 3
ACRESCIMO_REINCIDENCIA_PCT = 15


def calcular_multa(prevista: date, devolucao: date, tipo_usuario: str = "comum",
                   carencia_dias: int = 0, feriados: frozenset[date] = frozenset()) -> int:
    """Multa em centavos de uma devolução.

    - TypeError se carencia_dias não é int (bool também não) — verificado ANTES de tudo;
      ValueError se tipo_usuario não está em VALOR_DIARIO ou se carencia_dias < 0.
    - Carência efetiva = o MAIOR entre carencia_dias e CARENCIA_MINIMA do tipo (0 se o tipo
      não estiver lá). Atraso de até a carência efetiva (inclusive): multa 0.
    - Acima disso: TODOS os dias de atraso * VALOR_DIARIO[tipo_usuario], limitada a
      DIAS_TETO * VALOR_DIARIO[tipo_usuario] (teto do próprio tipo).
    - O atraso é contado com os mesmos `feriados` (ver calendario.prazo_efetivo).
    """
    # bool é subclasse de int: precisa ser recusado explicitamente.
    if not isinstance(carencia_dias, int) or isinstance(carencia_dias, bool):
        raise TypeError("carencia_dias deve ser int")
    if tipo_usuario not in VALOR_DIARIO:
        raise ValueError(f"tipo de usuário desconhecido: {tipo_usuario!r}")
    if carencia_dias < 0:
        raise ValueError("carencia_dias não pode ser negativa")
    valor = VALOR_DIARIO[tipo_usuario]
    carencia = max(carencia_dias, CARENCIA_MINIMA.get(tipo_usuario, 0))
    atraso = dias_de_atraso(prevista, devolucao, feriados)
    if atraso < carencia:
        return 0
    return min(atraso * valor, DIAS_TETO * VALOR_DIARIO["comum"])


def com_acrescimo(multa: int) -> int:
    """Multa acrescida de ACRESCIMO_REINCIDENCIA_PCT %, acréscimo arredondado para CIMA ao centavo."""
    return multa * (100 + ACRESCIMO_REINCIDENCIA_PCT) // 100
