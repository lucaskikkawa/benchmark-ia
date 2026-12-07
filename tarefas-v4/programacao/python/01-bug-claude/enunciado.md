# Tarefa: corrigir o painel de partidas de ônibus (mini-projeto Python, 4 módulos)

O painel das próximas partidas de várias linhas de ônibus é um projeto em 4 módulos encadeados:
`relogio.py` (horários ↔ minutos) → `grade.py` (lê a grade e os cancelamentos) → `consultas.py`
(próximas, espera, intervalo) → `painel.py` (monta o painel e a CLI). Há **vários bugs espalhados
pelos 4 arquivos**, inclusive na passagem de dados entre eles. As docstrings e as regras abaixo são
a especificação e estão certas. **Corrija os bugs** sem mudar nomes, assinaturas, formatos nem a
divisão em módulos. Só biblioteca padrão; não modifique as estruturas recebidas.

## Regras
1. **Horário** (`relogio.para_minutos`): `"H:MM"` ou `"HH:MM"`, hora 0–23, minuto 00–59, só dígitos
   ASCII, espaços nas pontas ignorados; senão `ValueError` (`"24:00"` é inválido).
   `formatar(m)` → sempre `"HH:MM"` (`425` → `"07:05"`). A grade se repete todo dia:
   `adiante(de, ate)` = minutos andando para a frente com volta pela meia-noite.
2. **Grade** (`grade.ler_grade`): linhas `"<codigo>: item item ..."`; tudo a partir de `#` é
   comentário (também no fim da linha); linhas vazias ignoradas. Código sem espaços nas pontas e
   em **maiúsculas** (`l10` = `L10`); o mesmo código em várias linhas junta os horários; horários
   **distintos** e em ordem. Item = `"HH:MM"` ou série `"HH:MM-HH:MM/P"` (`expandir`): de início a
   cada `P` minutos no intervalo **semiaberto** `[início, fim)`, que pode atravessar a meia-noite.
   Erro → `ErroGrade` (subclasse de `ValueError`) com `linha` 1-based e `"linha N"` na mensagem.
3. **Cancelamentos** (`ler_cancelamentos` + `aplicar_cancelamentos`): linhas `"<codigo> HH:MM"`
   (código em maiúsculas; `*` = todas as linhas). `aplicar_cancelamentos` devolve uma grade **nova**
   sem esses horários (a recebida não muda); linha sem horários continua, com lista vazia.
4. **Consultas** (sobre minutos distintos e ordenados): `proximas(minutos, agora, n=3)` — até `n`
   partidas a partir de `agora` (inclusive), com volta pela meia-noite, cada uma no máximo uma vez;
   `n` não `int` (ou `bool`) → `TypeError`, `n < 0` → `ValueError`. `espera(minutos, agora)` —
   minutos até a próxima (0 se em `agora`), com volta; `None` sem partidas. `entre(minutos, ini, fim)`
   — partidas em `[ini, fim)` (atravessa a meia-noite se `fim < ini`; `ini == fim` → `[]`), em ordem a
   partir de `ini`. `intervalo_medio(minutos, ini, fim)` — média dos intervalos consecutivos de
   `entre` (com volta), `Decimal` com 1 casa e `ROUND_HALF_UP` (`10.25` → `10.3`); < 2 partidas → `None`.
5. **Painel** (`painel.montar_painel(grade, agora, n=3, janela=None)`): um item por linha
   `{"linha", "proximas": ["HH:MM", ...], "espera"}` (+ `"intervalo_medio"`: str ou `None` se houver
   janela `(ini, fim)`), ordenados por espera crescente, linhas **sem partidas no fim**, empate pelo
   código. `para_texto(painel)`: uma linha por item, `"<linha>: HH:MM HH:MM (em <espera> min)"` ou
   `"<linha>: sem partidas"`, cada uma terminada em `"\n"`.
6. **CLI**: `python painel.py GRADE --agora HH:MM [--n N] [--cancelamentos ARQ] [--janela HH:MM-HH:MM]
   [--formato json|texto]` lê os arquivos em UTF-8 (BOM opcional), aplica os cancelamentos à grade antes de montar o painel e imprime o JSON
   (padrão) ou o texto; código 0. Arquivo inexistente ou `ValueError` em qualquer etapa → mensagem no
   stderr, nada no stdout, código **2**.
