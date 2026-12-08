from fastapi import APIRouter, Depends, HTTPException, Request
from mysql.connector import IntegrityError

from backend import db
from backend.models import UsuarioIn
from backend.routers.auth import criar_link_redefinicao
from backend.security import Usuario, auditar, hash_senha, ip_de, somente_admin, validar_forca_senha

router = APIRouter(prefix="/api/usuarios", tags=["Usuários"])

CAMPOS = ("u.id, u.nome, u.email, u.perfil, u.ativo, u.ultimo_login, u.criado_em, m.id AS mecanico_id, "
          "m.nome AS mecanico_nome")


@router.get("")
def listar(_: Usuario = Depends(somente_admin)):
    usuarios = db.fetch_all(
        f"SELECT {CAMPOS} FROM usuarios u LEFT JOIN mecanicos m ON m.usuario_id = u.id ORDER BY u.nome"
    )
    solicitacoes = db.fetch_all(
        "SELECT r.id, r.usuario_id, r.criado_em, r.expira_em, u.nome, u.email FROM redefinicoes_senha r "
        "JOIN usuarios u ON u.id = r.usuario_id WHERE r.usado = 0 AND r.expira_em > NOW() ORDER BY r.criado_em DESC"
    )
    return {"usuarios": usuarios, "solicitacoes_senha": solicitacoes}


@router.post("", status_code=201)
def criar(dados: UsuarioIn, request: Request, admin: Usuario = Depends(somente_admin)):
    if not dados.senha:
        raise HTTPException(422, "Informe uma senha inicial para o usuário.")
    validar_forca_senha(dados.senha)
    try:
        with db.transaction() as cur:
            cur.execute(
                "INSERT INTO usuarios (nome, email, senha_hash, perfil, ativo) VALUES (%s,%s,%s,%s,%s)",
                (dados.nome, dados.email.lower(), hash_senha(dados.senha), dados.perfil, dados.ativo),
            )
            uid = cur.lastrowid
            auditar(cur, admin, "usuario_criado", "usuario", uid,
                    f"Usuário {dados.nome} ({dados.perfil}) criado.", ip_de(request))
    except IntegrityError:
        raise HTTPException(409, "Já existe um usuário com este e-mail.")
    return {"id": uid, "message": "Usuário criado com sucesso."}


@router.put("/{uid}")
def atualizar(uid: int, dados: UsuarioIn, request: Request, admin: Usuario = Depends(somente_admin)):
    if uid == admin.id and (not dados.ativo or dados.perfil != "admin"):
        raise HTTPException(409, "Você não pode remover o seu próprio acesso de administrador.")
    try:
        with db.transaction() as cur:
            cur.execute("SELECT * FROM usuarios WHERE id = %s FOR UPDATE", (uid,))
            atual = cur.fetchone()
            if not atual:
                raise HTTPException(404, "Usuário não encontrado.")
            if atual["perfil"] == "admin" and (dados.perfil != "admin" or not dados.ativo):
                cur.execute("SELECT COUNT(*) AS n FROM usuarios WHERE perfil='admin' AND ativo=1 AND id <> %s", (uid,))
                if cur.fetchone()["n"] == 0:
                    raise HTTPException(409, "O sistema precisa de pelo menos um administrador ativo.")
            muda_sessao = (not dados.ativo) or dados.perfil != atual["perfil"] or bool(dados.senha)
            cur.execute(
                "UPDATE usuarios SET nome=%s, email=%s, perfil=%s, ativo=%s, "
                "sessao_versao = sessao_versao + %s WHERE id=%s",
                (dados.nome, dados.email.lower(), dados.perfil, dados.ativo, 1 if muda_sessao else 0, uid),
            )
            if dados.senha:
                validar_forca_senha(dados.senha)
                cur.execute("UPDATE usuarios SET senha_hash=%s WHERE id=%s", (hash_senha(dados.senha), uid))
            auditar(cur, admin, "usuario_alterado", "usuario", uid,
                    f"Usuário {dados.nome} atualizado (perfil {dados.perfil}, {'ativo' if dados.ativo else 'inativo'})"
                    + ("; senha redefinida pelo administrador." if dados.senha else "."), ip_de(request))
    except IntegrityError:
        raise HTTPException(409, "Já existe um usuário com este e-mail.")
    return {"message": "Usuário atualizado com sucesso."}


@router.post("/{uid}/link-senha")
def gerar_link(uid: int, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        cur.execute("SELECT id, nome FROM usuarios WHERE id = %s", (uid,))
        u = cur.fetchone()
        if not u:
            raise HTTPException(404, "Usuário não encontrado.")
        link = criar_link_redefinicao(cur, uid)
        auditar(cur, admin, "link_senha", "usuario", uid, f"Link de redefinição de senha gerado para {u['nome']}.",
                ip_de(request))
    return {"link": link, "message": "Link gerado. Envie-o ao usuário; ele é válido por 24 horas."}
