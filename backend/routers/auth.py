import hashlib
import logging
import secrets
import smtplib

from email.message import EmailMessage

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from backend import config, db
from backend.models import EsqueciSenhaIn, LoginIn, RedefinirSenhaIn, SetupIn, TrocarSenhaIn
from backend.security import (
    COOKIE_NAME, Usuario, _para_usuario, auditar, carregar_usuario, criar_token, hash_senha, limpar_falhas, registrar_falha,
    usuario_atual, ip_de, validar_forca_senha, verificar_bloqueio, verificar_senha,
)

router = APIRouter(prefix="/api/auth", tags=["Acesso"])
log = logging.getLogger("ideal_oficina")


def _ip(request: Request):
    return ip_de(request)


def _definir_cookie(response: Response, token: str):
    response.set_cookie(
        COOKIE_NAME, token, httponly=True, samesite="lax", secure=config.COOKIE_SECURE,
        max_age=config.SESSION_HOURS * 3600, path="/",
    )


def _usuario_publico(u: Usuario):
    from backend.services import permissoes
    return {"id": u.id, "nome": u.nome, "email": u.email, "perfil": u.perfil, "cargo": u.cargo,
            "mecanico_id": u.mecanico_id, "especialidade": u.especialidade, "cliente_id": u.cliente_id,
            "permissoes": permissoes.do_usuario(u)}


@router.get("/estado")
def estado():
    total = db.scalar("SELECT COUNT(*) FROM usuarios")
    cfg = {r["chave"]: r["valor"] for r in db.fetch_all(
        "SELECT chave, valor FROM configuracoes WHERE chave IN ('oficina_nome','oficina_unidade','oficina_logo')")}
    return {"precisa_configurar": total == 0 and not config.MODO_DEMO, "modo_demo": config.MODO_DEMO,
            "demo_sessao_horas": config.DEMO_SESSAO_HORAS, "demo_restaurar_horas": config.DEMO_RESTAURAR_HORAS,
            "oficina_nome": cfg.get("oficina_nome") or "Ideal Oficina",
            "oficina_unidade": cfg.get("oficina_unidade") or "", "oficina_logo": cfg.get("oficina_logo") or ""}


@router.post("/configurar")
def configurar(dados: SetupIn, request: Request, response: Response):
    """Cria a conta do primeiro administrador. Só funciona com o banco sem usuários."""
    validar_forca_senha(dados.senha)
    with db.transaction() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM usuarios")
        if cur.fetchone()["n"] > 0:
            raise HTTPException(409, "O sistema já foi configurado. Faça login.")
        cur.execute(
            "INSERT INTO usuarios (nome, email, senha_hash, perfil) VALUES (%s,%s,%s,'admin')",
            (dados.nome, dados.email.lower(), hash_senha(dados.senha)),
        )
        uid = cur.lastrowid
        u = Usuario(id=uid, nome=dados.nome, email=dados.email.lower(), perfil="admin")
        auditar(cur, u, "configuracao_inicial", "usuario", uid, "Conta do administrador criada.", _ip(request))
    _definir_cookie(response, criar_token(uid, 1))
    return {"usuario": _usuario_publico(u), "message": "Conta criada com sucesso."}


@router.post("/login")
def login(dados: LoginIn, request: Request, response: Response):
    email = dados.email.lower()
    chave = f"{email}|{_ip(request)}"
    verificar_bloqueio(chave)
    row = db.fetch_one("SELECT * FROM usuarios WHERE email = %s", (email,))
    if not row or not verificar_senha(dados.senha, row["senha_hash"]):
        registrar_falha(chave)
        raise HTTPException(401, "E-mail ou senha incorretos.")
    if not row["ativo"]:
        raise HTTPException(403, "Este usuário está inativo. Procure o administrador da oficina.")
    limpar_falhas(chave)
    with db.transaction() as cur:
        cur.execute("UPDATE usuarios SET ultimo_login = NOW() WHERE id = %s", (row["id"],))
        u = Usuario(id=row["id"], nome=row["nome"], email=row["email"], perfil=row["perfil"])
        auditar(cur, u, "login", "usuario", row["id"], "Acesso ao sistema.", _ip(request))
    _definir_cookie(response, criar_token(row["id"], row["sessao_versao"]))
    return {"usuario": _usuario_publico(_para_usuario(carregar_usuario(row["id"])))}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"message": "Sessão encerrada."}


@router.get("/eu")
def eu(usuario: Usuario = Depends(usuario_atual)):
    return {"usuario": _usuario_publico(usuario)}


def _enviar_email(destino: str, assunto: str, corpo: str) -> bool:
    if not config.SMTP_HOST:
        return False
    try:
        msg = EmailMessage()
        msg["Subject"] = assunto
        msg["From"] = config.SMTP_FROM
        msg["To"] = destino
        msg.set_content(corpo)
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=15) as smtp:
            smtp.starttls()
            if config.SMTP_USER:
                smtp.login(config.SMTP_USER, config.SMTP_PASSWORD)
            smtp.send_message(msg)
        return True
    except Exception:  # noqa: BLE001 - falha de e-mail não deve derrubar a requisição
        log.exception("Falha ao enviar e-mail de recuperação")
        return False


def criar_link_redefinicao(cur, usuario_id: int, horas: int = 24, convite: bool = False) -> str:
    """Link de uso único para criar/redefinir a senha. Convites valem por mais tempo (``horas``)."""
    token = secrets.token_urlsafe(32)
    cur.execute("UPDATE redefinicoes_senha SET usado = 1 WHERE usuario_id = %s AND usado = 0", (usuario_id,))
    cur.execute(
        "INSERT INTO redefinicoes_senha (usuario_id, token_hash, expira_em) VALUES (%s,%s, NOW() + INTERVAL %s HOUR)",
        (usuario_id, hashlib.sha256(token.encode()).hexdigest(), int(horas)),
    )
    if convite:
        return f"{config.SITE_URL.rstrip('/')}/#/redefinir-senha?token={token}&convite=1"
    return f"{config.SITE_URL.rstrip('/')}/#/redefinir-senha?token={token}"


@router.post("/esqueci-senha")
def esqueci_senha(dados: EsqueciSenhaIn, request: Request):
    verificar_bloqueio(f"reset|{_ip(request)}")
    registrar_falha(f"reset|{_ip(request)}")
    row = db.fetch_one("SELECT id, nome, email FROM usuarios WHERE email = %s AND ativo = 1",
                       (dados.email.lower(),))
    enviado = False
    if row:
        with db.transaction() as cur:
            link = criar_link_redefinicao(cur, row["id"])
            auditar(cur, None, "solicitacao_senha", "usuario", row["id"],
                    f"Recuperação de senha solicitada para {row['email']}.", _ip(request))
        enviado = _enviar_email(
            row["email"], "Ideal Oficina - Redefinição de senha",
            f"Olá, {row['nome']}.\n\nPara criar uma nova senha, acesse o link abaixo (válido por 24 horas):\n"
            f"{link}\n\nSe você não solicitou, ignore esta mensagem.",
        )
    mensagem = (
        "Se o e-mail estiver cadastrado, você receberá um link para criar uma nova senha."
        if config.SMTP_HOST else
        "Solicitação registrada. O administrador da oficina foi notificado e poderá enviar seu link de "
        "redefinição de senha."
    )
    return {"message": mensagem, "email_enviado": enviado}


@router.post("/redefinir-senha")
def redefinir_senha(dados: RedefinirSenhaIn, request: Request):
    validar_forca_senha(dados.senha)
    token_hash = hashlib.sha256(dados.token.encode()).hexdigest()
    with db.transaction() as cur:
        cur.execute(
            "SELECT * FROM redefinicoes_senha WHERE token_hash = %s AND usado = 0 AND expira_em > NOW() FOR UPDATE",
            (token_hash,),
        )
        reset = cur.fetchone()
        if not reset:
            raise HTTPException(400, "Link de redefinição inválido ou expirado. Solicite um novo.")
        cur.execute(
            "UPDATE usuarios SET senha_hash = %s, sessao_versao = sessao_versao + 1 WHERE id = %s",
            (hash_senha(dados.senha), reset["usuario_id"]),
        )
        cur.execute("UPDATE redefinicoes_senha SET usado = 1 WHERE id = %s", (reset["id"],))
        auditar(cur, None, "senha_redefinida", "usuario", reset["usuario_id"], "Senha redefinida pelo link.",
                _ip(request))
    return {"message": "Senha alterada com sucesso. Faça login com a nova senha."}


@router.post("/trocar-senha")
def trocar_senha(dados: TrocarSenhaIn, request: Request, response: Response,
                 usuario: Usuario = Depends(usuario_atual)):
    validar_forca_senha(dados.nova_senha)
    row = db.fetch_one("SELECT senha_hash, sessao_versao FROM usuarios WHERE id = %s", (usuario.id,))
    if not verificar_senha(dados.senha_atual, row["senha_hash"]):
        raise HTTPException(400, "A senha atual está incorreta.")
    with db.transaction() as cur:
        cur.execute(
            "UPDATE usuarios SET senha_hash = %s, sessao_versao = sessao_versao + 1 WHERE id = %s",
            (hash_senha(dados.nova_senha), usuario.id),
        )
        auditar(cur, usuario, "senha_alterada", "usuario", usuario.id, "Senha alterada pelo próprio usuário.",
                _ip(request))
    _definir_cookie(response, criar_token(usuario.id, row["sessao_versao"] + 1))
    return {"message": "Senha alterada com sucesso."}
