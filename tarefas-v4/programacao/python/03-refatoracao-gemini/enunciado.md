# 03 - Refatoração Modular de Pipeline de Índice de Qualidade do Ar (IQA)

Refatore iqa.py em sensores.py, subindices.py, relatorio.py e iqa.py. Use a biblioteca padrão, sem estado global mutável.

### 1. `sensores.py` — Normalização, Unidades e Datas
Todos os erros desta camada levantam **`ValueError` puro** (`type(e) is ValueError`). Nenhuma função muta a entrada.

```python
POLUENTES_CANONICOS: tuple[str, ...] = ("PM25", "PM10", "O3", "NO2", "CO")
def normalizar_poluente(poluente: str) -> str: ...
def normalizar_estacao(estacao: str) -> str: ...
def validar_data(valor: str) -> str: ...
def validar_janela_datas(data_inicio: str | None, data_fim: str | None) -> tuple[str | None, str | None]: ...
def normalizar_concentracao(poluente_canonico: str, concentracao: float | int | Decimal | tuple[float | int | Decimal, str]) -> Decimal: ...
def normalizar_medicoes(medicoes: dict) -> dict[str, Decimal]: ...
def normalizar_registro(registro: dict) -> dict: ...
```

- Poluentes: NFC, trim, remova [\s._-]+ e aplique upper. Aceite só os cinco códigos. Estação: string não vazia em NFC, espaços colapsados, caixa preservada.
- Datas gregorianas válidas em YYYY-MM-DD ASCII, sem fuso. Quando ambos informados, início <= fim.
- Concentração exige código canônico. Valor finito >=0 em int/float/Decimal (sem bool) ou par (valor,unidade). Normalize unidade com NFC, strip, lower e µ/μ → u. PM25/PM10 usam ug/m3 (mg/m3×1000), O3/CO usam ppm (ppb÷1000), NO2 usa ppb (ppm×1000). Use Decimal, com str para float, sem truncar.
- normalizar_medicoes exige dict, rejeita chaves desconhecidas ou aliases repetidos mesmo para None, remove medições None e converte. normalizar_registro exige dict com estacao e medicoes, inclui data canônica se presente. Ambos devolvem dados novos e são idempotentes.

### 2. `subindices.py` — Tabelas `Decimal`, Interpolação e Classificação
Motor declarativo com tabelas pré-construídas em `Decimal`. **Exige o contrato já normalizado de `sensores.py`** (`ValueError` puro em violações).

```python
def calcular_subindice_normalizado(poluente: str, concentracao: Decimal) -> int: ...
def calcular_subindices(medicoes_normalizadas: dict[str, Decimal]) -> dict[str, int]: ...
def classificar_iqa(indice: int) -> dict[str, str]: ...
```

- **Contrato estrito na junção**: `calcular_subindice_normalizado` exige `poluente` canônico (`in POLUENTES_CANONICOS`, rejeita aliases) e `concentracao` sendo exatamente **`Decimal` finito e `>= 0`** (rejeita `float`, `int`, `tuple`, `bool`, `NaN`, `Inf`, negativo com `ValueError`). `calcular_subindices` aplica a mesma regra a um `dict[str, Decimal]` sem mutá-lo.
- **Truncamento (`ROUND_DOWN`) por poluente**: `"PM25"`: 1 casa (`12.09 → 12.0`); `"PM10"`: inteiro (`54.9 → 54`); `"O3"`: 3 casas (`0.0549 → 0.054`); `"NO2"`: inteiro (`53.9 → 53`); `"CO"`: 1 casa (`4.49 → 4.4`).

| `(I_lo, I_hi)` | `PM25` | `PM10` | `O3` | `NO2` | `CO` |
|---|---|---|---|---|---|
| `(0, 50)` | `0.0 – 12.0` | `0 – 54` | `0.000 – 0.054` | `0 – 53` | `0.0 – 4.4` |
| `(51, 100)` | `12.1 – 35.4` | `55 – 154` | `0.055 – 0.070` | `54 – 100` | `4.5 – 9.4` |
| `(101, 150)` | `35.5 – 55.4` | `155 – 254` | `0.071 – 0.085` | `101 – 360` | `9.5 – 12.4` |
| `(151, 200)` | `55.5 – 150.4` | `255 – 354` | `0.086 – 0.105` | `361 – 649` | `12.5 – 15.4` |
| `(201, 300)` | `150.5 – 250.4` | `355 – 424` | `0.106 – 0.200` | `650 – 1249` | `15.5 – 30.4` |
| `(301, 500)` | `250.5 – 500.4` | `425 – 604` | `0.201 – 0.404` | `1250 – 2049` | `30.5 – 50.4` |

- **Interpolação e teto**: $\text{ROUND\_HALF\_UP}\left(\frac{I_{hi} - I_{lo}}{C_{hi} - C_{lo}} \cdot (C_{\text{trunc}} - C_{lo}) + I_{lo}\right)$ em `Decimal`. Se `concentracao >= C_hi` da última faixa (inclusive valores finitos grandes como `Decimal("1e40")`), retorna **`500`**.
- **`classificar_iqa(indice)`**: `int` (não `bool`) em `[0, 500]` → `{"categoria", "risco"}`:
  `0..50`: `"boa"`/`"baixo"`; `51..100`: `"moderada"`/`"moderado"`; `101..150`: `"ruim_sensiveis"`/`"alto_grupos_sensiveis"`; `151..200`: `"ruim"`/`"alto"`; `201..300`: `"muito_ruim"`/`"muito_alto"`; `301..500`: `"pessima"`/`"emergencia"`.

### 3. `relatorio.py` — Avaliação, Filtragem/Ordenação e Resumo Estatístico

```python
class DadosInsuficientesError(ValueError): ...
def montar_avaliacao(subindices: dict[str, int], min_poluentes: int = 1) -> dict: ...
def filtrar_e_ordenar(
    avaliacoes: list[dict],
    ordenar_por_gravidade: bool = False,
    data_inicio: str | None = None,
    data_fim: str | None = None,
) -> list[dict]: ...
def resumir_avaliacoes(avaliacoes: list[dict]) -> dict: ...
```

- montar_avaliacao valida min_poluentes inteiro >=1 e dict de códigos canônicos com índices inteiros 0..500, sem bool (ValueError puro). Insuficiência dá DadosInsuficientesError. Retorne iqa, categoria, risco, poluente_dominante, poluentes_empatados e subindices. Empatados em ordem alfabética, dominante é o primeiro.
- filtrar_e_ordenar valida lista de dicts com estacao, iqa, categoria, poluente_dominante, poluentes_empatados e data válida opcional, flag booleana e janela (ValueError puro). Janela fechada exclui sem data. Se flag ativa, ordem (-iqa,-número de empatados,dominante,estacao.casefold(),data ou vazio,índice original). Preserve entradas.
- resumir_avaliacoes valida como acima. Vazio dá DadosInsuficientesError. Em O(N), devolva total_estacoes, iqa_maximo, iqa_medio (Decimal a duas casas HALF_UP em float), iqa_mediano (inteiro HALF_EVEN), taxa_alerta_pct (% acima de 150, duas casas HALF_EVEN em float), estacao_critica (primeira pela gravidade), contagem_categorias (seis chaves, zeros incluídos) e poluente_mais_frequente (dominante mais frequente, menor nome no empate).

### 4. `iqa.py` — Fachada Pública e Orquestração em Duas Fases
Re-exporta `DadosInsuficientesError` (de `relatorio`) e `classificar_iqa` (de `subindices`), e expõe:

```python
def calcular_subindice(poluente: str, concentracao: float | int | Decimal | tuple) -> int: ...
def avaliar_qualidade_ar(medicoes: dict, min_poluentes: int = 1) -> dict: ...
def avaliar_lote(
    registros: list[dict],
    min_poluentes: int = 1,
    ordenar_por_gravidade: bool = False,
    data_inicio: str | None = None,
    data_fim: str | None = None,
) -> list[dict]: ...
def resumir_lote(registros: list[dict], min_poluentes: int = 1, data_inicio: str | None = None, data_fim: str | None = None) -> dict: ...
```

Em avaliar_lote e resumir_lote, normalize e valide todos os registros, inclusive fora da janela, antes de testar suficiência. Só depois filtre. Erro sintático, de tipo ou data produz ValueError puro antes de DadosInsuficientesError.
