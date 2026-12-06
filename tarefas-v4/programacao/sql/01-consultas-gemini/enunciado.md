# 01 - Consultas Analíticas de Desempenho Acadêmico (SQLite)

O diretório de trabalho contém o esquema do banco em `esquema.sql` e um conjunto de dados de exemplo em `dados_exemplo.sql` (para testes locais com `sqlite3`). **Não modifique `esquema.sql`.**

Crie **4 arquivos SQL** na raiz do diretório de trabalho, cada um contendo **uma única consulta `SELECT`** válida para **SQLite 3.46**:
- `q1_desempenho_cursos.sql`
- `q2_top_alunos_curso.sql`
- `q3_evolucao_semestral.sql`
- `q4_evasao_coorte.sql`

## Esquema (`esquema.sql`)
- `cursos(id, nome, area)`
- `alunos(id, nome, curso_id, ano_ingresso, status)` — `status` ∈ `('ativo', 'concluido', 'evadido', 'transferido')`
- `disciplinas(id, codigo, nome, creditos)`
- `matriculas(id, aluno_id, disciplina_id, semestre, nota, frequencia, status)` — `semestre` no formato `'YYYY.S'` (ex.: `'2025.1'`, `'2025.2'`), `status` ∈ `('aprovado', 'reprovado', 'trancado')`; `nota` pode ser `NULL` em matrículas trancadas.

## Especificação das Consultas

Considere como **matrícula finalizada** toda linha de `matriculas` com `status IN ('aprovado', 'reprovado') AND nota IS NOT NULL`. A média ponderada por créditos é `SUM(nota * creditos) * 1.0 / SUM(creditos)`.

### 1. `q1_desempenho_cursos.sql`
Retorne um resumo para **todos os cursos** cadastrados (inclusive cursos sem alunos ou sem matrículas):
- Colunas (nesta ordem e nomes):
  - `curso_id`
  - `curso_nome`
  - `total_alunos_ativos`: quantidade distinta de alunos do curso com `alunos.status = 'ativo'` (deve ser `0` se não houver). Atenção para não multiplicar contagens ao fazer JOIN com `matriculas`.
  - `media_notas`: média ponderada por `creditos` das matrículas finalizadas dos alunos do curso, arredondada com `ROUND(..., 2)` (ou `NULL` se não houver matrículas finalizadas).
  - `taxa_aprovacao_pct`: percentual de matrículas com `status = 'aprovado'` sobre o total de matrículas finalizadas do curso (`ROUND(100.0 * aprovadas / finalizadas, 2)`), ou `0.0` se não houver matrículas finalizadas.
- Ordenação: `curso_id ASC`.

### 2. `q2_top_alunos_curso.sql`
Ranqueie os alunos dentro de cada curso pelo seu CR (média ponderada por créditos sobre matrículas finalizadas, arredondada com `ROUND(..., 2)`):
- Inclua apenas alunos com **pelo menos 2 matrículas finalizadas**.
- Calcule `posicao` usando `DENSE_RANK() OVER (PARTITION BY curso_id ORDER BY cr DESC)` (empates no CR arredondado recebem a mesma posição).
- Retorne apenas alunos com `posicao <= 3`.
- Colunas: `curso_id`, `curso_nome`, `aluno_id`, `aluno_nome`, `cr`, `posicao`.
- Ordenação: `curso_id ASC, posicao ASC, aluno_id ASC`.

### 3. `q3_evolucao_semestral.sql`
Analise a evolução semestral de cada aluno considerando apenas semestres em que o aluno teve ao menos 1 matrícula finalizada:
- Para cada par `(aluno_id, semestre)`, calcule `media_semestre = ROUND(SUM(nota * creditos) * 1.0 / SUM(creditos), 2)`.
- Usando window functions ordenadas por `semestre ASC` por aluno, calcule:
  - `media_anterior`: `media_semestre` do semestre anterior do mesmo aluno (`NULL` no primeiro semestre).
  - `variacao`: `ROUND(media_semestre - media_anterior, 2)` (`NULL` no primeiro semestre).
  - `media_acumulada`: média aritmética simples acumulada dos valores de `media_semestre` do aluno desde seu primeiro semestre até o semestre atual, arredondada com `ROUND(..., 2)`.
- Colunas: `aluno_id`, `aluno_nome`, `semestre`, `media_semestre`, `media_anterior`, `variacao`, `media_acumulada`.
- Ordenação: `aluno_id ASC, semestre ASC`.

### 4. `q4_evasao_coorte.sql`
Calcule a taxa de evasão por coorte `(curso_id, ano_ingresso)`:
- **Exclua** alunos com `alunos.status = 'transferido'` do numerador e do denominador.
- Inclua apenas coortes com pelo menos 1 aluno não transferido.
- Colunas:
  - `curso_id`
  - `curso_nome`
  - `ano_ingresso`
  - `total_coorte`: total de alunos não transferidos na coorte.
  - `evadidos`: total de alunos com `status = 'evadido'` na coorte.
  - `taxa_evasao_pct`: `ROUND(100.0 * evadidos / total_coorte, 2)`.
- Ordenação: `taxa_evasao_pct DESC, curso_id ASC, ano_ingresso ASC`.

## Arquivos a entregar
- `q1_desempenho_cursos.sql`
- `q2_top_alunos_curso.sql`
- `q3_evolucao_semestral.sql`
- `q4_evasao_coorte.sql`
