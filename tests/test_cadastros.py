from tests.conftest import nova_os, placa, unico


def test_cliente_crud_e_busca(admin):
    nome = "Fulano " + unico()
    r = admin.post("/api/clientes", json={"nome": nome, "telefone": "(16) 98888-7777", "email": "fulano@teste.com"})
    assert r.status_code == 201
    cid = r.json()["id"]
    assert admin.get("/api/clientes", params={"q": nome}).json()["total"] == 1
    assert admin.get("/api/clientes", params={"q": "98888-7777"}).json()["total"] >= 1
    r = admin.put(f"/api/clientes/{cid}", json={"nome": nome + " Silva", "telefone": "16988887777"})
    assert r.status_code == 200
    assert admin.get(f"/api/clientes/{cid}").json()["cliente"]["nome"].endswith("Silva")


def test_validacoes_cliente(admin):
    r = admin.post("/api/clientes", json={"nome": "A", "telefone": "1"})
    assert r.status_code == 422
    assert "Nome" in r.json()["detail"]
    r = admin.post("/api/clientes", json={"nome": "Beltrano", "telefone": "16999990000", "email": "invalido"})
    assert r.status_code == 422


def test_veiculo_placa_unica_e_formato(admin, cenario):
    r = admin.post("/api/veiculos", json={"cliente_id": cenario["cliente_id"], "placa": cenario["placa"],
                                          "marca": "VW", "modelo": "Gol"})
    assert r.status_code == 409
    r = admin.post("/api/veiculos", json={"cliente_id": cenario["cliente_id"], "placa": "12-ABC",
                                          "marca": "VW", "modelo": "Gol"})
    assert r.status_code == 422
    p = placa()
    r = admin.post("/api/veiculos", json={"cliente_id": cenario["cliente_id"], "placa": p[:3] + "-" + p[3:],
                                          "marca": "VW", "modelo": "Gol"})
    assert r.status_code == 201
    assert admin.get("/api/veiculos", params={"q": p}).json()["items"][0]["placa"] == p


def test_um_cliente_varios_veiculos(admin, cenario):
    admin.post("/api/veiculos", json={"cliente_id": cenario["cliente_id"], "placa": placa(), "marca": "VW",
                                      "modelo": "Fox"})
    dados = admin.get(f"/api/clientes/{cenario['cliente_id']}").json()
    assert len(dados["veiculos"]) == 2


def test_exclusao_preserva_historico(admin, cenario):
    nova_os(admin, cenario)
    r = admin.delete(f"/api/clientes/{cenario['cliente_id']}")
    assert r.status_code == 409
    assert admin.post(f"/api/clientes/{cenario['cliente_id']}/situacao", params={"ativo": False}).status_code == 200
    r = admin.post(f"/api/clientes/{cenario['cliente_id']}/anonimizar")
    assert r.status_code == 200
    dados = admin.get(f"/api/clientes/{cenario['cliente_id']}").json()
    assert dados["cliente"]["anonimizado"] == 1 and len(dados["ordens"]) == 1


def test_cliente_sem_historico_pode_ser_excluido(admin):
    cid = admin.post("/api/clientes", json={"nome": "Excluir " + unico(), "telefone": "16999990000"}).json()["id"]
    assert admin.delete(f"/api/clientes/{cid}").status_code == 200
    assert admin.get(f"/api/clientes/{cid}").status_code == 404


def test_mecanico_detalhe_e_email_unico(admin, cenario):
    r = admin.post("/api/mecanicos", json={"nome": "Outro Mec", "email": cenario["mecanico_email"],
                                           "especialidade": "Motor", "criar_acesso": True, "senha": "Mecanico1"})
    assert r.status_code == 409
    d = admin.get(f"/api/mecanicos/{cenario['mecanico_id']}").json()
    assert d["mecanico"]["usuario_id"]
