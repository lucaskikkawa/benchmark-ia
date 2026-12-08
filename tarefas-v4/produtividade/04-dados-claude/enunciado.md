# Tarefa: pipeline de bilheteria de eventos culturais (mini-projeto Python)

Implemente os 4 módulos abaixo no diretório de trabalho (os esqueletos já estão nele), usando
só a biblioteca padrão. Cada etapa consome a saída da anterior (os testes também chamam cada etapa
isoladamente, com entradas fixas):
`catalogo.py` → `vendas.py` → `relatorio.py` → `cli.py`. Dinheiro sempre em **centavos** (`int`).

## 1. `catalogo.py` — `carregar_catalogo(caminho: str) -> dict`

Lê um JSON (UTF-8) que é uma lista de eventos, ex.:
`[{"codigo": "ORQ", "nome": "Orquestra Jovem", "setores": [{"nome": "Plateia", "capacidade": 4, "preco": 4550}, {"nome": "Balcão", "capacidade": 4, "preco": 3000}]}]`.
Retorna `{codigo: {"nome": nome, "setores": {nome_setor: {"capacidade": int, "preco": int}}}}`.
`ValueError` se: JSON inválido; a raiz não for lista; `codigo`, `nome` (do evento ou do setor) não forem strings não
vazias; houver código repetido; `setores` não for lista não vazia ou repetir nome de setor no mesmo evento;
`capacidade` não for inteiro `> 0`; `preco` não for inteiro `>= 0` (`bool` e `float` não são inteiros).

`carregar_cupons(caminho: str) -> dict`: lê um JSON objeto `{codigo: percentual}` e devolve
`{CODIGO: percentual}` com o código **sem espaços nas pontas e em maiúsculas** (é assim que
`vendas.py` compara). `ValueError` se: JSON inválido ou não objeto; código vazio após normalizar;
dois códigos iguais após normalizar; percentual que não é inteiro de 1 a 50 (`bool` não conta).

## 2. `vendas.py` — `processar_vendas(caminho: str, catalogo: dict, cupons: dict | None = None) -> dict`

CSV UTF-8 (pode começar com BOM), separador `;`, aspas no padrão CSV. Cabeçalho com as colunas
obrigatórias `pedido`, `evento`, `setor`, `quantidade`, `tipo` e as opcionais `status` e `cupom`, em qualquer
ordem, com extras ignoradas; nomes comparados sem espaços nas pontas e sem diferenciar maiúsculas.
Arquivo vazio ou cabeçalho sem coluna obrigatória → `ValueError`.

As linhas são processadas **na ordem do arquivo**; espaços nas pontas dos campos são ignorados;
linhas totalmente vazias (sem colunas) são puladas. Cada outra linha é exatamente uma destas: venda aceita,
cancelamento, inválida ou esgotada.

1. `status` (sem diferenciar maiúsculas; coluna ausente = vazio): vazio ou `pago` → venda;
   `cancelado` → cancelamento; qualquer outro valor → inválida.
2. **Cancelamento**: só o `pedido` importa (os demais campos podem estar vazios). Se existe venda
   aceita e ainda não cancelada com esse pedido, ela é desfeita (sai das vendas e devolve a
   capacidade) e conta em `cancelamentos`; senão a linha é inválida.
3. **Venda inválida** se: faltar campo (menos colunas que o cabeçalho); `pedido` vazio; `evento` não for código do catálogo; `setor`
   não existir **nesse** evento (comparação exata); `quantidade` não for inteiro positivo só com
   dígitos; `tipo` não for `inteira`/`meia` (sem diferenciar maiúsculas); ou o `pedido` já tiver sido
   usado por uma venda aceita anterior (mesmo que cancelada depois); ou o `cupom` (sem espaços nas
   pontas, comparado em maiúsculas; vazio/coluna ausente = sem cupom) não estiver em `cupons`; ou o
   cupom já estiver numa venda **ativa** (aceita e não cancelada) do **mesmo evento** — cada cupom vale
   uma vez por evento; cancelar a venda libera o cupom; venda esgotada ou inválida não o ocupa.
4. **Esgotada**: venda válida cuja quantidade passa da capacidade restante do setor (capacidade menos
   os ingressos das vendas aceitas e não canceladas até aquele ponto). Nada é vendido e o pedido não
   fica reservado.
5. **Valor**: unitário = `preco` do setor; `meia` = metade, arredondada ao centavo com metade para
   cima (4550 → 2275; 4551 → 2276). Valor = quantidade × unitário; se `quantidade >= 10`, aplica
   10% de desconto arredondando o valor resultante com metade para cima (`valor * 90 / 100`, ex.:
   `15015` → `13514`). **Depois**, com cupom de `p`%,
   `desconto_cupom` = `p`% desse valor, arredondado com metade para cima, e o valor final é
   `valor - desconto_cupom` (sem cupom, `desconto_cupom` = 0).

Retorna `{"vendas": [...], "invalidas": int, "esgotadas": int, "cancelamentos": int}`; `vendas` são as
vendas aceitas e não canceladas, na ordem do arquivo, cada uma
`{"pedido": str, "evento": codigo, "setor": str, "quantidade": int, "valor": int, "desconto_cupom": int, "cupom": str | None}`
(`cupom` = código normalizado, em maiúsculas, ou `None` sem cupom).

## 3. `relatorio.py` — `montar_relatorio(catalogo: dict, processado: dict) -> dict`

Usa só os dois argumentos (não lê arquivos). Para o catálogo acima e o CSV

```
pedido;evento;setor;quantidade;tipo;status
A1;ORQ;Plateia;3;inteira;
A2;ORQ;Plateia;2;meia;pago
A3;ORQ;Balcão;2;MEIA;
A1;;;;;cancelado
A4;ORQ;Plateia;2;meia;
```

(A2 esgota; o cancelamento de A1 libera a Plateia para A4) o resultado é:

```python
{"eventos": [{"codigo": "ORQ", "nome": "Orquestra Jovem", "ingressos": 4, "receita": 7550,
              "ocupacao": 50, "setor_mais_vendido": "Balcão",
              "por_setor": [{"setor": "Balcão", "ingressos": 2, "receita": 3000},
                            {"setor": "Plateia", "ingressos": 2, "receita": 4550}]}],
 "total_ingressos": 4, "receita_total": 7550, "invalidas": 0, "esgotadas": 1, "cancelamentos": 1,
 "descontos_cupom": 0, "por_cupom": []}
```

- Uma entrada para **cada** evento do catálogo; sem vendas → zeros e `setor_mais_vendido` `None`.
- `ocupacao` = ingressos × 100 / soma das capacidades do evento, inteiro com metade para cima (1 de 8 → 13).
- `setor_mais_vendido`: setor com mais ingressos; empate → menor nome (comparação de `str`).
- `por_setor`: um item por setor **do catálogo** do evento (inclusive sem vendas), em ordem de nome (`str`).
- `eventos` em ordem de `receita` decrescente, depois `codigo` crescente. Contadores vêm de
  `processado`; `descontos_cupom` = soma dos `desconto_cupom` das vendas.
- `por_cupom`: um item `{"cupom": CODIGO, "vendas": n, "desconto": soma dos desconto_cupom}` por cupom
  presente nas vendas (todas as vendas, de qualquer evento), em ordem de `desconto` decrescente, depois `cupom` crescente.
- `para_csv(relatorio) -> str`: cabeçalho `codigo;nome;ingressos;receita;ocupacao` e uma linha por
  evento, na ordem do relatório, com a receita como `R$ 1.234,56` e a ocupação com `%` (`50%`); cada
  linha termina em `\n`.

## 4. `cli.py` — `main(argv: list[str]) -> int` e `python cli.py CATALOGO VENDAS [--cupons ARQ] [--formato json|csv] [--saida ARQ]`

Roda as etapas (com os cupons de `--cupons`, se houver) e escreve o relatório como JSON (UTF-8,
padrão) ou o texto de `para_csv`: no arquivo `ARQ` se houver `--saida` (stdout fica vazio), senão
no stdout; código de saída 0. Arquivo de entrada inexistente ou
`ValueError` em qualquer etapa → mensagem no stderr, código **2**, nada no stdout e o arquivo de
saída **não** é criado. O módulo termina com `if __name__ == "__main__": sys.exit(main(sys.argv[1:]))`.
