import csv
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
import json
import re
import unicodedata

_TS_RE = re.compile(r"^([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})(?:(Z)|([+-])([0-9]{2}):([0-9]{2}))?$")
_COLS_OBRIG = frozenset({"estacao_id", "timestamp", "temp_c", "chuva_mm", "umidade_pct"})
_COLS_PERM = _COLS_OBRIG | {"observacao"}
_OBS_DESC = frozenset({"manutencao", "manutenção"})
_ZERO, _SENTINELA = Decimal("0"), Decimal("-999")
_TEMP_MIN, _TEMP_MAX, _UMID_MAX = Decimal("-90.0"), Decimal("65.0"), Decimal("100.0")


def _norm(texto: str) -> str:
    return " ".join(unicodedata.normalize("NFC", texto).split())


def _parse_dec(texto: str) -> Decimal | None:
    if not texto or "_" in texto or "," in texto:
        return None
    try:
        val = Decimal(texto)
    except InvalidOperation:
        return None
    return val if val.is_finite() and val != _SENTINELA else None


def _parse_ts_utc(texto: str) -> str | None:
    match = _TS_RE.match(texto)
    if not match:
        return None
    base, _, sinal, h_s, m_s = match.groups()
    try:
        dt = datetime.strptime(base, "%Y-%m-%dT%H:%M:%S")
        if sinal is not None:
            oh, om = int(h_s), int(m_s)
            if oh > 14 or om > 59 or (oh == 14 and om > 0):
                return None
            delta = timedelta(hours=oh, minutes=om)
            dt = dt - delta if sinal == "+" else dt + delta
    except (ValueError, OverflowError):
        return None
    return dt.isoformat(timespec="seconds") + "Z"


def _validar_estacoes(estacoes: dict[str, dict]) -> None:
    if not isinstance(estacoes, dict):
        raise ValueError("estacoes deve ser um dict")
    for eid, info in estacoes.items():
        if not isinstance(eid, str) or not eid or eid != _norm(eid).upper():
            raise ValueError("Chave de estação deve estar normalizada")
        if not isinstance(info, dict) or ("ativa" in info and not isinstance(info["ativa"], bool)):
            raise ValueError("Metadados de estação inválidos")


def carregar_estacoes(caminho_estacoes_json: str) -> dict[str, dict]:
    """Carrega e valida o catálogo JSON de estações indexado por ID normalizado."""
    with open(caminho_estacoes_json, "r", encoding="utf-8") as arq:
        dados = json.load(arq)
    if not isinstance(dados, list):
        raise ValueError("JSON de estações deve ser uma lista")
    meta: dict[str, dict] = {}
    for item in dados:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            raise ValueError("Item de estação inválido")
        eid, ativa = _norm(item["id"]).upper(), item.get("ativa", True)
        nome, reg = item.get("nome"), item.get("regiao")
        if not eid or not isinstance(ativa, bool):
            raise ValueError("id ou ativa inválido")
        if (nome is not None and not isinstance(nome, str)) or (reg is not None and not isinstance(reg, str)):
            raise ValueError("nome e regiao devem ser strings")
        meta[eid] = {"nome": (_norm(nome) if isinstance(nome, str) else "") or eid, "regiao": (_norm(reg) if isinstance(reg, str) else "") or "desconhecida", "ativa": ativa}
    return meta


def ingerir_leituras(caminho_csv: str, estacoes: dict[str, dict]) -> dict:
    """Lê CSV RFC 4180, normaliza (NFC/UTC/Decimal), filtra e deduplica leituras."""
    _validar_estacoes(estacoes)
    descartados = ignorados = duplicados = 0
    registros: dict[tuple[str, str], dict] = {}

    with open(caminho_csv, "r", encoding="utf-8-sig", newline="") as arq:
        leitor = csv.reader(arq)
        cab = next(leitor, None)
        if cab is None:
            return {"leituras": [], "estatisticas": {"total_validas": 0, "descartados": 0, "ignorados_inativa": 0, "duplicados_substituidos": 0}}
        nomes = [c.strip() for c in cab]
        conj = set(nomes)
        if len(nomes) != len(conj) or not _COLS_OBRIG.issubset(conj) or not conj.issubset(_COLS_PERM):
            raise ValueError("Cabeçalho CSV inválido")
        idx = {n: i for i, n in enumerate(nomes)}
        n_cols, i_obs = len(nomes), idx.get("observacao")

        for linha in leitor:
            if len(linha) != n_cols:
                descartados += 1
                continue
            eid = _norm(linha[idx["estacao_id"]]).upper()
            ts = _parse_ts_utc(linha[idx["timestamp"]].strip())
            temp, chuva, umid = (_parse_dec(linha[idx[c]].strip()) for c in ("temp_c", "chuva_mm", "umidade_pct"))
            if (
                not eid or ts is None or temp is None or chuva is None or umid is None
                or not (_TEMP_MIN <= temp <= _TEMP_MAX) or chuva < _ZERO or not (_ZERO <= umid <= _UMID_MAX)
            ):
                descartados += 1
                continue
            if i_obs is not None:
                obs = _norm(linha[i_obs]).casefold()
                if obs in _OBS_DESC or obs.startswith("[teste]"):
                    descartados += 1
                    continue
            if (info := estacoes.get(eid)) is not None and not info.get("ativa", True):
                ignorados += 1
                continue
            chave = (eid, ts)
            if chave in registros:
                duplicados += 1
            registros[chave] = {"estacao_id": eid, "timestamp": ts, "temp_c": temp, "chuva_mm": chuva, "umidade_pct": umid}

    leituras = [registros[k] for k in sorted(registros)]
    return {
        "leituras": leituras,
        "estatisticas": {"total_validas": len(leituras), "descartados": descartados, "ignorados_inativa": ignorados, "duplicados_substituidos": duplicados},
    }
