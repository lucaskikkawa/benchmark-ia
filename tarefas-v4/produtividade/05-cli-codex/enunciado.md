# Consulte o estoque abaixo do mínimo

Crie `reposicao.py`, executado como `python reposicao.py estoque.csv [--limite N]`. O arquivo usa UTF-8 e CSV com cabeçalho `sku,saldo,minimo`, SKUs únicos não vazios e saldo e mínimo inteiros não negativos. SKU vazio ou repetido torna o CSV inválido. Respeite campos entre aspas. Um arquivo sem linhas de dados é permitido.

Liste apenas SKUs cujo saldo esteja **abaixo** do mínimo. A falta é `minimo - saldo`. Imprima em stdout uma linha `SKU,FALTA` por item, em ordem de maior falta primeiro e, para empates, SKU em ordem lexicográfica. Sem itens, stdout fica vazio. Não imprima cabeçalho. `--limite N` limita a saída aos primeiros N itens. Aceite inteiros não negativos, incluindo zero.

Em caso de argumento inválido, arquivo ilegível ou CSV com cabeçalho, largura de linha ou valor inválido, termine com código 2, alguma indicação em stderr e stdout vazio. Em sucesso, termine com código 0. Não é necessário aceitar SKUs que contenham espaço externo, vírgula, aspas ou quebra de linha no valor decodificado.
