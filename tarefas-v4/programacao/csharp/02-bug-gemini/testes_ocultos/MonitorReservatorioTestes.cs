using Solucao;

namespace Testes;

public class MonitorReservatorioTestes
{
    private static readonly DateTime T0 = new(2026, 3, 1, 8, 0, 0);

    [Fact]
    public void PercentualAtualEvitaDivisaoInteiraEArredondaCorretamente()
    {
        var m = new MonitorReservatorio("Cantareira", 1000);
        m.RegistrarLeitura(T0, 333);
        Assert.Equal(33.3, m.PercentualAtual());

        var m2 = new MonitorReservatorio("Guarapiranga", 800);
        m2.RegistrarLeitura(T0, 125); // 15.625 -> 15.63 (AwayFromZero)
        Assert.Equal(15.63, m2.PercentualAtual());
    }

    [Fact]
    public void ClassificarAlertaFronteirasCriticoAtencaoNormal()
    {
        var m = new MonitorReservatorio("R1", 1000);
        m.RegistrarLeitura(T0, 150); // 15.0% -> Critico
        Assert.Equal(NivelAlerta.Critico, m.ClassificarAlerta());

        m.RegistrarLeitura(T0.AddHours(1), 151); // 15.1% -> Atencao
        Assert.Equal(NivelAlerta.Atencao, m.ClassificarAlerta());

        m.RegistrarLeitura(T0.AddHours(2), 300); // 30.0% -> Atencao
        Assert.Equal(NivelAlerta.Atencao, m.ClassificarAlerta());

        m.RegistrarLeitura(T0.AddHours(3), 301); // 30.1% -> Normal
        Assert.Equal(NivelAlerta.Normal, m.ClassificarAlerta());
    }

    [Fact]
    public void LeiturasForaDeOrdemCronologicaSaoOrdenadasPorTimestamp()
    {
        var m = new MonitorReservatorio("R1", 1000);
        m.RegistrarLeitura(T0.AddHours(3), 400); // mais recente: 40%
        m.RegistrarLeitura(T0.AddHours(1), 200); // mais antiga: 20%
        m.RegistrarLeitura(T0.AddHours(2), 300); // meio: 30%

        Assert.Equal(40.0, m.PercentualAtual());
        Assert.Equal(NivelAlerta.Normal, m.ClassificarAlerta());
        Assert.Equal(new[] { 200, 300, 400 }, m.ObterHistorico().Select(l => l.VolumeAtualM3).ToArray());
    }

    [Fact]
    public void TimestampDuplicadoSubstituiLeituraAnterior()
    {
        var m = new MonitorReservatorio("R1", 1000);
        m.RegistrarLeitura(T0, 100);
        m.RegistrarLeitura(T0.AddHours(1), 200);
        m.RegistrarLeitura(T0, 500); // substitui 100 -> 500

        Assert.Equal(2, m.ObterHistorico().Count);
        Assert.Equal(35.0, m.MediaMovelPercentual(5)); // média de 50% e 20% = 35%
    }

    [Fact]
    public void MediaMovelComMenosLeiturasQueJanelaUsaContagemReal()
    {
        var m = new MonitorReservatorio("R1", 1000);
        m.RegistrarLeitura(T0, 400);
        m.RegistrarLeitura(T0.AddHours(1), 600);
        Assert.Equal(50.0, m.MediaMovelPercentual(10));
    }

    [Fact]
    public void MediaMovelUsaJanelaMaisRecenteCronologicamente()
    {
        var m = new MonitorReservatorio("R1", 1000);
        m.RegistrarLeitura(T0.AddHours(4), 800); // 80%
        m.RegistrarLeitura(T0.AddHours(1), 100); // 10%
        m.RegistrarLeitura(T0.AddHours(3), 700); // 70%
        m.RegistrarLeitura(T0.AddHours(2), 200); // 20%

        // Últimas 2 cronologicamente: 70% e 80% -> média 75%
        Assert.Equal(75.0, m.MediaMovelPercentual(2));
    }

    [Fact]
    public void TendenciaSubindoCaindoEEstavelNaOrdemCronologica()
    {
        var m = new MonitorReservatorio("R1", 1000);
        m.RegistrarLeitura(T0.AddHours(2), 550);
        m.RegistrarLeitura(T0, 500);
        m.RegistrarLeitura(T0.AddHours(1), 520);
        // Cronológico: 50% -> 52% -> 55% (delta +5.0% >= 1.0%) -> Subindo
        Assert.Equal(TendenciaNivel.Subindo, m.CalcularTendencia(3));

        m.RegistrarLeitura(T0.AddHours(3), 510);
        m.RegistrarLeitura(T0.AddHours(4), 490);
        // Últimas 3: 55% -> 51% -> 49% (delta -6.0% <= -1.0%) -> Caindo
        Assert.Equal(TendenciaNivel.Caindo, m.CalcularTendencia(3));

        m.RegistrarLeitura(T0.AddHours(5), 495);
        // Últimas 2: 49% -> 49.5% (delta +0.5%) -> Estavel
        Assert.Equal(TendenciaNivel.Estavel, m.CalcularTendencia(2));
    }

    [Fact]
    public void TendenciaFronteirasExatasDeUmPorCento()
    {
        var m = new MonitorReservatorio("R1", 1000);
        m.RegistrarLeitura(T0, 500);
        m.RegistrarLeitura(T0.AddHours(1), 510); // +1.0% exato -> Subindo
        Assert.Equal(TendenciaNivel.Subindo, m.CalcularTendencia(2));

        m.RegistrarLeitura(T0.AddHours(2), 500); // -1.0% exato -> Caindo
        Assert.Equal(TendenciaNivel.Caindo, m.CalcularTendencia(2));
    }

    [Fact]
    public void TendenciaIncluiUmPontoPercentualEmLeiturasFracionarias()
    {
        var m = new MonitorReservatorio("R1", 10000);
        m.RegistrarLeitura(T0, 155);
        m.RegistrarLeitura(T0.AddHours(1), 255);
        Assert.Equal(TendenciaNivel.Subindo, m.CalcularTendencia(2));

        m.RegistrarLeitura(T0.AddHours(2), 155);
        Assert.Equal(TendenciaNivel.Caindo, m.CalcularTendencia(2));
    }

    [Fact]
    public void MediaMovelArredondaApenasAposCalcularAMedia()
    {
        var m = new MonitorReservatorio("R1", 32);
        m.RegistrarLeitura(T0, 0);
        m.RegistrarLeitura(T0.AddHours(1), 1);

        Assert.Equal(3.13, m.PercentualAtual());
        Assert.Equal(1.56, m.MediaMovelPercentual(2));
    }

    [Fact]
    public void TendenciaComZeroOuUmaLeituraRetornaEstavel()
    {
        var m = new MonitorReservatorio("R1", 1000);
        Assert.Equal(TendenciaNivel.Estavel, m.CalcularTendencia());
        m.RegistrarLeitura(T0, 500);
        Assert.Equal(TendenciaNivel.Estavel, m.CalcularTendencia());
    }

    [Fact]
    public void SemLeiturasLancaInvalidOperationExceptionEmPercentualAlertaEMedia()
    {
        var m = new MonitorReservatorio("R1", 1000);
        Assert.Throws<InvalidOperationException>(() => m.PercentualAtual());
        Assert.Throws<InvalidOperationException>(() => m.ClassificarAlerta());
        Assert.Throws<InvalidOperationException>(() => m.MediaMovelPercentual(3));
    }

    [Fact]
    public void ValidacoesVolumeEJanela()
    {
        var m = new MonitorReservatorio("R1", 500);
        m.RegistrarLeitura(T0, 0);
        m.RegistrarLeitura(T0.AddHours(1), 500);
        Assert.Equal(100.0, m.PercentualAtual());

        Assert.Throws<ArgumentOutOfRangeException>(() => m.RegistrarLeitura(T0, -1));
        Assert.Throws<ArgumentOutOfRangeException>(() => m.RegistrarLeitura(T0, 501));
        Assert.Throws<ArgumentOutOfRangeException>(() => m.MediaMovelPercentual(0));
        Assert.Throws<ArgumentOutOfRangeException>(() => m.CalcularTendencia(1));
    }

    [Fact]
    public void ValidacoesConstrutor()
    {
        Assert.Throws<ArgumentException>(() => new MonitorReservatorio(" ", 1000));
        Assert.Throws<ArgumentOutOfRangeException>(() => new MonitorReservatorio("R1", 0));
        Assert.Throws<ArgumentOutOfRangeException>(() => new MonitorReservatorio("R1", -100));
    }
}
