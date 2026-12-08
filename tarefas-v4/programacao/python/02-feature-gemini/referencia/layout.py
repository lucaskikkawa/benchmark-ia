import unicodedata


def normalizar_texto(valor: str, campo: str = "valor") -> str:
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"{campo} inválido")
    return unicodedata.normalize("NFC", " ".join(valor.split()))


def normalizar_area(area: str) -> str:
    return normalizar_texto(area, "area").casefold()


def _int_min(valor: object, campo: str, minimo: int) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < minimo:
        raise ValueError(f"{campo} deve ser inteiro >= {minimo}")
    return valor


def _exigir(cond: bool, msg: str) -> None:
    if not cond:
        raise ValueError(msg)


class LayoutSalao:
    """Gerencia mesas, áreas normalizadas, adjacências e alocações atômicas."""

    def __init__(self, max_desperdicio: int | None = None) -> None:
        self._max_desp = None if max_desperdicio is None else _int_min(max_desperdicio, "max_desperdicio", 0)
        self._mesas, self._por_area, self._adj = {}, {}, {}
        self._aloc_por_mesa, self._alocacoes, self._seq_aloc = {}, {}, 0

    def adicionar_mesa(self, mesa_id: str, capacidade: int, combinavel: bool = False, area: str = "salao") -> None:
        mid = normalizar_texto(mesa_id, "mesa_id")
        _exigir(mid not in self._mesas and isinstance(combinavel, bool), "Mesa duplicada ou flag inválida")
        cap, area_n = _int_min(capacidade, "capacidade", 1), normalizar_area(area)
        self._mesas[mid] = {"capacidade": cap, "combinavel": combinavel, "area": area_n, "ocupada": False, "cliente": None}
        self._por_area.setdefault(area_n, set()).add(mid)
        self._adj[mid] = set()

    def conectar_mesas(self, mesa_a: str, mesa_b: str) -> None:
        ma, mb = normalizar_texto(mesa_a, "mesa_a"), normalizar_texto(mesa_b, "mesa_b")
        if ma not in self._mesas or mb not in self._mesas:
            raise KeyError(ma if ma not in self._mesas else mb)
        _exigir(ma != mb and self._mesas[ma]["area"] == self._mesas[mb]["area"], "Mesas incompatíveis")
        self._adj[ma].add(mb)
        self._adj[mb].add(ma)

    def _cap_ok(self, cap: int, pessoas: int) -> bool:
        return cap >= pessoas and (self._max_desp is None or cap - pessoas <= self._max_desp)

    def _conexo(self, ids: list[str]) -> bool:
        if len(ids) <= 2:
            return len(ids) == 1 or ids[1] in self._adj[ids[0]]
        return (int(ids[1] in self._adj[ids[0]]) + int(ids[2] in self._adj[ids[0]]) + int(ids[2] in self._adj[ids[1]])) >= 2

    def buscar_melhor(self, pessoas: int, area: str | None = None) -> list[str] | None:
        pes = _int_min(pessoas, "pessoas", 1)
        _exigir(area is None or (isinstance(area, str) and bool(area.strip()) and area == normalizar_area(area)), "area não canônica")
        mesas, adjs = self._mesas, self._adj
        pool = self._por_area.get(area, ()) if area is not None else mesas.keys()
        livres = [mid for mid in pool if not mesas[mid]["ocupada"]]
        cands_1 = [(mesas[m]["capacidade"], mesas[m]["area"], m) for m in livres if self._cap_ok(mesas[m]["capacidade"], pes)]
        if cands_1:
            return [min(cands_1)[2]]
        comb = {m for m in livres if mesas[m]["combinavel"]}
        cands_2 = [
            (mesas[m1]["capacidade"] + mesas[m2]["capacidade"], mesas[m1]["area"], (m1, m2))
            for m1 in comb for m2 in adjs[m1]
            if m1 < m2 and m2 in comb and self._cap_ok(mesas[m1]["capacidade"] + mesas[m2]["capacidade"], pes)
        ]
        if cands_2:
            return list(min(cands_2)[2])
        vistas, cands_3 = set(), []
        for c in comb:
            viz = [v for v in adjs[c] if v in comb]
            for i, v1 in enumerate(viz):
                for v2 in viz[i + 1:]:
                    tupla = tuple(sorted((c, v1, v2)))
                    if tupla not in vistas:
                        vistas.add(tupla)
                        cap = mesas[c]["capacidade"] + mesas[v1]["capacidade"] + mesas[v2]["capacidade"]
                        if self._cap_ok(cap, pes):
                            cands_3.append((cap, mesas[c]["area"], -(3 if v2 in adjs[v1] else 2), tupla))
        return list(min(cands_3)[3]) if cands_3 else None

    def ocupar_mesas(self, mesas: list[str], cliente: str, pessoas: int) -> list[str]:
        cli, pes = normalizar_texto(cliente, "cliente"), _int_min(pessoas, "pessoas", 1)
        _exigir(isinstance(mesas, list) and 1 <= len(mesas) <= 3, "mesas inválidas")
        norm = [normalizar_texto(m, "mesa_id") for m in mesas]
        _exigir(len(set(norm)) == len(norm), "IDs duplicados")
        for mid in norm:
            if mid not in self._mesas:
                raise KeyError(mid)
        areas = {self._mesas[mid]["area"] for mid in norm}
        _exigir(len(areas) == 1 and not any(self._mesas[mid]["ocupada"] for mid in norm) and sum(self._mesas[mid]["capacidade"] for mid in norm) >= pes, "Ocupação inválida")
        ordenadas = sorted(norm)
        self._seq_aloc += 1
        self._alocacoes[self._seq_aloc] = {"mesas": ordenadas, "area": next(iter(areas)), "pessoas": pes, "cliente": cli}
        for mid in ordenadas:
            self._mesas[mid]["ocupada"], self._mesas[mid]["cliente"], self._aloc_por_mesa[mid] = True, cli, self._seq_aloc
        return list(ordenadas)

    def transferir_alocacao(self, mesa_id: str, nova_area: str | None = None, novas_pessoas: int | None = None) -> list[str] | None:
        mid = normalizar_texto(mesa_id, "mesa_id")
        area_n = None if nova_area is None else normalizar_area(nova_area)
        pes_novo = None if novas_pessoas is None else _int_min(novas_pessoas, "novas_pessoas", 1)
        if mid not in self._mesas:
            raise KeyError(mid)
        _exigir(self._mesas[mid]["ocupada"], "Mesa livre")
        aloc_orig = self._alocacoes[self._aloc_por_mesa[mid]]
        mesas_orig, cli_orig, pes_orig = list(aloc_orig["mesas"]), aloc_orig["cliente"], aloc_orig["pessoas"]
        alvo_pes = pes_orig if pes_novo is None else pes_novo
        self.liberar_mesa(mid)
        escolha = self.buscar_melhor(alvo_pes, area_n)
        if escolha is None:
            self.ocupar_mesas(mesas_orig, cli_orig, pes_orig)
            return None
        return self.ocupar_mesas(escolha, cli_orig, alvo_pes)

    def mesclar_alocacoes(self, mesa_a: str, mesa_b: str, cliente_final: str | None = None) -> list[str]:
        ma, mb = normalizar_texto(mesa_a, "mesa_a"), normalizar_texto(mesa_b, "mesa_b")
        cli_f = None if cliente_final is None else normalizar_texto(cliente_final, "cliente_final")
        if ma not in self._mesas or mb not in self._mesas:
            raise KeyError(ma if ma not in self._mesas else mb)
        _exigir(self._mesas[ma]["ocupada"] and self._mesas[mb]["ocupada"], "Mesas devem estar ocupadas")
        id_a, id_b = self._aloc_por_mesa[ma], self._aloc_por_mesa[mb]
        _exigir(id_a != id_b, "Alocações devem ser distintas")
        aloc_a, aloc_b = self._alocacoes[id_a], self._alocacoes[id_b]
        uniao = sorted(aloc_a["mesas"] + aloc_b["mesas"])
        pes_tot, cap_tot = aloc_a["pessoas"] + aloc_b["pessoas"], sum(self._mesas[m]["capacidade"] for m in uniao)
        _exigir(aloc_a["area"] == aloc_b["area"] and len(uniao) <= 3 and all(self._mesas[m]["combinavel"] for m in uniao) and self._conexo(uniao) and self._cap_ok(cap_tot, pes_tot), "Mesclagem incompatível")
        novo_cli = aloc_a["cliente"] if cli_f is None else cli_f
        self._alocacoes.pop(id_b)
        self._alocacoes[id_a] = {"mesas": uniao, "area": aloc_a["area"], "pessoas": pes_tot, "cliente": novo_cli}
        for m in uniao:
            self._mesas[m]["cliente"], self._aloc_por_mesa[m] = novo_cli, id_a
        return list(uniao)

    def alocar_grupo(self, cliente: str, pessoas: int, area: str | None = None) -> list[str] | None:
        res = self.alocar_lote([{"cliente": cliente, "pessoas": pessoas, "area": area}])
        return None if res is None else res[0]

    def alocar_lote(self, pedidos: list[dict]) -> list[list[str]] | None:
        _exigir(isinstance(pedidos, list) and bool(pedidos), "pedidos inválido")
        validados = []
        for p in pedidos:
            _exigir(isinstance(p, dict) and "cliente" in p and "pessoas" in p, "Pedido inválido")
            validados.append((normalizar_texto(p["cliente"], "cliente"), _int_min(p["pessoas"], "pessoas", 1), None if p.get("area") is None else normalizar_area(p["area"])))
        resultados: list[list[str]] = []
        for cli, pes, area_n in validados:
            escolha = self.buscar_melhor(pes, area_n)
            if escolha is None:
                for alocadas in reversed(resultados):
                    self.liberar_mesa(alocadas[0])
                return None
            resultados.append(self.ocupar_mesas(escolha, cli, pes))
        return resultados

    def liberar_mesa(self, mesa_id: str, idempotente: bool = False) -> list[str]:
        mid = normalizar_texto(mesa_id, "mesa_id")
        _exigir(isinstance(idempotente, bool), "idempotente deve ser bool")
        if mid not in self._mesas:
            raise KeyError(mid)
        if not self._mesas[mid]["ocupada"]:
            _exigir(idempotente, "Mesa livre")
            return []
        aloc = self._alocacoes.pop(self._aloc_por_mesa[mid])
        for m in aloc["mesas"]:
            self._mesas[m]["ocupada"], self._mesas[m]["cliente"] = False, None
            self._aloc_por_mesa.pop(m, None)
        return list(aloc["mesas"])

    def status_mesas(self) -> dict[str, dict]:
        return {mid: dict(info) for mid, info in self._mesas.items()}

    def exportar_snapshot(self) -> dict:
        return {"mesas": self.status_mesas(), "alocacoes": [dict(a, mesas=list(a["mesas"])) for a in self._alocacoes.values()]}
