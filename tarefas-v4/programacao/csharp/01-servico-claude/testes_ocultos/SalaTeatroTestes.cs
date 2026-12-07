using Solucao;

namespace Testes;

public class SalaTeatroTestes
{
    [Fact]
    public void CodigoInvalido()
    {
        var sala = new SalaTeatro(3, 10);
        foreach (var codigo in new[] { "a1", "A01", "A0", "D1", "A11", "1A", "", " A1", "AA1", null })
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
    public void AssentosDeOrdenadosNumericamenteECopia()
    {
        var sala = new SalaTeatro(3, 12);
        sala.ReservarEspecificos("ana", new[] { "B10", "A10", "B2", "A2", "C1" });
        Assert.Equal(new[] { "A2", "A10", "B2", "B10", "C1" }, sala.AssentosDe("ana"));
        Assert.Equal(5, sala.AssentosDe(" ANA ").Count);
        var lista = sala.AssentosDe("ana");
        if (lista is IList<string> mutavel && !mutavel.IsReadOnly) mutavel.Clear();
        Assert.Equal(5, sala.AssentosDe("ana").Count);
    }

    [Fact]
    public void BloqueioInterrompeBlocosContiguos()
    {
        var sala = new SalaTeatro(2, 6);
        sala.Bloquear("A4");
        Assert.Equal(new[] { "B1", "B2", "B3", "B4" }, sala.Reservar("ana", 4));
        Assert.Equal(new[] { "A1", "A2", "A3" }, sala.Reservar("bia", 3));
        Assert.Equal(new[] { "A5", "A6" }, sala.Reservar("caio", 2));
    }

    [Fact]
    public void LimiteDeOitoPorCliente()
    {
        var sala = new SalaTeatro(3, 10);
        Assert.Equal(8, SalaTeatro.MaxPorCliente);
        sala.Reservar("ana", 6);
        Assert.Throws<InvalidOperationException>(() => sala.Reservar("ana", 3));
        Assert.Throws<InvalidOperationException>(() => sala.ReservarEspecificos("ana", new[] { "C1", "C2", "C3" }));
        Assert.Equal(24, sala.Livres);
        sala.ReservarEspecificos("ana", new[] { "C1", "C2" });
        Assert.Equal(8, sala.AssentosDe("ana").Count);
        Assert.Equal(new[] { "A7", "A8", "A9" }, sala.Reservar("bia", 3));
    }

    [Fact]
    public void PreferirCentro()
    {
        var sala = new SalaTeatro(2, 10);
        Assert.Equal(new[] { "A5", "A6" }, sala.Reservar("ana", 2, preferirCentro: true));
        Assert.Equal(new[] { "A2", "A3", "A4" }, sala.Reservar("bia", 3, true));
        Assert.Equal(new[] { "A7", "A8", "A9" }, sala.Reservar("caio", 3, true));
        Assert.Equal(new[] { "B4", "B5", "B6", "B7" }, sala.Reservar("davi", 4, true));
    }

    [Fact]
    public void CancelarParcialTudoOuNada()
    {
        var sala = new SalaTeatro(2, 5);
        sala.ReservarEspecificos("ana", new[] { "A1", "A2", "B5" });
        sala.ReservarEspecificos("bia", new[] { "A3" });
        Assert.Throws<InvalidOperationException>(() => sala.Cancelar("ana", new[] { "A1", "A3" }));
        Assert.Throws<InvalidOperationException>(() => sala.Cancelar("ana", new[] { "A4" }));
        Assert.ThrowsAny<ArgumentException>(() => sala.Cancelar("ana", new[] { "A1", "A1" }));
        Assert.ThrowsAny<ArgumentException>(() => sala.Cancelar("ana", Array.Empty<string>()));
        Assert.ThrowsAny<ArgumentException>(() => sala.Cancelar("ana", new[] { "A1", "a2" }));
        Assert.Equal(3, sala.AssentosDe("ana").Count);
        Assert.Equal(2, sala.Cancelar("ana", new[] { "B5", "A1" }));
        Assert.Equal(new[] { "A2" }, sala.AssentosDe("ana"));
        Assert.Equal(8, sala.Livres);
    }

    // ---- v4d: cliente sem diferenciar maiúsculas/espaços, Transferir tudo-ou-nada, ValorDe com AwayFromZero ----

    // Membros novos chamados via dynamic: o projeto de testes compila mesmo se faltarem.
    private static dynamic D(SalaTeatro sala) => sala;

    [Fact]
    public void ClienteNormalizadoEmTodosOsMetodos()
    {
        var sala = new SalaTeatro(3, 6);
        sala.Reservar(" Ana ", 2);
        sala.ReservarEspecificos("ANA", new[] { "C1" });
        Assert.Equal(new[] { "A1", "A2", "C1" }, sala.AssentosDe("ana"));
        Assert.Equal(1, sala.Cancelar("aNa", new[] { "A2" }));
        Assert.Equal(2, sala.Cancelar("ana  "));
        Assert.Equal(18, sala.Livres);
    }

    [Fact]
    public void TransferirTudoOuNada()
    {
        var sala = new SalaTeatro(2, 6);
        sala.ReservarEspecificos("ana", new[] { "A1", "A2" });
        sala.ReservarEspecificos("bia", new[] { "A3" });
        Assert.Throws<InvalidOperationException>(() => (object)D(sala).Transferir("ana", "caio", new[] { "A1", "A3" }));
        Assert.Throws<InvalidOperationException>(() => (object)D(sala).Transferir("ana", "caio", new[] { "A1", "B1" }));
        Assert.Equal(new[] { "A1", "A2" }, sala.AssentosDe("ana"));
        Assert.Empty(sala.AssentosDe("caio"));
        Assert.Equal(new[] { "A3" }, sala.AssentosDe("bia"));
    }

    [Fact]
    public void TransferirRespeitaLimiteDoDestino()
    {
        var sala = new SalaTeatro(3, 10);
        sala.Reservar("dest", 7);
        sala.ReservarEspecificos("orig", new[] { "B1", "B2", "B3" });
        Assert.Throws<InvalidOperationException>(() => (object)D(sala).Transferir("orig", "DEST", new[] { "B1", "B2" }));
        Assert.Equal(3, sala.AssentosDe("orig").Count);
        Assert.Equal(1, (int)D(sala).Transferir("orig", "DEST", new[] { "B3" }));
        Assert.Equal(8, sala.AssentosDe("dest").Count);
        Assert.Throws<InvalidOperationException>(() => (object)D(sala).Transferir("orig", "dest", new[] { "B1" }));
    }

    [Fact]
    public void ValorDeComDescontoMeioParaCima()
    {
        var casos = new (string[] Assentos, decimal Esperado)[]
        {
            (new[] { "D1", "D2", "D3", "D4", "D5", "D6" }, 174.83m),           // 199,80 * 0,875 = 174,825
            (new[] { "A1", "A2", "B1", "C1", "D1", "E1" }, 224.53m),           // 256,60 * 0,875 = 224,525
            (new[] { "A1", "A2", "D1", "D2", "D3", "D4" }, 199.68m),           // 228,20 * 0,875 = 199,675
            (new[] { "D1", "D2", "D3", "D4", "D5", "D6", "E1" }, 203.96m),     // 233,10 * 0,875 = 203,9625
        };
        foreach (var (assentos, esperado) in casos)
        {
            var sala = new SalaTeatro(5, 6);
            sala.ReservarEspecificos("cli", assentos);
            Assert.Equal(esperado, (decimal)D(sala).ValorDe("CLI"));
        }
    }

    [Fact]
    public void SequenciaAleatoriaComTransferencias()
    {
        var rng = new Random(2468);
        var sala = new SalaTeatro(5, 8);
        var nomes = new[] { "ana", "ANA ", "bia", " Bia", "caio" };
        var donos = new Dictionary<string, string>(); // assento -> cliente normalizado
        string N(string c) => c.Trim().ToUpperInvariant();
        for (var passo = 0; passo < 500; passo++)
        {
            var c1 = nomes[rng.Next(nomes.Length)];
            var c2 = nomes[rng.Next(nomes.Length)];
            var cod = $"{(char)('A' + rng.Next(5))}{1 + rng.Next(8)}";
            var cod2 = $"{(char)('A' + rng.Next(5))}{1 + rng.Next(8)}";
            try
            {
                switch (rng.Next(4))
                {
                    case 0:
                        foreach (var x in sala.Reservar(c1, 1 + rng.Next(3))) donos[x] = N(c1);
                        break;
                    case 1:
                        sala.ReservarEspecificos(c1, new[] { cod });
                        donos[cod] = N(c1);
                        break;
                    case 2:
                        var lista = cod == cod2 ? new[] { cod } : new[] { cod, cod2 };
                        D(sala).Transferir(c1, c2, lista);
                        foreach (var x in lista) donos[x] = N(c2);
                        break;
                    default:
                        sala.Cancelar(c1, new[] { cod });
                        donos.Remove(cod);
                        break;
                }
            }
            catch (InvalidOperationException) { }
            catch (ArgumentException) { Assert.Equal(N(c1), N(c2)); } // só Transferir para si mesmo
            foreach (var cli in new[] { "ANA", "BIA", "CAIO" })
            {
                var esperado = donos.Where(kv => kv.Value == cli).Select(kv => kv.Key)
                    .OrderBy(k => k[0]).ThenBy(k => int.Parse(k[1..])).ToList();
                Assert.Equal(esperado, sala.AssentosDe(cli.ToLowerInvariant()));
                Assert.True(esperado.Count <= SalaTeatro.MaxPorCliente);
                var soma = esperado.Sum(k => k[0] <= 'C' ? 47.50m : 33.30m);
                var valor = esperado.Count >= 6 ? Math.Round(soma * 0.875m, 2, MidpointRounding.AwayFromZero) : soma;
                Assert.Equal(valor, (decimal)D(sala).ValorDe(cli));
            }
            Assert.Equal(40 - donos.Count, sala.Livres);
        }
    }
}
