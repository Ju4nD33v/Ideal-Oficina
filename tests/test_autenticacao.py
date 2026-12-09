from backend.security import hash_senha, verificar_senha
from tests.conftest import ADMIN, Cliente


def test_hash_de_senha_seguro():
    h = hash_senha("Senha123")
    assert h.startswith("pbkdf2_sha256$") and "Senha123" not in h
    assert verificar_senha("Senha123", h)
    assert not verificar_senha("errada", h)


def test_configuracao_inicial_so_uma_vez(admin):
    r = Cliente().post("/api/auth/configurar", json={**ADMIN, "email": "outro@teste.com"})
    assert r.status_code == 409


def test_login_e_sessao(admin):
    c = Cliente()
    assert c.get("/api/auth/eu").status_code == 401
    r = c.post("/api/auth/login", json={"email": ADMIN["email"], "senha": "errada1"})
    assert r.status_code == 401
    assert "incorretos" in r.json()["detail"]
    usuario = c.login(ADMIN["email"], ADMIN["senha"])
    assert usuario["perfil"] == "admin"
    assert c.get("/api/auth/eu").status_code == 200
    c.post("/api/auth/logout")
    assert c.get("/api/auth/eu").status_code == 401


def test_bloqueio_apos_tentativas(banco):
    c = Cliente()
    for _ in range(5):
        c.post("/api/auth/login", json={"email": "ninguem@teste.com", "senha": "x"})
    r = c.post("/api/auth/login", json={"email": "ninguem@teste.com", "senha": "x"})
    assert r.status_code == 429


def test_protecao_csrf(admin):
    r = admin.post("/api/clientes", json={"nome": "Teste", "telefone": "16999990000"},
                   headers={"X-Requested-With": ""})
    assert r.status_code == 403


def test_permissoes_do_mecanico(admin, cenario):
    mec = Cliente()
    mec.login(cenario["mecanico_email"], "Mecanico1")
    # Matriz de acesso: o mecânico (gestão) não vê painel geral, finanças da oficina, usuários e auditoria...
    for rota in ("/api/dashboard", "/api/financeiro/resumo", "/api/usuarios",
                 "/api/relatorios/faturamento", "/api/sistema/auditoria", "/api/usuarios/permissoes"):
        assert mec.get(rota).status_code == 403, rota
    # ...mas consulta clientes, veículos, estoque e o catálogo, e abre OS (permissão padrão).
    for rota in ("/api/clientes", "/api/veiculos", "/api/pecas", "/api/catalogo", "/api/ordens/patio"):
        assert mec.get(rota).status_code == 200, rota
    assert mec.post("/api/ordens", json={"veiculo_id": cenario["veiculo_id"], "km_entrada": 1,
                                         "problema_relatado": "abc"}).status_code == 201
    assert mec.get("/api/dashboard/mecanico").status_code == 200
    # Custo de compra das peças fica oculto sem a permissão específica.
    assert all("custo" not in p for p in mec.get("/api/pecas").json()["items"])


def test_redefinicao_de_senha(admin):
    r = admin.post("/api/usuarios", json={"nome": "Usuário Reset", "email": "reset@teste.com", "perfil": "admin",
                                          "senha": "Inicial123"})
    uid = r.json()["id"]
    assert Cliente().post("/api/auth/esqueci-senha", json={"email": "reset@teste.com"}).status_code == 200
    lista = admin.get("/api/usuarios").json()
    assert any(s["usuario_id"] == uid for s in lista["solicitacoes_senha"])
    link = admin.post(f"/api/usuarios/{uid}/link-senha").json()["link"]
    token = link.split("token=")[1]
    c = Cliente()
    assert c.post("/api/auth/redefinir-senha", json={"token": token, "senha": "fraca"}).status_code == 422
    assert c.post("/api/auth/redefinir-senha", json={"token": token, "senha": "NovaSenha1"}).status_code == 200
    assert c.post("/api/auth/redefinir-senha", json={"token": token, "senha": "NovaSenha1"}).status_code == 400
    c.login("reset@teste.com", "NovaSenha1")


def test_usuario_inativo_perde_acesso(admin):
    r = admin.post("/api/usuarios", json={"nome": "Temporário", "email": "temp@teste.com", "perfil": "admin",
                                          "senha": "Temp12345"})
    uid = r.json()["id"]
    c = Cliente()
    c.login("temp@teste.com", "Temp12345")
    admin.put(f"/api/usuarios/{uid}", json={"nome": "Temporário", "email": "temp@teste.com", "perfil": "admin",
                                            "ativo": False})
    assert c.get("/api/auth/eu").status_code == 401
