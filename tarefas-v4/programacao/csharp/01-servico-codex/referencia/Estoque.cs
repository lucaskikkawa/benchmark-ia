namespace Solucao;

public class Estoque
{
    private readonly Dictionary<string, int> _inicial;
    private readonly Dictionary<string, int> _livre;

    public Estoque(IReadOnlyDictionary<string, int> inicial)
        : this(new Dictionary<string, int>(inicial, StringComparer.Ordinal),
               new Dictionary<string, int>(inicial, StringComparer.Ordinal))
    {
    }

    private Estoque(Dictionary<string, int> inicial, Dictionary<string, int> livre)
    {
        _inicial = inicial;
        _livre = livre;
    }

    public int Saldo(string sku) => _livre.GetValueOrDefault(sku);

    public IReadOnlyDictionary<string, int> SaldosIniciais() =>
        new Dictionary<string, int>(_inicial, StringComparer.Ordinal);

    public Estoque Copiar() =>
        new(new Dictionary<string, int>(_inicial, StringComparer.Ordinal),
            new Dictionary<string, int>(_livre, StringComparer.Ordinal));

    public bool Trocar(IReadOnlyDictionary<string, int> liberar,
                       IReadOnlyDictionary<string, int> reter)
    {
        var novosSaldos = new Dictionary<string, int>(StringComparer.Ordinal);
        foreach (var (sku, quantidade) in liberar)
            novosSaldos[sku] = _livre[sku] + quantidade;

        foreach (var (sku, quantidade) in reter)
        {
            if (quantidade <= 0 || !_livre.TryGetValue(sku, out int saldo))
                return false;

            int disponivel = novosSaldos.GetValueOrDefault(sku, saldo);
            if (quantidade > disponivel)
                return false;

            novosSaldos[sku] = disponivel - quantidade;
        }

        foreach (var (sku, saldo) in novosSaldos)
            _livre[sku] = saldo;

        return true;
    }
}
