# Resuma lançamentos de uma carteira

Implemente `resumir(csv_texto: str) -> list[dict]` em `carteira.py`. A string é um CSV delimitado por vírgulas, com cabeçalho `id,data,categoria,tipo,centavos`. Leia aspas e vírgulas internas como no CSV padrão. Remova espaços nas extremidades de todos os campos de dados.

Ignore linhas com id ou categoria vazios, data que não represente um dia válido em `AAAA-MM-DD`, tipo diferente de `credito` e `debito`, ou centavos que não sejam uma sequência de algarismos ASCII com valor maior que zero. Uma linha com campos faltando ou excedentes também é inválida. Para cada id, use a primeira linha **válida** em ordem de entrada.

Some créditos e débitos separadamente por mês e categoria, preservando maiúsculas da categoria. Retorne um dicionário para cada grupo com chaves `mes` (string `AAAA-MM`), `categoria` (string), `credito`, `debito` e `saldo` (inteiros em centavos, com saldo igual a crédito menos débito). Ordene a lista por mês e depois categoria em ordem lexicográfica. Um CSV sem lançamentos válidos retorna `[]`.
