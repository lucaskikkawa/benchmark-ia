# Tarefa: corrigir o bilhete único — tarifário, cartão, faturamento e central (C#)

O projeto (namespace `Solucao`, `Solucao.csproj` — não altere o .csproj) tem 4 arquivos que colaboram:
`Tarifario.cs` (tarifas e descontos, sem estado) → `CartaoTransporte.cs` (saldo, integração, estorno,
extrato) → `Faturamento.cs` (resumo mensal de um extrato) → `Central.cs` (vários cartões, tradução de
erros, relatórios). Há reclamações: cobranças erradas na madrugada e para estudantes, integrações
indevidas, recargas recusadas sem motivo, extrato que "muda sozinho", estornos que deixam o cartão num
estado estranho, faturamento mensal errado e relatórios da central incompletos. Há **vários bugs
espalhados pelos 4 arquivos**, inclusive na passagem de dados e de erros entre eles.

Os **comentários XML de cada classe** são a especificação e estão certos. **Corrija os bugs** sem
mudar a API pública (nomes, assinaturas, constantes, tipos, records). Resumo:

- `Tarifario.TarifaCheia(modal, momento)`: madrugada = `momento.TimeOfDay` em `[00:00, 05:00)` → 90%
  da tarifa, 2 casas, meio para cima (`4,45` → `4,01`; às 05:00 já é tarifa cheia).
  `AplicarTipo(valor, tipo, passagensHoje)`: estudante paga metade (2 casas, **meio centavo para
  cima** — `Math.Round` é bancário por padrão) se `passagensHoje < 4`; idoso 0; comum o valor.
- `CartaoTransporte`: `Recarregar` → `valor <= 0` ou mais de 2 casas → `ArgumentOutOfRangeException`;
  **saldo resultante** acima de `SaldoMaximo` → `InvalidOperationException`. `PagarPassagem`:
  momento anterior ao último pagamento → `ArgumentException`; catraca duplicada (mesmo modal a menos
  de 1 min) → `InvalidOperationException`; integração até `JanelaIntegracao` (inclusive) após a
  última tarifa cheia, só para modal **diferente** do dela, uma por tarifa cheia, pagando a diferença
  (mínimo 0); saldo insuficiente → `InvalidOperationException` sem alterar nada.
  `EstornarUltimaPassagem` (até 10 min, uma vez) devolve o valor e volta **todo** o estado (integração,
  último pagamento/modal, contagem diária). `Extrato` é uma **cópia**. `GastoNoMes` usa `Faturamento`.
- `Faturamento.Resumo(transacoes, ano, mes) -> ResumoMensal(Passagens, Gasto, Estornos, Recargas)`:
  cada transação no mês do seu momento; `Passagens` conta todas as passagens (inclusive de valor 0);
  `Gasto` = cobrado nas passagens **menos** os estornos; `mes` fora de 1..12 → `ArgumentOutOfRangeException`.
- `Central`: números com `Trim()`; `Emitir` duplicado → `InvalidOperationException`; `Cartao`
  inexistente → `KeyNotFoundException`; `Passar` devolve `ResultadoPassagem(true, valor, null)` ou
  traduz `InvalidOperationException` → `(false, 0, "recusada")` e `ArgumentException` →
  `(false, 0, "invalida")`; `RelatorioMes` lista **todos** os cartões emitidos (gasto decrescente,
  depois número ordinal); `TotalPorTipo` traz os 3 tipos.

Os testes são xUnit e usam só a API pública.
