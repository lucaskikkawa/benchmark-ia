using System.Collections;
using System.Reflection;
using Solucao;

namespace Testes;

// Fechamento e Bilheteria são acessados por reflexão/dynamic: se uma classe faltar, só os testes
// dela falham (o projeto de testes continua compilando).
public class MiniProjetoTestes
{
    private static Type Tipo(string nome) =>
        typeof(SalaTeatro).Assembly.GetType("Solucao." + nome, throwOnError: true)!;

    private static object? Estatico(string tipo, string metodo, params object?[] args)
    {
        try
        {
            return Tipo(tipo).GetMethod(metodo, BindingFlags.Public | BindingFlags.Static)!.Invoke(null, args);
        }
        catch (TargetInvocationException e) when (e.InnerException is not null)
        {
            throw e.InnerException;
        }
    }

    private static dynamic NovaBilheteria(SalaTeatro sala) => Activator.CreateInstance(Tipo("Bilheteria"), sala)!;

    private static dynamic D(object o) => o;

    private static List<(bool, string)> Rodar(dynamic bilheteria, params string[] linhas)
    {
        var saida = new List<(bool, string)>();
        foreach (var r in (IEnumerable)bilheteria.ExecutarTodos(linhas))
            saida.Add(((bool)D(r).Ok, (string)D(r).Mensagem));
        return saida;
    }

    private static IReadOnlyDictionary<string, IReadOnlyList<string>> Reservas(params (string, string[])[] itens) =>
        itens.ToDictionary(i => i.Item1, i => (IReadOnlyList<string>)i.Item2);

    private static List<(string, int, decimal)> Linhas(object? lista)
    {
        var saida = new List<(string, int, decimal)>();
        foreach (var l in (IEnumerable)lista!) saida.Add(((string)D(l).Cliente, (int)D(l).Assentos, (decimal)D(l).Valor));
        return saida;
    }

    // ---------------------------------------------------------------- etapa: SalaTeatro (novos membros)

    [Fact]
    public void SalaExpoeBloqueadosCapacidadeEReservas()
    {
        var sala = new SalaTeatro(4, 5);
        sala.Bloquear("A1");
        sala.Bloquear("A1");
        sala.Bloquear("D5");
        sala.ReservarEspecificos(" bia", new[] { "B2", "B3" });
        sala.Reservar("ANA", 2);
        Assert.Equal(20, (int)D(sala).Capacidade);
        Assert.Equal(2, (int)D(sala).Bloqueados);
        IReadOnlyDictionary<string, IReadOnlyList<string>> r = D(sala).Reservas();
        Assert.Equal(new[] { "ANA", "BIA" }, r.Keys.ToArray());
        Assert.Equal(new[] { "A2", "A3" }, r["ANA"]);
        Assert.Equal(new[] { "B2", "B3" }, r["BIA"]);
        sala.Cancelar("ana");
        Assert.Equal(new[] { "BIA" }, ((IReadOnlyDictionary<string, IReadOnlyList<string>>)D(sala).Reservas()).Keys.ToArray());
    }

    [Fact]
    public void ValorDosValidaSoOFormato()
    {
        decimal Valor(params string[] assentos) => (decimal)Estatico("SalaTeatro", "ValorDos", new object?[] { assentos })!;
        Assert.Equal(47.50m + 33.30m, Valor("C9", "Z99"));
        Assert.Equal(174.83m, Valor("D1", "D2", "D3", "D4", "D5", "D6"));
        Assert.Equal(0m, Valor());
        foreach (var ruim in new[] { "a1", "A01", "" })
            Assert.ThrowsAny<ArgumentException>(() => Valor("A1", ruim));
    }

    // ---------------------------------------------------------------- etapa: Fechamento (entradas fixas)

    [Fact]
    public void FechamentoPorClienteOrdenaEIgnoraVazios()
    {
        var r = Reservas(("ZE", new[] { "D1", "D2" }), ("ANA", new[] { "A1" }), ("BIA", new[] { "E1", "E2" }),
                         ("VAZIO", Array.Empty<string>()), ("CAIO", new[] { "D1", "D2", "D3", "D4", "D5", "D6" }));
        Assert.Equal(new[] { ("CAIO", 6, 174.83m), ("BIA", 2, 66.60m), ("ZE", 2, 66.60m), ("ANA", 1, 47.50m) },
                     Linhas(Estatico("Fechamento", "PorCliente", r)));
        Assert.Empty(Linhas(Estatico("Fechamento", "PorCliente", Reservas())));
    }

    [Fact]
    public void FechamentoOcupacaoMeioParaCima()
    {
        decimal Oc(int r, int c, int b) => (decimal)Estatico("Fechamento", "Ocupacao", r, c, b)!;
        Assert.Equal(33.3m, Oc(1, 3, 0));
        Assert.Equal(66.7m, Oc(2, 3, 0));
        Assert.Equal(12.5m, Oc(1, 10, 2));
        Assert.Equal(0.1m, Oc(1, 2000, 0));      // 0,05 -> 0,1
        Assert.Equal(100.0m, Oc(5, 7, 2));
        Assert.Equal(0m, Oc(0, 3, 3));
        foreach (var (r, c, b) in new[] { (-1, 3, 0), (1, 3, -1), (3, 3, 1) })
            Assert.ThrowsAny<ArgumentOutOfRangeException>(() => Oc(r, c, b));
    }

    [Fact]
    public void FechamentoTextoComTotalEOcupacao()
    {
        var linhas = Estatico("Fechamento", "PorCliente", Reservas(("ANA", new[] { "A1", "A2" }), ("BO", new[] { "D3" })));
        var texto = (string)Estatico("Fechamento", "Texto", linhas, 37.5m)!;
        Assert.Equal("ANA;2;95.00\nBO;1;33.30\nTOTAL;3;128.30\nOCUPACAO;37.5%\n", texto);
        var vazio = Estatico("Fechamento", "PorCliente", Reservas());
        Assert.Equal("TOTAL;0;0.00\nOCUPACAO;0.0%\n", (string)Estatico("Fechamento", "Texto", vazio, 0m)!);
    }

    // ---------------------------------------------------------------- integração: Bilheteria sobre a sala

    [Fact]
    public void BilheteriaReservaCancelaEFecha()
    {
        var b = NovaBilheteria(new SalaTeatro(4, 6));
        var r = Rodar(b, "RESERVAR ana 3", "reservar Bia 2 centro", "# comentário", "", "ESPECIFICOS caio D1,D2",
                      "VALOR ANA", "CANCELAR caio D2", "LIVRES");
        Assert.Equal(new[] { (true, "OK A1 A2 A3"), (true, "OK A4 A5"), (true, "OK 2"), (true, "OK 142.50"),
                             (true, "OK 1"), (true, "OK 18") }, r);
        Assert.Equal("ANA;3;142.50\nBIA;2;95.00\nCAIO;1;33.30\nTOTAL;6;270.80\nOCUPACAO;25.0%\n", (string)b.Fechar());
    }

    [Fact]
    public void BilheteriaTraduzErros()
    {
        var b = NovaBilheteria(new SalaTeatro(2, 4));
        var r = Rodar(b, "RESERVAR ana 0", "RESERVAR ana -1", "RESERVAR ana x", "RESERVAR ana 5", "RESERVAR ana 2 meio",
                      "VOAR", "RESERVAR ana", "ESPECIFICOS ana A1,A1", "ESPECIFICOS ana A1,,A2", "ESPECIFICOS ana a1",
                      "BLOQUEAR Z9", "TRANSFERIR ana ANA A1", "CANCELAR bia A1");
        Assert.Equal(new[] { (false, "ERRO argumento"), (false, "ERRO argumento"), (false, "ERRO argumento"),
                             (false, "ERRO regra"), (false, "ERRO comando"), (false, "ERRO comando"),
                             (false, "ERRO comando"), (false, "ERRO argumento"), (false, "ERRO argumento"),
                             (false, "ERRO argumento"), (false, "ERRO argumento"), (false, "ERRO argumento"),
                             (false, "ERRO regra") }, r);
        Assert.Equal("TOTAL;0;0.00\nOCUPACAO;0.0%\n", (string)b.Fechar());
    }

    [Fact]
    public void BilheteriaLimiteETransferencia()
    {
        var b = NovaBilheteria(new SalaTeatro(3, 10));
        var r = Rodar(b, "RESERVAR ana 6", "RESERVAR ANA 3", "RESERVAR bia 2", "TRANSFERIR ana bia A1,A2,A3",
                      "TRANSFERIR ana bia A4,A5,A6,A7", "TRANSFERIR ana bia A4,A5", "VALOR bia", "VALOR ana");
        // bia termina com 7 assentos na frente: 332,50 * 0,875 = 290,9375 -> 290,94
        Assert.Equal(new[] { (true, "OK A1 A2 A3 A4 A5 A6"), (false, "ERRO regra"), (true, "OK A7 A8"),
                             (true, "OK 3"), (false, "ERRO regra"), (true, "OK 2"), (true, "OK 290.94"),
                             (true, "OK 47.50") }, r);
    }

    [Fact]
    public void BilheteriaBloqueioAfetaBlocosEOcupacao()
    {
        var sala = new SalaTeatro(2, 5);
        var b = NovaBilheteria(sala);
        var r = Rodar(b, "BLOQUEAR A3", "BLOQUEAR A3", "RESERVAR ana 3", "RESERVAR bia 2", "RESERVAR caio 3 CENTRO",
                      "BLOQUEAR A1");
        Assert.Equal(new[] { (true, "OK"), (true, "OK"), (true, "OK B1 B2 B3"), (true, "OK A1 A2"), (false, "ERRO regra"),
                             (false, "ERRO regra") }, r);
        Assert.Equal("ANA;3;142.50\nBIA;2;95.00\nTOTAL;5;237.50\nOCUPACAO;55.6%\n", (string)b.Fechar());
    }

    [Fact]
    public void BilheteriaClientesNormalizadosNoFechamento()
    {
        var b = NovaBilheteria(new SalaTeatro(5, 4));
        Rodar(b, "ESPECIFICOS ana D1,D2", "ESPECIFICOS ANA E1", "ESPECIFICOS bia A1", "CANCELAR Ana D1", "RESERVAR zé 1");
        Assert.Equal("ANA;2;66.60\nBIA;1;47.50\nZÉ;1;47.50\nTOTAL;4;161.60\nOCUPACAO;20.0%\n", (string)b.Fechar());
    }

    [Fact]
    public void BilheteriaCancelarTudoEExecutarIndividual()
    {
        var sala = new SalaTeatro(3, 3);
        var b = NovaBilheteria(sala);
        Assert.Equal("OK A1 A2", (string)b.Executar("RESERVAR ana 2").Mensagem);
        Assert.Equal("OK 7", (string)b.Executar("LIVRES").Mensagem);
        Assert.Equal("OK 2", (string)b.Executar("  cancelar   ANA  ").Mensagem);
        Assert.Equal("OK 0", (string)b.Executar("CANCELAR ana").Mensagem);
        Assert.Equal(9, sala.Livres);
        Assert.False((bool)b.Executar("").Ok);
        Assert.Equal("ERRO comando", (string)b.Executar("").Mensagem);
    }

    [Fact]
    public void BilheteriaRoteiroLongoConfereComASala()
    {
        var rng = new Random(77);
        var sala = new SalaTeatro(6, 8);
        var b = NovaBilheteria(sala);
        var nomes = new[] { "ana", "BIA", "caio", "Dani" };
        for (var i = 0; i < 300; i++)
        {
            var c = nomes[rng.Next(nomes.Length)];
            var cod = $"{(char)('A' + rng.Next(6))}{1 + rng.Next(8)}";
            var linha = rng.Next(5) switch
            {
                0 => $"RESERVAR {c} {1 + rng.Next(4)}" + (rng.Next(2) == 0 ? " centro" : ""),
                1 => $"ESPECIFICOS {c} {cod}",
                2 => $"CANCELAR {c} {cod}",
                3 => $"TRANSFERIR {c} {nomes[rng.Next(nomes.Length)]} {cod}",
                _ => $"BLOQUEAR {cod}",
            };
            b.Executar(linha);
        }
        var esperado = new List<string>();
        var total = 0m;
        var assentos = 0;
        var reservas = (IReadOnlyDictionary<string, IReadOnlyList<string>>)D(sala).Reservas();
        foreach (var (cli, lista) in reservas.Select(kv => (kv.Key, kv.Value))
                     .Select(t => (t.Key, t.Value, Valor: (decimal)D(sala).ValorDe(t.Key)))
                     .OrderByDescending(t => t.Valor).ThenBy(t => t.Key, StringComparer.Ordinal)
                     .Select(t => (t.Key, t.Value)))
        {
            var v = (decimal)D(sala).ValorDe(cli);
            esperado.Add($"{cli};{lista.Count};{v.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture)}");
            total += v;
            assentos += lista.Count;
        }
        var uteis = 48 - (int)D(sala).Bloqueados;
        var oc = uteis == 0 ? 0m : Math.Round(100m * assentos / uteis, 1, MidpointRounding.AwayFromZero);
        esperado.Add($"TOTAL;{assentos};{total.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture)}");
        esperado.Add($"OCUPACAO;{oc.ToString("0.0", System.Globalization.CultureInfo.InvariantCulture)}%");
        Assert.Equal(string.Join("\n", esperado) + "\n", (string)b.Fechar());
        Assert.Equal(48 - assentos - (int)D(sala).Bloqueados, sala.Livres);
    }
}
