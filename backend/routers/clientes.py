import re
import secrets
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from backend import db
from backend.models import AcessoClienteIn, ClienteIn
from backend.services import permissoes
from backend.security import Usuario, auditar, com_permissao, equipe, ip_de, somente_admin

router = APIRouter(prefix="/api/clientes", tags=["Clientes"])


@router.get("")
def listar(q: str = Query("", max_length=80), situacao: str = Query("ativos", pattern="^(ativos|inativos|todos)$"),
           page: int = 1, page_size: int = 15, _: Usuario = Depends(equipe)):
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
def opcoes(q: str = Query("", max_length=80), _: Usuario = Depends(equipe)):
    termo = f"%{q.strip()}%"
    return db.fetch_all(
        "SELECT id, nome, telefone FROM clientes WHERE ativo = 1 AND (nome LIKE %s OR telefone LIKE %s) "
        "ORDER BY nome LIMIT 30", (termo, termo),
    )


@router.get("/{cid}")
def detalhe(cid: int, usuario: Usuario = Depends(equipe)):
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
    acesso = db.fetch_one("SELECT id, email, ativo, ultimo_login FROM usuarios WHERE id = %s",
                          (cliente["usuario_id"],)) if cliente.get("usuario_id") else None
    if not permissoes.pode(usuario, "caixa_dia"):
        pagamentos = []
    return {"cliente": cliente, "veiculos": veiculos, "ordens": ordens, "pagamentos": pagamentos, "resumo": resumo,
            "acesso_portal": acesso}


@router.post("/{cid}/acesso")
def dar_acesso(cid: int, dados: AcessoClienteIn, request: Request,
               usuario: Usuario = Depends(com_permissao("os_editar"))):
    """Cria (ou reativa) o acesso do cliente ao portal e devolve o convite para criar a senha."""
    from backend.routers.auth import criar_link_redefinicao
    from backend.security import hash_senha
    email = dados.email.lower()
    with db.transaction() as cur:
        cur.execute("SELECT * FROM clientes WHERE id = %s FOR UPDATE", (cid,))
        cliente = cur.fetchone()
        if not cliente:
            raise HTTPException(404, "Cliente não encontrado.")
        if not cliente["ativo"] or cliente["anonimizado"]:
            raise HTTPException(409, "Cliente inativo não pode receber acesso ao portal.")
        cur.execute("SELECT id, perfil FROM usuarios WHERE email = %s", (email,))
        existente = cur.fetchone()
        if cliente["usuario_id"]:
            uid = cliente["usuario_id"]
            if existente and existente["id"] != uid:
                raise HTTPException(409, "Já existe um usuário com este e-mail.")
            cur.execute("UPDATE usuarios SET email = %s, ativo = 1, nome = %s WHERE id = %s", (email, cliente["nome"], uid))
            texto = "Acesso ao portal reenviado."
        else:
            if existente:
                raise HTTPException(409, "Já existe um usuário com este e-mail.")
            cur.execute("INSERT INTO usuarios (nome, email, senha_hash, perfil) VALUES (%s,%s,%s,'cliente')",
                        (cliente["nome"], email, hash_senha(secrets.token_urlsafe(24))))
            uid = cur.lastrowid
            cur.execute("UPDATE clientes SET usuario_id = %s, email = COALESCE(email, %s) WHERE id = %s", (uid, email, cid))
            texto = "Acesso ao portal criado."
        link = criar_link_redefinicao(cur, uid, horas=24 * 7, convite=True)
        auditar(cur, usuario, "cliente_acesso", "cliente", cid, f"{texto} Cliente: {cliente['nome']} ({email}).",
                ip_de(request))
    digitos = re.sub(r"\D", "", cliente["telefone"] or "")
    if digitos and not digitos.startswith("55"):
        digitos = "55" + digitos
    msg = (f"Olá, {cliente['nome'].split()[0]}! Agora você acompanha os serviços do seu carro pelo celular. "
           f"Crie sua senha neste link (válido por 7 dias): {link}")
    return {"message": f"{texto} Envie o convite ao cliente.", "link": link,
            "whatsapp": f"https://wa.me/{digitos}?text={quote(msg)}" if digitos else None}


@router.delete("/{cid}/acesso")
def remover_acesso(cid: int, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        cur.execute("SELECT nome, usuario_id FROM clientes WHERE id = %s", (cid,))
        cliente = cur.fetchone()
        if not cliente or not cliente["usuario_id"]:
            raise HTTPException(404, "Este cliente não tem acesso ao portal.")
        cur.execute("UPDATE usuarios SET ativo = 0, sessao_versao = sessao_versao + 1 WHERE id = %s",
                    (cliente["usuario_id"],))
        auditar(cur, admin, "cliente_acesso_removido", "cliente", cid,
                f"Acesso ao portal bloqueado para {cliente['nome']}.", ip_de(request))
    return {"message": "Acesso ao portal bloqueado. O histórico foi mantido."}


@router.post("", status_code=201)
def criar(dados: ClienteIn, request: Request, admin: Usuario = Depends(com_permissao("os_editar"))):
    with db.transaction() as cur:
        cur.execute(
            "INSERT INTO clientes (nome, telefone, email, cpf_cnpj, endereco, observacoes) VALUES (%s,%s,%s,%s,%s,%s)",
            (dados.nome, dados.telefone, dados.email, dados.cpf_cnpj, dados.endereco, dados.observacoes),
        )
        cid = cur.lastrowid
        auditar(cur, admin, "cliente_criado", "cliente", cid, f"Cliente {dados.nome} cadastrado.", ip_de(request))
    return {"id": cid, "message": "Cliente cadastrado com sucesso."}


@router.put("/{cid}")
def atualizar(cid: int, dados: ClienteIn, request: Request, admin: Usuario = Depends(com_permissao("os_editar"))):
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
