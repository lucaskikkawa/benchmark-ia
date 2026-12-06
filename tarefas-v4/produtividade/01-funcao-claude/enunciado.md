# Tarefa: tabela de classificação de um campeonato

Crie `classificacao.py` no diretório de trabalho com a função:

```python
def classificar(partidas: list[str]) -> list[tuple[str, int, int, int, int, int]]:
    ...
```

Cada elemento de `partidas` é o placar de um jogo no formato

```
<mandante> <gols do mandante> x <gols do visitante> <visitante>
```

por exemplo `"Vila Nova 2 x 1 Rio Branco"`. Regras do formato:

- O separador é a letra `x` (minúscula ou maiúscula), com pelo menos um espaço antes e depois.
  Também há pelo menos um espaço entre cada nome e o seu número de gols; espaços extras em
  qualquer ponto (inclusive no início e no fim da linha) são tolerados.
- Os gols são inteiros não negativos escritos só com dígitos (`0`, `3`, `12`...).
- Os nomes dos times podem ter espaços, dígitos e a letra `x` (ex.: `"Caxias"`, `"Xerém"`,
  `"Atlético 1909"`). O nome é o texto sem os espaços das pontas; times são comparados
  exatamente (`"Bahia"` e `"bahia"` são times diferentes).
- Linhas vazias ou só com espaços são ignoradas.
- Qualquer outra linha fora do formato (sem placar, gol negativo ou não numérico, nome vazio)
  ou um jogo de um time contra ele mesmo gera `ValueError`.

Pontuação: vitória = 3 pontos, empate = 1, derrota = 0.

Retorne uma tupla por time que aparece em alguma partida:
`(time, pontos, jogos, vitorias, saldo_de_gols, gols_pro)`, ordenada pelos critérios de desempate,
nesta ordem:

1. mais pontos;
2. mais vitórias;
3. maior saldo de gols (gols pró − gols contra);
4. mais gols pró;
5. nome do time em ordem crescente (comparação simples de `str`).

Lista vazia (ou só com linhas vazias) → `[]`. Não modifique a lista recebida. Use apenas a
biblioteca padrão.

Exemplo:

```python
classificar(["Vila Nova 2 x 1 Rio Branco", "Rio Branco 0 x 0 Caxias"])
# [("Vila Nova", 3, 1, 1, 1, 2),
#  ("Caxias", 1, 1, 0, 0, 0),
#  ("Rio Branco", 1, 2, 0, -1, 1)]
```
