# Tarefa: corrigir o painel de horários do terminal de ônibus

O módulo `horarios.py` (no diretório de trabalho) alimenta o painel que mostra as próximas
partidas de uma linha de ônibus. Os motoristas relatam erros: partidas sumindo do painel perto da
meia-noite, horários repetidos, ordem estranha quando a hora tem um dígito, entre outros.

As **docstrings** de `horarios.py` são a especificação correta; o código tem bugs. **Corrija
`horarios.py`** sem mudar nomes nem assinaturas. Pontos principais da especificação:

- Horários são textos `"H:MM"` ou `"HH:MM"` (hora de 0 a 23, com 1 ou 2 dígitos; minuto com
  exatamente 2 dígitos, de 00 a 59); espaços nas pontas são ignorados; qualquer outra coisa →
  `ValueError`.
- A grade de partidas se repete todo dia: depois da última partida vem a primeira do dia seguinte.
- Horários repetidos na grade contam uma vez só.
- As funções que devolvem horários os devolvem normalizados como `"HH:MM"` (2 dígitos na hora).
- Não modifique as listas recebidas.

Use apenas a biblioteca padrão.
