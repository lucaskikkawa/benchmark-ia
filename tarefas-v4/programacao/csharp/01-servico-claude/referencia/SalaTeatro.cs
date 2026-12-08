using System.Text.RegularExpressions;

namespace Solucao;

/// <summary>Mapa de assentos de um teatro com reservas por cliente.</summary>
public sealed class SalaTeatro
{
    /// <summary>Máximo de assentos reservados por um mesmo cliente.</summary>
    public const int MaxPorCliente = 8;

    /// <summary>Preço dos assentos das fileiras A a C.</summary>
    public const decimal PrecoFrente = 47.50m;

    /// <summary>Preço dos assentos das demais fileiras.</summary>
    public const decimal PrecoDemais = 33.30m;

    private const string Bloqueado = "\0bloqueado"; // marcador interno (não é cliente válido)
    private static readonly Regex Codigo = new(@"^([A-Z])([1-9][0-9]*)$", RegexOptions.CultureInvariant);

    private readonly int _fileiras;
    private readonly int _porFileira;
    private readonly string?[,] _donos; // [fileira, assento] -> cliente, Bloqueado ou null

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

    /// <summary>Assentos bloqueados.</summary>
    public int Bloqueados { get; private set; }

    /// <summary>Total de assentos da sala.</summary>
    public int Capacidade => _fileiras * _porFileira;

    public bool EstaLivre(string assento)
    {
        var (f, a) = Ler(assento);
        return _donos[f, a] is null;
    }

    public IReadOnlyList<string> Reservar(string cliente, int quantidade, bool preferirCentro = false)
    {
        cliente = Chave(cliente);
        ArgumentOutOfRangeException.ThrowIfLessThan(quantidade, 1);
        ValidarLimite(cliente, quantidade);
        for (var f = 0; f < _fileiras; f++)
        {
            // inícios possíveis de blocos livres nesta fileira
            var inicios = new List<int>();
            var seguidos = 0;
            for (var a = 0; a < _porFileira; a++)
            {
                seguidos = _donos[f, a] is null ? seguidos + 1 : 0;
                if (seguidos >= quantidade) inicios.Add(a - quantidade + 1);
            }
            if (inicios.Count == 0) continue;
            // centro: |(2*inicio + quantidade - 1) - (porFileira - 1)| em dobro, sem frações; empate -> menor
            var inicio = preferirCentro
                ? inicios.OrderBy(i => Math.Abs(2 * i + quantidade - _porFileira)).ThenBy(i => i).First()
                : inicios[0];
            var codigos = new List<string>();
            for (var i = inicio; i < inicio + quantidade; i++)
            {
                Ocupar(f, i, cliente);
                codigos.Add(Formatar(f, i));
            }
            return codigos;
        }
        throw new InvalidOperationException($"não há {quantidade} assentos contíguos livres");
    }

    /// <summary>Tira o assento de uso (não pode ser reservado nem conta em Livres).</summary>
    public void Bloquear(string assento)
    {
        var (f, a) = Ler(assento);
        if (_donos[f, a] == Bloqueado) return;
        if (_donos[f, a] is not null) throw new InvalidOperationException("assento reservado não pode ser bloqueado");
        _donos[f, a] = Bloqueado;
        Livres--;
        Bloqueados++;
    }

    public void ReservarEspecificos(string cliente, IEnumerable<string> assentos)
    {
        cliente = Chave(cliente);
        ArgumentNullException.ThrowIfNull(assentos);
        var posicoes = assentos.Select(Ler).ToList();
        if (posicoes.Count == 0) throw new ArgumentException("lista de assentos vazia", nameof(assentos));
        if (posicoes.Distinct().Count() != posicoes.Count) throw new ArgumentException("assento repetido", nameof(assentos));
        if (posicoes.Any(p => _donos[p.Fileira, p.Assento] is not null))
            throw new InvalidOperationException("assento já reservado ou bloqueado");
        ValidarLimite(cliente, posicoes.Count);
        foreach (var (f, a) in posicoes) Ocupar(f, a, cliente);
    }

    /// <summary>Libera só os assentos indicados do cliente (tudo ou nada); retorna quantos.</summary>
    public int Cancelar(string cliente, IEnumerable<string> assentos)
    {
        cliente = Chave(cliente);
        var posicoes = LerLista(assentos);
        ExigirDono(cliente, posicoes);
        foreach (var (f, a) in posicoes) _donos[f, a] = null;
        Livres += posicoes.Count;
        return posicoes.Count;
    }

    public int Cancelar(string cliente)
    {
        cliente = Chave(cliente);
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

    /// <summary>Passa os assentos de um cliente para outro (tudo ou nada); retorna quantos.</summary>
    public int Transferir(string de, string para, IEnumerable<string> assentos)
    {
        de = Chave(de);
        para = Chave(para);
        if (de == para) throw new ArgumentException("origem e destino são o mesmo cliente", nameof(para));
        var posicoes = LerLista(assentos);
        ExigirDono(de, posicoes);
        ValidarLimite(para, posicoes.Count);
        foreach (var (f, a) in posicoes) _donos[f, a] = para;
        return posicoes.Count;
    }

    /// <summary>Soma dos preços; com 6+ assentos, 12,5% de desconto arredondado meio-para-cima.</summary>
    public decimal ValorDe(string cliente) => ValorDos(AssentosDe(cliente));

    /// <summary>Valor de uma lista de códigos (só o formato é validado: letra A-Z + número sem zero
    /// à esquerda); fileiras A-C custam PrecoFrente, as demais PrecoDemais; 6+ assentos: -12,5%.</summary>
    public static decimal ValorDos(IEnumerable<string> assentos)
    {
        ArgumentNullException.ThrowIfNull(assentos);
        var quantidade = 0;
        var soma = 0m;
        foreach (var assento in assentos)
        {
            if (assento is null || !Codigo.IsMatch(assento)) throw new ArgumentException($"código de assento inválido: {assento}", nameof(assentos));
            quantidade++;
            soma += assento[0] <= 'C' ? PrecoFrente : PrecoDemais;
        }
        // Math.Round usa o arredondamento bancário por padrão: AwayFromZero é o "meio para cima".
        return quantidade >= 6 ? Math.Round(soma * 0.875m, 2, MidpointRounding.AwayFromZero) : soma;
    }

    /// <summary>Instantâneo das reservas: cliente (chave normalizada, em ordem ordinal) -> AssentosDe.</summary>
    public IReadOnlyDictionary<string, IReadOnlyList<string>> Reservas()
    {
        var clientes = new SortedSet<string>(StringComparer.Ordinal);
        foreach (var dono in _donos) if (dono is not null && dono != Bloqueado) clientes.Add(dono);
        return clientes.ToDictionary(c => c, c => AssentosDe(c), StringComparer.Ordinal);
    }

    public IReadOnlyList<string> AssentosDe(string cliente)
    {
        cliente = Chave(cliente);
        var resultado = new List<string>();
        // Varre em ordem de fileira e número, então já sai ordenado numericamente.
        for (var f = 0; f < _fileiras; f++)
            for (var a = 0; a < _porFileira; a++)
                if (_donos[f, a] == cliente) resultado.Add(Formatar(f, a));
        return resultado;
    }

    private void ValidarLimite(string cliente, int novos)
    {
        var atuais = 0;
        foreach (var dono in _donos) if (dono == cliente) atuais++;
        if (atuais + novos > MaxPorCliente)
            throw new InvalidOperationException($"{cliente} passaria de {MaxPorCliente} assentos");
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

    private List<(int Fileira, int Assento)> LerLista(IEnumerable<string> assentos)
    {
        ArgumentNullException.ThrowIfNull(assentos);
        var posicoes = assentos.Select(Ler).ToList();
        if (posicoes.Count == 0) throw new ArgumentException("lista de assentos vazia", nameof(assentos));
        if (posicoes.Distinct().Count() != posicoes.Count) throw new ArgumentException("assento repetido", nameof(assentos));
        return posicoes;
    }

    private void ExigirDono(string cliente, List<(int Fileira, int Assento)> posicoes)
    {
        if (posicoes.Any(p => _donos[p.Fileira, p.Assento] != cliente))
            throw new InvalidOperationException("assento não pertence ao cliente");
    }

    /// <summary>Valida e normaliza: sem espaços nas pontas e sem diferenciar maiúsculas (invariante).</summary>
    private static string Chave(string cliente)
    {
        if (string.IsNullOrWhiteSpace(cliente)) throw new ArgumentException("cliente inválido", nameof(cliente));
        return cliente.Trim().ToUpperInvariant();
    }
}
