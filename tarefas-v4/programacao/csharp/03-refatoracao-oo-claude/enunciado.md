# Tarefa: refatorar a pontuação de modalidades esportivas para OO (C#)

O arquivo `Pontuacao.cs` (namespace `Solucao`; não altere `Solucao.csproj`) calcula os pontos de
uma partida com um `switch` sobre o nome da modalidade e monta a classificação de um
campeonato. Para cada modalidade nova é preciso mexer no `switch`. **Refatore para um desenho
orientado a objetos** (padrão *Strategy*), mantendo a classe estática `Pontuacao` funcionando
**exatamente** como hoje (mesmos resultados e mesmos **tipos** de exceção, na mesma ordem de
verificação), agora delegando para o novo desenho.

## Tipos exigidos (namespace `Solucao`)

```csharp
public interface IRegraPontuacao
{
    string Modalidade { get; }    // nome em minúsculas: "futebol", "volei", "basquete", "handebol"
    (int Mandante, int Visitante) Pontos(int placarMandante, int placarVisitante);
}

public sealed class RegraFutebol : IRegraPontuacao { ... }
public sealed class RegraVolei : IRegraPontuacao { ... }
public sealed class RegraBasquete : IRegraPontuacao { ... }
public sealed class RegraHandebol : IRegraPontuacao { ... }

public sealed class CatalogoRegras
{
    public static CatalogoRegras Padrao();            // catálogo NOVO a cada chamada, com as 4 regras
    public CatalogoRegras();                          // catálogo vazio
    public void Registrar(IRegraPontuacao regra);
    public IRegraPontuacao Obter(string modalidade);
}

public sealed class Campeonato
{
    public Campeonato(IRegraPontuacao regra);
    public void RegistrarPartida(string mandante, int placarMandante, int placarVisitante, string visitante);
    public IReadOnlyList<string> Classificacao();
}
```

## Regras

- Cada `Regra*.Pontos` aplica as regras atuais da sua modalidade (veja o código original) e
  lança `ArgumentOutOfRangeException` se algum placar for negativo (antes das demais
  validações), e `ArgumentException` nos placares inválidos da modalidade (vôlei fora de
  3×0..2, empate no basquete).
- `CatalogoRegras.Obter`: busca **sem diferenciar maiúsculas/minúsculas**; modalidade
  desconhecida → `ArgumentException`. `Registrar`: `ArgumentException` se já houver regra com a
  mesma modalidade (sem diferenciar maiúsculas/minúsculas); `ArgumentNullException` se `null`.
  Qualquer implementação de `IRegraPontuacao` pode ser registrada.
- `Campeonato` usa **apenas** a regra recebida (qualquer `IRegraPontuacao`).
  `RegistrarPartida` propaga as exceções da regra e, nesse caso, não registra nada.
  `Classificacao()` devolve as linhas `"<time>: <pontos>"` no mesmo formato e ordem de
  `Pontuacao.Classificacao` (pontos desc, nome ordinal; times com 0 ponto aparecem).
- `Pontuacao.Calcular` e `Pontuacao.Classificacao` mantêm as assinaturas e o comportamento
  (inclusive: placar negativo com modalidade desconhecida → `ArgumentOutOfRangeException`).

Os testes são xUnit e usam só a API pública (podem definir suas próprias regras implementando
`IRegraPontuacao`).
