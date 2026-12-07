from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP
from layout import _exigir, _int_min, normalizar_area

_CHAVES = ("total_mesas", "mesas_ocupadas", "capacidade_total", "capacidade_ocupada", "pessoas_alocadas")


def _pct(num: int, den: int, rounding: str) -> float:
    return 0.0 if den == 0 else float((Decimal(num) * Decimal(100) / Decimal(den)).quantize(Decimal("0.01"), rounding=rounding))


def _area_ok(valor: object) -> str:
    _exigir(isinstance(valor, str) and bool(valor.strip()) and valor == normalizar_area(valor), "Área não normalizada")
    return valor  # type: ignore[return-value]


def _formatar(acc: dict[str, int]) -> dict:
    return {**acc, "taxa_ocupacao_assentos": _pct(acc["capacidade_ocupada"], acc["capacidade_total"], ROUND_HALF_UP), "eficiencia_alocacao": _pct(acc["pessoas_alocadas"], acc["capacidade_ocupada"], ROUND_HALF_EVEN)}


def calcular_relatorio(snapshot: dict) -> dict:
    """Calcula métricas exatas de ocupação (global e por área) a partir do snapshot do layout."""
    _exigir(isinstance(snapshot, dict) and isinstance(snapshot.get("mesas"), dict) and isinstance(snapshot.get("alocacoes"), list), "Snapshot inválido")
    mesas, alocacoes, por_area, ocupadas = snapshot["mesas"], snapshot["alocacoes"], {}, set()
    for mid, m in mesas.items():
        _exigir(isinstance(mid, str) and isinstance(m, dict) and isinstance(m.get("ocupada"), bool), "Mesa inválida")
        cap, occ = _int_min(m.get("capacidade"), "capacidade", 1), m["ocupada"]
        acc = por_area.setdefault(_area_ok(m.get("area")), {k: 0 for k in _CHAVES})
        acc["total_mesas"], acc["capacidade_total"] = acc["total_mesas"] + 1, acc["capacidade_total"] + cap
        if occ:
            acc["mesas_ocupadas"], acc["capacidade_ocupada"] = acc["mesas_ocupadas"] + 1, acc["capacidade_ocupada"] + cap
            ocupadas.add(mid)
    cobertas: set[str] = set()
    for aloc in alocacoes:
        _exigir(isinstance(aloc, dict), "Alocação inválida")
        m_ids, pes = aloc.get("mesas"), _int_min(aloc.get("pessoas"), "pessoas", 1)
        _exigir(isinstance(m_ids, list) and bool(m_ids), "mesas inválidas")
        area, cap_aloc = _area_ok(aloc.get("area")), 0
        for mid in m_ids:
            _exigir(isinstance(mid, str) and mid in mesas and mesas[mid]["ocupada"] and mesas[mid]["area"] == area and mid not in cobertas, "Inconsistência no snapshot")
            cobertas.add(mid)
            cap_aloc += mesas[mid]["capacidade"]
        _exigir(m_ids == sorted(m_ids) and cap_aloc >= pes, "Alocação desordenada ou sem capacidade")
        por_area[area]["pessoas_alocadas"] += pes
    _exigir(cobertas == ocupadas, "Mesas ocupadas sem alocação")
    ordenado = {a: por_area[a] for a in sorted(por_area)}
    return {**_formatar({k: sum(a[k] for a in ordenado.values()) for k in _CHAVES}), "por_area": {a: _formatar(acc) for a, acc in ordenado.items()}}


def diagnosticar_salao(snapshot: dict, fila: list[dict], pendentes: list[dict] | None = None) -> dict:
    """Combina ocupação, pressão da fila e conciliação opcional de convocações pendentes."""
    ocupacao = calcular_relatorio(snapshot)
    _exigir(isinstance(fila, list), "fila deve ser lista")
    tids, sem_area, fila_por_area, pref_tot, pes_tot = set(), {"tickets": 0, "pessoas": 0}, {}, 0, 0
    for it in fila:
        _exigir(isinstance(it, dict), "Item de fila inválido")
        tid, pref, area = it.get("ticket_id"), it.get("preferencial"), it.get("area")
        pes, _ = _int_min(it.get("pessoas"), "pessoas", 1), _int_min(it.get("pulos"), "pulos", 0)
        _exigir(isinstance(tid, str) and bool(tid.strip()) and tid not in tids and isinstance(pref, bool), "Campos inválidos na fila")
        tids.add(tid)
        pref_tot, pes_tot = pref_tot + int(pref), pes_tot + pes
        alvo = sem_area if area is None else fila_por_area.setdefault(_area_ok(area), {"tickets": 0, "pessoas": 0})
        alvo["tickets"], alvo["pessoas"] = alvo["tickets"] + 1, alvo["pessoas"] + pes
    pend_tot = pes_pend = 0
    if pendentes is not None:
        _exigir(isinstance(pendentes, list), "pendentes deve ser lista")
        alocs_map, usadas = {tuple(a["mesas"]): (a["pessoas"], a["area"]) for a in snapshot["alocacoes"]}, set()
        for it in pendentes:
            _exigir(isinstance(it, dict), "Pendente inválido")
            tid, pref, area, ms = it.get("ticket_id"), it.get("preferencial"), it.get("area"), it.get("mesas")
            pes, _ = _int_min(it.get("pessoas"), "pessoas", 1), _int_min(it.get("pulos"), "pulos", 0)
            _exigir(isinstance(tid, str) and bool(tid.strip()) and tid not in tids and isinstance(pref, bool), "Pendente inválido")
            area_v = None if area is None else _area_ok(area)
            _exigir(isinstance(ms, list) and bool(ms) and all(isinstance(m, str) and bool(m.strip()) for m in ms) and len(set(ms)) == len(ms) and ms == sorted(ms), "mesas inválidas")
            chave = tuple(ms)
            _exigir(chave in alocs_map and chave not in usadas and alocs_map[chave][0] == pes and (area_v is None or alocs_map[chave][1] == area_v), "Pendente não conciliado")
            tids.add(tid)
            usadas.add(chave)
            pend_tot, pes_pend = pend_tot + 1, pes_pend + pes
    por_area_fila = {}
    for a in sorted(set(ocupacao["por_area"]) | set(fila_por_area)):
        occ_a = ocupacao["por_area"].get(a)
        livres = 0 if occ_a is None else occ_a["capacidade_total"] - occ_a["capacidade_ocupada"]
        fa = fila_por_area.get(a, {"tickets": 0, "pessoas": 0})
        por_area_fila[a] = {"tickets": fa["tickets"], "pessoas": fa["pessoas"], "assentos_livres": livres, "deficit_assentos": max(0, fa["pessoas"] - livres)}
    ranking = sorted((a for a, d in por_area_fila.items() if d["tickets"] > 0), key=lambda a: (-por_area_fila[a]["deficit_assentos"], -por_area_fila[a]["pessoas"], -por_area_fila[a]["tickets"], a))
    return {"ocupacao": ocupacao, "fila_total": len(fila), "fila_preferenciais": pref_tot, "pessoas_aguardando": pes_tot, "pendentes_total": pend_tot, "pessoas_pendentes": pes_pend, "sem_area": sem_area, "por_area_fila": por_area_fila, "ranking_pressao": ranking}
