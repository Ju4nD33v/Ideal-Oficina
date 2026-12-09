"""Servidor do site Ideal Oficina.

Entrega as páginas do site (pasta ``public``) e processa, internamente, as
operações feitas pelas telas (rotas ``/api``). O usuário final utiliza apenas
o navegador.
"""
import logging
import threading

import mysql.connector
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend import config, schema
from backend.services import demonstracao as modo_demo
from backend.routers import (
    atendimento, auth, catalogo, clientes, dashboard, demonstracao, financeiro, fornecedores, mecanicos, ordens, pecas, portal,
    relatorios, sistema, usuarios, veiculos,
)

log = logging.getLogger("ideal_oficina")

app = FastAPI(title="Ideal Oficina", docs_url=None, redoc_url=None, openapi_url=None)

for r in (auth, usuarios, clientes, veiculos, mecanicos, pecas, ordens, atendimento, catalogo, fornecedores,
          financeiro, dashboard, relatorios, sistema, portal, demonstracao):
    app.include_router(r.router)

_inicializado = False
_lock = threading.Lock()


def garantir_estrutura():
    global _inicializado
    if _inicializado:
        return
    with _lock:
        if not _inicializado:
            schema.inicializar()
            _inicializado = True


METODOS_ESCRITA = {"POST", "PUT", "PATCH", "DELETE"}


@app.middleware("http")
async def protecoes(request: Request, call_next):
    caminho = request.url.path
    if caminho.startswith("/api/"):
        # Proteção contra CSRF: as telas do site sempre enviam este cabeçalho.
        if request.method in METODOS_ESCRITA and request.headers.get("x-requested-with") != "IdealOficina":
            return JSONResponse({"detail": "Requisição não autorizada."}, status_code=403)
        if config.MODO_DEMO and modo_demo.bloqueada(request.method, caminho):
            return JSONResponse({"detail": modo_demo.MENSAGEM_BLOQUEIO}, status_code=403)
        try:
            garantir_estrutura()
            if config.MODO_DEMO:
                modo_demo.preparar()
        except modo_demo.BancoNaoEDemonstracao as exc:
            log.error("%s", exc)
            return JSONResponse({"detail": str(exc)}, status_code=503)
        except mysql.connector.Error as exc:
            log.exception("Falha ao preparar o banco de dados")
            # Só o número do erro (ex.: 1045 = usuário/senha, 1049 = banco inexistente, 2003 = endereço/porta),
            # para quem configura o site saber o que corrigir sem expor nenhum dado.
            codigo = f" (código {exc.errno})" if getattr(exc, "errno", None) else ""
            return JSONResponse({"detail": "Não foi possível conectar ao banco de dados. Verifique a configuração "
                                           f"do servidor.{codigo}"}, status_code=503)
    resposta = await call_next(request)
    resposta.headers["X-Content-Type-Options"] = "nosniff"
    resposta.headers["X-Frame-Options"] = "DENY"
    resposta.headers["Referrer-Policy"] = "same-origin"
    if caminho.startswith("/api/"):
        resposta.headers["Cache-Control"] = "no-store"
    return resposta


CAMPOS = {
    "email": "E-mail", "senha": "Senha", "nome": "Nome", "telefone": "Telefone", "placa": "Placa",
    "cpf_cnpj": "CPF/CNPJ", "valor": "Valor", "quantidade": "Quantidade", "preco_venda": "Preço de venda",
    "problema_relatado": "Problema relatado", "km_entrada": "KM de entrada", "marca": "Marca", "modelo": "Modelo",
    "sku": "Código", "especialidade": "Especialidade", "descricao": "Descrição", "motivo": "Motivo",
    "nova_senha": "Nova senha", "veiculo_id": "Veículo", "cliente_id": "Cliente", "peca_id": "Peça",
}


def _mensagem(erro) -> str:
    campo = erro["loc"][-1] if erro.get("loc") else ""
    nome = CAMPOS.get(campo, str(campo).replace("_", " ").capitalize())
    tipo = erro.get("type", "")
    ctx = erro.get("ctx") or {}
    if tipo == "missing":
        return f"{nome}: campo obrigatório."
    if tipo == "string_too_short":
        return f"{nome}: informe pelo menos {ctx.get('min_length')} caracteres."
    if tipo == "string_too_long":
        return f"{nome}: máximo de {ctx.get('max_length')} caracteres."
    if tipo in ("greater_than", "greater_than_equal"):
        return f"{nome}: valor deve ser maior{' ou igual' if tipo.endswith('equal') else ''} a {ctx.get('gt', ctx.get('ge'))}."
    if tipo in ("less_than", "less_than_equal"):
        return f"{nome}: valor acima do permitido."
    if tipo == "value_error" and "email" in str(campo):
        return f"{nome}: informe um e-mail válido."
    if tipo == "value_error":
        return f"{nome}: {str(erro.get('msg', '')).replace('Value error, ', '')}"
    if tipo.startswith(("int", "decimal", "float")):
        return f"{nome}: informe um número válido."
    if tipo.startswith("date"):
        return f"{nome}: informe uma data válida."
    return f"{nome}: valor inválido."


@app.exception_handler(RequestValidationError)
async def erro_validacao(_: Request, exc: RequestValidationError):
    mensagens = list(dict.fromkeys(_mensagem(e) for e in exc.errors()))
    return JSONResponse({"detail": " ".join(mensagens), "erros": mensagens}, status_code=422)


@app.exception_handler(mysql.connector.Error)
async def erro_banco(_: Request, exc: mysql.connector.Error):
    log.exception("Erro de banco de dados: %s", exc)
    return JSONResponse({"detail": "Ocorreu um erro ao acessar o banco de dados. Tente novamente."}, status_code=500)


@app.exception_handler(StarletteHTTPException)
async def erro_http(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404 and not request.url.path.startswith("/api/") and (config.WEB_DIR / "index.html").is_file():
        # Qualquer endereço desconhecido volta para o site.
        from fastapi.responses import FileResponse

        return FileResponse(config.WEB_DIR / "index.html")
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


@app.get("/api/saude", include_in_schema=False)
def saude():
    return {"status": "online"}


# Páginas do site. Na Vercel a pasta "public" é servida pela CDN e não vai junto com a
# função Python; por isso o servidor só entrega os arquivos quando a pasta existe.
if config.WEB_DIR.is_dir():
    app.mount("/", StaticFiles(directory=config.WEB_DIR, html=True), name="site")
