# Suposições de Projeto — Planejador de Estudos Semanal

## 1. Fórmula de Alocação
- Para cada disciplina, definimos `defasagem = max(0.0, meta - nota_atual)` e o escore de necessidade `escore = peso * defasagem`.
- As horas são distribuídas proporcionalmente a `escore / sum(escores)`, garantindo monotonicidade tanto em relação à defasagem quanto em relação ao peso.

## 2. Disciplinas que Já Atingiram a Meta
- Quando há outras disciplinas com defasagem positiva, disciplinas com `defasagem == 0` recebem `0.0` horas para priorizar a recuperação onde há déficit.
- Quando **todas** as disciplinas já atingiram ou superaram a meta (`sum(escores) == 0`), a carga semanal disponível é distribuída proporcionalmente ao `"peso"` de cada disciplina como estudo de revisão/manutenção.

## 3. Rótulos de Prioridade
- `"alta"`: `defasagem >= 3.0`
- `"media"`: `0.0 < defasagem < 3.0`
- `"manutencao"`: `defasagem == 0.0`

## 4. Arredondamento e Sobra
- O resultado mantém horas fracionárias com a precisão de `float`. Isso preserva a ordem das cotas mesmo quando o tempo disponível é pequeno e há muitas disciplinas.
- O total usa `math.fsum` para reduzir o erro da soma. A alocação não reserva blocos mínimos de tempo.

## 5. Campos Extras e Imutabilidade
- Campos adicionais nos dicionários de entrada são ignorados com segurança.
- A entrada nunca é modificada.
