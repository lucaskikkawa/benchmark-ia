"""Etapa 2: geracao e ordenacao global de doses candidatas no horizonte."""

from datetime import timedelta
from decimal import Decimal

from validacao import _validar_plano_contrato


def gerar_candidatas(plano_normalizado: dict) -> list[dict]:
    """Gera candidatas no horizonte semiaberto ordenadas globalmente."""
    _validar_plano_contrato(plano_normalizado)
    inicio = plano_normalizado["inicio"]
    horas = plano_normalizado["horas_horizonte"]
    if horas == 0:
        return []

    horizonte_dec = Decimal(horas)
    candidatas: list[dict] = []
    for p in plano_normalizado["prescricoes"]:
        intervalo, offset = p["intervalo_horas"], p["inicio_offset_horas"]
        k = 0
        while (desloc := offset + intervalo * k) < horizonte_dec:
            inst = inicio + timedelta(minutes=int(desloc * 60))
            candidatas.append({
                "instante": inst,
                "horario": inst.isoformat(timespec="minutes"),
                "chave": p["chave"],
                "medicamento": p["medicamento"],
                "prioridade": p["prioridade"],
                "indice_dose": k,
            })
            k += 1

    candidatas.sort(key=lambda c: (c["instante"], c["prioridade"], c["chave"], c["medicamento"], c["indice_dose"]))
    return candidatas
