# Conte movimentações em janelas de tempo

O módulo `movimentos.py` já implementa `contar_janelas(instantes, janelas)`, mas varre toda a lista para cada consulta. Otimize a função para processar listas com pelo menos 100.000 instantes e 100.000 janelas em poucos segundos, preservando o resultado.

`instantes` é uma lista de inteiros (segundos em relação a uma origem), sem ordem garantida e com repetições. `janelas` é uma lista de pares `(inicio, fim)` de inteiros. Cada posição da resposta é a quantidade de instantes dentro da janela correspondente. Ambos os limites são inclusivos. Se `inicio > fim`, a contagem é zero. Cada ocorrência repetida é contada. Preserve a ordem das respostas e não altere as listas recebidas.

A validação inclui um subprocesso com entrada grande. Uma abordagem com ordenação única e consultas em tempo logarítmico atende ao volume. Use apenas a biblioteca padrão.
