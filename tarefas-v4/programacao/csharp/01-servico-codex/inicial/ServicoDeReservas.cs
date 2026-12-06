namespace Solucao;

public class ServicoDeReservas
{
    public ServicoDeReservas(IReadOnlyDictionary<string, int> estoqueInicial) { }

    public int Saldo(string sku) => 0;

    public bool Reservar(string codigo, IReadOnlyDictionary<string, int> itens) => false;

    public bool Cancelar(string codigo) => false;
}
