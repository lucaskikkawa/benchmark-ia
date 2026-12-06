# Centralize o calendário de coletas

O módulo `coletas.py` tem duas funções que repetem a regra de dias úteis. Extraia o calendário para a classe `CalendarioColetas(dias_semana=(0, 1, 2, 3, 4), feriados=())` e faça as funções atuais delegarem a essa classe.

Os dias são inteiros de 0 (segunda) a 6 (domingo), como em `date.weekday()`. O construtor aceita um iterável finito de dias, inclusive com duplicatas, e um iterável finito de feriados `datetime.date`. Se não houver dias habilitados ou algum inteiro estiver fora de 0 a 6, levante `ValueError`. Mudanças posteriores nas listas fornecidas não devem afetar o calendário criado.

### Métodos da classe
- `disponivel(dia)` retorna se o dia está habilitado e não é feriado.
- `proxima(dia)` retorna a primeira data disponível a partir de `dia`, incluindo o próprio dia.
- `entre(inicio, fim)` retorna uma lista de datas disponíveis em ordem crescente com os dois extremos inclusivos. Se o início for depois do fim, retorne `[]`.

Preserve `proxima_coleta(dia, feriados=())` e `datas_de_coleta(inicio, fim, feriados=())`, com as regras de segunda a sexta e os feriados fornecidos. As funções devem chamar os métodos `proxima` e `entre` de um `CalendarioColetas`, respectivamente. Todas as datas da tarefa são representáveis e as buscas têm resultado representável.
