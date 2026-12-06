# Adicione um cupom ao carrinho

A classe `Carrinho` em `carrinho.py` permite adicionar, substituir e remover itens. Acrescente um cupom percentual por instância. Preserve os métodos existentes. `adicionar(sku, preco_centavos, quantidade=1)` substitui os valores de um SKU já cadastrado. Preços e quantidades são inteiros não negativos. `remover(sku)` ignora SKU ausente e `subtotal()` continua calculando o valor sem desconto.

- `aplicar_cupom(percentual, minimo_centavos=0)` guarda um cupom, substituindo o anterior. O percentual inteiro deve estar entre 1 e 100 e o mínimo inteiro deve ser não negativo. Se algum inteiro estiver fora desses limites, levante `ValueError` e preserve o cupom anterior.
- `limpar_cupom()` remove o cupom, inclusive quando nenhum está aplicado.
- `total()` devolve o subtotal quando não há cupom ou o subtotal é menor que o mínimo. Caso contrário, desconte `subtotal * percentual // 100`, arredondando o **desconto** para baixo. Calcule a elegibilidade com o subtotal atual toda vez, inclusive após alterações no carrinho. Aplicar um cupom antes de alcançar o mínimo é permitido.
