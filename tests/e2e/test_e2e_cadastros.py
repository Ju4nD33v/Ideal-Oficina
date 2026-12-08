"""Cadastros: clientes, veículos, mecânicos e peças (positivos, negativos e borda)."""
import re

import pytest
from playwright.sync_api import Page, expect

from apoio_e2e import campo, dialogo, entrar, escolher_no_combo, gerar_placa, toast, unico


# ----------------------------------------------------------------------------- clientes
def test_cadastrar_cliente_pela_tela(como_admin: Page):
    page = como_admin
    nome = "Joana Teste " + unico()
    page.goto("/#/clientes")
    page.get_by_role("button", name="Novo cliente").click()
    d = dialogo(page, "Novo cliente")
    d.get_by_label("Nome completo / Razão social").fill(nome)
    d.get_by_label("Telefone / WhatsApp").fill("16999887766")
    d.get_by_label("E-mail").fill("joana@exemplo.com")
    d.get_by_role("button", name="Salvar").click()
    expect(toast(page)).to_contain_text("Cliente cadastrado com sucesso.")
    expect(d).to_be_hidden()
    # Após salvar, o sistema abre a ficha do cliente recém-cadastrado.
    expect(page).to_have_url(re.compile(r"#/clientes/\d+$"))
    expect(page.get_by_role("heading", name=nome)).to_be_visible()
    page.goto("/#/clientes")
    page.get_by_placeholder("Pesquisar por nome").fill(nome)
    linha = page.get_by_role("row").filter(has_text=nome)
    expect(linha).to_contain_text("(16) 99988-7766")  # máscara de telefone aplicada
    expect(linha).to_contain_text("Ativo")


def test_cliente_sem_campos_obrigatorios_nao_e_salvo(como_admin: Page):
    page = como_admin
    page.goto("/#/clientes")
    page.get_by_role("button", name="Novo cliente").click()
    d = dialogo(page, "Novo cliente")
    d.get_by_role("button", name="Salvar").click()
    expect(d.get_by_role("alert")).to_contain_text("Preencha os campos obrigatórios destacados.")
    expect(d.get_by_text("Campo obrigatório.").first).to_be_visible()
    expect(d).to_be_visible()


@pytest.mark.parametrize(("telefone", "aceito"), [("169999", False), ("1633334444", True), ("16999998888", True)],
                         ids=["telefone-curto", "fixo-10-digitos", "celular-11-digitos"])
def test_limites_do_telefone_do_cliente(como_admin: Page, telefone, aceito):
    page = como_admin
    page.goto("/#/clientes")
    page.get_by_role("button", name="Novo cliente").click()
    d = dialogo(page, "Novo cliente")
    d.get_by_label("Nome completo / Razão social").fill("Cliente Limite " + unico())
    d.get_by_label("Telefone / WhatsApp").fill(telefone)
    d.get_by_role("button", name="Salvar").click()
    if aceito:
        expect(toast(page)).to_contain_text("Cliente cadastrado com sucesso.")
    else:
        expect(d.get_by_role("alert")).to_contain_text("Telefone")
        expect(d).to_be_visible()


def test_nome_com_html_e_exibido_como_texto_e_nao_executa(como_admin: Page):
    page = como_admin
    dialogos = []
    page.on("dialog", lambda x: (dialogos.append(x.message), x.dismiss()))
    nome = f'<img src=x onerror="alert(1)">Hacker {unico()}'
    page.goto("/#/clientes")
    page.get_by_role("button", name="Novo cliente").click()
    d = dialogo(page, "Novo cliente")
    d.get_by_label("Nome completo / Razão social").fill(nome)
    d.get_by_label("Telefone / WhatsApp").fill("16999990000")
    d.get_by_role("button", name="Salvar").click()
    expect(toast(page)).to_contain_text("Cliente cadastrado")
    expect(page.get_by_role("heading", name=nome)).to_be_visible()
    page.goto("/#/clientes")
    page.get_by_placeholder("Pesquisar por nome").fill("Hacker")
    expect(page.get_by_role("row").filter(has_text=nome).first).to_be_visible()
    assert not dialogos


def test_pesquisa_de_clientes_sem_resultado_mostra_estado_vazio(como_admin: Page):
    page = como_admin
    page.goto("/#/clientes")
    page.get_by_placeholder("Pesquisar por nome").fill("zzz-inexistente-" + unico())
    expect(page.get_by_text("Nenhum cliente encontrado")).to_be_visible()


def test_inativar_e_reativar_cliente_preserva_o_cadastro(como_admin: Page, dados):
    page = como_admin
    c = dados.cliente()
    page.goto(f"/#/clientes/{c['id']}")
    page.get_by_role("button", name="Inativar").click()
    dialogo(page, "Inativar cliente").get_by_role("button", name="Inativar").click()
    expect(toast(page)).to_contain_text("Cliente inativado. O histórico foi preservado.")
    expect(page.get_by_role("button", name="Reativar")).to_be_visible()
    page.get_by_role("button", name="Reativar").click()
    expect(toast(page)).to_contain_text("Cliente reativado.")


def test_cliente_com_ordem_de_servico_nao_pode_ser_excluido(como_admin: Page, dados, api_admin):
    """Regra: excluir não pode apagar histórico. Com OS, só é possível inativar."""
    page = como_admin
    v = dados.veiculo()
    dados.os(veiculo_id=v["id"])
    page.goto(f"/#/clientes/{v['cliente_id']}")
    expect(page.get_by_role("button", name="Inativar")).to_be_visible()
    expect(page.get_by_role("button", name="Excluir cliente")).to_have_count(0)
    r = api_admin.http.delete(f"/clientes/{v['cliente_id']}")
    assert r.status_code == 409 and "histórico" in r.json()["detail"]


def test_excluir_cliente_sem_historico_pede_confirmacao(como_admin: Page, dados):
    page = como_admin
    c = dados.cliente()
    page.goto(f"/#/clientes/{c['id']}")
    page.get_by_role("button", name="Excluir cliente").click()
    d = dialogo(page, "Excluir cliente")
    d.get_by_role("button", name="Cancelar").click()
    expect(page).to_have_url(re.compile(rf"#/clientes/{c['id']}$"))
    page.get_by_role("button", name="Excluir cliente").click()
    dialogo(page, "Excluir cliente").get_by_role("button", name="Excluir definitivamente").click()
    expect(toast(page)).to_contain_text("Cliente excluído com sucesso.")
    expect(page).to_have_url(re.compile(r"#/clientes$"))


# ----------------------------------------------------------------------------- veículos
def test_cadastrar_veiculo_com_placa_digitada_em_minusculas(como_admin: Page, dados):
    """Borda: a máscara converte 'abc-1d23' para 'ABC1D23' (padrão Mercosul)."""
    page = como_admin
    c = dados.cliente()
    placa = gerar_placa()
    digitada = (placa[:3] + "-" + placa[3:]).lower()
    page.goto("/#/veiculos")
    page.get_by_role("button", name="Novo veículo").click()
    d = dialogo(page, "Novo veículo")
    escolher_no_combo(d, "Cliente proprietário", c["nome"])
    d.get_by_label("Placa").fill(digitada)
    expect(d.get_by_label("Placa")).to_have_value(placa)
    d.get_by_label("Marca").fill("Chevrolet")
    campo(d, "Modelo").fill("Onix")
    d.get_by_label("Quilometragem atual").fill("45200")
    d.get_by_role("button", name="Salvar").click()
    expect(toast(page)).to_contain_text("Veículo cadastrado com sucesso.")
    page.goto("/#/veiculos")
    expect(page.get_by_role("row").filter(has_text=placa)).to_contain_text("Chevrolet Onix")


def test_placa_duplicada_e_recusada(como_admin: Page, dados):
    page = como_admin
    existente = dados.veiculo()
    c = dados.cliente()
    page.goto("/#/veiculos")
    page.get_by_role("button", name="Novo veículo").click()
    d = dialogo(page, "Novo veículo")
    escolher_no_combo(d, "Cliente proprietário", c["nome"])
    d.get_by_label("Placa").fill(existente["placa"])
    d.get_by_label("Marca").fill("Fiat")
    campo(d, "Modelo").fill("Uno")
    d.get_by_role("button", name="Salvar").click()
    expect(d.get_by_role("alert")).to_contain_text(f"Já existe um veículo cadastrado com a placa {existente['placa']}.")


@pytest.mark.parametrize("placa", ["AB12345", "ABCD123", "ABC12"], ids=["letras-a-menos", "letras-a-mais", "curta"])
def test_placa_em_formato_invalido_e_recusada(como_admin: Page, dados, placa):
    page = como_admin
    c = dados.cliente()
    page.goto("/#/veiculos")
    page.get_by_role("button", name="Novo veículo").click()
    d = dialogo(page, "Novo veículo")
    escolher_no_combo(d, "Cliente proprietário", c["nome"])
    d.get_by_label("Placa").fill(placa)
    d.get_by_label("Marca").fill("Fiat")
    campo(d, "Modelo").fill("Uno")
    d.get_by_role("button", name="Salvar").click()
    expect(d.get_by_role("alert")).to_contain_text("Placa")
    expect(d).to_be_visible()


def test_historico_do_veiculo_mostra_as_ordens(como_admin: Page, dados):
    page = como_admin
    v = dados.veiculo()
    o = dados.os(veiculo_id=v["id"], problema_relatado="Luz da injeção acesa")
    page.goto(f"/#/veiculos/{v['id']}")
    expect(page.get_by_role("heading", name=re.compile("Fiat Argo"))).to_be_visible()
    expect(page.get_by_text("Luz da injeção acesa")).to_be_visible()
    expect(page.get_by_text(o["numero"]).first).to_be_visible()


# ----------------------------------------------------------------------------- mecânicos
def test_cadastrar_mecanico_com_acesso_e_ele_consegue_entrar(como_admin: Page, browser, base_url):
    page = como_admin
    nome = "Roberto Freitas " + unico()
    email = f"roberto{unico().lower()}@e2e.com"
    page.goto("/#/mecanicos")
    page.get_by_role("button", name="Novo mecânico").click()
    d = dialogo(page, "Novo mecânico")
    d.get_by_label("Nome completo").fill(nome)
    d.get_by_label("Especialidade").select_option("Suspensão")
    d.get_by_label("E-mail").fill(email)
    d.get_by_label("Valor da hora de mão de obra").fill("85")
    d.get_by_label("Criar acesso ao sistema para este mecânico").check()
    d.get_by_label("Senha inicial").fill("Oficina2026")
    d.get_by_role("button", name="Salvar").click()
    expect(toast(page)).to_contain_text("Mecânico cadastrado")
    expect(page.get_by_role("heading", name=nome)).to_be_visible()
    page.goto("/#/mecanicos")
    expect(page.get_by_role("row").filter(has_text=nome)).to_contain_text("Suspensão")

    outro = browser.new_context(base_url=base_url).new_page()
    entrar(outro, email, "Oficina2026")
    expect(outro).to_have_url(re.compile(r"#/meu-painel$"))
    outro.context.close()


def test_mecanico_com_senha_fraca_nao_e_criado(como_admin: Page):
    page = como_admin
    page.goto("/#/mecanicos")
    page.get_by_role("button", name="Novo mecânico").click()
    d = dialogo(page, "Novo mecânico")
    d.get_by_label("Nome completo").fill("Fraco " + unico())
    d.get_by_label("Especialidade").select_option("Freios")
    d.get_by_label("E-mail").fill(f"fraco{unico().lower()}@e2e.com")
    d.get_by_label("Criar acesso ao sistema para este mecânico").check()
    d.get_by_label("Senha inicial").fill("12345678")
    d.get_by_role("button", name="Salvar").click()
    expect(d.get_by_role("alert")).to_contain_text("letras e números")


# ----------------------------------------------------------------------------- peças
def test_cadastrar_peca_com_estoque_inicial_gera_movimentacao(como_admin: Page):
    page = como_admin
    sku = unico("FLT")
    page.goto("/#/estoque")
    page.get_by_role("button", name="Nova peça").click()
    d = dialogo(page, "Nova peça")
    d.get_by_label("Código / SKU").fill(sku)
    d.get_by_label("Nome da peça").fill("Filtro de óleo")
    d.get_by_label("Preço de venda").fill("39.90")
    d.get_by_label("Estoque mínimo").fill("3")
    d.get_by_label("Quantidade inicial").fill("12")
    d.get_by_role("button", name="Salvar").click()
    expect(toast(page)).to_contain_text("Peça cadastrada")
    expect(page.get_by_role("row").filter(has_text=sku)).to_contain_text("12")
    page.get_by_role("tab", name="Movimentações").click()
    expect(page.get_by_role("row").filter(has_text=sku).first).to_contain_text("Entrada")


def test_sku_duplicado_e_recusado(como_admin: Page, dados):
    page = como_admin
    p = dados.peca()
    page.goto("/#/estoque")
    page.get_by_role("button", name="Nova peça").click()
    d = dialogo(page, "Nova peça")
    d.get_by_label("Código / SKU").fill(p["sku"])
    d.get_by_label("Nome da peça").fill("Outra")
    d.get_by_label("Preço de venda").fill("10")
    d.get_by_role("button", name="Salvar").click()
    expect(d.get_by_role("alert")).to_contain_text(p["sku"])
