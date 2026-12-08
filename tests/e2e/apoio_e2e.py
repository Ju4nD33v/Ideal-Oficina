"""Funções auxiliares compartilhadas pelos testes de interface (E2E)."""
import uuid

import httpx
from playwright.sync_api import Page

ADMIN = {"nome": "Ana Administradora", "email": "admin@e2e.com", "senha": "Admin1234"}
SENHA_MECANICO = "Mecanico1"


# --------------------------------------------------------------------------- API de apoio
class Api:
    """Cliente HTTP para preparar dados de teste (equivalente a um usuário logado)."""

    def __init__(self, url):
        self.http = httpx.Client(base_url=url + "/api", headers={"X-Requested-With": "IdealOficina"}, timeout=20)

    def _r(self, metodo, caminho, esperado=None, **kw):
        r = self.http.request(metodo, caminho, **kw)
        if esperado is not None:
            assert r.status_code == esperado, f"{metodo} {caminho} -> {r.status_code}: {r.text}"
        return r

    def get(self, c, **kw):
        return self._r("GET", c, 200, **kw).json()

    def post(self, c, json=None, esperado=200):
        return self._r("POST", c, esperado, json=json).json()

    def login(self, email, senha):
        self.post("/auth/login", {"email": email, "senha": senha})
        return self


def unico(prefixo=""):
    return prefixo + uuid.uuid4().hex[:6].upper()


def gerar_placa():
    letras = "".join(chr(65 + b % 26) for b in uuid.uuid4().bytes[:3])
    n = uuid.uuid4().int
    return f"{letras}{n % 10}{chr(65 + n % 26)}{n % 90 + 10}"


# --------------------------------------------------------------------------- login na interface
def entrar(page: Page, email: str, senha: str):
    """Faz login pela tela, exatamente como o usuário."""
    page.goto("/#/login")
    page.get_by_role("heading", name="Acesse sua conta").wait_for()
    page.get_by_label("E-mail").fill(email)
    page.get_by_label("Senha", exact=True).fill(senha)
    page.get_by_role("button", name="Entrar").click()


def toast(page: Page):
    """Última notificação (toast) exibida."""
    return page.get_by_role("status").last


def dialogo(page: Page, nome: str):
    return page.get_by_role("dialog", name=nome)


def escolher_no_combo(page_ou_dialogo, rotulo: str, texto: str):
    """Digita em um campo de busca com sugestões e escolhe a primeira opção."""
    campo = page_ou_dialogo.get_by_role("combobox", name=rotulo)
    campo.fill(texto)
    page_ou_dialogo.get_by_role("option").filter(has_text=texto).first.click()


def campo(raiz, rotulo: str):
    """Campo de formulário pelo rótulo exato (com ou sem o asterisco de obrigatório)."""
    import re
    return raiz.get_by_label(re.compile(rf"^\s*{re.escape(rotulo)}( \*)?\s*$"))
