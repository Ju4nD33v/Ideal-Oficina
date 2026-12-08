"""Inspeção do veículo (com fotos e vídeos), mensagens com o cliente e envio ao cliente."""
import base64
import binascii
import re
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response

from backend import config, db
from backend.models import InspecaoIn, MensagemIn, MidiaIn
from backend.security import Usuario, auditar, ip_de, usuario_atual
from backend.services.ordens import carregar_para_alteracao, exigir_acesso_escrita, exigir_editavel, historico

router = APIRouter(tags=["Atendimento"])

# A Vercel aceita requisições de até 4,5 MB; em base64 o arquivo cresce ~33%.
LIMITE_BYTES = 3 * 1024 * 1024
LIMITE_POR_OS = 30
ASSINATURAS = {
    "image/jpeg": lambda b: b[:3] == b"\xff\xd8\xff",
    "image/png": lambda b: b[:8] == b"\x89PNG\r\n\x1a\n",
    "image/webp": lambda b: b[:4] == b"RIFF" and b[8:12] == b"WEBP",
    "video/mp4": lambda b: b[4:8] == b"ftyp",
    "video/quicktime": lambda b: b[4:8] == b"ftyp" or b[4:8] in (b"moov", b"mdat", b"wide"),
    "video/webm": lambda b: b[:4] == b"\x1a\x45\xdf\xa3",
}


def _somente_equipe(usuario: Usuario):
    if not usuario.is_equipe:
        raise HTTPException(403, "Você não tem permissão para acessar este recurso.")


# ------------------------------------------------------------------ inspeção
@router.put("/api/ordens/{os_id}/inspecao")
def salvar_inspecao(os_id: int, dados: InspecaoIn, request: Request, usuario: Usuario = Depends(usuario_atual)):
    _somente_equipe(usuario)
    with db.transaction() as cur:
        ordem = carregar_para_alteracao(cur, os_id)
        exigir_editavel(ordem)
        exigir_acesso_escrita(ordem, usuario)
        if ordem["status"] == "agendado":
            raise HTTPException(409, "Registre a entrada do veículo antes de fazer a inspeção.")
        cur.execute("DELETE FROM os_inspecao WHERE os_id = %s", (os_id,))
        for i, item in enumerate(dados.itens):
            cur.execute(
                "INSERT INTO os_inspecao (os_id, item, condicao, observacao, ordem, usuario_id, usuario_nome) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (os_id, item.item.strip(), item.condicao, (item.observacao or "").strip() or None, i,
                 usuario.id, usuario.nome),
            )
        urgentes = sum(1 for i in dados.itens if i.condicao == "urgente")
        atencao = sum(1 for i in dados.itens if i.condicao == "atencao")
        texto = f"Inspeção registrada: {len(dados.itens)} itens ({urgentes} urgente(s), {atencao} de atenção)."
        historico(cur, os_id, usuario, "inspecao", texto)
        if ordem["status"] == "aguardando_avaliacao" and dados.itens:
            from backend.services.ordens import aplicar_status
            aplicar_status(cur, ordem, "em_diagnostico", usuario, "Inspeção iniciada.")
        auditar(cur, usuario, "inspecao", "ordem", os_id, f"{ordem['numero']}: {texto}", ip_de(request))
    return {"message": "Inspeção salva."}


# ------------------------------------------------------------------ fotos e vídeos
def decodificar_midia(dados: MidiaIn) -> bytes:
    bruto = dados.conteudo.split(",", 1)[1] if dados.conteudo.startswith("data:") else dados.conteudo
    if len(bruto) > LIMITE_BYTES * 4 // 3 + 8:
        raise HTTPException(413, "Arquivo muito grande. O limite é de 3 MB por foto ou vídeo.")
    try:
        conteudo = base64.b64decode(bruto, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(422, "Arquivo inválido.") from None
    if len(conteudo) > LIMITE_BYTES:
        raise HTTPException(413, "Arquivo muito grande. O limite é de 3 MB por foto ou vídeo.")
    if dados.tipo == "foto" and not dados.mime.startswith("image/") or \
            dados.tipo == "video" and not dados.mime.startswith("video/"):
        raise HTTPException(422, "O tipo do arquivo não corresponde a foto ou vídeo.")
    if not ASSINATURAS[dados.mime](conteudo):
        raise HTTPException(422, "O conteúdo do arquivo não corresponde ao formato informado.")
    return conteudo


@router.post("/api/ordens/{os_id}/midias", status_code=201)
def enviar_midia(os_id: int, dados: MidiaIn, request: Request, usuario: Usuario = Depends(usuario_atual)):
    _somente_equipe(usuario)
    conteudo = decodificar_midia(dados)
    with db.transaction() as cur:
        ordem = carregar_para_alteracao(cur, os_id)
        exigir_editavel(ordem)
        exigir_acesso_escrita(ordem, usuario)
        cur.execute("SELECT COUNT(*) AS n FROM os_midias WHERE os_id = %s", (os_id,))
        if cur.fetchone()["n"] >= LIMITE_POR_OS:
            raise HTTPException(409, f"Limite de {LIMITE_POR_OS} fotos e vídeos por OS atingido.")
        cur.execute(
            "INSERT INTO os_midias (os_id, tipo, mime, legenda, tamanho, conteudo, usuario_id, usuario_nome) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            (os_id, dados.tipo, dados.mime, (dados.legenda or "").strip() or None, len(conteudo), conteudo,
             usuario.id, usuario.nome),
        )
        mid = cur.lastrowid
        nome = "Foto" if dados.tipo == "foto" else "Vídeo"
        historico(cur, os_id, usuario, "inspecao", f"{nome} da inspeção enviada" +
                  (f": {dados.legenda}." if dados.legenda else "."))
        auditar(cur, usuario, "midia_enviada", "ordem", os_id, f"{ordem['numero']}: {nome.lower()} enviada.",
                ip_de(request))
    return {"id": mid, "message": f"{nome} enviada."}


@router.delete("/api/ordens/{os_id}/midias/{mid}")
def remover_midia(os_id: int, mid: int, request: Request, usuario: Usuario = Depends(usuario_atual)):
    _somente_equipe(usuario)
    with db.transaction() as cur:
        ordem = carregar_para_alteracao(cur, os_id)
        exigir_editavel(ordem)
        exigir_acesso_escrita(ordem, usuario)
        cur.execute("SELECT tipo, legenda FROM os_midias WHERE id = %s AND os_id = %s", (mid, os_id))
        m = cur.fetchone()
        if not m:
            raise HTTPException(404, "Arquivo não encontrado nesta OS.")
        cur.execute("DELETE FROM os_midias WHERE id = %s", (mid,))
        historico(cur, os_id, usuario, "inspecao", f"{'Foto' if m['tipo'] == 'foto' else 'Vídeo'} removida.")
        auditar(cur, usuario, "midia_removida", "ordem", os_id, f"{ordem['numero']}: arquivo de inspeção removido.",
                ip_de(request))
    return {"message": "Arquivo removido."}


def resposta_midia(mid: int, cliente_id=None):
    sql = ("SELECT m.mime, m.conteudo FROM os_midias m JOIN ordens_servico o ON o.id = m.os_id WHERE m.id = %s"
           + (" AND o.cliente_id = %s" if cliente_id else ""))
    m = db.fetch_one(sql, (mid, cliente_id) if cliente_id else (mid,))
    if not m:
        raise HTTPException(404, "Arquivo não encontrado.")
    return Response(bytes(m["conteudo"]), media_type=m["mime"],
                    headers={"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff"})


@router.get("/api/midias/{mid}")
def ver_midia(mid: int, usuario: Usuario = Depends(usuario_atual)):
    _somente_equipe(usuario)
    return resposta_midia(mid)


# ------------------------------------------------------------------ mensagens
@router.get("/api/ordens/{os_id}/mensagens")
def mensagens(os_id: int, usuario: Usuario = Depends(usuario_atual)):
    _somente_equipe(usuario)
    if not db.fetch_one("SELECT id FROM ordens_servico WHERE id = %s", (os_id,)):
        raise HTTPException(404, "Ordem de serviço não encontrada.")
    db.execute("UPDATE os_mensagens SET lida = 1 WHERE os_id = %s AND autor = 'cliente' AND lida = 0", (os_id,))
    return db.fetch_all("SELECT * FROM os_mensagens WHERE os_id = %s ORDER BY criado_em, id", (os_id,))


@router.post("/api/ordens/{os_id}/mensagens", status_code=201)
def enviar_mensagem(os_id: int, dados: MensagemIn, usuario: Usuario = Depends(usuario_atual)):
    _somente_equipe(usuario)
    texto = dados.texto.strip()
    if not texto:
        raise HTTPException(422, "Escreva a mensagem.")
    with db.transaction() as cur:
        cur.execute("SELECT id FROM ordens_servico WHERE id = %s", (os_id,))
        if not cur.fetchone():
            raise HTTPException(404, "Ordem de serviço não encontrada.")
        cur.execute("INSERT INTO os_mensagens (os_id, autor, usuario_id, usuario_nome, texto) "
                    "VALUES (%s,'oficina',%s,%s,%s)", (os_id, usuario.id, usuario.nome, texto))
    return {"message": "Mensagem enviada."}


@router.get("/api/mensagens")
def caixa_de_mensagens(usuario: Usuario = Depends(usuario_atual)):
    """Conversas com clientes, da mais recente para a mais antiga."""
    _somente_equipe(usuario)
    return db.fetch_all(
        "SELECT o.id AS os_id, o.numero, o.status, c.nome AS cliente_nome, v.placa, v.modelo, "
        "MAX(mg.criado_em) AS ultima_em, "
        "SUM(mg.autor = 'cliente' AND mg.lida = 0) AS novas, "
        "(SELECT texto FROM os_mensagens x WHERE x.os_id = o.id ORDER BY x.criado_em DESC, x.id DESC LIMIT 1) AS ultima, "
        "(SELECT autor FROM os_mensagens x WHERE x.os_id = o.id ORDER BY x.criado_em DESC, x.id DESC LIMIT 1) AS ultimo_autor "
        "FROM os_mensagens mg JOIN ordens_servico o ON o.id = mg.os_id JOIN clientes c ON c.id = o.cliente_id "
        "JOIN veiculos v ON v.id = o.veiculo_id GROUP BY o.id, o.numero, o.status, c.nome, v.placa, v.modelo "
        "ORDER BY ultima_em DESC LIMIT 100"
    )


# ------------------------------------------------------------------ envio ao cliente
@router.post("/api/ordens/{os_id}/enviar-cliente")
def enviar_ao_cliente(os_id: int, request: Request, usuario: Usuario = Depends(usuario_atual)):
    """Monta a mensagem de WhatsApp com o link do portal para o cliente acompanhar e aprovar."""
    _somente_equipe(usuario)
    with db.transaction() as cur:
        cur.execute(
            "SELECT o.id, o.numero, o.orcamento_status, o.valor_total, c.nome, c.telefone, c.usuario_id, v.modelo, v.placa "
            "FROM ordens_servico o JOIN clientes c ON c.id = o.cliente_id JOIN veiculos v ON v.id = o.veiculo_id "
            "WHERE o.id = %s", (os_id,))
        o = cur.fetchone()
        if not o:
            raise HTTPException(404, "Ordem de serviço não encontrada.")
        cur.execute("SELECT valor FROM configuracoes WHERE chave = 'oficina_nome'")
        oficina = (cur.fetchone() or {}).get("valor") or "Ideal Oficina"
        link = f"{config.SITE_URL.rstrip('/')}/#/portal/servicos/{o['id']}"
        primeiro_nome = o["nome"].split()[0]
        if o["orcamento_status"] == "pendente":
            corpo = (f"Olá, {primeiro_nome}! O orçamento do seu {o['modelo']} ({o['placa']}) na {oficina} está pronto: "
                     f"R$ {o['valor_total']:.2f}. Veja as fotos da inspeção e aprove pelo link: {link}")
        else:
            corpo = f"Olá, {primeiro_nome}! Acompanhe o serviço do seu {o['modelo']} ({o['placa']}) na {oficina}: {link}"
        if not o["usuario_id"]:
            corpo += " (peça à oficina o seu acesso ao portal do cliente)"
        digitos = re.sub(r"\D", "", o["telefone"] or "")
        if digitos and not digitos.startswith("55"):
            digitos = "55" + digitos
        historico(cur, os_id, usuario, "envio", "Atualização enviada ao cliente por WhatsApp.")
        auditar(cur, usuario, "os_enviada_cliente", "ordem", os_id, f"{o['numero']} enviada ao cliente.", ip_de(request))
    return {"whatsapp": f"https://wa.me/{digitos}?text={quote(corpo)}" if digitos else None, "texto": corpo,
            "link": link, "cliente_tem_acesso": bool(o["usuario_id"]), "message": "Mensagem pronta para envio."}
