using Solucao;

namespace Testes;

public class MiniProjetoTestes
{
    private static readonly DateTime D = new(2026, 3, 10, 7, 0, 0);

    // ---------------------------------------------------------------- etapa: Tarifario

    [Fact]
    public void TarifarioMadrugadaSoAteAs5()
    {
        var casos = new (int H, int M, int S, Modal Modal, decimal Esperado)[]
        {
            (0, 0, 0, Modal.Onibus, 4.01m), (4, 59, 59, Modal.Metro, 4.68m), (5, 0, 0, Modal.Onibus, 4.45m),
            (5, 30, 0, Modal.Metro, 5.20m), (23, 59, 59, Modal.Onibus, 4.45m),
        };
        foreach (var (h, m, s, modal, esperado) in casos)
            Assert.Equal(esperado, Tarifario.TarifaCheia(modal, new DateTime(2026, 1, 1, h, m, s)));
        Assert.Equal(4.45m, Tarifario.Tarifa(Modal.Onibus));
        Assert.Equal(5.20m, Tarifario.Tarifa(Modal.Metro));
    }

    [Fact]
    public void TarifarioAplicarTipo()
    {
        Assert.Equal(2.23m, Tarifario.AplicarTipo(4.45m, TipoCartao.Estudante, 0));   // 2,225 -> 2,23
        Assert.Equal(2.01m, Tarifario.AplicarTipo(4.01m, TipoCartao.Estudante, 3));   // 2,005 -> 2,01
        Assert.Equal(0.38m, Tarifario.AplicarTipo(0.75m, TipoCartao.Estudante, 1));   // 0,375 -> 0,38
        Assert.Equal(4.45m, Tarifario.AplicarTipo(4.45m, TipoCartao.Estudante, 4));
        Assert.Equal(0m, Tarifario.AplicarTipo(5.20m, TipoCartao.Idoso, 0));
        Assert.Equal(5.20m, Tarifario.AplicarTipo(5.20m, TipoCartao.Comum, 9));
    }

    // ---------------------------------------------------------------- etapa: Faturamento (transações fixas)

    private static readonly Transacao[] Extrato =
    {
        new(new DateTime(2026, 2, 28, 23, 55, 0), "recarga", 50m),
        new(new DateTime(2026, 2, 28, 23, 58, 0), "passagem Onibus", -4.45m),
        new(new DateTime(2026, 3, 1, 0, 5, 0), "estorno", 4.45m),
        new(new DateTime(2026, 3, 1, 8, 0, 0), "passagem Metro", -5.20m),
        new(new DateTime(2026, 3, 1, 8, 30, 0), "passagem Onibus", 0m),
        new(new DateTime(2026, 3, 2, 9, 0, 0), "recarga", 20m),
        new(new DateTime(2026, 3, 2, 9, 1, 0), "passagem Onibus", -2.23m),
        new(new DateTime(2025, 3, 2, 9, 1, 0), "passagem Onibus", -4.45m),
    };

    [Fact]
    public void FaturamentoResumoContaCadaTransacaoNoSeuMes()
    {
        Assert.Equal(new ResumoMensal(3, 2.98m, 4.45m, 20m), Faturamento.Resumo(Extrato, 2026, 3));
        Assert.Equal(new ResumoMensal(1, 4.45m, 0m, 50m), Faturamento.Resumo(Extrato, 2026, 2));
        Assert.Equal(new ResumoMensal(0, 0m, 0m, 0m), Faturamento.Resumo(Extrato, 2026, 4));
    }

    [Fact]
    public void FaturamentoMesInvalido()
    {
        foreach (var mes in new[] { 0, 13, -1 })
            Assert.Throws<ArgumentOutOfRangeException>(() => Faturamento.Resumo(Extrato, 2026, mes));
    }

    // ---------------------------------------------------------------- integração: Central

    private static Central NovaCentral(params (string Numero, TipoCartao Tipo, decimal Saldo)[] cartoes)
    {
        var central = new Central();
        foreach (var (numero, tipo, saldo) in cartoes)
        {
            var c = central.Emitir(numero, tipo);
            if (saldo > 0) c.Recarregar(saldo, D.AddDays(-20));
        }
        return central;
    }

    [Fact]
    public void CentralNormalizaNumeroEImpedeDuplicado()
    {
        var central = NovaCentral((" 001 ", TipoCartao.Comum, 10m));
        Assert.Equal("001", central.Cartao("001").Numero);
        Assert.Same(central.Cartao(" 001"), central.Cartao("001  "));
        Assert.Throws<InvalidOperationException>(() => central.Emitir("001", TipoCartao.Idoso));
        Assert.Throws<KeyNotFoundException>(() => central.Cartao("002"));
        Assert.Throws<KeyNotFoundException>(() => central.Passar("002", Modal.Onibus, D));
        Assert.ThrowsAny<ArgumentException>(() => central.Emitir("  ", TipoCartao.Comum));
    }

    [Fact]
    public void CentralTraduzErrosDaPassagem()
    {
        var central = NovaCentral(("1", TipoCartao.Comum, 6m));
        Assert.Equal(new ResultadoPassagem(true, 4.45m, null), central.Passar("1", Modal.Onibus, D));
        Assert.Equal(new ResultadoPassagem(false, 0m, "invalida"), central.Passar("1", Modal.Metro, D.AddMinutes(-1)));
        Assert.Equal(new ResultadoPassagem(false, 0m, "recusada"), central.Passar("1", Modal.Onibus, D.AddSeconds(30)));
        Assert.Equal(new ResultadoPassagem(true, 0.75m, null), central.Passar(" 1", Modal.Metro, D.AddMinutes(5)));
        Assert.Equal(new ResultadoPassagem(false, 0m, "recusada"), central.Passar("1", Modal.Metro, D.AddHours(5)));
        Assert.Equal(0.80m, central.Cartao("1").Saldo);
    }

    [Fact]
    public void CentralRelatorioIncluiTodosOsCartoes()
    {
        var central = NovaCentral(("B", TipoCartao.Comum, 50m), ("A", TipoCartao.Comum, 50m), ("C", TipoCartao.Idoso, 0m),
                                  ("D", TipoCartao.Comum, 50m));
        central.Passar("B", Modal.Onibus, D);
        central.Passar("A", Modal.Onibus, D);
        central.Passar("D", Modal.Metro, D);
        central.Passar("C", Modal.Metro, D);
        Assert.Equal(new[] { ("D", 5.20m), ("A", 4.45m), ("B", 4.45m), ("C", 0m) }, central.RelatorioMes(2026, 3));
        Assert.Equal(new[] { ("A", 0m), ("B", 0m), ("C", 0m), ("D", 0m) }, central.RelatorioMes(2026, 4));
    }

    [Fact]
    public void CentralTotalPorTipoComMadrugadaEstudanteEIntegracao()
    {
        var central = NovaCentral(("e", TipoCartao.Estudante, 100m), ("c", TipoCartao.Comum, 100m), ("i", TipoCartao.Idoso, 0m));
        var madrugada = new DateTime(2026, 3, 3, 4, 30, 0);
        central.Passar("e", Modal.Onibus, madrugada);                 // 4,01 -> 2,01 (estudante)
        central.Passar("e", Modal.Metro, madrugada.AddMinutes(30));   // integração 0,75 -> 0,38
        central.Passar("c", Modal.Onibus, madrugada.AddMinutes(31));  // 5h01: tarifa cheia 4,45
        central.Passar("c", Modal.Onibus, madrugada.AddMinutes(50));  // mesmo modal: não integra, 4,45
        central.Passar("i", Modal.Metro, madrugada);
        var total = central.TotalPorTipo(2026, 3);
        Assert.Equal(3, total.Count);
        Assert.Equal(2.39m, total[TipoCartao.Estudante]);
        Assert.Equal(8.90m, total[TipoCartao.Comum]);
        Assert.Equal(0m, total[TipoCartao.Idoso]);
    }

    [Fact]
    public void CentralEstornoVoltaEstadoEFaturamento()
    {
        var central = NovaCentral(("1", TipoCartao.Comum, 30m));
        var c = central.Cartao("1");
        central.Passar("1", Modal.Onibus, D);                        // cheia 4,45
        central.Passar("1", Modal.Metro, D.AddMinutes(10));          // integração 0,75
        Assert.Equal(0.75m, c.EstornarUltimaPassagem(D.AddMinutes(15)));
        // integração volta a valer: nova passagem de metrô ainda integra
        Assert.Equal(new ResultadoPassagem(true, 0.75m, null), central.Passar("1", Modal.Metro, D.AddMinutes(20)));
        Assert.Equal(new[] { ("1", 5.20m) }, central.RelatorioMes(2026, 3));
        Assert.Equal(new ResumoMensal(3, 5.20m, 0.75m, 0m), Faturamento.Resumo(c.Extrato, 2026, 3));
    }

    [Fact]
    public void CentralRecargaNoLimiteEExtratoIndependente()
    {
        var central = NovaCentral(("1", TipoCartao.Comum, 290m));
        var c = central.Cartao("1");
        var antes = c.Extrato;
        Assert.Throws<InvalidOperationException>(() => c.Recarregar(20m, D));
        c.Recarregar(10m, D);
        central.Passar("1", Modal.Onibus, D.AddMinutes(1));
        Assert.Single(antes);
        Assert.Equal(3, c.Extrato.Count);
        Assert.Equal(295.55m, c.Saldo);
    }

    [Fact]
    public void CentralEstudanteQuatroDescontosPorDiaComPassagensGratis()
    {
        var central = NovaCentral(("e", TipoCartao.Estudante, 100m));
        var t = new DateTime(2026, 3, 5, 6, 0, 0);
        var cobrados = new List<decimal>();
        // ônibus (cheia), metrô (integra 0,75), ônibus (cheia), metrô (integra), ônibus (5ª do dia: sem desconto)
        foreach (var (modal, minutos) in new[] { (Modal.Onibus, 0), (Modal.Metro, 10), (Modal.Onibus, 200), (Modal.Metro, 210),
                                                  (Modal.Onibus, 400) })
            cobrados.Add(central.Passar("e", modal, t.AddMinutes(minutos)).Valor);
        Assert.Equal(new[] { 2.23m, 0.38m, 2.23m, 0.38m, 4.45m }, cobrados);
        Assert.Equal(new ResultadoPassagem(true, 2.23m, null), central.Passar("e", Modal.Onibus, t.AddDays(1)));
        Assert.Equal(new[] { ("e", 11.90m) }, central.RelatorioMes(2026, 3));
    }
}
