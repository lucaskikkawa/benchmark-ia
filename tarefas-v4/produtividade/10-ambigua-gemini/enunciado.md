# 10 - Planejador de Estudos Semanal (Mini-Projeto com Pontos Abertos)

Entregue validacao.py, alocador.py, planejador.py e SUPOSICOES.md na raiz. Use a biblioteca padrão, sem mutar entradas. gerar_plano_estudos encadeia validar_entrada, alocar_horas e montar_plano.

### 1. `validacao.py`
```python
def validar_entrada(disciplinas: list[dict], horas_disponiveis: float, *, casas_decimais: int = 2) -> dict:
```
Valide tipos na entrada inteira antes de valores. TypeError para disciplinas fora de list[dict], horas_disponiveis fora de int/float, casas_decimais fora de int e, para campos presentes, nome fora de str, congelada fora de bool ou peso/nota_atual/meta/horas_min/horas_max fora de int/float. Os numéricos excluem bool. Só horas_max aceita None.

ValueError para casas fora de 0..4, orçamento negativo/não finito, ausência de nome/peso/nota_atual/meta, nome vazio ou repetido após NFC, colapso de espaços e casefold, peso não positivo ou não finito, notas/metas fora de [0,10] ou não finitas. Limites horários definidos são não negativos, finitos e múltiplos da unidade. Rejeite mínimo acima do máximo, mínimo positivo em congelada ou soma dos mínimos acima do orçamento. Padrões: congelada=False, horas_min=0, horas_max=None.

Retorne orcamento (Decimal(str(horas_disponiveis)) quantizado HALF_UP), unidade (Decimal(10)**(-casas_decimais)), casas_decimais e disciplinas em ordem original. Itens têm nome normalizado, peso, nota_atual, meta, defasagem=max(0,meta-nota_atual), congelada, horas_min e horas_max. Numéricos são Decimal, com horas_max opcional e ambos os limites zero na unidade em congeladas.

### 2. `alocador.py`
```python
def quantizar_maiores_restos(
    disciplinas: list[dict],
    cotas_continuas: list[Decimal],
    alvo_total: Decimal,
    unidade: Decimal,
) -> list[Decimal]:

def alocar_horas(dados_validados: dict) -> dict:
```
- **`quantizar_maiores_restos`**:
  - Validação de junção: `TypeError` se `disciplinas`/`cotas_continuas` não forem `list`, se algum elemento tiver tipo inválido (`dict`/`Decimal`) ou se `alvo_total`/`unidade` não forem `Decimal`; `ValueError` se os comprimentos diferirem, `unidade <= 0` ou não finita, `alvo_total < 0` ou não finito ou não múltiplo de `unidade`, alguma cota for negativa/não finita, `sum(pisos) > alvo_total` ou faltarem disciplinas elegíveis para absorver as unidades residuais.
  - Trunca cada cota para baixo (`ROUND_FLOOR`) ao múltiplo exato de `unidade` e distribui as unidades residuais `(alvo_total - sum(pisos)) // unidade` (no máximo `+ unidade` por disciplina elegível: `not congelada` e `horas_max is None or piso + unidade <= horas_max`) nesta ordem estrita de desempate:
    1. Maior resto fracionário exato em `Decimal` (`cota - piso`, decrescente)
    2. Maior `defasagem` (decrescente)
    3. Maior `peso` (decrescente)
    4. Menor `(nome.casefold(), nome)` (crescente)
  - Retorna a lista de horas em `Decimal` (quantizadas em `unidade`) na mesma ordem de `disciplinas`.
- **`alocar_horas`**:
  - Validação defensiva da Junção 1 → 2: `TypeError` para tipos incorretos (`dados_validados` não `dict`, `orcamento`/`unidade`/campos numéricos não `Decimal`, `disciplinas` não `list` de `dict`, `nome` não `str`, `congelada` não `bool`); `ValueError` para chaves obrigatórias ausentes (`orcamento`, `unidade`, `disciplinas`, e nos itens `nome`, `peso`, `defasagem`, `congelada`, `horas_min`, `horas_max`), `unidade <= 0`, `orcamento < 0` ou não múltiplo de `unidade`, `nome` vazio/não normalizado em NFC com espaços colapsados/duplicado por `casefold()`, `peso <= 0`, `defasagem < 0`, `horas_min`/`horas_max` negativos ou não múltiplos de `unidade`, conflitos (`horas_min > horas_max`, `congelada and horas_min > 0`, `sum(horas_min) > orcamento`).
  - Regras obrigatórias de alocação:
    - Disciplina congelada recebe `0`; disciplina ativa obedece `horas_min <= horas` e, se definido, `horas <= horas_max`.
    - Se `disciplinas` for vazia: `total_horas = 0` e `horas_nao_alocadas = orcamento`. Se `orcamento == 0`: todas recebem `0` e `horas_nao_alocadas = 0`.
    - Se todas tiverem capacidade finita (congeladas = `0`, demais com `horas_max` definido) e a soma das capacidades for `<= orcamento`, cada ativa recebe `horas_max` e `horas_nao_alocadas = orcamento - soma_capacidades`. Caso contrário, `horas_nao_alocadas = 0`, redistribuindo sobras de disciplinas saturadas em `horas_max` e quantizando com `quantizar_maiores_restos`.
    - **Conservação exata em `Decimal`**: `sum(horas) == total_horas` e `total_horas + horas_nao_alocadas == orcamento`.
    - **Monotonicidade e simetria** (entre ativas sem piso/teto ativos): com mesmo `peso` e mesma `meta`, maior `defasagem` recebe `horas >=`; com mesma `nota_atual` e mesma `meta` (`defasagem > 0`), maior `peso` recebe `horas >=`; disciplinas idênticas em `(peso, defasagem)` recebem cotas contínuas idênticas (a fórmula depende apenas dos atributos numéricos, não da ordem ou do nome).
  - **Retorno (Junção 2 → 3)**:
    ```python
    {
        "total_horas": Decimal,
        "horas_nao_alocadas": Decimal,
        "itens": [
            {"nome": str, "horas": Decimal, "defasagem": Decimal, "peso": Decimal, "congelada": bool},
            ...
        ],
    }
    ```

### 3. `planejador.py`
```python
def montar_plano(alocacao: dict) -> dict:

def gerar_plano_estudos(
    disciplinas: list[dict],
    horas_disponiveis: float,
    *,
    casas_decimais: int = 2,
) -> dict:
```
- **`montar_plano`**:
  - Validação defensiva da Junção 2 → 3: `TypeError` para tipos inválidos (`alocacao` não `dict`, `total_horas`/`horas_nao_alocadas` ou campos numéricos não `Decimal`, `itens` não `list` de `dict`, `nome` não `str`, `congelada` não `bool`); `ValueError` para chaves obrigatórias ausentes, valores negativos/não finitos, `peso <= 0`, `nome` vazio ou violação de conservação (`sum(item["horas"]) != total_horas`).
  - Ordena `"alocacoes"` por `"horas"` **decrescente**; em empate, por `(nome.casefold(), nome)` **crescente**.
  - Converte os valores de horas para `float` e inclui `"prioridade"` (`str` não vazia) em cada item, retornando:
    `{"total_horas": float, "horas_nao_alocadas": float, "alocacoes": [{"nome": str, "horas": float, "prioridade": str}, ...]}`.
- **`gerar_plano_estudos`**: executa `validar_entrada` → `alocar_horas` → `montar_plano`.
- **Escalabilidade**: suporte milhares de disciplinas e orçamentos elevados em tempo eficiente (sem laços unitários sobre `orcamento / unidade` nem verificações $O(n^2)$).

## Pontos Abertos e Arquivo `SUPOSICOES.md` (OBRIGATÓRIO)

Ficam propositalmente abertos para decisão de projeto:
- Como distribuir horas quando todas as disciplinas elegíveis já atingiram ou superaram a meta (`nota_atual >= meta`).
- Se disciplinas na meta recebem carga de manutenção quando outras ainda estão em déficit.
- A fórmula exata combinando `peso` e `defasagem` (linear, quadrática etc.) na parcela livre contínua e na redistribuição após saturação de `horas_max`.
- Os rótulos e faixas usados em `"prioridade"` (inclusive para congeladas ou na meta).
- Como lidar com campos extras na entrada (sem mutar a entrada).

Crie **`SUPOSICOES.md`** na raiz explicando cada premissa adotada e sua justificativa técnica. Os testes automatizados verificam **exclusivamente** o núcleo explícito acima (ponta a ponta e por módulo) e a existência/conteúdo de `SUPOSICOES.md`.
