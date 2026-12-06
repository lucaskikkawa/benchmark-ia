# Corrija o rateio de descontos

A função `ratear_desconto(valores, desconto)` em `pedidos.py` distribui um desconto em centavos proporcionalmente aos valores das linhas do pedido. Hoje a soma pode divergir do desconto e valores grandes podem perder precisão. Corrija a função preservando sua interface.

`valores` é uma lista de inteiros não negativos. `desconto` é um inteiro não negativo. Retorne uma lista de inteiros com a mesma ordem e comprimento de `valores`, sem alterar a entrada. O desconto efetivo é o menor entre o desconto pedido e a soma dos valores. Em pedido vazio retorne `[]`, e se a soma for zero retorne um zero por linha.

Calcule a cota de cada linha como `desconto_efetivo * valor / soma`. Comece com a parte inteira de cada cota. Entregue os centavos restantes, um por linha, às maiores sobras fracionárias. Em empate de sobra, priorize o menor índice de entrada. A soma do rateio deve ser exata mesmo para inteiros maiores que `2**53`. Por exemplo, o desconto de 4 sobre os valores `[5, 4, 1]` resulta em `[2, 2, 0]`.
