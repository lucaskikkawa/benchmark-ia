# Suposições

- As sugestões mantêm a ordem de entrada dos SKUs para facilitar a conferência com o relatório de saldo.
- A função recebe registros já validados pelo sistema de estoque. Campos ausentes e tipos incompatíveis podem produzir as exceções nativas do Python.
- A origem garante SKUs únicos. Se houver repetição, a função calcula cada linha separadamente, sem consolidar registros.
