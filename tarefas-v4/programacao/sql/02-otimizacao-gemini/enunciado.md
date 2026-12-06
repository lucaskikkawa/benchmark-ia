# 02 - Otimização de Consulta e Índices em Base Hospitalar (SQLite)

O diretório de trabalho contém:
- `esquema.sql`: definição das tabelas (`unidades`, `medicos`, `atendimentos`, `exames`). **Não modifique `esquema.sql`.**
- `indices.sql`: atualmente sem índices customizados.
- `consulta.sql`: uma consulta legada que produz o resultado correto, mas apresenta péssimo desempenho em bases grandes (faz *full table scans* em `atendimentos` e `exames` devido a filtros não indexáveis com `strftime`, ausência de índices compostos e subconsultas correlacionadas sem índice).

## Objetivo
Otimize **`indices.sql`** e **`consulta.sql`** para **SQLite 3.46**, mantendo **100% de equivalência de resultado** (mesmas colunas, nomes, ordem e valores) com a consulta original.

## Requisitos Obrigatórios

1. **`indices.sql`**:
   - Deve conter apenas comandos `CREATE INDEX` válidos sobre as tabelas existentes em `esquema.sql`. As cláusulas `UNIQUE` e `IF NOT EXISTS` são permitidas quando o índice é válido para os dados. Não crie tabelas, views, triggers nem altere dados.
   - Os índices devem permitir que a consulta otimizada evite varreduras completas (`SCAN`) nas tabelas `atendimentos` e `exames`.

2. **`consulta.sql`**:
   - Deve conter uma única consulta `SELECT` que retorne exatamente as mesmas colunas da consulta original:
     `atendimento_id`, `data_atendimento`, `medico_nome`, `unidade_nome`, `custo_atendimento`, `qtd_exames`, `custo_exames`, `custo_total`
   - Semântica preservada:
     - Atendimentos com `a.status = 'concluido'`
     - Médico com `m.especialidade = 'Cardiologia'`
     - `a.data_atendimento` no mês de junho de 2025 (timestamps ISO `'YYYY-MM-DD HH:MM:SS'` de `'2025-06-01 00:00:00'` inclusive até `'2025-07-01 00:00:00'` exclusivo; use predicado indexável/sargable em vez de `strftime`).
     - Inclui atendimentos mesmo que possuam **0 exames** (`qtd_exames = 0`, `custo_exames = 0`).
     - `custo_total = a.custo_centavos + custo_exames`.
     - Ordenado por `a.data_atendimento DESC, a.id DESC` com `LIMIT 50`.

3. **Critérios verificados nos testes ocultos**:
   - **Equivalência exata** de resultados (incluindo datas de fronteira `2025-05-31 23:59:59`, `2025-06-01 00:00:00`, `2025-06-30 23:59:59`, `2025-07-01 00:00:00`, empates de data, 0 exames e banco vazio).
   - **Plano de execução (`EXPLAIN QUERY PLAN`)**: após criar os índices de `indices.sql` e rodar `ANALYZE`, o plano de execução de `consulta.sql` **não pode** conter `SCAN atendimentos` nem `SCAN exames` (ambas devem usar `SEARCH` via índice).
   - **Desempenho**: em uma base sintética com 40.000 atendimentos e cerca de 80.000 exames, a consulta deve retornar seus resultados em menos de 100.000 instruções da máquina virtual do SQLite, após criar os índices e rodar `ANALYZE`. O teste mede esse trabalho com `sqlite3.Connection.set_progress_handler`.

## Arquivos a entregar
- `indices.sql`
- `consulta.sql`
