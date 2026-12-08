using System.Text;

namespace Solucao;

public enum StatusReserva { Confirmada, CheckInRealizado, Concluida, Cancelada }

public record Mesa(string Codigo, int Capacidade, bool AreaExterna);

public record SolicitacaoReserva(
    string Cliente, int Pessoas, DateTime Inicio, TimeSpan Duracao,
    bool PrefereAreaExterna = false, bool ExigirAreaExterna = false, string? ChaveIdempotencia = null);

public record SolicitacaoNormalizada(
    string Cliente, int Pessoas, DateTime Inicio, DateTime Fim, TimeSpan Duracao,
    bool PrefereAreaExterna, bool ExigirAreaExterna, string? ChaveIdempotencia);

public record Reserva(
    Guid Id, string CodigoMesa, string Cliente, int Pessoas, DateTime Inicio,
    TimeSpan Duracao, StatusReserva Status, decimal ValorFinal, decimal MultaCancelamento = 0m);

public class SemMesaDisponivelException(string message) : InvalidOperationException(message);

public static class ValidadorReserva
{
    public static string NormalizarTexto(string texto)
    {
        if (string.IsNullOrWhiteSpace(texto))
            throw new ArgumentException("Texto não pode ser nulo ou vazio.", nameof(texto));
        string nfc = texto.Normalize(NormalizationForm.FormC);
        return string.Join(' ', nfc.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries));
    }

    public static string NormalizarCodigo(string codigo) => NormalizarTexto(codigo).ToUpperInvariant();

    public static void ValidarSemFuso(DateTime valor, string nomeParametro)
    {
        if (valor.Kind != DateTimeKind.Unspecified)
            throw new ArgumentException("DateTime deve ter DateTimeKind.Unspecified.", nomeParametro);
    }

    public static Mesa ValidarMesa(string codigo, int capacidade, bool areaExterna = false)
    {
        string codigoNorm = NormalizarCodigo(codigo);
        if (capacidade < 1) throw new ArgumentOutOfRangeException(nameof(capacidade));
        return new Mesa(codigoNorm, capacidade, areaExterna);
    }

    public static SolicitacaoNormalizada NormalizarSolicitacao(SolicitacaoReserva solicitacao)
    {
        ArgumentNullException.ThrowIfNull(solicitacao);
        string cliente = NormalizarTexto(solicitacao.Cliente);
        string? chave = solicitacao.ChaveIdempotencia is null ? null : NormalizarTexto(solicitacao.ChaveIdempotencia);
        ValidarSemFuso(solicitacao.Inicio, nameof(solicitacao.Inicio));
        if (solicitacao.Pessoas < 1) throw new ArgumentOutOfRangeException(nameof(solicitacao.Pessoas));
        if (solicitacao.Duracao <= TimeSpan.Zero) throw new ArgumentOutOfRangeException(nameof(solicitacao.Duracao));
        return new(cliente, solicitacao.Pessoas, solicitacao.Inicio, solicitacao.Inicio + solicitacao.Duracao,
            solicitacao.Duracao, solicitacao.PrefereAreaExterna, solicitacao.ExigirAreaExterna, chave);
    }
}
