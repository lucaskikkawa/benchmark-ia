# Acelere a consulta de entregas por centro

O arquivo `buscar.sql` lista entregas em SQLite. Preserve sua saída e acelere a consulta para tabelas com muitos envios. Entregue `indices.sql`, `janela.sql`, `buscar.sql` e `resumo.sql`. O runner aplica `indices.sql` antes de consultar. A tabela abaixo é a única existente.

```sql
CREATE TABLE envios (
    id INTEGER PRIMARY KEY,
    centro TEXT NOT NULL,
    situacao TEXT NOT NULL,
    ocorrido_em TEXT NOT NULL,
    peso_g INTEGER NOT NULL
);
```

`ocorrido_em` é um horário válido no formato fixo `AAAA-MM-DDTHH:MM:SS`, sem fuso, e centros armazenados e consultados usam ASCII. O chamador fornece `:centro`, `:inicio`, `:fim` e `:limite`. As datas são `AAAA-MM-DD` válidas, os limites do intervalo são inclusivos por dia e um intervalo invertido retorna vazio. Compare o centro sem distinção de caixa e filtre pela situação indicada abaixo. Retorne `id, ocorrido_em, peso_g` em ordem decrescente de horário e depois de id. `:limite` é inteiro não negativo.

Em `EXPLAIN QUERY PLAN` no esquema dado, a busca deve usar índice com igualdade para o centro e com limite inferior e superior de `ocorrido_em`, sem tabela temporária para ordenar. Não altere as linhas ou colunas de `envios`.

O chamador também vincula os parâmetros dos filtros e da direção do cursor. Use `NULL` para desativar uma opção.

1. `:situacao` é `entregue`, `devolvido` ou `NULL` (equivale a `entregue`). Compare o valor escolhido literalmente, com distinção de caixa.
2. `:peso_minimo` é `NULL` ou um inteiro não negativo. Quando presente, inclua apenas peso maior ou igual.
3. `:cursor_hora` tem o mesmo formato de `ocorrido_em`; `:cursor_id` é inteiro. Se algum dos dois for `NULL`, ignore o cursor inteiro.
4. No sentido padrão, com os dois campos presentes, retenha apenas linhas anteriores ao cursor, mais linhas no mesmo horário com id estritamente menor. O cursor pode estar fora do intervalo e não precisa apontar para uma linha existente.
5. O intervalo de dias continua sendo aplicado e o limite conta apenas linhas que passaram por todos os filtros. O cursor não pode ampliar o intervalo.
6. O plano também deve satisfazer os requisitos de índice sem ordenação temporária com os filtros ativos. `indices.sql` pode ser executado repetidamente sem falhar.

## Etapas da busca e do relatório

7. O runner executa `janela.sql` com todos os parâmetros indicados, sem tabela, e vincula sua linha de saída em `buscar.sql` ou `resumo.sql` pelo nome. A saída tem as colunas centro, situacao, hora_inicio, hora_fim, peso_minimo, limite, cursor_hora, cursor_id. Preserve centro, peso e limite, aplique o padrão de situação e converta as datas em `hora_inicio = '<inicio>T00:00:00'` e `hora_fim = '<fim>T23:59:59'`. Se o cursor estiver ativo no sentido padrão, hora_fim é o menor entre o fim do dia e a hora do cursor. Com cursor incompleto, ambos os campos saem NULL.
8. `buscar.sql` e `resumo.sql` recebem esses vínculos preparados. Ambos aplicam o corte exclusivo por (hora,id), além de hora_inicio, hora_fim, peso, situação e centro. Somente `buscar.sql` aplica limite e precisa satisfazer as restrições do plano de execução. Toda soma de pesos dos envios cabe em inteiro SQLite.
9. `resumo.sql` lista um total nivel "periodo" e, para cada dia com envios elegíveis, uma linha "dia" e linhas "turno" para turnos ocupados. Turno é 0, 1, 2 ou 3, em blocos fixos de seis horas desde 00:00. Quando não há envios, retorne zero linhas. A ordem é total primeiro, dia crescente, linha de dia antes dos turnos em ordem crescente. Colunas em ordem:

    nivel, dia, turno, envios, peso_total, peso_minimo, peso_maximo,
    primeiro_horario, primeiro_id, ultimo_horario, ultimo_id,
    dias_ativos, turnos_ativos, diferenca_envios, diferenca_peso

   Cada grupo traz contagem, soma, menor e maior peso e extremos pelo par (ocorrido_em,id). Dia e turno ficam NULL quando não se aplicam. dias_ativos existe no total e na linha opcional de excluídos, turnos_ativos só nas linhas de dia. Nas linhas de dia, as diferenças são o valor atual menos o do dia anterior, somente quando o dia calendário imediatamente anterior tem dados elegíveis. Os outros casos devolvem diferenças NULL.


10. **Direção do cursor e faixa de peso.** O chamador vincula ainda `:cursor_sentido` ("anteriores", "posteriores" ou NULL, padrão "anteriores") e `:peso_maximo` (inteiro não negativo ou NULL). Acrescente `cursor_sentido,peso_maximo` como últimas colunas de janela.sql. Com cursor completo e sentido "posteriores", aperte somente o limite inferior para o maior entre hora_inicio e cursor_hora. Buscar e resumo aceitam então apenas pares (hora,id) estritamente maiores que o cursor. Cursor incompleto continua ignorado. Ordem decrescente, faixa original e requisitos de índice não mudam. Peso máximo é inclusivo em ambas as consultas; se menor que o mínimo, não há elegíveis.


11. **Recorte conciliável entre páginas.** Vincule também `:ate_id` (inteiro SQLite ou NULL) e `:auditar_excluidos` (0, 1 ou NULL, padrão 0). `janela.sql` acrescenta, em ordem, inicio_base e fim_base (limites do dia antes do ajuste do cursor), ate_id e auditar_excluidos normalizado. Busca e resumo limitam `id <= ate_id` se fornecido, independentemente da hora e do sentido. Preserve o plano indexado.
12. Com auditar_excluidos=1, `resumo.sql` também agrega as linhas do intervalo base que passam nos filtros de centro, situação, peso e ate_id, mas são excluídas somente pelo cursor, inclusive o par igual. Quando houver excluídos, emita uma linha nivel "excluidos_cursor" com contagem, pesos, extremos e dias_ativos do subconjunto; outros campos não aplicáveis são NULL. Ordene logo após "periodo" se houver, antes dos dias e turnos. Com opção zero ou cursor incompleto, omita a linha extra. A busca continua paginando apenas as linhas elegíveis.
