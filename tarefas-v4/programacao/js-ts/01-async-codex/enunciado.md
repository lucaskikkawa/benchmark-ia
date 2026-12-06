# Processe cotações com concorrência e prazo

Implemente e exporte `executarFila(itens, executar, opcoes)` em `fila.ts` para Node 24 com TypeScript apagável. `itens` é uma lista de strings; cada posição representa uma cotação independente, inclusive quando duas strings são iguais. `executar(item, sinal)` recebe um `AbortSignal` novo a cada tentativa e retorna uma promessa de string, que pode rejeitar. Trate também exceção síncrona como falha da tentativa.

`opcoes` contém três inteiros positivos: `concorrencia` (máximo de itens em andamento), `tentativas` (máximo total por item, incluindo a primeira) e `timeoutMs` (prazo de cada tentativa). Inicie itens novos na ordem de entrada quando houver vaga. Cada item mantém sua vaga até ter sucesso ou esgotar suas tentativas. Repita imediatamente após qualquer falha ou prazo vencido, se ainda houver tentativas. Erros de um item não interrompem os demais.

O relógio opcional `opcoes.relogio` tem o método `agendar(fn: () => void, ms: number): () => void`. Ele agenda `fn` para o fim do prazo e devolve uma função que cancela o agendamento. Sem relógio injetado, use os temporizadores do Node. Cancele o agendamento quando a tentativa terminar antes do prazo. No vencimento, aborte o sinal, descarte qualquer conclusão posterior da tentativa e prossiga mesmo que o executor não coopere.

Retorne uma promessa de lista na ordem original. Cada posição deve conter `{estado: 'ok', valor: string}` em caso de sucesso ou `{estado: 'erro', motivo: 'falha' | 'timeout'}` conforme o resultado da última tentativa quando esgotar as tentativas. Uma fila vazia resolve com `[]`.
