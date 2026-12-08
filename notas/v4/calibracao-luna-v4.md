# Calibração luna v4

Modelo: gpt-6-luna medium, timeout 5 min, testes em Docker `--network none`, pastas limpas.
Medição após a 3ª passada de endurecimento (07/12, 04:13–04:22, horário de Brasília).

Depois dela, 12 tarefas (marcadas com *) ganharam mais 6 testes cada numa passada extra do Codex e da Gemini. Elas passaram no Docker, mas o luna não foi medido de novo, porque a cota do Codex acabou às 04:35. Os números delas abaixo são anteriores a essa passada.

**Taxa geral: 1303/1433 (90.9%)**

| tarefa | passados/total | % | duração (s) |
|---|---:|---:|---:|
| produtividade/01-funcao-claude | 25/27 | 92.59 | 94.35 |
| produtividade/01-funcao-gemini | 21/22 | 95.45 | 124.12 |
| produtividade/02-bug-claude | 23/28 | 82.14 | 38.32 |
| produtividade/02-bug-gemini | 24/25 | 96.0 | 96.72 |
| produtividade/03-refatoracao-claude | 11/25 | 44.0 | 104.94 |
| produtividade/03-refatoracao-codex | 15/20 | 75.0 | 74.03 |
| produtividade/03-refatoracao-gemini | 16/22 | 72.73 | 140.56 |
| produtividade/04-dados-claude | 29/29 | 100.0 | 101.62 |
| produtividade/04-dados-codex * | 24/24 | 100.0 | 84.28 |
| produtividade/04-dados-gemini | 14/22 | 63.64 | 132.24 |
| produtividade/05-cli-claude | 30/30 | 100.0 | 123.23 |
| produtividade/05-cli-codex | 19/20 | 95.0 | 56.17 |
| produtividade/05-cli-gemini | 15/22 | 68.18 | 173.9 |
| produtividade/06-multiarquivo-claude | 19/22 | 86.36 | 85.89 |
| produtividade/06-multiarquivo-codex * | 25/25 | 100.0 | 109.26 |
| produtividade/07-performance-claude | 18/18 | 100.0 | 81.02 |
| produtividade/07-performance-codex | 23/24 | 95.83 | 75.16 |
| produtividade/08-testes-claude | 22/24 | 91.67 | 114.68 |
| produtividade/08-testes-codex | 16/18 | 88.89 | 53.25 |
| produtividade/08-testes-gemini | 21/23 | 91.3 | 182.8 |
| produtividade/09-api-codex * | 25/25 | 100.0 | 75.09 |
| produtividade/09-api-gemini | 16/22 | 72.73 | 129.97 |
| produtividade/10-ambigua-codex | 21/26 | 80.77 | 42.18 |
| produtividade/10-ambigua-gemini | 17/22 | 77.27 | 106.06 |
| programacao/csharp/01-servico-claude | 24/25 | 96.0 | 82.27 |
| programacao/csharp/01-servico-codex * | 24/24 | 100.0 | 91.76 |
| programacao/csharp/01-servico-gemini | 25/28 | 89.29 | 149.88 |
| programacao/csharp/02-bug-claude | 20/22 | 90.91 | 33.55 |
| programacao/csharp/02-bug-codex | 17/20 | 85.0 | 34.96 |
| programacao/csharp/02-bug-gemini * | 31/31 | 100.0 | 121.15 |
| programacao/csharp/03-refatoracao-oo-claude | 31/34 | 91.18 | 91.77 |
| programacao/csharp/03-refatoracao-oo-codex * | 23/23 | 100.0 | 108.01 |
| programacao/csharp/03-refatoracao-oo-gemini | 24/28 | 85.71 | 106.17 |
| programacao/js-ts/01-async-claude | 16/18 | 88.89 | 106.63 |
| programacao/js-ts/01-async-codex * | 24/24 | 100.0 | 86.42 |
| programacao/js-ts/01-async-gemini | 21/22 | 95.45 | 171.8 |
| programacao/js-ts/02-api-node-claude | 22/22 | 100.0 | 73.37 |
| programacao/js-ts/02-api-node-codex | 0/1 | 0.0 | 83.15 |
| programacao/js-ts/02-api-node-gemini | 17/22 | 77.27 | 143.84 |
| programacao/js-ts/03-dados-claude | 25/28 | 89.29 | 81.42 |
| programacao/js-ts/03-dados-codex | 25/26 | 96.15 | 73.57 |
| programacao/js-ts/03-dados-gemini | 27/28 | 96.43 | 125.97 |
| programacao/python/01-bug-claude | 19/24 | 79.17 | 58.18 |
| programacao/python/01-bug-codex | 22/24 | 91.67 | 91.75 |
| programacao/python/01-bug-gemini | 20/22 | 90.91 | 127.25 |
| programacao/python/02-feature-claude | 21/21 | 100.0 | 122.33 |
| programacao/python/02-feature-codex | 21/23 | 91.3 | 96.98 |
| programacao/python/02-feature-gemini * | 28/28 | 100.0 | 162.4 |
| programacao/python/03-refatoracao-claude | 34/34 | 100.0 | 83.55 |
| programacao/python/03-refatoracao-codex * | 25/25 | 100.0 | 63.17 |
| programacao/python/03-refatoracao-gemini | 21/22 | 95.45 | 135.37 |
| programacao/sql/01-consultas-claude | 21/21 | 100.0 | 75.1 |
| programacao/sql/01-consultas-codex | 16/19 | 84.21 | 65.83 |
| programacao/sql/01-consultas-gemini | 26/28 | 92.86 | 128.04 |
| programacao/sql/02-otimizacao-claude | 24/24 | 100.0 | 60.97 |
| programacao/sql/02-otimizacao-codex * | 23/23 | 100.0 | 75.0 |
| programacao/sql/02-otimizacao-gemini * | 28/28 | 100.0 | 86.28 |
| programacao/sql/03-migracao-claude | 25/31 | 80.65 | 114.39 |
| programacao/sql/03-migracao-codex * | 23/23 | 100.0 | 93.11 |
| programacao/sql/03-migracao-gemini | 21/22 | 95.45 | 121.95 |

## Por autor

| grupo | taxa |
|---|---:|
| claude | 459/507 (90.5%) |
| codex | 411/437 (94.1%) |
| gemini | 433/489 (88.5%) |

## Por trilha

| grupo | taxa |
|---|---:|
| produtividade | 489/565 (86.5%) |
| programacao | 814/868 (93.8%) |

## Por linguagem

| grupo | taxa |
|---|---:|
| csharp | 219/235 (93.2%) |
| js-ts | 177/191 (92.7%) |
| python | 700/788 (88.8%) |
| sql | 207/219 (94.5%) |
