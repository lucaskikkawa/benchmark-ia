# Suposições de Projeto — Planejador de Estudos Semanal

## 1. Arquitetura em Três Camadas
- `validacao.py` concentra validação em duas fases (`TypeError` antes de `ValueError`), normalização Unicode NFC/espaços e conversão para `Decimal`.
- `alocador.py` realiza a distribuição contínua (*water-filling*) e a quantização exata via `quantizar_maiores_restos`, validando defensivamente o contrato intermediário.
- `planejador.py` classifica prioridades, ordena deterministicamente, serializa `Decimal` para `float` e orquestra `gerar_plano_estudos`.

## 2. Fórmula de Alocação Contínua e Redistribuição após Saturação
- Cada disciplina ativa inicia em `horas_min` (congeladas em `0`).
- Para a parcela livre, adotamos `defasagem = max(0, meta - nota_atual)` e o escore linear `escore = peso * defasagem` em `Decimal` (50 dígitos), garantindo simetria e monotonicidade.
- Ao saturar `horas_max`, o excedente é redistribuído iterativamente entre as disciplinas ativas com folga.

## 3. Disciplinas que Já Atingiram a Meta
- Havendo disciplinas em déficit (`defasagem > 0`), disciplinas já na meta mantêm apenas seu `horas_min`, priorizando fechar lacunas reais.
- Se **todas** as disciplinas ativas elegíveis já estiverem na meta (`sum(escores) == 0`), a parcela livre é repartida proporcionalmente a `"peso"` como carga de revisão/manutenção.

## 4. Rótulos de Prioridade
- `"congelada"`: `"congelada": True`
- `"alta"`: `defasagem >= 3.0`
- `"media"`: `0.0 < defasagem < 3.0`
- `"manutencao"`: `defasagem == 0.0`

## 5. Campos Extras e Imutabilidade
- Campos extras nos dicionários de entrada são ignorados com segurança.
- Entradas nunca são mutadas em nenhuma camada, tanto em sucesso quanto em erro.
