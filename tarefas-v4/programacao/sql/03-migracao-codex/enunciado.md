# Normalize os compradores registrados nos pedidos

Complete `migracao.sql` para SQLite. Ele será aplicado por `executescript` em uma conexão com `PRAGMA foreign_keys=ON`, sem transação aberta. O arquivo `esquema.sql` reproduz a tabela da versão inicial.

```sql
CREATE TABLE pedidos (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL,
    total_centavos INTEGER NOT NULL
);
```

Crie `clientes` com colunas `id INTEGER PRIMARY KEY` e `email TEXT NOT NULL UNIQUE`. Para cada e-mail distinto depois de remover espaços ASCII nas extremidades e converter ASCII para minúsculas, crie um cliente. Os e-mails de origem são ASCII e não ficam vazios após normalização. Os IDs dos clientes podem ser quaisquer inteiros gerados pela migração.

A nova tabela `pedidos` deve ter colunas `id INTEGER PRIMARY KEY`, `cliente_id INTEGER NOT NULL REFERENCES clientes(id)` e `total_centavos INTEGER NOT NULL`. Remova a coluna antiga `email`. Preserve todos os IDs e totais dos pedidos e relacione cada linha ao cliente do seu e-mail normalizado. A chave estrangeira precisa continuar habilitada e deve impedir pedidos órfãos e a remoção de clientes com pedidos. A migração também deve funcionar com `pedidos` vazia, sem alterar tabelas alheias.

Coloque todas as mudanças em uma única transação explícita, com commit no fim. Se houver erro, o chamador pode executar rollback para obter o esquema anterior. Não é necessário que uma segunda execução depois de sucesso funcione.
