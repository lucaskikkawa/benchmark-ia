# Corrija a janela de coleta que atravessa a meia-noite

Corrija `Solucao.AgendaColeta.EstaAberta(DateTime momento, IReadOnlyCollection<DayOfWeek> dias, TimeOnly abertura, TimeOnly fechamento)` em `AgendaColeta.cs`. Ela verifica a janela diária de coleta a partir do dia da semana e horário contidos em `momento`, sem conversão de fuso.

Se `abertura < fechamento`, a coleta aceita horários de `abertura` inclusive até `fechamento` exclusive em cada dia habilitado. Se `abertura > fechamento`, a janela começa no dia habilitado e fecha no dia seguinte. Por exemplo, com apenas sexta habilitada e intervalo 22h–02h, sexta às 22h e sábado às 01h são aceitos. Sexta às 01h e sábado às 02h ficam fora. Use a semana cíclica, inclusive de sábado para domingo. Se os horários forem iguais, a janela é vazia. Sem dias habilitados, sempre retorne `false`.

Preserve a assinatura. `dias` pode ter qualquer ordem ou duplicatas. Aceite qualquer `DateTime` representável, usando seu dia da semana inclusive no início do calendário.
