# Plano v4 — benchmark-ia (decidido com o Lucas em 06/12/2026)

## Modelos competidores (12 combos, todos medium e high)
- Gemini (agy): gemini-4-neon, gemini-4-hydrogen
- Claude (claude CLI): claude-sonnet-5-5, claude-opus-5-5
- Codex (codex CLI): gpt-6.1-terra, gpt-6.2-sol
Grok fora (nem competidor, nem autor, nem juiz).

## Bancos de tarefas (100% NOVOS — não reaproveitar nada de tarefas/ da 1.0)
- Pasta: tarefas-v4/produtividade/ e tarefas-v4/programacao/<linguagem>/ (não tocar em tarefas/)
- Produtividade: 24 tarefas Python, mesmos TIPOS do banco antigo (01-funcao, 02-bug, 03-refatoracao... ver tarefas/), conteúdo novo. 8 por empresa.
- Programação: 36 tarefas = 9 por linguagem (Python, JavaScript/TypeScript, SQL, C#); 3 por empresa em cada linguagem.
  - Python: bug, feature em código existente, refatoração.
  - JS/TS: lógica assíncrona, API pequena em Node, manipulação de dados.
  - SQL: consultas (joins, agregação, window functions), otimização, migração de esquema (Postgres 17 e/ou SQLite).
  - C#: classe/serviço com testes xUnit (.NET 10), bug, refatoração OO.
- Tarefas simples e conceituais, feitas para caber em até 5 min para um bom modelo. Meta ~70-90% de acerto, >= 8 testes ocultos.
- Mesmo formato das antigas: enunciado.md, inicial/, referencia/, testes_ocultos/, rubrica.yaml, meta.yaml (autor, revisor, linguagem, trilha).
- Nenhum teste exige algo sem base no enunciado; sem testes frágeis (ver notas/prompt-endurecer.md e prompt-revisao-v2.md).

## Autores e revisão
- Autores (high): Claude = claude-opus-5-5; Codex = gpt-6.2-sol; Gemini = gemini-4-neon (agy).
- Cada tarefa revisada por outra empresa (Claude→revisa Codex, Codex→Gemini, Gemini→Claude).
- Cada modelo competidor pula as tarefas da própria empresa.
- Validação: referência 100% e inicial falha, rodando no Docker (imagens já baixadas; ver notas/ambiente-v4.md).

## Juízes (fora da disputa) — 2 por avaliação
- Juiz 1 = empresa neutra (nem autora nem solver); juiz 2 = empresa autora (nunca a do solver).
- Claude: claude-haiku-5-5 high; Codex: gpt-6.2-astra medium; Gemini: gemini-4-argon (esforço a decidir pela calibração, notas/calibracao-juizes-v4.md).

## Tempo e rankings
- Ranking A (oficial): limite 5 min para todas as tarefas.
- Ranking B ("com mais tempo", só botão no site): refaz timeouts com 10 min; 2ª tentativa vale 70% da nota de testes.
- 3 rankings: Produtividade, Programação, Geral = 60% programação + 40% produtividade. Empate técnico 0,30.

## Prazo
- Acelerado: terminar segunda 07/12 à tarde (ou antes). Gastar mais cota por dia se preciso.
- Site novo no estilo da 1.0 com os 3 rankings.
