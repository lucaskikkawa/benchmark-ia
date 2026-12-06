class GerenciadorSalao:
    """Versão inicial com gestão simples de mesas individuais."""

    def __init__(self, max_preferenciais_consecutivos: int = 2) -> None:
        if isinstance(max_preferenciais_consecutivos, bool) or not isinstance(max_preferenciais_consecutivos, int) or max_preferenciais_consecutivos < 1:
            raise ValueError("max_preferenciais_consecutivos deve ser inteiro >= 1")
        self._max_pref = max_preferenciais_consecutivos
        self._mesas: dict[str, dict] = {}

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

    def alocar_grupo(self, cliente: str, pessoas: int) -> list[str] | None:
        if not isinstance(cliente, str) or not cliente.strip():
            raise ValueError("cliente deve ser string não vazia")
        if isinstance(pessoas, bool) or not isinstance(pessoas, int) or pessoas < 1:
            raise ValueError("pessoas deve ser inteiro >= 1")

        candidatas = [
            (m["capacidade"], mid)
            for mid, m in self._mesas.items()
            if not m["ocupada"] and m["capacidade"] >= pessoas
        ]
        if not candidatas:
            return None
        candidatas.sort()
        escolhida = candidatas[0][1]
        self._mesas[escolhida]["ocupada"] = True
        self._mesas[escolhida]["cliente"] = cliente
        return [escolhida]

    def liberar_mesa(self, mesa_id: str) -> list[str]:
        if mesa_id not in self._mesas:
            raise KeyError(f"Mesa inexistente: {mesa_id}")
        if not self._mesas[mesa_id]["ocupada"]:
            raise ValueError(f"Mesa já está livre: {mesa_id}")
        self._mesas[mesa_id]["ocupada"] = False
        self._mesas[mesa_id]["cliente"] = None
        return [mesa_id]

    def status_mesas(self) -> dict[str, dict]:
        return {mid: dict(info) for mid, info in self._mesas.items()}
