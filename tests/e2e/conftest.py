"""Infraestrutura dos testes de interface (E2E) com Playwright + PyTest.

O site é iniciado de verdade (uvicorn em um subprocesso) apontando para um banco
exclusivo (padrão ``ideal_oficina_e2e``), recriado do zero a cada execução. Os testes
abrem o Chromium e usam o sistema como uma pessoa usaria: clicando, digitando e
conferindo o que aparece na tela.

Os dados de apoio de cada teste (clientes, veículos, peças...) são criados pela própria
API interna do site, para que cada teste comece rápido e de forma independente; a ação
que está sendo testada é sempre feita pela interface.
"""
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import mysql.connector
import pytest
from playwright.sync_api import Page, expect

from apoio_e2e import ADMIN, SENHA_MECANICO, Api, entrar, gerar_placa, unico

RAIZ = Path(__file__).resolve().parents[2]

DB = {
    "host": os.getenv("TEST_DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("TEST_DB_PORT", "3306")),
    "user": os.getenv("TEST_DB_USER", "oficina"),
    "password": os.getenv("TEST_DB_PASSWORD", "oficina123"),
    "database": os.getenv("E2E_DB_DATABASE", "ideal_oficina_e2e"),
}

expect.set_options(timeout=8000)


# --------------------------------------------------------------------------- servidor
def _porta_livre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _recriar_banco():
    params = {k: v for k, v in DB.items() if k != "database"}
    try:
        cnx = mysql.connector.connect(**params)
    except mysql.connector.Error as exc:  # pragma: no cover
        pytest.skip(f"Banco de testes indisponível: {exc}")
    cur = cnx.cursor()
    cur.execute(f"DROP DATABASE IF EXISTS `{DB['database']}`")
    cur.execute(f"CREATE DATABASE `{DB['database']}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    cnx.close()


@pytest.fixture(scope="session")
def servidor():
    """Sobe o site em uma porta livre e devolve a URL base."""
    _recriar_banco()
    porta = _porta_livre()
    url = f"http://127.0.0.1:{porta}"
    env = {**os.environ, "DB_HOST": DB["host"], "DB_PORT": str(DB["port"]), "DB_USER": DB["user"],
           "DB_PASSWORD": DB["password"], "DB_DATABASE": DB["database"], "SECRET_KEY": "chave-dos-testes-e2e",
           "SITE_URL": url, "SMTP_HOST": ""}
    log = open(RAIZ / "tests" / "e2e" / "servidor-e2e.log", "w")
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", str(porta)],
                            cwd=RAIZ, env=env, stdout=log, stderr=subprocess.STDOUT)
    for _ in range(100):
        try:
            if httpx.get(f"{url}/api/saude", timeout=1).status_code == 200:
                break
        except httpx.HTTPError:
            pass
        if proc.poll() is not None:
            raise RuntimeError("O servidor de testes não iniciou. Veja tests/e2e/servidor-e2e.log")
        time.sleep(0.2)
    yield url
    proc.terminate()
    proc.wait(timeout=10)
    log.close()


@pytest.fixture(scope="session")
def base_url(servidor):
    """Usado pelo pytest-playwright: ``page.goto('/#/clientes')`` abre no servidor de testes."""
    return servidor


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args):
    """Permite usar um Chromium já instalado na máquina (variável PW_CHROMIUM)."""
    caminho = os.getenv("PW_CHROMIUM") or ("/opt/pw-browsers/chromium" if Path("/opt/pw-browsers/chromium").exists() else None)
    return {**browser_type_launch_args, **({"executable_path": caminho} if caminho else {})}


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {**browser_context_args, "viewport": {"width": 1366, "height": 860}, "locale": "pt-BR",
            "timezone_id": "America/Sao_Paulo", "accept_downloads": True}


@pytest.fixture(scope="session")
def api_admin(servidor):
    api = Api(servidor)
    api.post("/auth/configurar", ADMIN)
    return api


@pytest.fixture
def dados(api_admin):
    """Fábrica de dados de apoio. Ex.: ``dados.cliente()``, ``dados.os(...)``."""

    class Fabrica:
        api = api_admin

        def cliente(self, **extra):
            corpo = {"nome": "Cliente " + unico(), "telefone": "(16) 99999-0000", **extra}
            return {**corpo, **self.api.post("/clientes", corpo, 201)}

        def veiculo(self, cliente_id=None, **extra):
            cliente_id = cliente_id or self.cliente()["id"]
            corpo = {"cliente_id": cliente_id, "placa": gerar_placa(), "marca": "Fiat", "modelo": "Argo",
                     "quilometragem": 10000, **extra}
            return {**corpo, **self.api.post("/veiculos", corpo, 201)}

        def mecanico(self, especialidade="Freios", **extra):
            email = f"mec{unico().lower()}@e2e.com"
            corpo = {"nome": "Mecânico " + unico(), "email": email, "especialidade": especialidade,
                     "valor_hora": 100, "criar_acesso": True, "senha": SENHA_MECANICO, **extra}
            return {**corpo, **self.api.post("/mecanicos", corpo, 201)}

        def peca(self, quantidade=10, **extra):
            corpo = {"sku": unico("SKU"), "nome": "Pastilha " + unico(), "custo": 40, "preco_venda": 100,
                     "estoque_minimo": 2, "quantidade_inicial": quantidade, **extra}
            return {**corpo, **self.api.post("/pecas", corpo, 201)}

        def os(self, veiculo_id=None, **extra):
            veiculo_id = veiculo_id or self.veiculo()["id"]
            corpo = {"veiculo_id": veiculo_id, "km_entrada": 10500, "problema_relatado": "Barulho ao frear", **extra}
            return self.api.post("/ordens", corpo, 201)

        def os_aprovada_com_servico(self, valor=300, **extra):
            """OS com mecânico, um serviço de ``valor`` e orçamento aprovado."""
            mec = self.mecanico()
            o = self.os(mecanico_id=mec["id"], **extra)
            self.api.post(f"/ordens/{o['id']}/servicos", {"descricao": "Troca de pastilhas", "tipo": "mao_obra",
                                                          "horas": 1, "valor": valor}, 201)
            orc = self.api.post(f"/ordens/{o['id']}/orcamentos", {}, 201)
            self.api.post(f"/ordens/{o['id']}/orcamentos/{orc['id']}/decisao",
                          {"aprovado": True, "data_decisao": time.strftime("%Y-%m-%d")})
            return {**o, "mecanico": mec}

    return Fabrica()


@pytest.fixture
def erros_js(page: Page):
    """Coleta erros de JavaScript da página; o teste falha se algum ocorrer."""
    erros = []
    page.on("pageerror", lambda e: erros.append(str(e)))
    yield erros
    assert not erros, f"Erros de JavaScript na página: {erros}"


@pytest.fixture
def como_admin(page: Page, api_admin, erros_js):
    entrar(page, ADMIN["email"], ADMIN["senha"])
    page.wait_for_url("**/#/painel")
    return page


@pytest.fixture
def como_mecanico(page: Page, dados, erros_js):
    mec = dados.mecanico()
    entrar(page, mec["email"], SENHA_MECANICO)
    page.wait_for_url("**/#/meu-painel")
    page.mecanico = mec
    return page
