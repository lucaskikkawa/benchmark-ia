# 08 - Suíte de Testes para Mini-Projeto de Triagem Clínica e Fila

Você recebeu um mini-projeto correto em Python composto por **3 módulos** encadeados: `validacao.py` -> `classificador.py` -> `fila.py`.

Sua tarefa é escrever uma suíte de testes abrangente com `pytest` distribuída em 3 arquivos dentro de `tests/`:
- `tests/test_validacao.py`
- `tests/test_classificador.py`
- `tests/test_fila.py`

**Não modifique `validacao.py`, `classificador.py` nem `fila.py`.**

Testes seus que falharem contra o código correto são desconsiderados e contam como um erro.

## Avaliação por Mutação (Pontuação Proporcional)

A avaliação executa a suíte em `tests/`:
1. Uma vez contra os 3 módulos originais, identificando os testes válidos (os que passam) e inválidos (os que falham/dão erro). Se qualquer teste falhar no original ou nenhum passar, o teste oculto de conformidade no original falha.
2. Contra 22 mutantes, substituindo um módulo por vez e executando só testes válidos (até 20 s por execução). Os 12 de etapa usam apenas o arquivo de testes da etapa afetada. Use entradas já normalizadas no classificador e classificações prontas no escalonador. Os outros 10 cobrem junções e usam a suíte válida inteira. Um mutante pontua se o pytest retorna 1 com falha de pelo menos um teste válido.

## Arquitetura e Contratos dos 3 Módulos

### 1. `validacao.py` — Validação e Normalização de Entrada
Exceção: `ErroValidacao(ValueError)`.
- `normalizar_id(valor) -> str`: exige `str`; aplica **Unicode NFC** e colapsa espaços (`" ".join(nfc.split())`). Vazio ou não-string levanta `ErroValidacao`.
- `calcular_idade_por_datas(data_nascimento: str, data_referencia: str) -> int`: formato civil estrito `YYYY-MM-DD` (após `strip()`), sem hora/fuso, validando calendário real (aceita `2024-02-29`, rejeita `2025-02-29` e `2026-04-31`), `data_nascimento <= data_referencia`. Fórmula:
  `idade = ref.year - nasc.year - (1 if (ref.month, ref.day) < (nasc.month, nasc.day) else 0)`
  (nascido em `29/02` só completa aniversário em `01/03` em ano não bissexto, não em `28/02`). Exige `0 <= idade <= 130`.
- `normalizar_paciente(paciente: dict) -> dict`: **não modifica `paciente`**. Valida e normaliza:
  - **Idade**: exatamente uma forma — `"idade"` (`int`, não `bool`, `0..130`) **ou** o par `"data_nascimento"` + `"data_referencia"`. Ambas, nenhuma ou só uma data levanta `ErroValidacao`.
  - Numéricos obrigatórios (`int | float`, nunca `bool`, finitos): `"spo2"` (`0..100` -> `float`), `"fc"` (`0 < fc <= 300` -> `Decimal(str(...))`), `"pa_sistolica"` (`0 < pa <= 300` -> `Decimal(str(...))`), `"temperatura"` (`25.0..45.0` -> `float`), `"dor"` (`int`, `0..10`).
  - Flags opcionais (`bool`, padrão `False`): `"alteracao_consciencia"`, `"dor_toracica"`, `"sangramento_ativo"`, `"imunossuprimido"`, `"gestante"`.
  - Validação cruzada: se `"gestante"` for `True` e `not (10 <= idade <= 60)` (inclusive via datas), levanta `ErroValidacao`.
  - **Contrato intermediário retornado**: dicionário novo contendo apenas as 11 chaves acima, com `"fc"` e `"pa_sistolica"` como `Decimal` exato (ignorando chaves extras como `"id"` e `"tempo_espera_min"`).

### 2. `classificador.py` — Classificação Clínica e Índice de Choque
Exceção: `ErroClassificacao(ValueError)`. Constantes: `ORDEM_NIVEIS`, `PRIORIDADE`, `NIVEIS`.
- `calcular_choque(fc: Decimal, pa_sistolica: Decimal) -> tuple[Decimal, float]`: exige `Decimal` finito positivo (senão `ErroClassificacao`). Retorna `(choque_exato, escore_choque)`, sendo `choque_exato = fc / pa_sistolica` e `escore_choque = float(choque_exato.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))` (ex.: `75/120 = 0.625 -> 0.63`).
- `classificar_normalizado(dados: dict) -> dict`: exige o contrato intermediário de `normalizar_paciente` (incluindo `"fc"` e `"pa_sistolica"` como `Decimal`, senão `ErroClassificacao`) e **não modifica `dados`**.
  - **Níveis base** (maior gravidade prevalece):
    1. `"emergencia"` (`"vermelho"`, `0` min): `alteracao_consciencia` ou `spo2 < 90` ou `fc < 40` ou `fc > 140` ou `pa_sistolica < 80` ou `pa_sistolica >= 200`.
    2. `"muito_urgente"` (`"laranja"`, `10` min): `dor_toracica` ou `sangramento_ativo` ou `90 <= spo2 < 94` ou `40 <= fc < 50` ou `120 < fc <= 140` ou `temperatura >= 40.0` ou `temperatura < 35.0` ou `dor >= 8` ou **choque exato** `fc >= pa_sistolica` (nunca o `escore_choque` arredondado; ex.: `99.5/100` arredonda para `1.0`, mas não dispara) ou (`imunossuprimido` e `temperatura >= 37.8`) ou (`gestante` e `pa_sistolica >= 160`).
    3. `"urgente"` (`"amarelo"`, `60` min): `38.5 <= temperatura < 40.0` ou `5 <= dor <= 7`.
    4. `"pouco_urgente"` (`"verde"`, `120` min): `2 <= dor <= 4`.
    5. `"nao_urgente"` (`"azul"`, `240` min): caso contrário.
  - **Modificadores pós-nível base**:
    - Idade extrema (`idade < 2` ou `idade >= 75`): sobe 1 nível apenas `nao_urgente -> pouco_urgente` e `pouco_urgente -> urgente`; `ajuste_idade` é `True` só se mudou.
    - Gestante (`gestante is True`): sobe 1 nível apenas `nao_urgente -> pouco_urgente`, `pouco_urgente -> urgente` e `urgente -> muito_urgente` (nunca eleva `muito_urgente` para `emergencia`); `ajuste_gestante` é `True` só se mudou.
  - **Retorno intermediário** (consumido por `fila.py`): `{"nivel", "cor", "tempo_max_min", "ajuste_idade", "ajuste_gestante", "escore_choque", "choque_exato"}` (com `"choque_exato": Decimal`).
- `classificar_triagem(paciente: dict) -> dict`: integra `normalizar_paciente` -> `classificar_normalizado`. **Propaga `ErroValidacao` sem convertê-lo em `ErroClassificacao`** e retorna o dicionário público de 6 chaves (**sem** `"choque_exato"`).

### 3. `fila.py` — Escalonamento por Espera e Ordenação da Fila
Exceção: `ErroFila(ValueError)`.
- `escalonar_por_espera(classificacao: dict, tempo_espera_min: int) -> dict`: valida `classificacao` (7 chaves de `classificar_normalizado`, com `choque_exato` `Decimal > 0`) e `tempo_espera_min` (`int` não `bool`, `>= 0`), levantando `ErroFila` se inválidos. Não modifica `classificacao`. Se `tempo_espera_min > tempo_max_min` (estrito!) e `nivel != "emergencia"`, sobe 1 nível (atualizando `cor` e `tempo_max_min`) e marca `"escalado_por_espera": True`; caso contrário `False`.
- `ordenar_fila_triagem(pacientes: list[dict]) -> list[dict]`: integra as 3 camadas sem modificar a lista nem os dicionários de entrada:
  - Valida metadados da fila antes da triagem clínica: `pacientes` deve ser `list` de `dict`; `"id"` é normalizado via `validacao.normalizar_id` (**convertendo `ErroValidacao` de `id` em `ErroFila`**); IDs duplicados por `id_normalizado.casefold()` levantam `ErroFila`; `"tempo_espera_min"` inválido/ausente levanta `ErroFila`.
  - Chama `normalizar_paciente` -> `classificar_normalizado` -> `escalonar_por_espera`. **Erros clínicos de `normalizar_paciente` propagam como `ErroValidacao` (não convertidos em `ErroFila`)**. O escalonamento usa o `tempo_max_min` **pós-modificadores** de idade/gestante.
  - Ordena por: (1) maior gravidade final, (2) maior `tempo_espera_min`, (3) maior `choque_exato` (`Decimal`, **não** `escore_choque` arredondado), (4) `(id_normalizado.casefold(), id_normalizado)` crescente.
  - Retorna itens públicos com 8 chaves (**sem** `"choque_exato"`): `id`, `nivel`, `cor`, `tempo_max_min`, `ajuste_idade`, `ajuste_gestante`, `escalado_por_espera`, `escore_choque`.
