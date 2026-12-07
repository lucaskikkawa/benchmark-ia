"""Etapa 1: normalizacao, validacao e grafo simetrico de incompatibilidades."""

from datetime import datetime
from decimal import Decimal
import math
import re
import unicodedata

_ISO_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}$")
_HHMM_RE = re.compile(r"^([0-9]{2}):([0-9]{2})$")
_CHAVES_PLANO = {"inicio", "horas_horizonte", "pausa_diaria_min", "prescricoes", "incompatibilidades"}
_CAMPOS_OPC_DEC = ("dose_inicial_mg", "max_diario_mg", "max_24h_mg")


class ErroValidacaoPosologia(ValueError):
    """Erro de validacao nos dados de entrada da posologia."""


class ErroContratoPosologia(ValueError):
    """Erro de violacao do contrato intermediario entre etapas do pipeline."""


def normalizar_nome_medicamento(nome: str) -> str:
    """Normaliza nome em Unicode NFC e colapsa espacos (operacao idempotente)."""
    if not isinstance(nome, str):
        raise ErroValidacaoPosologia("medicamento deve ser string")
    norm = " ".join(unicodedata.normalize("NFC", nome).split())
    if not norm:
        raise ErroValidacaoPosologia("medicamento nao pode ser vazio")
    return norm


def _num_dec(valor, campo: str, positivo: bool = True) -> Decimal:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
        raise ErroValidacaoPosologia(f"{campo} deve ser numero finito")
    dec = Decimal(str(valor))
    if dec <= 0 if positivo else dec < 0:
        raise ErroValidacaoPosologia(f"{campo} fora da faixa")
    return dec


def _int_min(valor, campo: str, minimo: int, erro=ErroValidacaoPosologia) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < minimo:
        raise erro(f"{campo} deve ser inteiro >= {minimo}")
    return valor


def _dec_contrato(valor, campo: str, *, positivo: bool = True, opcional: bool = False) -> Decimal | None:
    if valor is None and opcional:
        return None
    if not isinstance(valor, Decimal) or not valor.is_finite() or (valor <= 0 if positivo else valor < 0):
        raise ErroContratoPosologia(f"{campo} deve ser Decimal valido")
    return valor


def _parse_pausa(pausa_diaria) -> tuple[int, int] | None:
    if pausa_diaria is None:
        return None
    if not isinstance(pausa_diaria, tuple) or len(pausa_diaria) != 2:
        raise ErroValidacaoPosologia("pausa_diaria deve ser tupla (HH:MM, HH:MM)")
    vals = []
    for parte in pausa_diaria:
        m = _HHMM_RE.fullmatch(parte) if isinstance(parte, str) else None
        if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
            raise ErroValidacaoPosologia("horario de pausa_diaria invalido")
        vals.append(int(m.group(1)) * 60 + int(m.group(2)))
    if vals[0] == vals[1]:
        raise ErroValidacaoPosologia("pausa_diaria com inicio igual ao fim")
    return vals[0], vals[1]


def _validar_plano_contrato(plano: dict) -> dict[str, dict]:
    if not isinstance(plano, dict) or not _CHAVES_PLANO <= set(plano) or not isinstance(plano["prescricoes"], list):
        raise ErroContratoPosologia("plano_normalizado invalido ou incompleto")
    inicio, pausa = plano["inicio"], plano["pausa_diaria_min"]
    if not isinstance(inicio, datetime) or inicio.tzinfo is not None or inicio.second or inicio.microsecond:
        raise ErroContratoPosologia("inicio deve ser datetime naive com precisao de minuto")
    _int_min(plano["horas_horizonte"], "horas_horizonte", 0, ErroContratoPosologia)
    if pausa is not None and (
        not isinstance(pausa, tuple) or len(pausa) != 2 or pausa[0] == pausa[1]
        or any(isinstance(x, bool) or not isinstance(x, int) or not (0 <= x <= 1439) for x in pausa)
    ):
        raise ErroContratoPosologia("pausa_diaria_min invalida")

    mapa: dict[str, dict] = {}
    for p in plano["prescricoes"]:
        if not isinstance(p, dict) or not isinstance(p.get("ignorar_pausa"), bool):
            raise ErroContratoPosologia("prescricao invalida no contrato")
        med, chave = p.get("medicamento"), p.get("chave")
        if not isinstance(med, str) or not med.strip() or med != normalizar_nome_medicamento(med) or chave != med.casefold() or chave in mapa:
            raise ErroContratoPosologia("chave/medicamento nao normalizados ou duplicados")
        for c, pos, opc in (("intervalo_horas", True, False), ("dose_mg", True, False), ("inicio_offset_horas", False, False)):
            _dec_contrato(p.get(c), c, positivo=pos, opcional=opc)
        for c in _CAMPOS_OPC_DEC:
            _dec_contrato(p.get(c), c, opcional=True)
        if p.get("max_doses") is not None:
            _int_min(p["max_doses"], "max_doses", 1, ErroContratoPosologia)
        _int_min(p.get("prioridade"), "prioridade", 1, ErroContratoPosologia)
        mapa[chave] = p

    inc = plano["incompatibilidades"]
    if not isinstance(inc, dict) or set(inc) != set(mapa):
        raise ErroContratoPosologia("incompatibilidades inconsistente com prescricoes")
    for k, viz in inc.items():
        if not isinstance(viz, dict):
            raise ErroContratoPosologia("vizinhos de incompatibilidades devem ser dict")
        for alvo, janela in viz.items():
            if alvo == k or alvo not in mapa or inc.get(alvo, {}).get(k) != janela:
                raise ErroContratoPosologia("grafo de incompatibilidades assimetrico ou invalido")
            _int_min(janela, "janela_conflito_min", 1, ErroContratoPosologia)
    return mapa


def normalizar_prescricoes(
    prescricoes: list[dict],
    inicio_iso: str,
    horas_horizonte: int,
    pausa_diaria: tuple[str, str] | None = None,
) -> dict:
    """Valida entradas e produz o plano normalizado da Etapa 1."""
    if not isinstance(prescricoes, list) or not isinstance(inicio_iso, str) or not _ISO_RE.fullmatch(inicio_iso):
        raise ErroValidacaoPosologia("prescricoes ou inicio_iso invalidos")
    try:
        inicio = datetime.strptime(inicio_iso, "%Y-%m-%dT%H:%M")
    except ValueError as exc:
        raise ErroValidacaoPosologia("inicio_iso invalido") from exc

    horas, pausa_min = _int_min(horas_horizonte, "horas_horizonte", 0), _parse_pausa(pausa_diaria)
    normalizadas, janelas, incomp_brutas = [], {}, {}
    for item in prescricoes:
        if not isinstance(item, dict) or not {"medicamento", "intervalo_horas", "dose_mg"} <= set(item):
            raise ErroValidacaoPosologia("prescricao invalida ou incompleta")
        med = normalizar_nome_medicamento(item["medicamento"])
        chave = med.casefold()
        ignorar_pausa, incomp_raw = item.get("ignorar_pausa", False), item.get("incompativel_com", [])
        if chave in janelas or not isinstance(ignorar_pausa, bool) or not isinstance(incomp_raw, list):
            raise ErroValidacaoPosologia("duplicata ou tipo invalido na prescricao")
        alvos = {normalizar_nome_medicamento(o).casefold() for o in incomp_raw}
        if chave in alvos:
            raise ErroValidacaoPosologia("auto-incompatibilidade proibida")
        janelas[chave] = _int_min(item.get("janela_conflito_min", 120), "janela_conflito_min", 1)
        incomp_brutas[chave] = alvos
        normalizadas.append({
            "chave": chave, "medicamento": med, "ignorar_pausa": ignorar_pausa,
            "intervalo_horas": _num_dec(item["intervalo_horas"], "intervalo_horas"),
            "dose_mg": _num_dec(item["dose_mg"], "dose_mg"),
            "inicio_offset_horas": _num_dec(item.get("inicio_offset_horas", 0), "inicio_offset_horas", False),
            "max_doses": _int_min(item["max_doses"], "max_doses", 1) if item.get("max_doses") is not None else None,
            "prioridade": _int_min(item.get("prioridade", 100), "prioridade", 1),
            **{c: (_num_dec(item[c], c) if item.get(c) is not None else None) for c in _CAMPOS_OPC_DEC},
        })

    incomp: dict[str, dict[str, int]] = {k: {} for k in janelas}
    for k, alvos in incomp_brutas.items():
        for alvo in alvos & janelas.keys():
            incomp[k][alvo] = incomp[alvo][k] = max(janelas[k], janelas[alvo])
    return {
        "inicio": inicio, "horas_horizonte": horas, "pausa_diaria_min": pausa_min,
        "prescricoes": normalizadas, "incompatibilidades": incomp,
    }
