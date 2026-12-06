SELECT id, ocorrido_em, peso_g
FROM envios
WHERE situacao = 'entregue'
  AND centro COLLATE NOCASE = :centro
  AND ocorrido_em >= (:inicio || 'T00:00:00')
  AND ocorrido_em <= (:fim || 'T23:59:59')
ORDER BY ocorrido_em DESC, id DESC
LIMIT :limite;
