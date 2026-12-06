using Solucao;

namespace Testes;

public class ReservasTestes
{
    private static ServicoDeReservas Estoque() =>
        new(new Dictionary<string, int> { ["A"] = 5, ["B"] = 3, ["Z"] = 0 });

    private static Dictionary<string, int> Itens(params (string Sku, int Quantidade)[] itens) =>
        itens.ToDictionary(item => item.Sku, item => item.Quantidade);

    [Fact]
    public void ConsultaSaldoInicialEDesconhecido()
    {
        var estoque = Estoque();
        Assert.Equal(5, estoque.Saldo("A"));
        Assert.Equal(0, estoque.Saldo("Z"));
        Assert.Equal(0, estoque.Saldo("ausente"));
    }

    [Fact]
    public void ReservaVariosSkusEAceitaSaldoExato()
    {
        var estoque = Estoque();
        Assert.True(estoque.Reservar("P1", Itens(("A", 5), ("B", 2))));
        Assert.Equal(0, estoque.Saldo("A"));
        Assert.Equal(1, estoque.Saldo("B"));
    }

    [Fact]
    public void FaltaDeUmSkuNaoDebitaOsDemaisNemPrendeOCodigo()
    {
        var estoque = Estoque();
        Assert.False(estoque.Reservar("P1", Itens(("A", 3), ("B", 4))));
        Assert.Equal(5, estoque.Saldo("A"));
        Assert.Equal(3, estoque.Saldo("B"));
        Assert.True(estoque.Reservar("P1", Itens(("B", 1))));
    }

    [Fact]
    public void RejeitaSkuDesconhecidoSemConsumirSaldo()
    {
        var estoque = Estoque();
        Assert.False(estoque.Reservar("P1", Itens(("A", 2), ("X", 1))));
        Assert.Equal(5, estoque.Saldo("A"));
    }

    [Fact]
    public void RejeitaQuantidadesInvalidasEReservaVazia()
    {
        var estoque = Estoque();
        foreach (var itens in new[] { Itens(), Itens(("A", 0)), Itens(("A", -1)) })
        {
            Assert.False(estoque.Reservar("P1", itens));
            Assert.False(estoque.Cancelar("P1"));
            Assert.Equal(5, estoque.Saldo("A"));
        }
    }

    [Fact]
    public void ImpedeReusoDeCodigoAtivoSemSobrescreverItens()
    {
        var estoque = Estoque();
        Assert.True(estoque.Reservar("P1", Itens(("A", 3))));
        Assert.False(estoque.Reservar("P1", Itens(("B", 1))));
        Assert.Equal(3, estoque.Saldo("B"));
        Assert.True(estoque.Cancelar("P1"));
        Assert.Equal(5, estoque.Saldo("A"));
    }

    [Fact]
    public void CancelamentoRestauraUmaVezELiberaOCodigo()
    {
        var estoque = Estoque();
        Assert.True(estoque.Reservar("P1", Itens(("A", 3), ("B", 3))));
        Assert.True(estoque.Cancelar("P1"));
        Assert.False(estoque.Cancelar("P1"));
        Assert.Equal(5, estoque.Saldo("A"));
        Assert.Equal(3, estoque.Saldo("B"));
        Assert.True(estoque.Reservar("P1", Itens(("A", 5))));
    }

    [Fact]
    public void CopiaEstoqueEItensDaReserva()
    {
        var inicial = Itens(("A", 5));
        var estoque = new ServicoDeReservas(inicial);
        inicial["A"] = 50;
        var itens = Itens(("A", 3));
        Assert.True(estoque.Reservar("P1", itens));
        Assert.Equal(2, estoque.Saldo("A"));
        Assert.Equal(3, itens["A"]);
        itens["A"] = 99;
        Assert.True(estoque.Cancelar("P1"));
        Assert.Equal(5, estoque.Saldo("A"));
        Assert.Equal(50, inicial["A"]);
    }

    [Fact]
    public void UsaComparacaoExataDosSkusECodigos()
    {
        var inicial = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase) { ["A"] = 5 };
        var estoque = new ServicoDeReservas(inicial);
        Assert.False(estoque.Reservar("P1", Itens(("a", 1))));
        Assert.True(estoque.Reservar("P1", Itens(("A", 1))));
        Assert.True(estoque.Reservar("p1", Itens(("A", 2))));
        Assert.Equal(2, estoque.Saldo("A"));
    }

    [Fact]
    public void ReservasDiferentesCompetemPeloSaldo()
    {
        var estoque = Estoque();
        Assert.True(estoque.Reservar("P1", Itens(("A", 3))));
        Assert.False(estoque.Reservar("P2", Itens(("A", 3))));
        Assert.False(estoque.Cancelar("P2"));
        Assert.True(estoque.Cancelar("P1"));
        Assert.True(estoque.Reservar("P2", Itens(("A", 3))));
    }
}
