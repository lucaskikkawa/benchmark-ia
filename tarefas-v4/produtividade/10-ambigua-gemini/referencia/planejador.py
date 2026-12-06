import math


def _classificar_prioridade(defasagem: float) -> str:
    if defasagem >= 3.0:
        return "alta"
    if defasagem > 0.0:
        return "media"
    return "manutencao"


def gerar_plano_estudos(disciplinas: list[dict], horas_disponiveis: float) -> dict:
    if isinstance(horas_disponiveis, bool) or not isinstance(horas_disponiveis, (int, float)):
        raise ValueError("horas_disponiveis deve ser numérico")
    if not math.isfinite(horas_disponiveis) or horas_disponiveis < 0:
        raise ValueError("horas_disponiveis deve ser finito e >= 0")

    if not disciplinas:
        return {"total_horas": 0.0, "alocacoes": []}

    horas_totais = float(horas_disponiveis)
    if horas_totais == 0.0:
        return {
            "total_horas": 0.0,
            "alocacoes": [
                {
                    "nome": d["nome"],
                    "horas": 0.0,
                    "prioridade": _classificar_prioridade(max(0.0, float(d["meta"]) - float(d["nota_atual"]))),
                }
                for d in disciplinas
            ],
        }

    # Quando há déficit, a distribuição é proporcional ao peso vezes a defasagem.
    defasagens = [max(0.0, float(d["meta"]) - float(d["nota_atual"])) for d in disciplinas]
    pesos = [float(d["peso"]) for d in disciplinas]
    escores = [p * df for p, df in zip(pesos, defasagens)]
    soma_escores = sum(escores)

    if soma_escores == 0.0:
        # Todas as disciplinas já atingiram a meta: distribui proporcionalmente ao peso
        escores = list(pesos)
        soma_escores = sum(escores)

    horas = [horas_totais * (escore / soma_escores) for escore in escores]

    alocacoes = [
        {
            "nome": d["nome"],
            "horas": horas[i],
            "prioridade": _classificar_prioridade(defasagens[i]),
        }
        for i, d in enumerate(disciplinas)
    ]

    return {
        "total_horas": math.fsum(horas),
        "alocacoes": alocacoes,
    }
