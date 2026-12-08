import type { Relogio } from './opcoes.ts';

export type Executar = (item: string, sinal: AbortSignal, numero: number) => Promise<string>;
export type Resultado =
    { estado: 'ok'; valor: string } |
    { estado: 'erro'; motivo: 'falha' | 'timeout' | 'cancelado' };

export type Tentativa =
    { estado: 'ok'; valor: string } |
    { estado: 'erro'; motivo: 'falha' | 'timeout' | 'cancelado'; definitiva: boolean };

export const relogioPadrao: Relogio = {
    agendar(fn, ms) {
        const id = setTimeout(fn, ms);
        return () => clearTimeout(id);
    },
};

function falha(erro: unknown): Tentativa {
    return {
        estado: 'erro',
        motivo: 'falha',
        definitiva: erro instanceof Error && erro.name === 'NaoRepetir',
    };
}


const cancelada: Tentativa = { estado: 'erro', motivo: 'cancelado', definitiva: true };

export async function tentar(
    item: string,
    executar: Executar,
    relogio: Relogio,
    timeoutMs: number,
    numero: number,
    cancelamento?: AbortSignal,
): Promise<Tentativa> {
    if (cancelamento?.aborted) return { ...cancelada };

    const controle = new AbortController();
    let cancelarTimer!: () => void;
    let aoAbortar!: () => void;
    const resultado = new Promise<Tentativa>(resolve => {
        cancelarTimer = relogio.agendar(() => {
            resolve({ estado: 'erro', motivo: 'timeout', definitiva: false });
            controle.abort();
        }, timeoutMs);

        aoAbortar = () => {
            resolve({ ...cancelada });
            controle.abort();
        };
        cancelamento?.addEventListener('abort', aoAbortar, { once: true });

        try {
            void Promise.resolve(executar(item, controle.signal, numero)).then(
                valor => resolve({ estado: 'ok', valor }),
                erro => resolve(falha(erro)),
            );
        } catch (erro) {
            resolve(falha(erro));
        }
    });

    try {
        return await resultado;
    } finally {
        cancelarTimer();
        cancelamento?.removeEventListener('abort', aoAbortar);
    }
}

export async function pausar(relogio: Relogio, ms: number, cancelamento?: AbortSignal): Promise<void> {
    if (ms === 0 || cancelamento?.aborted) return;

    let cancelarTimer!: () => void;
    let aoAbortar!: () => void;
    const espera = new Promise<void>(resolve => {
        cancelarTimer = relogio.agendar(resolve, ms);
        aoAbortar = resolve;
        cancelamento?.addEventListener('abort', aoAbortar, { once: true });
    });
    try {
        await espera;
    } finally {
        cancelarTimer();
        cancelamento?.removeEventListener('abort', aoAbortar);
    }
}
