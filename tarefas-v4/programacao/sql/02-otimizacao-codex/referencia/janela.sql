-- Produz parâmetros escalares para que a busca possa usar os limites do índice.
WITH argumentos AS (
    SELECT
        :centro AS centro,
        COALESCE(:situacao, 'entregue') AS situacao,
        :inicio || 'T00:00:00' AS hora_inicio,
        :fim || 'T23:59:59' AS hora_fim,
        :peso_minimo AS peso_minimo,
        :peso_maximo AS peso_maximo,
        COALESCE(:cursor_sentido, 'anteriores') AS cursor_sentido,
        :limite AS limite,
        CASE
            WHEN :cursor_hora IS NOT NULL AND :cursor_id IS NOT NULL
            THEN :cursor_hora
        END AS cursor_hora,
        CASE
            WHEN :cursor_hora IS NOT NULL AND :cursor_id IS NOT NULL
            THEN :cursor_id
        END AS cursor_id
)
SELECT
    centro,
    situacao,
    CASE
        WHEN cursor_hora IS NOT NULL AND cursor_sentido = 'posteriores'
        THEN MAX(hora_inicio, cursor_hora)
        ELSE hora_inicio
    END AS hora_inicio,
    CASE
        WHEN cursor_hora IS NOT NULL AND cursor_sentido = 'anteriores'
        THEN MIN(hora_fim, cursor_hora)
        ELSE hora_fim
    END AS hora_fim,
    peso_minimo,
    limite,
    cursor_hora,
    cursor_id,
    cursor_sentido,
    peso_maximo,
    hora_inicio AS inicio_base,
    hora_fim AS fim_base,
    :ate_id AS ate_id,
    COALESCE(:auditar_excluidos, 0) AS auditar_excluidos
FROM argumentos;
