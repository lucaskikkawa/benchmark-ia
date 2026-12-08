# 03 - Refatoração Modular de Calculadora de Comanda e Divisão de Conta

Refatore o fechamento de comandas em normalizacao.py, rateio.py, precificacao.py e comanda.py. Use a biblioteca padrão, preserve as entradas e elimine o estado global mutável.

### 1. `normalizacao.py` — Normalização, conversão monetária e validação de entrada
```python
def normalizar_texto(valor: str, campo: str = "texto") -> str: ...
def arredondar_centavos(valor: float | int | Decimal, arredondamento: str = "half_up") -> int: ...
def centavos_para_reais(centavos: int) -> float: ...
def preparar_itens(itens: list[dict], arredondamento: str = "half_up") -> dict: ...
def normalizar_cupom(cupom: dict | None, arredondamento: str = "half_up") -> dict | None: ...
```
- normalize texto em NFC com espaços colapsados, rejeitando não string ou vazio. arredondar_centavos multiplica valor finito int/float/Decimal por 100 e arredonda a inteiro (half_up ou half_even). centavos_para_reais recebe inteiro e devolve float com duas casas. Exclua bool dos números.
- preparar_itens exige list[dict] com nome e categoria normalizáveis, preco_unitario finito >=0, quantidade inteira >0. Padrões: desconto_pct=0.0 (finito em [0,100]), cancelado=False e isento_taxa=False (flags booleanas). Separe cancelados. Ativo tem idx original, nome, categoria casefold, quantidade, bruto_centavos (preço×quantidade arredondado), liquido_centavos (bruto×(100-desconto_pct)/100 arredondado a inteiro), desconto_pct Decimal e isento_taxa. Retorno: ativos, itens_cancelados, subtotal_bruto_centavos, subtotal_apos_itens_centavos, desconto_itens_centavos.
- normalizar_cupom valida modo inclusive para None. Cupom dict tem tipo percentual/valor_fixo, valor finito >=0 (até 100 no percentual), categoria opcional string ou categorias opcional lista não vazia (mutuamente exclusivas). Padrões: valor_minimo=0.0, min_quantidade_elegivel=0 (inteiro), teto_desconto=None e nao_cumulativo=False (bool). Limites não negativos. Retorne tipo, valor Decimal, categorias canônicas em frozenset ou None, valor_minimo_centavos, min_quantidade_elegivel, teto_centavos e nao_cumulativo. Inválidos dão ValueError.

### 2. `rateio.py` — Método dos Maiores Restos e divisão de conta
```python
def ratear_centavos(
    total_centavos: int,
    pesos_com_chave: list[tuple[Decimal | int | float, int]],
    criterio_desempate: str = "indice",
) -> list[int]: ...

def dividir_conta(
    total: float,
    pessoas: int,
    pesos: list[float] | None = None,
    criterio_desempate: str = "indice",
    arredondamento: str = "half_up",
) -> list[float]: ...
```
- `ratear_centavos`: valida `total_centavos` (`int >= 0`), `criterio_desempate` (`"indice"` | `"maior_peso"`), `pesos_com_chave` (`list` não vazia de `(peso, chave)` com `peso >= 0` finito, soma `> 0`, `chave` `int` não `bool`). Executa o **Método dos Maiores Restos** em `O(N log N)`: `cota_i = Decimal(total_centavos) * p_i / soma_pesos`, `piso_i = int(cota_i)`, distribuindo os centavos restantes (+1 cada) pelos maiores restos `cota_i - piso_i`, desempatando por menor `chave` (`"indice"`) ou maior `p_i` e depois menor `chave` (`"maior_peso"`).
- `dividir_conta`: valida `total >= 0` finito, `pessoas >= 1` (`int`), converte `total` via `arredondar_centavos`. Sem `pesos`, divide igualmente colocando os `r = total_centavos % pessoas` centavos restantes (+1 cada) nas primeiras `r` pessoas. Com `pesos` (`list` de tamanho `pessoas`), delega para `ratear_centavos` com chave `i` (`0..pessoas-1`) e converte para reais via `centavos_para_reais`.

### 3. `precificacao.py` — Cupom, rateio de desconto, couvert e taxa de serviço
```python
def aplicar_cupom(
    itens_ativos: list[dict],
    cupom_normalizado: dict | None,
    criterio_desempate: str = "indice",
    arredondamento: str = "half_up",
) -> dict: ...

def calcular_encargos(
    itens_ativos: list[dict],
    rateio_por_idx: dict[int, int],
    taxa_servico_pct: float = 10.0,
    pessoas: int = 1,
    couvert_por_pessoa: float = 0.0,
    pessoas_isentas_couvert: int = 0,
    taxa_servico_sobre_couvert: bool = False,
    arredondamento: str = "half_up",
) -> dict: ...
```
- **Regras de junção exigidas por `precificacao.py`** (qualquer violação levanta `ValueError`):
  - `itens_ativos` deve seguir o formato de `preparar_itens()["ativos"]`: `idx` único (`int >= 0`), `quantidade >= 1`, `liquido_centavos >= 0`, `desconto_pct` como `Decimal` finito em `[0, 100]`, `isento_taxa` `bool`, e `"categoria"` **já normalizada** (`c == normalizar_texto(c).casefold()`).
  - `cupom_normalizado` (quando não `None`) deve seguir o formato de `normalizar_cupom()`: `"valor"` como `Decimal` válido, `"categorias"` sendo `None` ou `frozenset` não vazio de strings **já normalizadas** (`c == normalizar_texto(c).casefold()`).
  - Em `calcular_encargos`, `rateio_por_idx` deve ser `dict` onde toda chave `idx` existe em `itens_ativos` e todo valor é `int` (não `bool`) em `[0, item["liquido_centavos"]]`.
- `aplicar_cupom`: seleciona itens elegíveis (categoria compatível e, se `nao_cumulativo`, `desconto_pct == 0`). Se `base_elegivel >= valor_minimo_centavos` e `qtd_elegivel >= min_quantidade_elegivel`: calcula `desc` (`arredondar_inteiro(base_elegivel * valor / 100)` para `"percentual"` ou `arredondar_centavos(valor)` para `"valor_fixo"`), aplica `teto_centavos` se informado e limita a `base_elegivel`. Se `desconto_cupom_centavos > 0`, rateia via `ratear_centavos` proporcionalmente a `liquido_centavos` (chave `idx`), retornando `{"desconto_cupom_centavos": int, "cupom_aplicado": True, "rateio_por_idx": dict[int, int]}`; caso contrário retorna `{"desconto_cupom_centavos": 0, "cupom_aplicado": False, "rateio_por_idx": {}}`.
- `calcular_encargos`: valida `taxa_servico_pct` em `[0, 100]`, `pessoas >= 1`, `couvert_por_pessoa >= 0`, `pessoas_isentas_couvert` em `[0, pessoas]`, `taxa_servico_sobre_couvert` `bool`.
  - `couvert_total_centavos = arredondar_centavos(couvert_por_pessoa * (pessoas - pessoas_isentas_couvert), arredondamento)` se `itens_ativos` não estiver vazia; caso contrário `0`. O couvert nunca recebe desconto de cupom.
  - `base_taxa_centavos` = soma de `(liquido_centavos - rateio_por_idx.get(idx, 0))` dos itens com `isento_taxa == False`, somando `couvert_total_centavos` apenas se `taxa_servico_sobre_couvert` for `True`.
  - `taxa_servico_centavos = arredondar_inteiro(Decimal(base_taxa_centavos) * taxa_servico_pct / 100, arredondamento)`.
  - **Contrato de retorno**: `{"couvert_total_centavos": int, "base_taxa_centavos": int, "taxa_servico_centavos": int}`.

### 4. `comanda.py` — Fachada e orquestração
Reexporta `dividir_conta` de `rateio.py` e expõe:
```python
def fechar_comanda(
    itens: list[dict],
    taxa_servico_pct: float = 10.0,
    cupom: dict | None = None,
    pessoas: int = 1,
    couvert_por_pessoa: float = 0.0,
    pesos: list[float] | None = None,
    pessoas_isentas_couvert: int = 0,
    taxa_servico_sobre_couvert: bool = False,
    criterio_desempate: str = "indice",
    arredondamento: str = "half_up",
) -> dict: ...
```
Orquestra `preparar_itens` -> `normalizar_cupom` -> `aplicar_cupom` -> `calcular_encargos` -> `dividir_conta`, propagando `ValueError` de qualquer camada (inclusive com `itens == []`) sem mutar entradas e com complexidade `O(N log N)`.
Retorna dicionário com exatamente as 9 chaves: `"subtotal_bruto"`, `"desconto_itens"`, `"desconto_cupom"`, `"taxa_servico"`, `"couvert_total"`, `"total"`, `"itens_cancelados"`, `"cupom_aplicado"`, `"divisao"`.
