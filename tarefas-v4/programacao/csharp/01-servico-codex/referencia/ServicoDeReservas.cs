namespace Solucao;

public class ServicoDeReservas
{
    private readonly Dictionary<string, int> _estoque;
    private readonly Dictionary<string, Dictionary<string, int>> _reservas = new(StringComparer.Ordinal);

    public ServicoDeReservas(IReadOnlyDictionary<string, int> estoqueInicial)
    {
        _estoque = new Dictionary<string, int>(estoqueInicial, StringComparer.Ordinal);
    }

    public int Saldo(string sku) => _estoque.GetValueOrDefault(sku);

    public bool Reservar(string codigo, IReadOnlyDictionary<string, int> itens)
    {
        if (_reservas.ContainsKey(codigo) || itens.Count == 0)
            return false;

        var reserva = new Dictionary<string, int>(itens, StringComparer.Ordinal);
        foreach (var (sku, quantidade) in reserva)
        {
            if (quantidade <= 0 || !_estoque.TryGetValue(sku, out var disponivel) || quantidade > disponivel)
                return false;
        }

        foreach (var (sku, quantidade) in reserva)
            _estoque[sku] -= quantidade;

        _reservas.Add(codigo, reserva);
        return true;
    }

    public bool Cancelar(string codigo)
    {
        if (!_reservas.Remove(codigo, out var reserva))
            return false;

        foreach (var (sku, quantidade) in reserva)
            _estoque[sku] += quantidade;

        return true;
    }
}
