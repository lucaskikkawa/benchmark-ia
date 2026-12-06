from datetime import datetime, timedelta
from decimal import Decimal
import re

_ISO_MINUTO_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}")


def _validar_numero(valor, nome: str, *, estritamente_positivo: bool = False, permitir_zero: bool = False) -> Decimal:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise ValueError(f"{nome} deve ser numérico")
    if isinstance(valor, float) and (valor != valor or valor in (float("inf"), float("-inf"))):
        raise ValueError(f"{nome} inválido")
    dec = Decimal(str(valor))
    if estritamente_positivo and dec <= 0:
        raise ValueError(f"{nome} deve ser > 0")
    if not estritamente_positivo and not permitir_zero and dec < 0:
        raise ValueError(f"{nome} deve ser >= 0")
    if permitir_zero and dec < 0:
        raise ValueError(f"{nome} deve ser >= 0")
    return dec


def gerar_agenda_doses(
    prescricoes: list[dict],
    inicio_iso: str,
    horas_horizonte: int,
) -> dict:
    if not isinstance(prescricoes, list):
        raise ValueError("prescricoes deve ser uma lista")
    if not isinstance(inicio_iso, str) or not _ISO_MINUTO_RE.fullmatch(inicio_iso):
        raise ValueError("inicio_iso deve seguir o formato YYYY-MM-DDTHH:MM")
    try:
        inicio = datetime.strptime(inicio_iso, "%Y-%m-%dT%H:%M")
    except ValueError as exc:
        raise ValueError("inicio_iso inválido") from exc

    if isinstance(horas_horizonte, bool) or not isinstance(horas_horizonte, int) or horas_horizonte < 0:
        raise ValueError("horas_horizonte deve ser inteiro >= 0")

    validadas = []
    nomes_vistos: set[str] = set()
    for item in prescricoes:
        if not isinstance(item, dict):
            raise ValueError("Cada prescrição deve ser um dicionário")
        for chave in ("medicamento", "intervalo_horas", "dose_mg"):
            if chave not in item:
                raise ValueError(f"Chave obrigatória ausente: {chave}")
        med = item["medicamento"]
        if not isinstance(med, str) or not med.strip():
            raise ValueError("medicamento deve ser string não vazia")
        if med in nomes_vistos:
            raise ValueError(f"medicamento duplicado: {med}")
        nomes_vistos.add(med)

        intervalo = _validar_numero(item["intervalo_horas"], "intervalo_horas", estritamente_positivo=True)
        dose = _validar_numero(item["dose_mg"], "dose_mg", estritamente_positivo=True)
        offset = _validar_numero(item.get("inicio_offset_horas", 0), "inicio_offset_horas", permitir_zero=True)
        max_diario_raw = item.get("max_diario_mg")
        max_diario = None
        if max_diario_raw is not None:
            max_diario = _validar_numero(max_diario_raw, "max_diario_mg", estritamente_positivo=True)

        validadas.append((med, intervalo, dose, offset, max_diario))

    doses: list[dict] = []
    puladas: list[dict] = []
    totais: dict[str, Decimal] = {med: Decimal("0") for med, *_ in validadas}

    if horas_horizonte > 0:
        for med, intervalo, dose, offset, max_diario in validadas:
            acumulado_por_dia: dict[str, Decimal] = {}
            k = 0
            while True:
                desloc_horas = offset + intervalo * k
                if desloc_horas >= horas_horizonte:
                    break
                instante = inicio + timedelta(minutes=int(desloc_horas * 60))
                horario_str = instante.isoformat(timespec="minutes")
                dia_str = instante.date().isoformat()
                acum = acumulado_por_dia.get(dia_str, Decimal("0"))
                if max_diario is not None and acum + dose > max_diario:
                    puladas.append({
                        "horario": horario_str,
                        "medicamento": med,
                        "dose_mg": float(dose),
                        "motivo": "limite_diario",
                    })
                else:
                    acumulado_por_dia[dia_str] = acum + dose
                    totais[med] += dose
                    doses.append({
                        "horario": horario_str,
                        "medicamento": med,
                        "dose_mg": float(dose),
                    })
                k += 1

    doses.sort(key=lambda d: (d["horario"], d["medicamento"]))
    puladas.sort(key=lambda d: (d["horario"], d["medicamento"]))

    return {
        "doses": doses,
        "puladas": puladas,
        "total_por_medicamento_mg": {
            med: round(float(total), 4) for med, total in totais.items()
        },
    }
