# -*- coding: utf-8 -*-
"""
Gerador da documentação técnica oficial em PDF do projeto PJ_Psicologa.

Arquivos gerados:
    docs/Documentacao_Sistema_Agendamento_Psicologa.pdf

Padrão editorial:
    - ReportLab com fontes Type1 padrão seguras (Helvetica / Courier)
    - Caracteres estritamente compatíveis com Latin-1 / WinAnsiEncoding
    - Ortografia completa em português (sem emojis ou símbolos fora de Latin-1)
    - Diagramas vetoriais nativos em ReportLab
    - Cabeçalho discreto e rodapé "Página X de Y" apenas nas páginas internas
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import List, Sequence, Tuple

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, StyleSheet1, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

# ---------------------------------------------------------------------------
# Constantes de Identidade Visual e Editorial
# ---------------------------------------------------------------------------
PAGE_W, PAGE_H = A4
MARGIN_L = 16 * mm
MARGIN_R = 16 * mm
MARGIN_T = 20.5 * mm
MARGIN_B = 16.5 * mm
CONTENT_W = PAGE_W - MARGIN_L - MARGIN_R  # 178 mm (~504.6 pt)

# Paleta clínica e profissional
C_PRIMARY = colors.HexColor("#0F4C5C")       # Azul-petróleo principal
C_PRIMARY_DARK = colors.HexColor("#09323D")  # Azul-petróleo profundo
C_SECONDARY = colors.HexColor("#2A9D8F")     # Verde-sálvia
C_SECONDARY_DARK = colors.HexColor("#1E756B")
C_SLATE = colors.HexColor("#334155")         # Cinza-ardósia (texto)
C_INK = colors.HexColor("#1E293B")           # Tinta escura (títulos internos)
C_MUTED = colors.HexColor("#64748B")         # Texto auxiliar / legendas
C_BORDER = colors.HexColor("#CBD5E1")        # Bordas suaves
C_BG_SOFT = colors.HexColor("#F1F5F9")       # Fundo cinza suave (zebra/caixas)
C_BG_MINT = colors.HexColor("#E6F4F1")       # Fundo verde-sálvia suave
C_BG_WARN = colors.HexColor("#FEF3C7")       # Fundo alerta sutil
C_WARN = colors.HexColor("#B45309")          # Destaque alerta sutil
C_BG_DANGER = colors.HexColor("#FEE2E2")     # Fundo ocupado/bloqueado
C_DANGER = colors.HexColor("#991B1B")        # Texto ocupado/bloqueado
C_BG_FREE = colors.HexColor("#DCFCE7")       # Fundo disponível
C_FREE = colors.HexColor("#166534")          # Texto disponível
C_WHITE = colors.white

# Metadados do documento
DOC_TITLE = "Sistema de Agendamento Web para Psicóloga"
DOC_SUBTITLE = "Documentação Técnica, Arquitetura, Segurança e Guia Operacional"
DOC_PROJECT = "PJ_Psicologa"
DOC_VERSION = "v1.1.0"
DOC_DATE = "Dezembro / 2026"
DOC_OUTPUT_REL = Path("docs") / "Documentacao_Sistema_Agendamento_Psicologa.pdf"


# ---------------------------------------------------------------------------
# Utilitário de Segurança de Encoding
# ---------------------------------------------------------------------------
def ensure_latin1(text: str) -> str:
    """Garante que o texto não contém caracteres fora de Latin-1."""
    bad = [ch for ch in text if ord(ch) > 255]
    if bad:
        uniq = ", ".join(f"U+{ord(c):04X}" for c in sorted(set(bad)))
        raise ValueError(f"Caractere fora de Latin-1 detectado: {uniq} em {text!r}")
    return text


# ---------------------------------------------------------------------------
# Canvas Numerado (Página X de Y)
# ---------------------------------------------------------------------------
class NumberedCanvas(canvas.Canvas):
    """Canvas de duas passagens para imprimir 'Página X de Y' com exatidão."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: List[dict] = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            if self._pageNumber > 1:
                self._draw_running_chrome(total_pages)
            super().showPage()
        super().save()

    def _draw_running_chrome(self, total_pages: int):
        self.saveState()

        # Cabeçalho discreto
        header_y = PAGE_H - 12.2 * mm
        self.setStrokeColor(C_BORDER)
        self.setLineWidth(0.55)
        self.line(MARGIN_L, header_y - 2.0 * mm, PAGE_W - MARGIN_R, header_y - 2.0 * mm)

        # Marcador verde-sálvia à esquerda do cabeçalho
        self.setFillColor(C_SECONDARY)
        self.rect(MARGIN_L, header_y - 2.35 * mm, 14 * mm, 0.85 * mm, stroke=0, fill=1)

        self.setFont("Helvetica-Bold", 7.8)
        self.setFillColor(C_PRIMARY)
        self.drawString(MARGIN_L, header_y, ensure_latin1(f"{DOC_PROJECT}  |  {DOC_TITLE}"))

        self.setFont("Helvetica", 7.4)
        self.setFillColor(C_MUTED)
        self.drawRightString(
            PAGE_W - MARGIN_R,
            header_y,
            ensure_latin1(f"Documentação Técnica  -  {DOC_VERSION}"),
        )

        # Rodapé discreto
        footer_y = 9.5 * mm
        self.setStrokeColor(C_BORDER)
        self.setLineWidth(0.5)
        self.line(MARGIN_L, footer_y + 4.0 * mm, PAGE_W - MARGIN_R, footer_y + 4.0 * mm)

        self.setFont("Helvetica", 7.3)
        self.setFillColor(C_MUTED)
        self.drawString(
            MARGIN_L,
            footer_y,
            ensure_latin1("Arquitetura: Flask + SQLAlchemy  |  Conformidade LGPD & SecOps  |  Uso Técnico"),
        )

        page_label = ensure_latin1(f"Página {self._pageNumber} de {total_pages}")
        self.setFont("Helvetica-Bold", 7.6)
        self.setFillColor(C_PRIMARY)
        self.drawRightString(PAGE_W - MARGIN_R, footer_y, page_label)

        self.restoreState()


# ---------------------------------------------------------------------------
# Desenho da Capa (Fundo Vetorial)
# ---------------------------------------------------------------------------
def draw_cover_background(canv: canvas.Canvas, doc):
    """Desenha elementos geométricos elegantes e sóbrios na capa."""
    canv.saveState()

    canv.setFillColor(C_WHITE)
    canv.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)

    # Faixa superior azul-petróleo (bloco hero)
    hero_h = 132 * mm
    canv.setFillColor(C_PRIMARY)
    canv.rect(0, PAGE_H - hero_h, PAGE_W, hero_h, stroke=0, fill=1)

    # Detalhe geométrico diagonal em azul-petróleo escuro
    path = canv.beginPath()
    path.moveTo(PAGE_W * 0.62, PAGE_H)
    path.lineTo(PAGE_W, PAGE_H)
    path.lineTo(PAGE_W, PAGE_H - hero_h)
    path.lineTo(PAGE_W * 0.45, PAGE_H - hero_h)
    path.close()
    canv.setFillColor(C_PRIMARY_DARK)
    canv.drawPath(path, stroke=0, fill=1)

    # Círculos abstratos discretos
    canv.setFillColor(colors.HexColor("#196475"))
    canv.circle(PAGE_W - 22 * mm, PAGE_H - 36 * mm, 46 * mm, stroke=0, fill=1)
    canv.setFillColor(C_SECONDARY)
    canv.setFillAlpha(0.18)
    canv.circle(PAGE_W - 35 * mm, PAGE_H - 96 * mm, 32 * mm, stroke=0, fill=1)
    canv.setFillAlpha(1.0)

    # Filete de acento verde-sálvia
    canv.setFillColor(C_SECONDARY)
    canv.rect(0, PAGE_H - hero_h - 3.2 * mm, PAGE_W, 3.2 * mm, stroke=0, fill=1)

    # Barra lateral vertical esquerda no corpo da capa
    canv.setFillColor(C_BG_MINT)
    canv.rect(0, 0, 9.5 * mm, PAGE_H - hero_h - 3.2 * mm, stroke=0, fill=1)
    canv.setFillColor(C_SECONDARY)
    canv.rect(9.5 * mm, 0, 0.9 * mm, PAGE_H - hero_h - 3.2 * mm, stroke=0, fill=1)

    # Ícone vetorial minimalista (cruz clínica)
    ix = MARGIN_L + 2 * mm
    iy = PAGE_H - 34 * mm
    canv.setFillColor(C_SECONDARY)
    canv.roundRect(ix, iy, 12 * mm, 12 * mm, 2.5 * mm, stroke=0, fill=1)
    canv.setFillColor(C_WHITE)
    canv.rect(ix + 4.8 * mm, iy + 2.4 * mm, 2.4 * mm, 7.2 * mm, stroke=0, fill=1)
    canv.rect(ix + 2.4 * mm, iy + 4.8 * mm, 7.2 * mm, 2.4 * mm, stroke=0, fill=1)

    canv.setFont("Helvetica-Bold", 10.5)
    canv.setFillColor(colors.HexColor("#CDEAE5"))
    canv.drawString(ix + 16 * mm, iy + 6.8 * mm, ensure_latin1("PROJETO PJ_PSICOLOGA"))
    canv.setFont("Helvetica", 8.2)
    canv.setFillColor(colors.HexColor("#9FC9C2"))
    canv.drawString(ix + 16 * mm, iy + 2.2 * mm, ensure_latin1("ESPECIFICAÇÃO & ARQUITETURA DE SOFTWARE"))

    # Título principal na capa
    canv.setFont("Helvetica-Bold", 25.5)
    canv.setFillColor(C_WHITE)
    canv.drawString(MARGIN_L + 2 * mm, PAGE_H - 63 * mm, ensure_latin1("Sistema de Agendamento"))
    canv.drawString(MARGIN_L + 2 * mm, PAGE_H - 74 * mm, ensure_latin1("Web para Psicóloga"))

    # Linha curta de destaque
    canv.setFillColor(C_SECONDARY)
    canv.rect(MARGIN_L + 2 * mm, PAGE_H - 81 * mm, 32 * mm, 1.4 * mm, stroke=0, fill=1)

    # Subtítulo
    canv.setFont("Helvetica", 12.2)
    canv.setFillColor(colors.HexColor("#E2EEF0"))
    canv.drawString(
        MARGIN_L + 2 * mm,
        PAGE_H - 92 * mm,
        ensure_latin1(DOC_SUBTITLE),
    )
    canv.setFont("Helvetica", 9.6)
    canv.setFillColor(colors.HexColor("#B8D4DA"))
    canv.drawString(
        MARGIN_L + 2 * mm,
        PAGE_H - 101 * mm,
        ensure_latin1(
            "Agenda responsiva, bloqueio automático de feriados, notificações bilaterais e conformidade LGPD."
        ),
    )

    # Selo de Conformidade LGPD / SecOps (largura calculada dinamicamente)
    badge_text = ensure_latin1("CONFORMIDADE LGPD  |  SECOPS READY  |  CSP ESTRITO")
    badge_font_size = 7.6
    txt_w = canv.stringWidth(badge_text, "Helvetica-Bold", badge_font_size)
    badge_x = MARGIN_L + 2 * mm
    badge_y = PAGE_H - 121 * mm
    badge_w = txt_w + 18.5 * mm
    badge_h = 10.6 * mm
    canv.setFillColor(C_WHITE)
    canv.setStrokeColor(C_SECONDARY)
    canv.setLineWidth(1.0)
    canv.roundRect(badge_x, badge_y, badge_w, badge_h, 5.3 * mm, stroke=1, fill=1)

    # Escudo minimalista dentro do selo
    sx = badge_x + 4.8 * mm
    sy = badge_y + 2.45 * mm
    shield = canv.beginPath()
    shield.moveTo(sx + 2.5 * mm, sy + 5.7 * mm)
    shield.lineTo(sx + 5.0 * mm, sy + 4.6 * mm)
    shield.lineTo(sx + 4.6 * mm, sy + 1.5 * mm)
    shield.lineTo(sx + 2.5 * mm, sy)
    shield.lineTo(sx + 0.4 * mm, sy + 1.5 * mm)
    shield.lineTo(sx, sy + 4.6 * mm)
    shield.close()
    canv.setFillColor(C_SECONDARY)
    canv.drawPath(shield, stroke=0, fill=1)

    canv.setFont("Helvetica-Bold", badge_font_size)
    canv.setFillColor(C_PRIMARY)
    canv.drawString(badge_x + 12.2 * mm, badge_y + 3.9 * mm, badge_text)

    # Rodapé discreto exclusivo da capa
    canv.setStrokeColor(C_BORDER)
    canv.setLineWidth(0.5)
    canv.line(MARGIN_L + 2 * mm, 18 * mm, PAGE_W - MARGIN_R, 18 * mm)
    canv.setFont("Helvetica", 7.8)
    canv.setFillColor(C_MUTED)
    canv.drawString(
        MARGIN_L + 2 * mm,
        12.5 * mm,
        ensure_latin1("Documento consolidado a partir de projeto_sistema_agendamento_psicologa.md"),
    )
    canv.setFont("Helvetica-Bold", 7.8)
    canv.setFillColor(C_PRIMARY)
    canv.drawRightString(PAGE_W - MARGIN_R, 12.5 * mm, ensure_latin1(f"Versão {DOC_VERSION}  -  {DOC_DATE}"))

    canv.restoreState()


# ---------------------------------------------------------------------------
# Estilos Tipográficos
# ---------------------------------------------------------------------------
def build_styles() -> StyleSheet1:
    ss = getSampleStyleSheet()

    ss.add(
        ParagraphStyle(
            name="SectionNum",
            fontName="Helvetica-Bold",
            fontSize=8.0,
            leading=10.5,
            textColor=C_SECONDARY_DARK,
            spaceBefore=6,
            spaceAfter=0.8,
            keepWithNext=True,
        )
    )
    ss.add(
        ParagraphStyle(
            name="SectionTitle",
            fontName="Helvetica-Bold",
            fontSize=14.6,
            leading=18.2,
            textColor=C_PRIMARY,
            spaceBefore=0,
            spaceAfter=5,
            keepWithNext=True,
        )
    )
    ss.add(
        ParagraphStyle(
            name="SubHeading",
            fontName="Helvetica-Bold",
            fontSize=10.0,
            leading=13,
            textColor=C_INK,
            spaceBefore=7.5,
            spaceAfter=2.8,
            keepWithNext=True,
        )
    )
    ss.add(
        ParagraphStyle(
            name="Body",
            fontName="Helvetica",
            fontSize=8.6,
            leading=12.1,
            textColor=C_SLATE,
            alignment=TA_JUSTIFY,
            spaceBefore=0,
            spaceAfter=4.0,
        )
    )
    ss.add(
        ParagraphStyle(
            name="BodyLeft",
            fontName="Helvetica",
            fontSize=8.5,
            leading=11.9,
            textColor=C_SLATE,
            alignment=TA_LEFT,
            spaceBefore=0,
            spaceAfter=3.0,
        )
    )
    ss.add(
        ParagraphStyle(
            name="BulletItem",
            fontName="Helvetica",
            fontSize=8.25,
            leading=11.3,
            textColor=C_SLATE,
            leftIndent=11,
            firstLineIndent=-6.5,
            spaceBefore=0.3,
            spaceAfter=2.0,
        )
    )
    ss.add(
        ParagraphStyle(
            name="TableHeader",
            fontName="Helvetica-Bold",
            fontSize=7.7,
            leading=9.8,
            textColor=C_WHITE,
            alignment=TA_LEFT,
        )
    )
    ss.add(
        ParagraphStyle(
            name="TableCell",
            fontName="Helvetica",
            fontSize=7.45,
            leading=9.7,
            textColor=C_SLATE,
            alignment=TA_LEFT,
        )
    )
    ss.add(
        ParagraphStyle(
            name="TableCellBold",
            fontName="Helvetica-Bold",
            fontSize=7.45,
            leading=9.7,
            textColor=C_INK,
            alignment=TA_LEFT,
        )
    )
    ss.add(
        ParagraphStyle(
            name="TableCellSmall",
            fontName="Helvetica",
            fontSize=6.55,
            leading=8.6,
            textColor=C_SLATE,
            alignment=TA_LEFT,
        )
    )
    ss.add(
        ParagraphStyle(
            name="CodeBlock",
            fontName="Courier",
            fontSize=6.95,
            leading=9.3,
            textColor=C_PRIMARY_DARK,
            alignment=TA_LEFT,
        )
    )
    ss.add(
        ParagraphStyle(
            name="Caption",
            fontName="Helvetica-Oblique",
            fontSize=7.3,
            leading=9.5,
            textColor=C_MUTED,
            alignment=TA_CENTER,
            spaceBefore=1.8,
            spaceAfter=4.5,
        )
    )
    ss.add(
        ParagraphStyle(
            name="CalloutTitle",
            fontName="Helvetica-Bold",
            fontSize=8.0,
            leading=10.5,
            textColor=C_PRIMARY,
            spaceAfter=1.2,
        )
    )
    ss.add(
        ParagraphStyle(
            name="CalloutBody",
            fontName="Helvetica",
            fontSize=7.65,
            leading=10.5,
            textColor=C_SLATE,
            spaceAfter=0,
        )
    )
    return ss


# ---------------------------------------------------------------------------
# Componentes Auxiliares de Layout
# ---------------------------------------------------------------------------
class SectionBar(Flowable):
    """Linha de divisão elegante abaixo do título de seção."""

    def __init__(self, width: float = CONTENT_W):
        super().__init__()
        self.width = width
        self.height = 4.0
        self.keepWithNext = True

    def draw(self):
        c = self.canv
        c.saveState()
        c.setFillColor(C_BORDER)
        c.rect(0, 1.4, self.width, 0.7, stroke=0, fill=1)
        c.setFillColor(C_SECONDARY)
        c.rect(0, 0.8, 24 * mm, 2.0, stroke=0, fill=1)
        c.restoreState()


def make_section_header(num: str, title: str, ss: StyleSheet1) -> List[Flowable]:
    return [
        Paragraph(ensure_latin1(f"SEÇÃO {num}"), ss["SectionNum"]),
        Paragraph(ensure_latin1(title), ss["SectionTitle"]),
        SectionBar(),
        Spacer(1, 4.5),
    ]


def make_bullet(text: str, ss: StyleSheet1) -> Paragraph:
    return Paragraph(ensure_latin1(f"<font color='#2A9D8F'><b>*</b></font>  {text}"), ss["BulletItem"])


def make_callout(
    title: str,
    body: str,
    ss: StyleSheet1,
    accent=C_SECONDARY,
    bg=C_BG_MINT,
    title_color=C_PRIMARY,
    width: float = CONTENT_W,
    pad_v: float = 5.5,
) -> Table:
    inner = [
        Paragraph(ensure_latin1(title), ParagraphStyle(
            "ct_tmp", parent=ss["CalloutTitle"], textColor=title_color
        )),
        Paragraph(ensure_latin1(body), ss["CalloutBody"]),
    ]
    tbl = Table([[inner]], colWidths=[width])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("LINEBEFORE", (0, 0), (0, -1), 3.2, accent),
                ("BOX", (0, 0), (-1, -1), 0.4, C_BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), pad_v),
                ("BOTTOMPADDING", (0, 0), (-1, -1), pad_v),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return tbl


def make_code_box(
    lines: Sequence[str],
    ss: StyleSheet1,
    title: str = "",
    width: float = CONTENT_W,
    pad_v: float = 5.0,
) -> Table:
    escaped_lines = []
    for ln in lines:
        safe = (
            ensure_latin1(ln)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace(" ", "&nbsp;")
        )
        escaped_lines.append(safe)
    html = "<br/>".join(escaped_lines)
    rows = []
    if title:
        rows.append([
            Paragraph(
                ensure_latin1(title),
                ParagraphStyle(
                    "code_hdr",
                    fontName="Helvetica-Bold",
                    fontSize=7.25,
                    leading=9.2,
                    textColor=C_WHITE,
                ),
            )
        ])
    rows.append([Paragraph(html, ss["CodeBlock"])])
    tbl = Table(rows, colWidths=[width], repeatRows=1 if title else 0)
    styles = [
        ("BOX", (0, 0), (-1, -1), 0.6, C_BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 8.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]
    if title:
        styles.extend(
            [
                ("BACKGROUND", (0, 0), (-1, 0), C_PRIMARY),
                ("TOPPADDING", (0, 0), (-1, 0), 3.4),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 3.4),
                ("BACKGROUND", (0, 1), (-1, -1), C_BG_SOFT),
                ("TOPPADDING", (0, 1), (-1, -1), pad_v),
                ("BOTTOMPADDING", (0, 1), (-1, -1), pad_v),
            ]
        )
    else:
        styles.extend(
            [
                ("BACKGROUND", (0, 0), (-1, -1), C_BG_SOFT),
                ("TOPPADDING", (0, 0), (-1, -1), pad_v),
                ("BOTTOMPADDING", (0, 0), (-1, -1), pad_v),
            ]
        )
    tbl.setStyle(TableStyle(styles))
    return tbl


def make_styled_table(
    headers: Sequence[str],
    rows: Sequence[Sequence[object]],
    col_widths: Sequence[float],
    ss: StyleSheet1,
    header_bg=C_PRIMARY,
    font_padding: float = 3.8,
) -> Table:
    data = [[Paragraph(ensure_latin1(h), ss["TableHeader"]) for h in headers]]
    for row in rows:
        parsed_row = []
        for cell in row:
            if isinstance(cell, Flowable):
                parsed_row.append(cell)
            else:
                parsed_row.append(Paragraph(ensure_latin1(str(cell)), ss["TableCell"]))
        data.append(parsed_row)

    tbl = Table(data, colWidths=list(col_widths), repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), header_bg),
                ("TEXTCOLOR", (0, 0), (-1, 0), C_WHITE),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("LINEBELOW", (0, 0), (-1, 0), 1.2, C_SECONDARY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [C_WHITE, C_BG_SOFT]),
                ("GRID", (0, 0), (-1, -1), 0.35, C_BORDER),
                ("BOX", (0, 0), (-1, -1), 0.7, C_PRIMARY),
                ("LEFTPADDING", (0, 0), (-1, -1), 5.0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5.0),
                ("TOPPADDING", (0, 0), (-1, -1), font_padding),
                ("BOTTOMPADDING", (0, 0), (-1, -1), font_padding),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return tbl


def make_kpi_strip(items: Sequence[Tuple[str, str, str]], width: float = CONTENT_W) -> Table:
    col_w = width / len(items)
    cells = []
    for kpi, label, sub in items:
        cell = [
            Paragraph(
                ensure_latin1(kpi),
                ParagraphStyle(
                    "kpi_v",
                    fontName="Helvetica-Bold",
                    fontSize=12.5,
                    leading=15,
                    textColor=C_PRIMARY,
                    alignment=TA_CENTER,
                ),
            ),
            Paragraph(
                ensure_latin1(label),
                ParagraphStyle(
                    "kpi_l",
                    fontName="Helvetica-Bold",
                    fontSize=7.4,
                    leading=9.4,
                    textColor=C_SECONDARY_DARK,
                    alignment=TA_CENTER,
                ),
            ),
            Paragraph(
                ensure_latin1(sub),
                ParagraphStyle(
                    "kpi_s",
                    fontName="Helvetica",
                    fontSize=6.8,
                    leading=8.6,
                    textColor=C_MUTED,
                    alignment=TA_CENTER,
                ),
            ),
        ]
        cells.append(cell)
    tbl = Table([cells], colWidths=[col_w] * len(items))
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), C_BG_SOFT),
                ("LINEABOVE", (0, 0), (-1, 0), 2.0, C_SECONDARY),
                ("BOX", (0, 0), (-1, -1), 0.5, C_BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, C_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 6.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return tbl


# ---------------------------------------------------------------------------
# Diagramas Vetoriais Nativos em ReportLab
# ---------------------------------------------------------------------------
def _draw_arrow_h(c: canvas.Canvas, x1: float, y: float, x2: float, color=C_PRIMARY, lw: float = 1.0):
    c.saveState()
    c.setStrokeColor(color)
    c.setFillColor(color)
    c.setLineWidth(lw)
    c.line(x1, y, x2, y)
    direction = 1 if x2 >= x1 else -1
    ah, aw = 3.8, 2.3
    p = c.beginPath()
    p.moveTo(x2, y)
    p.lineTo(x2 - direction * ah, y + aw)
    p.lineTo(x2 - direction * ah, y - aw)
    p.close()
    c.drawPath(p, stroke=0, fill=1)
    c.restoreState()


def _draw_arrow_v(c: canvas.Canvas, x: float, y1: float, y2: float, color=C_PRIMARY, lw: float = 1.0):
    c.saveState()
    c.setStrokeColor(color)
    c.setFillColor(color)
    c.setLineWidth(lw)
    c.line(x, y1, x, y2)
    direction = 1 if y2 >= y1 else -1
    ah, aw = 3.8, 2.3
    p = c.beginPath()
    p.moveTo(x, y2)
    p.lineTo(x - aw, y2 - direction * ah)
    p.lineTo(x + aw, y2 - direction * ah)
    p.close()
    c.drawPath(p, stroke=0, fill=1)
    c.restoreState()


def _draw_box(
    c: canvas.Canvas,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    subtitle: str = "",
    fill=C_WHITE,
    stroke=C_PRIMARY,
    title_color=C_PRIMARY,
    sub_color=C_SLATE,
    radius: float = 4,
    lw: float = 0.9,
    title_size: float = 7.2,
    sub_size: float = 5.9,
):
    """Desenha caixa arredondada com título e subtítulo perfeitamente centralizados."""
    c.saveState()
    c.setFillColor(fill)
    c.setStrokeColor(stroke)
    c.setLineWidth(lw)
    c.roundRect(x, y, w, h, radius, stroke=1, fill=1)

    if not subtitle:
        c.setFillColor(title_color)
        c.setFont("Helvetica-Bold", title_size)
        c.drawCentredString(x + w / 2.0, y + h / 2.0 - title_size * 0.34, ensure_latin1(title))
        c.restoreState()
        return

    lines = subtitle.split("\n")
    line_step = sub_size + 1.45
    gap_title_sub = 3.0
    block_h = title_size + gap_title_sub + len(lines) * sub_size + (len(lines) - 1) * 1.45
    # Baseline do título calculada a partir do centro vertical do bloco
    top_y = y + (h + block_h) / 2.0
    title_y = top_y - title_size * 0.85

    c.setFillColor(title_color)
    c.setFont("Helvetica-Bold", title_size)
    c.drawCentredString(x + w / 2.0, title_y, ensure_latin1(title))

    c.setFillColor(sub_color)
    c.setFont("Helvetica", sub_size)
    first_sub_y = title_y - gap_title_sub - sub_size * 0.82
    for idx, line in enumerate(lines):
        c.drawCentredString(x + w / 2.0, first_sub_y - idx * line_step, ensure_latin1(line))

    c.restoreState()


class ArchitectureDiagram(Flowable):
    """Diagrama vetorial da arquitetura em camadas do PJ_Psicologa."""

    def __init__(self, width: float = CONTENT_W, height: float = 186):
        super().__init__()
        self.width = width
        self.height = height

    def draw(self):
        c = self.canv
        w, h = self.width, self.height
        c.saveState()

        c.setFillColor(C_BG_SOFT)
        c.setStrokeColor(C_BORDER)
        c.setLineWidth(0.7)
        c.roundRect(0, 0, w, h, 5, stroke=1, fill=1)

        c.setFont("Helvetica-Bold", 7.4)
        c.setFillColor(C_PRIMARY)
        c.drawString(11, h - 13, ensure_latin1("VISÃO EM CAMADAS  -  ARQUITETURA FLASK + SQLALCHEMY + SERVIÇOS DESACOPLADOS"))

        # Camada 1: Apresentação Self-Hosted
        y1 = h - 51
        _draw_box(
            c, 12, y1, w - 24, 30,
            "Camada 1: Apresentação Web Self-Hosted (Desktop & Mobile)",
            "Templates Jinja2 + HTML5 + CSS/JS locais (sem CDN externo)  |  Máscara WhatsApp  |  CSP Estrito",
            fill=C_BG_MINT, stroke=C_SECONDARY, title_color=C_PRIMARY_DARK,
        )

        _draw_arrow_v(c, w * 0.5, y1, y1 - 12, color=C_PRIMARY)
        c.setFont("Helvetica", 5.8)
        c.setFillColor(C_MUTED)
        c.drawString(w * 0.5 + 5, y1 - 8.2, ensure_latin1("HTTPS + CSRF Token + Sessão HttpOnly"))

        # Camada 2: Aplicação Flask
        y2 = y1 - 54
        box_w2 = (w - 24 - 20) / 3.0
        c.setFillColor(colors.HexColor("#E8EFF2"))
        c.setStrokeColor(C_PRIMARY)
        c.setDash(3, 2)
        c.roundRect(12, y2 - 4, w - 24, 46, 4, stroke=1, fill=1)
        c.setDash()
        c.setFont("Helvetica-Bold", 6.1)
        c.setFillColor(C_PRIMARY)
        c.drawString(18, y2 + 33.5, ensure_latin1("CAMADA 2: APLICAÇÃO WEB FLASK (BLUEPRINTS + MIDDLEWARE DE SEGURANÇA)"))

        _draw_box(
            c, 18, y2 + 1, box_w2 - 2, 28,
            "Auth & RBAC",
            "Login / Cadastro / Perfil\nbcrypt + Anti-timing",
            fill=C_WHITE, stroke=C_PRIMARY, title_size=6.8, sub_size=5.7,
        )
        _draw_box(
            c, 18 + box_w2 + 4, y2 + 1, box_w2 - 2, 28,
            "Agenda & Reserva",
            "Slots / Calendário\nRegras de Conflito",
            fill=C_WHITE, stroke=C_PRIMARY, title_size=6.8, sub_size=5.7,
        )
        _draw_box(
            c, 18 + 2 * (box_w2 + 4), y2 + 1, box_w2 - 2, 28,
            "Painel Profissional",
            "Bloqueios / Folgas\nAuditoria & Gestão",
            fill=C_WHITE, stroke=C_PRIMARY, title_size=6.8, sub_size=5.7,
        )

        # Setas para Camada 3
        _draw_arrow_v(c, w * 0.25, y2 - 4, y2 - 16, color=C_SECONDARY_DARK)
        _draw_arrow_v(c, w * 0.50, y2 - 4, y2 - 16, color=C_SECONDARY_DARK)
        _draw_arrow_v(c, w * 0.75, y2 - 4, y2 - 16, color=C_SECONDARY_DARK)

        # Camada 3: Serviços Desacoplados + Persistência
        y3 = 16
        col_w = (w - 24 - 18) / 4.0
        _draw_box(
            c, 12, y3, col_w, 48,
            "SQLAlchemy ORM",
            "SQLite WAL (Dev)\nPostgreSQL (Prod)\n4 Tabelas + Índices",
            fill=C_WHITE, stroke=C_PRIMARY_DARK, title_color=C_PRIMARY_DARK, title_size=6.8, sub_size=5.6,
        )
        _draw_box(
            c, 12 + (col_w + 6), y3, col_w, 48,
            "holidays_br.py",
            "Feriados BR (holidays)\nFallback nativo\n+ lru_cache",
            fill=C_WHITE, stroke=C_SECONDARY, title_color=C_SECONDARY_DARK, title_size=6.8, sub_size=5.6,
        )
        _draw_box(
            c, 12 + 2 * (col_w + 6), y3, col_w, 48,
            "Email SMTP",
            "smtplib + EmailMessage\nTLS / SSL + Timeout\nSanitização CRLF",
            fill=C_WHITE, stroke=C_SECONDARY, title_color=C_SECONDARY_DARK, title_size=6.8, sub_size=5.6,
        )
        _draw_box(
            c, 12 + 3 * (col_w + 6), y3, col_w, 48,
            "WhatsApp Adapter",
            "Twilio / Evolution\nModo Mock (Dev)\nThreadPoolExecutor",
            fill=C_WHITE, stroke=C_SECONDARY, title_color=C_SECONDARY_DARK, title_size=6.8, sub_size=5.6,
        )

        c.setFont("Helvetica-Oblique", 5.8)
        c.setFillColor(C_MUTED)
        c.drawCentredString(
            w / 2.0, 5.5,
            ensure_latin1("Camada 3: Serviços desacoplados e persistência transacional (credenciais injetadas exclusivamente via .env)"),
        )

        c.restoreState()


class CalendarMockupDiagram(Flowable):
    """Mini diagrama ilustrativo da visualização semanal de agenda."""

    def __init__(self, width: float = CONTENT_W, height: float = 104):
        super().__init__()
        self.width = width
        self.height = height

    def draw(self):
        c = self.canv
        w, h = self.width, self.height
        c.saveState()

        c.setFillColor(C_WHITE)
        c.setStrokeColor(C_BORDER)
        c.setLineWidth(0.7)
        c.roundRect(0, 0, w, h, 4, stroke=1, fill=1)

        c.setFillColor(C_PRIMARY)
        c.roundRect(0, h - 18, w, 18, 4, stroke=0, fill=1)
        c.rect(0, h - 18, w, 6, stroke=0, fill=1)
        c.setFillColor(C_WHITE)
        c.setFont("Helvetica-Bold", 7.3)
        c.drawString(9, h - 12, ensure_latin1("Exemplo Visual: Grade Semanal da Agenda  (Estados de Disponibilidade)"))

        legend = [
            (w - 196, C_BG_FREE, C_FREE, "Disponível"),
            (w - 134, C_BG_SOFT, C_SLATE, "Ocupado"),
            (w - 79, C_BG_DANGER, C_DANGER, "Feriado / Folga"),
        ]
        for lx, lbg, lfg, lbl in legend:
            c.setFillColor(lbg)
            c.setStrokeColor(lfg)
            c.setLineWidth(0.5)
            c.rect(lx, h - 13, 8, 7, stroke=1, fill=1)
            c.setFillColor(C_WHITE)
            c.setFont("Helvetica", 6.2)
            c.drawString(lx + 10.5, h - 11.7, ensure_latin1(lbl))

        days = ["Seg 21/12", "Ter 22/12", "Qua 23/12", "Qui 24/12", "Sex 25/12 (Natal)"]
        slots = ["09:00", "10:00", "11:00", "14:00"]
        grid_matrix = [
            ["free", "busy", "free", "busy", "block"],
            ["free", "free", "busy", "free", "block"],
            ["busy", "free", "free", "busy", "block"],
            ["free", "free", "free", "free", "block"],
        ]

        label_col = 42
        day_w = (w - label_col - 14) / 5.0
        top_y = h - 34
        row_gap = 1.5
        avail_h = top_y - 5.5
        row_h = (avail_h - 4 * row_gap) / 4.0

        for j, d in enumerate(days):
            dx = 7 + label_col + j * day_w
            is_hol = j == 4
            c.setFillColor(C_BG_DANGER if is_hol else C_BG_MINT)
            c.setStrokeColor(C_DANGER if is_hol else C_BORDER)
            c.setLineWidth(0.45)
            c.rect(dx, top_y, day_w - 2, 13, stroke=1, fill=1)
            c.setFillColor(C_DANGER if is_hol else C_PRIMARY)
            c.setFont("Helvetica-Bold", 6.3)
            c.drawCentredString(dx + (day_w - 2) / 2.0, top_y + 4.3, ensure_latin1(d))

        for i, sl in enumerate(slots):
            ry = top_y - (i + 1) * row_h - (i + 1) * row_gap
            c.setFillColor(C_SLATE)
            c.setFont("Helvetica-Bold", 6.5)
            c.drawRightString(label_col + 2, ry + row_h * 0.34, ensure_latin1(sl))
            for j in range(5):
                dx = 7 + label_col + j * day_w
                state = grid_matrix[i][j]
                if state == "free":
                    bg, fg, txt = C_BG_FREE, C_FREE, "Disponível"
                elif state == "busy":
                    bg, fg, txt = C_BG_SOFT, C_MUTED, "Ocupado"
                else:
                    bg, fg, txt = C_BG_DANGER, C_DANGER, "100% Ocupado"
                c.setFillColor(bg)
                c.setStrokeColor(fg if state == "block" else C_BORDER)
                c.setLineWidth(0.4)
                c.roundRect(dx, ry, day_w - 2, row_h, 2, stroke=1, fill=1)
                c.setFillColor(fg)
                c.setFont("Helvetica-Bold" if state != "busy" else "Helvetica", 6.0)
                c.drawCentredString(dx + (day_w - 2) / 2.0, ry + row_h * 0.35, ensure_latin1(txt))

        c.restoreState()


class ERDiagram(Flowable):
    """Diagrama Entidade-Relacionamento sem nenhuma sobreposição."""

    def __init__(self, width: float = CONTENT_W, height: float = 186):
        super().__init__()
        self.width = width
        self.height = height

    def _draw_entity(
        self,
        c: canvas.Canvas,
        x: float,
        y: float,
        w: float,
        title: str,
        fields: Sequence[str],
        header_color=C_PRIMARY,
    ) -> float:
        hdr_h = 14.5
        row_h = 9.8
        total_h = hdr_h + len(fields) * row_h + 4.5
        c.saveState()
        c.setFillColor(C_WHITE)
        c.setStrokeColor(header_color)
        c.setLineWidth(0.9)
        c.roundRect(x, y, w, total_h, 3, stroke=1, fill=1)

        c.setFillColor(header_color)
        c.roundRect(x, y + total_h - hdr_h, w, hdr_h, 3, stroke=0, fill=1)
        c.rect(x, y + total_h - hdr_h, w, 4, stroke=0, fill=1)

        c.setFillColor(C_WHITE)
        c.setFont("Helvetica-Bold", 7.3)
        c.drawString(x + 6, y + total_h - 10.2, ensure_latin1(title))

        fy = y + total_h - hdr_h - 9.8
        for f in fields:
            is_key = f.startswith("PK") or f.startswith("FK") or f.startswith("UQ")
            c.setFont("Courier-Bold" if is_key else "Courier", 5.85)
            c.setFillColor(C_PRIMARY_DARK if is_key else C_SLATE)
            c.drawString(x + 5, fy, ensure_latin1(f))
            fy -= row_h
        c.restoreState()
        return total_h

    def draw(self):
        c = self.canv
        w, h = self.width, self.height
        c.saveState()

        c.setFillColor(C_BG_SOFT)
        c.setStrokeColor(C_BORDER)
        c.setLineWidth(0.7)
        c.roundRect(0, 0, w, h, 5, stroke=1, fill=1)

        # Faixa de título dedicada no topo (sem risco de sobreposição)
        c.setFont("Helvetica-Bold", 7.4)
        c.setFillColor(C_PRIMARY)
        c.drawString(11, h - 13, ensure_latin1("DIAGRAMA ENTIDADE-RELACIONAMENTO  (SQLALCHEMY ORM  -  SQLITE / POSTGRESQL)"))

        # Linha guia superior para relação usuarios -> bloqueios
        c.setStrokeColor(C_BORDER)
        c.setLineWidth(0.5)
        c.line(10, h - 17, w - 10, h - 17)

        # Coordenadas bem espaçadas (largura total ~504.6 pt)
        # Col 1: usuarios (x=12, w=122)
        # Gap 1: 134 -> 170 (36 pt)
        # Col 2: agendamentos (x=170, w=126)
        # Gap 2: 296 -> 326 (30 pt)
        # Col 3: bloqueios & audit_logs (x=326, w=166)
        u_h = self._draw_entity(
            c, 12, 34, 122, "usuarios",
            [
                "PK id : Integer",
                "   nome : String(120)",
                "UQ email : String(180)",
                "   telefone : String(20)",
                "   senha_hash : String(255)",
                "   tipo_usuario : String(20)",
                "   ativo : Boolean",
                "   criado_em : DateTime",
            ],
            header_color=C_PRIMARY,
        )

        self._draw_entity(
            c, 170, 50, 126, "agendamentos",
            [
                "PK id : Integer",
                "FK usuario_id -> usuarios",
                "UQ data_hora : DateTime*",
                "   status : String(20)",
                "   observacoes : String(300)?",
                "   criado_em : DateTime",
            ],
            header_color=C_SECONDARY_DARK,
        )

        b_y = 103
        self._draw_entity(
            c, 326, b_y, 166, "bloqueios",
            [
                "PK id : Integer",
                "UQ data : Date (indexado)",
                "   motivo : String(150)",
                "   criado_em : DateTime",
            ],
            header_color=C_PRIMARY_DARK,
        )

        a_y = 14
        self._draw_entity(
            c, 326, a_y, 166, "audit_logs",
            [
                "PK id : Integer",
                "   evento : String(60) (idx)",
                "   usuario_id : Integer? (idx)",
                "   ip_origem : String(45)",
                "   detalhes : String(300)",
                "   criado_em : DateTime (UTC)",
            ],
            header_color=C_SLATE,
        )

        # Relação usuarios (1) -> agendamentos (N)
        _draw_arrow_h(c, 134, 92, 170, color=C_PRIMARY, lw=1.15)
        c.setFont("Helvetica-Bold", 6.3)
        c.setFillColor(C_PRIMARY)
        c.drawCentredString(152, 97, "1 : N")

        # Relação tracejada inferior: referencia lógica usuarios -> audit_logs
        bot_route = 26
        c.setStrokeColor(C_MUTED)
        c.setLineWidth(0.75)
        c.setDash(3, 2)
        c.line(73, 34, 73, bot_route)
        c.line(73, bot_route, 318, bot_route)
        c.line(318, bot_route, 318, a_y + 22)
        c.setDash()
        _draw_arrow_h(c, 318, a_y + 22, 326, color=C_MUTED, lw=0.8)
        c.setFont("Helvetica", 5.5)
        c.setFillColor(C_MUTED)
        c.drawCentredString(196, bot_route + 3.2, ensure_latin1("referência lógica usuario_id (sem FK - preserva trilha de auditoria)"))

        # Rodapé interno com nota de unicidade parcial
        c.setFont("Helvetica-Oblique", 5.55)
        c.setFillColor(C_SECONDARY_DARK)
        c.drawString(
            12, 5.5,
            ensure_latin1("* Índice único parcial uq_agendamentos_slot_confirmado para status='confirmado' (impede double-booking)."),
        )

        c.restoreState()


class NotificationFlowDiagram(Flowable):
    """Diagrama vetorial do fluxo de agendamento e notificações bilaterais paralelas."""

    def __init__(self, width: float = CONTENT_W, height: float = 152):
        super().__init__()
        self.width = width
        self.height = height

    def draw(self):
        c = self.canv
        w, h = self.width, self.height
        c.saveState()

        c.setFillColor(C_BG_SOFT)
        c.setStrokeColor(C_BORDER)
        c.setLineWidth(0.7)
        c.roundRect(0, 0, w, h, 5, stroke=1, fill=1)

        c.setFont("Helvetica-Bold", 7.3)
        c.setFillColor(C_PRIMARY)
        c.drawString(11, h - 12.5, ensure_latin1("FLUXO DE CONFIRMAÇÃO E DISPARO PARALELO DE NOTIFICAÇÕES BILATERAIS"))

        mid_y = h * 0.51
        _draw_box(
            c, 12, mid_y - 25, 84, 50,
            "1. Paciente",
            "Seleciona horário\ne envia formulário\n(CSRF + Sessão)",
            fill=C_WHITE, stroke=C_PRIMARY, title_size=6.8, sub_size=5.65,
        )
        _draw_arrow_h(c, 96, mid_y, 114, color=C_PRIMARY)

        _draw_box(
            c, 114, mid_y - 25, 96, 50,
            "2. Validação & DB",
            "Checa feriado/slot\nCommit transacional\n+ audit_logs",
            fill=C_BG_MINT, stroke=C_SECONDARY_DARK, title_color=C_PRIMARY_DARK, title_size=6.8, sub_size=5.65,
        )
        _draw_arrow_h(c, 210, mid_y, 228, color=C_SECONDARY_DARK)

        _draw_box(
            c, 228, mid_y - 25, 84, 50,
            "3. Dispatcher",
            "ThreadPoolExecutor\nExecução paralela\n(não bloqueia UI)",
            fill=C_PRIMARY, stroke=C_PRIMARY_DARK, title_color=C_WHITE,
            sub_color=colors.HexColor("#D7ECEF"), title_size=6.8, sub_size=5.65,
        )

        # Bifurcação para 4 canais paralelos
        fork_x = 326
        top_cy = h - 32.5
        bot_cy = 31.5
        c.setStrokeColor(C_SECONDARY_DARK)
        c.setLineWidth(1.0)
        c.line(312, mid_y, fork_x, mid_y)
        c.line(fork_x, bot_cy, fork_x, top_cy)

        targets = [
            (h - 45, "E-mail Paciente", "SMTP TLS  |  Data / Hora / Prof.", C_WHITE, C_SECONDARY),
            (h - 76, "WhatsApp Paciente", "Twilio / Evol. / Mock  |  Confirmação", C_WHITE, C_SECONDARY),
            (h - 107, "E-mail Psicóloga", "SMTP TLS  |  Dados + Telefone", C_BG_MINT, C_PRIMARY),
            (h - 138, "WhatsApp Psicóloga", "Twilio / Evol. / Mock  |  Alerta", C_BG_MINT, C_PRIMARY),
        ]
        for ty, t_title, t_sub, t_bg, t_st in targets:
            _draw_arrow_h(c, fork_x, ty + 12.5, 342, color=t_st, lw=0.9)
            _draw_box(
                c, 342, ty, w - 354, 25,
                t_title, t_sub,
                fill=t_bg, stroke=t_st, title_color=C_PRIMARY_DARK, title_size=6.6, sub_size=5.4,
            )

        c.setFont("Helvetica-Oblique", 5.6)
        c.setFillColor(C_MUTED)
        c.drawString(
            12, 6.2,
            ensure_latin1("Resiliência: timeouts de 10s (SMTP/HTTP) e degradação graciosa preservam o agendamento salvo no banco."),
        )

        c.restoreState()


class RoadmapTimelineDiagram(Flowable):
    """Timeline horizontal das 4 fases do roadmap de evolução."""

    def __init__(self, width: float = CONTENT_W, height: float = 78):
        super().__init__()
        self.width = width
        self.height = height

    def draw(self):
        c = self.canv
        w, h = self.width, self.height
        c.saveState()

        c.setFillColor(C_BG_SOFT)
        c.setStrokeColor(C_BORDER)
        c.setLineWidth(0.6)
        c.roundRect(0, 0, w, h, 4, stroke=1, fill=1)

        axis_y = h - 20
        c.setStrokeColor(C_SECONDARY)
        c.setLineWidth(2.0)
        c.line(44, axis_y, w - 44, axis_y)

        phases = [
            ("FASE 1", "MVP Core", "Auth, Agenda,\nFeriados, DB", C_PRIMARY),
            ("FASE 2", "Notificações & Sec", "SMTP, WhatsApp,\nCSRF, CSP, Testes", C_SECONDARY_DARK),
            ("FASE 3", "Produção & CI", "PostgreSQL, Docker\nNão-Root, Scanner", C_PRIMARY_DARK),
            ("FASE 4", "Evolução Clínica", "Lembrete 24h, Pix,\nTeleconsulta", C_SLATE),
        ]
        card_w = (w - 38) / 4.0
        for idx, (tag, name, desc, col) in enumerate(phases):
            bx = 10 + idx * (card_w + 6.0)
            cx = bx + card_w / 2.0
            c.setFillColor(col)
            c.circle(cx, axis_y, 7.2, stroke=0, fill=1)
            c.setFillColor(C_WHITE)
            c.setFont("Helvetica-Bold", 6.3)
            c.drawCentredString(cx, axis_y - 2.2, str(idx + 1))

            _draw_box(
                c, bx, 7, card_w, 40,
                f"{tag}: {name}", desc,
                fill=C_WHITE, stroke=col, title_color=col, title_size=6.2, sub_size=5.6, radius=3,
            )

        c.restoreState()


# ---------------------------------------------------------------------------
# Construção do Conteúdo (Story)
# ---------------------------------------------------------------------------
def build_cover_story(ss: StyleSheet1) -> List[Flowable]:
    story: List[Flowable] = []
    story.append(Spacer(1, 140 * mm))

    story.append(
        make_callout(
            "Escopo do Documento",
            "Esta documentação técnica consolida integralmente os requisitos funcionais, decisões de arquitetura, "
            "modelagem de banco de dados, fluxo de notificações bilaterais, controles de segurança (SecOps/LGPD), "
            "procedimentos de instalação, execução em container Docker e roadmap evolutivo do sistema PJ_Psicologa. "
            "Serve como referência oficial para engenharia, auditoria de segurança, homologação e operação contínua.",
            ss,
            accent=C_PRIMARY,
            bg=C_BG_SOFT,
            title_color=C_PRIMARY,
            pad_v=7.0,
        )
    )
    story.append(Spacer(1, 13))

    meta_rows = [
        ["Projeto", DOC_PROJECT, "Versão do Documento", DOC_VERSION],
        ["Arquitetura Adotada", "Flask + SQLAlchemy ORM", "Camada Web", "HTML5 / CSS / JS Self-Hosted"],
        ["Banco de Dados", "SQLite (Dev) / PostgreSQL (Prod)", "Notificações", "SMTP TLS + WhatsApp API"],
        ["Segurança & LGPD", "bcrypt, CSRF, CSP, RBAC, Audit Log", "Data de Emissão", DOC_DATE],
        [
            "Classificação",
            "Técnico / Interno / Clínico",
            "Especificação Base",
            Paragraph(
                ensure_latin1("projeto_sistema_agendamento_<br/>psicologa.md"),
                ss["TableCellSmall"],
            ),
        ],
    ]
    meta_data = []
    for r in meta_rows:
        row_cells = []
        for idx, val in enumerate(r):
            if isinstance(val, Flowable):
                row_cells.append(val)
            else:
                style = ss["TableCellBold"] if idx in (0, 2) else ss["TableCell"]
                row_cells.append(Paragraph(ensure_latin1(str(val)), style))
        meta_data.append(row_cells)

    meta_tbl = Table(meta_data, colWidths=[34 * mm, 55 * mm, 35 * mm, 54 * mm])
    meta_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), C_BG_MINT),
                ("BACKGROUND", (2, 0), (2, -1), C_BG_MINT),
                ("BACKGROUND", (1, 0), (1, -1), C_WHITE),
                ("BACKGROUND", (3, 0), (3, -1), C_WHITE),
                ("GRID", (0, 0), (-1, -1), 0.45, C_BORDER),
                ("BOX", (0, 0), (-1, -1), 0.9, C_PRIMARY),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(
        Paragraph(
            ensure_latin1("FICHA TÉCNICA DE CONTROLE"),
            ParagraphStyle(
                "meta_lbl", fontName="Helvetica-Bold", fontSize=8.0, leading=10,
                textColor=C_SECONDARY_DARK, spaceAfter=4,
            ),
        )
    )
    story.append(meta_tbl)
    story.append(Spacer(1, 14))

    story.append(
        make_kpi_strip(
            [
                ("8 Seções", "COBERTURA COMPLETA", "Requisitos à Operação"),
                ("4 Tabelas", "MODELO RELACIONAL", "Com trilha audit_logs"),
                ("2 Canais", "NOTIFICAÇÃO BILATERAL", "E-mail TLS + WhatsApp"),
                ("Zero CDN", "CSP ESTRITO", "Assets 100% self-hosted"),
            ]
        )
    )

    story.append(NextPageTemplate("internal"))
    story.append(PageBreak())
    return story


def build_internal_story(ss: StyleSheet1) -> List[Flowable]:
    story: List[Flowable] = []

    # =======================================================================
    # PÁGINA 2: SUMÁRIO TÉCNICO + SEÇÃO 1
    # =======================================================================
    story.append(Paragraph(ensure_latin1("ESTRUTURA DO DOCUMENTO"), ss["SectionNum"]))
    story.append(Paragraph(ensure_latin1("Sumário Técnico"), ss["SectionTitle"]))
    story.append(SectionBar())
    story.append(Spacer(1, 4))

    toc_rows = [
        ["1", "Visão Geral, Objetivo e Público-Alvo", "Contexto clínico, escopo, perfis de acesso e princípios UX.", "Pág. 2"],
        ["2", "Requisitos Funcionais", "Auth com máscara WhatsApp, agenda, feriados 100% ocupados e alertas.", "Pág. 3"],
        ["3", "Arquitetura Técnica e Estrutura de Pastas", "Flask, SQLAlchemy, serviços desacoplados e assets self-hosted.", "Pág. 4"],
        ["4", "Modelagem do Banco de Dados", "usuarios, agendamentos, bloqueios e audit_logs (ER e índices).", "Pág. 5-6"],
        ["5", "Fluxo de Notificações Bilaterais", "SMTP TLS, WhatsApp (Twilio/Evolution/Mock), paralelismo e resiliência.", "Pág. 7"],
        ["6", "Segurança, SecOps, DevOps e LGPD", "bcrypt, CSRF, CSP, Rate Limit, RBAC, Docker não-root e CI.", "Pág. 8-9"],
        ["7", "Instalação, .env, Execução e Testes", "Setup local/Docker, variáveis de ambiente, unittest e scanner SecOps.", "Pág. 10"],
        ["8", "Roadmap de Evolução e Checklist", "Fases evolutivas, cronograma lógico e checklist de go-live.", "Pág. 11"],
    ]
    story.append(
        make_styled_table(
            ["Seç.", "Título da Seção", "Escopo Principal", "Local"],
            toc_rows,
            [11 * mm, 64 * mm, 88 * mm, 15 * mm],
            ss,
            font_padding=3.6,
        )
    )
    story.append(Spacer(1, 10))

    story.extend(make_section_header("1", "Visão Geral, Objetivo e Público-Alvo", ss))
    story.append(
        Paragraph(
            ensure_latin1(
                "O projeto <b>PJ_Psicologa</b> tem como objetivo disponibilizar uma aplicação web acolhedora, "
                "limpa, responsiva e segura para que pacientes consultem horários disponíveis e agendem sessões "
                "de psicoterapia diretamente pela internet, eliminando trocas manuais de mensagens e reduzindo "
                "conflitos de agenda. A solução foi projetada em <b>Python</b>, priorizando baixa fricção de uso "
                "em smartphones e desktops, confiabilidade transacional e conformidade com a <b>Lei Geral de "
                "Proteção de Dados (LGPD - Lei 13.709/2018)</b>."
            ),
            ss["Body"],
        )
    )
    story.append(
        Paragraph(
            ensure_latin1(
                "A partir da especificação base (<i>projeto_sistema_agendamento_psicologa.md</i>), esta "
                "documentação adota a opção de produção <b>Flask + SQLAlchemy + HTML/CSS/JS responsivo</b> "
                "com recursos estáticos servidos localmente (<i>self-hosted</i>). Essa decisão garante controle "
                "absoluto sobre a política <i>Content Security Policy (CSP)</i>, excelente tempo de carregamento e "
                "separação clara entre apresentação, regras de negócio, persistência e integrações externas."
            ),
            ss["Body"],
        )
    )

    story.append(Paragraph(ensure_latin1("1.1 Público-Alvo e Perfis de Acesso"), ss["SubHeading"]))
    perf_rows = [
        [
            "<b>Paciente</b><br/><font size='6.6' color='#64748B'>(tipo_usuario = 'paciente')</font>",
            "Pessoas de diversas faixas etárias (jovens, adultos e idosos) em busca de sessão.",
            "Criar conta com WhatsApp validado, autenticar-se, visualizar horários livres/ocupados, "
            "agendar ou cancelar suas próprias sessões e receber confirmações bilaterais.",
        ],
        [
            "<b>Profissional / Psicóloga</b><br/><font size='6.6' color='#64748B'>(tipo_usuario = 'profissional')</font>",
            "Psicóloga responsável pelo consultório e gestão da agenda clínica.",
            "Visualizar agenda completa com dados de contato dos pacientes, cadastrar/remover "
            "bloqueios de datas (folgas e recessos), gerenciar atendimentos e consultar logs.",
        ],
    ]
    story.append(
        make_styled_table(
            ["Perfil", "Descrição", "Principais Ações Permitidas"],
            perf_rows,
            [39 * mm, 50 * mm, 89 * mm],
            ss,
        )
    )
    story.append(Spacer(1, 6))

    story.append(Paragraph(ensure_latin1("1.2 Princípios de Produto e Experiência do Usuário"), ss["SubHeading"]))
    story.append(make_bullet("<b>Clareza e acolhimento visual:</b> tipografia legível, alto contraste e paleta serena (azul-petróleo e verde-sálvia), adequada ao contexto de saúde mental.", ss))
    story.append(make_bullet("<b>Mobile-first e acessibilidade:</b> layout fluido adaptado a telas pequenas, botões amplos para toque e navegação por teclado com rótulos semânticos.", ss))
    story.append(make_bullet("<b>Prevenção de erros na origem:</b> máscara automática de telefone, bloqueio visual de datas indisponíveis e confirmação explícita antes de registrar a sessão.", ss))
    story.append(make_bullet("<b>Privacidade por design (Privacy by Design):</b> coleta apenas dos dados estritamente necessários ao agendamento e contato clínico.", ss))
    story.append(Spacer(1, 8))

    story.append(
        make_callout(
            "Escopo Deliberadamente Fora do MVP (Anti-Scope)",
            "Para preservar o sigilo profissional e manter a superfície de ataque mínima, o sistema não armazena "
            "prontuários psicológicos, anotações terapêuticas, diagnósticos ou documentos clínicos sensíveis. "
            "O foco é exclusivamente o agendamento seguro, gestão de disponibilidade e confirmação bilateral.",
            ss,
            accent=C_PRIMARY,
            bg=C_BG_MINT,
        )
    )

    story.append(PageBreak())

    # =======================================================================
    # PÁGINA 3: SEÇÃO 2 - REQUISITOS FUNCIONAIS
    # =======================================================================
    story.extend(make_section_header("2", "Requisitos Funcionais", ss))
    story.append(
        Paragraph(
            ensure_latin1(
                "Os requisitos funcionais abaixo consolidam integralmente o escopo obrigatório da especificação "
                "original e estabelecem critérios objetivos de aceitação para homologação e testes automatizados."
            ),
            ss["Body"],
        )
    )

    rf_rows = [
        [
            "<b>RF-01</b>",
            "Autenticação e Cadastro",
            "Cadastro obrigatório com Nome Completo, E-mail único, Senha (armazenada com hash bcrypt) e "
            "Telefone/WhatsApp com máscara <b>(XX) 9XXXX-XXXX</b>. Login e logout seguros com sessão autenticada.",
            "Alta / MVP",
        ],
        [
            "<b>RF-02</b>",
            "Visualização de Agenda",
            "Interface intuitiva pós-login com visão semanal (calendário) e lista diária responsiva, "
            "diferenciando claramente horários <b>disponíveis</b>, <b>ocupados</b> e <b>bloqueados</b>.",
            "Alta / MVP",
        ],
        [
            "<b>RF-03</b>",
            "Feriados Nacionais e Folgas",
            "Bloqueio automático de feriados nacionais brasileiros (biblioteca <i>holidays</i>) e datas "
            "avulsas definidas pela profissional. Datas bloqueadas aparecem como <b>100% ocupadas</b>.",
            "Alta / MVP",
        ],
        [
            "<b>RF-04</b>",
            "Notificações Bilaterais",
            "Após gravar um agendamento confirmado no banco, disparar em paralelo: E-mail + WhatsApp "
            "para o paciente e E-mail + WhatsApp para a psicóloga contendo telefone de contato.",
            "Alta / MVP",
        ],
        [
            "<b>RF-05</b>",
            "Cancelamento e Reagendamento",
            "Cancelamento controlado pelo próprio paciente (com liberação imediata do slot) ou pela "
            "profissional, mantendo histórico de status e trilha de auditoria em <i>audit_logs</i>.",
            "Média / Prod",
        ],
        [
            "<b>RF-06</b>",
            "Gestão de Bloqueios",
            "Painel exclusivo da profissional (RBAC) para cadastrar ou remover folgas, férias e "
            "recessos com motivo descritivo, impedindo novos agendamentos nas datas selecionadas.",
            "Alta / MVP",
        ],
    ]
    story.append(
        make_styled_table(
            ["ID", "Módulo", "Descrição Funcional e Critério de Aceite", "Prioridade"],
            rf_rows,
            [13 * mm, 35 * mm, 111 * mm, 19 * mm],
            ss,
            font_padding=2.3,
        )
    )
    story.append(Spacer(1, 3.0))

    story.append(Paragraph(ensure_latin1("2.1 Regras Detalhadas de Validação e Comportamento"), ss["SubHeading"]))
    story.append(make_bullet(
        "<b>Máscara e normalização de WhatsApp (RF-01):</b> no frontend, o script JS local aplica a máscara "
        "<b>(XX) 9XXXX-XXXX</b> em tempo real enquanto o usuário digita. No backend, a aplicação valida DDD "
        "brasileiro válido (2 dígitos) e 9 dígitos iniciados em 9 (regex estrita) antes de persistir, "
        "garantindo compatibilidade com APIs de WhatsApp no formato E.164 (<i>+55DD9XXXXXXXX</i>).",
        ss,
    ))
    story.append(make_bullet(
        "<b>Agenda semanal e diária (RF-02):</b> pacientes visualizam apenas o estado do slot "
        "(disponível, ocupado ou bloqueado) sem expor nomes ou dados de outros pacientes, preservando "
        "sigilo psicológico. A profissional visualiza a identificação completa e o telefone do paciente.",
        ss,
    ))
    story.append(make_bullet(
        "<b>Regra de Feriados Nacionais e Folgas 100% Ocupadas (RF-03):</b> o serviço de calendário cruza "
        "dinamicamente os feriados nacionais do Brasil (<i>holidays.Brazil()</i>) com a tabela <i>bloqueios</i>. "
        "Qualquer tentativa de POST direto em uma data bloqueada é rejeitada no servidor (HTTP 409/422), "
        "impedindo contorno via manipulação do frontend.",
        ss,
    ))
    story.append(make_bullet(
        "<b>Disparo imediato e não-excludente (RF-04):</b> as notificações são acionadas somente após "
        "o <i>commit</i> bem-sucedido no banco de dados. Um atraso no SMTP ou provedor WhatsApp não "
        "desfaz a reserva confirmada nem gera duplicação de horário.",
        ss,
    ))
    story.append(Spacer(1, 3.0))

    story.append(CalendarMockupDiagram(height=86))
    story.append(
        Paragraph(
            ensure_latin1(
                "Figura 1 - Grade semanal ilustrativa diferenciando horários disponíveis, ocupados "
                "e feriados/folgas (100% ocupados)."
            ),
            ss["Caption"],
        )
    )

    story.append(
        make_callout(
            "Proteção contra Conflito de Horários (Double-Booking)",
            "A verificação de disponibilidade ocorre em duas camadas: (1) visual, na renderização da agenda; "
            "e (2) atômica, na camada de banco de dados via restrição de unicidade e transação SQLAlchemy. "
            "Se dois pacientes confirmarem o mesmo horário simultaneamente, apenas a primeira transação vence "
            "e a segunda recebe aviso amigável para escolher outro horário livre.",
            ss,
            pad_v=3.8,
        )
    )

    story.append(Paragraph(ensure_latin1("2.2 Mensagens de Validação e Estados Esperados"), ss["SubHeading"]))
    story.append(
        make_styled_table(
            ["Cenário", "HTTP", "Comportamento / Feedback ao Usuário"],
            [
                ["Telefone fora da máscara/padrão", "400/422", "Erro junto ao campo: 'Informe um WhatsApp válido no formato (XX) 9XXXX-XXXX'."],
                ["E-mail já cadastrado", "409", "Mensagem clara sem expor dados de terceiros; orienta acesso ao login."],
                ["Tentativa em feriado ou folga", "409", "Rejeita gravação e recarrega o dia exibido como 100% ocupado."],
                ["Slot reservado simultaneamente", "409", "Informa indisponibilidade do horário e sugere o próximo slot livre."],
                ["Agendamento confirmado", "302/201", "Exibe confirmação da sessão e dispara alertas bilaterais em paralelo."],
            ],
            [47 * mm, 16 * mm, 115 * mm],
            ss,
            font_padding=2.5,
        )
    )

    story.append(PageBreak())

    # =======================================================================
    # PÁGINA 4: SEÇÃO 3 - ARQUITETURA TÉCNICA E ESTRUTURA DE PASTAS
    # =======================================================================
    story.extend(make_section_header("3", "Arquitetura Técnica e Estrutura de Pastas", ss))
    story.append(
        Paragraph(
            ensure_latin1(
                "Embora a especificação original cite Streamlit como opção de prototipagem rápida, o projeto "
                "adota a arquitetura customizável de produção baseada em <b>Flask + SQLAlchemy + HTML/CSS/JS "
                "responsivo</b>. Essa escolha entrega controle granular sobre segurança HTTP (CSP, CSRF, cookies "
                "de sessão, rate limiting), roteamento limpo, melhor experiência mobile e facilidade de "
                "conteinerização em Docker."
            ),
            ss["Body"],
        )
    )
    story.append(
        Paragraph(
            ensure_latin1(
                "<b>Estratégia Self-Hosted (Sem CDN Externo):</b> folhas de estilo, tipografia de sistema e "
                "scripts JavaScript (máscara de telefone, interação da agenda e feedback de formulários) são "
                "servidos diretamente em <i>static/</i>. Isso elimina dependências externas em tempo de execução, "
                "previne ataques de cadeia de suprimentos (<i>supply-chain</i>), viabiliza política <b>CSP estrita</b> "
                "(<i>default-src 'self'</i>) e assegura performance previsível."
            ),
            ss["Body"],
        )
    )

    story.append(ArchitectureDiagram())
    story.append(
        Paragraph(
            ensure_latin1(
                "Figura 2 - Arquitetura em camadas adotada: apresentação self-hosted, núcleo Flask protegido "
                "por middleware SecOps e serviços de negócio desacoplados."
            ),
            ss["Caption"],
        )
    )

    story.append(Paragraph(ensure_latin1("3.1 Estrutura de Pastas da Arquitetura Implementada"), ss["SubHeading"]))
    tree_lines = [
        "PJ_Psicologa/",
        "|-- .github/workflows/ci-secops.yml  # CI: compileall, security_check.py e unittest",
        "|-- app/",
        "|   |-- __init__.py                  # Application factory, SQLite WAL e error handlers",
        "|   |-- config.py                    # Configs dev/test/prod carregadas via ambiente/.env",
        "|   |-- models.py                    # ORM: Usuario, Agendamento, Bloqueio, AuditLog",
        "|   |-- security.py                  # bcrypt, CSRF, RateLimiter, RBAC, headers e auditoria",
        "|   |-- routes/                      # Blueprints HTTP",
        "|   |   |-- health.py                # GET /health",
        "|   |   |-- auth.py                  # /login, /cadastro, /logout, /perfil",
        "|   |   |-- agenda.py                # /, /agenda, /agendar, /agendamentos/<id>/cancelar",
        "|   |   `-- admin.py                 # /painel, /painel/bloqueios, /painel/bloqueios/<id>/remover",
        "|   |-- services/                    # Regras de negócio isoladas",
        "|   |   |-- holidays_br.py           # Feriados nacionais BR (holidays + lru_cache)",
        "|   |   |-- validators.py            # Sanitização, nome, e-mail, WhatsApp BR e senha forte",
        "|   |   |-- schedule.py              # Slots, bloqueios, reserva atômica e cancelamento",
        "|   |   `-- notifications.py         # Disparo bilateral SMTP/Twilio/Evolution/mock",
        "|   |-- templates/                   # Templates Jinja2 (base, auth, agenda, admin, errors)",
        "|   `-- static/                      # css/styles.css e js/app.js (100% self-hosted)",
        "|-- scripts/                         # init_db.py, security_check.py, pre-commit-hook.sh, PDF",
        "|-- docs/                            # PDF técnico e SECOPS_DEVOPS_POLICY.md",
        "|-- Dockerfile / docker-compose.yml  # python:3.11-slim, appuser, gunicorn, read_only",
        "|-- .env.example / .gitignore        # Modelo sem segredos e regras estritas de proteção",
        "`-- run.py / README.md / SECURITY.md # Entrypoint WSGI, guia completo e política SecOps",
    ]
    story.append(make_code_box(tree_lines, ss, title="Árvore de Diretórios e Módulos (Implementação Real)"))
    story.append(Spacer(1, 6))

    story.append(
        Paragraph(
            ensure_latin1(
                "<b>Benefício do Desacoplamento:</b> cada serviço em <i>app/services/</i> possui contrato "
                "único e independente de requisições HTTP, permitindo reutilização em tarefas futuras "
                "(como lembretes automáticos via cron/worker) e testes unitários rápidos com mocks."
            ),
            ss["BodyLeft"],
        )
    )

    story.append(PageBreak())

    # =======================================================================
    # PÁGINA 5: SEÇÃO 4 - MODELAGEM DO BANCO DE DADOS (PARTE 1)
    # =======================================================================
    story.extend(make_section_header("4", "Modelagem do Banco de Dados", ss))
    story.append(
        Paragraph(
            ensure_latin1(
                "A camada de persistência utiliza <b>SQLAlchemy ORM</b>, garantindo portabilidade transparente "
                "entre <b>SQLite</b> (desenvolvimento rápido e testes automatizados) e <b>PostgreSQL</b> "
                "(ambiente de produção com suporte robusto à concorrência). Além das três tabelas base "
                "definidas na especificação original (<i>usuarios</i>, <i>agendamentos</i> e <i>bloqueios</i>), "
                "foi adicionada a tabela <b><i>audit_logs</i></b> para rastreabilidade de segurança e LGPD."
            ),
            ss["Body"],
        )
    )

    story.append(ERDiagram())
    story.append(
        Paragraph(
            ensure_latin1(
                "Figura 3 - Diagrama Entidade-Relacionamento contemplando integridade referencial, "
                "restrições de unicidade e tabela de auditoria audit_logs."
            ),
            ss["Caption"],
        )
    )

    story.append(Paragraph(ensure_latin1("4.1 Tabela: usuarios"), ss["SubHeading"]))
    story.append(
        make_styled_table(
            ["Campo", "Tipo", "Restrições / Índice", "Descrição"],
            [
                ["id", "Integer", "PK, Auto-increment", "Identificador único do usuário."],
                ["nome", "String(120)", "NOT NULL", "Nome completo do paciente ou da profissional."],
                ["email", "String(180)", "UNIQUE, INDEX, NOT NULL", "E-mail usado para login e notificações (normalizado em minúsculas)."],
                ["telefone", "String(20)", "NOT NULL", "WhatsApp formatado (XX) 9XXXX-XXXX (validado no servidor)."],
                ["senha_hash", "String(255)", "NOT NULL", "Hash criptográfico bcrypt (nunca senha em texto plano)."],
                ["tipo_usuario", "String(20)", "NOT NULL, CHECK", "Perfil RBAC: 'paciente' (padrão) ou 'profissional'."],
                ["ativo", "Boolean", "NOT NULL, DEFAULT True", "Permite desativação lógica sem perda de histórico."],
                ["criado_em", "DateTime(UTC)", "NOT NULL, DEFAULT now", "Timestamp de cadastro em UTC."],
            ],
            [26 * mm, 25 * mm, 42 * mm, 85 * mm],
            ss,
            font_padding=3.4,
        )
    )

    story.append(Paragraph(ensure_latin1("4.2 Tabela: agendamentos"), ss["SubHeading"]))
    story.append(
        make_styled_table(
            ["Campo", "Tipo", "Restrições / Índice", "Descrição"],
            [
                ["id", "Integer", "PK, Auto-increment", "Identificador único do agendamento."],
                ["usuario_id", "Integer", "FK -> usuarios.id, INDEX", "Referência ao paciente titular da sessão (ON DELETE RESTRICT)."],
                ["data_hora", "DateTime", "NOT NULL, INDEX, UNIQUE*", "Data e horário da sessão. Índice único parcial p/ status 'confirmado'."],
                ["status", "String(20)", "NOT NULL, INDEX, DEFAULT", "Valores usados: 'confirmado' (padrão) e 'cancelado'."],
                ["observacoes", "String(300)", "NULL", "Nota opcional breve (não trafega em e-mail nem WhatsApp)."],
                ["criado_em", "DateTime(UTC)", "NOT NULL, DEFAULT now", "Instante em que o agendamento foi confirmado."],
            ],
            [26 * mm, 25 * mm, 42 * mm, 85 * mm],
            ss,
            font_padding=3.4,
        )
    )

    story.append(PageBreak())

    # =======================================================================
    # PÁGINA 6: SEÇÃO 4 - MODELAGEM DO BANCO DE DADOS (PARTE 2)
    # =======================================================================
    story.append(Paragraph(ensure_latin1("SEÇÃO 4  (CONTINUAÇÃO)"), ss["SectionNum"]))
    story.append(Paragraph(ensure_latin1("4.3 Tabela: bloqueios"), ss["SubHeading"]))
    story.append(
        make_styled_table(
            ["Campo", "Tipo", "Restrições / Índice", "Descrição"],
            [
                ["id", "Integer", "PK, Auto-increment", "Identificador único do bloqueio."],
                ["data", "Date", "UNIQUE, INDEX, NOT NULL", "Data inteira bloqueada (exibida como 100% ocupada)."],
                ["motivo", "String(150)", "NOT NULL", "Descrição amigável (ex.: 'Folga', 'Congresso', 'Recesso')."],
                ["criado_em", "DateTime(UTC)", "NOT NULL, DEFAULT now", "Timestamp de criação do bloqueio em UTC."],
            ],
            [26 * mm, 25 * mm, 42 * mm, 85 * mm],
            ss,
            font_padding=3.8,
        )
    )

    story.append(Paragraph(ensure_latin1("4.4 Tabela: audit_logs (Segurança e LGPD)"), ss["SubHeading"]))
    story.append(
        make_styled_table(
            ["Campo", "Tipo", "Restrições / Índice", "Descrição"],
            [
                ["id", "Integer", "PK, Auto-increment", "Identificador sequencial do evento auditado."],
                ["evento", "String(60)", "NOT NULL, INDEX", "Ex.: login_sucesso, login_falha, agendamento_criado, csrf_invalido."],
                ["usuario_id", "Integer", "NULL, INDEX", "ID do ator (nulo em falha de login; sem FK para preservar trilha)."],
                ["ip_origem", "String(45)", "NOT NULL", "IP de origem IPv4/IPv6 (respeita TRUST_PROXY_HEADERS)."],
                ["detalhes", "String(300)", "NOT NULL, DEFAULT ''", "Resumo sanitizado (CRLF removido, e-mail/telefone mascarados, segredos ocultos)."],
                ["criado_em", "DateTime(UTC)", "NOT NULL, INDEX", "Carimbo de tempo imutável do evento em UTC."],
            ],
            [26 * mm, 25 * mm, 42 * mm, 85 * mm],
            ss,
            font_padding=3.8,
        )
    )
    story.append(Spacer(1, 7))

    story.append(
        make_callout(
            "Integridade Referencial, Soft-Cancel e Unicidade de Slot",
            "Em vez de excluir fisicamente agendamentos cancelados (DELETE), o sistema realiza transição de status "
            "para 'cancelado' (preservando histórico e auditoria). Para permitir que um horário cancelado volte a "
            "ser agendado sem gerar conflito, utiliza-se índice único parcial no ORM: "
            "uq_agendamentos_slot_confirmado em agendamentos(data_hora) WHERE status = 'confirmado' "
            "(compatível nativamente com SQLite >= 3.8.0 e PostgreSQL). No SQLite, aplicam-se automaticamente "
            "PRAGMA foreign_keys=ON, busy_timeout=5000, journal_mode=WAL e synchronous=NORMAL.",
            ss,
            accent=C_PRIMARY,
            bg=C_BG_SOFT,
            pad_v=6.2,
        )
    )

    story.append(Spacer(1, 8))
    story.append(Paragraph(ensure_latin1("4.5 Comparativo SQLite vs PostgreSQL"), ss["SubHeading"]))
    story.append(
        make_styled_table(
            ["Aspecto", "SQLite (Desenvolvimento / Testes)", "PostgreSQL (Produção)"],
            [
                ["Configuração", "Arquivo local único em instance/ (WAL ativo).", "Serviço dedicado via DATABASE_URL com TLS (?sslmode=require)."],
                ["Concorrência", "WAL + busy_timeout=5000 (bom p/ dev/baixo volume).", "Excelente (MVCC) para acessos simultâneos elevados."],
                ["Schema", "db.create_all() em :memory: nos testes unittest.", "scripts/init_db.py cria tabelas/índices; driver psycopg2 opcional."],
                ["Segurança", "Volume /app/instance (0700) fora do Git.", "Conexão TLS e usuário dedicado de menor privilégio."],
            ],
            [30 * mm, 74 * mm, 74 * mm],
            ss,
            font_padding=4.0,
        )
    )

    story.append(Spacer(1, 8))
    story.append(Paragraph(ensure_latin1("4.6 Estratégia de Índices e Política de Retenção"), ss["SubHeading"]))
    story.append(
        make_styled_table(
            ["Tabela / Índice", "Colunas", "Objetivo de Performance / Governança"],
            [
                ["ix_usuarios_email", "email (UNIQUE)", "Autenticação O(log n) e garantia de unicidade cadastral."],
                ["uq_agendamentos_slot_confirmado", "data_hora WHERE status='confirmado'", "Impede double-booking atômico liberando horários cancelados."],
                ["ix_agendamentos_data_status", "data_hora, status", "Carrega a grade semanal/diária em apenas 2 queries SQL."],
                ["ix_agendamentos_usuario_data", "usuario_id, data_hora", "Consulta rápida de 'Meus próximos agendamentos' do paciente."],
                ["ix_bloqueios_data", "data (UNIQUE)", "Cruzamento instantâneo de feriados e folgas na grade semanal."],
                ["ix_audit_logs_*", "evento, usuario_id, criado_em", "Filtragem temporal e trilha de auditoria (retenção sugerida: 12 meses)."],
            ],
            [49 * mm, 50 * mm, 79 * mm],
            ss,
            font_padding=3.6,
        )
    )

    story.append(Spacer(1, 7))
    story.append(
        make_callout(
            "Convenção Temporal (Fuso Horário)",
            "Metadados técnicos (criado_em em todas as tabelas e audit_logs) são gravados sempre em UTC naive. "
            "Os horários de atendimento da agenda (data_hora) usam horário local do servidor do consultório, "
            "garantindo consistência na exibição de slots, bloqueios e feriados nacionais.",
            ss,
            accent=C_SECONDARY,
            bg=C_BG_MINT,
            pad_v=5.8,
        )
    )

    story.append(PageBreak())

    # =======================================================================
    # PÁGINA 7: SEÇÃO 5 - FLUXO DE NOTIFICAÇÕES BILATERAIS (1 PÁGINA COMPLETA)
    # =======================================================================
    story.extend(make_section_header("5", "Fluxo de Notificações Bilaterais", ss))
    story.append(
        Paragraph(
            ensure_latin1(
                "A confirmação imediata e bilateral é um dos diferenciais centrais do PJ_Psicologa. Assim que "
                "a transação do agendamento é confirmada no banco de dados, o módulo <b>app/services/notifications.py</b> "
                "aciona em paralelo os canais de <b>E-mail (SMTP TLS/SSL)</b> e <b>WhatsApp</b> para ambos os "
                "envolvidos (paciente e psicóloga), reduzindo ausências (<i>no-shows</i>) e agilizando o contato."
            ),
            ss["Body"],
        )
    )

    story.append(NotificationFlowDiagram(height=136))
    story.append(
        Paragraph(
            ensure_latin1(
                "Figura 4 - Orquestração bilateral com fan-out paralelo via ThreadPoolExecutor após o commit "
                "transacional, garantindo baixa latência na resposta HTTP ao paciente."
            ),
            ss["Caption"],
        )
    )

    story.append(Paragraph(ensure_latin1("5.1 Matriz de Destinatários e Conteúdo das Mensagens"), ss["SubHeading"]))
    story.append(
        make_styled_table(
            ["Destinatário", "Canal", "Dados Obrigatórios na Mensagem", "Objetivo"],
            [
                [
                    "Paciente",
                    "E-mail (HTML + texto)",
                    "Nome do paciente, data, horário, nome da psicóloga, orientações de cancelamento.",
                    "Comprovante formal e fácil busca.",
                ],
                [
                    "Paciente",
                    "WhatsApp",
                    "Confirmação direta com data, horário e nome da profissional.",
                    "Alta taxa de leitura imediata.",
                ],
                [
                    "Profissional",
                    "E-mail (HTML + texto)",
                    "Nome completo do paciente, data, horário, e-mail e WhatsApp formatado.",
                    "Registro organizado da agenda.",
                ],
                [
                    "Profissional",
                    "WhatsApp",
                    "Alerta sintético com paciente, data, horário e número de WhatsApp para contato.",
                    "Resposta rápida e gestão ágil.",
                ],
            ],
            [24 * mm, 33 * mm, 78 * mm, 43 * mm],
            ss,
            font_padding=3.0,
        )
    )

    story.append(Paragraph(ensure_latin1("5.2 Provedores e Padrão Adapter (E-mail e WhatsApp)"), ss["SubHeading"]))
    story.append(
        make_styled_table(
            ["Serviço", "Adapter / Biblioteca", "Configuração e Uso Recomendado"],
            [
                [
                    "E-mail SMTP",
                    "smtplib + email.mime (stdlib)",
                    "Conexão cifrada via <b>STARTTLS (587)</b> ou SSL/TLS (465). Credenciais via EMAIL_HOST, "
                    "EMAIL_PORT, EMAIL_USER e EMAIL_PASS. Compatível com SendGrid, Mailgun ou SMTP corporativo.",
                ],
                [
                    "WhatsApp (Twilio)",
                    "REST API oficial Twilio",
                    "Produção corporativa com SLA e conformidade oficial WhatsApp Business. "
                    "Autenticação via Account SID e Auth Token injetados por ambiente.",
                ],
                [
                    "WhatsApp (Evolution)",
                    "Evolution API (HTTP JSON)",
                    "Alternativa flexível auto-hospedada para instâncias WhatsApp conectadas via API key "
                    "com custo operacional reduzido.",
                ],
                [
                    "WhatsApp (Mock)",
                    "Mock Provider interno",
                    "Modo seguro para dev local e testes (unittest): registra apenas o destinatário mascarado em log "
                    "sem efetuar chamadas externas nem gerar cobrança.",
                ],
            ],
            [30 * mm, 42 * mm, 106 * mm],
            ss,
            font_padding=2.3,
        )
    )

    story.append(Paragraph(ensure_latin1("5.3 Paralelismo, Resiliência e Observabilidade"), ss["SubHeading"]))
    story.append(make_bullet(
        "<b>Execução paralela não-bloqueante:</b> as 4 entregas (2 e-mails + 2 WhatsApps) rodam em paralelo "
        "via <i>concurrent.futures.ThreadPoolExecutor</i> (até 4 workers), com snapshot imutável de configuração "
        "e opção <i>NOTIFICATIONS_ASYNC=true</i> para disparo em background.",
        ss,
    ))
    story.append(make_bullet(
        "<b>Timeouts estritos:</b> cada chamada SMTP ou HTTP (Twilio/Evolution) define timeout explícito de "
        "<b>10 segundos</b> e cada futuro aguarda no máximo <b>20 segundos</b>, evitando esgotamento de threads.",
        ss,
    ))
    story.append(make_bullet(
        "<b>Minimização LGPD nos canais externos:</b> o campo opcional <i>observacoes</i> nunca é incluído "
        "nos e-mails nem nas mensagens de WhatsApp, e os logs mascaram e-mail e telefone (ex.: <i>m***@dom.com</i>, <i>***-4321</i>).",
        ss,
    ))
    story.append(make_bullet(
        "<b>Degradação graciosa:</b> falha definitiva em um canal não reverte o agendamento já salvo no "
        "banco. O incidente é registrado apenas com o tipo do erro, sem expor credenciais ou tokens.",
        ss,
    ))
    story.append(make_bullet(
        "<b>Sanitização (Anti-Injection):</b> cabeçalhos de e-mail removem quebras de linha (<i>CR/LF</i>) "
        "contra <i>SMTP Header Injection</i> e os identificadores Twilio/Evolution e URL base passam por validação de formato.",
        ss,
    ))
    story.append(Spacer(1, 3))

    story.append(
        make_callout(
            "Evolução Recomendada para Alto Volume",
            "Para cenários com alta concorrência ou lembretes agendados (24h antes da sessão), o mesmo contrato "
            "desacoplado de app/services/notifications.py permite migrar do ThreadPoolExecutor para uma fila "
            "persistente (Celery/RQ + Redis) sem alterar as rotas da aplicação.",
            ss,
            accent=C_SECONDARY,
            bg=C_BG_MINT,
            pad_v=3.8,
        )
    )

    story.append(PageBreak())

    # =======================================================================
    # PÁGINA 8: SEÇÃO 6 - SEGURANÇA, SECOPS, DEVOPS E LGPD (PARTE 1)
    # =======================================================================
    story.extend(make_section_header("6", "Segurança, SecOps, DevOps e Conformidade LGPD", ss))
    story.append(
        Paragraph(
            ensure_latin1(
                "Aplicações da área de saúde mental manipulam dados pessoais e metadados potencialmente "
                "sensíveis (identificação, contato e horários de atendimento psicológico). Por isso, o "
                "PJ_Psicologa adota defesa em profundidade (<i>Defense in Depth</i>) alinhada ao <b>OWASP Top 10</b>, "
                "boas práticas de <b>SecOps/DevOps</b> e requisitos da <b>LGPD</b>."
            ),
            ss["Body"],
        )
    )

    story.append(Paragraph(ensure_latin1("6.1 Matriz de Controles de Segurança da Aplicação (AppSec)"), ss["SubHeading"]))
    sec_rows = [
        [
            "Hash e Anti-Timing",
            "<b>bcrypt</b> (custo mínimo 12 em produção) com salt aleatório único por usuário. "
            "No login, usuários inexistentes/inativos passam por verificação bcrypt dummy (mitigação anti-timing).",
            "OWASP A02 / A07",
        ],
        [
            "Proteção CSRF",
            "Token criptográfico por sessão validado globalmente em <i>before_request</i> (<i>app/security.py</i>) "
            "com <i>hmac.compare_digest</i> em requisições POST/PUT/PATCH/DELETE (formulários e JSON).",
            "OWASP A01 / A05",
        ],
        [
            "CSP Estrito",
            "Header <i>Content-Security-Policy</i> restritivo (<i>default-src 'self'; script-src 'self'; "
            "style-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'</i>). Assets self-hosted.",
            "OWASP A03 / XSS",
        ],
        [
            "Rate Limiting",
            "Janela deslizante thread-safe em memória (<i>RateLimiter</i>) aplicada em <i>/login</i>, "
            "<i>/cadastro</i> e <i>/agendar</i>, retornando HTTP 429 com <i>Retry-After</i>.",
            "OWASP A07 / DoS",
        ],
        [
            "RBAC e Open Redirect",
            "Controle de acesso <i>@profissional_required</i> em <i>/painel*</i>, verificação de ownership no "
            "cancelamento e <i>is_safe_redirect_url()</i> bloqueando redirecionamentos externos no parâmetro <i>next</i>.",
            "OWASP A01",
        ],
        [
            "Sessão Segura",
            "Cookies assinados com <i>SECRET_KEY</i> forte (mín. 32 chars em prod), flags <b>HttpOnly</b>, "
            "<b>SameSite=Lax</b> e <b>Secure</b> (obrigatório em prod). <i>session.clear()</i> no login/logout e TTL de 8h.",
            "OWASP A07",
        ],
        [
            "Headers Defensivos",
            "<i>X-Content-Type-Options: nosniff</i>, <i>X-Frame-Options: DENY</i>, <i>Referrer-Policy</i>, "
            "<i>Permissions-Policy</i>, <i>COOP</i>, <i>CORP</i>, <i>HSTS</i> (prod/HTTPS) e <i>Cache-Control: no-store</i>.",
            "Hardening HTTP",
        ],
        [
            "Segredos e Logs",
            "Credenciais apenas em <b>.env</b> (bloqueado no <i>.gitignore</i>). Logs/auditoria mascaram e-mail e "
            "telefone, removem CRLF e ocultam padrões sensíveis (<i>senha</i>, <i>token</i>, <i>secret</i>).",
            "SecOps / LGPD",
        ],
        [
            "Prevenção SQLi / XSS",
            "Consultas 100% parametrizadas via SQLAlchemy ORM e autoescape contextual do Jinja2 "
            "sem bypass de escape HTML (validado por <i>scripts/security_check.py</i>).",
            "OWASP A03",
        ],
    ]
    story.append(
        make_styled_table(
            ["Controle", "Implementação Técnica", "Referência"],
            sec_rows,
            [32 * mm, 112 * mm, 34 * mm],
            ss,
            font_padding=3.6,
        )
    )

    story.append(Spacer(1, 6))
    story.append(Paragraph(ensure_latin1("6.2 DevOps, Conteinerização Segura e Pipeline CI"), ss["SubHeading"]))
    story.append(make_bullet(
        "<b>Dockerfile endurecido (não-root):</b> imagem enxuta <i>python:3.11-slim</i> executando "
        "<i>gunicorn</i> (2 workers, 4 threads <i>gthread</i>, <i>--worker-tmp-dir /tmp</i>) com usuário "
        "dedicado <b>appuser</b> (UID/GID 10001) e pasta <i>/app/instance</i> com permissão <i>700</i>.",
        ss,
    ))
    story.append(make_bullet(
        "<b>Docker Compose hardened:</b> <i>read_only: true</i>, <i>cap_drop: [ALL]</i>, "
        "<i>security_opt: [no-new-privileges:true]</i>, <i>tmpfs /tmp</i> (<i>noexec,nosuid,nodev,size=64m</i>), "
        "volume persistente <i>agendamento_data:/app/instance</i> e porta publicada apenas em <i>127.0.0.1:5000</i>.",
        ss,
    ))
    story.append(make_bullet(
        "<b>Pipeline de CI (.github/workflows/ci-secops.yml):</b> em cada push/PR executa "
        "(1) <i>python -m compileall -q app run.py scripts</i>, (2) scanner SecOps estático "
        "<i>python scripts/security_check.py</i> (7 verificações: .env, .gitignore, segredos, padrões "
        "inseguros, CSRF, CSP e Dockerfile) e (3) <i>python -m unittest discover -s tests -v</i>.",
        ss,
    ))
    story.append(make_bullet(
        "<b>Hook local e Healthcheck:</b> <i>scripts/pre-commit-hook.sh</i> bloqueia commits com "
        "<i>.env</i>, bancos <i>*.db</i> ou chaves privadas; o <i>HEALTHCHECK</i> consulta <i>/health</i> "
        "retornando 200 OK ou 503 sem expor detalhes internos.",
        ss,
    ))

    story.append(PageBreak())

    # =======================================================================
    # PÁGINA 9: SEÇÃO 6 - LGPD E HARDENING HTTP (PARTE 2)
    # =======================================================================
    story.append(Paragraph(ensure_latin1("SEÇÃO 6  (CONTINUAÇÃO)"), ss["SectionNum"]))
    story.append(Paragraph(ensure_latin1("6.3 Conformidade com a LGPD (Lei 13.709/2018)"), ss["SubHeading"]))
    lgpd_rows = [
        [
            "Finalidade e Minimização",
            "Coleta restrita a nome, e-mail, telefone/WhatsApp e credenciais de acesso. O sistema "
            "<b>não armazena prontuários clínicos</b>, diagnósticos ou histórico terapêutico.",
        ],
        [
            "Base Legal e Transparência",
            "Execução de procedimento preliminar / contrato de agendamento e consentimento explícito para "
            "envio de notificações transacionais (e-mail e WhatsApp).",
        ],
        [
            "Sigilo e Isolamento",
            "Pacientes veem apenas a própria reserva; horários de outros clientes aparecem apenas "
            "como 'Ocupado', resguardando o sigilo inerente ao acompanhamento psicológico.",
        ],
        [
            "Rastreabilidade (Audit Log)",
            "Eventos de autenticação, agendamento, cancelamento e bloqueio são gravados em "
            "<i>audit_logs</i> sem incluir senhas, tokens ou texto sensível.",
        ],
        [
            "Direitos do Titular e Retenção",
            "Suporte a solicitações de acesso, correção cadastral, revogação/desativação de conta "
            "(<i>ativo = False</i>) e exclusão/anonimização conforme prazo legal e regulatório.",
        ],
        [
            "Segurança de Transporte",
            "Produção obrigatoriamente sobre HTTPS (TLS 1.2+) via proxy reverso (Nginx/Caddy/Traefik) "
            "e criptografia TLS nas conexões SMTP e APIs de WhatsApp.",
        ],
    ]
    story.append(
        make_styled_table(
            ["Princípio LGPD", "Prática Adotada no PJ_Psicologa"],
            lgpd_rows,
            [47 * mm, 131 * mm],
            ss,
            header_bg=C_SECONDARY_DARK,
            font_padding=4.0,
        )
    )

    story.append(Spacer(1, 8))
    story.append(Paragraph(ensure_latin1("6.4 Perfil Recomendado de Headers HTTP & Política CSP"), ss["SubHeading"]))
    csp_lines = [
        "Content-Security-Policy: default-src 'self';",
        "                         script-src 'self';",
        "                         style-src 'self';",
        "                         img-src 'self' data:;",
        "                         font-src 'self';",
        "                         object-src 'none';",
        "                         frame-ancestors 'none';",
        "                         base-uri 'self';",
        "                         form-action 'self'",
        "X-Content-Type-Options: nosniff",
        "X-Frame-Options: DENY",
        "Referrer-Policy: strict-origin-when-cross-origin",
        "Permissions-Policy: geolocation=(), microphone=(), camera=()",
        "Cross-Origin-Opener-Policy: same-origin",
        "Cross-Origin-Resource-Policy: same-origin",
        "Cache-Control: no-store, no-cache, must-revalidate, max-age=0  # Exceto static/health",
        "Pragma: no-cache  |  Expires: 0",
        "Strict-Transport-Security: max-age=31536000; includeSubDomains  # HTTPS/Prod",
    ]
    story.append(make_code_box(csp_lines, ss, title="Headers Defensivos Injetados em Todas as Respostas HTTP", pad_v=4.6))

    story.append(Spacer(1, 7))
    story.append(Paragraph(ensure_latin1("6.5 Política de Rotação de Segredos e Rate Limits Implementados"), ss["SubHeading"]))
    story.append(
        make_styled_table(
            ["Rota / Recurso", "Política Implementada", "Finalidade"],
            [
                ["POST /login", "10 requisições / minuto por IP", "Mitigação de força bruta e credential stuffing."],
                ["POST /cadastro", "8 requisições / minuto por IP", "Prevenção de contas falsas e spam cadastral."],
                ["POST /agendar", "20 requisições / minuto por IP", "Proteção contra abuso de agenda e cota de SMTP/WhatsApp."],
                ["SECRET_KEY / Tokens API", "Rotação periódica (90-180 dias)", "Redução do impacto de eventual exposição (ver SECOPS_DEVOPS_POLICY.md)."],
            ],
            [45 * mm, 55 * mm, 78 * mm],
            ss,
            font_padding=3.6,
        )
    )

    story.append(Spacer(1, 8))
    story.append(
        make_callout(
            "Nota de Governança: Gestão de Incidentes e Backup",
            "Em produção com PostgreSQL, recomenda-se rotina diária de backup criptografado com teste "
            "periódico de restauração (RPO <= 24h) e plano objetivo de notificação caso ocorra incidente "
            "de segurança envolvendo dados pessoais, conforme diretrizes da ANPD.",
            ss,
            accent=C_WARN,
            bg=C_BG_WARN,
            title_color=C_WARN,
            pad_v=6.0,
        )
    )

    story.append(PageBreak())

    # =======================================================================
    # PÁGINA 10: SEÇÃO 7 - INSTALAÇÃO, .ENV, EXECUÇÃO E TESTES (1 PÁGINA)
    # =======================================================================
    story.extend(make_section_header("7", "Guia de Instalação, Configuração (.env), Execução e Testes", ss))
    story.append(
        Paragraph(
            ensure_latin1(
                "Roteiro padronizado para preparar o ambiente, configurar variáveis sensíveis com segurança, "
                "executar a aplicação localmente (Windows PowerShell 5.1 ou Linux/macOS) ou em container Docker "
                "e validar a integridade do sistema com testes automatizados e scanners de segurança."
            ),
            ss["Body"],
        )
    )

    story.append(Paragraph(ensure_latin1("7.1 Pré-requisitos e Instalação Local"), ss["SubHeading"]))
    setup_cmds = [
        "# Windows PowerShell 5.1 (Python 3.11+ instalado; use ';', nunca '&&')",
        "python -m venv .venv; .\\.venv\\Scripts\\Activate.ps1",
        "python -m pip install --upgrade pip; pip install -r requirements.txt",
        "Copy-Item .env.example .env    # Preencha localmente (nunca commite o .env!)",
        "python scripts/init_db.py      # Cria tabelas (e admin se ADMIN_EMAIL/ADMIN_PASSWORD definidos)",
        "python run.py                  # Sobe servidor local em http://127.0.0.1:5000",
    ]
    story.append(make_code_box(setup_cmds, ss, title="Passo a Passo Local - Windows PowerShell 5.1", pad_v=3.8))

    story.append(Paragraph(ensure_latin1("7.2 Referência de Variáveis de Ambiente (.env)"), ss["SubHeading"]))
    env_rows = [
        ["FLASK_ENV", "Não", "development", "Perfil de configuração (development, testing, production)."],
        ["SECRET_KEY", "<b>Prod</b>", "(aleatória 32+ chars)", "Chave criptográfica de sessão e assinatura CSRF."],
        ["DATABASE_URL", "Não", "(vazio = SQLite WAL)", "URI SQLAlchemy (prod: postgresql://user:pass@host/db?sslmode=require)."],
        ["SESSION_COOKIE_SECURE", "Prod", "true (forçado em prod)", "Exige HTTPS para envio do cookie de sessão."],
        ["BCRYPT_ROUNDS / RATE_LIMIT_ENABLED", "Não", "12 / true", "Custo bcrypt (mín. 12 em prod) e ativação do RateLimiter."],
        ["PSICOLOGA_NOME / EMAIL / WHATSAPP", "Não", "Dra. Helena Martins", "Dados institucionais e destino dos alertas bilaterais."],
        ["ADMIN_EMAIL / ADMIN_PASSWORD", "Opcional", "(somente no init_db.py)", "Provisiona/atualiza conta profissional sem senha padrão no código."],
        ["EMAIL_MODE / EMAIL_HOST / PORT", "SMTP", "mock (ou auto/smtp)", "Modo e servidor SMTP (587 STARTTLS ou 465 SSL)."],
        ["EMAIL_USER / PASS / USE_TLS / SSL", "SMTP", "usuario / senha-de-app", "Credenciais SMTP carregadas apenas do ambiente (EMAIL_FROM opcional)."],
        ["WHATSAPP_PROVIDER", "Não", "mock", "Adapter ativo: 'mock', 'twilio' ou 'evolution'."],
        ["TWILIO_ACCOUNT_SID / TOKEN / FROM", "Twilio", "(credenciais Twilio)", "Obrigatório com WHATSAPP_PROVIDER=twilio."],
        ["EVOLUTION_API_URL / KEY / INSTANCE", "Evol.", "(URL https + API key)", "Obrigatório com WHATSAPP_PROVIDER=evolution."],
        ["WORK_DAYS / START / END / SLOT_MIN", "Não", "0,1,2,3,4 / 8 / 18 / 60", "Dias úteis (0=seg..6=dom), expediente e duração (min)."],
        ["NOTIFICATIONS_ASYNC", "Não", "false", "false = síncrono; true = disparo em thread background."],
    ]
    story.append(
        make_styled_table(
            ["Variável", "Obrig.", "Padrão / Exemplo", "Finalidade"],
            env_rows,
            [50 * mm, 14 * mm, 41 * mm, 73 * mm],
            ss,
            font_padding=1.9,
        )
    )

    story.append(Paragraph(ensure_latin1("7.3 Execução com Docker Compose (Endurecido)"), ss["SubHeading"]))
    docker_cmds = [
        "docker compose build                                # Imagem python:3.11-slim + appuser",
        "docker compose up -d                                # read_only, cap_drop ALL, no-new-privileges",
        "docker compose exec web python scripts/init_db.py   # Inicializa schema no volume agendamento_data",
        "docker compose ps; docker compose logs -f web       # Verifica HEALTHCHECK (/health) e logs",
    ]
    story.append(make_code_box(docker_cmds, ss, title="Comandos Docker Compose", pad_v=3.0))

    story.append(Paragraph(ensure_latin1("7.4 Verificação Automatizada e Testes"), ss["SubHeading"]))
    test_cmds = [
        "python -m compileall -q app run.py scripts     # Checagem de sintaxe (byte-compile)",
        "python scripts/security_check.py               # Scanner SecOps estático (7/7 verificações)",
        "python -m unittest discover -s tests -v        # Suíte automatizada (unittest)",
    ]
    story.append(make_code_box(test_cmds, ss, title="Qualidade e Segurança Contínua (CI SecOps)", pad_v=3.0))
    story.append(Spacer(1, 2.0))
    story.append(make_bullet("<b>Testes unitários:</b> máscara/regex de WhatsApp, feriados nacionais BR (<i>holidays_br.py</i>), geração de slots e modo mock.", ss))
    story.append(make_bullet("<b>Testes de integração:</b> cadastro -> login -> agenda -> bloqueio de feriado -> agendamento -> disparo bilateral (via mock).", ss))
    story.append(make_bullet("<b>Testes de segurança:</b> bcrypt, bloqueio CSRF, headers CSP/COOP/CORP, RBAC (negação em <i>/painel</i>) e anti-double-booking.", ss))

    story.append(Spacer(1, 2.5))
    story.append(
        make_callout(
            "Dica de Operação Segura",
            "Gere uma SECRET_KEY forte com: python -c \"import secrets; print(secrets.token_hex(32))\". "
            "Nunca reutilize chaves de desenvolvimento em produção nem inclua o arquivo .env em commits, "
            "anexos de e-mail ou builds Docker.",
            ss,
            accent=C_PRIMARY,
            bg=C_BG_SOFT,
            pad_v=3.5,
        )
    )

    story.append(PageBreak())

    # =======================================================================
    # PÁGINA 11: SEÇÃO 8 - ROADMAP E CHECKLIST (1 PÁGINA FINAL COMPLETA)
    # =======================================================================
    story.extend(make_section_header("8", "Roadmap de Evolução e Checklist Operacional", ss))
    story.append(
        Paragraph(
            ensure_latin1(
                "O desenvolvimento segue uma evolução incremental orientada a valor e redução de risco: "
                "primeiro entrega-se o núcleo funcional confiável e seguro (MVP), depois consolida-se a "
                "automação de notificações, hardening e observabilidade em produção, abrindo caminho para "
                "recursos clínicos avançados nas fases seguintes."
            ),
            ss["Body"],
        )
    )

    story.append(RoadmapTimelineDiagram())
    story.append(
        Paragraph(
            ensure_latin1(
                "Figura 5 - Roadmap evolutivo em quatro fases progressivas, da fundação do MVP a recursos "
                "de atendimento clínico avançado."
            ),
            ss["Caption"],
        )
    )

    story.append(Paragraph(ensure_latin1("8.1 Detalhamento das Fases"), ss["SubHeading"]))
    rm_rows = [
        [
            "<b>Fase 1</b><br/>MVP Core",
            "Configuração de ambiente (venv + .env), modelagem SQLAlchemy (usuarios, agendamentos, "
            "bloqueios, audit_logs), cadastro/login com máscara WhatsApp e agenda com feriados BR.",
            "Fluxo ponta a ponta operando localmente em SQLite.",
        ],
        [
            "<b>Fase 2</b><br/>Notificações & SecOps",
            "SMTP TLS/SSL, adapters WhatsApp (Twilio/Evolution/Mock), ThreadPoolExecutor, "
            "CSRF global, CSP estrito, COOP/CORP, anti-timing, rate limiting, RBAC e testes unittest.",
            "Notificações bilaterais e controles AppSec validados.",
        ],
        [
            "<b>Fase 3</b><br/>Produção & DevOps",
            "Dockerfile python:3.11-slim com appuser/gunicorn, docker-compose (read_only, cap_drop ALL, "
            "no-new-privileges), CI ci-secops.yml (compileall, security_check.py, unittest) e pre-commit hook.",
            "Go-live endurecido com proxy HTTPS e backup diário.",
        ],
        [
            "<b>Fase 4</b><br/>Evolução Clínica",
            "Lembretes automáticos 24h antes da sessão (fila Celery/RQ), link de teleconsulta "
            "(Google Meet/Jitsi), confirmação de presença e pagamento opcional via Pix.",
            "Redução de faltas e ampliação do autoatendimento.",
        ],
    ]
    story.append(
        make_styled_table(
            ["Fase", "Entregas Principais", "Critério de Conclusão"],
            rm_rows,
            [28 * mm, 97 * mm, 53 * mm],
            ss,
            font_padding=3.2,
        )
    )

    story.append(Paragraph(ensure_latin1("8.2 Checklist Operacional de Go-Live"), ss["SubHeading"]))
    chk_rows = [
        ["[  ]", "Segredos & .env", "SECRET_KEY única (32+ bytes), DEBUG desativado, .env fora do Git."],
        ["[  ]", "Banco de Dados", "PostgreSQL provisionado, migrações aplicadas e backup diário ativo."],
        ["[  ]", "HTTPS & Cookies", "Certificado TLS válido, HSTS ativo e SESSION_COOKIE_SECURE=True."],
        ["[  ]", "Headers & CSP", "CSP estrito validado no navegador sem erros nem scripts de CDN externos."],
        ["[  ]", "Feriados & Folgas", "Feriados nacionais do ano corrente validados e datas de folga cadastradas."],
        ["[  ]", "Notificações", "Teste real de envio SMTP TLS e WhatsApp para paciente e psicóloga concluído."],
        ["[  ]", "RBAC & Auditoria", "Conta admin criada com senha forte; paciente bloqueado nas rotas /painel."],
        ["[  ]", "CI & Scanners", "unittest verde, security_check.py 7/7 OK, compileall OK e pre-commit-hook.sh ativo."],
        ["[  ]", "LGPD & Privacidade", "Aviso de privacidade publicado e canal de atendimento ao titular definido."],
    ]
    story.append(
        make_styled_table(
            ["Status", "Item de Verificação", "Evidência / Critério Mínimo"],
            chk_rows,
            [13 * mm, 38 * mm, 127 * mm],
            ss,
            header_bg=C_PRIMARY_DARK,
            font_padding=3.0,
        )
    )

    story.append(Paragraph(ensure_latin1("8.3 Controle de Revisões"), ss["SubHeading"]))
    rev_rows = [
        [
            "v1.0.0",
            DOC_DATE,
            "Documentation Architect",
            "Emissão inicial consolidada com base em projeto_sistema_agendamento_psicologa.md.",
        ],
        [
            DOC_VERSION,
            DOC_DATE,
            "Senior Code Reviewer",
            "Sincronização integral com código real: rotas, schema ORM, CSP/COOP/CORP, Docker, CI SecOps e unittest.",
        ],
    ]
    story.append(
        make_styled_table(
            ["Versão", "Data", "Responsável", "Descrição da Revisão"],
            rev_rows,
            [18 * mm, 28 * mm, 42 * mm, 90 * mm],
            ss,
            font_padding=3.2,
        )
    )

    story.append(Spacer(1, 7))
    story.append(
        make_callout(
            "Encerramento Técnico",
            "Este documento reflete o padrão arquitetural, funcional e de segurança do projeto PJ_Psicologa. "
            "Alterações relevantes de schema, provedores de notificação ou controles de segurança devem ser "
            "acompanhadas da atualização correspondente da versão desta documentação e reexecução da suíte de testes.",
            ss,
            accent=C_PRIMARY,
            bg=C_BG_MINT,
            pad_v=5.2,
        )
    )

    return story


# ---------------------------------------------------------------------------
# Ponto de Entrada Principal
# ---------------------------------------------------------------------------
def generate_pdf() -> Path:
    project_root = Path(__file__).resolve().parent.parent
    output_path = project_root / DOC_OUTPUT_REL
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = BaseDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=MARGIN_L,
        rightMargin=MARGIN_R,
        topMargin=MARGIN_T,
        bottomMargin=MARGIN_B,
        title=ensure_latin1(f"{DOC_PROJECT} - {DOC_TITLE}"),
        author=ensure_latin1("Documentation Architect - PJ_Psicologa"),
        subject=ensure_latin1(DOC_SUBTITLE),
        keywords=ensure_latin1("PJ_Psicologa, Flask, SQLAlchemy, LGPD, SecOps, Agendamento, WhatsApp, SMTP"),
    )

    cover_frame = Frame(
        MARGIN_L, MARGIN_B, CONTENT_W, PAGE_H - MARGIN_B - 4 * mm,
        leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="cover_frame",
    )
    internal_frame = Frame(
        MARGIN_L, MARGIN_B, CONTENT_W, PAGE_H - MARGIN_T - MARGIN_B,
        leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="internal_frame",
    )

    doc.addPageTemplates(
        [
            PageTemplate(id="cover", frames=[cover_frame], onPage=draw_cover_background),
            PageTemplate(id="internal", frames=[internal_frame]),
        ]
    )

    ss = build_styles()
    story = build_cover_story(ss) + build_internal_story(ss)
    doc.build(story, canvasmaker=NumberedCanvas)
    return output_path


if __name__ == "__main__":
    out = generate_pdf()
    print(f"PDF gerado com sucesso em: {out}")
    print(f"Tamanho: {os.path.getsize(out):,} bytes")
