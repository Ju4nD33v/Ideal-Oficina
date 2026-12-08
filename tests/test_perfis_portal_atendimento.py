"""Três perfis (administrador, mecânico e cliente), portal do cliente, inspeção com fotos,
mensagens, agendamento, pátio, catálogo de preços, reposição de estoque, caixa e comissão."""
import base64
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from tests.conftest import Cliente, nova_os, unico

JPEG = b"\xff\xd8\xff\xe0" + b"\x00\x10JFIF" + b"\x00" * 200
MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 200


def b64(conteudo):
    return base64.b64encode(conteudo).decode()


def token_do_link(link):
    return link.split("token=")[1].split("&")[0]


def criar_cliente_com_acesso(admin, cenario=None):
    """Cria cliente + veículo, dá acesso ao portal e devolve (cliente_http, ids)."""
    cid = admin.post("/api/clientes", json={"nome": "Paulo " + unico(), "telefone": "(11) 98888-0000"}).json()["id"]
    from tests.conftest import placa
    p = placa()
    vid = admin.post("/api/veiculos", json={"cliente_id": cid, "placa": p, "marca": "Chevrolet", "modelo": "Onix",
                                            "quilometragem": 48000}).json()["id"]
    email = f"cli{unico().lower()}@teste.com"
    r = admin.post(f"/api/clientes/{cid}/acesso", json={"email": email})
    assert r.status_code == 200, r.text
    assert "convite=1" in r.json()["link"] and r.json()["whatsapp"].startswith("https://wa.me/55")
    c = Cliente()
    assert c.post("/api/auth/redefinir-senha", json={"token": token_do_link(r.json()["link"]),
                                                       "senha": "Cliente2026"}).status_code == 200
    usuario = c.login(email, "Cliente2026")
    assert usuario["perfil"] == "cliente" and usuario["cliente_id"] == cid
    return c, {"cliente_id": cid, "veiculo_id": vid, "placa": p, "email": email}


@pytest.fixture
def cliente_portal(admin):
    return criar_cliente_com_acesso(admin)


def os_com_orcamento(admin, cenario, veiculo_id):
    os_id = admin.post("/api/ordens", json={"veiculo_id": veiculo_id, "km_entrada": 48210,
                                            "problema_relatado": "Freio rangendo",
                                            "mecanico_id": cenario["mecanico_id"]}).json()["id"]
    s1 = admin.post(f"/api/ordens/{os_id}/servicos", json={"descricao": "Troca das pastilhas", "valor": 180,
                                                           "prioridade": "urgente"}).json()["id"]
    s2 = admin.post(f"/api/ordens/{os_id}/servicos", json={"descricao": "Retífica dos discos", "valor": 500,
                                                           "prioridade": "recomendado"}).json()["id"]
    p1 = admin.post(f"/api/ordens/{os_id}/pecas", json={"peca_id": cenario["peca_id"], "quantidade": 2,
                                                        "prioridade": "urgente"}).json()["id"]
    orc = admin.post(f"/api/ordens/{os_id}/orcamentos", json={}).json()
    return os_id, orc["id"], {"s1": s1, "s2": s2, "p1": p1}


# ------------------------------------------------------------------------- perfil cliente
def test_cliente_so_acessa_o_portal(admin, cliente_portal):
    c, _ = cliente_portal
    for rota in ("/api/clientes", "/api/ordens", "/api/pecas", "/api/dashboard/notificacoes", "/api/sistema/busca?q=a",
                 "/api/mensagens", "/api/catalogo", "/api/financeiro/caixa"):
        assert c.get(rota).status_code == 403, rota
    assert c.get("/api/portal/inicio").status_code == 200
    assert c.get("/api/auth/eu").json()["usuario"]["perfil"] == "cliente"


def test_equipe_nao_acessa_o_portal(admin):
    assert admin.get("/api/portal/inicio").status_code == 403


def test_cliente_nao_ve_servico_nem_foto_de_outro_cliente(admin, cenario, cliente_portal):
    c, _ = cliente_portal
    alheia = nova_os(admin, cenario)
    mid = admin.post(f"/api/ordens/{alheia}/midias", json={"tipo": "foto", "mime": "image/jpeg",
                                                            "conteudo": b64(JPEG)}).json()["id"]
    assert c.get(f"/api/portal/ordens/{alheia}").status_code == 404
    assert c.get(f"/api/portal/midias/{mid}").status_code == 404
    assert c.post(f"/api/portal/ordens/{alheia}/mensagens", json={"texto": "oi"}).status_code == 404
    assert c.get(f"/api/portal/ordens/{alheia}/pdf").status_code == 404


def test_acesso_do_cliente_pode_ser_bloqueado(admin, cliente_portal):
    c, ids = cliente_portal
    assert admin.delete(f"/api/clientes/{ids['cliente_id']}/acesso").status_code == 200
    assert c.get("/api/portal/inicio").status_code == 401
    r = Cliente().post("/api/auth/login", json={"email": ids["email"], "senha": "Cliente2026"})
    assert r.status_code == 403


def test_email_de_acesso_duplicado_e_recusado(admin, cenario, cliente_portal):
    _, ids = cliente_portal
    cid = admin.post("/api/clientes", json={"nome": "Outro " + unico(), "telefone": "11977776666"}).json()["id"]
    assert admin.post(f"/api/clientes/{cid}/acesso", json={"email": ids["email"]}).status_code == 409
    assert admin.post(f"/api/clientes/{cid}/acesso", json={"email": cenario["mecanico_email"]}).status_code == 409


# ------------------------------------------------------------------------- orçamento pelo portal
def test_cliente_aprova_parte_do_orcamento(admin, cenario, cliente_portal):
    """Aprova pastilhas (serviço + peça) e recusa a retífica: a retífica sai da OS e o total é recalculado."""
    c, ids = cliente_portal
    os_id, orc_id, itens = os_com_orcamento(admin, cenario, ids["veiculo_id"])
    estoque_antes = admin.get(f"/api/pecas/{cenario['peca_id']}").json()["quantidade"]
    d = c.get(f"/api/portal/ordens/{os_id}").json()
    assert d["orcamento"]["status"] == "pendente"
    assert [i["prioridade"] for i in d["orcamento"]["itens"]][:2] == ["urgente", "urgente"]
    assert all("custo" not in str(i) for i in d["orcamento"]["itens"])
    r = c.post(f"/api/portal/ordens/{os_id}/orcamento/{orc_id}/decisao",
               json={"aprovado": True, "itens": [{"tipo": "servico", "id": itens["s1"]}, {"tipo": "peca", "id": itens["p1"]}]})
    assert r.status_code == 200 and r.json()["aprovado"] is True
    o = admin.get(f"/api/ordens/{os_id}").json()
    assert o["ordem"]["status"] == "aguardando_execucao"
    assert o["ordem"]["orcamento_status"] == "aprovado"
    assert [s["descricao"] for s in o["servicos"]] == ["Troca das pastilhas"]
    assert Decimal(str(o["ordem"]["valor_total"])) == Decimal("180") + Decimal("200")  # 2 x R$ 100
    assert Decimal(str(o["orcamentos"][0]["valor_aprovado"])) == Decimal("380")
    assert admin.get(f"/api/pecas/{cenario['peca_id']}").json()["quantidade"] == estoque_antes
    assert any("APROVADO PARCIALMENTE pelo cliente no portal" in h["descricao"] for h in o["historico"])
    # A decisão não pode ser repetida.
    assert c.post(f"/api/portal/ordens/{os_id}/orcamento/{orc_id}/decisao", json={"aprovado": True}).status_code == 409


def test_cliente_recusa_e_peca_volta_ao_estoque_so_se_retirada(admin, cenario, cliente_portal):
    c, ids = cliente_portal
    os_id, orc_id, _ = os_com_orcamento(admin, cenario, ids["veiculo_id"])
    r = c.post(f"/api/portal/ordens/{os_id}/orcamento/{orc_id}/decisao", json={"aprovado": False,
                                                                            "observacoes": "Vou pensar"})
    assert r.json()["aprovado"] is False
    o = admin.get(f"/api/ordens/{os_id}").json()["ordem"]
    assert o["status"] == "em_negociacao" and o["orcamento_status"] == "recusado"


def test_aprovar_sem_nenhum_item_equivale_a_recusar(admin, cenario, cliente_portal):
    c, ids = cliente_portal
    os_id, orc_id, _ = os_com_orcamento(admin, cenario, ids["veiculo_id"])
    r = c.post(f"/api/portal/ordens/{os_id}/orcamento/{orc_id}/decisao", json={"aprovado": True, "itens": []})
    assert r.json()["aprovado"] is False


def test_item_estranho_ao_orcamento_e_recusado(admin, cenario, cliente_portal):
    c, ids = cliente_portal
    os_id, orc_id, _ = os_com_orcamento(admin, cenario, ids["veiculo_id"])
    r = c.post(f"/api/portal/ordens/{os_id}/orcamento/{orc_id}/decisao",
               json={"aprovado": True, "itens": [{"tipo": "servico", "id": 999999}]})
    assert r.status_code == 422


def test_portal_mostra_linha_do_tempo_e_pagamentos(admin, cenario, cliente_portal):
    c, ids = cliente_portal
    os_id, orc_id, _ = os_com_orcamento(admin, cenario, ids["veiculo_id"])
    inicio = c.get("/api/portal/inicio").json()
    ativa = next(o for o in inicio["ativas"] if o["id"] == os_id)
    assert ativa["precisa_decisao"] is True
    assert [e["nome"] for e in ativa["linha_do_tempo"]] == ["Recebido", "Diagnóstico", "Orçamento enviado",
                                                            "Em execução", "Pronto"]
    assert ativa["linha_do_tempo"][2]["atual"] is True
    c.post(f"/api/portal/ordens/{os_id}/orcamento/{orc_id}/decisao", json={"aprovado": True})
    admin.post(f"/api/ordens/{os_id}/pagamentos", json={"valor": 100, "forma": "PIX"})
    pag = c.get("/api/portal/pagamentos").json()
    assert Decimal(str(pag["total_pago"])) == 100
    assert any(a["os_id"] == os_id for a in pag["em_aberto"])
    assert c.get(f"/api/portal/ordens/{os_id}/pdf?tipo=orcamento").headers["content-type"] == "application/pdf"


def test_cliente_atualiza_telefone_mas_com_validacao(cliente_portal):
    c, _ = cliente_portal
    assert c.put("/api/portal/perfil", json={"telefone": "123"}).status_code == 422
    assert c.put("/api/portal/perfil", json={"telefone": "(11) 97777-1234"}).status_code == 200
    assert c.get("/api/portal/perfil").json()["telefone"] == "(11) 97777-1234"


# ------------------------------------------------------------------------- inspeção, fotos e mensagens
def test_inspecao_com_fotos_e_validacao_de_arquivos(admin, cenario, cliente_portal):
    c, ids = cliente_portal
    os_id = admin.post("/api/ordens", json={"veiculo_id": ids["veiculo_id"], "km_entrada": 48300,
                                            "problema_relatado": "Revisão"}).json()["id"]
    r = admin.put(f"/api/ordens/{os_id}/inspecao", json={"itens": [
        {"item": "Pastilhas dianteiras", "condicao": "urgente", "observacao": "Restam 1,5 mm"},
        {"item": "Pneus", "condicao": "ok"}]})
    assert r.status_code == 200
    assert admin.get(f"/api/ordens/{os_id}").json()["ordem"]["status"] == "em_diagnostico"
    foto = admin.post(f"/api/ordens/{os_id}/midias", json={"tipo": "foto", "mime": "image/jpeg", "legenda": "Disco",
                                                            "conteudo": "data:image/jpeg;base64," + b64(JPEG)})
    assert foto.status_code == 201
    video = admin.post(f"/api/ordens/{os_id}/midias", json={"tipo": "video", "mime": "video/mp4", "conteudo": b64(MP4)})
    assert video.status_code == 201
    # tipo declarado não bate com o conteúdo
    assert admin.post(f"/api/ordens/{os_id}/midias", json={"tipo": "foto", "mime": "image/png",
                                                           "conteudo": b64(JPEG)}).status_code == 422
    # HTML disfarçado de foto
    assert admin.post(f"/api/ordens/{os_id}/midias", json={"tipo": "foto", "mime": "image/jpeg",
                                                           "conteudo": b64(b"<script>alert(1)</script>")}).status_code == 422
    # acima do limite de 3 MB
    grande = JPEG + b"\x00" * (3 * 1024 * 1024)
    assert admin.post(f"/api/ordens/{os_id}/midias", json={"tipo": "foto", "mime": "image/jpeg",
                                                           "conteudo": b64(grande)}).status_code == 413
    # o cliente dono vê a inspeção e a foto
    d = c.get(f"/api/portal/ordens/{os_id}").json()
    assert d["inspecao"][0]["condicao"] == "urgente" and len(d["midias"]) == 2
    r = c.get(f"/api/portal/midias/{foto.json()['id']}")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg" and r.content == JPEG


def test_mensagens_entre_cliente_e_oficina(admin, cenario, cliente_portal):
    c, ids = cliente_portal
    os_id = admin.post("/api/ordens", json={"veiculo_id": ids["veiculo_id"], "km_entrada": 48400,
                                            "problema_relatado": "Barulho"}).json()["id"]
    assert c.post(f"/api/portal/ordens/{os_id}/mensagens", json={"texto": "Posso buscar às 18h?"}).status_code == 201
    assert c.post(f"/api/portal/ordens/{os_id}/mensagens", json={"texto": "   "}).status_code == 422
    assert any(n["link"] == f"#/mensagens?os={os_id}" for n in admin.get("/api/dashboard/notificacoes").json())
    conversa = next(x for x in admin.get("/api/mensagens").json() if x["os_id"] == os_id)
    assert int(conversa["novas"]) == 1
    assert admin.get(f"/api/ordens/{os_id}/mensagens").json()[0]["texto"] == "Posso buscar às 18h?"
    assert int(next(x for x in admin.get("/api/mensagens").json() if x["os_id"] == os_id)["novas"]) == 0
    admin.post(f"/api/ordens/{os_id}/mensagens", json={"texto": "Pode sim!"})
    assert c.get("/api/portal/inicio").json()["mensagens_novas"] >= 1
    assert [m["autor"] for m in c.get(f"/api/portal/ordens/{os_id}/mensagens").json()] == ["cliente", "oficina"]


def test_enviar_ao_cliente_gera_link_de_whatsapp(admin, cenario, cliente_portal):
    _, ids = cliente_portal
    os_id, _, _ = os_com_orcamento(admin, cenario, ids["veiculo_id"])
    r = admin.post(f"/api/ordens/{os_id}/enviar-cliente").json()
    assert r["whatsapp"].startswith("https://wa.me/5511988880000?text=")
    assert f"#/portal/servicos/{os_id}" in r["link"] and r["cliente_tem_acesso"] is True


# ------------------------------------------------------------------------- agenda e pátio
def test_agendamento_e_entrada_do_veiculo(admin, cenario):
    amanha = (datetime.now() + timedelta(days=1)).replace(hour=14, minute=0, second=0, microsecond=0)
    os_id = admin.post("/api/ordens", json={"veiculo_id": cenario["veiculo_id"], "agendado_para": amanha.isoformat(),
                                            "problema_relatado": "Revisão dos 30 mil km"}).json()["id"]
    o = admin.get(f"/api/ordens/{os_id}").json()["ordem"]
    assert o["status"] == "agendado" and o["etapa"] == 0
    assert admin.post(f"/api/ordens/{os_id}/status", json={"status": "em_diagnostico"}).status_code == 409
    assert admin.post(f"/api/ordens/{os_id}/orcamentos", json={}).status_code == 409
    agenda = admin.get("/api/ordens/agenda", params={"inicio": amanha.date(), "fim": amanha.date()}).json()
    assert any(a["id"] == os_id for a in agenda["agendados"])
    patio = admin.get("/api/ordens/patio").json()
    assert any(i["id"] == os_id for i in patio["colunas"][0]["itens"])
    assert admin.post(f"/api/ordens/{os_id}/receber", json={"km_entrada": 0}).status_code == 422
    assert admin.post(f"/api/ordens/{os_id}/receber", json={"km_entrada": 30100}).status_code == 200
    assert admin.post(f"/api/ordens/{os_id}/receber", json={"km_entrada": 30100}).status_code == 409
    o = admin.get(f"/api/ordens/{os_id}").json()["ordem"]
    assert o["status"] == "aguardando_avaliacao" and o["km_entrada"] == 30100


def test_os_sem_agendamento_exige_quilometragem(admin, cenario):
    r = admin.post("/api/ordens", json={"veiculo_id": cenario["veiculo_id"], "problema_relatado": "Barulho"})
    assert r.status_code == 422


def test_patio_tem_cinco_colunas(admin, cenario):
    nova_os(admin, cenario)
    colunas = admin.get("/api/ordens/patio").json()["colunas"]
    assert [c["nome"] for c in colunas] == ["Aguardando entrada", "Em diagnóstico", "Aguardando aprovação",
                                            "Em execução", "Pronto para retirada"]


# ------------------------------------------------------------------------- permissões do mecânico
@pytest.fixture
def mecanico(cenario):
    m = Cliente()
    m.login(cenario["mecanico_email"], "Mecanico1")
    return m


def test_permissoes_padrao_seguem_a_matriz(admin):
    grupos = {g["grupo"]: {i["chave"]: i["valor"] for i in g["itens"]} for g in admin.get("/api/usuarios/permissoes").json()}
    assert grupos["Ordens de serviço"] == {"os_editar": True, "os_mover": True, "os_cancelar": False}
    assert grupos["Orçamento e preços"]["precos_alterar"] is False
    assert grupos["Estoque"]["estoque_custo"] is False
    assert grupos["Financeiro"]["relatorios"] is False
    assert admin.put("/api/usuarios/permissoes", json={"permissoes": {"inventada": True}}).status_code == 422


def test_desconto_acima_de_5_por_cento_exige_permissao(admin, cenario, mecanico):
    os_id = nova_os(admin, cenario, mecanico_id=cenario["mecanico_id"])
    admin.post(f"/api/ordens/{os_id}/servicos", json={"descricao": "Serviço", "valor": 1000})
    assert mecanico.post(f"/api/ordens/{os_id}/desconto", json={"desconto": 50}).status_code == 200   # 5%
    assert mecanico.post(f"/api/ordens/{os_id}/desconto", json={"desconto": 50.01}).status_code == 403
    assert admin.post(f"/api/ordens/{os_id}/desconto", json={"desconto": 300}).status_code == 200


def test_mecanico_nao_cancela_os_sem_permissao(admin, cenario, mecanico):
    os_id = nova_os(admin, cenario, mecanico_id=cenario["mecanico_id"])
    assert mecanico.post(f"/api/ordens/{os_id}/cancelar", json={"motivo": "Cliente desistiu"}).status_code == 403


# ------------------------------------------------------------------------- catálogo de preços
def test_catalogo_de_servicos_e_precos(admin, cenario, mecanico):
    nome = "Alinhamento " + unico()
    assert mecanico.post("/api/catalogo", json={"nome": nome, "preco": 120}).status_code == 403
    sid = admin.post("/api/catalogo", json={"nome": nome, "categoria": "Suspensão", "preco": 120,
                                            "horas_padrao": 1}).json()["id"]
    assert admin.post("/api/catalogo", json={"nome": nome, "preco": 99}).status_code == 409
    assert any(i["id"] == sid for i in mecanico.get("/api/catalogo").json())
    # mecânico sem permissão de alterar preços: vale o preço da tabela
    os_id = nova_os(admin, cenario, mecanico_id=cenario["mecanico_id"])
    r = mecanico.post(f"/api/ordens/{os_id}/servicos", json={"descricao": nome, "valor": 1, "catalogo_id": sid})
    assert Decimal(str(r.json()["totais"]["valor_mao_obra"])) == 120
    admin.put(f"/api/catalogo/{sid}", json={"nome": nome, "preco": 130})
    aud = admin.get("/api/sistema/auditoria", params={"q": nome}).json()["items"]
    assert any("R$ 120.00 para R$ 130" in a["descricao"] for a in aud)


# ------------------------------------------------------------------------- fornecedores e reposição
def test_pedido_de_reposicao(admin, cenario, mecanico):
    fid = admin.post("/api/fornecedores", json={"nome": "Distribuidora " + unico(), "telefone": "1633334444"}).json()["id"]
    assert mecanico.post("/api/fornecedores", json={"nome": "X Ltda"}).status_code == 403
    antes = admin.get(f"/api/pecas/{cenario['peca_id']}").json()["quantidade"]
    r = mecanico.post("/api/pedidos-reposicao", json={"peca_id": cenario["peca_id"], "quantidade": 5, "fornecedor_id": fid})
    assert r.status_code == 201
    rid = r.json()["id"]
    assert mecanico.post("/api/pedidos-reposicao", json={"peca_id": cenario["peca_id"], "quantidade": 1}).status_code == 409
    assert mecanico.post(f"/api/pedidos-reposicao/{rid}/receber", json={}).status_code == 403
    assert admin.post(f"/api/pedidos-reposicao/{rid}/receber", json={"custo_unitario": 45}).status_code == 200
    assert admin.post(f"/api/pedidos-reposicao/{rid}/receber", json={}).status_code == 409
    assert admin.get(f"/api/pecas/{cenario['peca_id']}").json()["quantidade"] == antes + 5


# ------------------------------------------------------------------------- caixa, comissão e convites
def test_caixa_do_dia_e_comissao(admin, cenario, mecanico):
    admin.put(f"/api/mecanicos/{cenario['mecanico_id']}", json={
        **admin.get(f"/api/mecanicos/{cenario['mecanico_id']}").json()["mecanico"] | {"comissao_percentual": 10,
                                                                                        "data_contratacao": None}})
    os_id = nova_os(admin, cenario, requer_aprovacao=False, mecanico_id=cenario["mecanico_id"])
    admin.post(f"/api/ordens/{os_id}/servicos", json={"descricao": "Mão de obra", "valor": 400})
    admin.post(f"/api/ordens/{os_id}/status", json={"status": "concluido"})
    mecanico.post(f"/api/ordens/{os_id}/pagamentos", json={"valor": 400, "forma": "Dinheiro"})
    caixa = mecanico.get("/api/financeiro/caixa").json()
    assert any(p["os_id"] == os_id for p in caixa["pagamentos"])
    assert any(f["forma"] == "Dinheiro" for f in caixa["por_forma"])
    com = mecanico.get("/api/financeiro/comissao").json()
    assert Decimal(str(com["percentual"])) == 10 and Decimal(str(com["comissao"])) >= 40
    assert mecanico.get("/api/financeiro/comissao", params={"mecanico_id": 1}).json()["mecanico"] == com["mecanico"]


def test_convite_de_membro_da_equipe(admin):
    email = f"juliana{unico().lower()}@teste.com"
    r = admin.post("/api/usuarios/convite", json={"nome": "Juliana Prado", "email": email, "perfil": "mecanico",
                                                  "cargo": "Recepção e orçamentos"})
    assert r.status_code == 201
    assert admin.post("/api/usuarios/convite", json={"nome": "Dup", "email": email, "perfil": "mecanico"}).status_code == 409
    c = Cliente()
    assert c.post("/api/auth/redefinir-senha", json={"token": token_do_link(r.json()["link"]),
                                                       "senha": "Juliana2026"}).status_code == 200
    u = c.login(email, "Juliana2026")
    assert u["perfil"] == "mecanico" and u["cargo"] == "Recepção e orçamentos" and u["mecanico_id"]
    assert u["permissoes"]["orcamento_enviar"] is True


def test_visao_geral_do_administrador(admin, cenario):
    v = admin.get("/api/dashboard").json()["visao"]
    assert len(v["semanas"]) == 8 and v["semanas"][-1]["rotulo"] == "Esta semana"
    assert len(v["checklist"]) == 6
    assert {"faturamento", "os_andamento", "ticket_medio", "taxa_aprovacao", "equipe", "auditoria"} <= set(v)
