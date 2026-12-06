# 08 - Suíte de Testes Unitários para Triagem Clínica

Você recebeu o módulo correto `triagem.py` contendo a função `classificar_triagem`.

Sua tarefa é escrever uma suíte de testes unitários abrangente utilizando `pytest` dentro da pasta `tests/` (por exemplo, `tests/test_triagem.py`). **Não modifique `triagem.py`.**

## Avaliação por Testes de Mutação

A avaliação automatizada executará a sua suíte em `tests/`:
1. Primeiro contra o `triagem.py` original (todos os seus testes devem **passar**).
2. Depois contra **12 mutantes** de `triagem.py`, cada um introduzindo um bug sutil (erros de fronteira off-by-one, precedência de regras, flags clínicas, modificador de idade, validação de limites ou mutação indevida da entrada).
3. Um mutante é considerado **morto** somente quando `pytest` retorna código de saída `1` (falha de teste). Erros de coleta, ausência de testes ou timeouts (limite de 20 segundos por execução) não eliminam mutantes.

## Especificação de `triagem.py`

### Assinatura
```python
def classificar_triagem(paciente: dict) -> dict:
    ...
```

### Campos de entrada (`paciente`)
Campos obrigatórios (qualquer ausência ou violação de tipo/faixa levanta `ValueError`; `bool` nunca é aceito onde se espera número):
- `"idade"` (`int`): `0 <= idade <= 130`
- `"spo2"` (`int | float`): saturação de oxigênio (%), `0 <= spo2 <= 100`
- `"fc"` (`int | float`): frequência cardíaca (bpm), `0 < fc <= 300`
- `"pa_sistolica"` (`int | float`): pressão arterial sistólica (mmHg), `0 < pa_sistolica <= 300`
- `"temperatura"` (`int | float`): temperatura corporal (°C), `25.0 <= temperatura <= 45.0`
- `"dor"` (`int`): escala de dor, `0 <= dor <= 10`

Flags opcionais (padrão `False`; se fornecidas, devem ser `bool`, senão `ValueError`):
- `"alteracao_consciencia"`
- `"dor_toracica"`
- `"sangramento_ativo"`

### Níveis de prioridade (sempre prevalece a maior gravidade)
1. **`"emergencia"`** (`cor: "vermelho"`, `tempo_max_min: 0`):
   - `alteracao_consciencia is True`
   - ou `spo2 < 90`
   - ou `fc < 40` ou `fc > 140`
   - ou `pa_sistolica < 80` ou `pa_sistolica >= 200`
2. **`"muito_urgente"`** (`cor: "laranja"`, `tempo_max_min: 10`):
   - `dor_toracica is True` ou `sangramento_ativo is True`
   - ou `90 <= spo2 < 94`
   - ou `40 <= fc < 50` ou `120 < fc <= 140`
   - ou `temperatura >= 40.0` ou `temperatura < 35.0`
   - ou `dor >= 8`
3. **`"urgente"`** (`cor: "amarelo"`, `tempo_max_min: 60`):
   - `38.5 <= temperatura < 40.0`
   - ou `5 <= dor <= 7`
4. **`"pouco_urgente"`** (`cor: "verde"`, `tempo_max_min: 120`):
   - `2 <= dor <= 4`
5. **`"nao_urgente"`** (`cor: "azul"`, `tempo_max_min: 240`):
   - caso contrário.

### Modificador por idade extrema
Aplicado **após** a definição do nível base, quando `idade < 2` ou `idade >= 75`:
- `"nao_urgente"` sobe para `"pouco_urgente"`
- `"pouco_urgente"` sobe para `"urgente"`
- Níveis já em `"urgente"`, `"muito_urgente"` ou `"emergencia"` **não** são alterados.
- O campo `"ajuste_idade"` no retorno deve ser `True` **somente** quando o nível efetivamente mudou devido à idade, e `False` caso contrário.

### Imutabilidade e Retorno
- A função não deve modificar o dicionário `paciente`.
- Retorna:
  ```python
  {
      "nivel": str,
      "cor": str,
      "tempo_max_min": int,
      "ajuste_idade": bool,
  }
  ```

## Arquivos a entregar
- Arquivos de teste pytest dentro da pasta `tests/` (ex.: `tests/test_triagem.py`).
