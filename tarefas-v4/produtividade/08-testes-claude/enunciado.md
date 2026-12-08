# Tarefa: escrever testes para a bilheteria do centro cultural (mini-projeto Python)

O diretório de trabalho contém um pequeno projeto **correto**, em 4 módulos que se chamam em cadeia
(o comportamento de cada função está especificado nas docstrings, que são a especificação):

| módulo | conteúdo |
|---|---|
| `precos.py` | `TIPOS`, `preco_ingresso(preco_base, tipo)` |
| `pedidos.py` | `MAX_INGRESSOS_POR_PEDIDO`, `MAX_MEIAS_POR_PEDIDO`, `MINIMO_AMIGO10`, `TAXA_POR_INGRESSO`, `ler_itens(texto)`, `total_pedido(itens, preco_base, cupom=None)` (usa `preco_ingresso`) |
| `assentos.py` | `primeiro_bloco_livre(fila, n, preferencia="esquerda")`, `ocupar(fila, inicio, n)` |
| `bilheteria.py` | `FILAS`, `vender(mapa, pedidos, preco_base, preferencia="centro")` — lê os itens, calcula o total e escolhe/ocupa assentos para uma sequência de pedidos |

**Não altere esses arquivos.** Escreva uma suíte pytest em `tests/test_*.py` (pode haver vários
arquivos e um `tests/conftest.py`) que verifique a especificação da forma mais completa possível:
cada módulo isoladamente (com entradas fixas, bordas e exceções documentadas) **e** o fluxo
integrado de `vender` (quais pedidos são vendidos, rejeitados ou esgotados, em que fila/assento,
totais, receita, mapa resultante e o que não pode ser modificado). Atenção às regras que interagem
entre módulos: itens em texto normalizados antes do cálculo, limite de meias somado entre itens,
taxa só para pagantes e somada depois do cupom (fora do mínimo do AMIGO10), cupom vazio = sem cupom,
cortesias que não pagam taxa mas ocupam assento, preferência de assento repassada, filas tentadas na
ordem, validação do mapa antes de vender.

Como será avaliado:
- A suíte é executada com `python -m pytest -q tests` a partir do diretório de trabalho (com ele no
  `sys.path`); importe com `from pedidos import ...`, `from bilheteria import vender` etc. Só pytest e
  a biblioteca padrão; sem rede nem arquivos externos; determinística e rápida (poucos segundos).
- Ela **precisa passar** contra o projeto fornecido: testes seus que falharem contra o código correto
  são desconsiderados e contam como um erro (os demais continuam valendo).
- Depois, só os seus testes válidos são executados contra várias versões do projeto, cada uma com
  **um** módulo trocado por uma cópia com um pequeno bug (em qualquer dos 4 módulos, inclusive na
  forma como `bilheteria.py` usa os outros); quanto mais versões com bug forem detectadas (algum
  teste válido falhando), maior a nota.
