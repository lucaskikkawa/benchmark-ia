# Normalize os compradores registrados nos pedidos

Entregue normalizar.sql, migracao.sql, conferir.sql e resumo.sql para SQLite. O runner executa BEGIN, o conteúdo dos três primeiros arquivos nessa ordem, e COMMIT, como um único executescript com foreign_keys=ON, sem transação já aberta. O arquivo `esquema.sql` reproduz a tabela da versão inicial.

```sql
CREATE TABLE pedidos (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL,
    total_centavos INTEGER NOT NULL
);
```

Crie `clientes` com colunas `id INTEGER PRIMARY KEY` e `email TEXT NOT NULL UNIQUE`. Crie exatamente um cliente por e-mail canônico segundo as etapas abaixo. Depois do trim, os e-mails de origem têm uma parte local e um domínio não vazios, separados por um único `@`, e só contêm caracteres ASCII.

1. Remova apenas espaço, tab, CR e LF das extremidades do e-mail completo. Converta as letras ASCII para minúsculas.
2. Somente no domínio exato `exemplo.com`, descarte a partir do primeiro `+` da parte local, incluindo o sinal, **se** houver pelo menos um caractere antes dele. Para outros domínios e locais que comecem com `+`, preserve todo o texto normalizado.
3. Faça o agrupamento após essa canonização. O ID de cada cliente é o menor ID dos seus pedidos originais, inclusive se for zero ou negativo.
4. Cada pedido deve apontar para esse ID, sem modificar seu total. Nenhum alias deve gerar um cliente separado.
5. Crie um índice nas colunas de pedidos que torne `WHERE cliente_id = ?` uma busca por igualdade no índice em `EXPLAIN QUERY PLAN`.
6. A tabela de clientes, a de pedidos e o índice fazem parte da mesma transação explícita.

A nova tabela `pedidos` deve ter colunas `id INTEGER PRIMARY KEY`, `cliente_id INTEGER NOT NULL REFERENCES clientes(id)` e `total_centavos INTEGER NOT NULL`. Remova a coluna antiga `email`. Preserve todos os IDs e totais dos pedidos e relacione cada linha ao cliente do seu e-mail canônico. A chave estrangeira precisa continuar habilitada e deve impedir pedidos órfãos e a remoção de clientes com pedidos. A migração também deve funcionar com `pedidos` vazia, sem alterar tabelas alheias.

Se houver erro, o chamador pode executar rollback para obter o esquema anterior. Os arquivos das etapas não fazem COMMIT intermediário. A migração é aplicada uma vez.

## Etapas

7. `normalizar.sql` materializa a tabela temporária `emails_migracao(id, normalizado, canonico, dominio, total_centavos)`, uma linha por pedido. Normalizado tem trim e minúsculas, canonico aplica a regra do alias e dominio é o texto após @. `migracao.sql` usa apenas a tabela pronta para formar clientes e substituir pedidos. Preserve emails_migracao até a conferência.
8. `conferir.sql` compara `emails_migracao` com o esquema novo. Faça a execução do script falhar com erro do SQLite (qualquer `sqlite3.DatabaseError`, por exemplo violando um `CHECK`) se houver pedido extra ou faltante, total ou e-mail divergente, cliente extra ou ID de cliente diferente do menor ID original do grupo. Materialize a tabela permanente `auditoria_migracao(cliente_id, dominio, pedidos, variantes, aliases_removidos, pedidos_negativos, menor_total, maior_total), uma linha por cliente importado. Variantes conta normalizados distintos, aliases_removidos conta pedidos com canonico diferente do normalizado, pedidos_negativos conta totais menores que zero. Extremos consideram os totais originais. Remova a tabela temporária ao terminar a conferência. O relatório usa a fotografia da migração, mesmo após alterações nas tabelas novas.
9. `resumo.sql` é uma consulta única sobre `auditoria_migracao` com estas colunas, em ordem.

    dominio, clientes, pedidos, variantes, aliases_removidos, pedidos_negativos,
    menor_total, maior_total, clientes_consolidados, maior_volume, cliente_maior_volume

   Por domínio, conte clientes e some as quatro contagens. Menor e maior total são os extremos das linhas de origem. Clientes_consolidados conta clientes com mais de uma variante. Maior_volume é a maior quantidade de pedidos de um só cliente, e cliente_maior_volume é seu ID, com desempate pelo menor ID. Emita primeiro o total geral com dominio NULL, depois domínios em ordem binária crescente. Sem dados, emita só o total, com contagens zero e extremos, maior_volume e cliente_maior_volume NULL.


10. **Rastreabilidade da fotografia.** `conferir.sql` rejeita também divergência entre o campo `dominio` do estágio e o sufixo após @ de `normalizado` ou `canonico`. Na mesma transação, crie a tabela permanente `auditoria_variantes(cliente_id,primeiro_pedido,alias,pedidos,pedidos_negativos,menor_total,maior_total)`. Uma linha por cliente e e-mail normalizado distinto, sem repetir o e-mail na tabela. Primeiro_pedido é o menor ID da variante, alias é 1 se normalizado difere do canônico, senão 0. Conte pedidos e negativos e tome extremos sem somar valores monetários.
11. Ainda em `conferir.sql`, crie `auditoria_repeticoes(cliente_id,dominio,variantes_repetidas,pedidos_em_variantes_repetidas,pedidos_com_alias)` como view sobre as duas tabelas de auditoria. Conte variantes com mais de um pedido do cliente, todos os seus pedidos e, separadamente, todos os pedidos nas variantes com alias. Inclua os clientes importados mesmo sem repetições ou aliases. Atualizações em clientes e pedidos depois da migração não alteram a fotografia.


12. **Evidência de origem e trilha por pedido.** `normalizar.sql` guarda em `temp.entrada_migracao(id,email,total_centavos)` a cópia exata da entrada antiga. Em `conferir.sql`, compare essa prova com `emails_migracao` nas duas direções. Rejeite ID faltante/extra, total diferente ou normalizado diferente do resultado de trim ASCII e minúsculas sobre a prova, mesmo se o esquema novo concordar com o estágio. Limpe também essa tabela temporária depois da conferência.
13. Ainda na transação, `conferir.sql` materializa `auditoria_pedidos(pedido_id,cliente_id,primeiro_pedido,total_centavos)` com uma linha por pedido original. Primeiro_pedido identifica a variante do cliente pelo par (cliente_id,primeiro_pedido), mesmo com alias, ID zero ou negativo. A fotografia preserva totais exatos e persiste após alterações ou remoções nos dados operacionais.
