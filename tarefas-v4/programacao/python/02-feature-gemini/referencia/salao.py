class GerenciadorSalao:
    """Gerenciador de salão com mesas combináveis e fila com anti-starvation."""

    def __init__(self, max_preferenciais_consecutivos: int = 2) -> None:
        if (
            isinstance(max_preferenciais_consecutivos, bool)
            or not isinstance(max_preferenciais_consecutivos, int)
            or max_preferenciais_consecutivos < 1
        ):
            raise ValueError("max_preferenciais_consecutivos deve ser inteiro >= 1")
        self._max_pref = max_preferenciais_consecutivos
        self._mesas: dict[str, dict] = {}
        self._adjacencias: dict[str, set[str]] = {}
        self._grupos_alocados: dict[str, tuple[str, ...]] = {}
        self._fila: list[dict] = []
        self._seq_ticket = 0
        self._pref_consecutivos = 0

    def adicionar_mesa(self, mesa_id: str, capacidade: int, combinavel: bool = False) -> None:
        if not isinstance(mesa_id, str) or not mesa_id.strip():
            raise ValueError("mesa_id deve ser string não vazia")
        if mesa_id in self._mesas:
            raise ValueError(f"Mesa já cadastrada: {mesa_id}")
        if isinstance(capacidade, bool) or not isinstance(capacidade, int) or capacidade < 1:
            raise ValueError("capacidade deve ser inteiro >= 1")
        if not isinstance(combinavel, bool):
            raise ValueError("combinavel deve ser bool")
        self._mesas[mesa_id] = {
            "capacidade": capacidade,
            "combinavel": combinavel,
            "ocupada": False,
            "cliente": None,
        }
        self._adjacencias[mesa_id] = set()

    def conectar_mesas(self, mesa_a: str, mesa_b: str) -> None:
        if mesa_a not in self._mesas:
            raise KeyError(f"Mesa inexistente: {mesa_a}")
        if mesa_b not in self._mesas:
            raise KeyError(f"Mesa inexistente: {mesa_b}")
        if mesa_a == mesa_b:
            raise ValueError("Não é possível conectar uma mesa a ela mesma")
        self._adjacencias[mesa_a].add(mesa_b)
        self._adjacencias[mesa_b].add(mesa_a)

    def _buscar_alocacao(self, pessoas: int) -> list[str] | None:
        unicas = [
            (m["capacidade"], mid)
            for mid, m in self._mesas.items()
            if not m["ocupada"] and m["capacidade"] >= pessoas
        ]
        if unicas:
            unicas.sort()
            return [unicas[0][1]]

        pares: list[tuple[int, str, str]] = []
        for m1, vizinhos in self._adjacencias.items():
            info1 = self._mesas[m1]
            if info1["ocupada"] or not info1["combinavel"]:
                continue
            for m2 in vizinhos:
                if m1 >= m2:
                    continue
                info2 = self._mesas[m2]
                if info2["ocupada"] or not info2["combinavel"]:
                    continue
                cap_total = info1["capacidade"] + info2["capacidade"]
                if cap_total >= pessoas:
                    pares.append((cap_total, m1, m2))
        if pares:
            pares.sort()
            return [pares[0][1], pares[0][2]]
        return None

    def _ocupar(self, mesas: list[str], cliente: str) -> list[str]:
        ordenadas = sorted(mesas)
        tupla = tuple(ordenadas)
        for mid in ordenadas:
            self._mesas[mid]["ocupada"] = True
            self._mesas[mid]["cliente"] = cliente
            self._grupos_alocados[mid] = tupla
        return ordenadas

    def alocar_grupo(self, cliente: str, pessoas: int) -> list[str] | None:
        if not isinstance(cliente, str) or not cliente.strip():
            raise ValueError("cliente deve ser string não vazia")
        if isinstance(pessoas, bool) or not isinstance(pessoas, int) or pessoas < 1:
            raise ValueError("pessoas deve ser inteiro >= 1")
        escolha = self._buscar_alocacao(pessoas)
        if escolha is None:
            return None
        return self._ocupar(escolha, cliente)

    def liberar_mesa(self, mesa_id: str) -> list[str]:
        if mesa_id not in self._mesas:
            raise KeyError(f"Mesa inexistente: {mesa_id}")
        if not self._mesas[mesa_id]["ocupada"]:
            raise ValueError(f"Mesa já está livre: {mesa_id}")
        grupo = self._grupos_alocados.get(mesa_id, (mesa_id,))
        liberadas = sorted(grupo)
        for mid in liberadas:
            self._mesas[mid]["ocupada"] = False
            self._mesas[mid]["cliente"] = None
            self._grupos_alocados.pop(mid, None)
        return liberadas

    def status_mesas(self) -> dict[str, dict]:
        return {mid: dict(info) for mid, info in self._mesas.items()}

    def entrar_fila(self, cliente: str, pessoas: int, preferencial: bool = False) -> str:
        if not isinstance(cliente, str) or not cliente.strip():
            raise ValueError("cliente deve ser string não vazia")
        if isinstance(pessoas, bool) or not isinstance(pessoas, int) or pessoas < 1:
            raise ValueError("pessoas deve ser inteiro >= 1")
        if not isinstance(preferencial, bool):
            raise ValueError("preferencial deve ser bool")
        self._seq_ticket += 1
        tid = f"T{self._seq_ticket:04d}"
        self._fila.append({
            "ticket_id": tid,
            "cliente": cliente,
            "pessoas": pessoas,
            "preferencial": preferencial,
        })
        return tid

    def desistir_fila(self, ticket_id: str) -> None:
        for i, item in enumerate(self._fila):
            if item["ticket_id"] == ticket_id:
                del self._fila[i]
                return
        raise KeyError(f"Ticket não encontrado na fila: {ticket_id}")

    def listar_fila(self) -> list[dict]:
        return [dict(item) for item in self._fila]

    def _primeiro_elegivel(self, preferencial: bool) -> tuple[int, list[str]] | None:
        for idx, item in enumerate(self._fila):
            if item["preferencial"] != preferencial:
                continue
            escolha = self._buscar_alocacao(item["pessoas"])
            if escolha is not None:
                return idx, escolha
        return None

    def chamar_proximo(self) -> dict | None:
        if self._pref_consecutivos >= self._max_pref:
            ordem_busca = (False, True)
        else:
            ordem_busca = (True, False)

        for flag_pref in ordem_busca:
            achado = self._primeiro_elegivel(flag_pref)
            if achado is not None:
                idx, escolha = achado
                item = self._fila.pop(idx)
                mesas = self._ocupar(escolha, item["cliente"])
                if item["preferencial"]:
                    self._pref_consecutivos += 1
                else:
                    self._pref_consecutivos = 0
                return {**item, "mesas": mesas}
        return None
