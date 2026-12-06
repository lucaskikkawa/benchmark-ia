# 09 - Coletor Resiliente, Paginado e com Cache ETag para API de Sensores

O arquivo `servidor_sensores.py` já está presente no diretório de trabalho e fornece o servidor HTTP simulado em processo (`ServidorSensores`, `RespostaHttp` e `ErroConexao`). **Não modifique `servidor_sensores.py`.**

Implemente `ErroApi` e `ColetorSensores` no arquivo `coletor_sensores.py` na raiz do diretório de trabalho.

## Especificação de `coletor_sensores.py`

### 1. Exceção `ErroApi(Exception)`
- Herda de `Exception`.
- Assinatura do construtor: `def __init__(self, mensagem: str, status_code: int | None = None) -> None`.
- Expõe o atributo `self.status_code`.

### 2. Classe `ColetorSensores`

#### Construtor
```python
class ColetorSensores:
    def __init__(
        self,
        servidor: ServidorSensores,
        token: str,
        *,
        renovar_token: Callable[[], str] | None = None,
        max_tentativas: int = 3,
        backoff_base: float = 0.1,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        ...
```
Validações no construtor (levantar `ValueError`):
- `token`: deve ser `str` não vazia (após `strip()`).
- `max_tentativas`: inteiro (`int`, não `bool`) `>= 1`.
- `backoff_base`: número finito (`int | float`, não `bool`) estritamente `> 0`.

#### Autenticação, Retentativas e Backoff
Em toda requisição ao servidor (`servidor.requisicao(metodo, rota, params=..., headers=...)`):
- Envie o cabeçalho `"Authorization": f"Bearer {token_atual}"`.
- **Erro `401` (Token expirado)**:
  - Se `renovar_token` foi fornecido e a renovação ainda **não** foi tentada nesta chamada lógica, invoque `renovar_token()` **uma única vez**, atualize o token interno do coletor (para esta e para futuras chamadas) e repita a requisição imediatamente (sem `sleep_fn` e sem consumir uma tentativa de erro transitório). Se o novo token for inválido/vazio ou a repetição voltar a retornar `401`, levante `ErroApi(..., status_code=401)`.
  - Se `renovar_token` for `None`, levante `ErroApi(..., status_code=401)` imediatamente.
- **Erros transitórios retentáveis**: exceção `ErroConexao`, status `429` e status `5xx` (`500 <= status <= 599`):
  - Enquanto `tentativa < max_tentativas`:
    - Se status for `429` e houver cabeçalho `"Retry-After"` (busca case-insensitive) conversível para `float` finito `>= 0`, aguarde exatamente esse valor em segundos via `sleep_fn(delay)`.
    - Caso contrário, aguarde backoff exponencial: `delay = backoff_base * (2 ** (tentativa - 1))` via `sleep_fn(delay)`.
    - Tente novamente.
  - Esgotadas as tentativas (`tentativa == max_tentativas`), levante `ErroApi` com `status_code=status` (ou `status_code=None` se a última falha foi `ErroConexao`).
- **Erros definitivos não retentáveis** (ex.: `400`, `403`, `404`, `422`): não retente; levante imediatamente `ErroApi(..., status_code=status)`.

#### Método 1: `coletar_leituras(self, estacao_id: str, limite_por_pagina: int = 50) -> list[dict]`
- Valida `estacao_id` (`str` não vazia após `strip()`) e `limite_por_pagina` (`int` não `bool`, `>= 1`), levantando `ValueError` caso contrário.
- Faz chamadas `GET` em `f"/estacoes/{estacao_id}/leituras"`:
  - Primeira página: `params={"limite": limite_por_pagina}`.
  - Páginas seguintes: `params={"limite": limite_por_pagina, "cursor": cursor}`.
- Cada resposta `200` traz `dados = {"itens": list[dict], "proximo_cursor": str | None}`.
- Acumula todos os `"itens"` na ordem retornada e encerra quando `"proximo_cursor"` for `None` ou `""`.
- **Proteção contra loop infinito**: se o servidor devolver um `"proximo_cursor"` já visitado nesta coleta, levante `ErroApi` (com `status_code=None`).

#### Método 2: `obter_resumo_estacao(self, estacao_id: str) -> dict`
- Valida `estacao_id` (`str` não vazia após `strip()`), levantando `ValueError` caso contrário.
- Faz chamada `GET` em `f"/estacoes/{estacao_id}/resumo"`.
- Se houver cache para `estacao_id` (armazenado a partir do cabeçalho `"ETag"`, case-insensitive, de uma resposta `200` anterior), envie o cabeçalho `"If-None-Match": etag_em_cache`.
- Se o servidor responder `304`: retorne uma cópia profunda dos dados em cache (se não houver cache, levante `ErroApi(..., status_code=304)`).
- Se o servidor responder `200`: se houver cabeçalho `"ETag"` não vazio, atualize o cache com `(etag, cópia profunda de dados)` e retorne uma cópia profunda de `dados` (evitando que mutações do chamador corrompam o cache).

## Arquivo a entregar
- `coletor_sensores.py` na raiz do diretório de trabalho.
