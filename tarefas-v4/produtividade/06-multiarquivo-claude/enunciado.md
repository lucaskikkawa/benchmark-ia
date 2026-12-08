# Tarefa: pacote `corrida` (resultados de uma corrida de rua, mini-projeto Python)

Complete o pacote `corrida/` (no diretório de trabalho já estão `__init__.py`, que reexporta a API, e
`__main__.py`, que chama `relatorio.main`). Crie estes 4 módulos, com imports relativos
(`from .modelo import ...`) e só a biblioteca padrão. Fluxo:
`modelo.py` → `prova.py` → `importacao.py` → `relatorio.py` (`python -m corrida`).

## `modelo.py`
- `ler_tempo(texto) -> int`: `"MM:SS"` ou `"H:MM:SS"` → segundos; espaços nas pontas ignorados. Minutos/segundos com **exatamente 2 dígitos** (`00`–`59`), exceto o primeiro componente (1+ dígitos: `"75:00"` = 4500; `"1:05:09"` = 3909). Só dígitos ASCII. Qualquer outra coisa → `ValueError` (`"1:5:09"`, `"12:60"`, `"-1:00"`, `"1:00:00:00"`, `""`).
- `formatar_tempo(segundos) -> str`: sempre `"H:MM:SS"`, horas sem zero à esquerda (`59` → `"0:00:59"`); negativo → `ValueError`.
- `@dataclass(frozen=True) class Atleta(numero: int, nome: str, ano_nascimento: int, sexo: str)`: `ValueError` se `sexo` não for `"F"`/`"M"`, nome vazio/só espaços ou `numero <= 0`; o nome é guardado com espaços das pontas removidos e sequências internas de brancos reduzidas a um espaço.
- `categoria(atleta, ano_prova) -> str`: sexo + faixa de `ano_prova - ano_nascimento`: `<18` `SUB18`, `18-29`, `30-39`, `40-49`, `50-59`, `60+` (ex.: `"F30-39"`, `"MSUB18"`).

## `prova.py` — `class Prova(ano, tempo_limite=None)`
`tempo_limite` no formato de `ler_tempo` (inválido → `ValueError`). Métodos (todos levantam `ValueError` para número não inscrito e, em erro, não mudam nada):
- `inscrever(atleta)`: número repetido → erro.
- `registrar_chegada(numero, tempo)`: erro se já chegou, se desclassificado ou tempo inválido.
- `penalizar(numero, segundos)`: soma ao tempo final (acumula; antes ou depois da chegada, mesmo se desclassificado); `segundos <= 0` → erro.
- `desclassificar(numero)`: erro se já desclassificado.
- `atletas() -> list[Atleta]`: inscritos em ordem de número.
- `situacao(numero) -> str`: `"desclassificado"` (tem prioridade), senão `"sem_chegada"`, senão `"acima_do_limite"` (tempo final **acima** do limite; igual pode), senão `"classificado"`.
- `classificacao(categoria=None) -> list[tuple[int, Atleta, str]]`: só os `"classificado"` (da categoria, comparada sem espaços nas pontas e sem diferenciar maiúsculas), `(posicao, atleta, tempo_final_formatado)` por tempo final (chegada + penalidades) e depois número. Tempos iguais dividem a posição e a seguinte é pulada (1, 2, 2, 4); posição contada dentro da lista retornada.

## `importacao.py`
- `ErroImportacao(ValueError)` com atributo `linha` (1-based; cabeçalho = 1) e mensagem contendo `linha <N>`.
- `ler_inscricoes(linhas) -> list[Atleta]`: CSV `;` com cabeçalho `numero`, `nome`, `nascimento`, `sexo` em qualquer ordem (sem diferenciar maiúsculas, espaços nas pontas ignorados, extras ignoradas); `numero`/`nascimento` só dígitos ASCII; `sexo` aceito em minúscula (vira maiúscula). Linhas em branco ignoradas. Cabeçalho incompleto, campo faltando, valor inválido, `Atleta` inválido ou número repetido → `ErroImportacao` da linha. Ordem do arquivo.
- `aplicar_eventos(prova, linhas) -> list[int]`: uma linha por evento, aplicados **na ordem**: `CHEGADA <numero> <tempo>`, `PENALIDADE <numero> <segundos>`, `DQ <numero>` (comando sem diferenciar maiúsculas, campos separados por brancos, `#` inicia comentário, linhas vazias ignoradas). Linha malformada ou recusada pela `Prova` (qualquer `ValueError`) é **pulada** e seu número (1-based) entra na lista retornada; as demais continuam sendo aplicadas.

## `relatorio.py`
- `gerar_relatorio(prova, rejeitadas) -> dict`:
  `{"ano": int, "geral": [...], "categorias": {...}, "nao_classificados": {"sem_chegada": [...], "desclassificados": [...], "acima_do_limite": [...]}, "eventos_rejeitados": rejeitadas}`.
  Cada item de `geral` é `{"posicao", "numero", "nome", "categoria", "tempo"}` (de `classificacao()`); `categorias` tem uma chave por categoria com algum classificado, com os itens de `classificacao(cat)` (posições dentro da categoria). As listas de `nao_classificados` têm números em ordem crescente.
- `main(argv) -> int` — `python -m corrida INSCRICOES.csv EVENTOS.txt --ano AAAA [--limite TEMPO]`: arquivos UTF-8 (BOM opcional); imprime o relatório em JSON; código `0`, ou `1` se houve eventos rejeitados (o JSON sai igual). Arquivo inexistente, limite inválido ou `ErroImportacao` → mensagem no stderr (incluindo a de `ErroImportacao`), nada no stdout, código `2`.
