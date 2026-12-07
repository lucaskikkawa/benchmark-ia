# 05 - Mini-Projeto CLI de Gestão de Estoque de Cozinha

Implemente repositorio.py, estoque.py, relatorio.py e estoque_cli.py na raiz. Use apenas a biblioteca padrão do Python 3.13.

### 1. `repositorio.py` — Normalização, persistência JSON atômica e leitura CSV
- ErroUso(Exception) para entrada ou contrato inválidos. ErroDominio(Exception) para regras de negócio. normalizar_nome(nome) aplica NFC, trim, colapso de espaços e casefold. normalizar_lote_id(lote_id) preserva None e aplica NFC+trim nos demais. Ambos rejeitam não string ou vazio. validar_data(valor) exige YYYY-MM-DD gregoriano após trim e retorna date.
- converter_quantidade(qtd_raw,unidade,*,permitir_zero=False) retorna (Decimal,unidade-base). g/kg → g (g×1, kg×1000), ml/l → ml (ml×1, l×1000), un → un inteira. Rejeite bool, não finitos, unidade desconhecida e quantidade <=0, ou <0 se permitir_zero.
- Estado: {itens: {nome_canônico: {quantidade: Decimal, unidade: "g"|"ml"|"un", minimo: Decimal, validade: date|None}}, lotes_importados: set[str]}. carregar_estado(caminho) devolve estado vazio se ausente, senão valida JSON UTF-8 e tipos. salvar_estado(caminho,estado) grava temporário no mesmo diretório e usa replace, ordenando chaves de itens e lotes, com Decimal como string exata e validade ISO ou None.
- carregar_csv(caminho) exige CSV UTF-8 RFC 4180 com BOM opcional, colunas operacao, item, quantidade, unidade e validade opcional. Valide todas as linhas: arquivo e conteúdo presentes, largura correta, operação entrada/saida/definir-minimo, validade só em entrada e campos válidos. Retorne dicts com operacao, item canônico, quantidade Decimal, unidade-base e validade date|None.

### 2. `estoque.py` — Regras de domínio em memória (sem I/O nem arredondamento)
- **Contrato de junção obrigatório**: toda função exige dados já normalizados e tipados: `item` `str` já normalizado (`item == normalizar_nome(item)`), `unidade` em `{"g", "ml", "un"}`, quantidade `Decimal` finito (`> 0`, ou `>= 0` para mínimo; inteiro se `"un"`), `validade` `datetime.date | None` (não `datetime`) e `lote_id` já normalizado. Violações levantam `ErroUso` sem alterar `estado`.
- `aplicar_entrada(estado, item, quantidade, unidade, validade=None) -> dict`: cria item (com `minimo=Decimal("0")`) ou soma ao saldo exato. Família incompatível → `ErroDominio`. Se `validade` informada, mantém `min(atual, nova)` (ou registra se era `None`); se `None`, preserva a existente. Retorna `{"item": item, "quantidade": Decimal, "unidade": unidade}`.
- `aplicar_saida(estado, item, quantidade, unidade) -> dict`: item ausente, família incompatível ou saldo insuficiente → `ErroDominio` (sem mutar `estado`). Subtrai e retorna `{"item": item, "quantidade": Decimal, "unidade": unidade}`.
- `aplicar_definir_minimo(estado, item, minimo, unidade) -> dict`: `minimo >= 0` (`0` desativa alerta). Item ausente ou família incompatível → `ErroDominio`. Atualiza mínimo e retorna `{"item": item, "minimo": Decimal, "unidade": unidade}`.
- `aplicar_lote(estado, operacoes, lote_id=None) -> tuple[dict, dict]`:
  - **Precedência**: valida `lote_id` e o contrato de junção de **todas** as operações (`ErroUso`) **antes** de verificar idempotência ou regras de domínio.
  - **Idempotência**: se `lote_id` já estiver em `estado["lotes_importados"]`, retorna `(estado, {"lote_id": lote_id, "processadas": 0, "ja_importado": True})` sem alterar `estado`.
  - **Atomicidade**: aplica todas as operações em uma cópia do estado; qualquer `ErroDominio` aborta sem mutar `estado` original e sem registrar `lote_id`. Em sucesso, adiciona `lote_id` (se informado) e retorna `(novo_estado, {"lote_id": lote_id, "processadas": len(operacoes), "ja_importado": False})`.

### 3. `relatorio.py` — Alertas, filtros, ordenação multi-chave, agregação e formatação
- `arredondar_exibicao(valor: Decimal) -> float`: arredonda para 4 casas decimais com `ROUND_HALF_UP` e converte para `float`.
- `gerar_relatorio(estado, *, apenas_abaixo_minimo=False, data_ref=None, apenas_vencendo_em=None) -> dict`:
  - `apenas_vencendo_em`: inteiro `>= 0` (não `bool`) e exige `data_ref` (senão `ErroUso`). `data_ref` inválido → `ErroUso`.
  - Cada item tem `item`, `quantidade` (`float`), `unidade`, `minimo` (`float`), `abaixo_minimo` (`minimo > 0 and quantidade < minimo` em `Decimal` exato) e `validade` (`"YYYY-MM-DD" | None`).
  - Se `data_ref` informado, inclui `dias_para_vencer` (`(validade - data_ref).days` ou `None`) e `vencido` (`True` somente se `validade < data_ref`; se `validade == data_ref`, `dias_para_vencer=0` e `vencido=False`).
  - **Filtros**: `apenas_abaixo_minimo` filtra `abaixo_minimo == True`; `apenas_vencendo_em=N` filtra itens com validade definida e `dias_para_vencer <= N` (inclui vencidos). Ambos juntos aplicam interseção.
  - **Ordenação determinística** (déficit `max(0, minimo - quantidade)` em `Decimal` exato):
    1. Se `apenas_abaixo_minimo`: maior déficit (desc), se `data_ref` informado menor `dias_para_vencer` (asc, `None` por último), `item` (asc).
    2. Senão se `apenas_vencendo_em is not None`: menor `dias_para_vencer` (asc), maior déficit (desc), `item` (asc).
    3. Sem filtros: `item` (asc).
  - Retorna `{"itens": [...], "resumo": {"total_itens": int, "abaixo_minimo": int, "vencidos": int}}` com totais calculados sobre a lista `"itens"` resultante (`vencidos` é `0` sem `data_ref`).
- `formatar_resultado(comando: str, dados: dict, formato: str) -> str`: converte `Decimal` via `arredondar_exibicao`. Para `"json"`, serializa JSON UTF-8; para `"texto"`, formata saída legível contendo nome, saldo/mínimo e unidade (ou `"Estoque vazio."` em relatório vazio). Formato/comando desconhecido → `ErroUso`.

### 4. `estoque_cli.py` — Interface CLI e conversão de erros
```bash
python estoque_cli.py [--db CAMINHO] [--formato texto|json] <subcomando> [opções]
```
- `resolver_caminho_db(db_arg: str | None) -> Path`: precedência `--db` > variável de ambiente `ESTOQUE_DB` (se não vazia) > `estoque.json` no diretório atual.
- `build_parser() -> argparse.ArgumentParser` e `main(argv: list[str] | None = None) -> int`.
- Subcomandos:
  1. `entrada --item NOME --quantidade QTD --unidade U [--validade YYYY-MM-DD]`
  2. `saida --item NOME --quantidade QTD --unidade U`
  3. `definir-minimo --item NOME --quantidade QTD --unidade U`
  4. `relatorio [--apenas-abaixo-minimo] [--data-ref YYYY-MM-DD] [--apenas-vencendo-em N]`
  5. `importar-csv --arquivo CAMINHO_CSV [--lote-id ID]` (grava o banco **uma única vez** por lote; não grava se `ja_importado` for `True`; desempenho linear para milhares de linhas).
- **Códigos de saída e integridade**: `0` sucesso; `1` `ErroDominio`; `2` `ErroUso` ou erro de sintaxe CLI. Em qualquer erro (`1` ou `2`), escreve mensagem em `stderr` e **nunca** cria, altera ou corrompe o arquivo de estoque. Precedência estrita: todos os erros de uso (`2`) são detectados antes de qualquer erro de domínio (`1`).
