# Tarefa: corrigir o fechamento de multas da biblioteca (mini-projeto Python, 4 arquivos)

O fechamento mensal de multas por atraso é um pequeno projeto em 4 módulos que se chamam em cadeia:
`registros.py` (lê o CSV) → `calendario.py` (prazos e atrasos) → `multas.py` (multa de uma devolução)
→ `fechamento.py` (soma por usuário, relatório e linha de comando). Os usuários reclamam de valores
errados: há **vários bugs espalhados pelos 4 arquivos**, inclusive na passagem de dados entre eles.
As docstrings, as constantes e as regras abaixo são a especificação e estão certas; o código é que
tem bugs. **Corrija os bugs** sem mudar nomes, assinaturas, constantes, formatos de retorno nem a
divisão em módulos. Dinheiro sempre em **centavos** (`int`). Só biblioteca padrão.

## Regras
1. **CSV** (`registros.ler_devolucoes(linhas)`): separador `;`, cabeçalho com `usuario`, `tipo`,
   `prevista`, `devolucao` em qualquer ordem (sem diferenciar maiúsculas). Datas `DD/MM/AAAA`
   (`ler_data("05/03/2024") == date(2024, 3, 5)`). `devolucao` vazia = pendente (`None`). Retorna
   tuplas `(usuario, tipo, prevista, devolucao)` na ordem do arquivo, com `usuario` normalizado por
   `normalizar_usuario` (sem espaços nas pontas, espaços internos repetidos reduzidos a um, minúsculas:
   `"  Ana   LIMA "` → `"ana lima"`) e `tipo` em minúsculas. Erros → `ErroRegistro` (subclasse de
   `ValueError`) com `linha` 1-based (cabeçalho = 1).
2. **Feriados** (`calendario.ler_feriados(linhas)`): uma data ISO por linha; tudo a partir de `#` é
   comentário (inclusive no fim da linha); linhas vazias ignoradas.
3. **Prazo efetivo**: data prevista que não é dia útil (sábado, domingo ou feriado) é adiada para o
   **primeiro** dia útil seguinte (sexta feriado → segunda; segunda também feriado → terça).
   Atraso = dias corridos entre o prazo efetivo e a devolução (0 se devolveu até o prazo, inclusive).
4. **Multa** (`multas.calcular_multa`): carência efetiva = o **maior** entre `carencia_dias` e
   `CARENCIA_MINIMA` do tipo; atraso até a carência efetiva (inclusive) → 0; acima → **todos** os dias
   × `VALOR_DIARIO[tipo]`, limitado a `DIAS_TETO` × valor diário **do próprio tipo**. Erros: ver docstring.
5. **Reincidência** (`fechamento.resumo_multas`): na ordem da lista, da 3ª devolução **com multa** de um
   mesmo usuário em diante, a multa daquela devolução (já com teto) passa por `multas.com_acrescimo`
   (+15%, acréscimo arredondado **para cima** ao centavo). Devoluções sem multa, pendentes e os saldos
   iniciais (`totais`) não contam. Os mesmos `feriados` valem para todas as devoluções. `totais` não é
   modificado; o retorno é um dict novo só com totais > 0.
6. **Relatório** (`fechamento.montar_relatorio(resumo, pendentes)`): `{"usuarios": [...], "dispensados": [...],
   "total_geral": int, "pendentes": int}`. Usuário com total `>= VALOR_MINIMO_COBRANCA` vai para
   `usuarios` (`{"usuario", "total", "total_fmt"}`, total decrescente, empate por nome crescente); abaixo
   disso vai para `dispensados` (nomes em ordem crescente). `total_geral` soma só `usuarios`.
   `formatar_reais(123456)` → `"R$ 1.234,56"`; `formatar_reais(5)` → `"R$ 0,05"`.
7. **Saldos** (`fechamento.ler_saldos(texto)`): JSON `{usuario: centavos}`; chaves normalizadas como
   em `registros` (as que coincidem são somadas); não-objeto ou valor que não é `int >= 0` → `ValueError`.
8. **CLI**: `python fechamento.py DEVOLUCOES.csv [--feriados ARQ] [--carencia N] [--saldos ARQ.json]`
   imprime o relatório em JSON (código 0). Arquivo inexistente ou `ValueError` em qualquer etapa →
   mensagem no stderr (com `linha N` quando o erro vier de uma linha), nada no stdout, código **2**.
