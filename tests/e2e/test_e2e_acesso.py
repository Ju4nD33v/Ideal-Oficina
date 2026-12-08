"""Acesso ao sistema: login, mostrar senha, validações, bloqueio, recuperação de senha e sessão."""
import re

import pytest
from playwright.sync_api import Page, expect

from apoio_e2e import ADMIN, Api, entrar, unico


@pytest.fixture(autouse=True)
def _sistema_configurado(api_admin):
    """Garante que o administrador já existe (a tela inicial passa a ser o login)."""


# ----------------------------------------------------------------------------- positivos
def test_login_valido_leva_ao_painel_do_administrador(page: Page, erros_js):
    entrar(page, ADMIN["email"], ADMIN["senha"])
    expect(page).to_have_url(re.compile(r"#/painel$"))
    expect(page.get_by_role("heading", name="Visão geral da oficina")).to_be_visible()
    expect(page.get_by_text("Olá, Ana.")).to_be_visible()
    expect(page.get_by_role("link", name="Financeiro")).to_be_visible()


def test_login_aceita_email_com_maiusculas_e_espacos(page: Page, erros_js):
    entrar(page, f"  {ADMIN['email'].upper()}  ", ADMIN["senha"])
    expect(page).to_have_url(re.compile(r"#/painel$"))


def test_tecla_enter_envia_o_formulario_de_login(page: Page, erros_js):
    page.goto("/#/login")
    page.get_by_label("E-mail").fill(ADMIN["email"])
    page.get_by_label("Senha", exact=True).fill(ADMIN["senha"])
    page.get_by_label("Senha", exact=True).press("Enter")
    expect(page).to_have_url(re.compile(r"#/painel$"))


def test_botao_mostrar_senha_alterna_a_visibilidade(page: Page, erros_js):
    page.goto("/#/login")
    senha = page.get_by_label("Senha", exact=True)
    senha.fill("segredo123")
    expect(senha).to_have_attribute("type", "password")
    page.get_by_role("button", name="Mostrar senha").click()
    expect(senha).to_have_attribute("type", "text")
    page.get_by_role("button", name="Ocultar senha").click()
    expect(senha).to_have_attribute("type", "password")


def test_sair_encerra_a_sessao_e_protege_as_paginas(page: Page, erros_js):
    entrar(page, ADMIN["email"], ADMIN["senha"])
    expect(page).to_have_url(re.compile(r"#/painel$"))
    page.get_by_role("button", name="Sair").click()
    expect(page).to_have_url(re.compile(r"#/login$"))
    page.goto("/#/financeiro")
    expect(page).to_have_url(re.compile(r"#/login$"))


# ----------------------------------------------------------------------------- negativos
def test_senha_incorreta_mostra_mensagem_e_nao_entra(page: Page, erros_js):
    entrar(page, ADMIN["email"], "SenhaErrada1")
    expect(page.get_by_role("alert")).to_contain_text("E-mail ou senha incorretos.")
    expect(page).to_have_url(re.compile(r"#/login$"))


def test_email_inexistente_tem_a_mesma_mensagem_da_senha_errada(page: Page, erros_js):
    """Não revela se o e-mail existe (evita enumeração de usuários)."""
    entrar(page, f"ninguem{unico().lower()}@e2e.com", "Qualquer123")
    expect(page.get_by_role("alert")).to_contain_text("E-mail ou senha incorretos.")


@pytest.mark.parametrize(
    ("email", "senha", "mensagem"),
    [
        ("", "", "Informe um e-mail válido."),
        ("sem-arroba.com", "Admin1234", "Informe um e-mail válido."),
        (ADMIN["email"], "", "Informe a sua senha."),
    ],
    ids=["campos-vazios", "email-mal-formatado", "senha-vazia"],
)
def test_validacao_dos_campos_de_login(page: Page, erros_js, email, senha, mensagem):
    page.goto("/#/login")
    page.get_by_label("E-mail").fill(email)
    page.get_by_label("Senha", exact=True).fill(senha)
    page.get_by_role("button", name="Entrar").click()
    expect(page.get_by_text(mensagem).first).to_be_visible()
    expect(page).to_have_url(re.compile(r"#/login$"))


def test_pagina_protegida_sem_login_redireciona_para_o_login(page: Page, erros_js):
    page.goto("/#/clientes")
    expect(page).to_have_url(re.compile(r"#/login$"))
    expect(page.get_by_role("heading", name="Acesse sua conta")).to_be_visible()


def test_cookie_de_sessao_nao_e_acessivel_por_javascript(page: Page, erros_js):
    entrar(page, ADMIN["email"], ADMIN["senha"])
    expect(page).to_have_url(re.compile(r"#/painel$"))
    assert "io_sessao" not in page.evaluate("document.cookie")
    cookie = next(c for c in page.context.cookies() if c["name"] == "io_sessao")
    assert cookie["httpOnly"] is True
    assert cookie["sameSite"] in ("Lax", "Strict")


# ----------------------------------------------------------------------------- borda
def test_bloqueio_apos_cinco_tentativas_invalidas(page: Page, dados, erros_js):
    """4 erros ainda permitem tentar; a partir da 5ª falha o acesso fica bloqueado,
    inclusive com a senha correta, por 15 minutos."""
    mec = dados.mecanico()
    for _ in range(4):
        entrar(page, mec["email"], "Errada1234")
        expect(page.get_by_role("alert")).to_contain_text("E-mail ou senha incorretos.")
    entrar(page, mec["email"], "Errada1234")
    expect(page.get_by_role("alert")).to_contain_text("E-mail ou senha incorretos.")
    entrar(page, mec["email"], mec["senha"])
    expect(page.get_by_role("alert")).to_contain_text("Muitas tentativas de acesso")
    expect(page).to_have_url(re.compile(r"#/login$"))


@pytest.mark.parametrize("email", ["' OR '1'='1' -- @x.com", "<script>alert(1)</script>@x.com"],
                         ids=["injecao-sql", "html-script"])
def test_entradas_hostis_no_login_sao_recusadas_com_seguranca(page: Page, erros_js, email):
    dialogos = []
    page.on("dialog", lambda d: (dialogos.append(d.message), d.dismiss()))
    entrar(page, email, "Qualquer123")
    expect(page).to_have_url(re.compile(r"#/login$"))
    expect(page.get_by_text("Informe um e-mail válido.")).to_be_visible()
    assert not dialogos, "Nenhum script injetado pode ser executado."


def test_injecao_sql_enviada_direto_ao_servidor_nao_autentica(base_url):
    """Mesmo sem a validação do navegador, o servidor não autentica com injeção SQL."""
    http = Api(base_url).http
    for email in (f"{ADMIN['email']}' OR '1'='1", "admin@e2e.com'-- "):
        r = http.post("/auth/login", json={"email": email, "senha": "' OR '1'='1"})
        assert r.status_code in (401, 422), r.text
    r = http.post("/auth/login", json={"email": ADMIN["email"], "senha": "' OR '1'='1"})
    assert r.status_code == 401


# ----------------------------------------------------------------------------- recuperação de senha
def test_recuperacao_de_senha_completa(page: Page, browser, base_url, dados, api_admin, erros_js):
    """Usuário pede a recuperação → administrador vê a solicitação e gera o link →
    usuário cria nova senha → entra com a nova senha (a antiga deixa de valer)."""
    mec = dados.mecanico()

    page.goto("/#/login")
    page.get_by_role("link", name="Esqueci minha senha").click()
    expect(page.get_by_role("heading", name="Recuperar senha")).to_be_visible()
    page.get_by_label("E-mail").fill(mec["email"])
    page.get_by_role("button", name="Enviar instruções").click()
    expect(page.get_by_role("alert")).to_contain_text(re.compile("Solicitação registrada|Se o e-mail estiver cadastrado"))

    # O administrador, em outra janela, gera o link na tela de Usuários.
    adm = browser.new_context(base_url=base_url)
    pg_adm = adm.new_page()
    entrar(pg_adm, ADMIN["email"], ADMIN["senha"])
    pg_adm.wait_for_url("**/#/painel")
    pg_adm.goto("/#/usuarios")
    solicitacoes = pg_adm.locator(".card", has_text="Pedidos de redefinição de senha")
    linha = solicitacoes.get_by_role("listitem").filter(has_text=mec["email"])
    linha.get_by_role("button", name="Gerar link").click()
    link = pg_adm.get_by_role("dialog", name="Link para criar ou redefinir a senha").get_by_role("textbox").input_value()
    adm.close()
    assert "#/redefinir-senha?token=" in link

    page.goto(link)
    page.get_by_label("Nova senha", exact=True).fill("curta1")
    page.get_by_label("Confirme a nova senha").fill("curta1")
    page.get_by_role("button", name="Salvar nova senha").click()
    expect(page.get_by_text("Mínimo de 8 caracteres, com letras e números.")).to_be_visible()

    page.get_by_label("Nova senha", exact=True).fill("NovaSenha2026")
    page.get_by_label("Confirme a nova senha").fill("NovaSenha2026")
    page.get_by_role("button", name="Salvar nova senha").click()
    expect(page.get_by_role("alert")).to_contain_text("Senha alterada com sucesso")
    expect(page).to_have_url(re.compile(r"#/login$"), timeout=5000)

    entrar(page, mec["email"], mec["senha"])
    expect(page.get_by_role("alert")).to_contain_text("E-mail ou senha incorretos.")
    entrar(page, mec["email"], "NovaSenha2026")
    expect(page).to_have_url(re.compile(r"#/patio$"))

    # O mesmo link não pode ser usado duas vezes.
    r = Api(base_url).http.post("/auth/redefinir-senha", json={"token": link.split("token=")[1], "senha": "Outra2026x"})
    assert r.status_code == 400


def test_link_de_redefinicao_invalido_mostra_erro(page: Page, erros_js):
    page.goto("/#/redefinir-senha?token=token-invalido-123")
    page.get_by_label("Nova senha", exact=True).fill("NovaSenha2026")
    page.get_by_label("Confirme a nova senha").fill("NovaSenha2026")
    page.get_by_role("button", name="Salvar nova senha").click()
    expect(page.get_by_role("alert")).to_contain_text("Link de redefinição inválido ou expirado")


def test_confirmacao_de_senha_diferente_e_recusada(page: Page, erros_js):
    page.goto("/#/redefinir-senha?token=qualquer")
    page.get_by_label("Nova senha", exact=True).fill("NovaSenha2026")
    page.get_by_label("Confirme a nova senha").fill("NovaSenha2027")
    page.get_by_role("button", name="Salvar nova senha").click()
    expect(page.get_by_text("As senhas não conferem.")).to_be_visible()


def test_troca_de_senha_pelo_perfil(page: Page, dados, erros_js):
    mec = dados.mecanico()
    entrar(page, mec["email"], mec["senha"])
    page.wait_for_url("**/#/patio")
    page.goto("/#/perfil")
    page.get_by_label("Senha atual").fill("SenhaErrada9")
    page.get_by_label("Nova senha", exact=True).fill("Trocada2026")
    page.get_by_label("Confirme a nova senha").fill("Trocada2026")
    page.get_by_role("button", name="Alterar senha").click()
    expect(page.get_by_role("alert")).to_contain_text("A senha atual está incorreta.")

    page.get_by_label("Senha atual").fill(mec["senha"])
    page.get_by_role("button", name="Alterar senha").click()
    expect(page.get_by_role("status").last).to_contain_text("Senha alterada")
