# Corrija o fechamento de boletins da turma

Corrija os três arquivos fornecidos, mantendo as assinaturas e padrões do código inicial. `leitor.py` agrupa as linhas do CSV, `boletim.py` avalia cada aluno e `fechamento.py` usa esses resultados para gerar o relatório e o JSON da CLI. Use a biblioteca padrão.

## `leitor.py` — CSV e agrupamento

1. `normalizar_texto` aplica NFC e `" ".join(texto.split())`. Entrada não textual ou resultado vazio levanta `ValueError`. `carregar_turma` lê CSV UTF-8 com BOM opcional. Ignore registros sem conteúdo. Após aparar espaços de cada coluna do cabeçalho, exija esta ordem (cabeçalho ausente ou incorreto dá `ValueError`):

   ```text
   aluno,presencas,total_aulas,faltas_abonadas,nota_recuperacao,codigo,nota,peso,obrigatoria,dias_atraso
   ```

2. Cada registro de dados tem dez campos. Os de presença, aulas, abonos e atraso são inteiros decimais. Abonos e atraso vazios valem zero. Nota, peso e recuperação são `float` finitos, com recuperação vazia igual a `None`. Após trim e casefold, obrigatória aceita `true/1/sim` ou `false/0/nao/não/vazio`. Formato inválido levanta `ValueError`.
3. Agrupe pelo nome normalizado em casefold, mantendo a primeira grafia normalizada e a ordem de chegada dos alunos e avaliações. Metadados (presenças, aulas, abonos, recuperação) devem coincidir após conversão. Normalize também códigos e rejeite repetidos pelo casefold dentro de um aluno. Retorne a lista de dicionários com `aluno, presencas, total_aulas, faltas_abonadas, nota_recuperacao, avaliacoes`. Cada avaliação tem `codigo, nota, peso, obrigatoria, dias_atraso`. Só cabeçalho retorna `[]`.

## `boletim.py` — avaliação individual

4. `avaliar_aluno` mantém as entradas intactas e tem custo linear nas avaliações. Exija uma lista não vazia de dicionários com nota em [0,10], peso não negativo e soma de pesos positiva. Violações levantam `ValueError`. Exija números finitos (`int` ou `float`, exceto `bool`), `total_aulas` inteiro positivo, `presencas` entre zero e total e `faltas_abonadas` entre zero e as faltas, ambos inteiros. Recuperação e teto são `None` ou notas válidas. Exija flags booleanas. Cada avaliação pode ter `obrigatoria=False`, `recuperavel=True`, `dias_atraso=0` (inteiro não negativo), `penalidade_atraso_dia=0.5` (não negativa) e `codigo=None` (se informado, normalizado e único em casefold).
5. Use `Decimal(str(valor))` e o modo `half_up` ou `half_even`, com `ValueError` para outro modo. A nota efetiva é `max(0, nota - dias_atraso * penalidade)`, sem arredondamento. Calcule frequência real com presenças e frequência final com presenças mais abonos. Divida pelo total de aulas, multiplique por 100 e arredonde a duas casas **antes** de comparar.
6. Se houver descarte, retire uma avaliação não obrigatória com peso positivo sem zerar a soma dos pesos. Escolha por menor nota efetiva, maior peso e menor índice. A média ponderada, antes ou após recuperação, é arredondada a uma casa e então recebe bônus de 0,5 (teto 10) se ele foi solicitado, a frequência real atingiu 95% e nenhuma avaliação restante tem atraso. Há pendência se alguma obrigatória restante tem nota efetiva abaixo de 3.
7. Frequência abaixo de 75% dá `reprovado_falta`. Caso contrário, média inicial de pelo menos 7 sem pendência dá `aprovado`. Sem nota de recuperação, os demais ficam em `recuperacao` se a média inicial atingir 5 e em `reprovado_nota` se não atingir.
8. Nos demais casos com nota de recuperação, escolha uma pendência obrigatória recuperável (mesmo peso zero) ou, **sem pendências**, uma avaliação recuperável com peso positivo. Use a ordem do descarte. Substitua somente se a nova nota superar a efetiva, sem reaplicar atraso. Aplique o teto à média recalculada (arredonde o teto a uma casa), sem reduzir abaixo da inicial. Sem substituição, mantenha a média inicial. Média final de pelo menos 6 sem pendência final dá `aprovado_recuperacao`, senão `reprovado_nota`. Retorne `media_inicial, media_final, frequencia` (floats), `situacao` e os booleanos `bonus_aplicado, recuperacao_aplicada` (este indica substituição).

## `fechamento.py` — relatório e CLI

9. `fechar_turma` valida o modo mesmo sem alunos e passa as opções ao motor. Retorne `{"alunos": [...], "resumo": {...}}`. Junte `aluno` a cada resultado e ordene por média final e frequência decrescentes, depois por `(aluno.casefold(), aluno)` crescente. No resumo, inclua `total_alunos`, `contagem_situacoes` com as cinco chaves, `media_turma` (média das finais) e `taxa_aprovacao` (percentual de aprovados diretos ou por recuperação), ambas a duas casas no modo escolhido ou `None` se vazio. `destaque` é o primeiro aprovado com o mesmo ranking, mas inserindo bônus verdadeiro antes do desempate por nome. Sem eleito, use `None`.
10. `python fechamento.py arquivo.csv [--descartar-menor] [--bonus] [--teto-recuperacao FLOAT] [--arredondamento half_up|half_even] [--saida ARQUIVO.json]`. A CLI retorna 0 e imprime JSON UTF-8 com caracteres não ASCII preservados ou grava em `--saida` com stdout vazio. `ValueError` ou `OSError` produz diagnóstico em stderr e saída 1.
