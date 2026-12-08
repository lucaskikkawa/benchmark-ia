SELECT
    id,
    ocorrido_em,
    peso_g
FROM envios
WHERE situacao = :situacao
  AND centro COLLATE NOCASE = :centro
  AND ocorrido_em >= :hora_inicio
  AND ocorrido_em <= :hora_fim
  AND (
      :cursor_hora IS NULL
      OR (:cursor_sentido = 'anteriores' AND (ocorrido_em, id) < (:cursor_hora, :cursor_id))
      OR (:cursor_sentido = 'posteriores' AND (ocorrido_em, id) > (:cursor_hora, :cursor_id))
  )
  AND (
      :peso_minimo IS NULL
      OR peso_g >= :peso_minimo
  )
  AND (:peso_maximo IS NULL OR peso_g <= :peso_maximo)
  AND (:ate_id IS NULL OR id <= :ate_id)
ORDER BY
    ocorrido_em DESC,
    id DESC
LIMIT :limite;
