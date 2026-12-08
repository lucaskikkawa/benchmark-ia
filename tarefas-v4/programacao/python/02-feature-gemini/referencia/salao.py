from fila import FilaEspera
from layout import LayoutSalao, _exigir, _int_min
from metricas import calcular_relatorio, diagnosticar_salao


class GerenciadorSalao:
    """Orquestrador integrando layout de mesas, fila em 2 fases e diagnóstico."""

    def __init__(self, max_preferenciais_consecutivos: int = 2, max_desperdicio: int | None = None, max_pulos_promocao: int | None = None) -> None:
        self._fila = FilaEspera(max_preferenciais_consecutivos=max_preferenciais_consecutivos, max_pulos_promocao=max_pulos_promocao)
        self._layout = LayoutSalao(max_desperdicio=max_desperdicio)

    def adicionar_mesa(self, mesa_id: str, capacidade: int, combinavel: bool = False, area: str = "salao") -> None:
        self._layout.adicionar_mesa(mesa_id, capacidade, combinavel=combinavel, area=area)

    def conectar_mesas(self, mesa_a: str, mesa_b: str) -> None: self._layout.conectar_mesas(mesa_a, mesa_b)
    def alocar_grupo(self, cliente: str, pessoas: int, area: str | None = None) -> list[str] | None: return self._layout.alocar_grupo(cliente, pessoas, area=area)
    def alocar_lote(self, pedidos: list[dict]) -> list[list[str]] | None: return self._layout.alocar_lote(pedidos)
    def transferir_alocacao(self, mesa_id: str, nova_area: str | None = None, novas_pessoas: int | None = None) -> list[str] | None: return self._layout.transferir_alocacao(mesa_id, nova_area=nova_area, novas_pessoas=novas_pessoas)
    def mesclar_alocacoes(self, mesa_a: str, mesa_b: str, cliente_final: str | None = None) -> list[str]: return self._layout.mesclar_alocacoes(mesa_a, mesa_b, cliente_final=cliente_final)
    def liberar_mesa(self, mesa_id: str, idempotente: bool = False) -> list[str]: return self._layout.liberar_mesa(mesa_id, idempotente=idempotente)
    def status_mesas(self) -> dict[str, dict]: return self._layout.status_mesas()
    def relatorio_ocupacao(self) -> dict: return calcular_relatorio(self._layout.exportar_snapshot())
    def diagnostico(self) -> dict: return diagnosticar_salao(self._layout.exportar_snapshot(), self._fila.listar(), self._fila.listar_pendentes())
    def entrar_fila(self, cliente: str, pessoas: int, preferencial: bool = False, area: str | None = None, chave_idempotencia: str | None = None) -> str: return self._fila.entrar(cliente, pessoas, preferencial=preferencial, area=area, chave_idempotencia=chave_idempotencia)
    def desistir_fila(self, ticket_id: str) -> None: self._fila.desistir(ticket_id)
    def listar_fila(self) -> list[dict]: return self._fila.listar()
    def listar_pendentes(self) -> list[dict]: return self._fila.listar_pendentes()
    def confirmar_convocacao(self, ticket_id: str) -> dict: return self._fila.confirmar_convocacao(ticket_id)

    def _ocupar_com_rollback(self, metodo_fila) -> dict | None:
        estado_ant = self._fila.exportar_estado()
        chamado = metodo_fila(self._layout.buscar_melhor)
        if chamado is None:
            return None
        try:
            chamado["mesas"] = self._layout.ocupar_mesas(chamado["mesas"], chamado["cliente"], chamado["pessoas"])
        except Exception:
            self._fila.restaurar_estado(estado_ant)
            raise
        return chamado

    def chamar_proximo(self) -> dict | None: return self._ocupar_com_rollback(self._fila.selecionar_proximo)
    def convocar_proximo(self) -> dict | None: return self._ocupar_com_rollback(self._fila.convocar_proximo)

    def cancelar_convocacao(self, ticket_id: str, reinserir: bool = False) -> dict:
        res = self._fila.cancelar_convocacao(ticket_id, reinserir=reinserir)
        self._layout.liberar_mesa(res["mesas"][0], idempotente=True)
        return res

    def chamar_lote(self, limite: int, atomico: bool = False) -> list[dict] | None:
        _int_min(limite, "limite", 1)
        _exigir(isinstance(atomico, bool), "atomico deve ser bool")
        estado_fila = self._fila.exportar_estado() if atomico else None
        chamados: list[dict] = []
        for _ in range(limite):
            res = self.chamar_proximo()
            if res is None:
                if atomico:
                    for item in reversed(chamados):
                        self._layout.liberar_mesa(item["mesas"][0])
                    self._fila.restaurar_estado(estado_fila)
                    return None
                break
            chamados.append(res)
        return chamados
