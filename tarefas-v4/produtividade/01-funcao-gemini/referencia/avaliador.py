"""Etapa 3: motor de regras clinicas (pausa, dose inicial, limites e conflitos)."""

from collections import deque
from datetime import datetime, timedelta
from decimal import Decimal

from validacao import ErroContratoPosologia, _validar_plano_contrato

_JANELA_24H = timedelta(hours=24)


def _esta_na_pausa(inst: datetime, pausa: tuple[int, int] | None) -> bool:
    if pausa is None:
        return False
    ini, fim = pausa
    m = inst.hour * 60 + inst.minute
    return ini <= m < fim if ini < fim else (m >= ini or m < fim)


def _validar_candidatas(candidatas: list[dict], mapa: dict[str, dict]) -> None:
    if not isinstance(candidatas, list):
        raise ErroContratoPosologia("candidatas deve ser lista")
    anterior: datetime | None = None
    for c in candidatas:
        if not isinstance(c, dict):
            raise ErroContratoPosologia("candidata deve ser dict")
        inst, chave = c.get("instante"), c.get("chave")
        if not isinstance(inst, datetime) or inst.tzinfo is not None or inst.second or inst.microsecond:
            raise ErroContratoPosologia("instante invalido na candidata")
        if anterior is not None and inst < anterior:
            raise ErroContratoPosologia("candidatas fora de ordem cronologica")
        anterior = inst
        if chave not in mapa or c.get("medicamento") != mapa[chave]["medicamento"] or c.get("horario") != inst.isoformat(timespec="minutes"):
            raise ErroContratoPosologia("candidata inconsistente com o plano")


def avaliar_candidatas(plano_normalizado: dict, candidatas: list[dict]) -> dict:
    """Avalia candidatas na precedencia clinica estrita preservando Decimal."""
    mapa = _validar_plano_contrato(plano_normalizado)
    _validar_candidatas(candidatas, mapa)
    pausa = plano_normalizado["pausa_diaria_min"]
    incomp = {k: [(a, timedelta(minutes=m)) for a, m in v.items()] for k, v in plano_normalizado["incompatibilidades"].items()}

    administradas, puladas = [], []
    totais_mg = {p["medicamento"]: Decimal("0") for p in plano_normalizado["prescricoes"]}
    acum_dia: dict[tuple[str, str], Decimal] = {}
    contadas, ultima_admin = {k: 0 for k in mapa}, {}
    janela_24h = {k: deque() for k, cfg in mapa.items() if cfg["max_24h_mg"] is not None}
    soma_24h = {k: Decimal("0") for k in janela_24h}

    for cand in candidatas:
        inst, chave = cand["instante"], cand["chave"]
        cfg = mapa[chave]
        med = cfg["medicamento"]
        dose = cfg["dose_inicial_mg"] if cfg["dose_inicial_mg"] is not None and contadas[chave] == 0 else cfg["dose_mg"]
        dia = inst.date().isoformat()
        dq = janela_24h.get(chave)
        if dq is not None:
            while dq and (inst - dq[0][0]) >= _JANELA_24H:
                soma_24h[chave] -= dq.popleft()[1]

        motivo: str | None = None
        if not cfg["ignorar_pausa"] and _esta_na_pausa(inst, pausa):
            motivo = "pausa_diaria"
        elif cfg["max_doses"] is not None and contadas[chave] >= cfg["max_doses"]:
            motivo = "limite_total"
        elif cfg["max_diario_mg"] is not None and acum_dia.get((chave, dia), Decimal("0")) + dose > cfg["max_diario_mg"]:
            motivo = "limite_diario"
        elif dq is not None and soma_24h[chave] + dose > cfg["max_24h_mg"]:
            motivo = "limite_24h"
        elif any(ultima_admin.get(o) is not None and (inst - ultima_admin[o]) < j for o, j in incomp[chave]):
            motivo = "conflito"

        if motivo is not None:
            puladas.append({"horario": cand["horario"], "chave": chave, "medicamento": med, "dose_mg": dose, "motivo": motivo})
        else:
            acum_dia[(chave, dia)] = acum_dia.get((chave, dia), Decimal("0")) + dose
            if dq is not None:
                dq.append((inst, dose))
                soma_24h[chave] += dose
            contadas[chave] += 1
            totais_mg[med] += dose
            ultima_admin[chave] = inst
            administradas.append({"horario": cand["horario"], "chave": chave, "medicamento": med, "dose_mg": dose})

    return {"administradas": administradas, "puladas": puladas, "totais_mg": totais_mg}
