"""Geração de documentos PDF e planilhas Excel com a identidade da Ideal Oficina."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from backend import db
from backend.services.ordens import label

BRASILIA = timezone(timedelta(hours=-3), "America/Sao_Paulo")

AZUL = colors.HexColor("#0B1F3A")
LARANJA = colors.HexColor("#F97316")
CINZA = colors.HexColor("#64748B")
LINHA = colors.HexColor("#E2E8F0")
FUNDO = colors.HexColor("#F1F5F9")

_estilos = getSampleStyleSheet()
TXT = ParagraphStyle("txt", parent=_estilos["Normal"], fontName="Helvetica", fontSize=9, leading=12)
TXT_PEQ = ParagraphStyle("peq", parent=TXT, fontSize=8, textColor=CINZA, leading=10)
TITULO = ParagraphStyle("tit", parent=TXT, fontName="Helvetica-Bold", fontSize=11, textColor=AZUL, spaceBefore=8,
                        spaceAfter=4)
DIREITA = ParagraphStyle("dir", parent=TXT, alignment=TA_RIGHT)


def moeda(valor) -> str:
    v = Decimal(valor or 0).quantize(Decimal("0.01"))
    inteiro, dec = f"{v:,.2f}".split(".")
    return f"R$ {inteiro.replace(',', '.')},{dec}"


def data_br(valor) -> str:
    if not valor:
        return "-"
    if isinstance(valor, str):
        try:
            valor = datetime.fromisoformat(valor)
        except ValueError:
            return valor
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y %H:%M")
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    return str(valor)


def _esc(texto) -> str:
    return (str(texto or "-")).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")


def oficina():
    linhas = db.fetch_all("SELECT chave, valor FROM configuracoes WHERE chave LIKE 'oficina_%' OR chave LIKE 'orcamento_%'")
    return {r["chave"]: r["valor"] for r in linhas}


def _cabecalho(canvas, doc, titulo, subtitulo, dados_oficina):
    canvas.saveState()
    largura, altura = doc.pagesize
    canvas.setFillColor(AZUL)
    canvas.rect(0, altura - 30 * mm, largura, 30 * mm, fill=1, stroke=0)
    # logotipo: engrenagem estilizada
    cx, cy = 22 * mm, altura - 15 * mm
    canvas.setFillColor(LARANJA)
    canvas.circle(cx, cy, 7 * mm, fill=1, stroke=0)
    canvas.setFillColor(AZUL)
    canvas.circle(cx, cy, 3 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 16)
    canvas.drawString(33 * mm, altura - 13 * mm, dados_oficina.get("oficina_nome") or "Ideal Oficina")
    canvas.setFont("Helvetica", 8)
    info = " · ".join(x for x in [dados_oficina.get("oficina_cnpj") and f"CNPJ {dados_oficina['oficina_cnpj']}",
                                   dados_oficina.get("oficina_telefone"), dados_oficina.get("oficina_email")] if x)
    canvas.drawString(33 * mm, altura - 18 * mm, info or "Gestão de oficina mecânica")
    if dados_oficina.get("oficina_endereco"):
        canvas.drawString(33 * mm, altura - 22 * mm, dados_oficina["oficina_endereco"])
    canvas.setFont("Helvetica-Bold", 13)
    canvas.drawRightString(largura - 12 * mm, altura - 13 * mm, titulo)
    canvas.setFont("Helvetica", 9)
    canvas.drawRightString(largura - 12 * mm, altura - 19 * mm, subtitulo)
    canvas.setFillColor(CINZA)
    canvas.setFont("Helvetica", 7)
    canvas.drawString(12 * mm, 8 * mm, f"Documento gerado em {datetime.now(BRASILIA).strftime('%d/%m/%Y %H:%M')}")
    canvas.drawRightString(largura - 12 * mm, 8 * mm, f"Página {doc.page}")
    canvas.restoreState()


def _doc(buffer, pagesize=A4):
    return SimpleDocTemplate(buffer, pagesize=pagesize, leftMargin=12 * mm, rightMargin=12 * mm,
                             topMargin=36 * mm, bottomMargin=16 * mm)


def _tabela(linhas, larguras, cabecalho=True, alinhar_direita_de=None):
    t = Table(linhas, colWidths=larguras, repeatRows=1 if cabecalho else 0)
    estilo = [
        ("FONT", (0, 0), (-1, -1), "Helvetica", 8.5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINHA),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if cabecalho:
        estilo += [("BACKGROUND", (0, 0), (-1, 0), FUNDO), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.5),
                   ("TEXTCOLOR", (0, 0), (-1, 0), AZUL)]
    if alinhar_direita_de is not None:
        estilo.append(("ALIGN", (alinhar_direita_de, 0), (-1, -1), "RIGHT"))
    t.setStyle(TableStyle(estilo))
    return t


def _blocos_os(dados, largura):
    o = dados["ordem"]
    info = [
        [Paragraph(f"<b>Cliente</b><br/>{_esc(o['cliente_nome'])}<br/>{_esc(o.get('cliente_telefone'))}"
                   f"{'<br/>' + _esc(o['cliente_documento']) if o.get('cliente_documento') else ''}", TXT),
         Paragraph(f"<b>Veículo</b><br/>{_esc(o['marca'])} {_esc(o['modelo'])} · {_esc(o.get('cor'))}<br/>"
                   f"Placa <b>{_esc(o['placa'])}</b> · Ano {_esc(o.get('ano_fabricacao'))}/{_esc(o.get('ano_modelo'))}"
                   f"<br/>KM de entrada: {o['km_entrada']:,}".replace(",", "."), TXT),
         Paragraph(f"<b>Atendimento</b><br/>Entrada: {data_br(o['data_entrada'])}<br/>"
                   f"Previsão: {data_br(o.get('previsao_entrega'))}<br/>Mecânico: {_esc(o.get('mecanico_nome'))}", TXT)],
    ]
    t = Table(info, colWidths=[largura / 3] * 3)
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, LINHA), ("INNERGRID", (0, 0), (-1, -1), 0.6, LINHA),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 6),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return [t, Paragraph("Problema relatado pelo cliente", TITULO), Paragraph(_esc(o["problema_relatado"]), TXT),
            Paragraph("Diagnóstico técnico", TITULO), Paragraph(_esc(o.get("diagnostico") or "Não registrado."), TXT)]


def _itens(servicos, pecas, largura):
    blocos = [Paragraph("Serviços", TITULO)]
    linhas = [["Descrição", "Tipo", "Horas", "Valor"]]
    for s in servicos:
        linhas.append([Paragraph(_esc(s["descricao"]), TXT), "Mão de obra" if s["tipo"] == "mao_obra" else "Outro",
                       str(s.get("horas") or 0), moeda(s["valor"])])
    if len(linhas) == 1:
        linhas.append(["Nenhum serviço registrado", "", "", ""])
    blocos.append(_tabela(linhas, [largura * .55, largura * .17, largura * .1, largura * .18], alinhar_direita_de=2))
    blocos.append(Paragraph("Peças", TITULO))
    linhas = [["Código", "Peça", "Qtd.", "Unitário", "Total"]]
    for p in pecas:
        linhas.append([p.get("sku", ""), Paragraph(_esc(p["nome"]), TXT), str(p["quantidade"]),
                       moeda(p["preco_unitario"]), moeda(p["total"])])
    if len(linhas) == 1:
        linhas.append(["", "Nenhuma peça registrada", "", "", ""])
    blocos.append(_tabela(linhas, [largura * .15, largura * .45, largura * .1, largura * .15, largura * .15],
                          alinhar_direita_de=2))
    return blocos


def _resumo(valores, largura, extra=None):
    linhas = [
        ["Mão de obra", moeda(valores["valor_mao_obra"])],
        ["Peças", moeda(valores["valor_pecas"])],
        ["Outros serviços", moeda(valores["valor_outros"])],
        ["Descontos", "- " + moeda(valores["desconto"])],
        ["VALOR TOTAL", moeda(valores["valor_total"])],
    ] + (extra or [])
    t = Table(linhas, colWidths=[largura * .25, largura * .2], hAlign="RIGHT")
    t.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), "Helvetica", 9), ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINHA),
        ("BACKGROUND", (0, 4), (-1, 4), AZUL), ("TEXTCOLOR", (0, 4), (-1, 4), colors.white),
        ("FONT", (0, 4), (-1, 4), "Helvetica-Bold", 10),
    ]))
    return t


def _assinaturas(largura):
    t = Table([["", "", ""], ["Assinatura do cliente", "", "Responsável pela oficina"]],
              colWidths=[largura * .42, largura * .16, largura * .42], rowHeights=[18 * mm, 6 * mm])
    t.setStyle(TableStyle([("LINEABOVE", (0, 1), (0, 1), 0.8, AZUL), ("LINEABOVE", (2, 1), (2, 1), 0.8, AZUL),
                           ("ALIGN", (0, 1), (-1, 1), "CENTER"), ("FONT", (0, 1), (-1, 1), "Helvetica", 8),
                           ("TEXTCOLOR", (0, 1), (-1, 1), CINZA)]))
    return t


def pdf_ordem(dados) -> bytes:
    o = dados["ordem"]
    buf = BytesIO()
    doc = _doc(buf)
    largura = doc.width
    of = oficina()
    hist = [Paragraph(f"Status atual: <b>{label(o['status'])}</b>", TXT)]
    elementos = _blocos_os(dados, largura) + _itens(dados["servicos"], dados["pecas"], largura)
    elementos += [Spacer(1, 6), _resumo(o, largura, [["Total pago", moeda(o["valor_pago"])],
                                                     ["Saldo", moeda(o["valor_total"] - o["valor_pago"])]])]
    if o.get("observacoes"):
        elementos += [Paragraph("Observações", TITULO), Paragraph(_esc(o["observacoes"]), TXT)]
    elementos += [Spacer(1, 6)] + hist + [Spacer(1, 14), _assinaturas(largura)]

    def _pag(c, d):
        _cabecalho(c, d, "ORDEM DE SERVIÇO", o["numero"], of)

    doc.build(elementos, onFirstPage=_pag, onLaterPages=_pag)
    return buf.getvalue()


def pdf_orcamento(dados, orc) -> bytes:
    o = dados["ordem"]
    buf = BytesIO()
    doc = _doc(buf)
    largura = doc.width
    of = oficina()
    copia = dict(dados)
    copia["ordem"] = {**o, "diagnostico": orc.get("diagnostico") or o.get("diagnostico")}
    elementos = _blocos_os(copia, largura)
    elementos += _itens(orc["itens"]["servicos"], orc["itens"]["pecas"], largura)
    elementos += [Spacer(1, 6), _resumo(orc, largura)]
    validade = of.get("orcamento_validade_dias") or "7"
    situacao = {"pendente": "Aguardando aprovação do cliente", "aprovado": "Aprovado",
                "recusado": "Recusado", "substituido": "Substituído por revisão"}[orc["status"]]
    texto = (f"Orçamento versão {orc['versao']} emitido em {data_br(orc['criado_em'])}. Validade: {validade} dias. "
             f"Situação: <b>{situacao}</b>.")
    if orc.get("decidido_em"):
        texto += f" Decisão registrada em {data_br(orc['decidido_em'])}."
    elementos += [Spacer(1, 8), Paragraph(texto, TXT)]
    if orc.get("observacoes"):
        elementos += [Paragraph("Observações", TITULO), Paragraph(_esc(orc["observacoes"]), TXT)]
    elementos += [Spacer(1, 6), Paragraph("Declaro estar de acordo com os serviços e valores descritos acima.", TXT_PEQ),
                  Spacer(1, 10), _assinaturas(largura)]

    def _pag(c, d):
        _cabecalho(c, d, "ORÇAMENTO", f"{o['numero']} · v{orc['versao']}", of)

    doc.build(elementos, onFirstPage=_pag, onLaterPages=_pag)
    return buf.getvalue()


def _formatar(valor, tipo):
    if valor is None:
        return "-"
    if tipo == "moeda":
        return moeda(valor)
    if tipo == "data":
        return data_br(valor)
    if tipo == "numero" and isinstance(valor, (int, float, Decimal)):
        return f"{valor:,.2f}".rstrip("0").rstrip(".").replace(",", "X").replace(".", ",").replace("X", ".")
    return str(valor)


def pdf_relatorio(relatorio) -> bytes:
    buf = BytesIO()
    doc = _doc(buf, landscape(A4) if len(relatorio["colunas"]) > 5 else A4)
    largura = doc.width
    of = oficina()
    cols = relatorio["colunas"]
    linhas = [[c["titulo"] for c in cols]]
    for r in relatorio["linhas"]:
        linhas.append([Paragraph(_esc(_formatar(r.get(c["campo"]), c.get("tipo"))), TXT) for c in cols])
    if len(linhas) == 1:
        linhas.append(["Nenhum registro no período."] + [""] * (len(cols) - 1))
    elementos = [Paragraph(_esc(relatorio["titulo"]), TITULO), Paragraph(_esc(relatorio.get("periodo", "")), TXT_PEQ),
                 Spacer(1, 6), _tabela(linhas, [largura / len(cols)] * len(cols))]
    if relatorio.get("resumo"):
        elementos += [Spacer(1, 8)] + [Paragraph(f"<b>{_esc(k)}:</b> {_esc(v)}", TXT) for k, v in relatorio["resumo"]]

    def _pag(c, d):
        _cabecalho(c, d, "RELATÓRIO", relatorio["titulo"], of)

    doc.build(elementos, onFirstPage=_pag, onLaterPages=_pag)
    return buf.getvalue()


def excel_relatorio(relatorio) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Relatório"
    ws["A1"] = f"Ideal Oficina — {relatorio['titulo']}"
    ws["A1"].font = Font(bold=True, size=14, color="0B1F3A")
    ws["A2"] = relatorio.get("periodo", "")
    cols = relatorio["colunas"]
    for i, c in enumerate(cols, start=1):
        cel = ws.cell(row=4, column=i, value=c["titulo"])
        cel.font = Font(bold=True, color="FFFFFF")
        cel.fill = PatternFill("solid", fgColor="0B1F3A")
        cel.alignment = Alignment(horizontal="center")
        ws.column_dimensions[get_column_letter(i)].width = max(14, len(c["titulo"]) + 4)
    for r_idx, r in enumerate(relatorio["linhas"], start=5):
        for c_idx, c in enumerate(cols, start=1):
            v = r.get(c["campo"])
            if isinstance(v, Decimal):
                v = float(v)
            cel = ws.cell(row=r_idx, column=c_idx, value=v)
            if c.get("tipo") == "moeda":
                cel.number_format = '"R$" #,##0.00'
            elif c.get("tipo") == "data" and v:
                cel.number_format = "DD/MM/YYYY"
    linha = 6 + len(relatorio["linhas"])
    for k, v in relatorio.get("resumo", []):
        ws.cell(row=linha, column=1, value=k).font = Font(bold=True)
        ws.cell(row=linha, column=2, value=v)
        linha += 1
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
