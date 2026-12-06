# Tarefa: pacote `corrida` (resultados de uma corrida de rua)

Crie no diretório de trabalho o pacote `corrida/` com **exatamente estes 4 arquivos**, usando
imports relativos entre os módulos (`from .tempos import ...`) e apenas a biblioteca padrão:

```
corrida/
├── __init__.py     # reexporta a API pública
├── tempos.py       # ler_tempo, formatar_tempo
├── atletas.py      # Atleta, categoria
└── resultados.py   # Prova
```

## `tempos.py`

- `ler_tempo(texto: str) -> int` — converte `"MM:SS"` ou `"H:MM:SS"` em segundos. Espaços nas
  pontas são ignorados. Minutos e segundos têm **exatamente 2 dígitos** e valor de `00` a `59`,
  exceto o primeiro componente, que tem 1 ou mais dígitos (`"75:00"` é válido = 4500 s;
  `"1:05:09"` = 3909 s; `"0:00:00"` = 0). Qualquer outra coisa → `ValueError`
  (ex.: `"1:5:09"`, `"12:60"`, `"-1:00"`, `"1:00:00:00"`, `""`, `"abc"`).
- `formatar_tempo(segundos: int) -> str` — sempre `"H:MM:SS"`, horas sem zero à esquerda
  (`3909 -> "1:05:09"`, `59 -> "0:00:59"`, `36000 -> "10:00:00"`). Negativo → `ValueError`.

## `atletas.py`

```python
@dataclass(frozen=True)
class Atleta:
    numero: int
    nome: str
    ano_nascimento: int
    sexo: str          # "F" ou "M"
```

`__post_init__` levanta `ValueError` se `sexo` não for `"F"` ou `"M"`, se `nome` for vazio/só
espaços ou se `numero <= 0`.

`categoria(atleta: Atleta, ano_prova: int) -> str` — sexo + faixa da idade
`ano_prova - ano_nascimento`: menos de 18 → `"SUB18"`, 18–29 → `"18-29"`, 30–39 → `"30-39"`,
40–49 → `"40-49"`, 50–59 → `"50-59"`, 60 ou mais → `"60+"`. Ex.: `"F30-39"`, `"MSUB18"`, `"F60+"`.

## `resultados.py` — `class Prova`

- `Prova(ano: int)`.
- `inscrever(atleta: Atleta) -> None` — `ValueError` se já houver atleta com o mesmo `numero`.
- `registrar_chegada(numero: int, tempo: str) -> None` — `tempo` no formato de `ler_tempo`.
  `ValueError` se o número não está inscrito, se ele já tem chegada registrada ou se o tempo é
  inválido (nesses casos nada muda).
- `classificacao(categoria: str | None = None) -> list[tuple[int, Atleta, str]]` — só atletas
  com chegada (da categoria, se informada, usando `categoria(atleta, ano)`), como tuplas
  `(posicao, atleta, tempo_formatado)` ordenadas por tempo e depois por `numero`. Atletas com o
  **mesmo tempo** dividem a posição e a seguinte é pulada (ex.: 1, 2, 2, 4). A posição é
  calculada dentro da lista retornada (na classificação de uma categoria, o primeiro dela é 1).

## `__init__.py`

Deve permitir `from corrida import ler_tempo, formatar_tempo, Atleta, categoria, Prova` e definir
`__all__` com exatamente esses 5 nomes.
