type Relogio = { agendar(fn: () => void, ms: number): () => void };
type Executar = (item: string, sinal: AbortSignal) => Promise<string>;
type Opcoes = { concorrencia: number; tentativas: number; timeoutMs: number; relogio?: Relogio };
type Resultado = { estado: 'ok'; valor: string } | { estado: 'erro'; motivo: 'falha' | 'timeout' };

const relogioPadrao: Relogio = {
    agendar(fn, ms) {
        const id = setTimeout(fn, ms);
        return () => clearTimeout(id);
    },
};

const PRAZO_VENCIDO = Symbol('prazo vencido');

async function tentar(item: string, executar: Executar, relogio: Relogio, timeoutMs: number) {
    const controlador = new AbortController();
    let cancelar!: () => void;
    const prazo = new Promise<never>((_, rejeitar) => {
        cancelar = relogio.agendar(() => {
            rejeitar(PRAZO_VENCIDO);
            controlador.abort();
        }, timeoutMs);
    });

    try {
        const tarefa = Promise.resolve().then(() => executar(item, controlador.signal));
        return await Promise.race([prazo, tarefa]);
    } finally {
        cancelar();
    }
}

export async function executarFila(itens: readonly string[], executar: Executar, opcoes: Opcoes): Promise<Resultado[]> {
    const resultados: Resultado[] = new Array(itens.length);
    const relogio = opcoes.relogio ?? relogioPadrao;
    let proximo = 0;

    async function consumir() {
        while (proximo < itens.length) {
            const indice = proximo++;
            for (let tentativa = 1; tentativa <= opcoes.tentativas; tentativa++) {
                try {
                    const valor = await tentar(itens[indice], executar, relogio, opcoes.timeoutMs);
                    resultados[indice] = { estado: 'ok', valor };
                    break;
                } catch (erro) {
                    if (tentativa === opcoes.tentativas) {
                        resultados[indice] = { estado: 'erro', motivo: erro === PRAZO_VENCIDO ? 'timeout' : 'falha' };
                    }
                }
            }
        }
    }

    await Promise.all(Array.from({ length: Math.min(opcoes.concorrencia, itens.length) }, consumir));
    return resultados;
}
