"""Etapa 3: relatório por evento a partir do catálogo e das vendas processadas."""

from collections import Counter, defaultdict

from vendas import dividir_metade_para_cima


def montar_relatorio(catalogo: dict, processado: dict) -> dict:
    """Agrega as vendas por evento (todos os eventos do catálogo); valores em centavos."""
    receita: Counter = Counter()
    por_setor: dict[str, Counter] = defaultdict(Counter)
    for venda in processado["vendas"]:
        receita[venda["evento"]] += venda["valor"]
        por_setor[venda["evento"]][venda["setor"]] += venda["quantidade"]
    receita_setor: Counter = Counter()
    for venda in processado["vendas"]:
        receita_setor[venda["evento"], venda["setor"]] += venda["valor"]
    eventos = []
    for codigo, evento in catalogo.items():
        ingressos = sum(por_setor[codigo].values())
        capacidade = sum(s["capacidade"] for s in evento["setores"].values())
        mais_vendido = min(por_setor[codigo].items(), key=lambda s: (-s[1], s[0]), default=(None, 0))[0]
        eventos.append({
            "codigo": codigo,
            "nome": evento["nome"],
            "ingressos": ingressos,
            "receita": receita[codigo],
            "ocupacao": dividir_metade_para_cima(ingressos * 100, capacidade),
            "setor_mais_vendido": mais_vendido,
            "por_setor": [{"setor": nome, "ingressos": por_setor[codigo][nome],
                           "receita": receita_setor[codigo, nome]}
                          for nome in sorted(evento["setores"])],
        })
    eventos.sort(key=lambda e: (-e["receita"], e["codigo"]))
    return {
        "eventos": eventos,
        "total_ingressos": sum(e["ingressos"] for e in eventos),
        "receita_total": sum(e["receita"] for e in eventos),
        "invalidas": processado["invalidas"],
        "esgotadas": processado["esgotadas"],
        "cancelamentos": processado["cancelamentos"],
        "descontos_cupom": sum(v["desconto_cupom"] for v in processado["vendas"]),
        "por_cupom": _por_cupom(processado["vendas"]),
    }


def _por_cupom(vendas: list[dict]) -> list[dict]:
    """Um item por cupom usado nas vendas: desconto decrescente, depois código crescente."""
    itens: dict[str, dict] = {}
    for venda in vendas:
        if venda["cupom"] is not None:
            item = itens.setdefault(venda["cupom"], {"cupom": venda["cupom"], "vendas": 0, "desconto": 0})
            item["vendas"] += 1
            item["desconto"] += venda["desconto_cupom"]
    return sorted(itens.values(), key=lambda i: (-i["desconto"], i["cupom"]))


def formatar_reais(centavos: int) -> str:
    """123456 -> 'R$ 1.234,56'."""
    reais, cent = divmod(centavos, 100)
    return f"R$ {reais:,}".replace(",", ".") + f",{cent:02d}"


def para_csv(relatorio: dict) -> str:
    """Cabeçalho "codigo;nome;ingressos;receita;ocupacao" e uma linha por evento, na ordem do
    relatório, com receita em reais formatada e ocupação com "%"; cada linha termina em "\n"."""
    linhas = ["codigo;nome;ingressos;receita;ocupacao"]
    for e in relatorio["eventos"]:
        linhas.append(f"{e['codigo']};{e['nome']};{e['ingressos']};{formatar_reais(e['receita'])};{e['ocupacao']}%")
    return "\n".join(linhas) + "\n"
