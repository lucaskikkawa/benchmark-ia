using Solucao;

namespace Testes;

public class CartaoTransporteTestes
{
    private static readonly DateTime T0 = new(2026, 3, 10, 7, 0, 0);

    private static CartaoTransporte Cartao(TipoCartao tipo = TipoCartao.Comum, decimal saldo = 100m)
    {
        var c = new CartaoTransporte("0042", tipo);
        if (saldo > 0) c.Recarregar(saldo, T0.AddDays(-1));
        return c;
    }

    [Fact]
    public void RecargaRespeitaSaldoMaximoResultante()
    {
        var c = Cartao(saldo: 250m);
        Assert.Throws<InvalidOperationException>(() => c.Recarregar(50.01m, T0));
        Assert.Equal(250m, c.Saldo);
        c.Recarregar(50m, T0);
        Assert.Equal(300m, c.Saldo);
        Assert.Throws<InvalidOperationException>(() => c.Recarregar(0.01m, T0));
        Assert.Equal(2, c.Extrato.Count);
    }

    [Fact]
    public void EstudanteArredondaMeioCentavoParaCima()
    {
        var c = Cartao(TipoCartao.Estudante);
        Assert.Equal(2.23m, c.PagarPassagem(Modal.Onibus, T0));
        Assert.Equal(0.38m, c.PagarPassagem(Modal.Metro, T0.AddMinutes(10)));
        Assert.Equal(2.60m, c.PagarPassagem(Modal.Metro, T0.AddHours(5)));
        Assert.Equal(100m - 2.23m - 0.38m - 2.60m, c.Saldo);
    }

    [Fact]
    public void SaldoInsuficienteNaoAlteraNada()
    {
        var c = Cartao(saldo: 5m);
        c.PagarPassagem(Modal.Onibus, T0);                       // saldo 0.55, cheia às 7:00
        Assert.Throws<InvalidOperationException>(() => c.PagarPassagem(Modal.Onibus, T0.AddHours(3)));
        Assert.Equal(0.55m, c.Saldo);
        Assert.Equal(2, c.Extrato.Count);
        c.Recarregar(10m, T0.AddHours(3));
        // a tentativa recusada não pode ter virado nova tarifa cheia
        Assert.Equal(4.45m, c.PagarPassagem(Modal.Onibus, T0.AddHours(3).AddMinutes(10)));
        Assert.Equal(0.75m, c.PagarPassagem(Modal.Metro, T0.AddHours(3).AddMinutes(20)));
    }

    [Fact]
    public void ExtratoEhCopia()
    {
        var c = Cartao();
        var antes = c.Extrato;
        c.PagarPassagem(Modal.Metro, T0);
        Assert.Single(antes);
        Assert.Equal(2, c.Extrato.Count);
        Assert.Equal(new Transacao(T0, c.Extrato[1].Descricao, -5.20m), c.Extrato[1]);
    }

    [Fact]
    public void MesmoModalNaoIntegra()
    {
        var c = Cartao();
        Assert.Equal(5.20m, c.PagarPassagem(Modal.Metro, T0));
        Assert.Equal(5.20m, c.PagarPassagem(Modal.Metro, T0.AddMinutes(30)));   // nova cheia
        Assert.Equal(0m, c.PagarPassagem(Modal.Onibus, T0.AddMinutes(140)));    // integra com a cheia de 7:30
        Assert.Equal(4.45m, c.PagarPassagem(Modal.Onibus, T0.AddMinutes(145)));
    }

    [Fact]
    public void LimiteDoEstudanteContaPassagensDeValorZero()
    {
        var c = Cartao(TipoCartao.Estudante);
        var dia = T0.Date.AddHours(6);
        Assert.Equal(2.60m, c.PagarPassagem(Modal.Metro, dia));
        Assert.Equal(0m, c.PagarPassagem(Modal.Onibus, dia.AddMinutes(10)));
        Assert.Equal(2.60m, c.PagarPassagem(Modal.Metro, dia.AddHours(3)));
        Assert.Equal(0m, c.PagarPassagem(Modal.Onibus, dia.AddHours(3).AddMinutes(10)));
        Assert.Equal(4.45m, c.PagarPassagem(Modal.Onibus, dia.AddHours(6)));
        Assert.Equal(0.75m, c.PagarPassagem(Modal.Metro, dia.AddHours(6).AddMinutes(5)));   // integração sem desconto
    }

    [Fact]
    public void EstornoDevolveERegistra()
    {
        var c = Cartao();
        c.PagarPassagem(Modal.Metro, T0);
        Assert.Equal(5.20m, c.EstornarUltimaPassagem(T0.AddMinutes(10)));
        Assert.Equal(100m, c.Saldo);
        Assert.Equal(new Transacao(T0.AddMinutes(10), "estorno", 5.20m), c.Extrato[^1]);
        Assert.Equal(3, c.Extrato.Count);
        Assert.Throws<InvalidOperationException>(() => c.EstornarUltimaPassagem(T0.AddMinutes(11)));
    }

    [Fact]
    public void EstornoDeIntegracaoDevolveAIntegracao()
    {
        var c = Cartao();
        c.PagarPassagem(Modal.Onibus, T0);
        c.PagarPassagem(Modal.Metro, T0.AddMinutes(10));
        Assert.Equal(0.75m, c.EstornarUltimaPassagem(T0.AddMinutes(15)));
        Assert.Equal(0.75m, c.PagarPassagem(Modal.Metro, T0.AddMinutes(20)));
        Assert.Equal(100m - 4.45m - 0.75m, c.Saldo);
    }

    [Fact]
    public void EstornoDevolveDescontoDoDiaAoEstudante()
    {
        var c = Cartao(TipoCartao.Estudante);
        var dia = T0.Date.AddHours(6);
        for (var i = 0; i < 4; i++) c.PagarPassagem(Modal.Onibus, dia.AddHours(3 * i));
        c.EstornarUltimaPassagem(dia.AddHours(9).AddMinutes(5));
        Assert.Equal(2.23m, c.PagarPassagem(Modal.Onibus, dia.AddHours(12)));
        Assert.Equal(4.45m, c.PagarPassagem(Modal.Onibus, dia.AddHours(15)));
    }

    // ---- v4d: tarifa da madrugada (AwayFromZero), catraca duplicada, GastoNoMes ----

    // Membro novo chamado via dynamic: o projeto de testes compila mesmo se faltar.
    private static decimal Gasto(CartaoTransporte c, int ano, int mes) => (decimal)((dynamic)c).GastoNoMes(ano, mes);

    [Fact]
    public void MadrugadaEstudanteAplicaMetadeDepois()
    {
        var c = Cartao(TipoCartao.Estudante);
        var noite = new DateTime(2026, 3, 11, 1, 0, 0);
        Assert.Equal(2.01m, c.PagarPassagem(Modal.Onibus, noite));               // 4,45 -> 4,01 -> 2,005 -> 2,01
        Assert.Equal(2.34m, c.PagarPassagem(Modal.Metro, noite.AddHours(3)));    // 5,20 -> 4,68 -> 2,34
        var d = Cartao(TipoCartao.Idoso, 0m);
        Assert.Equal(0m, d.PagarPassagem(Modal.Onibus, noite));
    }

    [Fact]
    public void SequenciaAleatoriaComMadrugadaECatraca()
    {
        var rng = new Random(77);
        foreach (var tipo in new[] { TipoCartao.Comum, TipoCartao.Estudante })
        {
            var c = Cartao(tipo, 200m);
            var agora = new DateTime(2026, 1, 1, 0, 0, 0);
            for (var passo = 0; passo < 500; passo++)
            {
                agora = agora.AddSeconds(rng.Next(0, 3) == 0 ? rng.Next(0, 90) : rng.Next(0, 30000));
                var modal = rng.Next(2) == 0 ? Modal.Onibus : Modal.Metro;
                var anterior = c.Extrato.Count;
                try
                {
                    switch (rng.Next(6))
                    {
                        case 0: if (c.Saldo < 150m) c.Recarregar(50m, agora); break;
                        case 1: c.EstornarUltimaPassagem(agora.AddSeconds(rng.Next(0, 700))); break;
                        default: c.PagarPassagem(modal, agora); break;
                    }
                }
                catch (InvalidOperationException) { Assert.Equal(anterior, c.Extrato.Count); }
                catch (ArgumentException) { Assert.Equal(anterior, c.Extrato.Count); }
                Assert.Equal(c.Extrato.Sum(t => t.Valor), c.Saldo);
            }
            var porMes = c.Extrato.Where(t => t.Descricao != "recarga").GroupBy(t => (t.Momento.Year, t.Momento.Month));
            foreach (var g in porMes) Assert.Equal(-g.Sum(t => t.Valor), Gasto(c, g.Key.Year, g.Key.Month));
            Assert.All(c.Extrato.Where(t => t.Descricao.StartsWith("passagem") && t.Momento.TimeOfDay < TimeSpan.FromHours(5)),
                       t => Assert.NotEqual(-4.45m, t.Valor));
        }
    }
}
