# Decisões sobre a reposição

A lista de sugestões conserva a ordem de concessão das compras. Isso permite que
o time acompanhe quais registros receberam unidades primeiro. A ordem faz
diferença no processamento da verba, mesmo que o consumidor apresente a lista
em outra ordem.

O cadastro de origem é responsável por entregar SKUs únicos. Nesta
implementação, duplicatas são processadas como ocorrências distintas, em ordem
de entrada quando as demais chaves empatam. O orçamento continua compartilhado.

Campos extras são ignorados. O cálculo usa apenas os campos que definem falta,
capacidade e compra.

Tratamos tipos e valores fora do domínio como erros do chamador. Não oferecemos
um código de exceção uniforme para eles, pois essas entradas não fazem parte do
contrato de dados válidos.
