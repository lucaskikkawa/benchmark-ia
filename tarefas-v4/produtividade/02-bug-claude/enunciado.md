# Tarefa: corrigir o cálculo de multas da biblioteca

O arquivo `multas.py` (no diretório de trabalho) calcula as multas por atraso na devolução de
livros de uma biblioteca, mas os usuários têm reclamado de valores errados. O comportamento
correto está descrito nas **docstrings** e nas constantes do próprio arquivo — elas são a
especificação e estão certas; o código é que tem bugs.

**Corrija os bugs em `multas.py`** sem mudar nomes, assinaturas, constantes ou o formato dos
valores retornados (multas em **centavos**, como `int`). Resumo da regra:

- atraso = dias corridos entre a data prevista e a data de devolução; devolver até a data
  prevista (inclusive) não tem atraso;
- se o atraso for de até `carencia_dias` dias (inclusive), não há multa; acima disso, cobram-se
  **todos** os dias de atraso;
- valor diário conforme o tipo de usuário (`VALOR_DIARIO`); tipo desconhecido → `ValueError`;
- a multa de uma devolução nunca passa de `DIAS_TETO` vezes o valor diário **do tipo do usuário**;
- `resumo_multas` soma as multas por usuário e só inclui usuários com multa maior que zero.

Use apenas a biblioteca padrão.
