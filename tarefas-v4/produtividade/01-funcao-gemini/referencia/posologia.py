"""Etapa 4: consolidacao final, arredondamento e orquestracao do pipeline."""

from decimal import Decimal, ROUND_HALF_UP

from avaliador import avaliar_candidatas
from candidatas import gerar_candidatas
from validacao import ErroContratoPosologia, _dec_contrato, normalizar_prescricoes

MOTIVOS_VALIDOS = ("pausa_diaria", "limite_total", "limite_diario", "limite_24h", "conflito")
_QUATRO_CASAS = Decimal("0.0001")


def _ler_evento(item: dict) -> tuple[str, str, Decimal]:
    if not isinstance(item, dict) or not isinstance(item.get("horario"), str) or not isinstance(item.get("medicamento"), str):
        raise ErroContratoPosologia("evento invalido no resultado da avaliacao")
    return item["horario"], item["medicamento"], _dec_contrato(item.get("dose_mg"), "dose_mg")


def consolidar_agenda(resultado_avaliacao: dict) -> dict:
    """Converte a saida da Etapa 3 no relatorio final ordenado e arredondado."""
    if not isinstance(resultado_avaliacao, dict) or not {"administradas", "puladas", "totais_mg"} <= set(resultado_avaliacao):
        raise ErroContratoPosologia("resultado_avaliacao invalido ou incompleto")
    admin_raw = resultado_avaliacao["administradas"]
    puladas_raw = resultado_avaliacao["puladas"]
    totais_raw = resultado_avaliacao["totais_mg"]
    if not isinstance(admin_raw, list) or not isinstance(puladas_raw, list) or not isinstance(totais_raw, dict):
        raise ErroContratoPosologia("tipos invalidos em resultado_avaliacao")

    doses = [{"horario": h, "medicamento": m, "dose_mg": float(d)} for h, m, d in (_ler_evento(x) for x in admin_raw)]
    puladas, por_motivo = [], {m: 0 for m in MOTIVOS_VALIDOS}
    for item in puladas_raw:
        h, m, d = _ler_evento(item)
        motivo = item.get("motivo")
        if motivo not in por_motivo:
            raise ErroContratoPosologia(f"motivo invalido: {motivo}")
        por_motivo[motivo] += 1
        puladas.append({"horario": h, "medicamento": m, "dose_mg": float(d), "motivo": motivo})

    totais_saida = {}
    for med, total in totais_raw.items():
        if not isinstance(med, str) or not med:
            raise ErroContratoPosologia("chave de totais_mg deve ser string nao vazia")
        totais_saida[med] = float(_dec_contrato(total, "totais_mg", positivo=False).quantize(_QUATRO_CASAS, rounding=ROUND_HALF_UP))

    doses.sort(key=lambda d: (d["horario"], d["medicamento"].casefold(), d["medicamento"]))
    puladas.sort(key=lambda p: (p["horario"], p["medicamento"].casefold(), p["medicamento"]))
    return {
        "doses": doses,
        "puladas": puladas,
        "total_por_medicamento_mg": totais_saida,
        "resumo": {"total_doses": len(doses), "total_puladas": len(puladas), "puladas_por_motivo": por_motivo},
    }


def gerar_agenda_doses(
    prescricoes: list[dict],
    inicio_iso: str,
    horas_horizonte: int,
    pausa_diaria: tuple[str, str] | None = None,
) -> dict:
    """Orquestra as 4 etapas do pipeline de posologia."""
    plano = normalizar_prescricoes(prescricoes, inicio_iso, horas_horizonte, pausa_diaria)
    return consolidar_agenda(avaliar_candidatas(plano, gerar_candidatas(plano)))
