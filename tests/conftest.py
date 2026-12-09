"""Configuração dos testes automatizados.

Os testes usam um banco MySQL/MariaDB separado (padrão: ``ideal_oficina_teste``),
recriado do zero a cada execução. Configure com as variáveis TEST_DB_HOST,
TEST_DB_PORT, TEST_DB_USER, TEST_DB_PASSWORD e TEST_DB_DATABASE.
"""
import os
import uuid

import mysql.connector
import pytest
from fastapi.testclient import TestClient

from backend import db, main, schema

TEST_DB = {
    "host": os.getenv("TEST_DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("TEST_DB_PORT", "3306")),
    "user": os.getenv("TEST_DB_USER", "oficina"),
    "password": os.getenv("TEST_DB_PASSWORD", "oficina123"),
    "database": os.getenv("TEST_DB_DATABASE", "ideal_oficina_teste"),
}

ADMIN = {"nome": "Administrador Teste", "email": "admin@teste.com", "senha": "Admin1234"}


def recriar_banco():
    params = {k: v for k, v in TEST_DB.items() if k != "database"}
    try:
        cnx = mysql.connector.connect(**params)
    except mysql.connector.Error as exc:  # pragma: no cover
        pytest.skip(f"Banco de testes indisponível: {exc}")
    cur = cnx.cursor()
    cur.execute(f"DROP DATABASE IF EXISTS `{TEST_DB['database']}`")
    cur.execute(f"CREATE DATABASE `{TEST_DB['database']}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    cnx.close()
    db.configure(**TEST_DB)
    main._inicializado = False
    schema._secret_cache = None


class Cliente(TestClient):
    def __init__(self):
        super().__init__(main.app, headers={"X-Requested-With": "IdealOficina"})

    def login(self, email, senha):
        r = self.post("/api/auth/login", json={"email": email, "senha": senha})
        assert r.status_code == 200, r.text
        return r.json()["usuario"]


@pytest.fixture(scope="session")
def banco():
    recriar_banco()
    yield


@pytest.fixture(scope="session")
def admin(banco):
    c = Cliente()
    r = c.post("/api/auth/configurar", json=ADMIN)
    assert r.status_code == 200, r.text
    return c


def unico(prefixo=""):
    return prefixo + uuid.uuid4().hex[:6].upper()


def placa():
    letras = "".join(chr(65 + int(c, 16) % 26) for c in uuid.uuid4().hex[:3])
    return f"{letras}{uuid.uuid4().int % 10}A{uuid.uuid4().int % 90 + 10}"


@pytest.fixture
def cenario(admin):
    """Cria cliente, veículo, mecânico (com acesso) e uma peça com estoque 10."""
    r = admin.post("/api/clientes", json={"nome": "Cliente " + unico(), "telefone": "(16) 99999-0000"})
    cid = r.json()["id"]
    p = placa()
    r = admin.post("/api/veiculos", json={"cliente_id": cid, "placa": p, "marca": "Fiat", "modelo": "Uno",
                                          "quilometragem": 1000})
    assert r.status_code == 201, r.text
    vid = r.json()["id"]
    email = f"mec{unico().lower()}@teste.com"
    r = admin.post("/api/mecanicos", json={"nome": "Mecânico " + unico(), "email": email, "especialidade": "Freios",
                                           "valor_hora": 100, "criar_acesso": True, "senha": "Mecanico1"})
    assert r.status_code == 201, r.text
    mid = r.json()["id"]
    r = admin.post("/api/pecas", json={"sku": unico("SKU"), "nome": "Pastilha", "custo": 50, "preco_venda": 100,
                                       "estoque_minimo": 2, "quantidade_inicial": 10})
    assert r.status_code == 201, r.text
    return {"cliente_id": cid, "veiculo_id": vid, "placa": p, "mecanico_id": mid, "mecanico_email": email,
            "peca_id": r.json()["id"]}


def nova_os(admin, cenario, **extra):
    r = admin.post("/api/ordens", json={"veiculo_id": cenario["veiculo_id"], "km_entrada": 1500,
                                        "problema_relatado": "Barulho ao frear", **extra})
    assert r.status_code == 201, r.text
    return r.json()["id"]
