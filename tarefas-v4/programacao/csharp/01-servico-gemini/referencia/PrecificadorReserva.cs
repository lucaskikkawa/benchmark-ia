namespace Solucao;

public record PoliticaTarifaria(
    decimal ValorBasePorPessoaHora = 25.00m, decimal AdicionalAreaExterna = 0.20m,
    decimal DescontoGrupoGrande = 0.10m, int MinimoGrupoGrande = 6, decimal PercentualMultaCancelamento = 0.30m);

public record ResumoFinanceiro(decimal ValorBruto, decimal AcrescimoAreaExterna, decimal DescontoGrupo, decimal ValorFinal);
public record ResumoFaturamento(decimal ReceitaConfirmada, decimal ReceitaConcluida, decimal ReceitaMultas, decimal ReceitaTotal, int QuantidadeAtivas, int QuantidadeCanceladas);

public class PrecificadorReserva
{
    public PoliticaTarifaria Politica { get; }

    public PrecificadorReserva(PoliticaTarifaria? politica = null)
    {
        var p = politica ?? new PoliticaTarifaria();
        if (p.ValorBasePorPessoaHora <= 0m || p.AdicionalAreaExterna < 0m ||
            p.DescontoGrupoGrande is < 0m or > 1m || p.MinimoGrupoGrande < 1 ||
            p.PercentualMultaCancelamento is < 0m or > 1m)
            throw new ArgumentOutOfRangeException(nameof(politica), "Parâmetros tarifários inválidos.");
        Politica = p;
    }

    private static decimal Arredondar(decimal valor) => Math.Round(valor, 2, MidpointRounding.AwayFromZero);

    public ResumoFinanceiro CalcularTarifa(SolicitacaoNormalizada solicitacao, Mesa mesa)
    {
        ArgumentNullException.ThrowIfNull(solicitacao);
        ArgumentNullException.ThrowIfNull(mesa);
        ValidadorReserva.ValidarSemFuso(solicitacao.Inicio, nameof(solicitacao));
        ValidadorReserva.ValidarSemFuso(solicitacao.Fim, nameof(solicitacao));
        if (solicitacao.Duracao <= TimeSpan.Zero || solicitacao.Fim != solicitacao.Inicio + solicitacao.Duracao)
            throw new ArgumentException("Intervalo da solicitação inconsistente.", nameof(solicitacao));
        if (solicitacao.Pessoas < 1) throw new ArgumentOutOfRangeException(nameof(solicitacao));
        if (mesa.Capacidade < solicitacao.Pessoas) throw new InvalidOperationException("Capacidade insuficiente.");
        decimal horas = (decimal)solicitacao.Duracao.Ticks / TimeSpan.TicksPerHour;
        decimal bruto = Arredondar(solicitacao.Pessoas * horas * Politica.ValorBasePorPessoaHora);
        decimal acrescimo = mesa.AreaExterna ? Arredondar(bruto * Politica.AdicionalAreaExterna) : 0.00m;
        decimal subtotal = bruto + acrescimo;
        decimal desconto = solicitacao.Pessoas >= Politica.MinimoGrupoGrande ? Arredondar(subtotal * Politica.DescontoGrupoGrande) : 0.00m;
        return new(bruto, acrescimo, desconto, subtotal - desconto);
    }

    public decimal CalcularMultaCancelamento(decimal valorFinal, DateTime inicioReserva, DateTime horarioCancelamento)
    {
        ValidadorReserva.ValidarSemFuso(inicioReserva, nameof(inicioReserva));
        ValidadorReserva.ValidarSemFuso(horarioCancelamento, nameof(horarioCancelamento));
        if (valorFinal < 0m) throw new ArgumentOutOfRangeException(nameof(valorFinal));
        return horarioCancelamento <= inicioReserva.AddHours(-2) ? 0.00m : Arredondar(valorFinal * Politica.PercentualMultaCancelamento);
    }

    public double CalcularTaxaOcupacao(int totalMesas, IEnumerable<Reserva> reservas, DateTime inicioJanela, DateTime fimJanela)
    {
        ArgumentNullException.ThrowIfNull(reservas);
        ValidadorReserva.ValidarSemFuso(inicioJanela, nameof(inicioJanela));
        ValidadorReserva.ValidarSemFuso(fimJanela, nameof(fimJanela));
        if (inicioJanela >= fimJanela) throw new ArgumentException("inicioJanela deve ser anterior a fimJanela.");
        if (totalMesas < 0) throw new ArgumentOutOfRangeException(nameof(totalMesas));
        if (totalMesas == 0) return 0.0;
        long ticksOcupados = 0;
        foreach (var r in reservas)
        {
            if (r.Status == StatusReserva.Cancelada) continue;
            var ini = r.Inicio > inicioJanela ? r.Inicio : inicioJanela;
            var fim = r.Inicio + r.Duracao < fimJanela ? r.Inicio + r.Duracao : fimJanela;
            if (fim > ini) ticksOcupados += (fim - ini).Ticks;
        }
        decimal totalDisponivel = (decimal)totalMesas * (fimJanela - inicioJanela).Ticks;
        return (double)Math.Round((decimal)ticksOcupados / totalDisponivel, 4, MidpointRounding.AwayFromZero);
    }

    public ResumoFaturamento CalcularFaturamento(IEnumerable<Reserva> reservas, DateTime inicioJanela, DateTime fimJanela)
    {
        ArgumentNullException.ThrowIfNull(reservas);
        ValidadorReserva.ValidarSemFuso(inicioJanela, nameof(inicioJanela));
        ValidadorReserva.ValidarSemFuso(fimJanela, nameof(fimJanela));
        if (inicioJanela >= fimJanela) throw new ArgumentException("inicioJanela deve ser anterior a fimJanela.");
        decimal recConf = 0m, recConc = 0m, recMulta = 0m;
        int ativas = 0, canceladas = 0;
        foreach (var r in reservas)
        {
            if (r is null) throw new ArgumentException("Reserva nula na coleção.", nameof(reservas));
            if (r.Inicio < inicioJanela || r.Inicio >= fimJanela) continue;
            if (r.Status == StatusReserva.Cancelada) { recMulta += r.MultaCancelamento; canceladas++; }
            else
            {
                ativas++;
                if (r.Status == StatusReserva.Concluida) recConc += r.ValorFinal;
                else recConf += r.ValorFinal;
            }
        }
        return new(recConf, recConc, recMulta, recConf + recConc + recMulta, ativas, canceladas);
    }
}
