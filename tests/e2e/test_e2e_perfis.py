"""Os três perfis pela interface: administrador, mecânico e cliente (portal no celular).

Cobre pátio, detalhe da OS (passo a passo, inspeção, reenviar ao cliente), agendamento,
permissões configuráveis, acesso ao portal e aprovação do orçamento item por item.
"""
import re
from urllib.parse import parse_qs, urlparse

import pytest
from playwright.sync_api import Browser, Page, expect

from apoio_e2e import Api, dialogo, entrar, toast, unico

SENHA_CLIENTE = "Cliente123"


# --------------------------------------------------------------------------- apoio
def os_com_orcamento_pendente(dados):
    """OS com dois serviços (um urgente) e uma peça, orçamento enviado ao cliente."""
    mec = dados.mecanico()
    cliente = dados.cliente(nome="Paulo " + unico(), email=f"paulo{unico().lower()}@e2e.com")
    veic = dados.veiculo(cliente_id=cliente["id"], modelo="Onix", marca="Chevrolet")
    o = dados.os(veiculo_id=veic["id"], mecanico_id=mec["id"])
    api = dados.api
    api.post(f"/ordens/{o['id']}/servicos", {"descricao": "Troca de amortecedores", "tipo": "mao_obra", "horas": 2,
                                              "valor": 400, "prioridade": "urgente"}, 201)
    api.post(f"/ordens/{o['id']}/servicos", {"descricao": "Alinhamento", "tipo": "mao_obra", "horas": 1,
                                              "valor": 120, "prioridade": "opcional"}, 201)
    orc = api.post(f"/ordens/{o['id']}/orcamentos", {}, 201)
    return {"os": o, "orcamento": orc, "cliente": cliente, "veiculo": veic, "mecanico": mec}


def dar_acesso_ao_cliente(api: Api, servidor: str, cliente):
    """Gera o convite do portal e cria a senha pelo link, como o cliente faria."""
    r = api.post(f"/clientes/{cliente['id']}/acesso", {"email": cliente["email"]})
    token = parse_qs(urlparse(r["link"]).fragment.split("?", 1)[1])["token"][0]
    Api(servidor).post("/auth/redefinir-senha", {"token": token, "senha": SENHA_CLIENTE})
    return cliente["email"]


@pytest.fixture
def celular(browser: Browser, servidor, playwright):
    ctx = browser.new_context(**playwright.devices["iPhone 13"], base_url=servidor, locale="pt-BR")
    page = ctx.new_page()
    erros = []
    page.on("pageerror", lambda e: erros.append(str(e)))
    yield page
    ctx.close()
    assert not erros, f"Erros de JavaScript no portal: {erros}"


@pytest.fixture
def portal_com_decisao(dados, servidor, celular):
    cen = os_com_orcamento_pendente(dados)
    email = dar_acesso_ao_cliente(dados.api, servidor, cen["cliente"])
    entrar(celular, email, SENHA_CLIENTE)
    celular.wait_for_url("**/#/portal")
    return {**cen, "page": celular}


# =========================================================================== administrador
def test_patio_mostra_as_cinco_etapas_e_o_carro(como_admin: Page, dados):
    page = como_admin
    o = dados.os()
    page.goto("/#/patio")
    for etapa in ["Aguardando entrada", "Em diagnóstico", "Aguardando aprovação", "Em execução", "Pronto para retirada"]:
        expect(page.get_by_text(etapa, exact=True).first).to_be_visible()
    expect(page.get_by_text(o["numero"])).to_be_visible()


def test_detalhe_da_os_tem_passo_a_passo_e_botoes_principais(como_admin: Page, dados):
    page = como_admin
    o = dados.os()
    page.goto(f"/#/ordens/{o['id']}")
    passos = page.get_by_role("list", name="Andamento do serviço")
    expect(passos.get_by_role("listitem")).to_have_count(5)
    expect(passos.locator("[aria-current=step]")).to_have_text("Recebido")
    for botao in ["Atualizar andamento", "Reenviar ao cliente", "Imprimir"]:
        expect(page.get_by_role("button", name=botao)).to_be_visible()


def test_registrar_inspecao_com_itens_urgente_atencao_e_ok(como_admin: Page, dados):
    page = como_admin
    o = dados.os()
    page.goto(f"/#/ordens/{o['id']}")
    page.get_by_role("tab", name=re.compile("Inspeção")).click()
    page.get_by_role("button", name="Registrar inspeção").click()
    d = dialogo(page, "Inspeção do veículo")
    linhas = d.locator("[data-linha]")
    expect(linhas).to_have_count(7)  # checklist padrão
    linhas.nth(0).get_by_text("Urgente").click()
    linhas.nth(0).get_by_label("Observação").fill("Pneu dianteiro careca")
    linhas.nth(1).get_by_text("Atenção").click()
    d.get_by_role("button", name="Salvar inspeção").click()
    expect(toast(page)).to_contain_text("Inspeção salva.")
    expect(page.get_by_text("Pneu dianteiro careca")).to_be_visible()
    expect(page.locator(".inspecao .badge", has_text="Urgente")).to_have_count(1)
    # A primeira inspeção tira a OS da fila de avaliação.
    expect(page.locator("h1 + p, .cabecalho p").first).to_contain_text("Em diagnóstico")


def test_inspecao_com_nome_de_item_de_uma_letra_e_rejeitada(como_admin: Page, dados):
    page = como_admin
    o = dados.os()
    page.goto(f"/#/ordens/{o['id']}")
    page.get_by_role("tab", name=re.compile("Inspeção")).click()
    page.get_by_role("button", name="Registrar inspeção").click()
    d = dialogo(page, "Inspeção do veículo")
    d.locator("[data-linha]").nth(0).get_by_label("Item inspecionado").fill("P")
    d.get_by_role("button", name="Salvar inspeção").click()
    expect(toast(page)).to_contain_text("pelo menos 2 letras")
    expect(d).to_be_visible()


def test_reenviar_ao_cliente_monta_mensagem_de_whatsapp(como_admin: Page, dados):
    page = como_admin
    o = dados.os()
    page.goto(f"/#/ordens/{o['id']}")
    page.get_by_role("button", name="Reenviar ao cliente").click()
    d = dialogo(page, "Reenviar ao cliente")
    expect(d.get_by_label("Mensagem")).to_contain_text("#/portal/servicos/")
    expect(d.get_by_role("link", name="Abrir WhatsApp")).to_have_attribute("href", re.compile(r"^https://wa\.me/55\d+\?text="))
    expect(d.get_by_text("ainda não tem acesso ao portal")).to_be_visible()


def test_agendar_entrada_e_receber_o_veiculo(como_admin: Page, dados):
    page = como_admin
    v = dados.veiculo()
    page.goto(f"/#/ordens/nova?agendar=1&veiculo={v['id']}")
    expect(page.get_by_role("tab", name="Agendar entrada")).to_have_attribute("aria-selected", "true")
    expect(page.get_by_label("Quilometragem de entrada")).to_be_hidden()
    page.get_by_label("Problema relatado pelo cliente").fill("Revisão agendada pelo telefone")
    page.get_by_role("button", name="Agendar entrada").click()
    expect(page).to_have_url(re.compile(r"#/ordens/\d+$"))
    expect(page.locator(".cabecalho").get_by_text("Aguardando entrada")).to_be_visible()
    page.get_by_role("button", name="Receber veículo").click()
    d = dialogo(page, "Receber veículo")
    d.get_by_label("Quilometragem atual").fill("10800")
    d.get_by_role("button", name="Receber e colocar no pátio").click()
    expect(page.locator(".cabecalho").get_by_text("Aguardando avaliação")).to_be_visible()


def test_agendar_no_passado_e_bloqueado(como_admin: Page, dados):
    page = como_admin
    v = dados.veiculo()
    page.goto(f"/#/ordens/nova?agendar=1&veiculo={v['id']}")
    page.get_by_label("Data e hora da entrada").fill("2020-01-10T09:00")
    page.get_by_label("Problema relatado pelo cliente").fill("Teste de data passada")
    page.get_by_role("button", name="Agendar entrada").click()
    expect(page.get_by_role("alert").filter(has_text="a partir de agora")).to_be_visible()
    expect(page).to_have_url(re.compile(r"#/ordens/nova"))


def test_dar_acesso_ao_portal_gera_convite(como_admin: Page, dados):
    page = como_admin
    c = dados.cliente(email=f"conv{unico().lower()}@e2e.com")
    page.goto(f"/#/clientes/{c['id']}")
    expect(page.get_by_text("Sem acesso")).to_be_visible()
    page.get_by_role("button", name="Dar acesso ao portal").click()
    d = dialogo(page, "Dar acesso ao portal do cliente")
    d.get_by_role("button", name="Gerar convite").click()
    link = dialogo(page, "Convite para o portal").get_by_label("Link de acesso")
    expect(link).to_have_value(re.compile(r"#/redefinir-senha\?token=.+&convite=1"))
    page.keyboard.press("Escape")
    expect(page.get_by_text("Com acesso")).to_be_visible()


def test_permissao_do_mecanico_alterada_e_salva(como_admin: Page, api_admin):
    page = como_admin
    page.goto("/#/usuarios")
    chave = page.get_by_role("switch", name="Ver custo de compra das peças")
    expect(chave).not_to_be_checked()
    chave.set_checked(True, force=True)
    page.get_by_role("button", name="Salvar permissões").click()
    expect(toast(page)).to_contain_text("Permissões salvas.")
    grupos = api_admin.get("/usuarios/permissoes")
    valor = {i["chave"]: i["valor"] for g in grupos for i in g["itens"]}["estoque_custo"]
    # devolve o padrão para não afetar os outros testes
    api_admin.http.put("/usuarios/permissoes", json={"permissoes": {"estoque_custo": False}})
    assert valor is True


# =========================================================================== mecânico
def test_mecanico_nao_ve_gestao_no_menu(como_mecanico: Page):
    page = como_mecanico
    menu = page.locator("nav.menu")
    expect(menu.get_by_role("link", name="Pátio")).to_be_visible()
    for item in ["Usuários e permissões", "Auditoria", "Dados da oficina", "Mecânicos"]:
        expect(menu.get_by_role("link", name=item, exact=True)).to_have_count(0)


@pytest.mark.parametrize("rota", ["/usuarios", "/auditoria", "/configuracoes"], ids=["usuarios", "auditoria", "dados-oficina"])
def test_mecanico_barrado_em_rotas_de_gestao(como_mecanico: Page, rota):
    page = como_mecanico
    page.goto(f"/#{rota}")
    expect(toast(page)).to_contain_text("Você não tem permissão")
    expect(page).to_have_url(re.compile(r"#/patio$"))


def test_mecanico_nao_ve_custo_das_pecas_na_os(page: Page, dados, erros_js):
    o = dados.os_aprovada_com_servico()
    entrar(page, o["mecanico"]["email"], "Mecanico1")
    page.wait_for_url("**/#/patio")
    page.goto(f"/#/ordens/{o['id']}")
    expect(page.get_by_text("Custo de compra e margem não aparecem para este perfil.")).to_be_visible()
    expect(page.get_by_role("button", name="Cancelar")).to_have_count(0)  # cancelar OS é desligado por padrão


# =========================================================================== cliente (celular)
def test_cliente_ve_ola_e_cartao_de_decisao(portal_com_decisao):
    page = portal_com_decisao["page"]
    nome = portal_com_decisao["cliente"]["nome"].split()[0]
    expect(page.get_by_role("heading", name=f"Olá, {nome}")).to_be_visible()
    expect(page.get_by_text("Precisa da sua decisão")).to_be_visible()
    expect(page.get_by_role("navigation", name="Navegação do portal")).to_be_visible()


def test_cliente_aprova_parte_do_orcamento_item_por_item(portal_com_decisao, api_admin):
    page = portal_com_decisao["page"]
    os_id = portal_com_decisao["os"]["id"]
    page.get_by_role("link", name=re.compile("Ver e aprovar")).click()
    expect(page).to_have_url(re.compile(rf"#/portal/servicos/{os_id}$"))
    urgente = page.locator("[data-item]").filter(has_text="Troca de amortecedores")
    opcional = page.locator("[data-item]").filter(has_text="Alinhamento")
    # Itens urgentes vêm marcados; o botão só libera quando todos forem decididos.
    expect(urgente.get_by_role("button", name="Aprovar")).to_have_attribute("aria-pressed", "true")
    expect(page.get_by_role("button", name="Confirmar aprovação")).to_be_disabled()
    expect(page.locator("[data-total]")).to_have_text("R$ 400,00")
    opcional.get_by_role("button", name="Agora não").click()
    expect(page.get_by_role("button", name="Confirmar aprovação")).to_be_enabled()
    page.get_by_role("button", name="Confirmar aprovação").click()
    dialogo(page, "Confirmar aprovação").get_by_role("button", name="Aprovar").click()
    expect(toast(page)).to_contain_text("aprovação foi enviada")
    expect(page.locator(".portal-card .badge", has_text="Aprovado")).to_be_visible()
    detalhe = api_admin.get(f"/ordens/{os_id}")
    assert detalhe["ordem"]["orcamento_status"] == "aprovado"
    assert float(detalhe["orcamentos"][0]["valor_aprovado"]) == 400.0


def test_cliente_recusa_tudo(portal_com_decisao, api_admin):
    page = portal_com_decisao["page"]
    os_id = portal_com_decisao["os"]["id"]
    page.goto(f"/#/portal/servicos/{os_id}")
    expect(page.locator("[data-item]")).to_have_count(2)  # espera os itens aparecerem antes de percorrê-los
    for card in page.locator("[data-item]").all():
        card.get_by_role("button", name="Agora não").click()
    expect(page.locator("[data-total]")).to_have_text("R$ 0,00")
    page.get_by_role("button", name="Confirmar aprovação").click()
    dialogo(page, "Não aprovar agora").get_by_role("button", name="Confirmar").click()
    expect(toast(page)).to_contain_text("não aprovou")
    assert api_admin.get(f"/ordens/{os_id}")["ordem"]["orcamento_status"] == "recusado"


def test_cliente_envia_mensagem_e_html_nao_e_interpretado(portal_com_decisao, api_admin):
    page = portal_com_decisao["page"]
    os_id = portal_com_decisao["os"]["id"]
    page.goto(f"/#/portal/servicos/{os_id}")
    texto = "<b>Posso buscar amanhã?</b>"
    page.get_by_label("Escreva para a oficina").fill(texto)
    page.get_by_role("button", name="Enviar mensagem").click()
    expect(page.locator(".bolha.cliente").last).to_contain_text(texto)  # aparece como texto, sem negrito
    expect(page.locator(".bolha.cliente b")).to_have_count(0)
    msgs = api_admin.get(f"/ordens/{os_id}/mensagens")
    assert msgs[-1]["autor"] == "cliente" and msgs[-1]["texto"] == texto


def test_cliente_nao_acessa_telas_da_oficina(portal_com_decisao):
    page = portal_com_decisao["page"]
    page.goto("/#/clientes")
    expect(page).to_have_url(re.compile(r"#/portal$"))
    r = page.request.get("/api/clientes", headers={"X-Requested-With": "IdealOficina"})
    assert r.status == 403


def test_cliente_nao_abre_servico_de_outro_cliente(portal_com_decisao, dados):
    page = portal_com_decisao["page"]
    alheia = dados.os()
    page.goto(f"/#/portal/servicos/{alheia['id']}")
    expect(page.get_by_text("Serviço não encontrado.")).to_be_visible()


def test_cliente_atualiza_telefone_com_validacao(portal_com_decisao):
    page = portal_com_decisao["page"]
    page.get_by_role("link", name="perfil").click()
    tel = page.get_by_label("Telefone (WhatsApp)")
    tel.fill("1699")
    page.get_by_role("button", name="Salvar contato").click()
    expect(toast(page)).to_contain_text("Telefone")
    tel.fill("16988887777")
    page.get_by_role("button", name="Salvar contato").click()
    expect(toast(page)).to_contain_text("Dados atualizados.")
