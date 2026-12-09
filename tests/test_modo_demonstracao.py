"""Site de demonstração (MODO_DEMO): entrada de visitantes, expiração, bloqueios e restauração.

Usa um banco próprio (``<banco de testes>_demo``), criado vazio, e devolve a configuração
original ao terminar para não interferir nos outros testes.
"""
import time

import mysql.connector
import pytest

from backend import config, db, main, schema, security
from backend.services import demonstracao
from tests.conftest import TEST_DB, Cliente

BANCO_DEMO = TEST_DB["database"] + "_demo"


def _recriar(nome):
    params = {k: v for k, v in TEST_DB.items() if k != "database"}
    try:
        cnx = mysql.connector.connect(**params)
    except mysql.connector.Error as exc:  # pragma: no cover
        pytest.skip(f"Banco de testes indisponível: {exc}")
    cur = cnx.cursor()
    cur.execute(f"DROP DATABASE IF EXISTS `{nome}`")
    cur.execute(f"CREATE DATABASE `{nome}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    cnx.close()


def _usar_banco(nome, modo_demo):
    db.configure(**{**TEST_DB, "database": nome})
    config.MODO_DEMO = modo_demo
    main._inicializado = False
    schema._secret_cache = None
    demonstracao._ultima_verificacao = 0.0


@pytest.fixture(scope="module")
def site_demo():
    _recriar(BANCO_DEMO)
    _usar_banco(BANCO_DEMO, True)
    yield
    _usar_banco(TEST_DB["database"], False)


def entrar(perfil):
    db.execute("DELETE FROM tentativas_acesso")  # o limite por IP tem teste próprio
    c = Cliente()
    r = c.post("/api/demo/entrar", json={"perfil": perfil})
    assert r.status_code == 200, r.text
    return c, r.json()["usuario"]


# ------------------------------------------------------------------ positivos
def test_estado_informa_modo_demo_sem_tela_de_primeiro_acesso(site_demo):
    r = Cliente().get("/api/auth/estado").json()
    assert r["modo_demo"] is True
    assert r["precisa_configurar"] is False
    assert r["demo_sessao_horas"] == config.DEMO_SESSAO_HORAS


def test_banco_vazio_recebe_dados_ficticios_sem_selo_demo(site_demo):
    c, _ = entrar("admin")
    clientes = c.get("/api/clientes").json()["items"]
    assert len(clientes) >= 4
    assert all("[DEMO]" not in x["nome"] for x in clientes)
    assert all(not x["demo"] for x in clientes)
    assert db.scalar("SELECT valor FROM configuracoes WHERE chave = 'banco_demonstracao'") == "1"


def test_visitante_entra_como_administrador_temporario(site_demo):
    c, u = entrar("admin")
    assert u["perfil"] == "admin"
    assert u["nome"].startswith("Visitante ")
    assert c.get("/api/dashboard").status_code == 200
    assert c.get("/api/ordens").status_code == 200


def test_cada_visitante_admin_e_uma_conta_nova(site_demo):
    _, u1 = entrar("admin")
    _, u2 = entrar("admin")
    assert u1["id"] != u2["id"]


@pytest.mark.parametrize("perfil,inicio", [("mecanico", "/api/dashboard/mecanico"), ("cliente", "/api/portal/inicio")],
                         ids=["mecanico", "cliente"])
def test_visitante_entra_como_mecanico_e_cliente(site_demo, perfil, inicio):
    c, u = entrar(perfil)
    assert u["perfil"] == perfil
    assert u["cliente_id" if perfil == "cliente" else "mecanico_id"]
    assert c.get(inicio).status_code == 200


def test_visitante_pode_usar_o_sistema(site_demo):
    """Na demonstração o visitante cria cliente e veículo normalmente."""
    c, _ = entrar("admin")
    r = c.post("/api/clientes", json={"nome": "Cliente do Visitante", "telefone": "(16) 99999-1111"})
    assert r.status_code == 201, r.text


def test_sessao_do_visitante_expira_no_prazo(site_demo):
    _, u = entrar("admin")
    token = security.criar_token(u["id"], 1, config.DEMO_SESSAO_HORAS)
    exp = security.ler_token(token)["exp"]
    assert abs(exp - (time.time() + config.DEMO_SESSAO_HORAS * 3600)) < 5


def test_cookie_da_demonstracao_tem_validade_curta(site_demo):
    c = Cliente()
    r = c.post("/api/demo/entrar", json={"perfil": "mecanico"})
    cookie = r.headers["set-cookie"]
    assert f"Max-Age={config.DEMO_SESSAO_HORAS * 3600}" in cookie
    assert "HttpOnly" in cookie


def test_auditoria_nao_guarda_ip_dos_visitantes(site_demo):
    entrar("admin")
    assert db.scalar("SELECT COUNT(*) FROM auditoria WHERE ip IS NOT NULL") == 0


# ------------------------------------------------------------------ negativos
@pytest.mark.parametrize("metodo,rota,corpo", [
    ("post", "/api/auth/login", {"email": "carlos.demo@idealoficina.com", "senha": "Demo1234"}),
    ("post", "/api/auth/configurar", {"nome": "Invasor", "email": "x@x.com", "senha": "Senha1234"}),
    ("post", "/api/auth/esqueci-senha", {"email": "carlos.demo@idealoficina.com"}),
    ("post", "/api/auth/redefinir-senha", {"token": "x" * 30, "senha": "Senha1234"}),
    ("post", "/api/auth/trocar-senha", {"senha_atual": "x", "nova_senha": "Senha1234"}),
    ("post", "/api/usuarios/convite", {"nome": "Novo", "email": "novo@x.com", "perfil": "admin"}),
    ("post", "/api/usuarios", {"nome": "Novo", "email": "novo@x.com", "perfil": "admin", "senha": "Senha1234"}),
    ("put", "/api/usuarios/1", {"nome": "X", "email": "x@x.com", "perfil": "admin", "ativo": False}),
    ("post", "/api/usuarios/1/link-senha", None),
    ("put", "/api/usuarios/permissoes", {"permissoes": {}}),
    ("post", "/api/clientes/1/acesso", {"email": "x@x.com"}),
    ("delete", "/api/clientes/1/acesso", None),
    ("put", "/api/sistema/configuracoes", {"oficina_nome": "Hackeada"}),
    ("post", "/api/sistema/demo", None),
    ("delete", "/api/sistema/demo", None),
], ids=lambda v: v if isinstance(v, str) and v.startswith("/") else None)
def test_acoes_de_acesso_e_configuracao_ficam_bloqueadas(site_demo, metodo, rota, corpo):
    c, _ = entrar("admin")
    kwargs = {"json": corpo} if corpo is not None else {}
    r = getattr(c, metodo)(rota, **kwargs)
    assert r.status_code == 403, r.text
    assert "demonstração" in r.json()["detail"]


def test_bloqueio_vale_tambem_com_barra_no_final(site_demo):
    c, _ = entrar("admin")
    assert c.put("/api/sistema/configuracoes/", json={}).status_code == 403


def test_perfil_invalido_e_recusado(site_demo):
    r = Cliente().post("/api/demo/entrar", json={"perfil": "dono"})
    assert r.status_code == 422


def test_mecanico_nao_ganha_acesso_criado_pelo_visitante(site_demo):
    c, _ = entrar("admin")
    r = c.post("/api/mecanicos", json={"nome": "Mecânico Visitante", "email": "mv@exemplo.com",
                                        "especialidade": "Freios", "criar_acesso": True, "senha": "Senha1234"})
    assert r.status_code == 201, r.text
    assert db.scalar("SELECT COUNT(*) FROM usuarios WHERE email = 'mv@exemplo.com'") == 0


def test_conta_do_sistema_nao_tem_login(site_demo):
    """O dono dos dados de exemplo existe, mas a senha é aleatória: nem a senha pública dos exemplos serve."""
    hash_ = db.scalar("SELECT senha_hash FROM usuarios WHERE email = %s", (demonstracao.EMAIL_SISTEMA,))
    assert hash_ and not security.verificar_senha("Demo1234", hash_)


def test_sessao_da_demonstracao_nao_vale_fora_dela(site_demo):
    token = security.criar_token(1, 1)
    config.MODO_DEMO = False
    try:
        assert security.ler_token(token) is None
    finally:
        config.MODO_DEMO = True


def test_sessao_do_site_oficial_nao_vale_na_demonstracao(site_demo):
    config.MODO_DEMO = False
    try:
        token = security.criar_token(1, 1)
    finally:
        config.MODO_DEMO = True
    assert security.ler_token(token) is None


# ------------------------------------------------------------------ borda
def test_restauracao_apaga_o_que_os_visitantes_fizeram(site_demo):
    c, _ = entrar("admin")
    c.post("/api/clientes", json={"nome": "Apagar na Restauração", "telefone": "(16) 98888-0000"})
    assert db.scalar("SELECT COUNT(*) FROM clientes WHERE nome = 'Apagar na Restauração'") == 1
    demonstracao.restaurar()
    assert db.scalar("SELECT COUNT(*) FROM clientes WHERE nome = 'Apagar na Restauração'") == 0
    assert db.scalar("SELECT COUNT(*) FROM usuarios WHERE email LIKE '%@visitante.demonstracao.local'") == 0
    assert db.scalar("SELECT COUNT(*) FROM clientes") == 4
    # Depois da restauração, os visitantes entram de novo normalmente.
    entrar("mecanico")
    entrar("cliente")


def test_visitante_antigo_perde_a_sessao_depois_da_restauracao(site_demo):
    c, _ = entrar("admin")
    demonstracao.restaurar()
    assert c.get("/api/ordens").status_code == 401


def test_restauracao_automatica_quando_o_prazo_vence(site_demo):
    c, _ = entrar("admin")
    c.post("/api/clientes", json={"nome": "Cliente Vencido", "telefone": "(16) 97777-0000"})
    db.execute("UPDATE configuracoes SET valor = '2000-01-01 00:00:00' WHERE chave = 'demo_restaurado_em'")
    demonstracao._ultima_verificacao = 0.0
    Cliente().get("/api/auth/estado")
    assert db.scalar("SELECT COUNT(*) FROM clientes WHERE nome = 'Cliente Vencido'") == 0


def test_so_uma_instancia_assume_a_restauracao(site_demo):
    db.execute("UPDATE configuracoes SET valor = '2000-01-01 00:00:00' WHERE chave = 'demo_restaurado_em'")
    assert demonstracao._assumir_restauracao() is True
    assert demonstracao._assumir_restauracao() is False


def test_restauracao_que_falha_e_tentada_de_novo_no_proximo_acesso(site_demo, monkeypatch):
    db.execute("UPDATE configuracoes SET valor = '2000-01-01 00:00:00' WHERE chave = 'demo_restaurado_em'")
    demonstracao._ultima_verificacao = 0.0

    def falha():
        raise RuntimeError("falha simulada")

    monkeypatch.setattr(demonstracao, "restaurar", falha)
    with pytest.raises(RuntimeError):
        demonstracao.preparar()
    assert db.scalar("SELECT valor FROM configuracoes WHERE chave = 'demo_restaurado_em'") == "2000-01-01 00:00:00"
    monkeypatch.undo()
    demonstracao.preparar()
    assert db.scalar("SELECT valor FROM configuracoes WHERE chave = 'demo_restaurado_em'") > "2001"


def test_erro_de_banco_mostra_so_o_codigo(site_demo, monkeypatch):
    def sem_banco():
        raise mysql.connector.Error(msg="Access denied for user 'x'@'host'", errno=1045)

    monkeypatch.setattr(main, "garantir_estrutura", sem_banco)
    r = Cliente().get("/api/auth/estado")
    assert r.status_code == 503
    assert "(código 1045)" in r.json()["detail"]
    assert "Access denied" not in r.text


def test_limite_de_entradas_por_ip(site_demo):
    db.execute("DELETE FROM tentativas_acesso")
    c = Cliente()
    codigos = [c.post("/api/demo/entrar", json={"perfil": "cliente"}).status_code for _ in range(21)]
    assert codigos[:20] == [200] * 20
    assert codigos[20] == 429
    db.execute("DELETE FROM tentativas_acesso")


def test_rota_de_entrada_nao_existe_no_site_oficial(site_demo):
    config.MODO_DEMO = False
    try:
        assert Cliente().post("/api/demo/entrar", json={"perfil": "admin"}).status_code == 404
    finally:
        config.MODO_DEMO = True


# ------------------------------------------------- proteção do banco do site oficial
def test_modo_demo_ligado_por_engano_nao_apaga_banco_com_dados():
    nome = TEST_DB["database"] + "_real"
    _recriar(nome)
    _usar_banco(nome, False)
    try:
        c = Cliente()
        assert c.post("/api/auth/configurar", json={"nome": "Dono", "email": "dono@oficina.com",
                                                     "senha": "Dono12345"}).status_code == 200
        c.post("/api/clientes", json={"nome": "Cliente Real", "telefone": "(16) 96666-0000"})
        _usar_banco(nome, True)
        r = Cliente().get("/api/auth/estado")
        assert r.status_code == 503
        assert "não foi criado para a demonstração" in r.json()["detail"]
        with pytest.raises(demonstracao.BancoNaoEDemonstracao):
            demonstracao.restaurar()
        assert db.scalar("SELECT COUNT(*) FROM clientes WHERE nome = 'Cliente Real'") == 1
        assert db.scalar("SELECT COUNT(*) FROM usuarios WHERE email = 'dono@oficina.com'") == 1
    finally:
        _usar_banco(TEST_DB["database"], False)
