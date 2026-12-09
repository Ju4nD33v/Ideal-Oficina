"""Site de demonstração (MODO_DEMO) visto pelo navegador: entrada sem cadastro nos três perfis."""
import os
import subprocess
import sys
import time

import httpx
import mysql.connector
import pytest
from playwright.sync_api import Page, expect

from conftest import DB, RAIZ, _porta_livre

BANCO = DB["database"] + "_demo"


@pytest.fixture(scope="module")
def site_demo():
    params = {k: v for k, v in DB.items() if k != "database"}
    try:
        cnx = mysql.connector.connect(**params)
    except mysql.connector.Error as exc:  # pragma: no cover
        pytest.skip(f"Banco de testes indisponível: {exc}")
    cur = cnx.cursor()
    cur.execute(f"DROP DATABASE IF EXISTS `{BANCO}`")
    cur.execute(f"CREATE DATABASE `{BANCO}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    cnx.close()
    porta = _porta_livre()
    url = f"http://127.0.0.1:{porta}"
    env = {**os.environ, "DB_HOST": DB["host"], "DB_PORT": str(DB["port"]), "DB_USER": DB["user"],
           "DB_PASSWORD": DB["password"], "DB_DATABASE": BANCO, "SECRET_KEY": "chave-da-demonstracao-e2e",
           "SITE_URL": url, "MODO_DEMO": "1"}
    log = open(RAIZ / "tests" / "e2e" / "servidor-demo.log", "w")
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", str(porta)],
                            cwd=RAIZ, env=env, stdout=log, stderr=subprocess.STDOUT)
    for _ in range(100):
        try:
            if httpx.get(f"{url}/api/saude", timeout=1).status_code == 200:
                break
        except httpx.HTTPError:
            pass
        time.sleep(0.2)
    yield url
    proc.terminate()
    proc.wait(timeout=10)
    log.close()


def abrir(page: Page, url: str):
    page.goto(f"{url}/#/login")
    expect(page.get_by_role("heading", name="Experimente o sistema")).to_be_visible()


def test_tela_inicial_mostra_os_tres_perfis_e_nenhum_formulario_de_senha(page: Page, site_demo):
    abrir(page, site_demo)
    for nome in ("administrador", "mecânico", "cliente"):
        expect(page.get_by_role("button", name=f"Entrar como {nome}")).to_be_visible()
    expect(page.get_by_label("Senha")).to_have_count(0)
    expect(page.get_by_text("termina sozinho em 2 horas")).to_be_visible()


def test_visitante_entra_como_administrador_e_ve_o_aviso(page: Page, site_demo):
    abrir(page, site_demo)
    page.get_by_role("button", name="Entrar como administrador").click()
    expect(page).to_have_url(f"{site_demo}/#/painel")
    expect(page.get_by_role("note")).to_contain_text("Você está na demonstração")
    page.get_by_role("link", name="Clientes").first.click()
    expect(page.get_by_text("Ricardo Almeida").first).to_be_visible()
    expect(page.get_by_text("[DEMO]")).to_have_count(0)


def test_mecanico_cai_no_patio(page: Page, site_demo):
    abrir(page, site_demo)
    page.get_by_role("button", name="Entrar como mecânico").click()
    expect(page).to_have_url(f"{site_demo}/#/patio")
    expect(page.get_by_role("note")).to_be_visible()


def test_cliente_abre_o_portal_no_celular(playwright, browser, site_demo):
    ctx = browser.new_context(**playwright.devices["iPhone 13"], locale="pt-BR")
    page = ctx.new_page()
    abrir(page, site_demo)
    page.get_by_role("button", name="Entrar como cliente").click()
    expect(page).to_have_url(f"{site_demo}/#/portal")
    expect(page.get_by_role("note")).to_contain_text("demonstração")
    ctx.close()


def test_trocar_de_perfil_volta_para_a_escolha(page: Page, site_demo):
    abrir(page, site_demo)
    page.get_by_role("button", name="Entrar como mecânico").click()
    expect(page).to_have_url(f"{site_demo}/#/patio")
    page.get_by_role("button", name="Entrar com outro perfil").click()
    expect(page.get_by_role("heading", name="Experimente o sistema")).to_be_visible()


def test_acao_bloqueada_explica_o_motivo(page: Page, site_demo):
    abrir(page, site_demo)
    page.get_by_role("button", name="Entrar como administrador").click()
    expect(page).to_have_url(f"{site_demo}/#/painel")
    page.goto(f"{site_demo}/#/configuracoes")
    expect(page.get_by_role("heading", name="Dados de demonstração")).to_have_count(0)
    page.get_by_role("button", name="Salvar dados da oficina").click()
    expect(page.get_by_text("desativada na demonstração").first).to_be_visible()


def test_links_de_senha_e_primeiro_acesso_voltam_para_a_escolha(page: Page, site_demo):
    for rota in ("esqueci-senha", "configurar", "redefinir-senha?token=abc"):
        page.goto(f"{site_demo}/#/{rota}")
        expect(page.get_by_role("heading", name="Experimente o sistema")).to_be_visible()
