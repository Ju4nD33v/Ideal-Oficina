from fastapi import APIRouter, Depends, HTTPException, Query, Request

from backend import db
from backend.models import ClienteIn
from backend.security import Usuario, auditar, ip_de, somente_admin

router = APIRouter(prefix="/api/clientes", tags=["Clientes"])


@router.get("")
def listar(q: str = Query("", max_length=80), situacao: str = Query("ativos", pattern="^(ativos|inativos|todos)$"),
           page: int = 1, page_size: int = 15, _: Usuario = Depends(somente_admin)):
    where, params = ["1=1"], []
    if situacao == "ativos":
        where.append("c.ativo = 1")
    elif situacao == "inativos":
        where.append("c.ativo = 0")
    if q.strip():
        termo = f"%{q.strip()}%"
        where.append("(c.nome LIKE %s OR c.telefone LIKE %s OR c.email LIKE %s OR c.cpf_cnpj LIKE %s)")
        params += [termo, termo, termo, termo]
    return db.paginate(
        "c.id, c.nome, c.telefone, c.email, c.cpf_cnpj, c.ativo, c.demo, c.criado_em, "
        "(SELECT COUNT(*) FROM veiculos v WHERE v.cliente_id = c.id) AS qtd_veiculos "
        f"||| FROM clientes c WHERE {' AND '.join(where)}",
        params, "c.nome", page, page_size,
    )


@router.get("/opcoes")
def opcoes(q: str = Query("", max_length=80), _: Usuario = Depends(somente_admin)):
    termo = f"%{q.strip()}%"
    return db.fetch_all(
        "SELECT id, nome, telefone FROM clientes WHERE ativo = 1 AND (nome LIKE %s OR telefone LIKE %s) "
        "ORDER BY nome LIMIT 30", (termo, termo),
    )


@router.get("/{cid}")
def detalhe(cid: int, _: Usuario = Depends(somente_admin)):
    cliente = db.fetch_one("SELECT * FROM clientes WHERE id = %s", (cid,))
    if not cliente:
        raise HTTPException(404, "Cliente não encontrado.")
    veiculos = db.fetch_all(
        "SELECT v.*, (SELECT COUNT(*) FROM ordens_servico o WHERE o.veiculo_id = v.id) AS qtd_ordens "
        "FROM veiculos v WHERE v.cliente_id = %s ORDER BY v.placa", (cid,),
    )
    ordens = db.fetch_all(
        "SELECT o.id, o.numero, o.status, o.data_entrada, o.data_conclusao, o.problema_relatado, o.diagnostico, "
        "o.valor_total, o.valor_pago, v.placa, v.modelo, v.marca, m.nome AS mecanico_nome "
        "FROM ordens_servico o JOIN veiculos v ON v.id = o.veiculo_id LEFT JOIN mecanicos m ON m.id = o.mecanico_id "
        "WHERE o.cliente_id = %s ORDER BY o.data_entrada DESC", (cid,),
    )
    pagamentos = db.fetch_all(
        "SELECT p.id, p.valor, p.forma, p.data_pagamento, p.estornado, o.numero, o.id AS os_id "
        "FROM pagamentos p JOIN ordens_servico o ON o.id = p.os_id WHERE o.cliente_id = %s "
        "ORDER BY p.data_pagamento DESC, p.id DESC", (cid,),
    )
    validas = [o for o in ordens if o["status"] != "cancelado"]
    resumo = {
        "total_gasto": sum(o["valor_total"] for o in validas),
        "total_pago": sum(o["valor_pago"] for o in validas),
        "total_pendente": sum(o["valor_total"] - o["valor_pago"] for o in validas),
        "qtd_ordens": len(ordens),
    }
    return {"cliente": cliente, "veiculos": veiculos, "ordens": ordens, "pagamentos": pagamentos, "resumo": resumo}


@router.post("", status_code=201)
def criar(dados: ClienteIn, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        cur.execute(
            "INSERT INTO clientes (nome, telefone, email, cpf_cnpj, endereco, observacoes) VALUES (%s,%s,%s,%s,%s,%s)",
            (dados.nome, dados.telefone, dados.email, dados.cpf_cnpj, dados.endereco, dados.observacoes),
        )
        cid = cur.lastrowid
        auditar(cur, admin, "cliente_criado", "cliente", cid, f"Cliente {dados.nome} cadastrado.", ip_de(request))
    return {"id": cid, "message": "Cliente cadastrado com sucesso."}


@router.put("/{cid}")
def atualizar(cid: int, dados: ClienteIn, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        cur.execute("SELECT anonimizado FROM clientes WHERE id = %s FOR UPDATE", (cid,))
        atual = cur.fetchone()
        if not atual:
            raise HTTPException(404, "Cliente não encontrado.")
        if atual["anonimizado"]:
            raise HTTPException(409, "Cadastro anonimizado conforme a LGPD não pode ser editado.")
        cur.execute(
            "UPDATE clientes SET nome=%s, telefone=%s, email=%s, cpf_cnpj=%s, endereco=%s, observacoes=%s WHERE id=%s",
            (dados.nome, dados.telefone, dados.email, dados.cpf_cnpj, dados.endereco, dados.observacoes, cid),
        )
        auditar(cur, admin, "cliente_alterado", "cliente", cid, f"Cadastro de {dados.nome} atualizado.", ip_de(request))
    return {"message": "Cliente atualizado com sucesso."}


@router.post("/{cid}/situacao")
def alterar_situacao(cid: int, ativo: bool, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        cur.execute("UPDATE clientes SET ativo = %s WHERE id = %s", (ativo, cid))
        if cur.rowcount == 0:
            cur.execute("SELECT id FROM clientes WHERE id = %s", (cid,))
            if not cur.fetchone():
                raise HTTPException(404, "Cliente não encontrado.")
        auditar(cur, admin, "cliente_reativado" if ativo else "cliente_inativado", "cliente", cid,
                f"Cliente #{cid} {'reativado' if ativo else 'inativado'}.", ip_de(request))
    return {"message": "Cliente reativado." if ativo else "Cliente inativado. O histórico foi preservado."}


@router.delete("/{cid}")
def excluir(cid: int, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        cur.execute("SELECT nome FROM clientes WHERE id = %s FOR UPDATE", (cid,))
        cli = cur.fetchone()
        if not cli:
            raise HTTPException(404, "Cliente não encontrado.")
        cur.execute("SELECT COUNT(*) AS n FROM ordens_servico WHERE cliente_id = %s", (cid,))
        if cur.fetchone()["n"]:
            raise HTTPException(409, "Este cliente possui ordens de serviço. Para preservar o histórico, "
                                     "utilize a opção Inativar.")
        cur.execute("DELETE FROM veiculos WHERE cliente_id = %s", (cid,))
        cur.execute("DELETE FROM clientes WHERE id = %s", (cid,))
        auditar(cur, admin, "cliente_excluido", "cliente", cid, f"Cliente {cli['nome']} excluído.", ip_de(request))
    return {"message": "Cliente excluído com sucesso."}


@router.post("/{cid}/anonimizar")
def anonimizar(cid: int, request: Request, admin: Usuario = Depends(somente_admin)):
    """Atende pedidos de eliminação de dados (LGPD) sem apagar o histórico financeiro e de serviços."""
    with db.transaction() as cur:
        cur.execute("SELECT ativo FROM clientes WHERE id = %s FOR UPDATE", (cid,))
        cli = cur.fetchone()
        if not cli:
            raise HTTPException(404, "Cliente não encontrado.")
        if cli["ativo"]:
            raise HTTPException(409, "Inative o cliente antes de anonimizar os dados pessoais.")
        cur.execute(
            "UPDATE clientes SET nome=%s, telefone='Anonimizado', email=NULL, cpf_cnpj=NULL, endereco=NULL, "
            "observacoes=NULL, anonimizado=1 WHERE id=%s", (f"Cliente anonimizado #{cid}", cid),
        )
        auditar(cur, admin, "cliente_anonimizado", "cliente", cid,
                f"Dados pessoais do cliente #{cid} anonimizados (LGPD).", ip_de(request))
    return {"message": "Dados pessoais anonimizados. O histórico de serviços foi mantido."}
