# Tarefa: corrigir o cartão de transporte (C#)

O arquivo `CartaoTransporte.cs` (namespace `Solucao`, projeto `Solucao.csproj` — não altere o
.csproj) implementa o cartão do bilhete único: recargas, pagamento de passagem com integração
ônibus/metrô e extrato. Há reclamações de passageiros: cobranças erradas para estudantes,
integrações que não deveriam acontecer (ou que deveriam e não acontecem), recargas acima do
limite, extrato que "muda sozinho" e saldo/integração inconsistentes depois de uma passagem
recusada.

O **comentário XML da classe** descreve as regras corretas — ele é a especificação. **Corrija os
bugs** sem mudar a API pública (nomes, assinaturas, constantes, tipos). Resumo:

- `Recarregar(valor, momento)`: `valor <= 0` ou com mais de 2 casas decimais →
  `ArgumentOutOfRangeException`; se o **saldo resultante** passar de `SaldoMaximo` →
  `InvalidOperationException` (nada muda).
- `PagarPassagem(modal, momento)`: `momento` anterior ao último pagamento → `ArgumentException`.
  Integração até `JanelaIntegracao` (inclusive) após a última tarifa **cheia**, no máximo uma
  integração por tarifa cheia, pagando a diferença de tarifas (mínimo 0). Estudante paga metade
  arredondada a 2 casas com meio centavo para cima; idoso paga 0. Saldo insuficiente →
  `InvalidOperationException` sem alterar nada (saldo, extrato **e** estado de integração).
- `Extrato`: cópia das transações (um extrato obtido antes não muda depois).

Os testes são xUnit e usam só a API pública.
