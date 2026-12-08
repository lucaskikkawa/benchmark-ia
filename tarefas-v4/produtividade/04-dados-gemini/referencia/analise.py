from collections import deque
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP
import re
import unicodedata

_TS_UTC_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
_CHAVES = frozenset({"estacao_id", "timestamp", "temp_c", "chuva_mm", "umidade_pct"})
_MODOS = {"half_up": ROUND_HALF_UP, "half_even": ROUND_HALF_EVEN}
_ZERO, _DUAS = Decimal("0"), Decimal("0.01")
_TEMP_MIN, _TEMP_MAX, _UMID_MAX = Decimal("-90.0"), Decimal("65.0"), Decimal("100.0")
_CHUVA_LIM, _CHUVA_24H, _SALTO_LIM, _CALOR_LIM = Decimal("50.0"), Decimal("100.0"), Decimal("12.0"), Decimal("35.0")
_JANELA_24H = timedelta(seconds=86400)


def _r2(valor: Decimal, modo: str) -> float:
    return float(valor.quantize(_DUAS, rounding=modo))


def _norm_id(texto: str) -> str:
    return " ".join(unicodedata.normalize("NFC", texto).split()).upper()


def _validar_modo(arredondamento: str) -> str:
    if not isinstance(arredondamento, str) or arredondamento not in _MODOS:
        raise ValueError("arredondamento deve ser 'half_up' ou 'half_even'")
    return _MODOS[arredondamento]


def _validar_estacoes(estacoes: dict[str, dict]) -> None:
    if not isinstance(estacoes, dict):
        raise ValueError("estacoes deve ser um dict")
    for eid, info in estacoes.items():
        if not isinstance(eid, str) or not eid or eid != _norm_id(eid):
            raise ValueError("Chave de estação não normalizada")
        if not isinstance(info, dict) or ("ativa" in info and not isinstance(info["ativa"], bool)):
            raise ValueError("Metadados de estação inválidos")
        if any(info.get(c) is not None and not isinstance(info[c], str) for c in ("nome", "regiao")):
            raise ValueError("nome e regiao devem ser strings")


def _validar_e_agrupar(leituras: list[dict], estacoes: dict[str, dict] | None = None) -> dict[str, list[tuple]]:
    if not isinstance(leituras, list):
        raise ValueError("leituras deve ser uma lista")
    vistos: set[tuple[str, str]] = set()
    por_est: dict[str, list[tuple]] = {}
    for item in leituras:
        if not isinstance(item, dict) or not _CHAVES.issubset(item):
            raise ValueError("Registro de leitura malformado")
        eid, ts = item["estacao_id"], item["timestamp"]
        if not isinstance(eid, str) or not eid or eid != _norm_id(eid):
            raise ValueError("estacao_id não normalizado")
        if not isinstance(ts, str) or not _TS_UTC_RE.match(ts):
            raise ValueError("timestamp fora do formato UTC canônico")
        dt = datetime.strptime(ts[:-1], "%Y-%m-%dT%H:%M:%S")
        temp, chuva, umid = item["temp_c"], item["chuva_mm"], item["umidade_pct"]
        if not all(isinstance(v, Decimal) and v.is_finite() for v in (temp, chuva, umid)):
            raise ValueError("Campos numéricos devem ser Decimal finitos")
        if not (_TEMP_MIN <= temp <= _TEMP_MAX) or chuva < _ZERO or not (_ZERO <= umid <= _UMID_MAX):
            raise ValueError("Valores numéricos fora dos limites físicos")
        if estacoes is not None and (info := estacoes.get(eid)) is not None and info.get("ativa") is False:
            raise ValueError("Leitura de estação inativa não permitida")
        chave = (eid, ts)
        if chave in vistos:
            raise ValueError("Leitura duplicada não permitida")
        vistos.add(chave)
        por_est.setdefault(eid, []).append((dt, ts, temp, chuva, umid))
    return por_est


def detectar_alertas(leituras: list[dict], arredondamento: str = "half_up") -> list[dict]:
    """Detecta os 4 alertas meteorológicos em O(N log N) sobre leituras normalizadas."""
    modo = _validar_modo(arredondamento)
    alertas: list[dict] = []

    for eid, serie in _validar_e_agrupar(leituras).items():
        serie.sort(key=lambda r: r[0])
        janela: deque[tuple[datetime, Decimal]] = deque()
        soma_24h = _ZERO
        for idx, (dt, ts, temp, chuva, _umid) in enumerate(serie):
            janela.append((dt, chuva))
            soma_24h += chuva
            while janela and (dt - janela[0][0]) > _JANELA_24H:
                soma_24h -= janela.popleft()[1]
            if soma_24h >= _CHUVA_24H:
                alertas.append({"estacao_id": eid, "timestamp": ts, "tipo": "chuva_acumulada_24h", "valor": _r2(soma_24h, modo)})
            if chuva >= _CHUVA_LIM:
                alertas.append({"estacao_id": eid, "timestamp": ts, "tipo": "chuva_intensa", "valor": _r2(chuva, modo)})
            if idx > 0 and 0 < (dt - serie[idx - 1][0]).total_seconds() <= 7200:
                diff = abs(temp - serie[idx - 1][2])
                if diff > _SALTO_LIM:
                    alertas.append({"estacao_id": eid, "timestamp": ts, "tipo": "salto_termico", "valor": _r2(diff, modo)})
            if idx >= 2:
                dt_2, _, temp_2, _, _ = serie[idx - 2]
                dt_1, _, temp_1, _, _ = serie[idx - 1]
                if (
                    temp_2 >= _CALOR_LIM and temp_1 >= _CALOR_LIM and temp >= _CALOR_LIM
                    and 0 < (dt_1 - dt_2).total_seconds() <= 7200 and 0 < (dt - dt_1).total_seconds() <= 7200
                ):
                    alertas.append({"estacao_id": eid, "timestamp": ts, "tipo": "onda_calor", "valor": _r2((temp_2 + temp_1 + temp) / Decimal("3"), modo)})

    alertas.sort(key=lambda a: (a["timestamp"], a["estacao_id"], a["tipo"]))
    return alertas


def agregar_metricas(leituras: list[dict], estacoes: dict[str, dict], arredondamento: str = "half_up") -> dict:
    """Agrega métricas por estação e por região usando aritmética Decimal."""
    modo = _validar_modo(arredondamento)
    _validar_estacoes(estacoes)
    est_out, reg_acc = {}, {}
    for eid, serie in _validar_e_agrupar(leituras, estacoes).items():
        info = estacoes.get(eid) or {}
        nome = (info.get("nome") or "").strip() or eid
        regiao = (info.get("regiao") or "").strip() or "desconhecida"
        n = len(serie)
        temps = [r[2] for r in serie]
        s_temp, s_chuva, s_umid = sum(temps, _ZERO), sum((r[3] for r in serie), _ZERO), sum((r[4] for r in serie), _ZERO)
        est_out[eid] = {
            "nome": nome, "regiao": regiao, "leituras_validas": n,
            "temp_min": _r2(min(temps), modo), "temp_max": _r2(max(temps), modo),
            "temp_media": _r2(s_temp / Decimal(n), modo), "chuva_total_mm": _r2(s_chuva, modo),
            "umidade_media": _r2(s_umid / Decimal(n), modo),
            "dias_com_chuva": len({r[1][:10] for r in serie if r[3] > _ZERO}),
        }
        reg = reg_acc.setdefault(regiao, {"est": 0, "n": 0, "s_temp": _ZERO, "s_chuva": _ZERO})
        reg["est"], reg["n"], reg["s_temp"], reg["s_chuva"] = reg["est"] + 1, reg["n"] + n, reg["s_temp"] + s_temp, reg["s_chuva"] + s_chuva

    return {
        "estacoes": est_out,
        "por_regiao": {
            r: {"estacoes_ativas": a["est"], "leituras_validas": a["n"], "temp_media": _r2(a["s_temp"] / Decimal(a["n"]), modo), "chuva_total_mm": _r2(a["s_chuva"], modo)}
            for r, a in reg_acc.items()
        },
    }
