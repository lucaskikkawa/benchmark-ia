using System.Globalization;

namespace Solucao;

/// <summary>Partida lida de uma linha de texto (modalidade em minúsculas, nomes sem espaços nas pontas).</summary>
public sealed record Partida(string Modalidade, string Mandante, int PlacarMandante, int PlacarVisitante, string Visitante);

/// <summary>Converte linhas "modalidade;mandante;placar;placar;visitante" em partidas (só o formato).</summary>
public static class LeitorPartidas
{
    /// <summary>Partidas com o número da linha (1-based) e as linhas com formato inválido (não tem 5
    /// campos ou placar que não é só dígitos). Linhas vazias ou começando com '#' são ignoradas.</summary>
    public static (IReadOnlyList<(int Linha, Partida Partida)> Partidas, IReadOnlyList<int> Invalidas) Ler(IEnumerable<string> linhas)
    {
        var partidas = new List<(int, Partida)>();
        var invalidas = new List<int>();
        var numero = 0;
        foreach (var bruta in linhas)
        {
            numero++;
            var linha = (bruta ?? "").Trim();
            if (linha == "" || linha.StartsWith('#')) continue;
            var c = linha.Split(';').Select(x => x.Trim()).ToArray();
            if (c.Length == 5 && Placar(c[2], out var pm) && Placar(c[3], out var pv))
                partidas.Add((numero, new Partida(c[0].ToLowerInvariant(), c[1], pm, pv, c[4])));
            else
                invalidas.Add(numero);
        }
        return (partidas, invalidas);
    }

    private static bool Placar(string texto, out int valor) =>
        int.TryParse(texto, NumberStyles.None, CultureInfo.InvariantCulture, out valor);
}

/// <summary>Um Campeonato por modalidade, com as regras de um CatalogoRegras.</summary>
public sealed class Liga
{
    private readonly CatalogoRegras _catalogo;
    private readonly SortedDictionary<string, Campeonato> _campeonatos = new(StringComparer.Ordinal);

    public Liga(CatalogoRegras catalogo) => _catalogo = catalogo ?? throw new ArgumentNullException(nameof(catalogo));

    /// <summary>Modalidades (minúsculas) com ao menos uma partida registrada, em ordem ordinal.</summary>
    public IReadOnlyList<string> Modalidades => _campeonatos.Keys.ToList();

    /// <summary>Registra no campeonato da modalidade; exceções da regra/catálogo/campeonato se propagam
    /// e, em erro, nada muda (nem a modalidade passa a existir).</summary>
    public void Registrar(Partida partida)
    {
        ArgumentNullException.ThrowIfNull(partida);
        var chave = partida.Modalidade.Trim().ToLowerInvariant();
        var campeonato = _campeonatos.TryGetValue(chave, out var existente) ? existente : new Campeonato(_catalogo.Obter(chave));
        campeonato.RegistrarPartida(partida.Mandante, partida.PlacarMandante, partida.PlacarVisitante, partida.Visitante);
        _campeonatos[chave] = campeonato;
    }

    public Campeonato Campeonato(string modalidade) =>
        _campeonatos.TryGetValue((modalidade ?? "").Trim().ToLowerInvariant(), out var c) ? c : throw new KeyNotFoundException(modalidade);
}

/// <summary>Relatório de texto da liga (o mesmo de Pontuacao.Relatorio, para qualquer catálogo).</summary>
public static class RelatorioLiga
{
    public static IReadOnlyList<string> Gerar(IEnumerable<string> linhas, CatalogoRegras catalogo)
    {
        var (partidas, invalidasDeFormato) = LeitorPartidas.Ler(linhas);
        var liga = new Liga(catalogo);
        var invalidas = new List<int>(invalidasDeFormato);
        foreach (var (numero, partida) in partidas)
        {
            try
            {
                liga.Registrar(partida);
            }
            catch (ArgumentException)
            {
                invalidas.Add(numero);
            }
        }
        var saida = new List<string>();
        foreach (var modalidade in liga.Modalidades)
        {
            var campeonato = liga.Campeonato(modalidade);
            var classificacao = campeonato.Classificacao();
            var lider = classificacao[0][..classificacao[0].LastIndexOf(": ", StringComparison.Ordinal)];
            saida.Add($"== {modalidade} ==");
            saida.AddRange(classificacao);
            saida.Add($"lider: {lider} ({campeonato.Aproveitamento(lider).ToString(CultureInfo.InvariantCulture)}%)");
        }
        if (invalidas.Count > 0) saida.Add("invalidas: " + string.Join(", ", invalidas.Order()));
        return saida;
    }
}
