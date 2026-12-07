# 04 - Pipeline de Processamento e Análise de Leituras Meteorológicas

Implemente um pipeline modular de dados climáticos em **3 módulos Python** na raiz do diretório de trabalho (`ingestao.py`, `analise.py` e `clima_dados.py`), utilizando **apenas a biblioteca padrão do Python 3.13**.

## Dados entre módulos

Normalize nome, regiao e observacao em NFC com espaços colapsados. IDs seguem a mesma regra e upper(), sem vazio. O mapa estacoes usa ID canônico e objetos {nome: str|None, regiao: str|None, ativa: bool=True}, com campos opcionais em chamadas diretas. Leituras têm estacao_id, timestamp UTC ASCII AAAA-MM-DDTHH:MM:SSZ válido (anos 0001–9999), temp_c, chuva_mm e umidade_pct. Os três valores são Decimal finitos com temp_c em [-90,65], chuva_mm >=0 e umidade_pct em [0,100]. O par (ID,timestamp) é único. Arredonde métricas e alertas a duas casas em Decimal, devolvendo float, nos modos half_up ou half_even.

## Módulo 1 — `ingestao.py`

```python
def carregar_estacoes(caminho_estacoes_json: str) -> dict[str, dict]: ...
def ingerir_leituras(caminho_csv: str, estacoes: dict[str, dict]) -> dict: ...
```

- carregar_estacoes lê lista JSON UTF-8 de objetos com id obrigatório e normalizável, ativa booleana (padrão True), nome e regiao opcionais string ou None. Nome ausente ou vazio assume ID e região assume "desconhecida". Último ID canônico vence. Estrutura ou tipo inválido gera ValueError.
- ingerir_leituras exige mapa com IDs canônicos, objetos dict e ativa booleana quando presente (ValueError). Preserve entradas. Lê CSV RFC 4180, UTF-8 com BOM opcional, com cinco colunas da leitura mais observacao opcional, em qualquer ordem e com cabeçalho aparado. Rejeite colunas ausentes, desconhecidas ou duplicadas. Arquivo vazio devolve lista vazia e contadores zero.
- Por linha, em ordem: descarte largura incorreta, ID vazio, timestamp inválido, campo numérico vazio, com sublinhado, vírgula, não finito, sentinela -999 ou fora da faixa, e observação após normalização e casefold igual a manutencao/manutenção ou começando por [teste]. Aceite hora estrita com dígitos ASCII e segundos, sem fuso (UTC), com Z ou ±HH:MM até ±14:00. Converta para UTC representável. Depois descarte estação inativa. Só então conte e substitua duplicata pela última válida. Retorne {leituras, estatisticas}, leituras por (estacao_id,timestamp) e contadores total_validas, descartados, ignorados_inativa, duplicados_substituidos.

## Módulo 2 — `analise.py`

```python
def detectar_alertas(leituras: list[dict], arredondamento: str = "half_up") -> list[dict]: ...
def agregar_metricas(leituras: list[dict], estacoes: dict[str, dict], arredondamento: str = "half_up") -> dict: ...
```

Ambas as funções validam `arredondamento` e todas as 4 invariantes do contrato intermediário de `leituras`, levantando `ValueError` em qualquer violação, e **não modificam** as estruturas recebidas.

1. **`detectar_alertas`**: aceita `leituras` mesmo fora de ordem cronológica e opera em **`O(N log N)`** (use janela deslizante incremental para 24h). Retorna lista de `{"estacao_id", "timestamp", "tipo", "valor"}` ordenada por `(timestamp, estacao_id, tipo)` com 4 tipos (comparações exatas em `Decimal`, `"valor"` `float` com 2 casas):
   - **`"chuva_intensa"`**: `chuva_mm >= 50.0`, `"valor"` = `arredondar(chuva_mm, 2)`.
   - **`"chuva_acumulada_24h"`**: na série cronológica UTC de cada estação, soma `chuva_mm` na janela fechada `[dt[i] - 86400s, dt[i]]` (`0 <= dt[i] - dt[j] <= 86400` s). Se `soma_24h >= 100.0`, emite alerta em `ts[i]` com `"valor"` = `arredondar(soma_24h, 2)`.
   - **`"salto_termico"`**: para par consecutivo `(i-1, i)` com `0 < dt[i] - dt[i-1] <= 7200` s e `abs(temp[i] - temp[i-1]) > 12.0`: `ts[i]`, `"valor"` = `arredondar(abs(diff), 2)`.
   - **`"onda_calor"`**: para `i >= 2` com `temp_c >= 35.0` em `(i-2, i-1, i)` e ambos intervalos adjacentes `0 < d <= 7200` s: `ts[i]`, `"valor"` = `arredondar((t[i-2]+t[i-1]+t[i])/3, 2)`.
2. **`agregar_metricas`**: valida também `estacoes` (`dict`, chaves normalizadas, `"ativa"` `bool` se presente, `"nome"`/`"regiao"` `str | None`) e levanta `ValueError` se alguma leitura referenciar estação com `"ativa": False` em `estacoes`. Estação ausente de `estacoes` (ou com `"nome"`/`"regiao"` vazios) usa `nome = estacao_id` e `regiao = "desconhecida"`. Retorna `{"estacoes": {...}, "por_regiao": {...}}` (apenas estações/regiões com >= 1 leitura):
   - **`"estacoes"[id]`**: `"nome"`, `"regiao"`, `"leituras_validas"` (`int`), `"temp_min"`, `"temp_max"`, `"temp_media"`, `"chuva_total_mm"`, `"umidade_media"` (`float`, 2 casas), `"dias_com_chuva"` (`int`: datas UTC `YYYY-MM-DD` distintas com `chuva_mm > 0.0`).
   - **`"por_regiao"[reg]`**: `"estacoes_ativas"` (`int`), `"leituras_validas"` (`int`), `"temp_media"` (`float`, média de todas as leituras da região com peso igual por leitura), `"chuva_total_mm"` (`float`).

## Módulo 3 — `clima_dados.py`

```python
class ErroPipeline(Exception):
    def __init__(self, etapa: str, mensagem: str) -> None: ...  # expõe self.etapa

def exportar_relatorio(relatorio: dict, caminho_saida_json: str) -> None: ...
def processar_leituras(
    caminho_csv: str,
    caminho_estacoes_json: str,
    arredondamento: str = "half_up",
    caminho_saida_json: str | None = None,
) -> dict: ...
```

1. **`exportar_relatorio`**: valida que `relatorio` é `dict` com exatamente as 7 chaves finais (`total_validas`, `descartados`, `ignorados_inativa`, `duplicados_substituidos`, `estacoes`, `por_regiao`, `alertas`) e `caminho_saida_json` é `str` não vazia; grava JSON UTF-8 (`ensure_ascii=False`, `indent=2`, `sort_keys=True`). Qualquer falha (`ValueError`, `TypeError`, `OSError`) levanta `ErroPipeline("exportacao", ...)` encadeando a causa (`from exc`) quando houver exceção original.
2. **`processar_leituras`**: orquestra o pipeline ponta a ponta, sem modificar os arquivos de entrada e de forma idempotente:
   - Valida `arredondamento` antes de ler arquivos; se inválido, levanta `ErroPipeline("parametros", ...)`.
   - Executa `ingestao` (`carregar_estacoes` e `ingerir_leituras`), `analise.agregar_metricas` e `analise.detectar_alertas`, convertendo `ValueError`/`OSError` de cada subcamada em `ErroPipeline` com `etapa` igual a `"ingestao"`, `"agregacao"` ou `"alertas"` e causa encadeada (`from exc`).
   - Monta o dicionário final com exatamente as 7 chaves acima; se `caminho_saida_json` não for `None`, chama `exportar_relatorio` (`etapa="exportacao"`).
