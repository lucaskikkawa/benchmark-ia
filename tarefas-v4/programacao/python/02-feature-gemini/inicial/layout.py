def normalizar_texto(valor: str, campo: str = "valor") -> str:
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"{campo} deve ser string não vazia")
    return valor.strip()


def normalizar_area(area: str) -> str:
    return normalizar_texto(area, "area").lower()


class LayoutSalao:
    """Versão inicial com gestão simples de mesas individuais."""

    def __init__(self) -> None:
        self._mesas: dict[str, dict] = {}
        self._alocacoes: dict[str, dict] = {}

    def adicionar_mesa(self, mesa_id: str, capacidade: int, combinavel: bool = False) -> None:
        mid = normalizar_texto(mesa_id, "mesa_id")
        if mid in self._mesas:
            raise ValueError(f"Mesa já cadastrada: {mid}")
        if isinstance(capacidade, bool) or not isinstance(capacidade, int) or capacidade < 1:
            raise ValueError("capacidade deve ser inteiro >= 1")
        if not isinstance(combinavel, bool):
            raise ValueError("combinavel deve ser bool")
        self._mesas[mid] = {
            "capacidade": capacidade,
            "combinavel": combinavel,
            "area": "salao",
            "ocupada": False,
            "cliente": None,
        }

    def buscar_melhor(self, pessoas: int, area: str | None = None) -> list[str] | None:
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
        return [candidatas[0][1]]

    def ocupar_mesas(self, mesas: list[str], cliente: str, pessoas: int) -> list[str]:
        cli = normalizar_texto(cliente, "cliente")
        if isinstance(pessoas, bool) or not isinstance(pessoas, int) or pessoas < 1:
            raise ValueError("pessoas deve ser inteiro >= 1")
        if not isinstance(mesas, list) or len(mesas) != 1:
            raise ValueError("Versão inicial suporta apenas 1 mesa por alocação")
        mid = normalizar_texto(mesas[0], "mesa_id")
        if mid not in self._mesas:
            raise KeyError(f"Mesa inexistente: {mid}")
        if self._mesas[mid]["ocupada"]:
            raise ValueError(f"Mesa já ocupada: {mid}")
        self._mesas[mid]["ocupada"] = True
        self._mesas[mid]["cliente"] = cli
        self._alocacoes[mid] = {"mesas": [mid], "area": "salao", "pessoas": pessoas, "cliente": cli}
        return [mid]

    def alocar_grupo(self, cliente: str, pessoas: int) -> list[str] | None:
        cli = normalizar_texto(cliente, "cliente")
        escolha = self.buscar_melhor(pessoas)
        if escolha is None:
            return None
        return self.ocupar_mesas(escolha, cli, pessoas)

    def liberar_mesa(self, mesa_id: str) -> list[str]:
        mid = normalizar_texto(mesa_id, "mesa_id")
        if mid not in self._mesas:
            raise KeyError(f"Mesa inexistente: {mid}")
        if not self._mesas[mid]["ocupada"]:
            raise ValueError(f"Mesa já está livre: {mid}")
        self._mesas[mid]["ocupada"] = False
        self._mesas[mid]["cliente"] = None
        self._alocacoes.pop(mid, None)
        return [mid]

    def status_mesas(self) -> dict[str, dict]:
        return {mid: dict(info) for mid, info in self._mesas.items()}

    def exportar_snapshot(self) -> dict:
        return {
            "mesas": self.status_mesas(),
            "alocacoes": [dict(a, mesas=list(a["mesas"])) for a in self._alocacoes.values()],
        }
