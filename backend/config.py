"""Configurações do servidor do Ideal Oficina.

Os valores são lidos de variáveis de ambiente ou do arquivo ``senhas/.env``.
Nenhuma credencial fica gravada no código-fonte.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = BASE_DIR / "public"

# Verdadeiro quando o site está rodando na Vercel.
NA_VERCEL = bool(os.getenv("VERCEL"))

load_dotenv(BASE_DIR / "senhas" / ".env")
load_dotenv(BASE_DIR / ".env")


def _bool(nome: str, padrao: bool = False) -> bool:
    valor = os.getenv(nome)
    if valor is None:
        return padrao
    return valor.strip().lower() in {"1", "true", "sim", "yes", "on"}


DB_CONFIG = {
    "host": os.getenv("DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_DATABASE", "oficina_mecanica"),
}

# Bancos hospedados (TiDB Cloud, Aiven, PlanetScale...) exigem conexão TLS.
DB_SSL = _bool("DB_SSL", NA_VERCEL)
# Em ambiente serverless cada instância precisa de poucas conexões.
DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "2" if NA_VERCEL else "10"))

# Chave usada para assinar as sessões. Se não for definida, uma chave
# aleatória é gerada e guardada no próprio banco na primeira execução.
SECRET_KEY = os.getenv("SECRET_KEY", "")

SESSION_HOURS = int(os.getenv("SESSION_HOURS", "12"))
COOKIE_SECURE = _bool("COOKIE_SECURE", NA_VERCEL)

# Envio de e-mail (opcional) para recuperação de senha.
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", SMTP_USER)
_url_vercel = os.getenv("VERCEL_PROJECT_PRODUCTION_URL") or os.getenv("VERCEL_URL")
SITE_URL = os.getenv("SITE_URL") or (f"https://{_url_vercel}" if _url_vercel else "http://127.0.0.1:8000")

# Modo demonstração: só para um site separado, com um banco de dados próprio e vazio.
# Visitantes entram sem cadastro, a sessão expira sozinha e o banco é restaurado
# periodicamente. Nunca ligue esta opção no site oficial da oficina.
MODO_DEMO = _bool("MODO_DEMO")
DEMO_SESSAO_HORAS = max(1, int(os.getenv("DEMO_SESSAO_HORAS", "2")))
DEMO_RESTAURAR_HORAS = max(1, int(os.getenv("DEMO_RESTAURAR_HORAS", "24")))
