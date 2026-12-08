from datetime import datetime
import re
import unicodedata

RE_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


class ErroDadosLeitura(Exception):
    """Indica dados inválidos em leituras retornadas pela API."""


def _norm_texto(texto: str) -> str:
    return " ".join(unicodedata.normalize("NFC", texto).split()).casefold()


def normalizar_estacao_id(estacao_id: str) -> str:
    if not isinstance(estacao_id, str):
        raise ValueError("estacao_id deve ser string")
    limpo = _norm_texto(estacao_id)
    if not limpo or "/" in limpo:
        raise ValueError("estacao_id inválido")
    return limpo


def validar_timestamp_utc(valor: str, nome: str = "timestamp") -> str:
    if not isinstance(valor, str) or not RE_UTC.match(valor.strip()):
        raise ValueError(f"{nome} deve seguir YYYY-MM-DDTHH:MM:SSZ")
    limpo = valor.strip()
    datetime.strptime(limpo, "%Y-%m-%dT%H:%M:%SZ")
    return limpo


def validar_janela_utc(desde: str | None, ate: str | None) -> tuple[str | None, str | None]:
    d = validar_timestamp_utc(desde, "desde") if desde is not None else None
    a = validar_timestamp_utc(ate, "ate") if ate is not None else None
    if d is not None and a is not None and d >= a:
        raise ValueError("desde deve ser estritamente menor que ate")
    return d, a


def deduplicar_estacoes(estacoes: list[str]) -> list[str]:
    if not isinstance(estacoes, list):
        raise ValueError("estacoes deve ser uma lista")
    vistas, unicas = set(), []
    for raw in estacoes:
        est_id = normalizar_estacao_id(raw)
        if est_id not in vistas:
            vistas.add(est_id)
            unicas.append(est_id)
    return unicas


def _chave_dedup(item: dict):
    if item.get("id") is not None:
        v = item["id"]
        return ("id", _norm_texto(v) if isinstance(v, str) else v)
    sensor, ts = item.get("sensor"), item.get("timestamp")
    if sensor is not None and ts is not None:
        return ("composta", _norm_texto(sensor) if isinstance(sensor, str) else sensor, ts.strip() if isinstance(ts, str) else ts)
    return None


def _rank_dedup(item: dict, idx: int) -> tuple[int, str, int]:
    v, ts = item.get("versao", 0), item.get("timestamp")
    return (v if isinstance(v, int) and not isinstance(v, bool) else 0, ts.strip() if isinstance(ts, str) else "", idx)


def processar_leituras(
    itens: list[dict], *, desde: str | None = None, ate: str | None = None, deduplicar: bool = False,
) -> list[dict]:
    desde_n, ate_n = validar_janela_utc(desde, ate)
    if not isinstance(itens, list):
        raise ErroDadosLeitura("itens deve ser uma lista")
    leituras, posicoes, melhor_rank = [], {}, {}
    for idx, item in enumerate(itens):
        if not isinstance(item, dict):
            raise ErroDadosLeitura("Item de leitura deve ser dict")
        if (desde_n is not None or ate_n is not None) and item.get("timestamp") is not None:
            try:
                ts_val = validar_timestamp_utc(item["timestamp"], "timestamp")
            except ValueError as exc:
                raise ErroDadosLeitura(str(exc)) from exc
            if (desde_n is not None and ts_val < desde_n) or (ate_n is not None and ts_val >= ate_n):
                continue
        chave = _chave_dedup(item) if deduplicar else None
        if chave is None:
            leituras.append(item)
        elif chave not in posicoes:
            posicoes[chave], melhor_rank[chave] = len(leituras), _rank_dedup(item, idx)
            leituras.append(item)
        elif (rank := _rank_dedup(item, idx)) > melhor_rank[chave]:
            melhor_rank[chave], leituras[posicoes[chave]] = rank, item
    return leituras
