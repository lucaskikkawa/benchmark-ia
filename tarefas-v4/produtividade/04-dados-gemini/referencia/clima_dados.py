import csv
from datetime import datetime
import json
import math
import re

_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z?$")


def _parse_float_finito(texto: str) -> float | None:
    if not texto:
        return None
    try:
        v = float(texto)
    except ValueError:
        return None
    if not math.isfinite(v) or v == -999.0:
        return None
    return v


def _parse_timestamp(texto: str) -> tuple[datetime, str] | None:
    if not _TS_RE.match(texto):
        return None
    base = texto[:-1] if texto.endswith("Z") else texto
    try:
        dt = datetime.strptime(base, "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return None
    return dt, base + "Z"


def processar_leituras(caminho_csv: str, caminho_estacoes_json: str) -> dict:
    with open(caminho_estacoes_json, "r", encoding="utf-8") as f:
        meta_lista = json.load(f)
    meta_por_id = {
        str(e["id"]): {"nome": str(e["nome"]), "regiao": str(e["regiao"])}
        for e in meta_lista
    }

    descartados = 0
    duplicados_substituidos = 0
    registros: dict[tuple[str, str], tuple[datetime, float, float, float]] = {}

    with open(caminho_csv, "r", encoding="utf-8-sig", newline="") as f:
        leitor = csv.reader(f)
        cabecalho = next(leitor, None)
        if cabecalho is None:
            return {
                "total_validas": 0,
                "descartados": 0,
                "duplicados_substituidos": 0,
                "estacoes": {},
                "por_regiao": {},
                "alertas": [],
            }
        for linha in leitor:
            if len(linha) != 5:
                descartados += 1
                continue
            est_id, ts_raw, temp_raw, chuva_raw, umid_raw = (c.strip() for c in linha)
            if not est_id:
                descartados += 1
                continue
            parsed_ts = _parse_timestamp(ts_raw)
            if parsed_ts is None:
                descartados += 1
                continue
            temp = _parse_float_finito(temp_raw)
            chuva = _parse_float_finito(chuva_raw)
            umid = _parse_float_finito(umid_raw)
            if temp is None or chuva is None or umid is None:
                descartados += 1
                continue
            if not (-90.0 <= temp <= 65.0) or chuva < 0.0 or not (0.0 <= umid <= 100.0):
                descartados += 1
                continue

            dt, ts_norm = parsed_ts
            chave = (est_id, ts_norm)
            if chave in registros:
                duplicados_substituidos += 1
            registros[chave] = (dt, temp, chuva, umid)

    por_estacao: dict[str, list[tuple[datetime, str, float, float, float]]] = {}
    for (est_id, ts_norm), (dt, temp, chuva, umid) in registros.items():
        por_estacao.setdefault(est_id, []).append((dt, ts_norm, temp, chuva, umid))

    estacoes_out: dict[str, dict] = {}
    regioes_acum: dict[str, dict] = {}
    alertas: list[dict] = []

    for est_id, leituras in por_estacao.items():
        leituras.sort(key=lambda r: r[0])
        info = meta_por_id.get(est_id, {"nome": est_id, "regiao": "desconhecida"})
        regiao = info["regiao"]
        n = len(leituras)
        temps = [r[2] for r in leituras]
        chuvas = [r[3] for r in leituras]
        umids = [r[4] for r in leituras]

        estacoes_out[est_id] = {
            "nome": info["nome"],
            "regiao": regiao,
            "leituras_validas": n,
            "temp_min": round(min(temps), 2),
            "temp_max": round(max(temps), 2),
            "temp_media": round(sum(temps) / n, 2),
            "chuva_total_mm": round(sum(chuvas), 2),
            "umidade_media": round(sum(umids) / n, 2),
        }

        reg = regioes_acum.setdefault(
            regiao, {"estacoes": 0, "leituras": 0, "soma_temp": 0.0, "soma_chuva": 0.0}
        )
        reg["estacoes"] += 1
        reg["leituras"] += n
        reg["soma_temp"] += sum(temps)
        reg["soma_chuva"] += sum(chuvas)

        for idx, (dt, ts_norm, temp, chuva, _umid) in enumerate(leituras):
            if chuva >= 50.0:
                alertas.append({
                    "estacao_id": est_id,
                    "timestamp": ts_norm,
                    "tipo": "chuva_intensa",
                    "valor": round(chuva, 2),
                })
            if idx > 0:
                dt_ant, _, temp_ant, _, _ = leituras[idx - 1]
                delta_seg = (dt - dt_ant).total_seconds()
                diff = abs(temp - temp_ant)
                if 0 < delta_seg <= 7200 and diff > 12.0:
                    alertas.append({
                        "estacao_id": est_id,
                        "timestamp": ts_norm,
                        "tipo": "salto_termico",
                        "valor": round(diff, 2),
                    })

    por_regiao_out = {
        regiao: {
            "estacoes_ativas": acc["estacoes"],
            "leituras_validas": acc["leituras"],
            "temp_media": round(acc["soma_temp"] / acc["leituras"], 2),
            "chuva_total_mm": round(acc["soma_chuva"], 2),
        }
        for regiao, acc in regioes_acum.items()
    }

    alertas.sort(key=lambda a: (a["timestamp"], a["estacao_id"], a["tipo"]))

    return {
        "total_validas": len(registros),
        "descartados": descartados,
        "duplicados_substituidos": duplicados_substituidos,
        "estacoes": estacoes_out,
        "por_regiao": por_regiao_out,
        "alertas": alertas,
    }
