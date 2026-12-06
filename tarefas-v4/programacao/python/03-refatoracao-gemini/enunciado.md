# 03 - Refatoração de Pipeline de Índice de Qualidade do Ar (IQA)

O módulo `iqa.py` existente no diretório de trabalho calcula o Índice de Qualidade do Ar (IQA), mas está escrito de forma procedural, repetitiva e defeituosa: duplica fórmulas de interpolação em blocos `if/elif` extensos, usa estado global mutável, arredonda em vez de truncar concentrações, falha ao ignorar medições `None` e trata incorretamente valores acima da faixa máxima e desempates.

Refatore `iqa.py` adotando uma arquitetura declarativa/orientada a dados (tabela ou estratégias por poluente), sem estado global e aderente a todas as regras abaixo.

## Interface Pública Obrigatória

```python
def calcular_subindice(poluente: str, concentracao: float) -> int: ...
def classificar_iqa(indice: int) -> dict: ...
def avaliar_qualidade_ar(medicoes: dict[str, float | None]) -> dict: ...
def avaliar_lote(registros: list[dict]) -> list[dict]: ...
```

## Especificação

### 1. Poluentes, truncamento e faixas de interpolação
Poluentes suportados (nomes aceitos em qualquer caixa e normalizados para maiúsculas): `"PM25"`, `"PM10"`, `"O3"`, `"NO2"`. Poluente desconhecido ou concentração inválida (`bool`, não numérico, `NaN`/`inf` ou `< 0`) deve levantar `ValueError`.

Antes de buscar a faixa, **trunque** (para baixo, sem arredondar) a concentração conforme a precisão do poluente, usando aritmética decimal exata (`Decimal`) para evitar erros de representação binária:
- `"PM25"` (µg/m³): truncar para **1 casa decimal** (ex.: `12.09 -> 12.0`).
- `"PM10"` (µg/m³): truncar para **inteiro** (ex.: `54.9 -> 54`).
- `"O3"` (ppm): truncar para **3 casas decimais** (ex.: `0.0549 -> 0.054`).
- `"NO2"` (ppb): truncar para **inteiro** (ex.: `53.9 -> 53`).

Tabelas de faixas `(C_lo, C_hi) -> (I_lo, I_hi)`:

| Faixa IQA `(I_lo, I_hi)` | `PM25` | `PM10` | `O3` | `NO2` |
|---|---|---|---|---|
| `(0, 50)` | `0.0 – 12.0` | `0 – 54` | `0.000 – 0.054` | `0 – 53` |
| `(51, 100)` | `12.1 – 35.4` | `55 – 154` | `0.055 – 0.070` | `54 – 100` |
| `(101, 150)` | `35.5 – 55.4` | `155 – 254` | `0.071 – 0.085` | `101 – 360` |
| `(151, 200)` | `55.5 – 150.4` | `255 – 354` | `0.086 – 0.105` | `361 – 649` |
| `(201, 300)` | `150.5 – 250.4` | `355 – 424` | `0.106 – 0.200` | `650 – 1249` |
| `(301, 500)` | `250.5 – 500.4` | `425 – 604` | `0.201 – 0.404` | `1250 – 2049` |

- **Interpolação linear**:
  $$\text{subindice} = \text{round\_half\_up}\left(\frac{I_{hi} - I_{lo}}{C_{hi} - C_{lo}} \cdot (C_{\text{trunc}} - C_{lo}) + I_{lo}\right)$$
  (arredondado para inteiro com `ROUND_HALF_UP` via `Decimal`).
- Se `C_trunc > C_hi` da última faixa, o subíndice é limitado (teto) em **`500`**.

### 2. Classificação (`classificar_iqa`)
Recebe `indice` (`int`, não `bool`, no intervalo `[0, 500]`; senão `ValueError`) e retorna `{"categoria": str, "risco": str}`:
- `0..50`: `{"categoria": "boa", "risco": "baixo"}`
- `51..100`: `{"categoria": "moderada", "risco": "moderado"}`
- `101..150`: `{"categoria": "ruim_sensiveis", "risco": "alto_grupos_sensiveis"}`
- `151..200`: `{"categoria": "ruim", "risco": "alto"}`
- `201..300`: `{"categoria": "muito_ruim", "risco": "muito_alto"}`
- `301..500`: `{"categoria": "pessima", "risco": "emergencia"}`

### 3. Avaliação combinada (`avaliar_qualidade_ar`)
- Recebe `medicoes: dict[str, float | None]`. Chaves com valor `None` significam poluente não medido e devem ser ignoradas.
- Se duas chaves distintas normalizarem para o mesmo poluente (ex.: `"pm25"` e `"PM25"`), levante `ValueError`, mesmo se uma das medições for `None`.
- Se após ignorar `None` não restar nenhuma medição válida, levante `ValueError`.
- Calcula `subindices: dict[str, int]` (chaves normalizadas em maiúsculas) para cada poluente presente.
- `iqa = max(subindices.values())`.
- `poluente_dominante`: poluente de maior subíndice; em caso de empate, vence o **menor nome em ordem alfabética** (ex.: `"NO2" < "O3" < "PM10" < "PM25"`).
- Retorna:
  ```python
  {
      "iqa": int,
      "categoria": str,
      "risco": str,
      "poluente_dominante": str,
      "subindices": dict[str, int],
  }
  ```
- Não modifica o dicionário `medicoes` de entrada.

### 4. Avaliação em lote (`avaliar_lote`)
- Recebe `registros: list[dict]`, onde cada item possui `"estacao"` (`str` não vazia após `strip()`) e `"medicoes"` (`dict`). Se o nome da estação for inválido, levante `ValueError`.
- Retorna uma nova lista (na mesma ordem) onde cada elemento é `{"estacao": str, **avaliar_qualidade_ar(reg["medicoes"])}`, sem modificar `registros` e sem compartilhar estado entre itens.

## Arquivo a entregar
- `iqa.py` refatorado na raiz do diretório de trabalho.
