from collections.abc import Callable
import unicodedata
from layout import _exigir, _int_min, normalizar_area, normalizar_texto

_CAMPOS = ("ticket_id", "cliente", "pessoas", "preferencial", "area", "pulos")


def _area_canon(area: object) -> str | None:
    if area is None:
        return None
    _exigir(isinstance(area, str) and bool(area.strip()) and area == normalizar_area(area), "area inválida")
    return area


def _mesas_estritas(mesas: object) -> list[str]:
    _exigir(isinstance(mesas, list) and bool(mesas) and all(isinstance(m, str) and bool(m.strip()) for m in mesas) and len(set(mesas)) == len(mesas) and mesas == sorted(mesas), "mesas inválidas")
    return list(mesas)


class FilaEspera:
    """Fila com prioridade, anti-starvation, pulos, convocação em 2 fases e idempotência."""

    def __init__(self, max_preferenciais_consecutivos: int = 2, max_pulos_promocao: int | None = None) -> None:
        self._max_pref = _int_min(max_preferenciais_consecutivos, "max_preferenciais_consecutivos", 1)
        self._max_pulos = None if max_pulos_promocao is None else _int_min(max_pulos_promocao, "max_pulos_promocao", 1)
        self._fila, self._pendentes, self._seq, self._pref_consec, self._idempotencia = [], [], 0, 0, {}

    def entrar(self, cliente: str, pessoas: int, preferencial: bool = False, area: str | None = None, chave_idempotencia: str | None = None) -> str:
        cli, pes = normalizar_texto(cliente, "cliente"), _int_min(pessoas, "pessoas", 1)
        _exigir(isinstance(preferencial, bool), "preferencial inválido")
        area_n = None if area is None else normalizar_area(area)
        chave = None
        if chave_idempotencia is not None:
            _exigir(isinstance(chave_idempotencia, str) and bool(chave_idempotencia.strip()), "chave inválida")
            chave = unicodedata.normalize("NFC", chave_idempotencia.strip())
        payload = (cli.casefold(), pes, preferencial, area_n)
        if chave is not None and chave in self._idempotencia:
            antigo, tid = self._idempotencia[chave]
            _exigir(antigo == payload, "payload divergente")
            return tid
        self._seq += 1
        tid = f"T{self._seq:04d}"
        self._fila.append({"ordem": self._seq, "ticket_id": tid, "cliente": cli, "pessoas": pes, "preferencial": preferencial, "area": area_n, "pulos": 0})
        if chave is not None:
            self._idempotencia[chave] = (payload, tid)
        return tid

    def desistir(self, ticket_id: str) -> None:
        idx = next((i for i, it in enumerate(self._fila) if it["ticket_id"] == ticket_id), None)
        if idx is None:
            raise KeyError(ticket_id)
        del self._fila[idx]

    def listar(self) -> list[dict]:
        return [{k: it[k] for k in _CAMPOS} for it in self._fila]

    def listar_pendentes(self) -> list[dict]:
        return [{**{k: it[k] for k in _CAMPOS}, "mesas": list(it["mesas"])} for it in self._pendentes]

    def _escolher(self, buscador: Callable[[int, str | None], list[str] | None]) -> tuple[dict, list[str]] | None:
        ordem_busca = (False, True) if self._pref_consec >= self._max_pref else (True, False)
        cache: dict[tuple[int, str | None], list[str] | None] = {}
        for flag_pref in ordem_busca:
            for idx, item in enumerate(self._fila):
                if item["preferencial"] != flag_pref:
                    continue
                chave = (item["pessoas"], item["area"])
                if chave not in cache:
                    res = buscador(item["pessoas"], item["area"])
                    _exigir(res is None or (isinstance(res, list) and bool(res) and all(isinstance(m, str) and bool(m.strip()) for m in res)), "buscador inválido")
                    cache[chave] = res
                if cache[chave] is not None:
                    chamado = self._fila.pop(idx)
                    self._pref_consec = self._pref_consec + 1 if chamado["preferencial"] else 0
                    for rem in self._fila:
                        if rem["ordem"] < chamado["ordem"]:
                            rem["pulos"] += 1
                            if self._max_pulos is not None and not rem["preferencial"] and rem["pulos"] >= self._max_pulos:
                                rem["preferencial"] = True
                    return chamado, sorted(cache[chave])
        return None

    def selecionar_proximo(self, buscador: Callable[[int, str | None], list[str] | None]) -> dict | None:
        par = self._escolher(buscador)
        return None if par is None else {**{k: par[0][k] for k in _CAMPOS}, "mesas": par[1]}

    def convocar_proximo(self, buscador: Callable[[int, str | None], list[str] | None]) -> dict | None:
        par = self._escolher(buscador)
        if par is None:
            return None
        item = {**par[0], "mesas": list(par[1])}
        self._pendentes.append(item)
        self._pendentes.sort(key=lambda x: x["ordem"])
        return {**{k: item[k] for k in _CAMPOS}, "mesas": list(item["mesas"])}

    def _pop_pendente(self, ticket_id: str) -> dict:
        _exigir(isinstance(ticket_id, str) and bool(ticket_id.strip()), "ticket_id inválido")
        idx = next((i for i, it in enumerate(self._pendentes) if it["ticket_id"] == ticket_id), None)
        if idx is None:
            raise KeyError(ticket_id)
        return self._pendentes.pop(idx)

    def confirmar_convocacao(self, ticket_id: str) -> dict:
        item = self._pop_pendente(ticket_id)
        return {**{k: item[k] for k in _CAMPOS}, "mesas": list(item["mesas"])}

    def cancelar_convocacao(self, ticket_id: str, reinserir: bool = False) -> dict:
        _exigir(isinstance(reinserir, bool), "reinserir inválido")
        item = self._pop_pendente(ticket_id)
        if reinserir:
            self._fila.append({k: item[k] for k in ("ordem", *_CAMPOS)})
            self._fila.sort(key=lambda x: x["ordem"])
        return {**{k: item[k] for k in _CAMPOS}, "mesas": list(item["mesas"])}

    def exportar_estado(self) -> dict:
        return {
            "seq": self._seq, "preferenciais_consecutivos": self._pref_consec,
            "fila": [dict(it) for it in self._fila],
            "pendentes": [dict(it, mesas=list(it["mesas"])) for it in self._pendentes],
            "idempotencia": {k: {"cliente_cf": p[0], "pessoas": p[1], "preferencial": p[2], "area": p[3], "ticket_id": tid} for k, (p, tid) in self._idempotencia.items()},
        }

    def _validar_itens(self, lista: object, seq: int, com_mesas: bool, tids: set[str], ordens: set[int]) -> list[dict]:
        _exigir(isinstance(lista, list), "Lista inválida")
        esperado, out, ordem_ant = ({"ordem", *_CAMPOS, "mesas"} if com_mesas else {"ordem", *_CAMPOS}), [], 0
        for it in lista:
            _exigir(isinstance(it, dict) and set(it.keys()) == esperado, "Item inválido")
            ordem, tid, cli = _int_min(it["ordem"], "ordem", 1), it["ticket_id"], normalizar_texto(it["cliente"], "cliente")
            _exigir(ordem_ant < ordem <= seq and ordem not in ordens and isinstance(tid, str) and bool(tid.strip()) and tid not in tids and cli == it["cliente"] and isinstance(it["preferencial"], bool), "Campos inválidos")
            ordem_ant = ordem
            tids.add(tid)
            ordens.add(ordem)
            reg = {"ordem": ordem, "ticket_id": tid, "cliente": cli, "pessoas": _int_min(it["pessoas"], "pessoas", 1), "preferencial": it["preferencial"], "area": _area_canon(it["area"]), "pulos": _int_min(it["pulos"], "pulos", 0)}
            if com_mesas:
                reg["mesas"] = _mesas_estritas(it["mesas"])
            out.append(reg)
        return out

    def restaurar_estado(self, estado: dict) -> None:
        _exigir(isinstance(estado, dict) and set(estado.keys()) == {"seq", "preferenciais_consecutivos", "fila", "pendentes", "idempotencia"}, "Estado inválido")
        seq, pref_c = _int_min(estado["seq"], "seq", 0), _int_min(estado["preferenciais_consecutivos"], "preferenciais_consecutivos", 0)
        _exigir(isinstance(estado["idempotencia"], dict), "idempotencia inválido")
        tids, ordens = set(), set()
        nova_fila, novos_pend = self._validar_itens(estado["fila"], seq, False, tids, ordens), self._validar_itens(estado["pendentes"], seq, True, tids, ordens)
        nova_idemp: dict[str, tuple[tuple, str]] = {}
        for k, v in estado["idempotencia"].items():
            _exigir(isinstance(k, str) and bool(k.strip()) and k == unicodedata.normalize("NFC", k.strip()) and isinstance(v, dict) and set(v.keys()) == {"cliente_cf", "pessoas", "preferencial", "area", "ticket_id"}, "Idempotência inválida")
            ccf = v["cliente_cf"]
            _exigir(isinstance(ccf, str) and bool(ccf.strip()) and ccf == normalizar_texto(ccf, "cliente_cf").casefold() and isinstance(v["ticket_id"], str) and bool(v["ticket_id"].strip()) and isinstance(v["preferencial"], bool), "Campos de idempotência inválidos")
            nova_idemp[k] = ((ccf, _int_min(v["pessoas"], "pessoas", 1), v["preferencial"], _area_canon(v["area"])), v["ticket_id"])
        self._seq, self._pref_consec, self._fila, self._pendentes, self._idempotencia = seq, pref_c, nova_fila, novos_pend, nova_idemp
