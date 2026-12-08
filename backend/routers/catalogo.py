"""Catálogo de serviços e tabela de preços."""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from mysql.connector import IntegrityError

from backend import db
from backend.models import CatalogoIn
from backend.security import Usuario, auditar, com_permissao, equipe, ip_de

router = APIRouter(prefix="/api/catalogo", tags=["Serviços e preços"])


@router.get("")
def listar(q: str = Query("", max_length=80), situacao: str = Query("ativos", pattern="^(ativos|inativos|todos)$"),
           _: Usuario = Depends(equipe)):
    where, params = ["1=1"], []
    if situacao != "todos":
        where.append("ativo = %s")
        params.append(1 if situacao == "ativos" else 0)
    if q.strip():
        where.append("(nome LIKE %s OR categoria LIKE %s)")
        params += [f"%{q.strip()}%"] * 2
    return db.fetch_all(
        "SELECT c.*, (SELECT COUNT(*) FROM os_servicos s WHERE s.catalogo_id = c.id) AS vezes_usado "
        f"FROM servicos_catalogo c WHERE {' AND '.join(where)} ORDER BY categoria, nome", params)


def _salvar(cur, dados: CatalogoIn, sid=None):
    try:
        if sid:
            cur.execute("UPDATE servicos_catalogo SET nome=%s, categoria=%s, descricao=%s, preco=%s, horas_padrao=%s, "
                        "ativo=%s WHERE id=%s", (dados.nome.strip(), dados.categoria, dados.descricao, dados.preco,
                                                 dados.horas_padrao, dados.ativo, sid))
            return sid
        cur.execute("INSERT INTO servicos_catalogo (nome, categoria, descricao, preco, horas_padrao, ativo) "
                    "VALUES (%s,%s,%s,%s,%s,%s)", (dados.nome.strip(), dados.categoria, dados.descricao, dados.preco,
                                                   dados.horas_padrao, dados.ativo))
        return cur.lastrowid
    except IntegrityError:
        raise HTTPException(409, f"Já existe um serviço chamado \"{dados.nome.strip()}\" no catálogo.") from None


@router.post("", status_code=201)
def criar(dados: CatalogoIn, request: Request, usuario: Usuario = Depends(com_permissao("precos_alterar"))):
    with db.transaction() as cur:
        sid = _salvar(cur, dados)
        auditar(cur, usuario, "catalogo_criado", "catalogo", sid,
                f"Serviço \"{dados.nome}\" incluído na tabela de preços: R$ {dados.preco}.", ip_de(request))
    return {"id": sid, "message": "Serviço incluído no catálogo."}


@router.put("/{sid}")
def atualizar(sid: int, dados: CatalogoIn, request: Request, usuario: Usuario = Depends(com_permissao("precos_alterar"))):
    with db.transaction() as cur:
        cur.execute("SELECT nome, preco FROM servicos_catalogo WHERE id = %s FOR UPDATE", (sid,))
        atual = cur.fetchone()
        if not atual:
            raise HTTPException(404, "Serviço não encontrado no catálogo.")
        _salvar(cur, dados, sid)
        texto = f"Serviço \"{dados.nome}\" atualizado no catálogo."
        if atual["preco"] != dados.preco:
            texto = f"Preço de \"{dados.nome}\" alterado de R$ {atual['preco']} para R$ {dados.preco}."
        auditar(cur, usuario, "catalogo_alterado", "catalogo", sid, texto, ip_de(request))
    return {"message": "Catálogo atualizado."}
