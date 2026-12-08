"""Permissões configuráveis do perfil Mecânico · gestão.

O administrador tem acesso completo e o cliente só enxerga o que é dele (regras
fixas). Para o perfil Mecânico, o administrador liga ou desliga cada permissão na
tela "Usuários e permissões"; os valores padrão seguem a matriz de acesso da oficina.
"""
import json

from fastapi import HTTPException

from backend import db

# (grupo, chave, rótulo, padrão para mecânicos)
PERMISSOES = [
    ("Ordens de serviço", "os_editar", "Abrir e editar OS", True),
    ("Ordens de serviço", "os_mover", "Mover carro entre etapas do pátio", True),
    ("Ordens de serviço", "os_cancelar", "Cancelar OS", False),
    ("Orçamento e preços", "orcamento_enviar", "Montar e enviar orçamento ao cliente", True),
    ("Orçamento e preços", "desconto_acima_5", "Dar desconto acima de 5%", False),
    ("Orçamento e preços", "precos_alterar", "Alterar tabela de preços", False),
    ("Estoque", "estoque_baixa", "Dar baixa em peças", True),
    ("Estoque", "estoque_pedir", "Pedir reposição ao fornecedor", True),
    ("Estoque", "estoque_custo", "Ver custo de compra das peças", False),
    ("Financeiro", "caixa_dia", "Ver caixa do dia e registrar pagamentos", True),
    ("Financeiro", "comissao_propria", "Ver comissão própria", True),
    ("Financeiro", "relatorios", "Ver faturamento e relatórios da oficina", False),
]
ROTULO = {p[1]: p[2] for p in PERMISSOES}
PADRAO = {p[1]: p[3] for p in PERMISSOES}


def carregar() -> dict:
    """Permissões atuais do perfil Mecânico (padrão + o que o administrador alterou)."""
    bruto = db.scalar("SELECT valor FROM configuracoes WHERE chave = 'permissoes_mecanico'")
    try:
        salvas = json.loads(bruto) if bruto else {}
    except ValueError:
        salvas = {}
    return {chave: bool(salvas.get(chave, padrao)) for chave, padrao in PADRAO.items()}


def salvar(cur, valores: dict) -> dict:
    atuais = carregar()
    for chave in PADRAO:
        if chave in valores:
            atuais[chave] = bool(valores[chave])
    cur.execute(
        "INSERT INTO configuracoes (chave, valor) VALUES ('permissoes_mecanico', %s) "
        "ON DUPLICATE KEY UPDATE valor = VALUES(valor)",
        (json.dumps(atuais),),
    )
    return atuais


def pode(usuario, chave: str) -> bool:
    if usuario.perfil == "admin":
        return True
    if usuario.perfil != "mecanico":
        return False
    return carregar().get(chave, False)


def exigir(usuario, chave: str):
    if not pode(usuario, chave):
        raise HTTPException(403, f"Seu perfil não tem a permissão \"{ROTULO.get(chave, chave)}\". "
                                 "Fale com o administrador da oficina.")


def do_usuario(usuario) -> dict:
    """Mapa de permissões entregue à interface para montar menus e botões."""
    if usuario.perfil == "admin":
        return {chave: True for chave in PADRAO}
    if usuario.perfil == "mecanico":
        return carregar()
    return {chave: False for chave in PADRAO}
