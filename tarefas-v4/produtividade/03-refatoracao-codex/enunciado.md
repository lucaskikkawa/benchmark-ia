# Separe cálculo e apresentação do frete

O arquivo `frete.py` mistura a tarifa com a formatação de um recibo. Separe as responsabilidades para que a equipe consiga simular tarifas sem gerar texto. Mantenha a função pública existente `recibo(peso_g, expresso=False, cupom_centavos=0)`.

Crie `calcular_frete(peso_g, expresso=False, cupom_centavos=0) -> int`. A tarifa começa em 750 centavos. Cada bloco de 500 g **acima** dos primeiros 1.000 g custa 225 centavos, inclusive blocos incompletos. O modo expresso soma 480 centavos. O cupom é abatido por último e o preço nunca fica abaixo de zero. Peso é um inteiro positivo e cupom é um inteiro não negativo. Levante `ValueError` para pesos e cupons inteiros fora desses limites. Considere `expresso` booleano.

Crie `formatar_frete(centavos) -> str` para valores inteiros não negativos. Use `Frete: R$ 12,30` como modelo, sempre com duas casas e sem separador de milhares. `recibo` deve delegar o cálculo e a formatação às duas funções, nessa ordem, retornando o texto.
