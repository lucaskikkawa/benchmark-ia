namespace Solucao;

public class Estoque
{
    public Estoque(IReadOnlyDictionary<string, int> inicial) { }

    public int Saldo(string sku) => 0;

    public IReadOnlyDictionary<string, int> SaldosIniciais() => new Dictionary<string, int>();

    public Estoque Copiar() => this;

    public bool Trocar(IReadOnlyDictionary<string, int> liberar,
                       IReadOnlyDictionary<string, int> reter) => false;
}
