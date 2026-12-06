from carteira import resumir


def csv(*linhas):
    return 'id,data,categoria,tipo,centavos\n' + '\n'.join(linhas)


def grupo(categoria, credito=0, debito=0, mes='2024-02'):
    return dict(mes=mes, categoria=categoria, credito=credito, debito=debito, saldo=credito-debito)


def test_agregacao_e_saldo():
    assert resumir(csv('1,2024-02-01,A,credito,50', '2,2024-02-20,A,debito,70',
                       '3,2024-02-25,A,debito,2')) == [grupo('A', 50, 72)]


def test_ordem_e_caixa():
    assert resumir(csv('1,2024-03-02,A,debito,2', '2,2024-02-01,a,credito,3',
                       '3,2024-02-01,A,credito,4')) == [grupo('A', 4), grupo('a', 3), grupo('A', debito=2, mes='2024-03')]


def test_csv_com_virgula_e_aspas():
    assert resumir(csv('1,2024-02-29,"Feira, banca ""Sul""",debito,10')) == [grupo('Feira, banca "Sul"', debito=10)]


def test_primeiro_id_valido_global():
    assert resumir(csv(' 1 ,2024-02-30,A,credito,5', '1,2024-02-28,B,debito,17',
                       ' 1,2024-03-01,C,credito,1')) == [grupo('B', debito=17)]


def test_dia_calendario_e_formato():
    assert resumir(csv('1,2023-02-29,A,credito,1', '2,20240228,A,credito,2',
                       '3,2024-2-28,A,credito,3', '4,2024-02-29,A,credito,4')) == [grupo('A', 4)]


def test_trim_nos_campos():
    assert resumir(csv(' x , 2024-02-01 , Feira , credito , 001 ')) == [grupo('Feira', 1)]


def test_centavos_invalidos():
    assert resumir(csv('1,2024-02-01,A,debito,0', '2,2024-02-01,A,debito,-2',
                       '3,2024-02-01,A,debito,+2', '4,2024-02-01,A,debito,1.0',
                       '5,2024-02-01,A,debito,１２')) == []


def test_identificacao_e_tipo_invalidos():
    assert resumir(csv(',2024-02-01,A,debito,10', '2,2024-02-01, ,debito,10',
                       '3,2024-02-01,A,DEBITO,10')) == []


def test_linhas_de_outra_largura():
    assert resumir(csv('1,2024-02-01,A,debito', '1,2024-02-01,A,credito,12,extra',
                       '1,2024-02-01,A,credito,15')) == [grupo('A', 15)]


def test_so_cabecalho():
    assert resumir(csv()) == []
