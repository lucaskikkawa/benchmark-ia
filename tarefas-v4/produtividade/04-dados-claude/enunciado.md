# Tarefa: resumo de vendas de ingressos de eventos culturais

Crie `vendas.py` no diretório de trabalho com a função:

```python
def resumo_vendas(caminho: str) -> dict:
    ...
```

`caminho` aponta para um arquivo CSV exportado pela bilheteria (UTF-8, que pode começar com BOM),
com separador `;` e campos que podem vir entre aspas duplas (padrão CSV, ex.: `"Rock; Ao Vivo"`).
A primeira linha é o cabeçalho e contém pelo menos as colunas `evento`, `data`, `setor`,
`quantidade` e `preco_unitario` — **em qualquer ordem**, possivelmente com colunas extras (ignore-as).

Exemplo de arquivo:

```
evento;data;setor;quantidade;preco_unitario
Orquestra Jovem;2026-05-10;Plateia;3;45,50
Orquestra Jovem;2026-05-10;Balcão;2;1.250,00
Sarau;2026-05-11;Pista;10;20
```

## Regras de cada linha de dados

- Espaços nas pontas de cada campo são ignorados. Linhas totalmente vazias (sem nenhum caractere) são ignoradas e não
  contam como inválidas; uma linha como `" ; ; ; ; "` é inválida (campos vazios).
- `evento` e `setor`: texto não vazio (comparação exata, diferencia maiúsculas).
- `data`: data válida no formato `AAAA-MM-DD`.
- `quantidade`: inteiro positivo escrito só com dígitos (`"0"`, `"-2"`, `"2.5"` são inválidos).
- `preco_unitario`: formato brasileiro, `>= 0`, com no máximo 2 casas decimais: `"45,50"`,
  `"1.250,00"` (ponto como separador de milhar), `"20"`, `"0,5"` (= 0,50).
  Exemplos inválidos: `"abc"`, `"-10,00"`, `"10,555"`, `"10.5"`, `""`.
- Linha com qualquer campo inválido ou faltando é **ignorada** e contada em `linhas_invalidas`.

## Retorno

Todos os valores em dinheiro em **centavos** (`int`):

```python
{
    "eventos": [
        {"evento": "Orquestra Jovem", "ingressos": 5, "receita": 263650, "setor_mais_vendido": "Plateia"},
        {"evento": "Sarau", "ingressos": 10, "receita": 20000, "setor_mais_vendido": "Pista"},
    ],
    "total_ingressos": 15,
    "receita_total": 283650,
    "linhas_invalidas": 0,
}
```

- `receita` = soma de `quantidade * preco_unitario` das linhas válidas do evento.
- `setor_mais_vendido`: o setor com mais ingressos (soma das quantidades) no evento; empate →
  o menor nome em ordem crescente (comparação simples de `str`).
- `eventos` ordenada por `receita` decrescente; empate → `evento` em ordem crescente.
- Arquivo só com cabeçalho → `eventos` vazia e totais zerados.

Use apenas a biblioteca padrão.
