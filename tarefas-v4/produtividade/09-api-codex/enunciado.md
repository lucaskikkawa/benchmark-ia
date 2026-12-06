# Consulte o estoque por uma API WSGI

Implemente `criar_app(estoque)` em `catalogo.py`. A função recebe um dicionário de SKU para saldo inteiro não negativo e devolve uma aplicação WSGI padrão, chamável como `app(environ, start_response)`. Use `REQUEST_METHOD`, `PATH_INFO` e `QUERY_STRING` da requisição. Os SKUs contêm somente letras ASCII, dígitos, hífen ou sublinhado. A API é somente leitura e não altera o estoque.

- `GET /estoque` retorna 200 com uma lista de objetos `{"sku": SKU, "saldo": saldo}` em ordem lexicográfica de SKU. O parâmetro opcional `minimo` filtra saldos menores que ele. Deve aparecer uma só vez e conter dígitos ASCII, inclusive zero. Minimo vazio, negativo, malformado ou repetido retorna 400 com `{"erro":"minimo invalido"}`. Ignore outros parâmetros e interprete a query string com decodificação de URL.
- `GET /estoque/<sku>` retorna 200 com um objeto no mesmo formato, inclusive para um SKU de saldo zero. SKU desconhecido retorna 404 com `{"erro":"nao encontrado"}`. Ignore a query nesse caminho.
- Outros caminhos retornam o mesmo 404. Considere como caminho de item apenas um único segmento não vazio após `/estoque/`. Nos caminhos de coleção e item, qualquer método diferente de GET retorna 405 com `{"erro":"metodo nao permitido"}` e cabeçalho `Allow: GET`, mesmo se o SKU não existir.

Forneça um status WSGI (código e frase), cabeçalho `Content-Type: application/json` (charset UTF-8 opcional) e corpo JSON em bytes UTF-8. Não abra um servidor no módulo.
