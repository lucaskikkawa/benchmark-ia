# Pipeline de coleta de sensores

Entregue cliente_http.py, normalizador.py, agregador.py e coletor_sensores.py. Use a biblioteca padrão e o ServidorSensores simulado em servidor_sensores.py. Preserve esse arquivo.

## cliente_http.py

- ErroApi(mensagem,status_code=None) estende Exception e expõe status_code. ContextoAuth é dataclass com ja_renovou=False. ClienteHttp(servidor,token,*,renovar_token=None,max_tentativas=3,backoff_base=0.1,sleep_fn=time.sleep) exige token string não branca, tentativas inteiras >=1 e backoff finito positivo. Argumento inválido levanta ValueError. Números excluem bool.
- requisitar(metodo,rota,*,params=None,headers_extras=None,aceitar_304=False,contexto_auth=None) envia Authorization Bearer mais os cabeçalhos extras. Retorna RespostaHttp em 2xx ou 304 autorizado. Em 401, renove uma vez por contexto, marcando ja_renovou e contando a chamada antes de renovar. Token válido persiste. Repita imediatamente sem consumir tentativa transitória. Renovação ausente, repetida, inválida ou com exceção gera ErroApi(…,401) e preserva token.
- ErroConexao, 429 e 5xx consomem tentativas. Antes de repetir chame sleep_fn com backoff_base * 2**(tentativa-1). Em 429/503, prefira Retry-After finito >=0, com nome insensível a caixa. Ao esgotar, gere ErroApi com status HTTP ou None em falha de conexão. Outros status (inclusive 304 não autorizado) falham imediatamente com o status.
- coletar_paginado(rota,*,params_base=None,max_paginas=None,contexto_auth=None) valida rota iniciada por / e limite None ou inteiro >=1 antes de GET. Use um contexto para todas as páginas. Copie parâmetros, omitindo cursor na primeira. Acumule dados["itens"] (lista em dict). Cursor ausente, None ou vazio encerra. Payload inválido, cursor repetido ou próximo cursor após o limite gera ErroApi com status None, sem retentar.
- obter_metricas() copia requisicoes, retentativas e renovacoes_token. Conte chamadas ao servidor, repetições transitórias e chamadas a renovar_token respectivamente.

## normalizador.py

- normalizar_estacao_id(estacao_id) aplica NFC, trim, colapso de espaços e casefold. Não string, vazio ou / gera ValueError. validar_timestamp_utc(valor,nome="timestamp") apara e exige calendário válido e formato AAAA-MM-DDTHH:MM:SSZ. validar_janela_utc(desde,ate) devolve extremos normalizados, permitindo None e exigindo desde < ate quando ambos presentes. deduplicar_estacoes(estacoes) exige lista, valida tudo e remove duplicatas normalizadas em O(n), mantendo a ordem.
- processar_leituras(itens,*,desde=None,ate=None,deduplicar=False) valida a janela com ValueError e exige lista de dicts com ErroDadosLeitura(Exception). Filtre primeiro pela janela semiaberta. Timestamp ausente ou None passa. Timestamp inválido quando há filtro gera ErroDadosLeitura.
- Elimine duplicatas em O(n) quando pedido, na posição da primeira ocorrência. Use id não nulo ou, na ausência, par sensor e timestamp aparado quando ambos não nulos. Chaves simples e compostas são distintas. Normalize textos de id/sensor com NFC, colapso e casefold. Preserve itens sem chave. Vence maior (versao, timestamp aparado, índice), com versão padrão 0 se não int ou bool e timestamp padrão vazio.

## agregador.py

- resumir_leituras_decimal(estacao_id,leituras) exige ID já normalizado e lista (ValueError), itens dict e valores finitos int/float/Decimal sem bool (ErroDadosLeitura). Ignore valor ausente/None. Converta com Decimal(str(v)) ou preserve Decimal.
- Retorne estacao_id, total_leituras, leituras_validas, soma, media, mediana, minimo e maximo. Sem válidas, soma=0.0 e demais estatísticas None. Retorne floats a duas casas, HALF_EVEN na mediana exata e HALF_UP nas demais.

## coletor_sensores.py

- ColetorSensores usa o construtor de ClienteHttp e reexporta ErroApi. Valide todos os argumentos antes de I/O ou métricas/cache. Propague ErroApi e converta ErroDadosLeitura em ErroApi com status None. obter_metricas() copia as três métricas do cliente e cache_hits_304.
- coletar_leituras(estacao_id,limite_por_pagina=50,*,desde=None,ate=None,deduplicar=False,max_paginas=None) usa /estacoes/{id normalizado}/leituras, limite inteiro >=1 e extremos normalizados quando presentes, e processa o retorno paginado. resumir_leituras tem mesmos parâmetros com deduplicar=True e agrega as leituras.
- obter_resumo_estacao(estacao_id) faz GET em /estacoes/{id}/resumo, aceita 304 e envia If-None-Match se houver cache. No 304 exige cache (senão ErroApi com 304), conta acerto e devolve cópia profunda. No 200, exige dict (senão ErroApi com status None), salva cópia com ETag não branco ou apaga a entrada antiga e devolve cópia profunda. Nomes de cabeçalho ignoram caixa. Falha preserva o cache anterior.
- coletar_resumos_em_lote(estacoes,*,ignorar_erros=False,transacional=False) rejeita ambas flags verdadeiras. Valide e deduplique tudo antes de consultar. Retorne mapa em ordem de consulta com um contexto de autenticação. Se ignorar erros, omita falhas exceto 401/403. Se transacional, restaure todo o cache anterior em qualquer ErroApi e propague-o.
