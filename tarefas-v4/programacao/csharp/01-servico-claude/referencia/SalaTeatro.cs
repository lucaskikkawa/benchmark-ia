using System.Text.RegularExpressions;

namespace Solucao;

/// <summary>Mapa de assentos de um teatro com reservas por cliente.</summary>
public sealed class SalaTeatro
{
    private static readonly Regex Codigo = new(@"^([A-Z])([1-9][0-9]*)$", RegexOptions.CultureInvariant);

    private readonly int _fileiras;
    private readonly int _porFileira;
    private readonly string?[,] _donos; // [fileira, assento] -> cliente ou null

    public SalaTeatro(int fileiras, int assentosPorFileira)
    {
        ArgumentOutOfRangeException.ThrowIfLessThan(fileiras, 1);
        ArgumentOutOfRangeException.ThrowIfGreaterThan(fileiras, 26);
        ArgumentOutOfRangeException.ThrowIfLessThan(assentosPorFileira, 1);
        _fileiras = fileiras;
        _porFileira = assentosPorFileira;
        _donos = new string?[fileiras, assentosPorFileira];
        Livres = fileiras * assentosPorFileira;
    }

    public int Livres { get; private set; }

    public bool EstaLivre(string assento)
    {
        var (f, a) = Ler(assento);
        return _donos[f, a] is null;
    }

    public IReadOnlyList<string> Reservar(string cliente, int quantidade)
    {
        ValidarCliente(cliente);
        ArgumentOutOfRangeException.ThrowIfLessThan(quantidade, 1);
        for (var f = 0; f < _fileiras; f++)
        {
            var seguidos = 0;
            for (var a = 0; a < _porFileira; a++)
            {
                seguidos = _donos[f, a] is null ? seguidos + 1 : 0;
                if (seguidos == quantidade)
                {
                    var inicio = a - quantidade + 1;
                    var codigos = new List<string>();
                    for (var i = inicio; i <= a; i++)
                    {
                        Ocupar(f, i, cliente);
                        codigos.Add(Formatar(f, i));
                    }
                    return codigos;
                }
            }
        }
        throw new InvalidOperationException($"não há {quantidade} assentos contíguos livres");
    }

    public void ReservarEspecificos(string cliente, IEnumerable<string> assentos)
    {
        ValidarCliente(cliente);
        ArgumentNullException.ThrowIfNull(assentos);
        var posicoes = assentos.Select(Ler).ToList();
        if (posicoes.Count == 0) throw new ArgumentException("lista de assentos vazia", nameof(assentos));
        if (posicoes.Distinct().Count() != posicoes.Count) throw new ArgumentException("assento repetido", nameof(assentos));
        if (posicoes.Any(p => _donos[p.Fileira, p.Assento] is not null))
            throw new InvalidOperationException("assento já reservado");
        foreach (var (f, a) in posicoes) Ocupar(f, a, cliente);
    }

    public int Cancelar(string cliente)
    {
        ValidarCliente(cliente);
        var liberados = 0;
        for (var f = 0; f < _fileiras; f++)
            for (var a = 0; a < _porFileira; a++)
                if (_donos[f, a] == cliente)
                {
                    _donos[f, a] = null;
                    liberados++;
                }
        Livres += liberados;
        return liberados;
    }

    public IReadOnlyList<string> AssentosDe(string cliente)
    {
        ValidarCliente(cliente);
        var resultado = new List<string>();
        // Varre em ordem de fileira e número, então já sai ordenado numericamente.
        for (var f = 0; f < _fileiras; f++)
            for (var a = 0; a < _porFileira; a++)
                if (_donos[f, a] == cliente) resultado.Add(Formatar(f, a));
        return resultado;
    }

    private void Ocupar(int fileira, int assento, string cliente)
    {
        _donos[fileira, assento] = cliente;
        Livres--;
    }

    private (int Fileira, int Assento) Ler(string assento)
    {
        var m = assento is null ? null : Codigo.Match(assento);
        if (m is null || !m.Success) throw new ArgumentException($"código de assento inválido: {assento}", nameof(assento));
        var fileira = m.Groups[1].Value[0] - 'A';
        if (!int.TryParse(m.Groups[2].Value, out var numero) || fileira >= _fileiras || numero > _porFileira)
            throw new ArgumentException($"assento fora da sala: {assento}", nameof(assento));
        return (fileira, numero - 1);
    }

    private static string Formatar(int fileira, int assento) => $"{(char)('A' + fileira)}{assento + 1}";

    private static void ValidarCliente(string cliente)
    {
        if (string.IsNullOrWhiteSpace(cliente)) throw new ArgumentException("cliente inválido", nameof(cliente));
    }
}
