# Teste o parcelamento de uma compra

O arquivo `parcelas.py` implementa `parcelar(total_centavos, numero, entrada_centavos=0)`. Escreva uma suíte pytest em `test_parcelas.py`. Importe a função de `parcelas` e teste seu comportamento público. Os três argumentos são inteiros.

- O total precisa ser não negativo, o número de parcelas precisa ser pelo menos 1 e a entrada deve estar entre zero e o total, inclusive. Valores fora desses limites levantam `ValueError`.
- O resultado é uma lista com exatamente `numero` valores em centavos e soma igual ao total menos a entrada. Use divisão inteira e distribua a sobra acrescentando 1 centavo às primeiras parcelas, uma vez por parcela. Preserve parcelas de valor zero. Por exemplo, `parcelar(11, 4, 1)` retorna `[3, 3, 2, 2]`.
- A suíte precisa passar na implementação fornecida e falhar quando a função for trocada por versões defeituosas. Cubra totais e entradas nos limites, quantidade de parcelas, distribuição de centavos e chamadas com e sem entrada.

Edite apenas `test_parcelas.py`. A avaliação substitui o módulo de implementação e executa seu arquivo em processos independentes.
