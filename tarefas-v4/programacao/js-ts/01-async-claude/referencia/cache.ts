// Cache das previsões bem-sucedidas, com validade e desconto do tempo decorrido.

export class CachePrevisoes {
  private entradas = new Map<string, { minutos: number; quando: number }>();
  private validadeMs: number;
  private agora: () => number;

  constructor(validadeMs: number, agora: () => number = Date.now) {
    if (!Number.isFinite(validadeMs) || validadeMs < 0) throw new RangeError("validadeMs deve ser >= 0");
    this.validadeMs = validadeMs;
    this.agora = agora;
  }

  // Chave = parada sem espaços nas pontas.
  guardar(parada: string, minutos: number): void {
    this.entradas.set(parada.trim(), { minutos, quando: this.agora() });
  }

  // Minutos restantes se a entrada tem menos de validadeMs: max(0, minutos - minutos inteiros
  // decorridos desde que foi guardada). Expirada ou ausente -> undefined (e é descartada).
  obter(parada: string): number | undefined {
    const chave = parada.trim();
    const entrada = this.entradas.get(chave);
    if (entrada === undefined) return undefined;
    const decorrido = this.agora() - entrada.quando;
    if (decorrido >= this.validadeMs) {
      this.entradas.delete(chave);
      return undefined;
    }
    return Math.max(0, entrada.minutos - Math.floor(decorrido / 60000));
  }

  get tamanho(): number {
    return this.entradas.size;
  }
}
