type Versao = {
    id: string;
    canal: string;
    versao: number;
    estado: 'pago' | 'pendente' | 'cancelado';
    centavos: number;
};

type Resumo = { canal: string; pedidos: number; centavos: number };

export function resumirVendas(versoes: readonly Versao[]): Resumo[] {
    const vigentes = new Map<string, Versao>();
    for (const registro of versoes) {
        const anterior = vigentes.get(registro.id);
        if (!anterior || registro.versao >= anterior.versao) vigentes.set(registro.id, registro);
    }

    const canais = new Map<string, Resumo>();
    for (const registro of vigentes.values()) {
        if (registro.estado !== 'pago') continue;
        const resumo = canais.get(registro.canal) ?? { canal: registro.canal, pedidos: 0, centavos: 0 };
        resumo.pedidos++;
        resumo.centavos += registro.centavos;
        canais.set(registro.canal, resumo);
    }

    return [...canais.values()].sort((a, b) =>
        b.centavos - a.centavos || (a.canal < b.canal ? -1 : a.canal > b.canal ? 1 : 0)
    );
}
