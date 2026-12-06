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
    public void ConstantesPreservadas()
    {
        Assert.Equal(4.45m, CartaoTransporte.TarifaOnibus);
        Assert.Equal(5.20m, CartaoTransporte.TarifaMetro);
        Assert.Equal(300m, CartaoTransporte.SaldoMaximo);
        Assert.Equal(TimeSpan.FromMinutes(120), CartaoTransporte.JanelaIntegracao);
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

    [Theory]
    [InlineData("0")]
    [InlineData("-5")]
    [InlineData("10.005")]
    [InlineData("0.001")]
    public void RecargaInvalida(string valor)
    {
        var c = Cartao(saldo: 0m);
        Assert.Throws<ArgumentOutOfRangeException>(() => c.Recarregar(decimal.Parse(valor, System.Globalization.CultureInfo.InvariantCulture), T0));
        Assert.Equal(0m, c.Saldo);
        Assert.Empty(c.Extrato);
    }

    [Fact]
    public void TarifaCheiaEIntegracaoOnibusMetro()
    {
        var c = Cartao();
        Assert.Equal(4.45m, c.PagarPassagem(Modal.Onibus, T0));
        Assert.Equal(0.75m, c.PagarPassagem(Modal.Metro, T0.AddMinutes(30)));
        Assert.Equal(100m - 5.20m, c.Saldo);
    }

    [Fact]
    public void IntegracaoNoLimiteDaJanela()
    {
        var c = Cartao();
        c.PagarPassagem(Modal.Metro, T0);
        Assert.Equal(0m, c.PagarPassagem(Modal.Onibus, T0.AddMinutes(120)));
        var d = Cartao();
        d.PagarPassagem(Modal.Metro, T0);
        Assert.Equal(4.45m, d.PagarPassagem(Modal.Onibus, T0.AddMinutes(120).AddSeconds(1)));
    }

    [Fact]
    public void ApenasUmaIntegracaoPorTarifaCheia()
    {
        var c = Cartao();
        c.PagarPassagem(Modal.Onibus, T0);
        Assert.Equal(0m, c.PagarPassagem(Modal.Onibus, T0.AddMinutes(20)));
        Assert.Equal(4.45m, c.PagarPassagem(Modal.Onibus, T0.AddMinutes(40)));
        Assert.Equal(0.75m, c.PagarPassagem(Modal.Metro, T0.AddMinutes(150)));
        Assert.Equal(5.20m, c.PagarPassagem(Modal.Metro, T0.AddMinutes(155)));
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
    public void IdosoNaoPagaMasRegistra()
    {
        var c = Cartao(TipoCartao.Idoso, saldo: 0m);
        Assert.Equal(0m, c.PagarPassagem(Modal.Metro, T0));
        Assert.Equal(0m, c.PagarPassagem(Modal.Onibus, T0.AddMinutes(5)));
        Assert.Equal(0m, c.Saldo);
        Assert.Equal(new[] { 0m, 0m }, c.Extrato.Select(t => t.Valor));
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
    public void FalhaNaIntegracaoNaoConsomeAIntegracao()
    {
        var c = Cartao(saldo: 4.45m);
        c.PagarPassagem(Modal.Onibus, T0);                       // saldo 0
        Assert.Throws<InvalidOperationException>(() => c.PagarPassagem(Modal.Metro, T0.AddMinutes(10)));
        c.Recarregar(1m, T0.AddMinutes(15));
        Assert.Equal(0.75m, c.PagarPassagem(Modal.Metro, T0.AddMinutes(20)));
    }

    [Fact]
    public void MomentoAnteriorAoUltimoPagamento()
    {
        var c = Cartao();
        c.PagarPassagem(Modal.Onibus, T0);
        Assert.ThrowsAny<ArgumentException>(() => c.PagarPassagem(Modal.Metro, T0.AddMinutes(-1)));
        Assert.Equal(100m - 4.45m, c.Saldo);
        Assert.Equal(0m, c.PagarPassagem(Modal.Onibus, T0));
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
}
