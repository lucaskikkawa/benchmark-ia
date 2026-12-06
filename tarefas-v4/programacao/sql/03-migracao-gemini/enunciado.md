# 03 - Migração de Esquema de Pedidos de Restaurante (SQLite)

O diretório de trabalho contém o esquema legado desnormalizado em `esquema_v1.sql` e um arquivo de exemplo em `dados_exemplo.sql`. **Não modifique `esquema_v1.sql`.**

Escreva o script de migração **`migracao.sql`** na raiz do diretório de trabalho para normalizar o banco de dados para o esquema v2 preservando integralmente todos os dados existentes (executado via `sqlite3` / `executescript` com `PRAGMA foreign_keys = ON`).

## Esquema Legado (`esquema_v1.sql`)
```sql
CREATE TABLE pedidos_v1 (
    id INTEGER PRIMARY KEY,
    codigo_pedido TEXT NOT NULL,
    cliente_nome TEXT NOT NULL,
    cliente_telefone TEXT,
    prato_nome TEXT NOT NULL,
    categoria TEXT NOT NULL,
    preco_unitario_texto TEXT NOT NULL,
    quantidade INTEGER NOT NULL,
    status TEXT NOT NULL,
    criado_em TEXT NOT NULL
);
```
Características dos dados em `pedidos_v1`:
- Várias linhas podem compartilhar o mesmo `codigo_pedido` (itens diferentes de um mesmo pedido). As linhas do mesmo pedido têm o mesmo cliente, status e data de criação após a normalização.
- `cliente_nome`, `cliente_telefone`, `prato_nome`, `categoria` e `codigo_pedido` podem conter espaços extras nas extremidades (`TRIM`).
- `cliente_telefone` pode ser `NULL` ou string vazia/só espaços (ambos devem ser normalizados para `NULL`).
- `preco_unitario_texto` representa valores não negativos, com até duas casas decimais, separador decimal `.` ou `,`, sem separador de milhares e com prefixo `R$` opcional. Exemplos: `"45.50"`, `"R$ 45,50"`, `"  R$ 120,00  "`, `"30"` e `"R$ 7,5"` viram, respectivamente, `4550`, `4550`, `12000`, `3000` e `750` centavos.
- Preços e totais em centavos cabem em um `INTEGER` do SQLite. Preserve todos os dígitos, inclusive em valores que ultrapassem a precisão de `REAL`.
- `status` pode conter valores legados que devem ser mapeados:
  - `'novo'` → `'aberto'`
  - `'preparando'` → `'em_preparo'`
  - `'finalizado'` → `'entregue'`
  - `'aberto'`, `'em_preparo'`, `'entregue'`, `'cancelado'` permanecem iguais.

## Esquema Destino (v2) a Ser Criado por `migracao.sql`

Execute a migração dentro de uma transação (`BEGIN TRANSACTION; ... COMMIT;`), criando as 4 tabelas abaixo, migrando os dados, removendo `pedidos_v1` (`DROP TABLE pedidos_v1;`) e criando a view `vw_resumo_pedidos`:

1. **`clientes`**:
   - `id INTEGER PRIMARY KEY AUTOINCREMENT`
   - `nome TEXT NOT NULL` (normalizado com `TRIM`)
   - `telefone TEXT` (`NULL` se ausente ou vazio após `TRIM`)
   - Deduplique clientes pela combinação `(nome, COALESCE(telefone, ''))` e crie um índice único que garanta essa unicidade mesmo quando `telefone IS NULL` (`CREATE UNIQUE INDEX ... ON clientes(nome, COALESCE(telefone, ''))`).

2. **`itens_cardapio`**:
   - `id INTEGER PRIMARY KEY AUTOINCREMENT`
   - `nome TEXT NOT NULL UNIQUE` (normalizado com `TRIM`)
   - `categoria TEXT NOT NULL` (normalizada com `TRIM`)
   - `preco_atual_centavos INTEGER NOT NULL CHECK (preco_atual_centavos >= 0)`
   - Se um mesmo prato aparecer em vários pedidos históricos com preços diferentes, `itens_cardapio` deve armazenar a `categoria` e o `preco_atual_centavos` da ocorrência mais recente (maior `pedidos_v1.id`).

3. **`pedidos`**:
   - `id INTEGER PRIMARY KEY AUTOINCREMENT`
   - `codigo TEXT NOT NULL UNIQUE` (`TRIM(codigo_pedido)`)
   - `cliente_id INTEGER NOT NULL REFERENCES clientes(id)`
   - `status TEXT NOT NULL CHECK (status IN ('aberto', 'em_preparo', 'entregue', 'cancelado'))`
   - `criado_em TEXT NOT NULL`
   - `total_centavos INTEGER NOT NULL CHECK (total_centavos >= 0)` — soma exata de `quantidade * preco_unitario_centavos` de todos os itens do pedido.

4. **`itens_pedido`**:
   - `id INTEGER PRIMARY KEY` — **preserve o `pedidos_v1.id` original** de cada linha!
   - `pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE`
   - `item_cardapio_id INTEGER NOT NULL REFERENCES itens_cardapio(id)`
   - `quantidade INTEGER NOT NULL CHECK (quantidade > 0)`
   - `preco_unitario_centavos INTEGER NOT NULL CHECK (preco_unitario_centavos >= 0)` — preço histórico exato daquela linha de `pedidos_v1`.

5. **Remoção do legado**:
   - Remova a tabela `pedidos_v1` ao final da migração (`DROP TABLE pedidos_v1;`).

6. **View `vw_resumo_pedidos`**:
   - Deve expor as colunas (nesta ordem e nomes):
     `codigo_pedido`, `cliente_nome`, `status`, `criado_em`, `qtd_itens` (soma de `quantidade` dos itens do pedido), `total_centavos`.

## Arquivo a entregar
- `migracao.sql` na raiz do diretório de trabalho.
