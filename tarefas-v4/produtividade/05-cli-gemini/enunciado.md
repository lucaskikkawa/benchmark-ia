# 05 - CLI de Gestão de Estoque e Ficha Técnica de Cozinha

Implemente uma ferramenta de linha de comando em `estoque_cli.py` (na raiz do diretório de trabalho) para gerenciar o estoque de ingredientes de um restaurante e validar/baixar fichas técnicas de pratos.

## Invocação

```bash
python estoque_cli.py [--db CAMINHO] [--formato texto|json] <subcomando> [opções]
```

### Opções globais (antes do subcomando)
- `--db CAMINHO`: caminho do arquivo JSON de persistência do estoque. Se omitido, utiliza a variável de ambiente `ESTOQUE_DB`; se ela também não estiver definida, usa `estoque.json` no diretório atual. `--db` sempre tem precedência sobre `ESTOQUE_DB`.
- `--formato texto|json`: formato de saída em `stdout` (padrão: `texto`).

## Unidades e Conversões
- Famílias suportadas e respectivas unidades-base armazenadas no banco:
  - Massa: `"g"` (base) e `"kg"` (`1 kg = 1000 g`)
  - Volume: `"ml"` (base) e `"l"` (`1 l = 1000 ml`)
  - Contagem: `"un"` (base)
- Converta as quantidades para a unidade-base com aritmética decimal exata (`Decimal`). Preserve a precisão dos saldos persistidos e arredonde as quantidades exibidas em `stdout` para até 4 casas decimais.
- Nomes de ingredientes suportam UTF-8 (acentos, cedilha etc.) e não podem ser vazios/só espaços.
- Misturar famílias incompatíveis para o mesmo ingrediente (ex.: `"ml"` para um ingrediente já registrado em `"g"`) é erro de domínio (código de saída `1`, mensagem em `stderr`, sem alterar o banco).

## Códigos de Saída
- `0`: operação concluída com sucesso (em `verificar-prato`, apenas quando todos os ingredientes estão disponíveis).
- `1`: erro de domínio (estoque insuficiente, ingrediente inexistente na saída, família de unidade incompatível, prato sem ingredientes suficientes).
- `2`: erro de uso/argumentos/entrada inválida (unidade desconhecida, quantidade `<= 0`, `porcoes < 1`, arquivo de receita ausente ou JSON malformado).

Em qualquer erro (`1` ou `2`), escreva uma mensagem descritiva em `stderr` e **nunca** corrompa nem modifique o arquivo de estoque.

## Subcomandos

### 1. `entrada --item NOME --quantidade QTD --unidade U`
- `QTD` deve ser `> 0`. Se o arquivo de estoque ainda não existir, cria-o automaticamente.
- Soma a quantidade convertida ao saldo do ingrediente e persiste no arquivo JSON.
- Em `--formato json`, imprime em `stdout`:
  `{"item": str, "quantidade": float, "unidade": str}` (saldo atualizado na unidade-base).

### 2. `saida --item NOME --quantidade QTD --unidade U`
- `QTD` deve ser `> 0`.
- Se o ingrediente não existir, tiver família incompatível ou saldo insuficiente, retorna código `1` sem alterar o banco.
- Caso contrário, subtrai a quantidade, persiste no banco e, em `--formato json`, imprime:
  `{"item": str, "quantidade": float, "unidade": str}` (saldo atualizado na unidade-base).

### 3. `relatorio`
- Se o arquivo de estoque não existir, considera o estoque vazio.
- Lista os ingredientes ordenados alfabeticamente por `"item"`.
- Em `--formato json`, imprime em `stdout`:
  `{"itens": [{"item": str, "quantidade": float, "unidade": str}, ...]}`.
- Em `--formato texto`, imprime um resumo legível contendo nome, saldo e unidade de cada item (ou uma indicação de estoque vazio).

### 4. `verificar-prato --receita CAMINHO_JSON [--porcoes N] [--baixar]`
- `--porcoes N`: inteiro `>= 1` (padrão `1`).
- Arquivo de receita JSON:
  ```json
  {
    "prato": "Risoto de Cogumelos",
    "ingredientes": [
      {"item": "arroz", "quantidade": 100, "unidade": "g"},
      {"item": "caldo", "quantidade": 0.25, "unidade": "l"}
    ]
  }
  ```
- Multiplica as quantidades necessárias por `N`. Se o mesmo `"item"` aparecer mais de uma vez em `"ingredientes"`, soma o total necessário (verificando compatibilidade de unidades).
- Verifica se há estoque suficiente para **todos** os ingredientes:
  - `"faltantes"`: lista ordenada por `"item"` contendo apenas os itens em falta:
    `{"item": str, "faltando": float, "unidade": str}` (na unidade-base daquele ingrediente).
  - Se `--baixar` for informado:
    - Se `disponivel` for `True`: dá baixa **atômica** em todos os ingredientes, salva o banco, `"baixado": true`, código de saída `0`.
    - Se `disponivel` for `False`: **não altera o banco** (tudo-ou-nada), `"baixado": false`, código de saída `1`.
  - Se `--baixar` não for informado: não altera o banco, `"baixado": false`, código de saída `0` se `disponivel` ou `1` caso contrário.
- Em `--formato json`, imprime em `stdout` (mesmo quando `disponivel` for `false`):
  ```json
  {
    "prato": "...",
    "porcoes": 2,
    "disponivel": false,
    "baixado": false,
    "faltantes": [{"item": "...", "faltando": 50.0, "unidade": "g"}]
  }
  ```

## Arquivo a entregar
- `estoque_cli.py` na raiz do diretório de trabalho.
