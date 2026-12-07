# Tarefa: classificação de um campeonato (mini-projeto Python, 4 módulos)

Implemente os módulos abaixo (esqueletos no diretório de trabalho), só com a biblioteca padrão. Fluxo:
`placares.py` (texto → jogos) → `tabela.py` (jogos → tabela ordenada) → `relatorio.py` (tabela → relatório) → `cli.py`.

## 1. `placares.py`
- `ErroEntrada(ValueError)` (já no esqueleto) tem o atributo `linha`: número **1-based** da linha do arquivo de partidas que causou o erro (contando linhas vazias e comentários), ou `None` para erros que não vêm de uma linha.
- `normalizar_nome(nome) -> str`: tira os espaços das pontas e colapsa espaços internos repetidos (`" Vila   Nova "` → `"Vila Nova"`). Nomes são comparados **depois** disso, diferenciando maiúsculas.
- `ler_placares(linhas: list[str]) -> list[tuple[str, int, int, str]]`: cada linha tem o formato `<mandante> <gols> x <gols> <visitante>` (ex.: `"Vila Nova 2 x 1 Rio Branco"`):
  1. Tudo a partir do primeiro `#` é comentário; linhas que ficam vazias/só espaços são ignoradas.
  2. Separador `x` ou `X` com pelo menos um espaço de cada lado; pelo menos um espaço entre nome e gols; espaços extras tolerados. Gols só com dígitos ASCII `0-9`. Nomes podem ter espaços, dígitos e a letra x (`"Caxias"`, `"Atlético 1909"`).
  3. `- x -` (traço nos dois lados) marca **jogo adiado**. Traço em só um lado é inválido.
  4. **Jogo repetido**: para cada par mandante→visitante (nomes normalizados) vale só a **última** ocorrência; se ela for adiada, o par não entra. `A 1 x 0 B` e `B 1 x 0 A` são jogos diferentes.
  5. Qualquer outra linha fora do formato, ou time contra ele mesmo → `ErroEntrada` com `linha` preenchido.
  - Retorna um `(mandante, gols_mandante, gols_visitante, visitante)` por par, com nomes normalizados, **na ordem da última ocorrência** de cada par no arquivo.
- `ler_punicoes(dados) -> dict[str, int]`: `dados` é o objeto JSON lido (`{time: pontos_perdidos}`). Não ser `dict`, valor que não é `int` (`bool` não conta), valor negativo ou nome vazio após normalizar → `ErroEntrada` (`linha=None`). Chaves são normalizadas; chaves que viram o mesmo nome têm os valores **somados**.

## 2. `tabela.py` — `montar_tabela(jogos, punicoes) -> list[dict]`
Recebe a saída de `ler_placares` e de `ler_punicoes` (nomes já normalizados; esta etapa não normaliza). Uma linha por time que aparece em algum jogo, com as chaves `time, pontos, jogos, vitorias, empates, derrotas, gols_pro, gols_contra, saldo` (`saldo = gols_pro - gols_contra`). Vitória 3 pontos, empate 1. Depois subtrai as punições (pontos podem ficar negativos; punição de time que não jogou é ignorada). Ordem:
1. mais pontos; 2. mais vitórias; 3. maior saldo; 4. mais gols pró;
5. **confronto direto**: mais pontos só nos jogos entre os times ainda empatados nos critérios 1–4 (todos eles, mesmo 3 ou mais; sem punições);
6. nome crescente (comparação de `str`).

## 3. `relatorio.py`
- `aproveitamento(pontos, jogos) -> Decimal`: `100 * pontos / (3 * jogos)` com **1 casa**, `ROUND_HALF_UP` (metade para longe do zero: `-6.25` → `-6.3`).
- `formas(jogos, limite=5) -> dict[str, str]`: para cada time, as letras `V`/`E`/`D` dos seus jogos **na ordem da lista `jogos`**, mantendo só as últimas `limite` (mais recente à direita).
- `gerar_relatorio(tabela, jogos, rebaixados=2) -> dict`: recebe a tabela já ordenada (não reordena) e a lista de jogos. Retorna
  `{"classificacao": [...], "lider": str | None, "rebaixados": [...], "total_jogos": int}`; cada item de `classificacao` é
  `{"posicao", "time", "pontos", "jogos", "vitorias", "saldo", "aproveitamento", "forma"}`, com `posicao` 1, 2, 3… na ordem recebida, `aproveitamento` como **str** de `aproveitamento()` (ex.: `"66.7"`, `"-11.1"`) e `forma` de `formas()`. `lider` = primeiro time (`None` se vazia). `rebaixados` = nomes das últimas `rebaixados` linhas, na ordem da tabela, **só se** a tabela tiver mais que `2 * rebaixados` times (senão `[]`). `total_jogos` = `len(jogos)`. `rebaixados` que não é `int >= 0` (`bool` não conta) → `ValueError`.
- `para_csv(relatorio) -> str`: separador `;`, cabeçalho `posicao;time;pontos;jogos;vitorias;saldo;aproveitamento;forma`, uma linha por item, aproveitamento com **vírgula** decimal (`66,7`), cada linha terminada por `\n`.

## 4. `cli.py`
- `executar(caminho_partidas, caminho_punicoes=None, rebaixados=2) -> dict`: lê os arquivos (UTF-8, pode ter BOM), roda as três etapas e devolve o relatório. JSON de punições malformado → `ErroEntrada`.
- `main(argv) -> int` e `python cli.py PARTIDAS [--punicoes ARQ.json] [--formato json|csv] [--rebaixados N] [--saida ARQ]`: escreve o relatório (JSON, padrão; ou o texto de `para_csv`) no stdout ou, com `--saida`, no arquivo (stdout vazio). Sucesso → código 0. Arquivo inexistente ou qualquer `ValueError` (inclui `ErroEntrada`) → mensagem no stderr, código **2**, nada no stdout e o arquivo de `--saida` não é criado; se o erro tiver `linha`, a mensagem contém `linha <N>`. O módulo termina com `if __name__ == "__main__": sys.exit(main(sys.argv[1:]))`.

Exemplo: `["Vila Nova 2 x 1 Rio Branco", "Rio Branco 0 x 0 Caxias"]` → tabela Vila Nova (3 pts), Caxias (1), Rio Branco (1, saldo -1); formas `{"Vila Nova": "V", "Rio Branco": "DE", "Caxias": "E"}`.
