namespace Solucao;

public class ServicoDeReservas
{
    public ServicoDeReservas(IReadOnlyDictionary<string, int> estoqueInicial) { }

    public int Saldo(string sku) => 0;

    public bool Reservar(string codigo, IReadOnlyDictionary<string, int> itens) => false;

    public bool Alterar(string codigo, IReadOnlyDictionary<string, int> itens) => false;

    public bool Confirmar(string codigo) => false;

    public bool Cancelar(string codigo) => false;
    public int? ExecutarLote(IReadOnlyList<OperacaoReserva> operacoes) => 0;

    public IReadOnlyList<LinhaEstoque> Resumo() => [];

    public AuditoriaReserva ExecutarLoteAuditado(
        IReadOnlyList<OperacaoReserva> operacoes, bool simular = false) =>
        new(0, [], [], [], []);
}
