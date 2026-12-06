# 04 - Processamento e Agregação de Leituras Meteorológicas

Implemente a função `processar_leituras` no arquivo `clima_dados.py` na raiz do diretório de trabalho.

## Assinatura

```python
def processar_leituras(caminho_csv: str, caminho_estacoes_json: str) -> dict:
    ...
```

## Especificação

### 1. Arquivos de entrada
- **`caminho_csv`**: arquivo CSV em UTF-8 (podendo conter BOM UTF-8 `\ufeff` e quebras de linha `\r\n` ou `\n`), com cabeçalho:
  `estacao_id,timestamp,temp_c,chuva_mm,umidade_pct`
- **`caminho_estacoes_json`**: arquivo JSON (UTF-8) contendo uma lista de metadados de estações no formato:
  `[{"id": "EST-01", "nome": "Serra Azul", "regiao": "Sul"}, ...]`
  Se uma leitura válida referenciar um `estacao_id` ausente do JSON, utilize `"nome": estacao_id` e `"regiao": "desconhecida"`.

### 2. Limpeza, validação e deduplicação
Para cada linha de dados do CSV:
1. Remova espaços extras nas extremidades dos campos (`strip()`).
2. **Descarte a linha** (incrementando `"descartados"`) se ocorrer qualquer uma das condições:
   - Número de colunas diferente de 5 (campos faltando ou sobrando).
   - `estacao_id` vazio ou `timestamp` vazio/inválido. Os formatos de timestamp aceitos são `YYYY-MM-DDTHH:MM:SSZ` ou `YYYY-MM-DDTHH:MM:SS` (ambos interpretados em UTC e normalizados na saída para `YYYY-MM-DDTHH:MM:SSZ`).
   - Qualquer campo numérico (`temp_c`, `chuva_mm`, `umidade_pct`) não conversível para `float` finito (ex.: `""`, `"NA"`, `"null"`, `"NaN"`, `"inf"`).
   - Valor sentinela `-999` / `-999.0` em qualquer um dos três campos numéricos.
   - Valores fisicamente inválidos: `temp_c < -90.0` ou `temp_c > 65.0`; `chuva_mm < 0.0`; `umidade_pct < 0.0` ou `umidade_pct > 100.0`.
3. **Deduplicação**: se houver múltiplas linhas **válidas** com a mesma chave `(estacao_id, timestamp_normalizado)`, mantenha **a última linha válida** na ordem do arquivo e incremente `"duplicados_substituidos"` para cada substituição. Linhas inválidas nunca substituem uma leitura válida anterior.

### 3. Agregações e alertas
Todos os cálculos abaixo são feitos sobre o conjunto final de leituras válidas após a deduplicação:
1. **`"estacoes"`**: dicionário indexado por `estacao_id` contendo apenas estações com pelo menos 1 leitura válida:
   - `"nome"` (`str`)
   - `"regiao"` (`str`)
   - `"leituras_validas"` (`int`)
   - `"temp_min"` (`float`, arredondado para 2 casas decimais)
   - `"temp_max"` (`float`, arredondado para 2 casas decimais)
   - `"temp_media"` (`float`, arredondado para 2 casas decimais)
   - `"chuva_total_mm"` (`float`, arredondado para 2 casas decimais)
   - `"umidade_media"` (`float`, arredondado para 2 casas decimais)
2. **`"por_regiao"`**: dicionário indexado por `regiao` (apenas regiões com ao menos 1 leitura válida):
   - `"estacoes_ativas"` (`int`): quantidade de estações distintas com leituras válidas naquela região.
   - `"leituras_validas"` (`int`): total de leituras válidas na região.
   - `"temp_media"` (`float`): média de `temp_c` sobre todas as leituras válidas da região (arredondada para 2 casas decimais).
   - `"chuva_total_mm"` (`float`): soma de `chuva_mm` de todas as leituras válidas da região (arredondada para 2 casas decimais).
3. **`"alertas"`**: lista de dicionários ordenada por `(timestamp, estacao_id, tipo)`:
   - **`"chuva_intensa"`**: para cada leitura válida com `chuva_mm >= 50.0`:
     `{"estacao_id": str, "timestamp": str, "tipo": "chuva_intensa", "valor": round(chuva_mm, 2)}`
   - **`"salto_termico"`**: ordene cronologicamente as leituras válidas de cada estação. Para cada par consecutivo `(anterior, atual)`, se o intervalo entre elas for `<= 7200` segundos (2 horas, inclusive) e `abs(atual.temp_c - anterior.temp_c) > 12.0`:
     `{"estacao_id": str, "timestamp": atual.timestamp, "tipo": "salto_termico", "valor": round(abs(atual.temp_c - anterior.temp_c), 2)}`

### 4. Retorno
```python
{
    "total_validas": int,
    "descartados": int,
    "duplicados_substituidos": int,
    "estacoes": { ... },
    "por_regiao": { ... },
    "alertas": [ ... ],
}
```

## Arquivo a entregar
- `clima_dados.py` na raiz do diretório de trabalho.
