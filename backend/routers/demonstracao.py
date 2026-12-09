"""Entrada dos visitantes no site de demonstração (só existe com ``MODO_DEMO`` ligado)."""
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from backend import config
from backend.routers.auth import _usuario_publico
from backend.security import (
    COOKIE_NAME, _para_usuario, carregar_usuario, criar_token, ip_real, registrar_falha, verificar_bloqueio,
)
from backend.services import demonstracao

router = APIRouter(prefix="/api/demo", tags=["Demonstração"])

# Entradas por IP a cada 15 minutos (cada entrada como administrador cria um visitante no banco).
LIMITE_ENTRADAS = 20


class EntrarDemoIn(BaseModel):
    perfil: Literal["admin", "mecanico", "cliente"]


@router.post("/entrar")
def entrar(dados: EntrarDemoIn, request: Request, response: Response):
    if not config.MODO_DEMO:
        raise HTTPException(404, "Recurso não encontrado.")
    chave = f"demo|{ip_real(request)}"
    verificar_bloqueio(chave, LIMITE_ENTRADAS)
    registrar_falha(chave)
    uid, versao = demonstracao.entrar(dados.perfil)
    horas = config.DEMO_SESSAO_HORAS
    response.set_cookie(COOKIE_NAME, criar_token(uid, versao, horas), httponly=True, samesite="lax",
                        secure=config.COOKIE_SECURE, max_age=horas * 3600, path="/")
    return {"usuario": _usuario_publico(_para_usuario(carregar_usuario(uid)))}
