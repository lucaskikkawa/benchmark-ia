using System.Collections;
using System.Reflection;
using Solucao;

namespace Testes;

// Tipos novos (Partida, LeitorPartidas, Liga, RelatorioLiga) por reflexão/dynamic: se faltar algum,
// só os testes dele falham (o projeto de testes continua compilando).
public class LigaTestes
{
    private sealed class RegraRugby : IRegraPontuacao
    {
        public string Modalidade => "Rugby";
        public int PontosMaximos => 4;
        public (int Mandante, int Visitante) Pontos(int m, int v) => m > v ? (4, 0) : m < v ? (0, 4) : (2, 2);
    }

    private static Type Tipo(string nome) => typeof(IRegraPontuacao).Assembly.GetType("Solucao." + nome, throwOnError: true)!;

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

    private static dynamic NovaPartida(string mod, string m, int pm, int pv, string v) =>
        Activator.CreateInstance(Tipo("Partida"), mod, m, pm, pv, v)!;

    private static dynamic NovaLiga(CatalogoRegras catalogo) => Activator.CreateInstance(Tipo("Liga"), catalogo)!;

    private static List<string> Lista(object? x) => ((IEnumerable)x!).Cast<string>().ToList();

    private static CatalogoRegras ComRugby()
    {
        var c = CatalogoRegras.Padrao();
        c.Registrar(new RegraRugby());
        return c;
    }

    // ---------------------------------------------------------------- etapa: LeitorPartidas

    [Fact]
    public void LeitorSoChecaFormato()
    {
        var linhas = new[]
        {
            "# rodada 1", " Futebol ; Bahia ; 2 ; 0 ; Ávila ", "", "volei;A;3;3;B", "futebol;A;1;0", "futebol;A;-1;0;B",
            "futebol;A;1.0;0;B", "XADREZ;A;1;0;A", "futebol;A;+2;0;B", "futebol;A;1;0;B;C", "  # comentário",
        };
        dynamic r = Estatico("LeitorPartidas", "Ler", (IEnumerable<string>)linhas)!;
        var partidas = new List<(int, string, string, int, int, string)>();
        foreach (var item in (IEnumerable)r.Item1)
        {
            dynamic t = item;
            dynamic p = t.Item2;
            partidas.Add(((int)t.Item1, (string)p.Modalidade, (string)p.Mandante, (int)p.PlacarMandante,
                          (int)p.PlacarVisitante, (string)p.Visitante));
        }
        Assert.Equal(new[] { (2, "futebol", "Bahia", 2, 0, "Ávila"), (4, "volei", "A", 3, 3, "B"), (8, "xadrez", "A", 1, 0, "A") },
                     partidas);
        Assert.Equal(new[] { 5, 6, 7, 9, 10 }, ((IEnumerable)r.Item2).Cast<int>().ToArray());
    }

    // ---------------------------------------------------------------- etapa: Liga

    [Fact]
    public void LigaSeparaPorModalidadeComCatalogoProprio()
    {
        var liga = NovaLiga(ComRugby());
        liga.Registrar(NovaPartida("rugby", "Leões", 20, 10, "Touros"));
        liga.Registrar(NovaPartida("futebol", "A", 1, 1, "B"));
        liga.Registrar(NovaPartida("Rugby", "touros", 7, 7, "Ursos"));
        Assert.Equal(new[] { "futebol", "rugby" }, Lista(liga.Modalidades));
        Assert.Equal(new[] { "Leões: 4", "Ursos: 2", "Touros: 2" }, Lista(liga.Campeonato(" RUGBY ").Classificacao()));
        Assert.Equal(25, (int)liga.Campeonato("rugby").Aproveitamento("TOUROS"));
        Assert.Throws<KeyNotFoundException>(() => { liga.Campeonato("volei"); });
    }

    [Fact]
    public void LigaPropagaErrosSemCriarModalidade()
    {
        var liga = NovaLiga(CatalogoRegras.Padrao());
        Assert.Throws<ArgumentException>(() => { liga.Registrar(NovaPartida("rugby", "A", 1, 0, "B")); });
        Assert.Throws<ArgumentException>(() => { liga.Registrar(NovaPartida("volei", "A", 3, 3, "B")); });
        Assert.Throws<ArgumentException>(() => { liga.Registrar(NovaPartida("basquete", "A", 70, 60, " a ")); });
        Assert.Empty(Lista(liga.Modalidades));
        liga.Registrar(NovaPartida("basquete", "A", 70, 60, "B"));
        Assert.Throws<ArgumentException>(() => { liga.Registrar(NovaPartida("basquete", "C", 1, 1, "D")); });
        Assert.Equal(new[] { "A: 2", "B: 1" }, Lista(liga.Campeonato("basquete").Classificacao()));
    }

    // ---------------------------------------------------------------- etapa: RelatorioLiga com catálogo próprio

    [Fact]
    public void RelatorioLigaComCatalogoProprio()
    {
        var linhas = new[] { "rugby;Leões;20;10;Touros", "rugby;Touros;5;5;Ursos", "futebol;X;0;1;Y", "rugby;Ursos;1;0;Ursos",
                             "handebol;H;1;0" };
        Assert.Equal(new[] { "== futebol ==", "Y: 3", "X: 0", "lider: Y (100%)", "== rugby ==", "Leões: 4", "Ursos: 2",
                             "Touros: 2", "lider: Leões (100%)", "invalidas: 4, 5" },
                     Lista(Estatico("RelatorioLiga", "Gerar", (IEnumerable<string>)linhas, ComRugby())));
        Assert.Empty(Lista(Estatico("RelatorioLiga", "Gerar", (IEnumerable<string>)Array.Empty<string>(), ComRugby())));
    }

    // ---------------------------------------------------------------- integração: Pontuacao.Relatorio (fachada)

    [Fact]
    public void RelatorioDaFachadaExemplo()
    {
        var linhas = new List<string>
        {
            "# campeonato do bairro", "futebol;Bahia;2;0;Ávila", "Futebol;atlético;1;1;bahia", "volei;Leme;3;2;Gávea",
            "volei;Gávea;3;3;Leme", "basquete;A;80;80;B", "futebol;Ávila;3;1;Ceará", "volei;Gávea;3;0;Urca", "x;y;1;1;z",
            "futebol;Ceará;0;0;Atlético", "futebol;Ceará;0;1;Zumbi",
        };
        Assert.Equal(new List<string>
        {
            "== futebol ==", "Bahia: 4", "Zumbi: 3", "Ávila: 3", "atlético: 2", "Ceará: 1", "lider: Bahia (67%)",
            "== volei ==", "Gávea: 4", "Leme: 2", "Urca: 0", "lider: Gávea (67%)",
            "invalidas: 5, 6, 9",
        }, Pontuacao.Relatorio(linhas));
    }

    [Fact]
    public void RelatorioDaFachadaSoInvalidasOuVazio()
    {
        Assert.Equal(new List<string> { "invalidas: 1, 3" }, Pontuacao.Relatorio(new[] { "a;b", "", "futebol;A;1;0;a" }));
        Assert.Empty(Pontuacao.Relatorio(new[] { "", "# nada" }));
    }

    private static string Linha(Random rng)
    {
        var mods = new[] { "futebol", "Futebol", "volei", "basquete", "HANDEBOL", "xadrez" };
        var times = new[] { "Alfa", "alfa", "Beta", " Gama", "Delta ", "", "BETA" };
        var r = rng.Next(20);
        if (r == 0) return rng.Next(2) == 0 ? "" : "# comentário";
        if (r == 1) return "futebol;Alfa;1;0";
        if (r == 2) return $"futebol;Alfa;{rng.Next(-2, 3)}x;0;Beta";
        var mod = mods[rng.Next(mods.Length)];
        var pm = mod.StartsWith("v", StringComparison.OrdinalIgnoreCase) ? rng.Next(0, 4) : rng.Next(0, 15);
        var pv = mod.StartsWith("v", StringComparison.OrdinalIgnoreCase) ? rng.Next(0, 4) : rng.Next(0, 15);
        return $" {mod} ;{times[rng.Next(times.Length)]};{pm};{pv};{times[rng.Next(times.Length)]}";
    }

    [Fact]
    public void RelatorioAleatorioIgualAoOriginal()
    {
        var rng = new Random(4242);
        for (var caso = 0; caso < 300; caso++)
        {
            var linhas = Enumerable.Range(0, rng.Next(0, 25)).Select(_ => Linha(rng)).ToList();
            Assert.Equal(Original.Pontuacao.Relatorio(linhas), Pontuacao.Relatorio(linhas));
        }
    }

    [Fact]
    public void RelatorioFachadaIgualAoRelatorioLigaComCatalogoPadrao()
    {
        var rng = new Random(99);
        var linhas = Enumerable.Range(0, 60).Select(_ => Linha(rng)).ToList();
        Assert.Equal(Pontuacao.Relatorio(linhas),
                     Lista(Estatico("RelatorioLiga", "Gerar", (IEnumerable<string>)linhas, CatalogoRegras.Padrao())));
    }

    [Fact]
    public void RelatorioGoleadaDoHandebolEDesempatesPorVitorias()
    {
        var linhas = new[] { "handebol;A;20;10;B", "handebol;B;15;14;C", "handebol;C;30;30;A", "handebol;C;9;8;A",
                             "basquete;X;90;80;Y", "basquete;Y;70;60;X" };
        Assert.Equal(new List<string>
        {
            "== basquete ==", "X: 3", "Y: 3", "lider: X (75%)",
            "== handebol ==", "A: 4", "C: 3", "B: 2", "lider: A (44%)",
        }, Pontuacao.Relatorio(linhas));
    }
}
