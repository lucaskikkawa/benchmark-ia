// Relógio virtual: dormir(ms) só resolve quando o agendador avança o tempo.
export class RelogioFalso {
  agora = 0;
  private timers: { quando: number; seq: number; resolver: () => void }[] = [];
  private seq = 0;

  dormir(ms: number): Promise<void> {
    return new Promise((resolver) => {
      this.timers.push({ quando: this.agora + ms, seq: this.seq++, resolver });
    });
  }

  pendentes(): number {
    return this.timers.length;
  }

  // Dispara todos os timers pendentes em ordem (para encerrar o que ficou para trás).
  async esvaziar(): Promise<void> {
    while (this.timers.length > 0) {
      this.timers.sort((a, b) => a.quando - b.quando || a.seq - b.seq);
      const t = this.timers.shift()!;
      this.agora = Math.max(this.agora, t.quando);
      t.resolver();
      await new Promise((r) => setImmediate(r));
    }
  }

  // Roda `promessa` até ela terminar, avançando o tempo virtual quando tudo estiver parado.
  async executar<T>(promessa: Promise<T>, limite = 100000): Promise<T> {
    let pronto = false;
    let valor: T;
    let erro: unknown;
    let falhou = false;
    promessa.then((v) => { pronto = true; valor = v; }, (e) => { pronto = true; falhou = true; erro = e; });
    for (let passo = 0; passo < limite; passo++) {
      await new Promise((r) => setImmediate(r));
      if (pronto) break;
      if (this.timers.length === 0) {
        await new Promise((r) => setImmediate(r));
        if (pronto) break;
        throw new Error("bloqueado: nada pendente no relógio e a promessa não terminou");
      }
      this.timers.sort((a, b) => a.quando - b.quando || a.seq - b.seq);
      const t = this.timers.shift()!;
      this.agora = Math.max(this.agora, t.quando);
      t.resolver();
    }
    if (!pronto) throw new Error("limite de passos");
    if (falhou) throw erro;
    return valor!;
  }
}
