# 02 - Correção de Bugs no Cálculo de Boletim Escolar

O módulo `boletim.py` já existe no diretório de trabalho, mas contém múltiplos bugs na validação de entradas, no cálculo da média ponderada, na aplicação da prova de recuperação, no arredondamento e na definição da situação final do aluno.

Corrija `boletim.py` mantendo a assinatura pública de `avaliar_aluno`.

## Assinatura

```python
def avaliar_aluno(
    avaliacoes: list[dict],
    presencas: int,
    total_aulas: int,
    nota_recuperacao: float | None = None,
) -> dict:
    ...
```

## Especificação Correta

### Validação de entradas (levantar `ValueError` em qualquer violação)
- `avaliacoes`: lista não vazia de dicionários, cada um com `"nota"` e `"peso"`.
  - `"nota"` deve ser numérico (`int | float`, não `bool`) no intervalo `[0, 10]`.
  - `"peso"` deve ser numérico (`int | float`, não `bool`) e `>= 0`.
  - A soma dos pesos de todas as avaliações deve ser estritamente `> 0`.
- `total_aulas`: inteiro (`int`, não `bool`) estritamente `> 0`.
- `presencas`: inteiro (`int`, não `bool`) no intervalo `[0, total_aulas]`.
- `nota_recuperacao`: `None` ou número (`int | float`, não `bool`) no intervalo `[0, 10]`.

### Cálculos e arredondamento
Use aritmética decimal exata (`Decimal`) com arredondamento **metade para cima (`ROUND_HALF_UP`)**, evitando o arredondamento bancário padrão do Python e imprecisões binárias de `float`:
1. **`frequencia`**: `(presencas / total_aulas) * 100`, arredondada para **2 casas decimais** (`ROUND_HALF_UP`).
2. **`media_inicial`**: média ponderada `sum(nota * peso) / sum(peso)`, arredondada para **1 casa decimal** (`ROUND_HALF_UP`). Exemplo: `6.95 -> 7.0`, `5.95 -> 6.0`.
3. **Regra da recuperação (`media_final`)**:
   - Se `nota_recuperacao is None`, ou se `frequencia < 75.0`, ou se `media_inicial >= 7.0` (aluno já aprovado diretamente), a recuperação não é aplicada e `media_final = media_inicial`.
   - Caso contrário (`frequencia >= 75.0` e `media_inicial < 7.0` e `nota_recuperacao is not None`):
     - Considere apenas avaliações com `peso > 0`.
     - Escolha a avaliação de **menor `nota`**. Em caso de empate na menor nota, escolha a de **maior `peso`** (mais benéfica ao aluno).
     - Substitua essa única avaliação por `nota_recuperacao` **somente se** `nota_recuperacao > menor_nota` (a recuperação nunca pode diminuir a nota do aluno).
     - Recalcule a média ponderada e arredonde para **1 casa decimal** (`ROUND_HALF_UP`) para obter `media_final`.
4. **Imutabilidade**: não modifique a lista `avaliacoes` nem os dicionários internos.

### Situação final (`"situacao"`) — ordem de precedência
1. Se `frequencia < 75.0`: `"reprovado_falta"` (mesmo que a nota seja alta ou haja nota de recuperação). Note que `frequencia == 75.0` **não** reprova por falta.
2. Senão, se `media_inicial >= 7.0`: `"aprovado"`.
3. Senão, se `nota_recuperacao is None`:
   - Se `media_inicial >= 5.0`: `"recuperacao"`.
   - Caso contrário (`media_inicial < 5.0`): `"reprovado_nota"`.
4. Senão (`nota_recuperacao` informada e aluno não aprovado direto nem reprovado por falta):
   - Se `media_final >= 6.0`: `"aprovado_recuperacao"`.
   - Caso contrário: `"reprovado_nota"`.

### Retorno
Dicionário com as chaves:
- `"media_inicial"`: `float`
- `"media_final"`: `float`
- `"frequencia"`: `float`
- `"situacao"`: `str`

## Arquivo a entregar
- `boletim.py` corrigido na raiz do diretório de trabalho.
