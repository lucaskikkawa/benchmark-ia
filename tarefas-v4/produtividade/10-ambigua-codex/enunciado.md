# Sugira reposições para a próxima remessa

O time quer uma lista de compras a partir dos saldos do estoque. Crie `reposicao.py` com a função `sugerir(itens, teto_por_item=None)`.

Cada elemento de `itens` é um dicionário com `sku` (string única), `saldo` e `minimo` (inteiros não negativos). Quando houver teto, ele é um inteiro não negativo e limita a reposição **de cada SKU** separadamente. Para cada saldo abaixo do mínimo, a sugestão base é a diferença; aplique o teto quando fornecido. Descarte quantidades finais iguais a zero. Retorne uma lista de dicionários `{"sku": sku, "quantidade": quantidade}`. Não modifique a entrada. Uma lista de entrada vazia produz uma lista vazia.

Ainda não houve acordo sobre a ordem das sugestões, sobre quais dados inválidos devem ser rejeitados ou sobre tratamento de SKUs duplicados. Escolha um comportamento determinístico para a ordem e registre suas decisões sobre esses pontos em `SUPOSICOES.md`. A avaliação automática confere o núcleo acima em entradas válidas e a presença do documento.
