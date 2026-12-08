using System.Diagnostics;
using Solucao;

namespace Testes;

public class MonitorReservatorioTestes
{
    private static readonly DateTime T0 = new(2026, 3, 1, 8, 0, 0, DateTimeKind.Utc);

    // --- TESTES DE INTEGRACAO (17/31 = 55%) ---

    [Fact]
    public void Integracao_BaciaCompletaRelatorioPonderadoEAlertasPrioritarios()
    {
        var central = new CentralMonitoramento();
        var grande = new MonitorReservatorio("Grande", 10_000);
        var medio = new MonitorReservatorio("Médio", 2_000);
        var pequeno = new MonitorReservatorio("Pequeno", 1_000);
        var vazio = new MonitorReservatorio("Sem Dados", 5_000);
        central.AdicionarReservatorio(grande);
        central.AdicionarReservatorio(medio);
        central.AdicionarReservatorio(pequeno);
        central.AdicionarReservatorio(vazio);

        central.RegistrarLoteBacia(new[]
        {
            ("Grande", new LeituraReservatorio(T0, 8_000)),        // 80.00% Normal
            ("Médio", new LeituraReservatorio(T0, 500)),           // 25.00% Atencao
            ("Pequeno", new LeituraReservatorio(T0, 100)),         // 10.00% Critico
            ("Pequeno", new LeituraReservatorio(T0.AddHours(2), 40)), // 4.00% Emergencia (Caindo)
        });

        // Soma volumes = 8000 + 500 + 40 = 8540; Soma cap (com leituras) = 13000 -> 8540*100/13000 = 65.6923... -> 65.69%
        // (Média simples seria (80 + 25 + 4)/3 = 36.33%!)
        var rel = central.GerarRelatorio(NivelAlerta.Atencao, 15.0);
        Assert.Equal(4, rel.TotalReservatorios);
        Assert.Equal(3, rel.ComLeituras);
        Assert.Equal(65.69, rel.PercentualMedioPonderado);
        Assert.Equal(4, rel.ContagemPorNivel.Count);
        Assert.Equal(1, rel.ContagemPorNivel[NivelAlerta.Normal]);
        Assert.Equal(1, rel.ContagemPorNivel[NivelAlerta.Atencao]);
        Assert.Equal(0, rel.ContagemPorNivel[NivelAlerta.Critico]);
        Assert.Equal(1, rel.ContagemPorNivel[NivelAlerta.Emergencia]);

        Assert.Equal(2, rel.AlertasPrioritarios.Count);
        Assert.Equal("Pequeno", rel.AlertasPrioritarios[0].Reservatorio);
        Assert.Equal(NivelAlerta.Emergencia, rel.AlertasPrioritarios[0].Nivel);
        Assert.Equal(0.0, rel.AlertasPrioritarios[0].HorasAteCritico);
        Assert.Equal("Médio", rel.AlertasPrioritarios[1].Reservatorio);
        Assert.Equal(NivelAlerta.Atencao, rel.AlertasPrioritarios[1].Nivel);
        Assert.Null(rel.AlertasPrioritarios[1].HorasAteCritico);
    }

    [Fact]
    public void Integracao_EscalonamentoPorTendenciaCaindoAlteraRankingERelatorio()
    {
        var central = new CentralMonitoramento();
        var normalCaindo = new MonitorReservatorio("Normal-Caindo", 1000);
        var atencaoEstavel = new MonitorReservatorio("Atencao-Estavel", 1000);
        var atencaoCaindo = new MonitorReservatorio("Atencao-Caindo", 1000);
        var criticoCaindo = new MonitorReservatorio("Critico-Caindo", 1000);
        central.AdicionarReservatorio(normalCaindo);
        central.AdicionarReservatorio(atencaoEstavel);
        central.AdicionarReservatorio(atencaoCaindo);
        central.AdicionarReservatorio(criticoCaindo);

        central.RegistrarLoteBacia(new[]
        {
            ("Normal-Caindo", new LeituraReservatorio(T0, 600)),
            ("Normal-Caindo", new LeituraReservatorio(T0.AddHours(1), 400)),   // 40% Normal (não escala)
            ("Atencao-Estavel", new LeituraReservatorio(T0, 180)),             // 18% Atencao
            ("Atencao-Caindo", new LeituraReservatorio(T0, 300)),
            ("Atencao-Caindo", new LeituraReservatorio(T0.AddHours(2), 250)),  // 25% Atencao + Caindo -> Critico!
            ("Critico-Caindo", new LeituraReservatorio(T0, 200)),
            ("Critico-Caindo", new LeituraReservatorio(T0.AddHours(2), 100)),  // 10% Critico + Caindo -> Emergencia!
        });

        var relCrit = central.GerarRelatorio(NivelAlerta.Critico, 15.0);
        Assert.Equal(new[] { "Critico-Caindo", "Atencao-Caindo" }, relCrit.AlertasPrioritarios.Select(a => a.Reservatorio).ToArray());
        Assert.Equal(NivelAlerta.Emergencia, relCrit.AlertasPrioritarios[0].Nivel);
        Assert.Equal(NivelAlerta.Critico, relCrit.AlertasPrioritarios[1].Nivel);
        Assert.Equal(4.0, relCrit.AlertasPrioritarios[1].HorasAteCritico); // cai 5% em 2h -> 10% até 15% = 4.0h
        Assert.Equal(1, relCrit.ContagemPorNivel[NivelAlerta.Normal]);
    }

    [Fact]
    public void Integracao_NormalizacaoNfcEspacosECaseInsensitiveNaCentralENoLoteBacia()
    {
        var central = new CentralMonitoramento();
        var m = new MonitorReservatorio("  Sistema\t  Cantareira\u00A0—\n Sa\u0303o   Paulo  ", 1000);
        Assert.Equal("Sistema Cantareira — São Paulo", m.Nome);
        central.AdicionarReservatorio(m);

        // Duplicata case-insensitive e NFD -> InvalidOperationException
        Assert.Throws<InvalidOperationException>(() =>
            central.AdicionarReservatorio(new MonitorReservatorio("sistema cantareira — são paulo", 2000)));

        var tUnspec = new DateTime(2026, 3, 1, 8, 0, 0, DateTimeKind.Unspecified);
        var tLocal = T0.ToLocalTime();
        central.RegistrarLoteBacia(new[]
        {
            ("  sistema  cantareira — são paulo ", new LeituraReservatorio(tUnspec, 100)),
            ("SISTEMA CANTAREIRA — SÃO PAULO", new LeituraReservatorio(T0.AddHours(1), 200)),
            ("Sistema Cantareira — Sa\u0303o Paulo", new LeituraReservatorio(tLocal, 500)),
        });

        var recuperado = central.ObterReservatorio("sistema   cantareira — são paulo");
        var hist = recuperado.ObterHistorico();
        Assert.Equal(2, hist.Count);
        Assert.All(hist, l => Assert.Equal(DateTimeKind.Utc, l.Timestamp.Kind));
        Assert.Equal(500, hist[0].VolumeAtualM3);
        Assert.Equal(35.0, recuperado.MediaMovelPercentual(5));
    }

    [Fact]
    public void Integracao_RegistrarLoteBaciaAtomicoEntreMultiplosReservatorios()
    {
        var central = new CentralMonitoramento();
        var r1 = new MonitorReservatorio("R1", 1000);
        var r2 = new MonitorReservatorio("R2", 500);
        central.AdicionarReservatorio(r1);
        central.AdicionarReservatorio(r2);
        r1.RegistrarLeitura(T0, 400);

        // Falha por volume no 2º reservatório -> R1 permanece intacto!
        Assert.Throws<ArgumentOutOfRangeException>(() => central.RegistrarLoteBacia(new[]
        {
            ("R1", new LeituraReservatorio(T0.AddHours(1), 800)),
            ("R2", new LeituraReservatorio(T0.AddHours(1), 501)),
        }));
        Assert.Single(r1.ObterHistorico());
        Assert.Equal(400, r1.ObterHistorico()[0].VolumeAtualM3);
        Assert.False(r2.PossuiLeituras);

        // Falha por reservatório inexistente -> R1 permanece intacto!
        Assert.Throws<KeyNotFoundException>(() => central.RegistrarLoteBacia(new[]
        {
            ("R1", new LeituraReservatorio(T0.AddHours(1), 700)),
            ("Inexistente", new LeituraReservatorio(T0.AddHours(1), 100)),
        }));
        Assert.Single(r1.ObterHistorico());

        // Falha por leitura nula -> R1 permanece intacto!
        Assert.Throws<ArgumentException>(() => central.RegistrarLoteBacia(new (string, LeituraReservatorio)[]
        {
            ("R1", new LeituraReservatorio(T0.AddHours(1), 700)),
            ("R2", null!),
        }));
        Assert.Single(r1.ObterHistorico());
    }

    [Fact]
    public void Integracao_LeiturasForaDeOrdemCronologicaPropagaParaAlertasEPrevisao()
    {
        var central = new CentralMonitoramento();
        var r = new MonitorReservatorio("Ordem", 1000);
        central.AdicionarReservatorio(r);

        central.RegistrarLoteBacia(new[]
        {
            ("Ordem", new LeituraReservatorio(T0.AddHours(4), 200)), // última: 20%
            ("Ordem", new LeituraReservatorio(T0, 500)),             // primeira: 50%
            ("Ordem", new LeituraReservatorio(T0.AddHours(2), 350)), // meio: 35%
        });

        var rel = central.GerarRelatorio(NivelAlerta.Atencao, 15.0);
        Assert.Single(rel.AlertasPrioritarios);
        var a = rel.AlertasPrioritarios[0];
        Assert.Equal(20.0, a.PercentualAtual);
        Assert.Equal(TendenciaNivel.Caindo, a.Tendencia);
        Assert.Equal(NivelAlerta.Critico, a.Nivel); // Atencao (20%) + Caindo -> Critico
        // Queda de 50% -> 20% (30%) em 4h -> falta 5% até 15% = 5*4/30 = 0.666... -> 0.67h
        Assert.Equal(0.67, a.HorasAteCritico);
    }

    [Fact]
    public void Integracao_PurgarTodosAntesDeAlteraTendenciaAlertaERelatorioEIdempotente()
    {
        var central = new CentralMonitoramento();
        var r1 = new MonitorReservatorio("R1", 1000);
        var r2 = new MonitorReservatorio("R2", 1000);
        central.AdicionarReservatorio(r1);
        central.AdicionarReservatorio(r2);

        central.RegistrarLoteBacia(new[]
        {
            ("R1", new LeituraReservatorio(T0, 350)),
            ("R1", new LeituraReservatorio(T0.AddHours(1), 250)),
            ("R1", new LeituraReservatorio(T0.AddHours(2), 245)),
            ("R2", new LeituraReservatorio(T0, 800)),
        });

        // Antes da purga: R1 cai de 35% para 24.5% -> Critico; R2 tem 80% -> Normal
        Assert.Equal(NivelAlerta.Critico, r1.ClassificarAlerta());
        Assert.Equal(52.25, central.GerarRelatorio().PercentualMedioPonderado);

        // Purgar antes de T0+1h remove T0 de R1 e T0 de R2 (total 2), mantendo T0+1h exato!
        Assert.Equal(2, central.PurgarTodosAntesDe(T0.AddHours(1)));
        Assert.Equal(0, central.PurgarTodosAntesDe(T0.AddHours(1))); // idempotente!

        var rel = central.GerarRelatorio();
        Assert.Equal(1, rel.ComLeituras);
        Assert.Equal(24.5, rel.PercentualMedioPonderado);
        Assert.Equal(NivelAlerta.Atencao, rel.AlertasPrioritarios[0].Nivel); // delta -0.5% -> Estavel -> Atencao
    }

    [Fact]
    public void Integracao_AnoBissextoEFimDeMesNaCentralEHistoricoFechado()
    {
        var central = new CentralMonitoramento();
        var r = new MonitorReservatorio("Bissexto", 1000);
        central.AdicionarReservatorio(r);

        var t28 = new DateTime(2024, 2, 28, 23, 59, 59, DateTimeKind.Utc);
        var t29Ini = new DateTime(2024, 2, 29, 0, 0, 0, DateTimeKind.Unspecified);
        var t29Fim = new DateTime(2024, 2, 29, 23, 59, 59, DateTimeKind.Utc);
        var t01Mar = new DateTime(2024, 3, 1, 0, 0, 0, DateTimeKind.Utc);

        central.RegistrarLoteBacia(new[]
        {
            ("Bissexto", new LeituraReservatorio(t01Mar, 400)),
            ("Bissexto", new LeituraReservatorio(t28, 100)),
            ("Bissexto", new LeituraReservatorio(t29Fim, 300)),
            ("Bissexto", new LeituraReservatorio(t29Ini, 200)),
        });

        var diaBissexto = r.ObterHistorico(t29Ini, t29Fim);
        Assert.Equal(new[] { 200, 300 }, diaBissexto.Select(l => l.VolumeAtualM3).ToArray());

        Assert.Equal(1, central.PurgarTodosAntesDe(t29Ini));
        Assert.Equal(0, central.PurgarTodosAntesDe(t28));
        Assert.Equal(new[] { 200, 300, 400 }, r.ObterHistorico().Select(l => l.VolumeAtualM3).ToArray());
    }

    [Fact]
    public void Integracao_RankearPorRiscoDesempateMultiChaveEVaziosPorUltimo()
    {
        var central = new CentralMonitoramento();
        var mEmerg = new MonitorReservatorio("Zeta", 1000); mEmerg.RegistrarLeitura(T0, 40);
        var mCritMenor = new MonitorReservatorio("Delta", 1000); mCritMenor.RegistrarLeitura(T0, 100);
        var mCritEscalado = new MonitorReservatorio("Alfa", 1000);
        mCritEscalado.RegistrarLeitura(T0, 300); mCritEscalado.RegistrarLeitura(T0.AddHours(1), 200);
        var mNormSub = new MonitorReservatorio("A-Subindo", 1000);
        mNormSub.RegistrarLeitura(T0, 400); mNormSub.RegistrarLeitura(T0.AddHours(1), 500);
        var mNormCai = new MonitorReservatorio("Z-Caindo", 1000);
        mNormCai.RegistrarLeitura(T0, 600); mNormCai.RegistrarLeitura(T0.AddHours(1), 500);
        var mNormEstB = new MonitorReservatorio("B-Estavel", 1000); mNormEstB.RegistrarLeitura(T0, 500);
        var mNormEstA = new MonitorReservatorio("A-Estavel", 1000); mNormEstA.RegistrarLeitura(T0, 500);
        var mVazioB = new MonitorReservatorio("Vazio-B", 1000);
        var mVazioA = new MonitorReservatorio("Vazio-A", 1000);

        foreach (var m in new[] { mVazioB, mNormSub, mCritEscalado, mNormEstB, mVazioA, mEmerg, mNormEstA, mCritMenor, mNormCai })
            central.AdicionarReservatorio(m);

        var ranking = central.RankearPorRisco();
        Assert.Equal(
            new[] { "Zeta", "Delta", "Alfa", "Z-Caindo", "A-Estavel", "B-Estavel", "A-Subindo", "Vazio-A", "Vazio-B" },
            ranking.Select(r => r.Nome).ToArray());
        if (ranking is IList<MonitorReservatorio> mut)
        {
            Assert.Throws<NotSupportedException>(() => mut.Clear());
            Assert.Throws<NotSupportedException>(() => { mut[0] = mut[^1]; });
        }
    }

    [Fact]
    public void Integracao_BaciaSemLeiturasECapacidadesGrandesSemOverflowInt()
    {
        var centralVazia = new CentralMonitoramento();
        centralVazia.AdicionarReservatorio(new MonitorReservatorio("V1", 1000));
        var relV = centralVazia.GerarRelatorio();
        Assert.Equal(1, relV.TotalReservatorios);
        Assert.Equal(0, relV.ComLeituras);
        Assert.Null(relV.PercentualMedioPonderado);
        Assert.Equal(4, relV.ContagemPorNivel.Count);
        Assert.All(relV.ContagemPorNivel.Values, v => Assert.Equal(0, v));
        Assert.Empty(relV.AlertasPrioritarios);

        // Capacidades somando > int.MaxValue (3 bilhões m³)
        var centralGrande = new CentralMonitoramento();
        for (int i = 1; i <= 3; i++)
        {
            var m = new MonitorReservatorio($"Mega-{i}", 1_000_000_000);
            m.RegistrarLeitura(T0, 900_000_000);
            centralGrande.AdicionarReservatorio(m);
        }
        Assert.Equal(90.0, centralGrande.GerarRelatorio().PercentualMedioPonderado);
    }

    [Fact]
    public void Integracao_PrecisaoDecimalAwayFromZeroNoRelatorioENaPrevisao()
    {
        var central = new CentralMonitoramento();
        // 203 * 100 / 20000 = 1.015 exato -> 1.02 (em double 1.0149999999999999 -> 1.01!)
        var r1 = new MonitorReservatorio("Billings", 20_000);
        r1.RegistrarLeitura(T0, 203);
        central.AdicionarReservatorio(r1);
        Assert.Equal(1.02, central.GerarRelatorio().PercentualMedioPonderado);

        // Escalonamento exato em -1.0% vs -0.995%
        var central2 = new CentralMonitoramento();
        var mEsc = new MonitorReservatorio("Escala", 20_000);
        var mNaoEsc = new MonitorReservatorio("NaoEscala", 20_000);
        central2.AdicionarReservatorio(mEsc);
        central2.AdicionarReservatorio(mNaoEsc);
        central2.RegistrarLoteBacia(new[]
        {
            ("Escala", new LeituraReservatorio(T0, 3201)),
            ("Escala", new LeituraReservatorio(T0.AddHours(1), 3001)),    // 15.01% (Atencao), delta=-1.0% -> Critico
            ("NaoEscala", new LeituraReservatorio(T0, 3200)),
            ("NaoEscala", new LeituraReservatorio(T0.AddHours(1), 3001)), // 15.01% (Atencao), delta=-0.995% -> Estavel -> Atencao
        });
        var rel2 = central2.GerarRelatorio(NivelAlerta.Critico);
        Assert.Single(rel2.AlertasPrioritarios);
        Assert.Equal("Escala", rel2.AlertasPrioritarios[0].Reservatorio);
    }

    [Fact]
    public void Integracao_NivelMinimoAlertaFiltroInclusivoEValidacaoLimiarCritico()
    {
        var central = new CentralMonitoramento();
        var n = new MonitorReservatorio("N", 1000); n.RegistrarLeitura(T0, 500);
        var a = new MonitorReservatorio("A", 1000); a.RegistrarLeitura(T0, 250);
        var c = new MonitorReservatorio("C", 1000); c.RegistrarLeitura(T0, 100);
        var e = new MonitorReservatorio("E", 1000); e.RegistrarLeitura(T0, 40);
        foreach (var m in new[] { n, a, c, e }) central.AdicionarReservatorio(m);

        Assert.Equal(4, central.GerarRelatorio(NivelAlerta.Normal).AlertasPrioritarios.Count);
        Assert.Equal(3, central.GerarRelatorio(NivelAlerta.Atencao).AlertasPrioritarios.Count);
        Assert.Equal(2, central.GerarRelatorio(NivelAlerta.Critico).AlertasPrioritarios.Count);
        Assert.Single(central.GerarRelatorio(NivelAlerta.Emergencia).AlertasPrioritarios);

        Assert.Throws<ArgumentOutOfRangeException>(() => central.GerarRelatorio(NivelAlerta.Atencao, -0.1));
        Assert.Throws<ArgumentOutOfRangeException>(() => central.GerarRelatorio(NivelAlerta.Atencao, 100.1));
        Assert.Throws<ArgumentOutOfRangeException>(() => central.GerarRelatorio(NivelAlerta.Atencao, double.NaN));
        Assert.Throws<ArgumentOutOfRangeException>(() => central.GerarRelatorio(NivelAlerta.Atencao, double.PositiveInfinity));
    }

    [Fact]
    public void Integracao_PrevisaoHorasAteCriticoNoAlertaDespachado()
    {
        var central = new CentralMonitoramento();
        var subindoAbaixo = new MonitorReservatorio("SubindoAbaixo", 1000);
        var subindoAcima = new MonitorReservatorio("SubindoAcima", 1000);
        var caindoDecimal = new MonitorReservatorio("CaindoDecimal", 10_000);
        central.AdicionarReservatorio(subindoAbaixo);
        central.AdicionarReservatorio(subindoAcima);
        central.AdicionarReservatorio(caindoDecimal);

        central.RegistrarLoteBacia(new[]
        {
            ("SubindoAbaixo", new LeituraReservatorio(T0, 100)),
            ("SubindoAbaixo", new LeituraReservatorio(T0.AddHours(1), 120)), // 12% <= 15% mesmo subindo -> 0.0h!
            ("SubindoAcima", new LeituraReservatorio(T0, 200)),
            ("SubindoAcima", new LeituraReservatorio(T0.AddHours(1), 250)),  // 25% subindo -> null
            ("CaindoDecimal", new LeituraReservatorio(T0, 4000)),
            ("CaindoDecimal", new LeituraReservatorio(T0.AddHours(1), 2000)), // 40%->20% em 1h; limiar 19.7% -> 0.015h -> 0.02h
        });

        var rel = central.GerarRelatorio(NivelAlerta.Atencao, 15.0);
        var mapa = rel.AlertasPrioritarios.ToDictionary(x => x.Reservatorio);
        Assert.Equal(0.0, mapa["SubindoAbaixo"].HorasAteCritico);
        Assert.Null(mapa["SubindoAcima"].HorasAteCritico);

        var relDec = central.GerarRelatorio(NivelAlerta.Atencao, 19.7);
        var alertaDec = relDec.AlertasPrioritarios.Single(x => x.Reservatorio == "CaindoDecimal");
        Assert.Equal(0.02, alertaDec.HorasAteCritico);
    }

    [Fact]
    public void Integracao_InvariantesBaciaGrandeComSeedFixa()
    {
        var rng = new Random(20261206);
        var central = new CentralMonitoramento();
        var caps = new[] { 1000, 2500, 7777, 15000, 4000, 500 };
        var oraculos = new Dictionary<string, Dictionary<DateTime, int>>();
        for (int i = 0; i < caps.Length; i++)
        {
            var nome = $"Res-{i}";
            central.AdicionarReservatorio(new MonitorReservatorio(nome, caps[i]));
            oraculos[nome] = new Dictionary<DateTime, int>();
        }

        for (int passo = 0; passo < 300; passo++)
        {
            if (passo % 25 == 24)
            {
                var corte = T0.AddMinutes(rng.Next(0, 400));
                int espRem = 0;
                foreach (var kv in oraculos)
                {
                    var rem = kv.Value.Keys.Where(k => k < corte).ToList();
                    espRem += rem.Count;
                    foreach (var k in rem) kv.Value.Remove(k);
                }
                Assert.Equal(espRem, central.PurgarTodosAntesDe(corte));
            }
            else
            {
                int idx = rng.Next(caps.Length);
                var nome = $"Res-{idx}";
                var tUtc = T0.AddMinutes(rng.Next(0, 1000));
                int vol = rng.Next(0, caps[idx] + 1);
                var tPass = (passo % 3) switch
                {
                    0 => tUtc,
                    1 => DateTime.SpecifyKind(tUtc, DateTimeKind.Unspecified),
                    _ => tUtc.ToLocalTime()
                };
                central.RegistrarLoteBacia(new[] { (nome, new LeituraReservatorio(tPass, vol)) });
                oraculos[nome][tUtc] = vol;
            }

            if (passo % 30 == 29)
            {
                var rel = central.GerarRelatorio(NivelAlerta.Atencao, 15.0);
                var comDados = oraculos.Where(kv => kv.Value.Count > 0).ToList();
                Assert.Equal(caps.Length, rel.TotalReservatorios);
                Assert.Equal(comDados.Count, rel.ComLeituras);
                Assert.Equal(comDados.Count, rel.ContagemPorNivel.Values.Sum());

                if (comDados.Count == 0)
                {
                    Assert.Null(rel.PercentualMedioPonderado);
                }
                else
                {
                    long somaV = 0, somaC = 0;
                    for (int i = 0; i < caps.Length; i++)
                    {
                        var d = oraculos[$"Res-{i}"];
                        if (d.Count == 0) continue;
                        somaV += d[d.Keys.Max()];
                        somaC += caps[i];
                    }
                    double espPct = (double)Math.Round((decimal)somaV * 100m / somaC, 2, MidpointRounding.AwayFromZero);
                    Assert.Equal(espPct, rel.PercentualMedioPonderado);
                }
            }
        }
    }

    [Fact]
    public void Integracao_DesempenhoEmEscalaEmSubprocesso()
    {
        if (!ConferirEscalaEmSubprocesso(nameof(Integracao_DesempenhoEmEscalaEmSubprocesso)))
            return;

        var warm = new MonitorReservatorio("Warm", 10_000);
        for (int i = 0; i < 100; i++) warm.RegistrarLeitura(T0.AddMinutes(i), 5000);
        _ = warm.ClassificarAlerta();

        const int totalLeituras = 20_000;
        var central = new CentralMonitoramento();
        var m = new MonitorReservatorio("Grande", 100_000);
        central.AdicionarReservatorio(m);

        var rng = new Random(20260499);
        var indices = Enumerable.Range(0, totalLeituras).ToArray();
        for (int i = indices.Length - 1; i > 0; i--)
        {
            int j = rng.Next(i + 1);
            (indices[i], indices[j]) = (indices[j], indices[i]);
        }

        var lote = indices.Select(i => (m.Nome, new LeituraReservatorio(
            T0.AddMinutes(i), Math.Max(1000, 90_000 - i * 3)))).ToArray();
        var sw = Stopwatch.StartNew();
        central.RegistrarLoteBacia(lote);
        for (int q = 0; q < 1000; q++)
        {
            _ = central.GerarRelatorio();
            _ = m.MediaMovelPercentual(5);
        }
        for (int q = 0; q < 300; q++)
        {
            var ini = T0.AddMinutes(q * 50);
            Assert.Equal(21, m.ObterHistorico(ini, ini.AddMinutes(20)).Count);
        }
        sw.Stop();
        Assert.Equal(totalLeituras, m.ObterHistorico().Count);
        var relatorio = central.GerarRelatorio();
        Assert.Equal(30.0, relatorio.PercentualMedioPonderado);
        Assert.Equal(NivelAlerta.Atencao, Assert.Single(relatorio.AlertasPrioritarios).Nivel);
        Assert.True(sw.ElapsedMilliseconds < 10_000, $"Operação lenta demais: {sw.ElapsedMilliseconds}ms");
    }

    // --- TESTES DE CONTRATO E BORDAS DOS MODULOS (11/25 = 44%) ---

    [Fact]
    public void Contrato_SerieLeiturasAtomicoDuplicatasCrossKindEIntervalo()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => new SerieLeituras(0));
        Assert.Throws<ArgumentException>(() => SerieLeituras.NormalizarTexto("   "));
        Assert.Equal("São Paulo", SerieLeituras.NormalizarTexto("  Sa\u0303o\t  Paulo "));

        var serie = new SerieLeituras(1000);
        Assert.Throws<InvalidOperationException>(() => serie.ObterMaisRecente());
        Assert.Throws<ArgumentOutOfRangeException>(() => serie.ObterUltimas(0));
        Assert.Throws<ArgumentException>(() => serie.ObterIntervalo(T0.AddHours(2), T0.AddHours(1)));

        serie.Registrar(T0, 500);
        // Rollback atômico em RegistrarLote
        Assert.Throws<ArgumentOutOfRangeException>(() => serie.RegistrarLote(new[]
        {
            new LeituraReservatorio(T0.AddHours(1), 600),
            new LeituraReservatorio(T0.AddHours(2), 1001),
        }));
        Assert.Equal(1, serie.Quantidade);

        // Último prevalece em duplicata cross-kind no lote
        serie.RegistrarLote(new[]
        {
            new LeituraReservatorio(T0.AddHours(2), 300),
            new LeituraReservatorio(DateTime.SpecifyKind(T0, DateTimeKind.Unspecified), 450),
            new LeituraReservatorio(T0.ToLocalTime(), 480),
        });
        var ult = serie.ObterUltimas(5);
        Assert.Equal(new[] { 480, 300 }, ult.Select(l => l.VolumeAtualM3).ToArray());
        if (ult is IList<LeituraReservatorio> mut)
        {
            Assert.Throws<NotSupportedException>(() => mut.Clear());
            Assert.Throws<NotSupportedException>(() => { mut[0] = mut[^1]; });
        }
    }

    [Fact]
    public void Contrato_MonitorReservatorioPrioridadeValidacoesConstrutorEMetodos()
    {
        Assert.Throws<ArgumentException>(() => new MonitorReservatorio("  ", 0));
        Assert.Throws<ArgumentOutOfRangeException>(() => new MonitorReservatorio("Ok", 0));

        var vazio = new MonitorReservatorio("Vazio", 1000);
        Assert.Throws<ArgumentOutOfRangeException>(() => vazio.MediaMovelPercentual(0));
        Assert.Throws<ArgumentOutOfRangeException>(() => vazio.CalcularTendencia(1));
        Assert.Throws<ArgumentOutOfRangeException>(() => vazio.EstimarHorasAteNivelCritico(double.PositiveInfinity, 3));
        Assert.Throws<ArgumentOutOfRangeException>(() => vazio.EstimarHorasAteNivelCritico(15.0, 1));
        Assert.Throws<ArgumentException>(() => vazio.ObterHistorico(T0.AddHours(2), T0.AddHours(1)));
        Assert.Throws<InvalidOperationException>(() => vazio.PercentualAtual());
        Assert.Throws<InvalidOperationException>(() => vazio.ClassificarAlerta());
        Assert.Throws<InvalidOperationException>(() => vazio.MediaMovelPercentual(3));
    }

    [Fact]
    public void Contrato_MonitorReservatorioMediaMovelSemOverflowEArredondamentoAposMedia()
    {
        var m = new MonitorReservatorio("R1", 1000);
        m.RegistrarLeitura(T0, 400);
        m.RegistrarLeitura(T0.AddHours(1), 600);
        Assert.Equal(50.0, m.MediaMovelPercentual(10));

        var mGrande = new MonitorReservatorio("Itaipu", 1_000_000_000);
        mGrande.RegistrarLeitura(T0, 900_000_000);
        mGrande.RegistrarLeitura(T0.AddHours(1), 900_000_000);
        mGrande.RegistrarLeitura(T0.AddHours(2), 900_000_000);
        Assert.Equal(90.0, mGrande.MediaMovelPercentual(3));

        var m2 = new MonitorReservatorio("R2", 32);
        m2.RegistrarLeitura(T0, 0);
        m2.RegistrarLeitura(T0.AddHours(1), 1);
        Assert.Equal(3.13, m2.PercentualAtual());
        Assert.Equal(1.56, m2.MediaMovelPercentual(2));
    }

    [Fact]
    public void Contrato_MonitorReservatorioTendenciaFronteirasExatasEFracionarias()
    {
        var m = new MonitorReservatorio("R1", 10_000);
        Assert.Equal(TendenciaNivel.Estavel, m.CalcularTendencia());
        m.RegistrarLeitura(T0, 155);
        Assert.Equal(TendenciaNivel.Estavel, m.CalcularTendencia());

        m.RegistrarLeitura(T0.AddHours(1), 255); // +1.00% exato -> Subindo
        Assert.Equal(TendenciaNivel.Subindo, m.CalcularTendencia(2));

        m.RegistrarLeitura(T0.AddHours(2), 155); // -1.00% exato -> Caindo
        Assert.Equal(TendenciaNivel.Caindo, m.CalcularTendencia(2));

        m.RegistrarLeitura(T0.AddHours(3), 254); // +0.99% -> Estavel
        Assert.Equal(TendenciaNivel.Estavel, m.CalcularTendencia(2));
    }

    [Fact]
    public void Contrato_MonitorReservatorioAlertaFronteirasExatas()
    {
        var m = new MonitorReservatorio("R1", 1000);
        m.RegistrarLeitura(T0, 50); Assert.Equal(NivelAlerta.Emergencia, m.ClassificarAlerta());
        m.RegistrarLeitura(T0.AddHours(1), 51); Assert.Equal(NivelAlerta.Critico, m.ClassificarAlerta());
        m.RegistrarLeitura(T0.AddHours(2), 150); Assert.Equal(NivelAlerta.Critico, m.ClassificarAlerta());
        m.RegistrarLeitura(T0.AddHours(3), 151); Assert.Equal(NivelAlerta.Atencao, m.ClassificarAlerta());
        m.RegistrarLeitura(T0.AddHours(4), 300); Assert.Equal(NivelAlerta.Atencao, m.ClassificarAlerta());
        m.RegistrarLeitura(T0.AddHours(5), 301); Assert.Equal(NivelAlerta.Normal, m.ClassificarAlerta());
    }

    [Fact]
    public void Contrato_CentralMonitoramentoValidacoesCadastroEBusca()
    {
        var central = new CentralMonitoramento();
        Assert.Throws<ArgumentNullException>(() => central.AdicionarReservatorio(null!));
        Assert.Throws<ArgumentException>(() => central.ObterReservatorio("   "));
        Assert.Throws<KeyNotFoundException>(() => central.ObterReservatorio("Desconhecido"));
        Assert.Throws<ArgumentNullException>(() => central.RegistrarLoteBacia(null!));
    }

    [Fact]
    public void Contrato_SerieRetemUltimaDuplicataEMantemOrdemAscendente()
    {
        var serie = new SerieLeituras(100);
        serie.RegistrarLote(new[] {
            new LeituraReservatorio(T0.AddHours(2), 20),
            new LeituraReservatorio(T0, 50),
            new LeituraReservatorio(T0.AddHours(2), 80),
            new LeituraReservatorio(T0.AddHours(1), 60),
        });
        Assert.Equal(new[] { 60, 80 }, serie.ObterUltimas(2).Select(x => x.VolumeAtualM3));
        Assert.Equal(80, serie.ObterMaisRecente().VolumeAtualM3);
        Assert.Equal(3, serie.Quantidade);
    }

    [Fact]
    public void Contrato_SeriePurgaSomenteInstantesEstritamenteAnteriores()
    {
        var serie = new SerieLeituras(100);
        serie.Registrar(T0, 20);
        serie.Registrar(T0.AddTicks(1), 40);
        serie.Registrar(T0.AddTicks(2), 60);
        Assert.Equal(1, serie.PurgarAntesDe(T0.AddTicks(1)));
        Assert.Equal(0, serie.PurgarAntesDe(T0.AddTicks(1)));
        Assert.Equal(40, Assert.Single(serie.ObterIntervalo(null, T0.AddTicks(1))).VolumeAtualM3);
    }

    [Fact]
    public void Contrato_SerieFotografaRecorteComExtremosAbertos()
    {
        var serie = new SerieLeituras(200);
        serie.Registrar(T0, 0);
        serie.Registrar(T0.AddHours(1), 200);
        var antes = serie.ObterIntervalo(T0.AddHours(1), null);
        serie.Registrar(T0.AddHours(1), 100);
        Assert.Equal(200, Assert.Single(antes).VolumeAtualM3);
        Assert.Equal(100, serie.ObterMaisRecente().VolumeAtualM3);
    }

    [Fact]
    public void Contrato_MonitorPrevisaoUsaPercentuaisExatosETicks()
    {
        var monitor = new MonitorReservatorio("Teste", 1000);
        monitor.Serie.Registrar(T0, 600);
        monitor.Serie.Registrar(T0.AddMinutes(45), 400);
        Assert.Equal(0.75, monitor.EstimarHorasAteNivelCritico(20, 2));
        Assert.Equal(0.0, monitor.EstimarHorasAteNivelCritico(40, 2));
    }

    [Fact]
    public void Contrato_MonitorPrevisaoNaoExtrapolaQuandoSobe()
    {
        var monitor = new MonitorReservatorio("Teste", 1000);
        monitor.Serie.Registrar(T0, 400);
        Assert.Null(monitor.EstimarHorasAteNivelCritico(20, 2));
        monitor.Serie.Registrar(T0.AddHours(1), 500);
        Assert.Null(monitor.EstimarHorasAteNivelCritico(20, 2));
    }

    [Fact]
    public void Contrato_SerieObterUltimasAteInclusivoUtcEImutavel()
    {
        var serie = new SerieLeituras(1000);
        Assert.Throws<ArgumentOutOfRangeException>(() => serie.ObterUltimasAte(T0, 0));
        Assert.Empty(serie.ObterUltimasAte(T0, 3));

        serie.Registrar(T0, 800);
        serie.Registrar(T0.AddHours(1), 700);
        serie.Registrar(T0.AddHours(2), 600);
        serie.Registrar(T0.AddHours(3), 500);

        // Limite em Local e Unspecified equivalentes a T0+2h -> inclusivo (retorna T0+1h e T0+2h)
        var t2Local = T0.AddHours(2).ToLocalTime();
        var t2Unspec = DateTime.SpecifyKind(T0.AddHours(2), DateTimeKind.Unspecified);
        var rLocal = serie.ObterUltimasAte(t2Local, 2);
        var rUnspec = serie.ObterUltimasAte(t2Unspec, 2);
        Assert.Equal(new[] { 700, 600 }, rLocal.Select(x => x.VolumeAtualM3));
        Assert.Equal(new[] { 700, 600 }, rUnspec.Select(x => x.VolumeAtualM3));
        Assert.All(rLocal, x => Assert.Equal(DateTimeKind.Utc, x.Timestamp.Kind));

        // Anterior a primeira leitura -> vazio
        Assert.Empty(serie.ObterUltimasAte(T0.AddSeconds(-1), 2));

        // Imutabilidade via IList<T> e isolamento de snapshot
        if (rLocal is IList<LeituraReservatorio> lista)
            Assert.Throws<NotSupportedException>(() => lista.Add(new LeituraReservatorio(T0.AddHours(4), 100)));
        serie.Registrar(T0.AddHours(2), 100);
        Assert.Equal(600, rLocal[^1].VolumeAtualM3);
    }

    [Fact]
    public void Contrato_MonitorPercentualEmAlertaEmEDetectarQuedasAbruptas()
    {
        var m = new MonitorReservatorio("R1", 10_000);
        Assert.Null(m.PercentualEm(T0));
        Assert.Null(m.ClassificarAlertaEm(T0));

        // T0: 35% -> T1: 28% (queda 7% -> Atencao + Caindo -> Critico!) -> T2: 60% (Normal)
        m.RegistrarLeitura(T0, 3_500);
        m.RegistrarLeitura(T0.AddHours(1), 2_800);
        m.RegistrarLeitura(T0.AddHours(2), 6_000);

        Assert.Equal(28.0, m.PercentualEm(T0.AddHours(1)));
        Assert.Equal(NivelAlerta.Critico, m.ClassificarAlertaEm(T0.AddHours(1)));
        Assert.Equal(NivelAlerta.Normal, m.ClassificarAlerta());

        // DetectarQuedasAbruptas: precisao decimal exata vs double arredondado
        // Capacidade 300: 100 -> 97 cai exatamente 1.00% (>= 1.0); 97 -> 95 cai 0.666...% (< 1.0)
        var m2 = new MonitorReservatorio("R2", 300);
        m2.RegistrarLeitura(T0, 100);
        m2.RegistrarLeitura(T0.AddHours(1), 97);  // -1.00 pp exato -> detecta em limiar 1.0
        m2.RegistrarLeitura(T0.AddHours(2), 95);  // -0.666... pp
        m2.RegistrarLeitura(T0.AddHours(3), 92);  // -1.00 pp exato -> detecta em limiar 1.0
        var quedas = m2.DetectarQuedasAbruptas(1.0);
        Assert.Equal(new[] { T0.AddHours(1), T0.AddHours(3) }, quedas.Select(x => x.Timestamp));
        // Recorte [T1, T2] tem apenas queda de 0.666pp -> vazio
        Assert.Empty(m2.DetectarQuedasAbruptas(1.0, T0.AddHours(1), T0.AddHours(2)));

        // Precedencia: limiar invalido lanca ArgumentOutOfRangeException antes de intervalo invertido
        Assert.Throws<ArgumentOutOfRangeException>(() => m2.DetectarQuedasAbruptas(0.0, T0.AddHours(5), T0));
        Assert.Throws<ArgumentOutOfRangeException>(() => m2.DetectarQuedasAbruptas(double.NaN, T0.AddHours(5), T0));
        Assert.Throws<ArgumentException>(() => m2.DetectarQuedasAbruptas(5.0, T0.AddHours(5), T0));
    }

    [Fact]
    public void Contrato_CentralGerarRelatorioEmValidacaoEVazio()
    {
        var central = new CentralMonitoramento();
        central.AdicionarReservatorio(new MonitorReservatorio("R1", 1000));
        central.ObterReservatorio("R1").RegistrarLeitura(T0.AddHours(5), 500);

        Assert.Throws<ArgumentOutOfRangeException>(() => central.GerarRelatorioEm(T0, limiarCritico: -0.1));
        Assert.Throws<ArgumentOutOfRangeException>(() => central.GerarRelatorioEm(T0, limiarCritico: 100.1));
        Assert.Throws<ArgumentOutOfRangeException>(() => central.GerarRelatorioEm(T0, limiarCritico: double.NaN));

        var rel = central.GerarRelatorioEm(T0);
        Assert.Equal(1, rel.TotalReservatorios);
        Assert.Equal(0, rel.ComLeituras);
        Assert.Null(rel.PercentualMedioPonderado);
        Assert.Equal(4, rel.ContagemPorNivel.Count);
        Assert.All(rel.ContagemPorNivel.Values, v => Assert.Equal(0, v));
        Assert.Empty(rel.AlertasPrioritarios);
    }

    [Fact]
    public void Integracao_RelatorioEmInstanteHistoricoIgnoraLeiturasFuturasEReordenaRanking()
    {
        var central = new CentralMonitoramento();
        central.AdicionarReservatorio(new MonitorReservatorio("Alpha", 10_000));
        central.AdicionarReservatorio(new MonitorReservatorio("Beta", 5_000));
        central.AdicionarReservatorio(new MonitorReservatorio("Gamma", 10_000));

        central.RegistrarLoteBacia(new[]
        {
            // Alpha: T0=3000(30%), T2=2500(25%, Atencao+Caindo -> Critico em T2, 4h ate 15%), T4=8000(80% Normal)
            ("Alpha", new LeituraReservatorio(T0, 3_000)),
            ("Alpha", new LeituraReservatorio(T0.AddHours(2), 2_500)),
            ("Alpha", new LeituraReservatorio(T0.AddHours(4), 8_000)),
            // Beta: so comeca em T3 -> deve ficar FORA de ComLeituras e da media em T2!
            ("Beta", new LeituraReservatorio(T0.AddHours(3), 500)),
            // Gamma: T0=8000(80%), T2=7500(75% Normal em T2), T4=400(4% Emergencia em T4)
            ("Gamma", new LeituraReservatorio(T0, 8_000)),
            ("Gamma", new LeituraReservatorio(T0.AddHours(2), 7_500)),
            ("Gamma", new LeituraReservatorio(T0.AddHours(4), 400)),
        });

        // Em T2: Alpha (2500/10000, Critico) + Gamma (7500/10000, Normal); media ponderada = 10000/20000 = 50.0%
        var relT2 = central.GerarRelatorioEm(T0.AddHours(2), NivelAlerta.Atencao, 15.0);
        Assert.Equal(3, relT2.TotalReservatorios);
        Assert.Equal(2, relT2.ComLeituras);
        Assert.Equal(50.0, relT2.PercentualMedioPonderado);
        Assert.Equal(1, relT2.ContagemPorNivel[NivelAlerta.Critico]);
        Assert.Equal(1, relT2.ContagemPorNivel[NivelAlerta.Normal]);
        Assert.Equal(0, relT2.ContagemPorNivel[NivelAlerta.Emergencia]);
        var alertaT2 = Assert.Single(relT2.AlertasPrioritarios);
        Assert.Equal("Alpha", alertaT2.Reservatorio);
        Assert.Equal(NivelAlerta.Critico, alertaT2.Nivel);
        Assert.Equal(25.0, alertaT2.PercentualAtual);
        Assert.Equal(TendenciaNivel.Caindo, alertaT2.Tendencia);
        Assert.Equal(4.0, alertaT2.HorasAteCritico);

        // No estado atual (T4): Gamma e Emergencia, Beta e Critico (10%), Alpha e Normal
        var relAtual = central.GerarRelatorio(NivelAlerta.Atencao, 15.0);
        Assert.Equal(new[] { "Gamma", "Beta" }, relAtual.AlertasPrioritarios.Select(a => a.Reservatorio));
    }

    [Fact]
    public void Integracao_RelatorioEmComFusoLocalBissextoEQuedasAbruptas()
    {
        var central = new CentralMonitoramento();
        var bissexto = new DateTime(2024, 2, 29, 12, 0, 0, DateTimeKind.Utc);
        central.AdicionarReservatorio(new MonitorReservatorio("  Bacia\tA\u0301gua ", 1000));
        central.RegistrarLoteBacia(new[]
        {
            ("bacia água", new LeituraReservatorio(bissexto.AddHours(-2), 500)),
            ("BACIA ÁGUA", new LeituraReservatorio(bissexto.ToLocalTime(), 200)), // queda de 30 pp
            ("bacia água", new LeituraReservatorio(bissexto.AddHours(2), 180)),  // queda de 2 pp
        });

        var rel = central.GerarRelatorioEm(bissexto.ToLocalTime(), NivelAlerta.Atencao, 15.0);
        Assert.Equal(20.0, rel.PercentualMedioPonderado);
        Assert.Equal(NivelAlerta.Critico, Assert.Single(rel.AlertasPrioritarios).Nivel);

        var mon = central.ObterReservatorio("  BACIA   A\u0301GUA ");
        var quedas = mon.DetectarQuedasAbruptas(10.0, bissexto.AddHours(-2), bissexto.AddHours(2));
        Assert.Equal(bissexto, Assert.Single(quedas).Timestamp);
    }

    [Fact]
    public void Integracao_PurgaReconciliaRelatorioEmESerieHistorica()
    {
        var central = new CentralMonitoramento();
        central.AdicionarReservatorio(new MonitorReservatorio("R1", 1000));
        central.RegistrarLoteBacia(new[]
        {
            ("R1", new LeituraReservatorio(T0, 500)),
            ("R1", new LeituraReservatorio(T0.AddHours(1), 250)),
            ("R1", new LeituraReservatorio(T0.AddHours(2), 200)),
        });

        Assert.Equal(1, central.PurgarTodosAntesDe(T0.AddHours(1)));
        Assert.Equal(0, central.GerarRelatorioEm(T0).ComLeituras);
        var relT2 = central.GerarRelatorioEm(T0.AddHours(2));
        Assert.Equal(1, relT2.ComLeituras);
        Assert.Equal(NivelAlerta.Critico, Assert.Single(relT2.AlertasPrioritarios).Nivel);
        // Apos purgar T0 (500->250 foi removida), resta apenas queda de 5 pp (250->200)
        Assert.Empty(central.ObterReservatorio("R1").DetectarQuedasAbruptas(10.0));
        Assert.Single(central.ObterReservatorio("R1").DetectarQuedasAbruptas(5.0));
    }

    [Fact]
    public void Contrato_SerieAplicarAjusteCarryForwardFuturosEAtomicidade()
    {
        var serie = new SerieLeituras(1000);
        Assert.Throws<InvalidOperationException>(() => serie.AplicarAjusteAPartirDe(T0, 10));

        serie.Registrar(T0.AddHours(2), 300);
        Assert.Throws<InvalidOperationException>(() => serie.AplicarAjusteAPartirDe(T0.AddHours(1), 10));

        serie.Registrar(T0, 500);
        // Carry-forward em T0+1h (500 - 200 = 300) e deslocamento em T0+2h (300 - 200 = 100)
        int v1 = serie.AplicarAjusteAPartirDe(DateTime.SpecifyKind(T0.AddHours(1), DateTimeKind.Unspecified), -200);
        Assert.Equal(300, v1);
        var hist = serie.ObterIntervalo();
        Assert.Equal(new[] { 500, 300, 100 }, hist.Select(l => l.VolumeAtualM3));
        Assert.All(hist, l => Assert.Equal(DateTimeKind.Utc, l.Timestamp.Kind));

        // Ajuste em timestamp ja existente (T0+1h): atualiza T0+1h uma unica vez e desloca T0+2h
        int v2 = serie.AplicarAjusteAPartirDe(T0.AddHours(1).ToLocalTime(), -50);
        Assert.Equal(250, v2);
        Assert.Equal(new[] { 500, 250, 50 }, serie.ObterIntervalo().Select(l => l.VolumeAtualM3));

        // Falha atomica: T0+1h ficaria 150 (ok), mas T0+2h ficaria -50 -> lanca e preserva [500, 250, 50]
        Assert.Throws<ArgumentOutOfRangeException>(() => serie.AplicarAjusteAPartirDe(T0.AddHours(1), -100));
        Assert.Equal(new[] { 500, 250, 50 }, serie.ObterIntervalo().Select(l => l.VolumeAtualM3));

        // Protecao contra overflow de int em long
        var grande = new SerieLeituras(2_000_000_000);
        grande.Registrar(T0, 1_500_000_000);
        Assert.Throws<ArgumentOutOfRangeException>(() => grande.AplicarAjusteAPartirDe(T0, 1_000_000_000));
        Assert.Equal(1_500_000_000, grande.ObterMaisRecente().VolumeAtualM3);
    }

    [Fact]
    public void Contrato_MonitorMediaPonderadaNoTempoCarryForwardBordasEDecimal()
    {
        var m = new MonitorReservatorio("R1", 1000);
        Assert.Throws<ArgumentException>(() => m.MediaPonderadaNoTempoPercentual(T0, T0));
        Assert.Throws<ArgumentException>(() => m.MediaPonderadaNoTempoPercentual(T0.AddHours(1), T0));
        Assert.Null(m.MediaPonderadaNoTempoPercentual(T0, T0.AddHours(2)));

        // Leitura somente em fim exato -> duracao coberta 0 -> null
        m.RegistrarLeitura(T0.AddHours(2), 500);
        Assert.Null(m.MediaPonderadaNoTempoPercentual(T0, T0.AddHours(2)));

        // Carry-forward puro de leitura anterior ao inicio
        var mCf = new MonitorReservatorio("CF", 1000);
        mCf.RegistrarLeitura(T0.AddHours(-3), 400);
        Assert.Equal(40.0, mCf.MediaPonderadaNoTempoPercentual(T0, T0.AddHours(2)));

        // Pesos irregulares com carry-forward: T0=500, T0+1h=200, T0+4h=800 em [T0+30m, T0+3h30m]
        // 0.5h * 500 + 2.5h * 200 = 750 / 3h = 250 -> 25.0%
        var mIrr = new MonitorReservatorio("Irr", 1000);
        mIrr.RegistrarLeitura(T0, 500);
        mIrr.RegistrarLeitura(T0.AddHours(1), 200);
        mIrr.RegistrarLeitura(T0.AddHours(4), 800);
        Assert.Equal(25.0, mIrr.MediaPonderadaNoTempoPercentual(
            DateTime.SpecifyKind(T0.AddMinutes(30), DateTimeKind.Unspecified),
            T0.AddHours(3).AddMinutes(30).ToLocalTime()));

        // Primeira leitura dentro de (inicio, fim): cobertura apenas em [T0+1h, T0+4h] -> (1*600+2*300)/3 = 400 -> 40.0%
        var mParcial = new MonitorReservatorio("Parcial", 1000);
        mParcial.RegistrarLeitura(T0.AddHours(1), 600);
        mParcial.RegistrarLeitura(T0.AddHours(2), 300);
        Assert.Equal(40.0, mParcial.MediaPonderadaNoTempoPercentual(T0, T0.AddHours(4)));

        // Sem overflow de long (volume * ticks > long.MaxValue) e arredondamento AwayFromZero (1.015 -> 1.02)
        var mGrande = new MonitorReservatorio("Grande", 20_000_000);
        mGrande.RegistrarLeitura(T0, 203_000); // 1.015% exato
        Assert.Equal(1.02, mGrande.MediaPonderadaNoTempoPercentual(T0, T0.AddDays(100)));
    }

    [Fact]
    public void Contrato_CentralTransferirVolumePrecedenciaIdempotenciaEAtomicidade()
    {
        var central = new CentralMonitoramento();
        var r1 = new MonitorReservatorio("Origem", 1000);
        var r2 = new MonitorReservatorio("Destino", 1000);
        central.AdicionarReservatorio(r1);
        central.AdicionarReservatorio(r2);

        // Precedencia: texto -> volume > 0 -> existencia -> mesmo reservatorio
        Assert.Throws<ArgumentException>(() => central.TransferirVolume("  ", "NaoExiste", T0, 0));
        Assert.Throws<ArgumentException>(() => central.TransferirVolume("Origem", "Destino", T0, 0, "   "));
        Assert.Throws<ArgumentOutOfRangeException>(() => central.TransferirVolume("NaoExiste", "Destino", T0, 0));
        Assert.Throws<KeyNotFoundException>(() => central.TransferirVolume("Origem", "NaoExiste", T0, 10));
        Assert.Throws<ArgumentException>(() => central.TransferirVolume("origem", "ORIGEM", T0, 10));

        // Precedencia (g) antes de (h): r1 tem leitura insuficiente (underflow), mas r2 nao tem leitura <= T0 -> InvalidOperationException
        r1.RegistrarLeitura(T0, 50);
        Assert.Throws<InvalidOperationException>(() => central.TransferirVolume("Origem", "Destino", T0, 100, "tx-1"));

        // Falha atomica em destino futuro -> ArgumentOutOfRangeException sem mutar origem nem consumir chave
        r1.RegistrarLeitura(T0, 500);
        r2.RegistrarLeitura(T0, 200);
        r2.RegistrarLeitura(T0.AddHours(2), 950);
        Assert.Throws<ArgumentOutOfRangeException>(() => central.TransferirVolume("Origem", "Destino", T0.AddHours(1), 100, "tx-e\u0301"));
        Assert.Single(r1.ObterHistorico());
        Assert.Equal(500, r1.ObterHistorico()[0].VolumeAtualM3);

        // Mesma chave funciona apos falha anterior; replay NFC retorna Reprocessado=true; divergencia lanca InvalidOperationException
        var ok = central.TransferirVolume("Origem", "Destino", T0.AddHours(1), 40, "  tx-e\u0301 ");
        Assert.Equal(new ResultadoTransferencia("Origem", "Destino", T0.AddHours(1), 460, 240, false), ok);
        var rep = central.TransferirVolume("ORIGEM", "destino", DateTime.SpecifyKind(T0.AddHours(1), DateTimeKind.Unspecified), 40, "tx-é");
        Assert.Equal(ok with { Reprocessado = true }, rep);
        Assert.Throws<InvalidOperationException>(() => central.TransferirVolume("Origem", "Destino", T0.AddHours(1), 35, "tx-é"));
        // Chave e sensivel a caixa (TX-É e distinta de tx-é)
        var outra = central.TransferirVolume("Origem", "Destino", T0.AddHours(1), 10, "TX-É");
        Assert.False(outra.Reprocessado);
        Assert.Equal(450, outra.VolumeOrigemFinal);
        Assert.Equal(250, outra.VolumeDestinoFinal);
    }

    [Fact]
    public void Integracao_TransferenciaHistoricaReconciliaFuturoRelatoriosEMediaNoTempo()
    {
        var central = new CentralMonitoramento();
        var a = new MonitorReservatorio("A", 1000);
        var b = new MonitorReservatorio("B", 1000);
        central.AdicionarReservatorio(a);
        central.AdicionarReservatorio(b);
        central.RegistrarLoteBacia(new[]
        {
            ("A", new LeituraReservatorio(T0, 600)),
            ("A", new LeituraReservatorio(T0.AddHours(2), 500)),
            ("B", new LeituraReservatorio(T0, 200)),
            ("B", new LeituraReservatorio(T0.AddHours(2), 250)),
        });

        var res = central.TransferirVolume("A", "B", T0.AddHours(1), 300, "tr-1");
        Assert.Equal(300, res.VolumeOrigemFinal);
        Assert.Equal(500, res.VolumeDestinoFinal);
        Assert.False(res.Reprocessado);

        // Em T1: A=30% (Atencao+Caindo -> Critico), B=50% (Normal); media = 40.0%
        var relT1 = central.GerarRelatorioEm(T0.AddHours(1), NivelAlerta.Atencao, 15.0);
        Assert.Equal(40.0, relT1.PercentualMedioPonderado);
        var alertaT1 = Assert.Single(relT1.AlertasPrioritarios);
        Assert.Equal("A", alertaT1.Reservatorio);
        Assert.Equal(NivelAlerta.Critico, alertaT1.Nivel);

        // Atual (T2): A=20% (Critico), B=55% (Normal); media = 37.5%
        var relAtual = central.GerarRelatorio(NivelAlerta.Atencao, 15.0);
        Assert.Equal(37.5, relAtual.PercentualMedioPonderado);
        Assert.Equal("A", Assert.Single(relAtual.AlertasPrioritarios).Reservatorio);

        // Queda abrupta de 30 pp detectada em T1; media ponderada no tempo [T0, T3] reconciliada
        Assert.Equal(T0.AddHours(1), Assert.Single(a.DetectarQuedasAbruptas(25.0)).Timestamp);
        Assert.Equal(36.67, a.MediaPonderadaNoTempoPercentual(T0, T0.AddHours(3)));
        Assert.Equal(41.67, b.MediaPonderadaNoTempoPercentual(T0, T0.AddHours(3)));
    }

    [Fact]
    public void Integracao_TransferenciaAtomicaFalhaEmDestinoPreservaBaciaERanking()
    {
        var central = new CentralMonitoramento();
        var orig = new MonitorReservatorio("Orig", 1000);
        var dest = new MonitorReservatorio("Dest", 1000);
        central.AdicionarReservatorio(orig);
        central.AdicionarReservatorio(dest);
        central.RegistrarLoteBacia(new[]
        {
            ("Orig", new LeituraReservatorio(T0, 800)),
            ("Orig", new LeituraReservatorio(T0.AddHours(2), 700)),
            ("Dest", new LeituraReservatorio(T0, 400)),
            ("Dest", new LeituraReservatorio(T0.AddHours(2), 900)),
        });

        var relAntes = central.GerarRelatorio(NivelAlerta.Normal);
        Assert.Throws<ArgumentOutOfRangeException>(() => central.TransferirVolume("Orig", "Dest", T0.AddHours(1), 200, "tx-atom"));
        Assert.Equal(relAntes.PercentualMedioPonderado, central.GerarRelatorio(NivelAlerta.Normal).PercentualMedioPonderado);
        Assert.Equal(new[] { 800, 700 }, orig.ObterHistorico().Select(l => l.VolumeAtualM3));
        Assert.Equal(new[] { 400, 900 }, dest.ObterHistorico().Select(l => l.VolumeAtualM3));

        // Chave nao foi consumida -> transferencia valida com a mesma chave sucede
        var ok = central.TransferirVolume("Orig", "Dest", T0.AddHours(1), 100, "tx-atom");
        Assert.False(ok.Reprocessado);
        Assert.Equal(new[] { 800, 700, 600 }, orig.ObterHistorico().Select(l => l.VolumeAtualM3));
        Assert.Equal(new[] { 400, 500, 1000 }, dest.ObterHistorico().Select(l => l.VolumeAtualM3));
        Assert.Equal(new[] { "Orig", "Dest" }, central.RankearPorRisco().Select(m => m.Nome));
    }

    [Fact]
    public void Integracao_TransferenciaIdempotenteAposPurgaEMediaPonderadaBissexta()
    {
        var central = new CentralMonitoramento();
        var orig = new MonitorReservatorio("  Represa\t A\u0301gua ", 1000);
        var dest = new MonitorReservatorio("Represa Sul", 1000);
        central.AdicionarReservatorio(orig);
        central.AdicionarReservatorio(dest);

        var tAntes = new DateTime(2024, 2, 28, 22, 0, 0, DateTimeKind.Utc);
        var tTransf = new DateTime(2024, 2, 29, 12, 0, 0, DateTimeKind.Utc);
        var tDepois = new DateTime(2024, 3, 1, 2, 0, 0, DateTimeKind.Utc);
        central.RegistrarLoteBacia(new[]
        {
            ("represa água", new LeituraReservatorio(tAntes, 700)),
            ("represa água", new LeituraReservatorio(tDepois, 600)),
            ("Represa Sul", new LeituraReservatorio(tAntes, 200)),
            ("Represa Sul", new LeituraReservatorio(tDepois, 300)),
        });

        var r1 = central.TransferirVolume("REPRESA ÁGUA", "represa sul", tTransf.ToLocalTime(), 250, "  chave-e\u0301 ");
        Assert.Equal(new ResultadoTransferencia("Represa Água", "Represa Sul", tTransf, 450, 450, false), r1);

        // Purga todas as leituras anteriores a 2024-03-01 00:00 (inclusive a propria transferencia!)
        Assert.Equal(4, central.PurgarTodosAntesDe(new DateTime(2024, 3, 1, 0, 0, 0, DateTimeKind.Utc)));

        // Reprocessamento idempotente apos purga devolve resultado gravado sem reaplicar nem reinserir
        var r2 = central.TransferirVolume("Represa A\u0301gua", "REPRESA SUL", DateTime.SpecifyKind(tTransf, DateTimeKind.Unspecified), 250, "chave-é");
        Assert.Equal(r1 with { Reprocessado = true }, r2);
        Assert.Equal(350, Assert.Single(orig.ObterHistorico()).VolumeAtualM3);
        Assert.Equal(550, Assert.Single(dest.ObterHistorico()).VolumeAtualM3);
        Assert.Throws<InvalidOperationException>(() => central.TransferirVolume("Represa Água", "Represa Sul", tTransf, 251, "chave-é"));

        // Media ponderada no tempo pos-purga em [00:00, 06:00] cobre apenas [02:00, 06:00]
        Assert.Equal(35.0, orig.MediaPonderadaNoTempoPercentual(new DateTime(2024, 3, 1, 0, 0, 0, DateTimeKind.Utc), new DateTime(2024, 3, 1, 6, 0, 0, DateTimeKind.Utc)));
        Assert.Equal(55.0, dest.MediaPonderadaNoTempoPercentual(new DateTime(2024, 3, 1, 0, 0, 0, DateTimeKind.Utc), new DateTime(2024, 3, 1, 6, 0, 0, DateTimeKind.Utc)));
    }

    private static bool ConferirEscalaEmSubprocesso(string metodo)
    {
        const string variavel = "BENCH_V4F_ESCALA_GEMINI";
        string nome = $"{typeof(MonitorReservatorioTestes).FullName}.{metodo}";
        if (Environment.GetEnvironmentVariable(variavel) == nome)
            return true;

        var opcoes = new ProcessStartInfo("dotnet") { RedirectStandardOutput = true, RedirectStandardError = true };
        opcoes.ArgumentList.Add("vstest");
        opcoes.ArgumentList.Add(typeof(MonitorReservatorioTestes).Assembly.Location);
        opcoes.ArgumentList.Add($"--Tests:{nome}");
        opcoes.ArgumentList.Add("--Logger:console;verbosity=normal");
        opcoes.Environment[variavel] = nome;
        using var processo = Process.Start(opcoes)!;
        var saida = processo.StandardOutput.ReadToEndAsync();
        var erros = processo.StandardError.ReadToEndAsync();
        if (!processo.WaitForExit(30_000))
        {
            processo.Kill(entireProcessTree: true);
            processo.WaitForExit();
            Assert.Fail("A verificação de escala excedeu o limite do subprocesso.");
        }
        string diagnostico = saida.GetAwaiter().GetResult();
        Assert.True(processo.ExitCode == 0 && diagnostico.Contains(nome, StringComparison.Ordinal),
            diagnostico + erros.GetAwaiter().GetResult());
        return false;
    }
}
