CREATE TRIGGER IF NOT EXISTS trg_pedidos_transicao_status
BEFORE UPDATE OF status ON pedidos
BEGIN
    SELECT RAISE(ABORT, 'Transição de status inválida')
    WHERE NOT (
        OLD.status = NEW.status
        OR (OLD.status = 'aberto' AND NEW.status IN ('em_preparo', 'cancelado'))
        OR (OLD.status = 'em_preparo' AND NEW.status IN ('entregue', 'cancelado'))
    );
END;

CREATE TRIGGER IF NOT EXISTS trg_itens_pedido_bi_imutavel
BEFORE INSERT ON itens_pedido
BEGIN
    SELECT RAISE(ABORT, 'Pedido finalizado ou cancelado não permite inserção de itens')
    WHERE EXISTS (
        SELECT 1 FROM pedidos
        WHERE id = NEW.pedido_id AND status IN ('entregue', 'cancelado')
    );
END;

CREATE TRIGGER IF NOT EXISTS trg_itens_pedido_bu_imutavel
BEFORE UPDATE ON itens_pedido
BEGIN
    SELECT RAISE(ABORT, 'Pedido finalizado ou cancelado não permite alteração de itens')
    WHERE EXISTS (
        SELECT 1 FROM pedidos
        WHERE id IN (OLD.pedido_id, NEW.pedido_id) AND status IN ('entregue', 'cancelado')
    );
END;

CREATE TRIGGER IF NOT EXISTS trg_itens_pedido_bd_imutavel
BEFORE DELETE ON itens_pedido
BEGIN
    SELECT RAISE(ABORT, 'Pedido finalizado ou cancelado não permite remoção de itens')
    WHERE EXISTS (
        SELECT 1 FROM pedidos
        WHERE id = OLD.pedido_id AND status IN ('entregue', 'cancelado')
    );
END;

CREATE TRIGGER IF NOT EXISTS trg_itens_pedido_ai
AFTER INSERT ON itens_pedido
BEGIN
    UPDATE pedidos
       SET total_centavos = (
           SELECT COALESCE(SUM(quantidade * preco_unitario_centavos), 0)
           FROM itens_pedido WHERE pedido_id = NEW.pedido_id
       )
     WHERE id = NEW.pedido_id;
END;

CREATE TRIGGER IF NOT EXISTS trg_itens_pedido_au
AFTER UPDATE ON itens_pedido
BEGIN
    UPDATE pedidos
       SET total_centavos = (
           SELECT COALESCE(SUM(quantidade * preco_unitario_centavos), 0)
           FROM itens_pedido WHERE pedido_id = NEW.pedido_id
       )
     WHERE id = NEW.pedido_id;
    UPDATE pedidos
       SET total_centavos = (
           SELECT COALESCE(SUM(quantidade * preco_unitario_centavos), 0)
           FROM itens_pedido WHERE pedido_id = OLD.pedido_id
       )
     WHERE id = OLD.pedido_id AND OLD.pedido_id <> NEW.pedido_id;
END;

CREATE TRIGGER IF NOT EXISTS trg_itens_pedido_ad
AFTER DELETE ON itens_pedido
BEGIN
    UPDATE pedidos
       SET total_centavos = (
           SELECT COALESCE(SUM(quantidade * preco_unitario_centavos), 0)
           FROM itens_pedido WHERE pedido_id = OLD.pedido_id
       )
     WHERE id = OLD.pedido_id;
END;
