namespace Solucao;

public record DiferencaEstoque(string Sku, int Livre, int Reservado, int Confirmado);

public record PassoReserva(
    int Indice,
    string Tipo,
    string Codigo,
    IReadOnlyList<DiferencaEstoque> Diferencas);

public record AuditoriaReserva(
    int? Falha,
    IReadOnlyList<LinhaEstoque> Antes,
    IReadOnlyList<LinhaEstoque> Depois,
    IReadOnlyList<DiferencaEstoque> Diferencas,
    IReadOnlyList<PassoReserva> Passos);


public static class LoteReservas
{
    public static bool ValidaForma(OperacaoReserva operacao) => false;

    public static int? PrimeiraFalha(IReadOnlyList<OperacaoReserva> operacoes,
        Func<OperacaoReserva, bool> executar) => 0;
}
