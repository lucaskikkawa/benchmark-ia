# Tarefa: refatorar o cálculo de tarifas do bilhete único

O arquivo `tarifas.py` (no diretório de trabalho) tem a função `gerar_relatorio(viagens)`, que
calcula quanto cada cartão de transporte pagou num dia e devolve um relatório em texto. Ela
funciona, mas é difícil de ler (listas com índices mágicos, valores repetidos, if/elif longos).

**Refatore `tarifas.py`** mantendo exatamente o mesmo comportamento observável de
`gerar_relatorio` para qualquer entrada: mesma string retornada (caractere a caractere) e, nas
entradas inválidas, o mesmo tipo de exceção. A lista `viagens` e os dicts não devem ser
modificados. Os testes comparam a sua versão com a original em muitas entradas.

## Entrada

`viagens` é uma lista de dicts, na ordem em que as viagens aconteceram:

```python
{"cartao": "A1", "tipo": "estudante", "modo": "metro", "minuto": 455}
```

(`minuto` = minutos desde 0h; `tipo` ∈ comum/estudante/idoso; `modo` ∈ onibus/metro/trem.)

## Regras atuais (preservar)

- Preço base: ônibus 500 centavos, metrô 550, trem 550. Modo desconhecido → `ValueError`.
- Integração: se o cartão já pagou uma viagem "cheia" e a viagem atual acontece até
  120 minutos depois dela (diferença `<= 120`), e ainda não houve 2 integrações desde essa viagem
  cheia, a viagem atual é uma integração e paga só a diferença `preço base atual − preço base da
  viagem cheia` (nunca negativa). Caso contrário, a viagem atual passa a ser a nova viagem cheia.
- Depois disso aplica-se o tipo: estudante paga metade (divisão inteira), idoso paga 0, comum
  paga o valor; tipo desconhecido → `ValueError`.
- Relatório: uma linha por cartão em ordem crescente, `"<cartao>: R$ <reais>,<centavos> (<n> viagens)"`,
  e uma linha final `"TOTAL: R$ <reais>,<centavos>"`, unidas por `"\n"`.

## Estrutura exigida

Além de `gerar_relatorio(viagens: list[dict]) -> str`, o módulo deve expor:

```python
TARIFAS: dict[str, int]      # {"onibus": 500, "metro": 550, "trem": 550}
JANELA_INTEGRACAO = 120      # minutos
MAX_INTEGRACOES = 2

def preco_base(modo: str) -> int:
    """Preço do modo em centavos, lido de TARIFAS. ValueError se o modo não existe."""

def aplicar_tipo(valor: int, tipo: str) -> int:
    """Valor a pagar pelo tipo de cartão (comum, estudante, idoso). ValueError se desconhecido."""

def formatar_reais(centavos: int) -> str:
    """Ex.: 1205 -> 'R$ 12,05'; 0 -> 'R$ 0,00' (centavos >= 0)."""
```

`gerar_relatorio` deve usar essas funções (buscando-as no escopo do módulo, sem duplicar a
lógica) e as constantes devem ser consultadas no momento da chamada: alterar
`tarifas.TARIFAS`, `tarifas.JANELA_INTEGRACAO` ou `tarifas.MAX_INTEGRACOES` muda o resultado.
Use apenas a biblioteca padrão.
