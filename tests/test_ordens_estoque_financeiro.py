from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

from backend.services.ordens import calcular_total
from tests.conftest import Cliente, nova_os, unico


def estoque(admin, pid):
    return admin.get(f"/api/pecas/{pid}").json()["quantidade"]


def test_formula_valor_total():
    assert calcular_total(Decimal("100"), Decimal("50"), Decimal("30"), Decimal("20")) == Decimal("160.00")
    assert calcular_total(Decimal("10"), Decimal("0"), Decimal("0"), Decimal("50")) == Decimal("0.00")


def test_numero_os_automatico(admin, cenario):
    os_id = nova_os(admin, cenario)
    assert admin.get(f"/api/ordens/{os_id}").json()["ordem"]["numero"] == f"OS-{os_id:06d}"


def test_itens_calculos_e_baixa_de_estoque(admin, cenario):
    os_id = nova_os(admin, cenario)
    admin.post(f"/api/ordens/{os_id}/servicos", json={"descricao": "Troca de pastilhas", "horas": 1, "valor": 150})
    admin.post(f"/api/ordens/{os_id}/servicos", json={"tipo": "outro", "descricao": "Retífica terceirizada",
                                                      "valor": 80})
    r = admin.post(f"/api/ordens/{os_id}/pecas", json={"peca_id": cenario["peca_id"], "quantidade": 3})
    assert r.status_code == 201, r.text
    assert estoque(admin, cenario["peca_id"]) == 7
    r = admin.post(f"/api/ordens/{os_id}/desconto", json={"desconto": 30, "motivo": "Cliente fiel"})
    o = admin.get(f"/api/ordens/{os_id}").json()["ordem"]
    assert Decimal(str(o["valor_mao_obra"])) == 150
    assert Decimal(str(o["valor_pecas"])) == 300
    assert Decimal(str(o["valor_outros"])) == 80
    assert Decimal(str(o["valor_total"])) == Decimal("500")  # 150 + 300 + 80 - 30
    movs = admin.get("/api/pecas/movimentacoes", params={"peca_id": cenario["peca_id"]}).json()["items"]
    assert any(m["tipo"] == "saida" and m["os_numero"] == o["numero"] for m in movs)
    # desconto maior que o subtotal é recusado
    assert admin.post(f"/api/ordens/{os_id}/desconto", json={"desconto": 9999}).status_code == 422


def test_estoque_nunca_negativo(admin, cenario):
    os_id = nova_os(admin, cenario)
    r = admin.post(f"/api/ordens/{os_id}/pecas", json={"peca_id": cenario["peca_id"], "quantidade": 11})
    assert r.status_code == 409 and "insuficiente" in r.json()["detail"]
    assert estoque(admin, cenario["peca_id"]) == 10
    r = admin.post(f"/api/pecas/{cenario['peca_id']}/movimentos", json={"tipo": "saida", "quantidade": 50,
                                                                         "motivo": "Teste"})
    assert r.status_code == 409


def test_saidas_simultaneas_nao_geram_negativo(admin, cenario):
    os_id = nova_os(admin, cenario)

    def pedir(_):
        c = Cliente()
        c.cookies = admin.cookies
        return c.post(f"/api/ordens/{os_id}/pecas", json={"peca_id": cenario["peca_id"], "quantidade": 3}).status_code

    with ThreadPoolExecutor(6) as ex:
        codigos = list(ex.map(pedir, range(6)))
    assert codigos.count(201) == 3
    assert estoque(admin, cenario["peca_id"]) == 1


def test_remocao_de_peca_devolve_estoque(admin, cenario):
    os_id = nova_os(admin, cenario)
    item = admin.post(f"/api/ordens/{os_id}/pecas", json={"peca_id": cenario["peca_id"], "quantidade": 2}).json()["id"]
    assert estoque(admin, cenario["peca_id"]) == 8
    assert admin.delete(f"/api/ordens/{os_id}/pecas/{item}").status_code == 200
    assert estoque(admin, cenario["peca_id"]) == 10
    assert admin.delete(f"/api/ordens/{os_id}/pecas/{item}").status_code == 404


def test_entrada_e_ajuste_de_estoque(admin, cenario):
    pid = cenario["peca_id"]
    r = admin.post(f"/api/pecas/{pid}/movimentos", json={"tipo": "entrada", "quantidade": 5, "custo_unitario": 55,
                                                         "motivo": "Compra NF 123"})
    assert r.json()["saldo"] == 15
    r = admin.post(f"/api/pecas/{pid}/movimentos", json={"tipo": "ajuste", "quantidade": 12, "motivo": "Inventário"})
    assert r.json()["saldo"] == 12
    baixos = admin.get("/api/pecas", params={"baixo": True}).json()["items"]
    assert all(p["quantidade"] <= p["estoque_minimo"] for p in baixos)


def test_fluxo_completo_com_aprovacao_e_pagamento(admin, cenario):
    os_id = nova_os(admin, cenario, mecanico_id=cenario["mecanico_id"])
    admin.put(f"/api/ordens/{os_id}/diagnostico", json={"diagnostico": "Pastilhas gastas"})
    assert admin.get(f"/api/ordens/{os_id}").json()["ordem"]["status"] == "em_diagnostico"
    admin.post(f"/api/ordens/{os_id}/servicos", json={"descricao": "Troca", "valor": 100})
    admin.post(f"/api/ordens/{os_id}/pecas", json={"peca_id": cenario["peca_id"], "quantidade": 1})

    # sem aprovação não pode executar
    r = admin.post(f"/api/ordens/{os_id}/status", json={"status": "em_execucao"})
    assert r.status_code == 409 and "aprovação" in r.json()["detail"]

    orc = admin.post(f"/api/ordens/{os_id}/orcamentos", json={}).json()
    assert admin.get(f"/api/ordens/{os_id}").json()["ordem"]["status"] == "aguardando_aprovacao"
    # revisão do orçamento mantém histórico
    orc2 = admin.post(f"/api/ordens/{os_id}/orcamentos", json={"observacoes": "Revisado"}).json()
    assert orc2["versao"] == 2
    r = admin.post(f"/api/ordens/{os_id}/orcamentos/{orc['id']}/decisao", json={"aprovado": True})
    assert r.status_code == 409  # versão antiga foi substituída
    r = admin.post(f"/api/ordens/{os_id}/orcamentos/{orc2['id']}/decisao", json={"aprovado": True,
                                                                                  "observacoes": "Por telefone"})
    assert r.status_code == 200
    det = admin.get(f"/api/ordens/{os_id}").json()
    assert det["ordem"]["status"] == "aguardando_execucao"
    assert [o["status"] for o in det["orcamentos"]] == ["aprovado", "substituido"]

    for st in ("em_execucao", "em_revisao", "concluido", "aguardando_pagamento"):
        r = admin.post(f"/api/ordens/{os_id}/status", json={"status": st})
        assert r.status_code == 200, r.text

    # pagamento parcial: não pode entregar
    r = admin.post(f"/api/ordens/{os_id}/pagamentos", json={"valor": 50, "forma": "PIX"})
    assert r.status_code == 201 and Decimal(str(r.json()["saldo"])) == 150
    assert admin.post(f"/api/ordens/{os_id}/status", json={"status": "entregue"}).status_code == 409
    assert admin.post(f"/api/ordens/{os_id}/pagamentos", json={"valor": 500, "forma": "PIX"}).status_code == 422
    assert admin.post(f"/api/ordens/{os_id}/pagamentos", json={"valor": 10, "forma": "Cheque"}).status_code == 422
    r = admin.post(f"/api/ordens/{os_id}/pagamentos", json={"valor": 150, "forma": "Dinheiro"})
    assert r.status_code == 201
    o = admin.get(f"/api/ordens/{os_id}").json()["ordem"]
    assert o["status"] == "pronto_retirada" and Decimal(str(o["saldo"])) == 0
    assert admin.post(f"/api/ordens/{os_id}/status", json={"status": "entregue"}).status_code == 200
    # OS entregue não aceita alterações
    assert admin.post(f"/api/ordens/{os_id}/servicos", json={"descricao": "Extra", "valor": 1}).status_code == 409
    hist = admin.get(f"/api/ordens/{os_id}").json()["historico"]
    assert len(hist) >= 10
    # PDFs
    for tipo in ("os", "orcamento"):
        r = admin.get(f"/api/ordens/{os_id}/pdf", params={"tipo": tipo})
        assert r.status_code == 200 and r.content.startswith(b"%PDF")


def test_cancelamento_devolve_pecas_e_bloqueia_com_pagamento(admin, cenario):
    os_id = nova_os(admin, cenario, requer_aprovacao=False)
    admin.post(f"/api/ordens/{os_id}/pecas", json={"peca_id": cenario["peca_id"], "quantidade": 4})
    assert estoque(admin, cenario["peca_id"]) == 6
    admin.post(f"/api/ordens/{os_id}/pagamentos", json={"valor": 10, "forma": "PIX"})
    assert admin.post(f"/api/ordens/{os_id}/cancelar", json={"motivo": "Desistência"}).status_code == 409
    pag = admin.get(f"/api/ordens/{os_id}").json()["pagamentos"][0]
    assert admin.post(f"/api/ordens/{os_id}/pagamentos/{pag['id']}/estornar").status_code == 200
    assert admin.post(f"/api/ordens/{os_id}/pagamentos/{pag['id']}/estornar").status_code == 409
    assert admin.post(f"/api/ordens/{os_id}/cancelar", json={"motivo": "Desistência"}).status_code == 200
    assert estoque(admin, cenario["peca_id"]) == 10
    assert admin.get(f"/api/ordens/{os_id}").json()["ordem"]["status"] == "cancelado"


def test_mecanico_assume_servico_uma_unica_vez(admin, cenario):
    os_id = nova_os(admin, cenario)
    r = admin.post("/api/mecanicos", json={"nome": "Segundo Mec", "email": f"m2{unico().lower()}@teste.com",
                                           "especialidade": "Freios", "criar_acesso": True, "senha": "Mecanico1"})
    email2 = admin.get(f"/api/mecanicos/{r.json()['id']}").json()["mecanico"]["email"]
    m1, m2 = Cliente(), Cliente()
    m1.login(cenario["mecanico_email"], "Mecanico1")
    m2.login(email2, "Mecanico1")
    assert any(o["id"] == os_id for o in m1.get("/api/ordens/disponiveis").json())
    with ThreadPoolExecutor(2) as ex:
        codigos = sorted(ex.map(lambda c: c.post(f"/api/ordens/{os_id}/assumir").status_code, [m1, m2]))
    assert codigos == [200, 409]


def test_especialidade_e_acesso_do_mecanico(admin, cenario):
    os_id = nova_os(admin, cenario, especialidade_requerida="Motor")
    mec = Cliente()
    mec.login(cenario["mecanico_email"], "Mecanico1")
    assert mec.post(f"/api/ordens/{os_id}/assumir").status_code == 403
    admin.post(f"/api/ordens/{os_id}/atribuir", json={"mecanico_id": cenario["mecanico_id"]})
    # mecânico registra diagnóstico, serviço com horas e peças
    assert mec.put(f"/api/ordens/{os_id}/diagnostico", json={"diagnostico": "Junta do cabeçote"}).status_code == 200
    r = mec.post(f"/api/ordens/{os_id}/servicos", json={"descricao": "Troca de junta", "horas": 2, "valor": 0})
    assert r.status_code == 201
    assert Decimal(str(r.json()["totais"]["valor_mao_obra"])) == 200  # 2h x R$ 100
    assert mec.post(f"/api/ordens/{os_id}/pecas", json={"peca_id": cenario["peca_id"], "quantidade": 1}).status_code == 201
    # sem aprovação do orçamento ninguém entrega o carro; com saldo aberto também não
    assert mec.post(f"/api/ordens/{os_id}/status", json={"status": "entregue"}).status_code == 409
    # OS de outro mecânico: com a permissão padrão "Abrir e editar OS" ele consulta e edita;
    # sem a permissão, só consulta.
    outra = nova_os(admin, cenario)
    admin.post("/api/mecanicos", json={"nome": "Terceiro", "email": f"m3{unico().lower()}@teste.com",
                                       "especialidade": "Motor"})
    terceiro = admin.get("/api/mecanicos", params={"q": "Terceiro"}).json()["items"][0]["id"]
    admin.post(f"/api/ordens/{outra}/atribuir", json={"mecanico_id": terceiro})
    assert mec.get(f"/api/ordens/{outra}").status_code == 200
    assert mec.put(f"/api/ordens/{outra}/diagnostico", json={"diagnostico": "xxx"}).status_code == 200
    try:
        admin.put("/api/usuarios/permissoes", json={"permissoes": {"os_editar": False, "caixa_dia": False}})
        assert mec.get(f"/api/ordens/{outra}").status_code == 200
        assert mec.put(f"/api/ordens/{outra}/diagnostico", json={"diagnostico": "yyy"}).status_code == 403
        assert mec.post(f"/api/ordens/{os_id}/pagamentos", json={"valor": 1, "forma": "PIX"}).status_code == 403
    finally:
        admin.put("/api/usuarios/permissoes", json={"permissoes": {"os_editar": True, "caixa_dia": True}})
    painel = mec.get("/api/dashboard/mecanico").json()
    assert Decimal(str(painel["horas_trabalhadas"])) >= 2


def test_dashboard_financeiro_relatorios_e_auditoria(admin, cenario):
    os_id = nova_os(admin, cenario, requer_aprovacao=False, mecanico_id=cenario["mecanico_id"])
    admin.post(f"/api/ordens/{os_id}/servicos", json={"descricao": "Serviço", "valor": 300})
    admin.post(f"/api/ordens/{os_id}/status", json={"status": "concluido"})
    admin.post(f"/api/ordens/{os_id}/pagamentos", json={"valor": 300, "forma": "PIX"})
    admin.post("/api/financeiro/despesas", json={"descricao": "Luz", "categoria": "Contas", "valor": 100,
                                                 "data": "2026-01-10"})
    d = admin.get("/api/dashboard").json()
    assert d["totais"]["clientes"] >= 1 and len(d["graficos"]["faturamento_mensal"]) == 12
    assert Decimal(str(d["financeiro_mes"]["recebido"])) >= 300
    fin = admin.get("/api/financeiro/resumo").json()
    assert Decimal(str(fin["faturamento"])) >= 300
    for tipo in ("faturamento", "servicos", "ordens", "mecanicos", "clientes", "veiculos", "pecas", "estoque-baixo",
                 "receitas-despesas"):
        assert admin.get(f"/api/relatorios/{tipo}").status_code == 200, tipo
        assert admin.get(f"/api/relatorios/{tipo}", params={"formato": "pdf"}).content.startswith(b"%PDF")
        assert admin.get(f"/api/relatorios/{tipo}", params={"formato": "xlsx"}).content.startswith(b"PK")
    aud = admin.get("/api/sistema/auditoria", params={"q": "pagamento"}).json()
    assert aud["total"] >= 1 and aud["items"][0]["usuario_nome"]
    assert admin.get("/api/sistema/busca", params={"q": cenario["placa"]}).json()["veiculos"]
    assert isinstance(admin.get("/api/dashboard/notificacoes").json(), list)
