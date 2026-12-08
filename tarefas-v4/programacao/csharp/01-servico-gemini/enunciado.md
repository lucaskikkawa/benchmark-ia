# 01 - Serviço de Reservas de Mesas de Restaurante (C# / .NET 10)

Entregue ValidadorReserva.cs, AgendaMesas.cs, PrecificadorReserva.cs e ReservaServico.cs no namespace Solucao. Preserve o projeto .NET 10. Indexe os slots com consultas O(log R).

### 1. `ValidadorReserva.cs`
```csharp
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
    public static string NormalizarTexto(string texto);
    public static string NormalizarCodigo(string codigo);
    public static void ValidarSemFuso(DateTime valor, string nomeParametro);
    public static Mesa ValidarMesa(string codigo, int capacidade, bool areaExterna = false);
    public static SolicitacaoNormalizada NormalizarSolicitacao(SolicitacaoReserva solicitacao);
}
```
- Texto nulo, vazio ou branco dá ArgumentException. Normalize NFC, apare e colapse char.IsWhiteSpace. No código, aplique também ToUpperInvariant.
- ValidarSemFuso exige Kind=Unspecified (ArgumentException). ValidarMesa valida primeiro código, depois capacidade >=1 (ArgumentOutOfRangeException).
- NormalizarSolicitacao valida nesta ordem: nulo (ArgumentNullException), cliente e chave opcional como texto, início sem fuso, pessoas >=1 e duração positiva (ambos ArgumentOutOfRangeException). Fim = Inicio + Duracao.

### 2. `AgendaMesas.cs`
```csharp
public class AgendaMesas
{
    public TimeSpan IntervaloLimpeza { get; }
    public int TotalMesas { get; }
    public AgendaMesas(TimeSpan? intervaloLimpeza = null);
    public void RegistrarMesa(Mesa mesa);
    public Mesa ObterMesa(string codigoMesa);
    public bool MesaEstaLivre(string codigoMesa, DateTime inicio, DateTime fim, Guid? ignorarReservaId = null);
    public Mesa SelecionarMesa(int pessoas, DateTime inicio, DateTime fim, bool prefereAreaExterna = false, bool exigirAreaExterna = false, Guid? ignorarReservaId = null, string? excluirCodigoMesa = null);
    public void AlocarSlot(string codigoMesa, Guid reservaId, DateTime inicio, DateTime fim);
    public bool RemoverSlot(string codigoMesa, Guid reservaId, DateTime inicio, DateTime fim);
    public IReadOnlyList<Guid> ObterReservasConflitantes(string codigoMesa, DateTime inicio, DateTime fim);
    public void BloquearJanela(string codigoMesa, DateTime inicio, DateTime fim);
    public bool RemoverBloqueio(string codigoMesa, DateTime inicio, DateTime fim);
}
```
- Limpeza padrão 15 min, negativa gera ArgumentOutOfRangeException. RegistrarMesa exige mesa não nula (ArgumentNullException), código já canônico (ArgumentException), capacidade >=1 (ArgumentOutOfRangeException) e código novo (InvalidOperationException).
- Busca por código é ordinal. Em ObterMesa, MesaEstaLivre, AlocarSlot, RemoverSlot, ObterReservasConflitantes, BloquearJanela e RemoverBloqueio, nulo dá ArgumentNullException e ausente KeyNotFoundException. Intervalos exigem datas sem fuso e fim > início (ArgumentException).
- Slots conflitam se s1 < e2 + limpeza e s2 < e1 + limpeza; ignore reserva indicada. Bloqueios de manutenção conflitam por sobreposição estrita (`s1 < b2 && b1 < e1`, sem `IntervaloLimpeza`), bloqueando `MesaEstaLivre`. Para selecionar, pessoas >=1 (ArgumentOutOfRangeException), filtre capacidade, `excluirCodigoMesa` (ordinal, quando informado) e disponibilidade. Exija área externa se pedido, senão priorize-a se preferida; desempate por menor capacidade e código ordinal. Sem opção, SemMesaDisponivelException.
- Aloque com Guid diferente de Empty (ArgumentException). Mesa ocupada ou bloqueada dá SemMesaDisponivelException. RemoverSlot só remove o triplo exato (id,início,fim), retornando se removeu.
- ObterReservasConflitantes retorna IDs de slots da mesa com sobreposição estrita em `[inicio, fim)` (`s.Inicio < fim && inicio < s.Fim`), ordenados por `Inicio ASC, Id ASC`. BloquearJanela lança InvalidOperationException se houver slot conflitante; repetir o mesmo par `(inicio, fim)` é idempotente. RemoverBloqueio remove o par exato e retorna se existia.

### 3. `PrecificadorReserva.cs`
```csharp
public record PoliticaTarifaria(
    decimal ValorBasePorPessoaHora = 25.00m, decimal AdicionalAreaExterna = 0.20m,
    decimal DescontoGrupoGrande = 0.10m, int MinimoGrupoGrande = 6, decimal PercentualMultaCancelamento = 0.30m);
public record ResumoFinanceiro(decimal ValorBruto, decimal AcrescimoAreaExterna, decimal DescontoGrupo, decimal ValorFinal);
public record ResumoFaturamento(decimal ReceitaConfirmada, decimal ReceitaConcluida, decimal ReceitaMultas, decimal ReceitaTotal, int QuantidadeAtivas, int QuantidadeCanceladas);

public class PrecificadorReserva
{
    public PoliticaTarifaria Politica { get; }
    public PrecificadorReserva(PoliticaTarifaria? politica = null);
    public ResumoFinanceiro CalcularTarifa(SolicitacaoNormalizada solicitacao, Mesa mesa);
    public decimal CalcularMultaCancelamento(decimal valorFinal, DateTime inicioReserva, DateTime horarioCancelamento);
    public double CalcularTaxaOcupacao(int totalMesas, IEnumerable<Reserva> reservas, DateTime inicioJanela, DateTime fimJanela);
    public ResumoFaturamento CalcularFaturamento(IEnumerable<Reserva> reservas, DateTime inicioJanela, DateTime fimJanela);
}
```
- Política: base >0, adicional >=0, desconto e multa em [0,1], mínimo >=1 (ArgumentOutOfRangeException).
- Tarifa exige entradas não nulas, datas sem fuso, duração positiva e Fim=Inicio+Duracao (ArgumentException), pessoas >=1 (ArgumentOutOfRangeException) e capacidade suficiente (InvalidOperationException). Em decimal, arredonde a duas casas AwayFromZero: horas=Duracao.Ticks/TicksPerHour em decimal, bruto=pessoas×horas×base, acréscimo=bruto×adicional se externa, desconto=(bruto+acréscimo)×percentual se atingir mínimo. Final=bruto+acréscimo-desconto.
- Multa exige datas sem fuso e valor >=0 (ArgumentOutOfRangeException). Até início menos 2h inclusive, zero; depois, valor×percentual, mesmo arredondamento.
- Ocupação exige reservas não nulas, janela crescente sem fuso (ArgumentException), mesas >=0 (ArgumentOutOfRangeException). Zero mesas dá 0. Some ticks de reservas não canceladas no recorte semiaberto, sem limpeza. Divida em decimal por mesas×ticks da janela; arredonde a quatro casas AwayFromZero.
- CalcularFaturamento exige `reservas` não nula (ArgumentNullException), sem itens nulos (ArgumentException), e janela crescente sem fuso (ArgumentException). Considera reservas cujo `Inicio` está no intervalo semiaberto `[inicioJanela, fimJanela)`: soma `ValorFinal` de `Confirmada`/`CheckInRealizado` em `ReceitaConfirmada`, de `Concluida` em `ReceitaConcluida`, `MultaCancelamento` de `Cancelada` em `ReceitaMultas`, `ReceitaTotal = ReceitaConfirmada + ReceitaConcluida + ReceitaMultas`, além das contagens `QuantidadeAtivas` (`Status != Cancelada`) e `QuantidadeCanceladas`.

### 4. `ReservaServico.cs`
```csharp
public class ReservaServico
{
    public ReservaServico(TimeSpan? intervaloLimpeza = null, PoliticaTarifaria? politica = null);
    public void AdicionarMesa(string codigo, int capacidade, bool areaExterna = false);
    public Reserva CriarReserva(SolicitacaoReserva solicitacao);
    public IReadOnlyList<Reserva> CriarReservasEmLote(IEnumerable<SolicitacaoReserva> solicitacoes);
    public Reserva ConfirmarCheckIn(Guid reservaId);
    public Reserva EncerrarReserva(Guid reservaId, DateTime horarioSaida);
    public Reserva CancelarReserva(Guid reservaId, DateTime? horarioCancelamento = null);
    public Reserva ReagendarReserva(Guid reservaId, DateTime novoInicio, TimeSpan novaDuracao);
    public IReadOnlyList<Reserva> ListarReservas(string? codigoMesa = null, bool incluirCanceladas = false);
    public double CalcularTaxaOcupacao(DateTime inicioJanela, DateTime fimJanela);
    public ResumoFaturamento CalcularFaturamento(DateTime inicioJanela, DateTime fimJanela);
    public IReadOnlyList<Reserva> BloquearMesa(string codigoMesa, DateTime inicio, DateTime fim, bool realocarConfirmadas = false);
    public bool DesbloquearMesa(string codigoMesa, DateTime inicio, DateTime fim);
}
```
- CriarReserva normaliza, seleciona, precifica e aloca como Confirmada. Chave registrada com mesmo (Cliente,Pessoas,Inicio,Duracao,PrefereAreaExterna,ExigirAreaExterna) retorna estado atual; divergência dá InvalidOperationException. Falha não consome chave.
- Lote em ordem e atômico para reservas, slots e chaves. Coleção nula dá ArgumentNullException, item nulo ArgumentException.
- Nas transições, ID ausente dá KeyNotFoundException, data com fuso dá ArgumentException e estado incompatível dá InvalidOperationException. Check-in exige ID existente e Confirmada (InvalidOperationException), mudando para CheckInRealizado.
- Encerrar valida nesta ordem: saída sem fuso, ID, estado CheckInRealizado, saída > início (ArgumentOutOfRangeException), slot livre ignorando a própria reserva (SemMesaDisponivelException). Atualize slot, duração, tarifa e estado Concluida.
- Cancelar valida data opcional sem fuso, ID e estado Confirmada. Remova slot, marque Cancelada e calcule multa (zero sem data).
- Reagendar valida início sem fuso, duração positiva (ArgumentOutOfRangeException), ID e Confirmada, nessa ordem. Tente a mesa atual ignorando a reserva. Alternativa prefere área externa se a atual é externa. Em sucesso atualize slot, mesa, início, duração e tarifa.
- BloquearMesa normaliza `codigoMesa` (ArgumentException se nulo/branco), valida intervalo crescente sem fuso (ArgumentException) e existência da mesa (KeyNotFoundException). Sem conflitos, bloqueia e retorna lista vazia. Com conflitos: se `realocarConfirmadas` for `false` ou algum conflito não estiver em `Confirmada`, lança `InvalidOperationException` sem alterar nada; caso contrário, realoca atomicamente todas as conflitantes em ordem `(Inicio ASC, Id ASC)` para outra mesa (`excluirCodigoMesa`, herdando `prefereAreaExterna` da mesa original, recalculando `ValorFinal`), revertendo tudo e sem bloquear caso alguma falhe (ex.: `SemMesaDisponivelException`), e retorna as reservas realocadas nessa ordem. DesbloquearMesa normaliza o código e remove o bloqueio exato.
- Liste por início, código ordinal, status e ID. Código em branco retorna vazio; código informado é normalizado para filtrar ordinalmente. Exclua canceladas por padrão.
