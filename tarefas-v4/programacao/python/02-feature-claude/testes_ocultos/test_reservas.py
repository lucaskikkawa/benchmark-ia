import pytest

from biblioteca import Biblioteca, LivroDesconhecido, LivroIndisponivel

ISBN = "978-85"


def com_um_emprestado():
    b = Biblioteca()
    b.adicionar_exemplares(ISBN, 1)
    b.emprestar(ISBN, "ana")
    return b


def test_comportamento_antigo_preservado():
    b = Biblioteca()
    b.adicionar_exemplares("x", 2)
    b.emprestar("x", "ana")
    with pytest.raises(ValueError):
        b.emprestar("x", "ana")
    b.emprestar("x", "bia")
    with pytest.raises(LivroIndisponivel):
        b.emprestar("x", "caio")
    b.devolver("x", "ana")
    assert b.disponiveis("x") == 1
    assert b.emprestimos_de("bia") == ["x"]
    with pytest.raises(ValueError):
        b.devolver("x", "ana")
    with pytest.raises(LivroDesconhecido):
        b.disponiveis("nada")


def test_exemplo_do_enunciado():
    b = com_um_emprestado()
    assert b.reservar(ISBN, "bia") == 1
    assert b.reservar(ISBN, "caio") == 2
    b.devolver(ISBN, "ana")
    assert b.disponiveis(ISBN) == 0
    with pytest.raises(LivroIndisponivel):
        b.emprestar(ISBN, "caio")
    with pytest.raises(LivroIndisponivel):
        b.emprestar(ISBN, "ana")
    b.emprestar(ISBN, "bia")
    assert b.fila(ISBN) == ["caio"]
    assert b.emprestimos_de("bia") == [ISBN]


def test_reservar_com_exemplar_disponivel():
    b = Biblioteca()
    b.adicionar_exemplares(ISBN, 2)
    b.emprestar(ISBN, "ana")
    with pytest.raises(ValueError):
        b.reservar(ISBN, "bia")
    assert b.fila(ISBN) == []


def test_reservar_erros():
    b = com_um_emprestado()
    b.reservar(ISBN, "bia")
    with pytest.raises(ValueError):
        b.reservar(ISBN, "bia")
    with pytest.raises(ValueError):
        b.reservar(ISBN, "ana")
    with pytest.raises(LivroDesconhecido):
        b.reservar("nada", "bia")
    with pytest.raises(LivroDesconhecido):
        b.fila("nada")
    with pytest.raises(LivroDesconhecido):
        b.cancelar_reserva("nada", "bia")
    assert b.fila(ISBN) == ["bia"]


def test_fila_retorna_copia():
    b = com_um_emprestado()
    b.reservar(ISBN, "bia")
    b.fila(ISBN).append("intruso")
    assert b.fila(ISBN) == ["bia"]


def test_cancelar_sem_separado():
    b = com_um_emprestado()
    b.reservar(ISBN, "bia")
    b.reservar(ISBN, "caio")
    b.cancelar_reserva(ISBN, "bia")
    assert b.fila(ISBN) == ["caio"]
    assert b.reservar(ISBN, "bia") == 2
    with pytest.raises(ValueError):
        b.cancelar_reserva(ISBN, "davi")


def test_cancelar_com_separado_passa_para_o_proximo():
    b = com_um_emprestado()
    b.reservar(ISBN, "bia")
    b.reservar(ISBN, "caio")
    b.devolver(ISBN, "ana")
    b.cancelar_reserva(ISBN, "bia")
    with pytest.raises(LivroIndisponivel):
        b.emprestar(ISBN, "bia")
    b.emprestar(ISBN, "caio")
    assert b.fila(ISBN) == []


def test_cancelar_ultimo_com_separado_libera_exemplar():
    b = com_um_emprestado()
    b.reservar(ISBN, "bia")
    b.devolver(ISBN, "ana")
    assert b.disponiveis(ISBN) == 0
    b.cancelar_reserva(ISBN, "bia")
    assert b.disponiveis(ISBN) == 1
    b.emprestar(ISBN, "davi")


def test_varios_exemplares_separados_em_ordem():
    b = Biblioteca()
    b.adicionar_exemplares(ISBN, 3)
    for u in ("u1", "u2", "u3"):
        b.emprestar(ISBN, u)
    for u in ("r1", "r2", "r3"):
        b.reservar(ISBN, u)
    b.devolver(ISBN, "u2")
    b.devolver(ISBN, "u1")
    assert b.disponiveis(ISBN) == 0
    with pytest.raises(LivroIndisponivel):
        b.emprestar(ISBN, "r3")
    b.emprestar(ISBN, "r2")
    b.emprestar(ISBN, "r1")
    assert b.fila(ISBN) == ["r3"]
    b.devolver(ISBN, "u3")
    b.emprestar(ISBN, "r3")
    assert b.fila(ISBN) == []
    assert b.disponiveis(ISBN) == 0


def test_novos_exemplares_vao_para_a_fila():
    b = com_um_emprestado()
    b.reservar(ISBN, "bia")
    b.reservar(ISBN, "caio")
    b.adicionar_exemplares(ISBN, 3)
    assert b.disponiveis(ISBN) == 1
    b.emprestar(ISBN, "davi")
    b.emprestar(ISBN, "caio")
    b.emprestar(ISBN, "bia")
    assert b.fila(ISBN) == []
    assert b.disponiveis(ISBN) == 0


def test_isbns_independentes():
    b = com_um_emprestado()
    b.adicionar_exemplares("outro", 1)
    b.reservar(ISBN, "bia")
    assert b.fila("outro") == []
    b.emprestar("outro", "caio")
    b.devolver("outro", "caio")
    assert b.disponiveis("outro") == 1
    assert b.disponiveis(ISBN) == 0


def test_reservar_enquanto_ha_exemplar_separado():
    b = com_um_emprestado()
    assert b.reservar(ISBN, "bia") == 1
    b.devolver(ISBN, "ana")
    assert b.disponiveis(ISBN) == 0
    assert b.fila(ISBN) == ["bia"]
    with pytest.raises(ValueError):
        b.reservar(ISBN, "bia")
    assert b.reservar(ISBN, "caio") == 2
    b.adicionar_exemplares(ISBN, 1)
    assert b.disponiveis(ISBN) == 0
    b.emprestar(ISBN, "caio")
    assert b.fila(ISBN) == ["bia"]
    b.emprestar(ISBN, "bia")
    assert b.fila(ISBN) == []
