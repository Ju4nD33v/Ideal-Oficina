"""Portal do cliente: cada cliente vê apenas os próprios veículos, serviços, fotos,
orçamentos, pagamentos e mensagens. Custos, margens e dados internos nunca saem daqui."""
import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import Field

from backend import db
from backend.models import Base, DecisaoOrcamentoIn, MensagemIn
from backend.routers.atendimento import resposta_midia
from backend.security import Usuario, auditar, ip_de, somente_cliente
from backend.services.ordens import ETAPAS, carregar_para_alteracao, decidir_orcamento, etapa, label, saldo

router = APIRouter(prefix="/api/portal", tags=["Portal do cliente"])

CAMPOS_OS = ("o.id, o.numero, o.status, o.data_entrada, o.agendado_para, o.previsao_entrega, o.data_conclusao, "
             "o.data_entrega, o.km_entrada, o.problema_relatado, o.diagnostico, o.orcamento_status, o.valor_mao_obra, "
             "o.valor_pecas, o.valor_outros, o.desconto, o.valor_total, o.valor_pago, o.veiculo_id, "
             "v.placa, v.marca, v.modelo, v.ano_modelo, v.cor, m.nome AS mecanico_nome")
FROM_OS = ("FROM ordens_servico o JOIN veiculos v ON v.id = o.veiculo_id LEFT JOIN mecanicos m ON m.id = o.mecanico_id")


def _oficina():
    linhas = db.fetch_all("SELECT chave, valor FROM configuracoes WHERE chave IN "
                          "('oficina_nome','oficina_telefone','oficina_email','oficina_endereco',"
                          "'mensagem_boas_vindas','horario_funcionamento')")
    return {r["chave"].replace("oficina_", ""): r["valor"] for r in linhas}


def _enfeitar(o):
    o["status_nome"] = label(o["status"])
    o["etapa"] = etapa(o["status"])
    o["saldo"] = saldo(o)
    return o


def _linha_do_tempo(os_id: int, status_atual: str):
    """Horário em que cada etapa do passo a passo foi alcançada."""
    eventos = db.fetch_all("SELECT status_novo, criado_em FROM os_historico WHERE os_id = %s AND status_novo IS NOT NULL "
                           "ORDER BY criado_em, id", (os_id,))
    horarios = [None] * len(ETAPAS)
    for ev in eventos:
        alcance = etapa(ev["status_novo"])
        for i in range(alcance):
            if horarios[i] is None:
                horarios[i] = ev["criado_em"]
    atual = etapa(status_atual)
    return [{"nome": nome, "feito": i < atual, "atual": i == atual - 1, "em": horarios[i] if i < atual else None} for i, nome in enumerate(ETAPAS)]


def _ordem_do_cliente(os_id: int, usuario: Usuario):
    o = db.fetch_one(f"SELECT {CAMPOS_OS}, o.cliente_id {FROM_OS} WHERE o.id = %s", (os_id,))
    if not o or o["cliente_id"] != usuario.cliente_id:
        raise HTTPException(404, "Serviço não encontrado.")
    return o


def _orcamento_atual(os_id: int):
    orc = db.fetch_one("SELECT id, versao, status, valor_total, valor_aprovado, observacoes, diagnostico, criado_em, "
                       "decidido_em, decisao_obs, itens_json FROM orcamentos WHERE os_id = %s AND status <> 'substituido' "
                       "ORDER BY versao DESC LIMIT 1", (os_id,))
    if not orc:
        return None
    itens = json.loads(orc.pop("itens_json"))
    lista = []
    for s in itens.get("servicos", []):
        lista.append({"tipo": "servico", "id": s.get("id"), "descricao": s["descricao"],
                      "detalhe": f"Mão de obra · {s.get('horas') or 0} h" if s.get("tipo") == "mao_obra" else "Serviço",
                      "valor": s["valor"], "prioridade": s.get("prioridade") or "recomendado"})
    for p in itens.get("pecas", []):
        lista.append({"tipo": "peca", "id": p.get("id"), "descricao": p["nome"],
                      "detalhe": f"Peça · {p['quantidade']} un.", "valor": p["total"],
                      "prioridade": p.get("prioridade") or "recomendado"})
    ordem_prioridade = {"urgente": 0, "recomendado": 1, "opcional": 2}
    lista.sort(key=lambda i: ordem_prioridade.get(i["prioridade"], 1))
    orc["itens"] = lista
    return orc


# ---------------------------------------------------------------------- início
@router.get("/inicio")
def inicio(usuario: Usuario = Depends(somente_cliente)):
    cliente = db.fetch_one("SELECT id, nome, telefone, email FROM clientes WHERE id = %s", (usuario.cliente_id,))
    veiculos = db.fetch_all("SELECT id, placa, marca, modelo, ano_modelo, cor, quilometragem FROM veiculos "
                            "WHERE cliente_id = %s AND ativo = 1 ORDER BY modelo", (usuario.cliente_id,))
    ativas = [_enfeitar(o) for o in db.fetch_all(
        f"SELECT {CAMPOS_OS} {FROM_OS} WHERE o.cliente_id = %s AND o.status NOT IN ('entregue','cancelado') "
        "ORDER BY o.data_entrada DESC", (usuario.cliente_id,))]
    for o in ativas:
        o["linha_do_tempo"] = _linha_do_tempo(o["id"], o["status"])
        o["precisa_decisao"] = o["orcamento_status"] == "pendente"
    novas = db.scalar("SELECT COUNT(*) FROM os_mensagens mg JOIN ordens_servico o ON o.id = mg.os_id "
                      "WHERE o.cliente_id = %s AND mg.autor = 'oficina' AND mg.lida = 0", (usuario.cliente_id,))
    pendente = db.scalar("SELECT COALESCE(SUM(valor_total - valor_pago),0) FROM ordens_servico WHERE cliente_id = %s "
                         "AND status NOT IN ('cancelado') AND valor_total > valor_pago", (usuario.cliente_id,))
    return {"cliente": cliente, "veiculos": veiculos, "ativas": ativas, "mensagens_novas": novas,
            "saldo_pendente": pendente, "oficina": _oficina()}


# ---------------------------------------------------------------------- serviços
@router.get("/ordens")
def ordens(usuario: Usuario = Depends(somente_cliente)):
    return [_enfeitar(o) for o in db.fetch_all(
        f"SELECT {CAMPOS_OS} {FROM_OS} WHERE o.cliente_id = %s ORDER BY o.data_entrada DESC LIMIT 200",
        (usuario.cliente_id,))]


@router.get("/ordens/{os_id}")
def ordem(os_id: int, usuario: Usuario = Depends(somente_cliente)):
    o = _enfeitar(_ordem_do_cliente(os_id, usuario))
    o.pop("cliente_id", None)
    servicos = db.fetch_all("SELECT id, descricao, tipo, horas, valor, executado, prioridade FROM os_servicos "
                            "WHERE os_id = %s ORDER BY id", (os_id,))
    pecas = db.fetch_all("SELECT op.id, p.nome, op.quantidade, op.preco_unitario, op.total, op.prioridade "
                         "FROM os_pecas op JOIN pecas p ON p.id = op.peca_id WHERE op.os_id = %s ORDER BY op.id", (os_id,))
    inspecao = db.fetch_all("SELECT item, condicao, observacao, usuario_nome, criado_em FROM os_inspecao "
                            "WHERE os_id = %s ORDER BY ordem, id", (os_id,))
    midias = db.fetch_all("SELECT id, tipo, legenda, criado_em FROM os_midias WHERE os_id = %s ORDER BY id", (os_id,))
    pagamentos = db.fetch_all("SELECT id, valor, forma, data_pagamento FROM pagamentos WHERE os_id = %s "
                              "AND estornado = 0 ORDER BY data_pagamento, id", (os_id,))
    novas = db.scalar("SELECT COUNT(*) FROM os_mensagens WHERE os_id = %s AND autor = 'oficina' AND lida = 0", (os_id,))
    return {"ordem": o, "linha_do_tempo": _linha_do_tempo(os_id, o["status"]), "servicos": servicos, "pecas": pecas,
            "inspecao": inspecao, "midias": midias, "orcamento": _orcamento_atual(os_id), "pagamentos": pagamentos,
            "mensagens_novas": novas, "oficina": _oficina()}


@router.post("/ordens/{os_id}/orcamento/{orc_id}/decisao")
def decidir(os_id: int, orc_id: int, dados: DecisaoOrcamentoIn, request: Request,
            usuario: Usuario = Depends(somente_cliente)):
    _ordem_do_cliente(os_id, usuario)
    with db.transaction() as cur:
        ordem_db = carregar_para_alteracao(cur, os_id)
        if ordem_db["status"] in ("entregue", "cancelado"):
            raise HTTPException(409, "Este serviço já foi encerrado.")
        cur.execute("SELECT * FROM orcamentos WHERE id = %s AND os_id = %s FOR UPDATE", (orc_id, os_id))
        orc = cur.fetchone()
        if not orc:
            raise HTTPException(404, "Orçamento não encontrado.")
        texto = decidir_orcamento(cur, ordem_db, orc, dados.aprovado, dados.itens, usuario, None, dados.observacoes,
                                  origem="cliente")
        auditar(cur, usuario, f"orcamento_{ordem_db['orcamento_status']}", "ordem", os_id,
                f"{ordem_db['numero']}: {texto}", ip_de(request))
    aprovado = ordem_db["orcamento_status"] == "aprovado"
    return {"message": "Obrigado! Sua aprovação foi enviada à oficina." if aprovado
            else "Tudo certo. Avisamos a oficina que você não aprovou o orçamento agora.", "aprovado": aprovado}


@router.get("/ordens/{os_id}/pdf")
def pdf(os_id: int, tipo: str = Query("orcamento", pattern="^(os|orcamento)$"), usuario: Usuario = Depends(somente_cliente)):
    from backend.routers.ordens import obter_detalhe, resposta_pdf
    _ordem_do_cliente(os_id, usuario)
    dados = obter_detalhe(os_id, usuario)
    dados["orcamentos"] = [o for o in dados["orcamentos"] if o["status"] != "substituido"]
    return resposta_pdf(dados, tipo, 0)


@router.get("/midias/{mid}")
def midia(mid: int, usuario: Usuario = Depends(somente_cliente)):
    return resposta_midia(mid, usuario.cliente_id)


# ---------------------------------------------------------------------- mensagens
@router.get("/ordens/{os_id}/mensagens")
def mensagens(os_id: int, usuario: Usuario = Depends(somente_cliente)):
    _ordem_do_cliente(os_id, usuario)
    db.execute("UPDATE os_mensagens SET lida = 1 WHERE os_id = %s AND autor = 'oficina' AND lida = 0", (os_id,))
    return db.fetch_all("SELECT id, autor, usuario_nome, texto, criado_em FROM os_mensagens WHERE os_id = %s "
                        "ORDER BY criado_em, id", (os_id,))


@router.post("/ordens/{os_id}/mensagens", status_code=201)
def enviar_mensagem(os_id: int, dados: MensagemIn, usuario: Usuario = Depends(somente_cliente)):
    _ordem_do_cliente(os_id, usuario)
    texto = dados.texto.strip()
    if not texto:
        raise HTTPException(422, "Escreva a mensagem.")
    db.execute("INSERT INTO os_mensagens (os_id, autor, usuario_id, usuario_nome, texto) VALUES (%s,'cliente',%s,%s,%s)",
               (os_id, usuario.id, usuario.nome, texto))
    return {"message": "Mensagem enviada à oficina."}


# ---------------------------------------------------------------------- pagamentos
@router.get("/pagamentos")
def pagamentos(usuario: Usuario = Depends(somente_cliente)):
    pagos = db.fetch_all(
        "SELECT p.id, p.valor, p.forma, p.data_pagamento, o.id AS os_id, o.numero, v.placa, v.modelo "
        "FROM pagamentos p JOIN ordens_servico o ON o.id = p.os_id JOIN veiculos v ON v.id = o.veiculo_id "
        "WHERE o.cliente_id = %s AND p.estornado = 0 ORDER BY p.data_pagamento DESC, p.id DESC", (usuario.cliente_id,))
    abertos = db.fetch_all(
        "SELECT o.id AS os_id, o.numero, o.status, o.valor_total, o.valor_pago, (o.valor_total - o.valor_pago) AS saldo, "
        "v.placa, v.modelo FROM ordens_servico o JOIN veiculos v ON v.id = o.veiculo_id WHERE o.cliente_id = %s "
        "AND o.status NOT IN ('cancelado') AND o.valor_total > o.valor_pago "
        "AND o.orcamento_status IN ('aprovado','nao_gerado') ORDER BY o.data_entrada", (usuario.cliente_id,))
    return {"pagamentos": pagos, "em_aberto": abertos,
            "total_pago": sum(p["valor"] for p in pagos), "total_aberto": sum(a["saldo"] for a in abertos)}


# ---------------------------------------------------------------------- perfil
class PerfilClienteIn(Base):
    telefone: str = Field(min_length=8, max_length=30)
    endereco: Optional[str] = Field(default=None, max_length=255)


@router.get("/perfil")
def perfil(usuario: Usuario = Depends(somente_cliente)):
    return db.fetch_one("SELECT nome, telefone, email, endereco, cpf_cnpj FROM clientes WHERE id = %s",
                        (usuario.cliente_id,))


@router.put("/perfil")
def atualizar_perfil(dados: PerfilClienteIn, request: Request, usuario: Usuario = Depends(somente_cliente)):
    import re
    if len(re.sub(r"\D", "", dados.telefone)) < 10:
        raise HTTPException(422, "Telefone: informe um telefone válido com DDD.")
    with db.transaction() as cur:
        cur.execute("UPDATE clientes SET telefone = %s, endereco = %s WHERE id = %s",
                    (dados.telefone.strip(), (dados.endereco or "").strip() or None, usuario.cliente_id))
        auditar(cur, usuario, "cliente_perfil", "cliente", usuario.cliente_id,
                "Cliente atualizou telefone/endereço pelo portal.", ip_de(request))
    return {"message": "Dados atualizados."}
