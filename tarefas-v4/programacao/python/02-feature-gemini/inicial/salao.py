from fila import FilaEspera
from layout import LayoutSalao
from metricas import calcular_relatorio


class GerenciadorSalao:
    """Versão inicial orquestrando layout simples, fila FIFO e relatório básico."""

    def __init__(self, max_preferenciais_consecutivos: int = 2) -> None:
        self._layout = LayoutSalao()
        self._fila = FilaEspera(max_preferenciais_consecutivos=max_preferenciais_consecutivos)

    def adicionar_mesa(self, mesa_id: str, capacidade: int, combinavel: bool = False) -> None:
        self._layout.adicionar_mesa(mesa_id, capacidade, combinavel=combinavel)

    def alocar_grupo(self, cliente: str, pessoas: int) -> list[str] | None:
        return self._layout.alocar_grupo(cliente, pessoas)

    def liberar_mesa(self, mesa_id: str) -> list[str]:
        return self._layout.liberar_mesa(mesa_id)

    def status_mesas(self) -> dict[str, dict]:
        return self._layout.status_mesas()

    def relatorio_ocupacao(self) -> dict:
        return calcular_relatorio(self._layout.exportar_snapshot())

    def entrar_fila(self, cliente: str, pessoas: int) -> str:
        return self._fila.entrar(cliente, pessoas)

    def desistir_fila(self, ticket_id: str) -> None:
        self._fila.desistir(ticket_id)

    def listar_fila(self) -> list[dict]:
        return self._fila.listar()

    def chamar_proximo(self) -> dict | None:
        chamado = self._fila.selecionar_proximo(self._layout.buscar_melhor)
        if chamado is None:
            return None
        mesas = self._layout.ocupar_mesas(chamado["mesas"], chamado["cliente"], chamado["pessoas"])
        chamado["mesas"] = mesas
        return chamado
