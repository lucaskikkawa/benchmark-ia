namespace Solucao;

public enum StatusReserva
{
    Confirmada,
    CheckInRealizado,
    Cancelada
}

public record Mesa(string Codigo, int Capacidade, bool AreaExterna);

public record Reserva(
    Guid Id,
    string CodigoMesa,
    string Cliente,
    int Pessoas,
    DateTime Inicio,
    TimeSpan Duracao,
    StatusReserva Status);

public class SemMesaDisponivelException : InvalidOperationException
{
    public SemMesaDisponivelException(string message) : base(message) { }
}

public class ReservaServico
{
    private readonly TimeSpan _intervaloLimpeza;
    private readonly Dictionary<string, Mesa> _mesas = new(StringComparer.Ordinal);
    private readonly Dictionary<Guid, Reserva> _reservas = new();

    public ReservaServico(TimeSpan? intervaloLimpeza = null)
    {
        var limpeza = intervaloLimpeza ?? TimeSpan.FromMinutes(15);
        if (limpeza < TimeSpan.Zero)
        {
            throw new ArgumentOutOfRangeException(nameof(intervaloLimpeza), "Intervalo de limpeza deve ser >= 0.");
        }
        _intervaloLimpeza = limpeza;
    }

    public void AdicionarMesa(string codigo, int capacidade, bool areaExterna = false)
    {
        if (string.IsNullOrWhiteSpace(codigo))
        {
            throw new ArgumentException("Código da mesa não pode ser vazio.", nameof(codigo));
        }
        if (capacidade < 1)
        {
            throw new ArgumentOutOfRangeException(nameof(capacidade), "Capacidade deve ser >= 1.");
        }
        if (_mesas.ContainsKey(codigo))
        {
            throw new InvalidOperationException($"Mesa '{codigo}' já cadastrada.");
        }
        _mesas[codigo] = new Mesa(codigo, capacidade, areaExterna);
    }

    private bool MesaEstaLivre(string codigoMesa, DateTime inicio, DateTime fim)
    {
        foreach (var r in _reservas.Values)
        {
            if (r.Status == StatusReserva.Cancelada || !string.Equals(r.CodigoMesa, codigoMesa, StringComparison.Ordinal))
            {
                continue;
            }
            var rFim = r.Inicio + r.Duracao;
            if (inicio < rFim + _intervaloLimpeza && r.Inicio < fim + _intervaloLimpeza)
            {
                return false;
            }
        }
        return true;
    }

    public Reserva CriarReserva(
        string cliente,
        int pessoas,
        DateTime inicio,
        TimeSpan duracao,
        bool prefereAreaExterna = false,
        bool exigirAreaExterna = false)
    {
        if (string.IsNullOrWhiteSpace(cliente))
        {
            throw new ArgumentException("Nome do cliente não pode ser vazio.", nameof(cliente));
        }
        if (pessoas < 1)
        {
            throw new ArgumentOutOfRangeException(nameof(pessoas), "Quantidade de pessoas deve ser >= 1.");
        }
        if (duracao <= TimeSpan.Zero)
        {
            throw new ArgumentOutOfRangeException(nameof(duracao), "Duração deve ser maior que zero.");
        }

        var fim = inicio + duracao;
        var elegiveis = _mesas.Values
            .Where(m => m.Capacidade >= pessoas && MesaEstaLivre(m.Codigo, inicio, fim))
            .ToList();

        Mesa? escolhida;
        if (exigirAreaExterna)
        {
            escolhida = elegiveis
                .Where(m => m.AreaExterna)
                .OrderBy(m => m.Capacidade)
                .ThenBy(m => m.Codigo, StringComparer.Ordinal)
                .FirstOrDefault();
        }
        else if (prefereAreaExterna)
        {
            escolhida = elegiveis
                .OrderByDescending(m => m.AreaExterna)
                .ThenBy(m => m.Capacidade)
                .ThenBy(m => m.Codigo, StringComparer.Ordinal)
                .FirstOrDefault();
        }
        else
        {
            escolhida = elegiveis
                .OrderBy(m => m.Capacidade)
                .ThenBy(m => m.Codigo, StringComparer.Ordinal)
                .FirstOrDefault();
        }

        if (escolhida is null)
        {
            throw new SemMesaDisponivelException("Nenhuma mesa disponível atende aos critérios solicitados.");
        }

        var reserva = new Reserva(
            Guid.NewGuid(),
            escolhida.Codigo,
            cliente,
            pessoas,
            inicio,
            duracao,
            StatusReserva.Confirmada);
        _reservas[reserva.Id] = reserva;
        return reserva;
    }

    public Reserva ConfirmarCheckIn(Guid reservaId)
    {
        if (!_reservas.TryGetValue(reservaId, out var reserva))
        {
            throw new KeyNotFoundException($"Reserva '{reservaId}' não encontrada.");
        }
        if (reserva.Status != StatusReserva.Confirmada)
        {
            throw new InvalidOperationException("Check-in só pode ser realizado em reservas confirmadas.");
        }
        var atualizada = reserva with { Status = StatusReserva.CheckInRealizado };
        _reservas[reservaId] = atualizada;
        return atualizada;
    }

    public Reserva CancelarReserva(Guid reservaId)
    {
        if (!_reservas.TryGetValue(reservaId, out var reserva))
        {
            throw new KeyNotFoundException($"Reserva '{reservaId}' não encontrada.");
        }
        if (reserva.Status != StatusReserva.Confirmada)
        {
            throw new InvalidOperationException("Somente reservas confirmadas podem ser canceladas.");
        }
        var atualizada = reserva with { Status = StatusReserva.Cancelada };
        _reservas[reservaId] = atualizada;
        return atualizada;
    }

    public IReadOnlyList<Reserva> ListarReservas(string? codigoMesa = null, bool incluirCanceladas = false)
    {
        return _reservas.Values
            .Where(r => (codigoMesa is null || string.Equals(r.CodigoMesa, codigoMesa, StringComparison.Ordinal))
                     && (incluirCanceladas || r.Status != StatusReserva.Cancelada))
            .OrderBy(r => r.Inicio)
            .ThenBy(r => r.CodigoMesa, StringComparer.Ordinal)
            .ToList();
    }

    public double CalcularTaxaOcupacao(DateTime inicioJanela, DateTime fimJanela)
    {
        if (inicioJanela >= fimJanela)
        {
            throw new ArgumentException("inicioJanela deve ser anterior a fimJanela.");
        }
        if (_mesas.Count == 0)
        {
            return 0.0;
        }

        double minutosOcupados = 0.0;
        foreach (var r in _reservas.Values)
        {
            if (r.Status == StatusReserva.Cancelada)
            {
                continue;
            }
            var rFim = r.Inicio + r.Duracao;
            var ini = r.Inicio > inicioJanela ? r.Inicio : inicioJanela;
            var fim = rFim < fimJanela ? rFim : fimJanela;
            if (fim > ini)
            {
                minutosOcupados += (fim - ini).TotalMinutes;
            }
        }

        double totalDisponivel = _mesas.Count * (fimJanela - inicioJanela).TotalMinutes;
        return Math.Round(minutosOcupados / totalDisponivel, 4);
    }
}
