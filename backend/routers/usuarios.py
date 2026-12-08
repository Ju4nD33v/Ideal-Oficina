from fastapi import APIRouter, Depends, HTTPException, Request
from mysql.connector import IntegrityError

from backend import db
import secrets

from backend.models import ConviteIn, PermissoesIn, UsuarioIn
from backend.routers.auth import criar_link_redefinicao
from backend.security import Usuario, auditar, hash_senha, ip_de, somente_admin, validar_forca_senha
from backend.services import permissoes

router = APIRouter(prefix="/api/usuarios", tags=["Usuários"])

CAMPOS = ("u.id, u.nome, u.email, u.perfil, u.cargo, u.ativo, u.ultimo_login, u.criado_em, m.id AS mecanico_id, "
          "m.nome AS mecanico_nome, m.especialidade")


@router.get("")
def listar(_: Usuario = Depends(somente_admin)):
    usuarios = db.fetch_all(
        f"SELECT {CAMPOS} FROM usuarios u LEFT JOIN mecanicos m ON m.usuario_id = u.id WHERE u.perfil <> 'cliente' "
        "ORDER BY u.perfil, u.nome"
    )
    clientes = db.fetch_all(
        "SELECT u.id, u.email, u.ativo, u.ultimo_login, u.criado_em, c.id AS cliente_id, c.nome, c.telefone, "
        "(SELECT COUNT(*) FROM veiculos v WHERE v.cliente_id = c.id) AS qtd_veiculos "
        "FROM usuarios u JOIN clientes c ON c.usuario_id = u.id WHERE u.perfil = 'cliente' ORDER BY c.nome"
    )
    solicitacoes = db.fetch_all(
        "SELECT r.id, r.usuario_id, r.criado_em, r.expira_em, u.nome, u.email FROM redefinicoes_senha r "
        "JOIN usuarios u ON u.id = r.usuario_id WHERE r.usado = 0 AND r.expira_em > NOW() "
        "AND r.expira_em < NOW() + INTERVAL 25 HOUR ORDER BY r.criado_em DESC"
    )
    return {"usuarios": usuarios, "clientes": clientes, "solicitacoes_senha": solicitacoes,
            "contagem": {"admin": sum(1 for u in usuarios if u["perfil"] == "admin"),
                         "mecanico": sum(1 for u in usuarios if u["perfil"] == "mecanico"),
                         "cliente": len(clientes)}}


@router.get("/permissoes")
def ver_permissoes(_: Usuario = Depends(somente_admin)):
    atuais = permissoes.carregar()
    grupos = {}
    for grupo, chave, rotulo, padrao in permissoes.PERMISSOES:
        grupos.setdefault(grupo, []).append({"chave": chave, "rotulo": rotulo, "valor": atuais[chave],
                                             "padrao": padrao})
    return [{"grupo": g, "itens": itens} for g, itens in grupos.items()]


@router.put("/permissoes")
def salvar_permissoes(dados: PermissoesIn, request: Request, admin: Usuario = Depends(somente_admin)):
    desconhecidas = set(dados.permissoes) - set(permissoes.PADRAO)
    if desconhecidas:
        raise HTTPException(422, "Permissão desconhecida: " + ", ".join(sorted(desconhecidas)))
    with db.transaction() as cur:
        antes = permissoes.carregar()
        depois = permissoes.salvar(cur, dados.permissoes)
        mudancas = [f"{permissoes.ROTULO[k]}: {'sim' if depois[k] else 'não'}" for k in depois if depois[k] != antes[k]]
        auditar(cur, admin, "permissoes", "usuario", None,
                "Permissões do perfil Mecânico alteradas: " + ("; ".join(mudancas) or "sem mudanças") + ".",
                ip_de(request))
    return {"message": "Permissões salvas. O servidor já aplica as novas regras; os menus da equipe mudam ao recarregar a página."}


@router.post("/convite", status_code=201)
def convidar(dados: ConviteIn, request: Request, admin: Usuario = Depends(somente_admin)):
    """Cria o acesso de um membro da equipe e devolve o link para ele criar a própria senha."""
    try:
        with db.transaction() as cur:
            cur.execute("INSERT INTO usuarios (nome, email, senha_hash, perfil, cargo) VALUES (%s,%s,%s,%s,%s)",
                        (dados.nome.strip(), dados.email.lower(), hash_senha(secrets.token_urlsafe(24)), dados.perfil,
                         (dados.cargo or "").strip() or None))
            uid = cur.lastrowid
            if dados.perfil == "mecanico":
                cur.execute("INSERT INTO mecanicos (usuario_id, nome, email, especialidade) VALUES (%s,%s,%s,%s)",
                            (uid, dados.nome.strip(), dados.email.lower(), dados.especialidade or "Mecânica geral"))
            link = criar_link_redefinicao(cur, uid, horas=24 * 7, convite=True)
            auditar(cur, admin, "usuario_convidado", "usuario", uid,
                    f"{dados.nome} convidado(a) como {'Administrador' if dados.perfil == 'admin' else 'Mecânico'}.",
                    ip_de(request))
    except IntegrityError:
        raise HTTPException(409, "Já existe um usuário com este e-mail.") from None
    return {"id": uid, "link": link, "message": "Convite criado. Envie o link para a pessoa criar a senha (válido por 7 dias)."}


@router.post("", status_code=201)
def criar(dados: UsuarioIn, request: Request, admin: Usuario = Depends(somente_admin)):
    if not dados.senha:
        raise HTTPException(422, "Informe uma senha inicial para o usuário.")
    validar_forca_senha(dados.senha)
    try:
        with db.transaction() as cur:
            cur.execute(
                "INSERT INTO usuarios (nome, email, senha_hash, perfil, cargo, ativo) VALUES (%s,%s,%s,%s,%s,%s)",
                (dados.nome, dados.email.lower(), hash_senha(dados.senha), dados.perfil,
                 (dados.cargo or "").strip() or None, dados.ativo),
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
            if atual["perfil"] == "cliente":
                raise HTTPException(409, "O acesso de clientes é gerenciado na ficha do cliente.")
            if atual["perfil"] == "admin" and (dados.perfil != "admin" or not dados.ativo):
                cur.execute("SELECT COUNT(*) AS n FROM usuarios WHERE perfil='admin' AND ativo=1 AND id <> %s", (uid,))
                if cur.fetchone()["n"] == 0:
                    raise HTTPException(409, "O sistema precisa de pelo menos um administrador ativo.")
            muda_sessao = (not dados.ativo) or dados.perfil != atual["perfil"] or bool(dados.senha)
            cur.execute(
                "UPDATE usuarios SET nome=%s, email=%s, perfil=%s, cargo=%s, ativo=%s, "
                "sessao_versao = sessao_versao + %s WHERE id=%s",
                (dados.nome, dados.email.lower(), dados.perfil, (dados.cargo or "").strip() or None, dados.ativo,
                 1 if muda_sessao else 0, uid),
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
