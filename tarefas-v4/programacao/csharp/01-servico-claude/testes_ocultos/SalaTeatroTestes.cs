using Solucao;

namespace Testes;

public class SalaTeatroTestes
{
    [Fact]
    public void SalaNovaTodaLivre()
    {
        var sala = new SalaTeatro(3, 10);
        Assert.Equal(30, sala.Livres);
        Assert.True(sala.EstaLivre("A1"));
        Assert.True(sala.EstaLivre("C10"));
    }

    [Theory]
    [InlineData(0, 5)]
    [InlineData(27, 5)]
    [InlineData(3, 0)]
    [InlineData(-1, -1)]
    public void ConstrutorInvalido(int fileiras, int porFileira)
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => new SalaTeatro(fileiras, porFileira));
    }

    [Theory]
    [InlineData("a1")]
    [InlineData("A01")]
    [InlineData("A0")]
    [InlineData("D1")]
    [InlineData("A11")]
    [InlineData("1A")]
    [InlineData("")]
    [InlineData(" A1")]
    [InlineData("AA1")]
    [InlineData(null)]
    public void CodigoInvalido(string? codigo)
    {
        var sala = new SalaTeatro(3, 10);
        Assert.ThrowsAny<ArgumentException>(() => sala.EstaLivre(codigo!));
    }

    [Fact]
    public void ReservarPrimeiroBlocoDaFileiraMaisProxima()
    {
        var sala = new SalaTeatro(3, 6);
        Assert.Equal(new[] { "A1", "A2", "A3", "A4" }, sala.Reservar("ana", 4));
        Assert.Equal(new[] { "B1", "B2", "B3" }, sala.Reservar("bia", 3));
        Assert.Equal(new[] { "A5", "A6" }, sala.Reservar("caio", 2));
        Assert.Equal(new[] { "B4", "B5", "B6" }, sala.Reservar("davi", 3));
        Assert.Equal(18 - 12, sala.Livres);
    }

    [Fact]
    public void ReservarProcuraBlocoContiguoComNumerosDeDoisDigitos()
    {
        var sala = new SalaTeatro(2, 12);
        sala.ReservarEspecificos("x", new[] { "A3", "A7", "B1" });
        Assert.Equal(new[] { "A8", "A9", "A10", "A11" }, sala.Reservar("ana", 4));
        Assert.Equal(new[] { "A4", "A5", "A6" }, sala.Reservar("bia", 3));
        Assert.Equal(new[] { "B2", "B3", "B4", "B5", "B6" }, sala.Reservar("caio", 5));
    }

    [Fact]
    public void ReservarSemBlocoNaoAltera()
    {
        var sala = new SalaTeatro(2, 4);
        sala.ReservarEspecificos("x", new[] { "A2", "B3" });
        Assert.Throws<InvalidOperationException>(() => sala.Reservar("ana", 3));
        Assert.Throws<InvalidOperationException>(() => sala.Reservar("ana", 5));
        Assert.Equal(6, sala.Livres);
        Assert.Empty(sala.AssentosDe("ana"));
        Assert.Throws<ArgumentOutOfRangeException>(() => sala.Reservar("ana", 0));
    }

    [Fact]
    public void ReservarEspecificosTudoOuNada()
    {
        var sala = new SalaTeatro(2, 5);
        sala.ReservarEspecificos("ana", new[] { "A3" });
        Assert.Throws<InvalidOperationException>(() => sala.ReservarEspecificos("bia", new[] { "B1", "A3" }));
        Assert.True(sala.EstaLivre("B1"));
        Assert.ThrowsAny<ArgumentException>(() => sala.ReservarEspecificos("bia", new[] { "B1", "Z9" }));
        Assert.ThrowsAny<ArgumentException>(() => sala.ReservarEspecificos("bia", new[] { "B1", "B2", "B1" }));
        Assert.ThrowsAny<ArgumentException>(() => sala.ReservarEspecificos("bia", Array.Empty<string>()));
        Assert.True(sala.EstaLivre("B1"));
        Assert.True(sala.EstaLivre("B2"));
        Assert.Equal(9, sala.Livres);
    }

    [Fact]
    public void ClienteInvalido()
    {
        var sala = new SalaTeatro(2, 5);
        Assert.ThrowsAny<ArgumentException>(() => sala.Reservar(" ", 1));
        Assert.ThrowsAny<ArgumentException>(() => sala.Reservar(null!, 1));
        Assert.ThrowsAny<ArgumentException>(() => sala.ReservarEspecificos("", new[] { "A1" }));
        Assert.ThrowsAny<ArgumentException>(() => sala.Cancelar("  "));
        Assert.ThrowsAny<ArgumentException>(() => sala.AssentosDe(""));
        Assert.Equal(10, sala.Livres);
    }

    [Fact]
    public void AssentosDeOrdenadosNumericamenteECopia()
    {
        var sala = new SalaTeatro(3, 12);
        sala.ReservarEspecificos("ana", new[] { "B10", "A10", "B2", "A2", "C1" });
        Assert.Equal(new[] { "A2", "A10", "B2", "B10", "C1" }, sala.AssentosDe("ana"));
        Assert.Empty(sala.AssentosDe("Ana"));
        var lista = sala.AssentosDe("ana");
        if (lista is IList<string> mutavel && !mutavel.IsReadOnly) mutavel.Clear();
        Assert.Equal(5, sala.AssentosDe("ana").Count);
    }

    [Fact]
    public void CancelarLiberaSoDoCliente()
    {
        var sala = new SalaTeatro(2, 4);
        sala.Reservar("ana", 3);
        sala.ReservarEspecificos("bia", new[] { "A4", "B1" });
        Assert.Equal(3, sala.Cancelar("ana"));
        Assert.Equal(0, sala.Cancelar("ana"));
        Assert.Equal(0, sala.Cancelar("zeca"));
        Assert.Equal(6, sala.Livres);
        Assert.False(sala.EstaLivre("A4"));
        Assert.Equal(new[] { "A1", "A2", "A3" }, sala.Reservar("caio", 3));
    }

    [Fact]
    public void SalaGrandeLotada()
    {
        var sala = new SalaTeatro(26, 30);
        for (var i = 0; i < 26 * 3; i++) sala.Reservar($"c{i}", 10);
        Assert.Equal(0, sala.Livres);
        Assert.False(sala.EstaLivre("Z30"));
        Assert.Equal(new[] { "Z21" }, sala.AssentosDe("c77").Take(1));
        Assert.Throws<InvalidOperationException>(() => sala.Reservar("x", 1));
    }
}
