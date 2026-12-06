"""Tarifas do bilhete único: preço base, integração e relatório diário por cartão."""

from dataclasses import dataclass

TARIFAS: dict[str, int] = {"onibus": 500, "metro": 550, "trem": 550}
JANELA_INTEGRACAO = 120  # minutos após a última viagem cheia
MAX_INTEGRACOES = 2      # integrações permitidas por viagem cheia


def preco_base(modo: str) -> int:
    """Preço do modo em centavos, lido de TARIFAS. ValueError se o modo não existe."""
    if modo not in TARIFAS:
        raise ValueError(f"modo inválido: {modo!r}")
    return TARIFAS[modo]


def aplicar_tipo(valor: int, tipo: str) -> int:
    """Valor a pagar pelo tipo de cartão (comum, estudante, idoso). ValueError se desconhecido."""
    if tipo == "comum":
        return valor
    if tipo == "estudante":
        return valor // 2
    if tipo == "idoso":
        return 0
    raise ValueError(f"tipo inválido: {tipo!r}")


def formatar_reais(centavos: int) -> str:
    """Ex.: 1205 -> 'R$ 12,05'; 0 -> 'R$ 0,00' (centavos >= 0)."""
    return f"R$ {centavos // 100},{centavos % 100:02d}"


@dataclass
class _EstadoCartao:
    total: int = 0
    viagens: int = 0
    modo_cheio: str | None = None
    minuto_cheio: int = 0
    integracoes: int = 0


def _cobrar(estado: _EstadoCartao, viagem: dict) -> int:
    """Valor da viagem antes do tipo de cartão; atualiza a janela de integração do cartão."""
    preco = preco_base(viagem["modo"])
    if (estado.modo_cheio is not None
            and viagem["minuto"] - estado.minuto_cheio <= JANELA_INTEGRACAO
            and estado.integracoes < MAX_INTEGRACOES):
        estado.integracoes += 1
        return max(preco - preco_base(estado.modo_cheio), 0)
    estado.modo_cheio = viagem["modo"]
    estado.minuto_cheio = viagem["minuto"]
    estado.integracoes = 0
    return preco


def gerar_relatorio(viagens: list[dict]) -> str:
    """Relatório do total pago por cartão (ordem crescente de cartão) e total geral."""
    estados: dict[str, _EstadoCartao] = {}
    for viagem in viagens:
        estado = estados.setdefault(viagem["cartao"], _EstadoCartao())
        valor = aplicar_tipo(_cobrar(estado, viagem), viagem["tipo"])
        estado.total += valor
        estado.viagens += 1
    linhas = [f"{cartao}: {formatar_reais(e.total)} ({e.viagens} viagens)"
              for cartao, e in sorted(estados.items())]
    linhas.append(f"TOTAL: {formatar_reais(sum(e.total for e in estados.values()))}")
    return "\n".join(linhas)
