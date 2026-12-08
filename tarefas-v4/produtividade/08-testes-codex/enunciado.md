# Escreva uma suíte para a simulação de parcelamento

O mini-projeto correto já traz `credito.py`, `distribuicao.py` e `parcelas.py`. Entregue apenas `test_credito.py`, `test_distribuicao.py` e `test_parcelas.py` na raiz, usando pytest. Teste as duas etapas isoladamente com entradas prontas, além do fluxo pela fachada. Todos os parâmetros numéricos destas funções são inteiros.

1. `credito.financiar(total_centavos, entrada_centavos=0, multiplo=1)` retorna as unidades financiadas `(total-entrada)//multiplo`. Exija total não negativo, entrada entre zero e total inclusive, múltiplo positivo e divisão exata. Violação levanta `ValueError`, inclusive múltiplo inválido com financiado zero.
2. `distribuicao.distribuir(unidades, numero, *, sobra_no_fim=False, carencia=0)` recebe unidades não negativas, número positivo de parcelas e carência entre zero e `numero-1`. Violação levanta `ValueError`.
3. O retorno tem `numero` elementos inteiros, preservando zeros. Os primeiros `carencia` são sempre zero. Divida as unidades igualmente entre as posições restantes por divisão inteira.
4. Acrescente a sobra de uma unidade por posição às primeiras posições pagantes por padrão ou às últimas se `sobra_no_fim=True`. Com divisibilidade exata, ambos os modos são idênticos.
5. `parcelas.parcelar(total_centavos, numero, entrada_centavos=0, *, teto_centavos=None, sobra_no_fim=False, multiplo=1, carencia=0)` calcula unidades, distribui, converte de volta para centavos e devolve a lista. Exemplo: `parcelar(39,5,4,multiplo=5,carencia=1,sobra_no_fim=True)` dá `[0,5,10,10,10]`.
6. Teto negativo levanta `ValueError`. Com teto não nulo, se a maior parcela **em centavos** exceder o teto, levante `ValueError`. O teto não muda a distribuição, igualdade é válida e zero é válido quando financiado zero.
7. A aritmética é exata mesmo acima de `2**53`. Nenhuma chamada altera o resultado de outra.
8. A avaliação roda suas três suítes contra a implementação correta e contra variantes defeituosas. Testes que falharem na correta são desconsiderados nas variantes e contam como um erro. Cada variante pontua se um teste válido expuser seu defeito. A avaliação por etapa usa o arquivo de testes daquela etapa; a avaliação da fachada usa `test_parcelas.py`.
