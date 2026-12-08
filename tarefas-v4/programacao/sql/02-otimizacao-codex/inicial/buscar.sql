SELECT id, ocorrido_em, peso_g
FROM envios
WHERE situacao = 'entregue'
  AND lower(centro) = lower(:centro)
  AND date(ocorrido_em) BETWEEN date(:inicio) AND date(:fim)
ORDER BY ocorrido_em DESC, id DESC
LIMIT :limite;
