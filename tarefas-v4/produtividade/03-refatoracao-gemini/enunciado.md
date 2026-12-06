# 03 - Refatoração de Calculadora de Comanda e Divisão de Conta

O módulo `comanda.py` existente no diretório de trabalho implementa o fechamento de comandas de um restaurante, mas foi escrito de forma monolítica e apresenta problemas estruturais e de precisão: mantém estado global mutável que vaza entre chamadas, modifica os dicionários de entrada, sofre com erros de arredondamento de ponto flutuante na divisão de centavos e aplica incorretamente cupons, itens cancelados e taxa de serviço.

Refatore `comanda.py` mantendo a interface pública limpa, modular, sem estado global e aderente a todas as regras abaixo.

## Interface Pública Obrigatória

```python
def fechar_comanda(
    itens: list[dict],
    taxa_servico_pct: float = 10.0,
    cupom: dict | None = None,
    pessoas: int = 1,
) -> dict:
    ...

def dividir_conta(
    total: float,
    pessoas: int,
    pesos: list[float] | None = None,
) -> list[float]:
    ...
```

## Especificação

### 1. Entradas e validações (`ValueError`)
- Cada item em `itens` é um dicionário com:
  - `"nome"` (`str`), `"categoria"` (`str`), `"preco_unitario"` (`int | float`, `>= 0`), `"quantidade"` (`int`, `> 0`, não `bool`).
  - `"desconto_pct"` (`int | float`, opcional, padrão `0.0`, no intervalo `[0, 100]`).
  - `"cancelado"` (`bool`, opcional, padrão `False`).
- `taxa_servico_pct`: número (`int | float`, não `bool`) no intervalo `[0, 100]`.
- `pessoas`: inteiro (`int`, não `bool`) `>= 1`.
- `cupom`: `None` ou dicionário com:
  - `"tipo"`: `"percentual"` ou `"valor_fixo"`.
  - `"valor"`: número `>= 0` (e `<= 100` quando `"tipo" == "percentual"`).
  - `"categoria"` (`str | None`, opcional, padrão `None`).
- Em `dividir_conta`: `total >= 0`, `pessoas >= 1` (inteiro, não `bool`); se `pesos` não for `None`, deve ter `len(pesos) == pessoas`, todos os pesos numéricos `>= 0` e soma estritamente `> 0`.
- Qualquer violação de validação deve levantar `ValueError`.

### 2. Regras de cálculo monetário (precisão em centavos)
Todos os valores monetários devem usar aritmética decimal exata (`Decimal` / centavos inteiros) com arredondamento **metade para cima (`ROUND_HALF_UP`)** para 2 casas decimais:
1. Itens com `"cancelado": True` são ignorados nos cálculos financeiros e contabilizados em `"itens_cancelados"`.
2. Para cada item ativo:
   - Valor bruto do item: `round_half_up(preco_unitario * quantidade)`.
   - Valor líquido do item (após desconto do item): `round_half_up(valor_bruto_item * (1 - desconto_pct / 100))`.
3. `subtotal_bruto` = soma dos valores brutos dos itens ativos.
4. `subtotal_apos_itens` = soma dos valores líquidos dos itens ativos.
5. `desconto_itens` = `subtotal_bruto - subtotal_apos_itens`.
6. **Cupom (`desconto_cupom`)**:
   - Se `cupom is None`: `desconto_cupom = 0.00`.
   - Base elegível: se `cupom.get("categoria")` for `None`, é `subtotal_apos_itens`; caso contrário, é a soma dos valores líquidos apenas dos itens ativos cuja `"categoria"` coincide exatamente com a categoria do cupom.
   - Se `"tipo" == "percentual"`: `round_half_up(base_elegivel * valor / 100)`.
   - Se `"tipo" == "valor_fixo"`: `min(base_elegivel, round_half_up(valor))` (nunca excede a base elegível e nunca gera subtotal negativo).
7. `subtotal_liquido = subtotal_apos_itens - desconto_cupom`.
8. `taxa_servico = round_half_up(subtotal_liquido * taxa_servico_pct / 100)`.
9. `total = subtotal_liquido + taxa_servico`.
10. `divisao = dividir_conta(total, pessoas)`.

### 3. Regra de `dividir_conta(total, pessoas, pesos=None)`
Converta o total para centavos inteiros arredondando `total * 100` para o inteiro mais próximo com `ROUND_HALF_UP`.
- **Divisão igualitária (`pesos is None`)**:
  - Cada pessoa recebe `base = total_centavos // pessoas` centavos; os `r = total_centavos % pessoas` centavos restantes são distribuídos (+1 centavo cada) para as **primeiras `r` pessoas** da lista.
  - Exemplo: `dividir_conta(100.00, 3) -> [33.34, 33.33, 33.33]`.
- **Divisão ponderada (`pesos` informado)**:
  - Use o **Método dos Maiores Restos**: para cada índice `i`, calcule a cota exata `cota_i = Decimal(total_centavos) * Decimal(str(pesos[i])) / soma_pesos`, tome a parte inteira `floor(cota_i)` e distribua os centavos restantes (+1 centavo cada) para os índices com **maior parte fracionária** (`cota_i - floor(cota_i)`), desempatando pelo **menor índice `i`**.
  - A soma exata das cotas em centavos deve igualar `total_centavos`.

### 4. Requisitos adicionais
- **Sem estado global**: chamadas independentes de `fechar_comanda` não podem interferir entre si (mesmo usando o mesmo cupom).
- **Imutabilidade**: não modifique `itens`, os dicionários internos, `cupom` nem `pesos`.
- **Retorno de `fechar_comanda`**: dicionário com chaves `"subtotal_bruto"`, `"desconto_itens"`, `"desconto_cupom"`, `"taxa_servico"`, `"total"`, `"itens_cancelados"`, `"divisao"`.

## Arquivo a entregar
- `comanda.py` refatorado na raiz do diretório de trabalho.
