"""Fornecedores e pedidos de reposição de peças."""
from fastapi import APIRouter, Depends, HTTPException, Query, Request

from backend import db
from backend.models import FornecedorIn, PedidoReposicaoIn, ReceberPedidoIn
from backend.security import Usuario, auditar, com_permissao, equipe, ip_de, somente_admin
from backend.services import estoque

router = APIRouter(tags=["Fornecedores"])


# ------------------------------------------------------------------ fornecedores
@router.get("/api/fornecedores")
def listar(situacao: str = Query("ativos", pattern="^(ativos|inativos|todos)$"), _: Usuario = Depends(equipe)):
    where = "" if situacao == "todos" else f"WHERE f.ativo = {1 if situacao == 'ativos' else 0}"
    return db.fetch_all(
        "SELECT f.*, (SELECT COUNT(*) FROM pecas p WHERE p.fornecedor_id = f.id) AS qtd_pecas, "
        "(SELECT COUNT(*) FROM pedidos_reposicao r WHERE r.fornecedor_id = f.id AND r.status = 'pendente') "
        f"AS pedidos_pendentes FROM fornecedores f {where} ORDER BY f.nome")


@router.post("/api/fornecedores", status_code=201)
def criar(dados: FornecedorIn, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        cur.execute("INSERT INTO fornecedores (nome, cnpj, contato, telefone, email, observacoes, ativo) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                    (dados.nome.strip(), dados.cnpj, dados.contato, dados.telefone, dados.email, dados.observacoes,
                     dados.ativo))
        fid = cur.lastrowid
        auditar(cur, admin, "fornecedor_criado", "fornecedor", fid, f"Fornecedor {dados.nome} cadastrado.",
                ip_de(request))
    return {"id": fid, "message": "Fornecedor cadastrado com sucesso."}


@router.put("/api/fornecedores/{fid}")
def atualizar(fid: int, dados: FornecedorIn, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        cur.execute("UPDATE fornecedores SET nome=%s, cnpj=%s, contato=%s, telefone=%s, email=%s, observacoes=%s, "
                    "ativo=%s WHERE id=%s",
                    (dados.nome.strip(), dados.cnpj, dados.contato, dados.telefone, dados.email, dados.observacoes,
                     dados.ativo, fid))
        if cur.rowcount == 0 and not db.fetch_one("SELECT id FROM fornecedores WHERE id = %s", (fid,)):
            raise HTTPException(404, "Fornecedor não encontrado.")
        auditar(cur, admin, "fornecedor_alterado", "fornecedor", fid, f"Fornecedor {dados.nome} atualizado.",
                ip_de(request))
    return {"message": "Fornecedor atualizado."}


# ------------------------------------------------------------------ pedidos de reposição
@router.get("/api/pedidos-reposicao")
def pedidos(status: str = Query("pendente", pattern="^(pendente|recebido|cancelado|todos)$"),
            _: Usuario = Depends(equipe)):
    where = "" if status == "todos" else "WHERE r.status = %s"
    return db.fetch_all(
        "SELECT r.*, p.sku, p.nome AS peca_nome, p.quantidade AS estoque_atual, f.nome AS fornecedor_nome, "
        "f.telefone AS fornecedor_telefone, us.nome AS solicitado_por_nome, ua.nome AS atendido_por_nome "
        "FROM pedidos_reposicao r JOIN pecas p ON p.id = r.peca_id LEFT JOIN fornecedores f ON f.id = r.fornecedor_id "
        "LEFT JOIN usuarios us ON us.id = r.solicitado_por LEFT JOIN usuarios ua ON ua.id = r.atendido_por "
        f"{where} ORDER BY r.solicitado_em DESC LIMIT 300", (status,) if where else ())


@router.post("/api/pedidos-reposicao", status_code=201)
def pedir(dados: PedidoReposicaoIn, request: Request, usuario: Usuario = Depends(com_permissao("estoque_pedir"))):
    with db.transaction() as cur:
        cur.execute("SELECT id, nome, sku, fornecedor_id, ativo FROM pecas WHERE id = %s", (dados.peca_id,))
        peca = cur.fetchone()
        if not peca or not peca["ativo"]:
            raise HTTPException(404, "Peça não encontrada ou inativa.")
        fornecedor_id = dados.fornecedor_id or peca["fornecedor_id"]
        if fornecedor_id and not db.fetch_one("SELECT id FROM fornecedores WHERE id = %s AND ativo = 1", (fornecedor_id,)):
            raise HTTPException(404, "Fornecedor não encontrado ou inativo.")
        cur.execute("SELECT id FROM pedidos_reposicao WHERE peca_id = %s AND status = 'pendente' FOR UPDATE",
                    (peca["id"],))
        if cur.fetchone():
            raise HTTPException(409, "Já existe um pedido de reposição pendente para esta peça.")
        cur.execute("INSERT INTO pedidos_reposicao (peca_id, fornecedor_id, quantidade, observacao, solicitado_por) "
                    "VALUES (%s,%s,%s,%s,%s)",
                    (peca["id"], fornecedor_id, dados.quantidade, dados.observacao, usuario.id))
        rid = cur.lastrowid
        auditar(cur, usuario, "pedido_reposicao", "peca", peca["id"],
                f"Pedido de reposição: {dados.quantidade}x {peca['sku']} - {peca['nome']}.", ip_de(request))
    return {"id": rid, "message": "Pedido de reposição registrado. O administrador foi avisado."}


@router.post("/api/pedidos-reposicao/{rid}/receber")
def receber(rid: int, dados: ReceberPedidoIn, request: Request, admin: Usuario = Depends(somente_admin)):
    """Confirma a chegada da mercadoria: gera a entrada no estoque (uma única vez)."""
    with db.transaction() as cur:
        cur.execute("SELECT r.*, p.nome, p.sku FROM pedidos_reposicao r JOIN pecas p ON p.id = r.peca_id "
                    "WHERE r.id = %s FOR UPDATE", (rid,))
        ped = cur.fetchone()
        if not ped:
            raise HTTPException(404, "Pedido não encontrado.")
        if ped["status"] != "pendente":
            raise HTTPException(409, "Este pedido já foi recebido ou cancelado.")
        saldo = estoque.movimentar(cur, ped["peca_id"], "entrada", ped["quantidade"], admin.id,
                                   f"Pedido de reposição #{rid} recebido", custo_unitario=dados.custo_unitario)
        cur.execute("UPDATE pedidos_reposicao SET status = 'recebido', atendido_por = %s, atendido_em = NOW(), "
                    "custo_unitario = %s WHERE id = %s", (admin.id, dados.custo_unitario, rid))
        auditar(cur, admin, "pedido_recebido", "peca", ped["peca_id"],
                f"Pedido #{rid} recebido: {ped['quantidade']}x {ped['sku']}. Estoque atual {saldo}.", ip_de(request))
    return {"message": f"Entrada de {ped['quantidade']} un. registrada no estoque.", "saldo": saldo}


@router.post("/api/pedidos-reposicao/{rid}/cancelar")
def cancelar(rid: int, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        cur.execute("SELECT status, peca_id FROM pedidos_reposicao WHERE id = %s FOR UPDATE", (rid,))
        ped = cur.fetchone()
        if not ped:
            raise HTTPException(404, "Pedido não encontrado.")
        if ped["status"] != "pendente":
            raise HTTPException(409, "Este pedido já foi recebido ou cancelado.")
        cur.execute("UPDATE pedidos_reposicao SET status = 'cancelado', atendido_por = %s, atendido_em = NOW() "
                    "WHERE id = %s", (admin.id, rid))
        auditar(cur, admin, "pedido_cancelado", "peca", ped["peca_id"], f"Pedido de reposição #{rid} cancelado.",
                ip_de(request))
    return {"message": "Pedido cancelado."}
