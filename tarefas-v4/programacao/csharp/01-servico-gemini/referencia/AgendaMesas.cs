namespace Solucao;

public class AgendaMesas
{
    private readonly record struct SlotReserva(DateTime Inicio, DateTime Fim, Guid Id, int Sentinela = 0);

    private static readonly IComparer<SlotReserva> SlotComparer = Comparer<SlotReserva>.Create((x, y) =>
        x.Inicio != y.Inicio ? x.Inicio.CompareTo(y.Inicio)
        : x.Sentinela != y.Sentinela ? x.Sentinela.CompareTo(y.Sentinela)
        : x.Id.CompareTo(y.Id));

    private readonly Dictionary<string, Mesa> _mesas = new(StringComparer.Ordinal);
    private readonly Dictionary<string, SortedSet<SlotReserva>> _slots = new(StringComparer.Ordinal);
    private readonly Dictionary<string, HashSet<(DateTime Inicio, DateTime Fim)>> _bloqueios = new(StringComparer.Ordinal);
    private readonly List<Mesa> _mesasOrdenadas = [];
    public TimeSpan IntervaloLimpeza { get; }
    public int TotalMesas => _mesas.Count;
    public AgendaMesas(TimeSpan? intervaloLimpeza = null)
    {
        var limpeza = intervaloLimpeza ?? TimeSpan.FromMinutes(15);
        if (limpeza < TimeSpan.Zero) throw new ArgumentOutOfRangeException(nameof(intervaloLimpeza));
        IntervaloLimpeza = limpeza;
    }

    private static void ValidarIntervalo(DateTime inicio, DateTime fim)
    {
        ValidadorReserva.ValidarSemFuso(inicio, nameof(inicio));
        ValidadorReserva.ValidarSemFuso(fim, nameof(fim));
        if (fim <= inicio) throw new ArgumentException("Fim deve ser posterior ao início.");
    }

    public void RegistrarMesa(Mesa mesa)
    {
        ArgumentNullException.ThrowIfNull(mesa);
        if (string.IsNullOrWhiteSpace(mesa.Codigo) ||
            !string.Equals(mesa.Codigo, ValidadorReserva.NormalizarCodigo(mesa.Codigo), StringComparison.Ordinal))
            throw new ArgumentException("Código da mesa deve estar previamente normalizado.", nameof(mesa));
        if (mesa.Capacidade < 1) throw new ArgumentOutOfRangeException(nameof(mesa));
        if (_mesas.ContainsKey(mesa.Codigo)) throw new InvalidOperationException($"Mesa '{mesa.Codigo}' duplicada.");
        _mesas[mesa.Codigo] = mesa;
        _slots[mesa.Codigo] = new SortedSet<SlotReserva>(SlotComparer);
        _bloqueios[mesa.Codigo] = [];
        _mesasOrdenadas.Add(mesa);
        _mesasOrdenadas.Sort((a, b) =>
            a.Capacidade != b.Capacidade ? a.Capacidade.CompareTo(b.Capacidade) : StringComparer.Ordinal.Compare(a.Codigo, b.Codigo));
    }

    public Mesa ObterMesa(string codigoMesa)
    {
        ArgumentNullException.ThrowIfNull(codigoMesa);
        return _mesas.TryGetValue(codigoMesa, out var mesa) ? mesa : throw new KeyNotFoundException($"Mesa '{codigoMesa}' não encontrada.");
    }

    public bool MesaEstaLivre(string codigoMesa, DateTime inicio, DateTime fim, Guid? ignorarReservaId = null)
    {
        ArgumentNullException.ThrowIfNull(codigoMesa);
        ValidarIntervalo(inicio, fim);
        if (!_slots.TryGetValue(codigoMesa, out var slots)) throw new KeyNotFoundException($"Mesa '{codigoMesa}' não encontrada.");
        foreach (var b in _bloqueios[codigoMesa])
            if (inicio < b.Fim && b.Inicio < fim) return false;
        if (slots.Count == 0) return true;
        var corte = new SlotReserva(inicio, default, default, -1);
        foreach (var s in slots.GetViewBetween(new(DateTime.MinValue, default, default, -1), corte).Reverse())
        { if (ignorarReservaId == s.Id) continue; if (inicio < s.Fim + IntervaloLimpeza) return false; break; }
        foreach (var s in slots.GetViewBetween(corte, new(DateTime.MaxValue, default, default, 1)))
        { if (ignorarReservaId == s.Id) continue; if (s.Inicio < fim + IntervaloLimpeza) return false; break; }
        return true;
    }

    public Mesa SelecionarMesa(int pessoas, DateTime inicio, DateTime fim, bool prefereAreaExterna = false, bool exigirAreaExterna = false, Guid? ignorarReservaId = null, string? excluirCodigoMesa = null)
    {
        ValidarIntervalo(inicio, fim);
        if (pessoas < 1) throw new ArgumentOutOfRangeException(nameof(pessoas));
        Mesa? fallback = null;
        foreach (var m in _mesasOrdenadas)
        {
            if (excluirCodigoMesa is not null && StringComparer.Ordinal.Equals(m.Codigo, excluirCodigoMesa)) continue;
            if (m.Capacidade < pessoas || (exigirAreaExterna && !m.AreaExterna) || !MesaEstaLivre(m.Codigo, inicio, fim, ignorarReservaId)) continue;
            if (exigirAreaExterna || !prefereAreaExterna || m.AreaExterna) return m;
            fallback ??= m;
        }
        return fallback ?? throw new SemMesaDisponivelException("Nenhuma mesa disponível.");
    }

    public void AlocarSlot(string codigoMesa, Guid reservaId, DateTime inicio, DateTime fim)
    {
        ArgumentNullException.ThrowIfNull(codigoMesa);
        if (reservaId == Guid.Empty) throw new ArgumentException("Reserva inválida.", nameof(reservaId));
        if (!MesaEstaLivre(codigoMesa, inicio, fim)) throw new SemMesaDisponivelException("Mesa ocupada.");
        _slots[codigoMesa].Add(new SlotReserva(inicio, fim, reservaId));
    }

    public bool RemoverSlot(string codigoMesa, Guid reservaId, DateTime inicio, DateTime fim)
    {
        ArgumentNullException.ThrowIfNull(codigoMesa);
        ValidarIntervalo(inicio, fim);
        if (!_slots.TryGetValue(codigoMesa, out var slots)) throw new KeyNotFoundException($"Mesa '{codigoMesa}' não encontrada.");
        return slots.TryGetValue(new(inicio, fim, reservaId), out var atual) && atual.Fim == fim && slots.Remove(atual);
    }

    public IReadOnlyList<Guid> ObterReservasConflitantes(string codigoMesa, DateTime inicio, DateTime fim)
    {
        ArgumentNullException.ThrowIfNull(codigoMesa);
        ValidarIntervalo(inicio, fim);
        if (!_slots.TryGetValue(codigoMesa, out var slots)) throw new KeyNotFoundException($"Mesa '{codigoMesa}' não encontrada.");
        List<Guid> ids = [];
        if (slots.Count == 0) return ids.AsReadOnly();
        var corte = new SlotReserva(inicio, default, default, -1);
        foreach (var s in slots.GetViewBetween(new(DateTime.MinValue, default, default, -1), corte).Reverse())
        { if (inicio < s.Fim) ids.Add(s.Id); break; }
        foreach (var s in slots.GetViewBetween(corte, new(fim, default, default, -1)))
            if (s.Inicio < fim && inicio < s.Fim) ids.Add(s.Id);
        return ids.AsReadOnly();
    }

    public void BloquearJanela(string codigoMesa, DateTime inicio, DateTime fim)
    {
        if (ObterReservasConflitantes(codigoMesa, inicio, fim).Count > 0)
            throw new InvalidOperationException("Existem reservas conflitantes na janela de bloqueio.");
        _bloqueios[codigoMesa].Add((inicio, fim));
    }

    public bool RemoverBloqueio(string codigoMesa, DateTime inicio, DateTime fim)
    {
        ArgumentNullException.ThrowIfNull(codigoMesa);
        ValidarIntervalo(inicio, fim);
        if (!_bloqueios.TryGetValue(codigoMesa, out var blqs)) throw new KeyNotFoundException($"Mesa '{codigoMesa}' não encontrada.");
        return blqs.Remove((inicio, fim));
    }
}
