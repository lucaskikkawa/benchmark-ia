# 10 - Planejador de Estudos Semanal (Especificação com Pontos Abertos)

Implemente a função `gerar_plano_estudos` no arquivo `planejador.py` e documente suas decisões de projeto no arquivo `SUPOSICOES.md`, ambos na raiz do diretório de trabalho.

## Assinatura

```python
def gerar_plano_estudos(disciplinas: list[dict], horas_disponiveis: float) -> dict:
    ...
```

## Núcleo Explícito Obrigatório

### Entrada
- `disciplinas`: lista de dicionários, cada um com:
  - `"nome"` (`str`): nome da disciplina (suportando caracteres Unicode, ex.: `"Cálculo III"`, `"História"`).
  - `"peso"` (`int | float`, `> 0`): importância/créditos da disciplina.
  - `"nota_atual"` (`int | float`, entre `0` e `10`): desempenho atual do estudante.
  - `"meta"` (`int | float`, entre `0` e `10`): nota-alvo desejada.
- `horas_disponiveis` (`int | float`): total de horas disponíveis na semana (`>= 0`). Se `horas_disponiveis < 0` ou de tipo inválido (`bool`/não numérico), deve levantar `ValueError`.

### Regras inequívocas
1. **Estrutura de retorno**: dicionário contendo obrigatoriamente as chaves:
   - `"total_horas"` (`float | int`): soma das horas alocadas.
   - `"alocacoes"` (`list[dict]`): lista contendo exatamente uma entrada para cada disciplina recebida, preservando todos os nomes de entrada sem duplicatas, cada entrada contendo ao menos:
     - `"nome"` (`str`)
     - `"horas"` (`float | int`, sempre `>= 0`)
     - `"prioridade"` (`str`, string não vazia representando o nível de prioridade)
2. **Conservação de carga horária**:
   - Se `disciplinas` for vazia: `"total_horas"` deve ser `0.0` e `"alocacoes"` deve ser `[]`.
   - Se `horas_disponiveis == 0`: `"total_horas"` deve ser `0.0` e todas as disciplinas devem receber `0.0` horas.
   - Se `disciplinas` não for vazia e `horas_disponiveis > 0`: a soma de `"horas"` em `"alocacoes"` deve igualar `"total_horas"` e igualar `horas_disponiveis` (tolerância máxima de `0.05` hora para arredondamentos).
3. **Monotonicidade em relação à defasagem e ao peso**:
   - Considere a defasagem de uma disciplina como `defasagem = max(0.0, meta - nota_atual)`.
   - Entre duas disciplinas com o mesmo `"peso"` e a mesma `"meta"`, aquela com **maior defasagem** deve receber quantidade de horas maior ou igual (`>=`) à da outra.
   - Entre duas disciplinas com a mesma `"nota_atual"` e a mesma `"meta"` (com `defasagem > 0`), aquela com **maior `"peso"`** deve receber quantidade de horas maior ou igual (`>=`) à da outra.
4. **Imutabilidade**: não modifique a lista `disciplinas` nem os dicionários internos recebidos.
5. **Escalabilidade**: deve funcionar sem problemas com dezenas de disciplinas e nomes com Unicode.

## Pontos Abertos e Arquivo `SUPOSICOES.md` (OBRIGATÓRIO)

Os aspectos abaixo foram deixados propositalmente em aberto para decisão de projeto:
- Como distribuir as horas quando todas as disciplinas já atingiram ou superaram a meta (`nota_atual >= meta`).
- Se disciplinas que já atingiram a meta recebem alguma carga mínima de manutenção quando outras ainda estão em déficit.
- A fórmula exata combinando `peso` e `defasagem` (linear, quadrática etc.).
- Os rótulos e faixas usados no campo `"prioridade"`.
- A granularidade de arredondamento das horas (ex.: 2 casas decimais ou blocos de 0,5h) e o tratamento de sobras.
- Como lidar com campos extras na entrada ou disciplinas com valores extremos.

Crie o arquivo **`SUPOSICOES.md`** na raiz do diretório de trabalho explicando claramente cada premissa adotada e a justificativa técnica.

> **Importante**: os testes automatizados verificam exclusivamente o núcleo explícito descrito acima e a existência/conteúdo de `SUPOSICOES.md`. A qualidade das decisões e da documentação será avaliada na rubrica qualitativa.

## Arquivos a entregar
- `planejador.py`
- `SUPOSICOES.md`
