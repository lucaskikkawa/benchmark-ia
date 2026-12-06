from vendas import resumo_vendas

CAB = "evento;data;setor;quantidade;preco_unitario\n"


def gravar(tmp_path, texto, bom=False):
    p = tmp_path / "vendas.csv"
    p.write_bytes((b"\xef\xbb\xbf" if bom else b"") + texto.encode("utf-8"))
    return str(p)


def test_exemplo_do_enunciado(tmp_path):
    texto = CAB + ("Orquestra Jovem;2026-05-10;Plateia;3;45,50\n"
                   "Orquestra Jovem;2026-05-10;Balcão;2;1.250,00\n"
                   "Sarau;2026-05-11;Pista;10;20\n")
    assert resumo_vendas(gravar(tmp_path, texto)) == {
        "eventos": [
            {"evento": "Orquestra Jovem", "ingressos": 5, "receita": 263650, "setor_mais_vendido": "Plateia"},
            {"evento": "Sarau", "ingressos": 10, "receita": 20000, "setor_mais_vendido": "Pista"},
        ],
        "total_ingressos": 15,
        "receita_total": 283650,
        "linhas_invalidas": 0,
    }


def test_so_cabecalho(tmp_path):
    assert resumo_vendas(gravar(tmp_path, CAB)) == {
        "eventos": [], "total_ingressos": 0, "receita_total": 0, "linhas_invalidas": 0}


def test_formatos_de_preco(tmp_path):
    texto = CAB + ("A;2026-01-01;S;1;0,5\n"
                   "B;2026-01-01;S;2;12.345.678,09\n"
                   "C;2026-01-01;S;3;0,00\n"
                   "D;2026-01-01;S;1;7\n")
    r = resumo_vendas(gravar(tmp_path, texto))
    receitas = {e["evento"]: e["receita"] for e in r["eventos"]}
    assert receitas == {"A": 50, "B": 2 * 1234567809, "C": 0, "D": 700}
    assert r["linhas_invalidas"] == 0


def test_precos_invalidos(tmp_path):
    texto = CAB + "".join(f"A;2026-01-01;S;1;{p}\n" for p in ("abc", "-10,00", "10,555", "", "1,2,3", "10.5"))
    texto += "A;2026-01-01;S;1;10,00\n"
    r = resumo_vendas(gravar(tmp_path, texto))
    assert r["linhas_invalidas"] == 6
    assert r["receita_total"] == 1000


def test_quantidade_e_data_invalidas(tmp_path):
    texto = CAB + ("A;2026-01-01;S;0;10\n"
                   "A;2026-01-01;S;-2;10\n"
                   "A;2026-01-01;S;2.5;10\n"
                   "A;2026-01-01;S;dois;10\n"
                   "A;2026-02-30;S;1;10\n"
                   "A;10/01/2026;S;1;10\n"
                   "A;2026-01-01;S;4;10\n")
    r = resumo_vendas(gravar(tmp_path, texto))
    assert r["linhas_invalidas"] == 6
    assert r["total_ingressos"] == 4


def test_campos_vazios_ou_faltando(tmp_path):
    texto = CAB + ("  ;2026-01-01;S;1;10\n"
                   "A;2026-01-01;;1;10\n"
                   "A;2026-01-01;S;1\n"
                   "\n"
                   " ;  ; ; ; \n"
                   "A;2026-01-01;S;1;10\n")
    r = resumo_vendas(gravar(tmp_path, texto))
    assert r["total_ingressos"] == 1
    assert r["linhas_invalidas"] == 4


def test_colunas_em_outra_ordem_extras_bom_e_aspas(tmp_path):
    texto = ("preco_unitario;obs;setor;evento;quantidade;data\n"
             '30,00;vip;Pista;"Rock; Ao Vivo";2;2026-07-01\n'
             '  15  ;;" Camarote ";  Rock; Ao Vivo ;1;2026-07-01\n')
    r = resumo_vendas(gravar(tmp_path, texto, bom=True))
    assert r["eventos"][0] == {"evento": "Rock; Ao Vivo", "ingressos": 2, "receita": 6000,
                               "setor_mais_vendido": "Pista"}
    assert r["total_ingressos"] == 2
    assert r["linhas_invalidas"] == 1


def test_setor_mais_vendido_com_empate(tmp_path):
    texto = CAB + ("Festival;2026-03-01;Pista;3;10\n"
                   "Festival;2026-03-01;Arquibancada;2;10\n"
                   "Festival;2026-03-02;Arquibancada;1;10\n"
                   "Festival;2026-03-02;Camarote;3;10\n")
    r = resumo_vendas(gravar(tmp_path, texto))
    assert r["eventos"][0]["setor_mais_vendido"] == "Arquibancada"
    assert r["eventos"][0]["ingressos"] == 9


def test_ordenacao_por_receita_e_nome(tmp_path):
    texto = CAB + ("beta;2026-01-01;S;1;100\n"
                   "Alfa;2026-01-01;S;2;50\n"
                   "Gama;2026-01-01;S;1;300\n"
                   "alfa;2026-01-01;S;1;10\n")
    r = resumo_vendas(gravar(tmp_path, texto))
    assert [e["evento"] for e in r["eventos"]] == ["Gama", "Alfa", "beta", "alfa"]


def test_arquivo_grande(tmp_path):
    linhas = [CAB]
    esperado = 0
    for i in range(20000):
        qtd = i % 7 + 1
        linhas.append(f"Evento {i % 50};2026-04-{i % 28 + 1:02d};Setor {i % 3};{qtd};{i % 100},{i % 10}0\n")
        esperado += qtd * ((i % 100) * 100 + (i % 10) * 10)
    r = resumo_vendas(gravar(tmp_path, "".join(linhas)))
    assert r["receita_total"] == esperado
    assert len(r["eventos"]) == 50
    assert sum(e["receita"] for e in r["eventos"]) == esperado


def test_datas_bissexto_e_formato_sem_hifen(tmp_path):
    texto = CAB + ("A;2024-02-29;S;1;10,00\n"
                   "A;2026-02-29;S;1;10,00\n"
                   "A;20260105;S;1;10,00\n"
                   "A;2026-1-5;S;1;10,00\n")
    r = resumo_vendas(gravar(tmp_path, texto))
    assert r["total_ingressos"] == 1
    assert r["receita_total"] == 1000
    assert r["linhas_invalidas"] == 3
