WITH selecionados AS (
    SELECT
        id,
        ocorrido_em,
        peso_g,
        SUBSTR(ocorrido_em, 1, 10) AS dia,
        CASE
            WHEN SUBSTR(ocorrido_em, 12, 2) < '06' THEN 0
            WHEN SUBSTR(ocorrido_em, 12, 2) < '12' THEN 1
            WHEN SUBSTR(ocorrido_em, 12, 2) < '18' THEN 2
            ELSE 3
        END AS turno,
        CASE WHEN
            :cursor_hora IS NULL
            OR (:cursor_sentido = 'anteriores' AND (ocorrido_em, id) < (:cursor_hora, :cursor_id))
            OR (:cursor_sentido = 'posteriores' AND (ocorrido_em, id) > (:cursor_hora, :cursor_id))
        THEN 1 ELSE 0 END AS passa_cursor
    FROM envios
    WHERE situacao = :situacao
      AND centro COLLATE NOCASE = :centro
      AND ocorrido_em >= CASE WHEN :auditar_excluidos = 1 THEN :inicio_base ELSE :hora_inicio END
      AND ocorrido_em <= CASE WHEN :auditar_excluidos = 1 THEN :fim_base ELSE :hora_fim END
      AND (:ate_id IS NULL OR id <= :ate_id)
      AND (
          :peso_minimo IS NULL
          OR peso_g >= :peso_minimo
      )
      AND (:peso_maximo IS NULL OR peso_g <= :peso_maximo)
),
extremos AS (
    SELECT
        id,
        ocorrido_em,
        peso_g,
        dia,
        turno,
        passa_cursor,
        FIRST_VALUE(id) OVER (
            PARTITION BY passa_cursor, dia, turno
            ORDER BY ocorrido_em, id
        ) AS primeiro_turno,
        FIRST_VALUE(id) OVER (
            PARTITION BY passa_cursor, dia, turno
            ORDER BY ocorrido_em DESC, id DESC
        ) AS ultimo_turno,
        FIRST_VALUE(id) OVER (
            PARTITION BY passa_cursor, dia
            ORDER BY ocorrido_em, id
        ) AS primeiro_dia,
        FIRST_VALUE(id) OVER (
            PARTITION BY passa_cursor, dia
            ORDER BY ocorrido_em DESC, id DESC
        ) AS ultimo_dia,
        FIRST_VALUE(id) OVER (
            PARTITION BY passa_cursor
            ORDER BY ocorrido_em, id
        ) AS primeiro_periodo,
        FIRST_VALUE(id) OVER (
            PARTITION BY passa_cursor
            ORDER BY ocorrido_em DESC, id DESC
        ) AS ultimo_periodo
    FROM selecionados
    WHERE passa_cursor = 1 OR :auditar_excluidos = 1
),
por_turno AS (
    SELECT
        dia,
        turno,
        COUNT(*) AS envios,
        SUM(peso_g) AS peso_total,
        MIN(peso_g) AS peso_minimo,
        MAX(peso_g) AS peso_maximo,
        MIN(ocorrido_em) AS primeiro_horario,
        MAX(ocorrido_em) AS ultimo_horario,
        MIN(primeiro_turno) AS primeiro_id,
        MIN(ultimo_turno) AS ultimo_id
    FROM extremos
    WHERE passa_cursor = 1
    GROUP BY dia, turno
),
por_dia AS (
    SELECT
        dia,
        COUNT(*) AS envios,
        SUM(peso_g) AS peso_total,
        MIN(peso_g) AS peso_minimo,
        MAX(peso_g) AS peso_maximo,
        MIN(ocorrido_em) AS primeiro_horario,
        MAX(ocorrido_em) AS ultimo_horario,
        MIN(primeiro_dia) AS primeiro_id,
        MIN(ultimo_dia) AS ultimo_id,
        COUNT(DISTINCT turno) AS turnos_ativos
    FROM extremos
    WHERE passa_cursor = 1
    GROUP BY dia
),
dias_com_anterior AS (
    SELECT
        dia,
        envios,
        peso_total,
        peso_minimo,
        peso_maximo,
        primeiro_horario,
        ultimo_horario,
        primeiro_id,
        ultimo_id,
        turnos_ativos,
        LAG(dia) OVER janela AS data_anterior,
        LAG(envios) OVER janela AS envios_anteriores,
        LAG(peso_total) OVER janela AS peso_anterior
    FROM por_dia
    WINDOW janela AS (ORDER BY dia)
),
por_periodo AS (
    SELECT
        passa_cursor,
        COUNT(*) AS envios,
        SUM(peso_g) AS peso_total,
        MIN(peso_g) AS peso_minimo,
        MAX(peso_g) AS peso_maximo,
        MIN(ocorrido_em) AS primeiro_horario,
        MAX(ocorrido_em) AS ultimo_horario,
        MIN(primeiro_periodo) AS primeiro_id,
        MIN(ultimo_periodo) AS ultimo_id,
        COUNT(DISTINCT dia) AS dias_ativos
    FROM extremos
    GROUP BY passa_cursor
),
linhas AS (
    SELECT
        CASE WHEN passa_cursor = 1 THEN 'periodo' ELSE 'excluidos_cursor' END AS nivel,
        NULL AS dia,
        NULL AS turno,
        envios,
        peso_total,
        peso_minimo,
        peso_maximo,
        primeiro_horario,
        primeiro_id,
        ultimo_horario,
        ultimo_id,
        dias_ativos,
        NULL AS turnos_ativos,
        NULL AS diferenca_envios,
        NULL AS diferenca_peso,
        1 - passa_cursor AS ordem
    FROM por_periodo

    UNION ALL

    SELECT
        'dia',
        dia,
        NULL,
        envios,
        peso_total,
        peso_minimo,
        peso_maximo,
        primeiro_horario,
        primeiro_id,
        ultimo_horario,
        ultimo_id,
        NULL,
        turnos_ativos,
        CASE
            WHEN data_anterior = DATE(dia, '-1 day') THEN envios - envios_anteriores
        END,
        CASE
            WHEN data_anterior = DATE(dia, '-1 day') THEN peso_total - peso_anterior
        END,
        1
    FROM dias_com_anterior

    UNION ALL

    SELECT
        'turno',
        dia,
        turno,
        envios,
        peso_total,
        peso_minimo,
        peso_maximo,
        primeiro_horario,
        primeiro_id,
        ultimo_horario,
        ultimo_id,
        NULL,
        NULL,
        NULL,
        NULL,
        2
    FROM por_turno
)
SELECT
    nivel,
    dia,
    turno,
    envios,
    peso_total,
    peso_minimo,
    peso_maximo,
    primeiro_horario,
    primeiro_id,
    ultimo_horario,
    ultimo_id,
    dias_ativos,
    turnos_ativos,
    diferenca_envios,
    diferenca_peso
FROM linhas
ORDER BY
    dia,
    ordem,
    turno;
