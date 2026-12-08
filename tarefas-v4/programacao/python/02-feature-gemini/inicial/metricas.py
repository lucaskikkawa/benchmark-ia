def calcular_relatorio(snapshot: dict) -> dict:
    """Versão inicial com métricas globais simples em float."""
    mesas = snapshot.get("mesas", {})
    alocacoes = snapshot.get("alocacoes", [])
    total_mesas = len(mesas)
    mesas_ocupadas = sum(1 for m in mesas.values() if m["ocupada"])
    cap_total = sum(m["capacidade"] for m in mesas.values())
    cap_ocupada = sum(m["capacidade"] for m in mesas.values() if m["ocupada"])
    pessoas = sum(a["pessoas"] for a in alocacoes)
    taxa = round((cap_ocupada / cap_total) * 100, 2) if cap_total else 0.0
    eficiencia = round((pessoas / cap_ocupada) * 100, 2) if cap_ocupada else 0.0
    return {
        "total_mesas": total_mesas,
        "mesas_ocupadas": mesas_ocupadas,
        "capacidade_total": cap_total,
        "capacidade_ocupada": cap_ocupada,
        "pessoas_alocadas": pessoas,
        "taxa_ocupacao_assentos": taxa,
        "eficiencia_alocacao": eficiencia,
    }
