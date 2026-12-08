import mysql.connector

from backend import db, schema
from tests.conftest import TEST_DB, Cliente


def test_dados_de_demonstracao(admin):
    r = admin.post("/api/sistema/demo")
    assert r.status_code == 200, r.text
    assert admin.post("/api/sistema/demo").status_code == 409
    clientes = admin.get("/api/clientes", params={"q": "[DEMO]"}).json()
    assert clientes["total"] == 4 and all(c["demo"] for c in clientes["items"])
    assert admin.get("/api/dashboard").json()["totais"]["registros_demo"] == 11
    patio = {c["codigo"]: c for c in admin.get("/api/ordens/patio").json()["colunas"]}
    assert all(len(patio[k]["itens"]) >= 1 for k in ("entrada", "diagnostico", "aprovacao", "execucao", "pronto"))
    assert sum(i["nome"].startswith("[DEMO]") for i in admin.get("/api/catalogo").json()) == 6

    # O cliente de demonstração entra no portal e vê o orçamento esperando a decisão dele.
    cliente = Cliente()
    assert cliente.login("cliente.demo@idealoficina.com", "Demo1234")["perfil"] == "cliente"
    inicio = cliente.get("/api/portal/inicio").json()
    pendente = [o for o in inicio["ativas"] if o["precisa_decisao"]]
    assert len(pendente) == 1
    detalhe = cliente.get(f"/api/portal/ordens/{pendente[0]['id']}").json()
    assert {i["condicao"] for i in detalhe["inspecao"]} == {"urgente", "atencao", "ok"}
    assert detalhe["orcamento"]["itens"][0]["prioridade"] == "urgente"
    assert cliente.get("/api/clientes").status_code == 403

    assert admin.delete("/api/sistema/demo").status_code == 200
    assert admin.get("/api/clientes", params={"q": "[DEMO]"}).json()["total"] == 0
    assert not any(i["nome"].startswith("[DEMO]") for i in admin.get("/api/catalogo").json())
    assert Cliente().post("/api/auth/login", json={"email": "cliente.demo@idealoficina.com",
                                                  "senha": "Demo1234"}).status_code == 401


def test_importacao_dos_dados_da_versao_anterior(banco):
    """Simula o banco da primeira versão do sistema e verifica a importação, sem apagar as tabelas antigas."""
    with db.transaction() as cur:
        for ddl in [
            "CREATE TABLE cliente (id INT AUTO_INCREMENT PRIMARY KEY, nome VARCHAR(45), telefone VARCHAR(45), `endereço` VARCHAR(45))",
            "CREATE TABLE veiculo_cliente (id INT AUTO_INCREMENT PRIMARY KEY, modelo VARCHAR(45), cor VARCHAR(45), ano VARCHAR(45), "
            "problema_apresentado VARCHAR(150), dono_veiculo INT, placa_veiculo VARCHAR(45))",
            "CREATE TABLE equipe_mecanico (id INT AUTO_INCREMENT PRIMARY KEY, nome VARCHAR(45), `endereço` VARCHAR(45), "
            "especialidade VARCHAR(45), codigo_mecanico INT)",
            "CREATE TABLE `tabela_peças` (id INT AUTO_INCREMENT PRIMARY KEY, `valor_peça` FLOAT, tempo_garantia VARCHAR(45), "
            "`nome_peça` VARCHAR(45), `descriçao` VARCHAR(45))",
            "CREATE TABLE mao_de_obra (id INT AUTO_INCREMENT PRIMARY KEY, valor INT, `descriçao` VARCHAR(45))",
            "CREATE TABLE `ordem_de_serviço` (id INT AUTO_INCREMENT PRIMARY KEY, data_emissao DATE, valor INT, status VARCHAR(45), "
            "data_conclusao VARCHAR(45), ordem_veiculo INT, ordem_mecanico INT)",
            "CREATE TABLE `serviços` (id INT AUTO_INCREMENT PRIMARY KEY, `serviços_solicitados` VARCHAR(45), `mao_de_obra_do_serviço` INT)",
            "CREATE TABLE `serviços_os` (`id_serviços` INT, id_ordem INT)",
            "CREATE TABLE `peças_na_os` (`id_peças` INT, id_ordem INT)",
        ]:
            cur.execute(ddl)
        cur.execute("INSERT INTO cliente VALUES (900, 'Cliente Antigo', '16999998888', 'Rua Velha, 1')")
        cur.execute("INSERT INTO veiculo_cliente VALUES (900, 'Corsa', 'Azul', '2005', 'Motor falhando', 900, 'old-1a11')")
        cur.execute("INSERT INTO equipe_mecanico VALUES (900, 'Mecânico Antigo', 'Rua', 'Motor', 123456)")
        cur.execute("INSERT INTO `tabela_peças` VALUES (900, 120.5, '6 meses', 'Bobina', 'Bobina de ignição')")
        cur.execute("INSERT INTO mao_de_obra VALUES (900, 80, 'Troca de bobina')")
        cur.execute("INSERT INTO `serviços` VALUES (900, 'Troca de bobina', 900)")
        cur.execute("INSERT INTO `ordem_de_serviço` VALUES (900, '2024-05-10', 200, 'Concluída', '2024-05-12', 900, 900)")
        cur.execute("INSERT INTO `serviços_os` VALUES (900, 900)")
        cur.execute("INSERT INTO `peças_na_os` VALUES (900, 900)")
        cur.execute("DELETE FROM schema_migrations")
    schema.inicializar()
    os_ = db.fetch_one("SELECT * FROM ordens_servico WHERE legacy_id = 900")
    assert os_["status"] == "concluido"
    assert float(os_["valor_total"]) == 200.5  # 80 de mão de obra + 120,50 da peça
    assert db.fetch_one("SELECT placa FROM veiculos WHERE legacy_id = 900")["placa"] == "OLD1A11"
    # tabelas antigas preservadas
    assert db.scalar("SELECT COUNT(*) FROM cliente") == 1
    # importação não é repetida
    schema.inicializar()
    db.execute("DELETE FROM schema_migrations WHERE nome = 'estrutura_v1'")
    schema.inicializar()
    assert db.scalar("SELECT COUNT(*) FROM ordens_servico WHERE legacy_id = 900") == 1
