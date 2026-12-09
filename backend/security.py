"""Autenticação, sessões e controle de permissões."""
import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, HTTPException, Request

from backend import config, db, schema

COOKIE_NAME = "io_sessao"
PBKDF2_ITERACOES = 310_000


# ---------------------------------------------------------------- senhas
def hash_senha(senha: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", senha.encode("utf-8"), salt, PBKDF2_ITERACOES)
    return "pbkdf2_sha256${}${}${}".format(
        PBKDF2_ITERACOES, base64.b64encode(salt).decode(), base64.b64encode(dk).decode()
    )


def verificar_senha(senha: str, armazenado: str) -> bool:
    try:
        algoritmo, iteracoes, salt_b64, hash_b64 = armazenado.split("$")
        if algoritmo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac(
            "sha256", senha.encode("utf-8"), base64.b64decode(salt_b64), int(iteracoes)
        )
        return hmac.compare_digest(dk, base64.b64decode(hash_b64))
    except (ValueError, TypeError):
        return False


def validar_forca_senha(senha: str):
    if len(senha) < 8 or not any(c.isdigit() for c in senha) or not any(c.isalpha() for c in senha):
        raise HTTPException(422, "A senha deve ter pelo menos 8 caracteres, com letras e números.")


# ---------------------------------------------------------------- tokens
def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def criar_token(usuario_id: int, versao: int, horas: Optional[int] = None) -> str:
    payload = {"uid": usuario_id, "v": versao, "exp": int(time.time()) + (horas or config.SESSION_HOURS) * 3600}
    if config.MODO_DEMO:
        # Marca a sessão como de demonstração: ela não vale no site oficial, e vice-versa,
        # mesmo que alguém configure a mesma chave secreta nos dois sites.
        payload["demo"] = 1
    corpo = _b64(json.dumps(payload, separators=(",", ":")).encode())
    assinatura = hmac.new(schema.obter_secret_key().encode(), corpo.encode(), hashlib.sha256).digest()
    return f"{corpo}.{_b64(assinatura)}"


def ler_token(token: str) -> Optional[dict]:
    try:
        corpo, assinatura = token.split(".")
        esperado = hmac.new(schema.obter_secret_key().encode(), corpo.encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(esperado, _unb64(assinatura)):
            return None
        payload = json.loads(_unb64(corpo))
        if payload.get("exp", 0) < time.time():
            return None
        if bool(payload.get("demo")) != config.MODO_DEMO:
            return None
        return payload
    except (ValueError, TypeError, json.JSONDecodeError):
        return None


# ---------------------------------------------------- limite de tentativas
# As tentativas ficam no banco porque, na Vercel, cada acesso pode ser
# atendido por uma instância diferente do servidor.
MAX_TENTATIVAS = 5
JANELA_MINUTOS = 15


def _chave(chave: str) -> str:
    return hashlib.sha256(chave.encode()).hexdigest()


def verificar_bloqueio(chave: str, maximo: int = MAX_TENTATIVAS):
    n = db.scalar(
        "SELECT COUNT(*) FROM tentativas_acesso WHERE chave = %s AND criado_em > NOW() - INTERVAL %s MINUTE",
        (_chave(chave), JANELA_MINUTOS),
    )
    if n >= maximo:
        raise HTTPException(429, "Muitas tentativas de acesso. Aguarde 15 minutos e tente novamente.")


def registrar_falha(chave: str):
    with db.transaction() as cur:
        cur.execute("INSERT INTO tentativas_acesso (chave) VALUES (%s)", (_chave(chave),))
        cur.execute("DELETE FROM tentativas_acesso WHERE criado_em < NOW() - INTERVAL 1 DAY")


def limpar_falhas(chave: str):
    db.execute("DELETE FROM tentativas_acesso WHERE chave = %s", (_chave(chave),))


# ---------------------------------------------------------- dependências
@dataclass
class Usuario:
    id: int
    nome: str
    email: str
    perfil: str
    mecanico_id: Optional[int] = None
    especialidade: Optional[str] = None
    cliente_id: Optional[int] = None
    cargo: Optional[str] = None

    @property
    def is_admin(self) -> bool:
        return self.perfil == "admin"

    @property
    def is_equipe(self) -> bool:
        return self.perfil in ("admin", "mecanico")


def carregar_usuario(uid: int):
    return db.fetch_one(
        "SELECT u.id, u.nome, u.email, u.perfil, u.cargo, u.ativo, u.sessao_versao, m.id AS mecanico_id, "
        "m.especialidade, c.id AS cliente_id FROM usuarios u LEFT JOIN mecanicos m ON m.usuario_id = u.id "
        "LEFT JOIN clientes c ON c.usuario_id = u.id WHERE u.id = %s",
        (uid,),
    )


def _para_usuario(row) -> Usuario:
    return Usuario(
        id=row["id"], nome=row["nome"], email=row["email"], perfil=row["perfil"],
        mecanico_id=row["mecanico_id"], especialidade=row["especialidade"],
        cliente_id=row.get("cliente_id"), cargo=row.get("cargo"),
    )


# Rotas que o perfil Cliente pode usar; todo o resto é exclusivo da equipe da oficina.
ROTAS_CLIENTE = ("/api/portal", "/api/auth")


def usuario_atual(request: Request) -> Usuario:
    token = request.cookies.get(COOKIE_NAME)
    payload = ler_token(token) if token else None
    if not payload:
        raise HTTPException(401, "Sua sessão expirou. Faça login novamente.")
    row = carregar_usuario(payload["uid"])
    if not row or not row["ativo"] or row["sessao_versao"] != payload.get("v"):
        raise HTTPException(401, "Sua sessão expirou. Faça login novamente.")
    usuario = _para_usuario(row)
    if usuario.perfil == "cliente" and not request.url.path.startswith(ROTAS_CLIENTE):
        raise HTTPException(403, "Você não tem permissão para acessar este recurso.")
    request.state.usuario = usuario
    return usuario


def somente_admin(usuario: Usuario = Depends(usuario_atual)) -> Usuario:
    if not usuario.is_admin:
        raise HTTPException(403, "Você não tem permissão para acessar este recurso.")
    return usuario


def equipe(usuario: Usuario = Depends(usuario_atual)) -> Usuario:
    """Administrador ou mecânico (equipe da oficina)."""
    if not usuario.is_equipe:
        raise HTTPException(403, "Você não tem permissão para acessar este recurso.")
    return usuario


def com_permissao(chave: str):
    """Dependência que exige uma permissão do perfil (administrador sempre pode)."""
    def _verificar(usuario: Usuario = Depends(usuario_atual)) -> Usuario:
        from backend.services import permissoes
        permissoes.exigir(usuario, chave)
        return usuario
    return _verificar


def somente_cliente(usuario: Usuario = Depends(usuario_atual)) -> Usuario:
    if usuario.perfil != "cliente" or not usuario.cliente_id:
        raise HTTPException(403, "Área exclusiva para clientes da oficina.")
    return usuario


def somente_mecanico(usuario: Usuario = Depends(usuario_atual)) -> Usuario:
    if usuario.perfil != "mecanico" or not usuario.mecanico_id:
        raise HTTPException(403, "Recurso disponível apenas para mecânicos com cadastro vinculado.")
    return usuario


# ------------------------------------------------------------- auditoria
def auditar(cur, usuario: Optional[Usuario], acao: str, entidade: str, entidade_id, descricao: str,
            ip: Optional[str] = None):
    cur.execute(
        "INSERT INTO auditoria (usuario_id, usuario_nome, acao, entidade, entidade_id, descricao, ip) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s)",
        (usuario.id if usuario else None, usuario.nome if usuario else "Sistema", acao, entidade,
         entidade_id, descricao, ip),
    )


def ip_de(request: Request) -> Optional[str]:
    """IP registrado na auditoria."""
    if config.MODO_DEMO:
        # Na demonstração todos os visitantes veem a auditoria: o IP de ninguém fica registrado.
        return None
    return ip_real(request)


def ip_real(request: Request) -> Optional[str]:
    """IP do visitante. Na Vercel a conexão chega pelo proxy da plataforma, que
    preenche ``x-real-ip``/``x-forwarded-for`` com o IP real (o cliente não consegue
    sobrescrever esses cabeçalhos lá); fora dela usamos o IP da conexão."""
    if config.NA_VERCEL:
        ip = request.headers.get("x-real-ip") or (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        if ip:
            return ip[:45]
    return request.client.host if request.client else None
