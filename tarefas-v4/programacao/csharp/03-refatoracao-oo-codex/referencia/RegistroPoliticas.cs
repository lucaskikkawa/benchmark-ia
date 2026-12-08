using System.Text;

namespace Solucao;

public readonly record struct MeioResolvido(string Chave, IPoliticaEstorno Politica);

public sealed class RegistroPoliticas
{
    private readonly Dictionary<string, IPoliticaEstorno> _politicas;
    private readonly Dictionary<string, string> _aliases;

    public RegistroPoliticas(IEnumerable<IPoliticaEstorno> politicas, IReadOnlyDictionary<string, string> aliases)
    {
        _politicas = new Dictionary<string, IPoliticaEstorno>(StringComparer.Ordinal);
        _aliases = new Dictionary<string, string>(StringComparer.Ordinal);

        foreach (var politica in politicas)
        {
            var chave = Normalizar(politica.Meio);
            _politicas[chave] = politica;
        }

        foreach (var (alias, destino) in aliases)
        {
            var chave = Normalizar(alias);
            _aliases[chave] = Normalizar(destino);
        }
    }

    public static string Normalizar(string meio) =>
        meio.Trim().Normalize(NormalizationForm.FormC);

    public MeioResolvido Resolver(string meio)
    {
        if (TentarResolver(meio, out var resultado))
            return resultado;

        throw new ArgumentException("Meio de pagamento desconhecido.", nameof(meio));
    }

    public bool TentarResolver(string meio, out MeioResolvido resultado)
    {
        var visitados = new HashSet<string>(StringComparer.Ordinal);
        var chave = Normalizar(meio);

        while (visitados.Add(chave))
        {
            if (_politicas.TryGetValue(chave, out var politica))
            {
                resultado = new MeioResolvido(chave, politica);
                return true;
            }

            if (!_aliases.TryGetValue(chave, out var destino))
                break;

            chave = destino;
        }

        resultado = default;
        return false;
    }
}
