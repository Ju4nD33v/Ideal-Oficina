from fastapi import APIRouter, Depends, HTTPException, Query, Request
from mysql.connector import IntegrityError

from backend import config, db
from backend.models import ESPECIALIDADES, MecanicoIn
from backend.security import Usuario, auditar, hash_senha, ip_de, equipe, somente_admin, usuario_atual, validar_forca_senha
from backend.services.ordens import STATUS_ABERTOS, STATUS_POS_SERVICO

router = APIRouter(prefix="/api/mecanicos", tags=["Mecânicos"])

_ABERTOS = ",".join(f"'{s}'" for s in STATUS_ABERTOS if s not in STATUS_POS_SERVICO and s != 'agendado')
_CONCLUIDOS = ",".join(f"'{s}'" for s in STATUS_POS_SERVICO)


@router.get("/especialidades")
def especialidades(_: Usuario = Depends(usuario_atual)):
    return ESPECIALIDADES


@router.get("")
def listar(q: str = Query("", max_length=80), situacao: str = Query("ativos", pattern="^(ativos|inativos|todos)$"),
           page: int = 1, page_size: int = 15, _: Usuario = Depends(somente_admin)):
    where, params = ["1=1"], []
    if situacao != "todos":
        where.append("m.ativo = %s")
        params.append(1 if situacao == "ativos" else 0)
    if q.strip():
        termo = f"%{q.strip()}%"
        where.append("(m.nome LIKE %s OR m.email LIKE %s OR m.especialidade LIKE %s)")
        params += [termo, termo, termo]
    return db.paginate(
        "m.id, m.nome, m.email, m.telefone, m.especialidade, m.data_contratacao, m.ativo, m.demo, m.usuario_id, "
        "m.valor_hora, u.ativo AS acesso_ativo, "
        f"(SELECT COUNT(*) FROM ordens_servico o WHERE o.mecanico_id = m.id AND o.status IN ({_ABERTOS})) AS em_andamento, "
        f"(SELECT COUNT(*) FROM ordens_servico o WHERE o.mecanico_id = m.id AND o.status IN ({_CONCLUIDOS})) AS concluidas "
        f"||| FROM mecanicos m LEFT JOIN usuarios u ON u.id = m.usuario_id WHERE {' AND '.join(where)}",
        params, "m.nome", page, page_size,
    )


@router.get("/opcoes")
def opcoes(_: Usuario = Depends(equipe)):
    return db.fetch_all("SELECT id, nome, especialidade FROM mecanicos WHERE ativo = 1 ORDER BY nome")


def dados_mecanico(mid: int):
    mec = db.fetch_one(
        "SELECT m.*, u.email AS usuario_email, u.ativo AS acesso_ativo, u.ultimo_login, u.cargo FROM mecanicos m "
        "LEFT JOIN usuarios u ON u.id = m.usuario_id WHERE m.id = %s", (mid,),
    )
    if not mec:
        raise HTTPException(404, "Mecânico não encontrado.")
    ordens = db.fetch_all(
        "SELECT o.id, o.numero, o.status, o.data_entrada, o.previsao_entrega, o.data_conclusao, o.problema_relatado, "
        "o.valor_mao_obra, v.placa, v.marca, v.modelo FROM ordens_servico o JOIN veiculos v ON v.id = o.veiculo_id "
        "WHERE o.mecanico_id = %s ORDER BY o.data_entrada DESC", (mid,),
    )
    horas = db.fetch_one(
        "SELECT COALESCE(SUM(horas),0) AS horas, COALESCE(SUM(CASE WHEN tipo='mao_obra' THEN valor END),0) AS valor, "
        "COUNT(*) AS servicos FROM os_servicos WHERE mecanico_id = %s", (mid,),
    )
    atividades = []
    if mec["usuario_id"]:
        atividades = db.fetch_all(
            "SELECT h.descricao, h.criado_em, h.tipo, o.numero, o.id AS os_id FROM os_historico h "
            "JOIN ordens_servico o ON o.id = h.os_id WHERE h.usuario_id = %s ORDER BY h.criado_em DESC LIMIT 30",
            (mec["usuario_id"],),
        )
    abertos = set(STATUS_ABERTOS) - STATUS_POS_SERVICO
    return {
        "mecanico": mec,
        "em_andamento": [o for o in ordens if o["status"] in abertos],
        "concluidas": [o for o in ordens if o["status"] in STATUS_POS_SERVICO],
        "todas": ordens,
        "horas_trabalhadas": horas["horas"],
        "valor_mao_obra": horas["valor"],
        "qtd_servicos": horas["servicos"],
        "atividades": atividades,
    }


@router.get("/{mid}")
def detalhe(mid: int, usuario: Usuario = Depends(usuario_atual)):
    if not usuario.is_admin and usuario.mecanico_id != mid:
        raise HTTPException(403, "Você só pode consultar o seu próprio painel.")
    return dados_mecanico(mid)


def _salvar_acesso(cur, dados: MecanicoIn, usuario_id):
    """Cria ou atualiza o usuário de acesso vinculado ao mecânico."""
    if config.MODO_DEMO:
        # Na demonstração os acessos (e-mail, senha, ativação) não são alterados.
        return usuario_id
    if usuario_id:
        cur.execute(
            "UPDATE usuarios SET nome=%s, email=%s, ativo=%s, sessao_versao = sessao_versao + %s WHERE id=%s",
            (dados.nome, dados.email.lower(), dados.ativo, 0 if dados.ativo else 1, usuario_id),
        )
        if dados.senha:
            validar_forca_senha(dados.senha)
            cur.execute("UPDATE usuarios SET senha_hash=%s, sessao_versao = sessao_versao + 1 WHERE id=%s",
                        (hash_senha(dados.senha), usuario_id))
        return usuario_id
    if not dados.criar_acesso:
        return None
    if not dados.senha:
        raise HTTPException(422, "Informe uma senha inicial para criar o acesso do mecânico.")
    validar_forca_senha(dados.senha)
    cur.execute(
        "INSERT INTO usuarios (nome, email, senha_hash, perfil, ativo) VALUES (%s,%s,%s,'mecanico',%s)",
        (dados.nome, dados.email.lower(), hash_senha(dados.senha), dados.ativo),
    )
    return cur.lastrowid


@router.post("", status_code=201)
def criar(dados: MecanicoIn, request: Request, admin: Usuario = Depends(somente_admin)):
    try:
        with db.transaction() as cur:
            usuario_id = _salvar_acesso(cur, dados, None)
            cur.execute(
                "INSERT INTO mecanicos (usuario_id, nome, email, telefone, especialidade, data_contratacao, valor_hora, "
                "comissao_percentual, ativo) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (usuario_id, dados.nome, dados.email.lower(), dados.telefone, dados.especialidade,
                 dados.data_contratacao, dados.valor_hora, dados.comissao_percentual, dados.ativo),
            )
            mid = cur.lastrowid
            if usuario_id:
                cur.execute("UPDATE usuarios SET cargo = %s WHERE id = %s", ((dados.cargo or "").strip() or None, usuario_id))
            auditar(cur, admin, "mecanico_criado", "mecanico", mid,
                    f"Mecânico {dados.nome} ({dados.especialidade}) cadastrado"
                    + (" com acesso ao sistema." if usuario_id else "."), ip_de(request))
    except IntegrityError:
        raise HTTPException(409, "Já existe um usuário com este e-mail.")
    return {"id": mid, "message": "Mecânico cadastrado com sucesso."}


@router.put("/{mid}")
def atualizar(mid: int, dados: MecanicoIn, request: Request, admin: Usuario = Depends(somente_admin)):
    try:
        with db.transaction() as cur:
            cur.execute("SELECT usuario_id FROM mecanicos WHERE id = %s FOR UPDATE", (mid,))
            mec = cur.fetchone()
            if not mec:
                raise HTTPException(404, "Mecânico não encontrado.")
            usuario_id = _salvar_acesso(cur, dados, mec["usuario_id"])
            cur.execute(
                "UPDATE mecanicos SET usuario_id=%s, nome=%s, email=%s, telefone=%s, especialidade=%s, "
                "data_contratacao=%s, valor_hora=%s, comissao_percentual=%s, ativo=%s WHERE id=%s",
                (usuario_id, dados.nome, dados.email.lower(), dados.telefone, dados.especialidade,
                 dados.data_contratacao, dados.valor_hora, dados.comissao_percentual, dados.ativo, mid),
            )
            if usuario_id:
                cur.execute("UPDATE usuarios SET cargo = %s WHERE id = %s", ((dados.cargo or "").strip() or None, usuario_id))
            auditar(cur, admin, "mecanico_alterado", "mecanico", mid,
                    f"Cadastro do mecânico {dados.nome} atualizado ({'ativo' if dados.ativo else 'inativo'}).",
                    ip_de(request))
    except IntegrityError:
        raise HTTPException(409, "Já existe um usuário com este e-mail.")
    return {"message": "Mecânico atualizado com sucesso."}
