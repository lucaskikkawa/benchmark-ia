# Registre pedidos em uma API HTTP

Implemente e exporte `criarServidor()` em `pedidos.ts`. Use somente `node:http` e módulos nativos. Retorne um `http.Server` ainda sem escutar. Cada servidor mantém seus próprios pedidos em memória. A avaliação chama `listen(0, '127.0.0.1')`.

- `POST /pedidos` recebe um objeto JSON com `id`, `sku` e `quantidade`. ID deve ser uma string não vazia com somente letras ASCII, números, hífen ou sublinhado. SKU deve ser uma string com pelo menos um caractere não branco. Quantidade precisa ser um inteiro positivo representável como inteiro seguro em JavaScript. Ignore campos adicionais e preserve o valor do SKU recebido. Leia o corpo completo, mesmo quando chegar em partes. Corpo ausente, JSON malformado ou dados inválidos retornam 400 com `{"erro":"pedido invalido"}`. ID válido já existente retorna 409 com `{"erro":"id duplicado"}`, sem substituir o pedido. A criação retorna 201 e o objeto com os três campos.
- `GET /pedidos/<id>` retorna 200 e esse mesmo objeto quando o ID existe. ID ausente no registro retorna 404 com `{"erro":"nao encontrado"}`.
- Outro método em `/pedidos` ou em `/pedidos/<id>` com ID sintaticamente válido retorna 405 com `{"erro":"metodo nao permitido"}` e `Allow: POST` ou `Allow: GET`, respectivamente. Outros caminhos retornam o JSON de 404. Ignore query strings e use o ID ASCII literal do caminho.

Todas as respostas devem ter corpo JSON UTF-8 e `Content-Type: application/json` (charset opcional). O módulo não deve abrir uma porta até que o chamador peça.
