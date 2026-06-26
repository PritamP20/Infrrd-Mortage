"""
generate_pipeline_diagram.py
Produces InfrX_Pipeline_Flow.pdf — a visual flow-diagram PDF.
Every page is a diagram drawn with canvas primitives (boxes, arrows, diamonds).
"""

import math, os
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Spacer, PageBreak
from reportlab.platypus.flowables import Flowable

PAGE_W, PAGE_H = letter          # 612 × 792 pt
MARGIN = 0.65 * inch
DW = PAGE_W - 2 * MARGIN         # 470 pt drawable width

# ── Palette ───────────────────────────────────────────────────────────────────
BG     = colors.HexColor('#0F172A')
CARD   = colors.HexColor('#1E293B')
BORDER = colors.HexColor('#334155')

S1 = colors.HexColor('#3B82F6')   # blue   – extraction
S2 = colors.HexColor('#7C3AED')   # purple – classification
S3 = colors.HexColor('#059669')   # green  – segmentation
S4 = colors.HexColor('#D97706')   # amber  – stitching
S5 = colors.HexColor('#E11D48')   # rose   – render

WHITE  = colors.white
LGRAY  = colors.HexColor('#CBD5E1')
MGRAY  = colors.HexColor('#64748B')
DGRAY  = colors.HexColor('#334155')
GREEN  = colors.HexColor('#22C55E')
RED    = colors.HexColor('#EF4444')
YELLOW = colors.HexColor('#FCD34D')

# ── Low-level drawing helpers ─────────────────────────────────────────────────

def rbox(c, x, y, w, h, fill, r=8, stroke=None, sw=1):
    c.setFillColor(fill)
    if stroke:
        c.setStrokeColor(stroke)
        c.setLineWidth(sw)
        c.roundRect(x, y, w, h, r, fill=1, stroke=1)
    else:
        c.roundRect(x, y, w, h, r, fill=1, stroke=0)

def txt(c, x, y, text, font='Helvetica', size=9, color=WHITE, anchor='c'):
    c.setFillColor(color)
    c.setFont(font, size)
    if anchor == 'c':
        c.drawCentredString(x, y, text)
    elif anchor == 'l':
        c.drawString(x, y, text)
    elif anchor == 'r':
        c.drawRightString(x, y, text)

def arrow_down(c, cx, y_top, y_bot, col=MGRAY, lw=2, hs=7):
    """Vertical down arrow from y_top to y_bot."""
    c.setStrokeColor(col)
    c.setFillColor(col)
    c.setLineWidth(lw)
    c.line(cx, y_top, cx, y_bot + hs)
    p = c.beginPath()
    p.moveTo(cx,        y_bot)
    p.lineTo(cx - hs*.55, y_bot + hs)
    p.lineTo(cx + hs*.55, y_bot + hs)
    p.close()
    c.drawPath(p, fill=1, stroke=0)

def arrow_right(c, x_left, x_right, cy, col=MGRAY, lw=2, hs=7):
    c.setStrokeColor(col)
    c.setFillColor(col)
    c.setLineWidth(lw)
    c.line(x_left, cy, x_right - hs, cy)
    p = c.beginPath()
    p.moveTo(x_right,        cy)
    p.lineTo(x_right - hs,   cy + hs*.55)
    p.lineTo(x_right - hs,   cy - hs*.55)
    p.close()
    c.drawPath(p, fill=1, stroke=0)

def arrow_left(c, x_right, x_left, cy, col=MGRAY, lw=2, hs=7):
    c.setStrokeColor(col)
    c.setFillColor(col)
    c.setLineWidth(lw)
    c.line(x_right, cy, x_left + hs, cy)
    p = c.beginPath()
    p.moveTo(x_left,        cy)
    p.lineTo(x_left + hs,   cy + hs*.55)
    p.lineTo(x_left + hs,   cy - hs*.55)
    p.close()
    c.drawPath(p, fill=1, stroke=0)

def arrow_up(c, cx, y_bot, y_top, col=MGRAY, lw=2, hs=7):
    c.setStrokeColor(col)
    c.setFillColor(col)
    c.setLineWidth(lw)
    c.line(cx, y_bot, cx, y_top - hs)
    p = c.beginPath()
    p.moveTo(cx,        y_top)
    p.lineTo(cx - hs*.55, y_top - hs)
    p.lineTo(cx + hs*.55, y_top - hs)
    p.close()
    c.drawPath(p, fill=1, stroke=0)

def diamond(c, cx, cy, w, h, fill, line1='', line2=''):
    c.setFillColor(fill)
    p = c.beginPath()
    p.moveTo(cx,       cy + h/2)
    p.lineTo(cx + w/2, cy)
    p.lineTo(cx,       cy - h/2)
    p.lineTo(cx - w/2, cy)
    p.close()
    c.drawPath(p, fill=1, stroke=0)
    if line1:
        c.setFillColor(WHITE)
        c.setFont('Helvetica-Bold', 8)
        c.drawCentredString(cx, cy + (5 if line2 else 2), line1)
    if line2:
        c.setFont('Helvetica', 7)
        c.setFillColor(colors.HexColor('#FEF3C7'))
        c.drawCentredString(cx, cy - 7, line2)

def badge(c, x, y, w, h, fill, text, tcolor=WHITE, fs=7.5):
    rbox(c, x, y, w, h, fill, r=h/2)
    txt(c, x + w/2, y + h/2 - fs*0.36, text, 'Helvetica-Bold', fs, tcolor)

def line_seg(c, x1, y1, x2, y2, col=MGRAY, lw=1.5):
    c.setStrokeColor(col)
    c.setLineWidth(lw)
    c.line(x1, y1, x2, y2)

def process_box(c, x, y, w, h, fill, title, subtitle='', badge_text='', badge_col=None, r=8):
    rbox(c, x, y, w, h, fill, r=r)
    title_y = y + h/2 + (6 if subtitle else 2)
    txt(c, x + w/2, title_y, title, 'Helvetica-Bold', 10, WHITE)
    if subtitle:
        txt(c, x + w/2, y + h/2 - 10, subtitle, 'Helvetica', 7.5, colors.HexColor('#CBD5E1'))
    if badge_text:
        bc = badge_col or colors.HexColor('#FFFFFF22')
        badge(c, x + 6, y + h - 18, 50, 13, bc, badge_text, WHITE, 6.5)

# ── Custom Flowable base ───────────────────────────────────────────────────────

class DiagramFlowable(Flowable):
    def __init__(self, width, height):
        Flowable.__init__(self)
        self.width  = width
        self.height = height

    def draw(self):
        # Dark card background for every diagram
        rbox(self.canv, 0, 0, self.width, self.height, CARD, r=14)


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 1 — COVER
# ══════════════════════════════════════════════════════════════════════════════

class CoverDiagram(DiagramFlowable):
    """Full-width cover with pipeline node strip."""
    def __init__(self):
        super().__init__(DW, 420)

    def draw(self):
        c = self.canv
        W, H = self.width, self.height

        # Background gradient simulation — layered dark rectangles
        for i, col in enumerate([
            colors.HexColor('#0F172A'), colors.HexColor('#111827'),
            colors.HexColor('#0F172A'),
        ]):
            rbox(c, 0, H - (i+1)*H//3, W, H//3 + 2, col, r=0 if i in (0,1) else 14)
        rbox(c, 0, 0, W, H, colors.HexColor('#0F172A'), r=14)

        # Thin accent line at top
        c.setFillColor(colors.HexColor('#4F46E5'))
        c.rect(0, H - 5, W, 5, fill=1, stroke=0)

        # Title
        txt(c, W/2, H - 55, 'InfrX', 'Helvetica-Bold', 42, WHITE)
        txt(c, W/2, H - 82, 'Mortgage Document Intelligence Pipeline', 'Helvetica', 15,
            colors.HexColor('#94A3B8'))
        txt(c, W/2, H - 104, 'Visual Flow Architecture · 5 Stages · End-to-End', 'Helvetica', 10,
            colors.HexColor('#475569'))

        # ── 5 stage nodes in a row ──────────────────────────────────────────
        stage_data = [
            (S1, '1', 'EXTRACT',  'pdfplumber\n+ GPT-4o-mini'),
            (S2, '2', 'CLASSIFY', '3-level\ncascade'),
            (S3, '3', 'SEGMENT',  'PSS boundary\ndetection'),
            (S4, '4', 'STITCH',   'O(n) PTT\nper instance'),
            (S5, '5', 'RENDER',   'JSON\noutput'),
        ]

        n = len(stage_data)
        node_w = 70
        node_h = 78
        total_w = n * node_w + (n - 1) * 22
        sx = (W - total_w) / 2
        sy = H/2 - 30

        for i, (col, num, name, desc) in enumerate(stage_data):
            nx = sx + i * (node_w + 22)

            # Node background
            rbox(c, nx, sy, node_w, node_h, col, r=10)

            # Number circle
            c.setFillColor(colors.HexColor('#FFFFFF25'))
            c.circle(nx + node_w/2, sy + node_h - 22, 13, fill=1, stroke=0)
            txt(c, nx + node_w/2, sy + node_h - 26, num, 'Helvetica-Bold', 13, WHITE)

            # Name
            txt(c, nx + node_w/2, sy + 34, name, 'Helvetica-Bold', 8.5, WHITE)

            # Description lines
            for j, dline in enumerate(desc.split('\n')):
                txt(c, nx + node_w/2, sy + 18 - j*12, dline, 'Helvetica', 6.5,
                    colors.HexColor('#CBD5E1'))

            # Arrow to next
            if i < n - 1:
                ax = nx + node_w
                arrow_right(c, ax + 2, ax + 22, sy + node_h/2, col=colors.HexColor('#475569'),
                            lw=2, hs=7)

        # ── PDF → pipeline → JSON strip ────────────────────────────────────
        strip_y = sy - 50
        rbox(c, sx, strip_y, 60, 28, colors.HexColor('#1E3A5F'), r=6)
        txt(c, sx + 30, strip_y + 9, 'PDF INPUT', 'Helvetica-Bold', 7.5, LGRAY)

        arrow_right(c, sx + 62, sx + 90, strip_y + 14, col=colors.HexColor('#334155'), lw=1.5, hs=6)
        rbox(c, sx + 92, strip_y, total_w - 152, 28, colors.HexColor('#1A2744'), r=6)
        txt(c, sx + 92 + (total_w - 152)/2, strip_y + 9, '5-stage pipeline', 'Helvetica', 7.5, MGRAY)
        arrow_right(c, sx + total_w - 58, sx + total_w - 30, strip_y + 14,
                    col=colors.HexColor('#334155'), lw=1.5, hs=6)
        rbox(c, sx + total_w - 28, strip_y, 60, 28, colors.HexColor('#14532D'), r=6)
        txt(c, sx + total_w + 2, strip_y + 9, 'JSON OUT', 'Helvetica-Bold', 7.5, LGRAY)

        # ── Key stats row ───────────────────────────────────────────────────
        stats = [('5', 'Stages'), ('20+', 'Doc Types'), ('91.9%', 'Accuracy'),
                 ('$0.005', 'Per Package'), ('~3.5 min', 'Runtime')]
        sw = (W - 40) / len(stats)
        for i, (val, lbl) in enumerate(stats):
            sx2 = 20 + i * sw
            rbox(c, sx2 + 2, 18, sw - 4, 44, colors.HexColor('#1E293B'), r=8,
                 stroke=colors.HexColor('#334155'), sw=0.8)
            txt(c, sx2 + sw/2, 45, val, 'Helvetica-Bold', 16, WHITE)
            txt(c, sx2 + sw/2, 28, lbl, 'Helvetica', 7, MGRAY)


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 2 — FULL PIPELINE OVERVIEW FLOW
# ══════════════════════════════════════════════════════════════════════════════

class PipelineOverviewDiagram(DiagramFlowable):
    def __init__(self):
        super().__init__(DW, 500)

    def draw(self):
        c = self.canv
        W, H = self.width, self.height

        rbox(c, 0, 0, W, H, CARD, r=14)

        # Title
        txt(c, W/2, H - 24, 'FULL PIPELINE FLOW', 'Helvetica-Bold', 12, LGRAY)

        # Layout: main column on left (60%), detail column on right (38%)
        main_x  = 18
        main_w  = W * 0.57
        cx      = main_x + main_w / 2
        detail_x = main_x + main_w + 14
        detail_w = W - detail_x - 14

        stages = [
            # (color, stage#, name, desc, output_label, detail_lines)
            (S1, 1, 'EXTRACTION', 'pdfplumber + GPT-4o-mini VLM',
             'pages[]  tables[]',
             ['Pass 1: pdfplumber (digital pages)', 'Pass 2: AsyncVLM, 25 concurrent workers',
              '107 scanned + 65 digital = 172 pages', 'Speed: 0.8 pages/sec end-to-end']),
            (S2, 2, 'CLASSIFICATION', '3-level cascade  (fingerprint → keyword → LLM)',
             'classifications[]',
             ['Level 1: Header fingerprint — FREE', 'Level 2: Keyword heuristics — FREE',
              'Level 3: Carry-forward — FREE', 'Level 4: GPT-4o-mini escalation — 19%']),
            (S3, 3, 'SEGMENTATION', 'PSS boundary detection algorithm',
             'DocInstance[]',
             ['Walk page stream, detect type changes', 'Extract distinguishing attrs (CHASE, etc)',
              '172 pages → 39 document instances', 'O(n) single pass, <1 second']),
            (S4, 4, 'STITCHING', 'O(n) PTT — fragment merge per instance',
             'table threads[]',
             ['183 fragments → 63 logical tables', 'Score: header overlap + column match',
              'Auto-merge P>0.9 | Auto-reject P<0.3', 'LLM arbiter on uncertain edges (0%)']),
            (S5, 5, 'RENDER', 'Assemble final structured JSON output',
             'pipeline_output.json',
             ['documents[] — instance list', 'pages[] — per-page metadata',
              'tables[] — stitched threads', 'Size: ~12 MB for 172-page package']),
        ]

        box_h = 50
        gap   = 32
        top_y = H - 58

        # PDF input node
        in_w, in_h = 120, 26
        rbox(c, cx - in_w/2, top_y, in_w, in_h, colors.HexColor('#1E3A5F'), r=6,
             stroke=colors.HexColor('#3B82F6'), sw=1)
        txt(c, cx, top_y + 9, 'PDF INPUT', 'Helvetica-Bold', 9, LGRAY)
        arrow_down(c, cx, top_y, top_y - 10, col=colors.HexColor('#3B5280'), lw=2, hs=7)

        for i, (col, num, name, desc, out_lbl, details) in enumerate(stages):
            y_top_box = top_y - 36 - i * (box_h + gap)
            y_bot_box = y_top_box - box_h

            # Main stage box
            rbox(c, main_x, y_bot_box, main_w, box_h, col, r=9)

            # Stage number circle
            c.setFillColor(colors.HexColor('#FFFFFF20'))
            c.circle(main_x + 26, y_bot_box + box_h/2, 16, fill=1, stroke=0)
            txt(c, main_x + 26, y_bot_box + box_h/2 - 5, str(num), 'Helvetica-Bold', 14, WHITE)

            # Labels
            stage_label_col = {S1:'#BFDBFE', S2:'#DDD6FE', S3:'#A7F3D0',
                               S4:'#FDE68A', S5:'#FECDD3'}[col]
            txt(c, main_x + 55, y_bot_box + box_h - 16, f'STAGE {num}',
                'Helvetica', 7, colors.HexColor(stage_label_col))
            txt(c, main_x + 55, y_bot_box + box_h - 29, name, 'Helvetica-Bold', 11, WHITE)
            txt(c, main_x + 55, y_bot_box + 13, desc, 'Helvetica', 7.5, LGRAY)

            # Output label badge (right side)
            badge(c, main_x + main_w - 85, y_bot_box + box_h/2 - 9, 78, 18,
                  colors.HexColor('#FFFFFF15'), out_lbl,
                  colors.HexColor('#94A3B8'), 6.5)

            # Detail panel on right
            rbox(c, detail_x, y_bot_box, detail_w, box_h, colors.HexColor('#1E293B'), r=8,
                 stroke=col, sw=0.8)
            for j, dline in enumerate(details):
                dot_y = y_bot_box + box_h - 16 - j * 11
                c.setFillColor(col)
                c.circle(detail_x + 8, dot_y + 2, 2.5, fill=1, stroke=0)
                txt(c, detail_x + 16, dot_y, dline, 'Helvetica', 6.8,
                    colors.HexColor('#94A3B8'), anchor='l')

            # Arrow to next
            if i < len(stages) - 1:
                arrow_down(c, cx, y_bot_box, y_bot_box - gap + 8,
                           col=colors.HexColor('#475569'), lw=2.5, hs=9)

        # JSON output node at bottom
        last_y_bot = top_y - 36 - (len(stages)-1) * (box_h + gap) - box_h
        out_y = last_y_bot - gap + 2
        rbox(c, cx - 65, out_y, 130, 26, colors.HexColor('#14532D'), r=6,
             stroke=GREEN, sw=1)
        txt(c, cx, out_y + 9, 'pipeline_output.json', 'Helvetica-Bold', 9, GREEN)
        arrow_down(c, cx, last_y_bot, out_y + 26, col=GREEN, lw=2, hs=7)


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 3 — STAGE 1: EXTRACTION DETAIL FLOW
# ══════════════════════════════════════════════════════════════════════════════

class ExtractionDiagram(DiagramFlowable):
    def __init__(self):
        super().__init__(DW, 480)

    def draw(self):
        c = self.canv
        W, H = self.width, self.height
        rbox(c, 0, 0, W, H, CARD, r=14)

        # Title banner
        rbox(c, 0, H - 38, W, 38, S1, r=0)
        rbox(c, 0, H - 38, W, 38, S1, r=14)
        rbox(c, 0, H - 38, W, 19, S1, r=0)
        txt(c, W/2, H - 24, 'STAGE 1 — EXTRACTION', 'Helvetica-Bold', 13, WHITE)

        cx = W / 2
        bw = 170   # box width
        bh = 34    # box height

        # ── PDF Input ──────────────────────────────────────────────────────
        pdf_y = H - 80
        rbox(c, cx - bw/2, pdf_y, bw, bh, colors.HexColor('#1E3A5F'), r=7,
             stroke=S1, sw=1.2)
        txt(c, cx, pdf_y + bh/2 + 4, 'PDF Document', 'Helvetica-Bold', 10, WHITE)
        txt(c, cx, pdf_y + bh/2 - 9, 'n pages (digital + scanned)', 'Helvetica', 7.5, LGRAY)
        arrow_down(c, cx, pdf_y, pdf_y - 14, col=S1, lw=2, hs=7)

        # ── Pass 1: pdfplumber ─────────────────────────────────────────────
        p1_y = pdf_y - 14 - bh
        rbox(c, cx - bw/2, p1_y, bw, bh, S1, r=7)
        txt(c, cx, p1_y + bh/2 + 4, 'Pass 1: pdfplumber', 'Helvetica-Bold', 10, WHITE)
        txt(c, cx, p1_y + bh/2 - 9, 'Extract text layer from every page', 'Helvetica', 7.5,
            colors.HexColor('#BFDBFE'))
        arrow_down(c, cx, p1_y, p1_y - 14, col=S1, lw=2, hs=7)

        # ── Decision: Has text layer? ──────────────────────────────────────
        dec_cy = p1_y - 14 - 28
        diamond(c, cx, dec_cy, 180, 52, colors.HexColor('#1D4ED8'),
                'Has text layer?', '(> threshold chars)')

        # YES branch — left
        lx = cx - 130   # left branch center x
        arrow_left(c, cx - 90, lx + bw/2, dec_cy, col=GREEN, lw=2, hs=7)
        txt(c, cx - 90, dec_cy + 5, 'YES', 'Helvetica-Bold', 8, GREEN)

        # NO branch — right
        rx = cx + 130   # right branch center x
        arrow_right(c, cx + 90, rx - bw/2, dec_cy, col=RED, lw=2, hs=7)
        txt(c, cx + 90, dec_cy + 5, 'NO', 'Helvetica-Bold', 8, RED)

        # ── LEFT: Digital Page ─────────────────────────────────────────────
        dig_y = dec_cy - 28 - bh
        rbox(c, lx - bw/2, dig_y, bw, bh, colors.HexColor('#1E3A5F'), r=7,
             stroke=GREEN, sw=1.2)
        txt(c, lx, dig_y + bh/2 + 4, 'Digital Page', 'Helvetica-Bold', 10, GREEN)
        txt(c, lx, dig_y + bh/2 - 9, '65 pages in pkg_000003', 'Helvetica', 7.5, LGRAY)
        arrow_down(c, lx, dec_cy - 28, dig_y + bh, col=GREEN, lw=2, hs=7)

        # ── LEFT: Text extraction ──────────────────────────────────────────
        te_y = dig_y - 14 - bh
        rbox(c, lx - bw/2, te_y, bw, bh, colors.HexColor('#14532D'), r=7)
        txt(c, lx, te_y + bh/2 + 4, 'Extract Text', 'Helvetica-Bold', 10, WHITE)
        txt(c, lx, te_y + bh/2 - 9, 'pdfplumber table finder', 'Helvetica', 7.5, LGRAY)
        arrow_down(c, lx, dig_y, te_y + bh, col=GREEN, lw=2, hs=7)

        # ── RIGHT: Scanned Page ────────────────────────────────────────────
        sc_y = dec_cy - 28 - bh
        rbox(c, rx - bw/2, sc_y, bw, bh, colors.HexColor('#4C1D95'), r=7,
             stroke=RED, sw=1.2)
        txt(c, rx, sc_y + bh/2 + 4, 'Scanned Page', 'Helvetica-Bold', 10,
            colors.HexColor('#FCA5A5'))
        txt(c, rx, sc_y + bh/2 - 9, '107 pages in pkg_000003', 'Helvetica', 7.5, LGRAY)
        arrow_down(c, rx, dec_cy - 28, sc_y + bh, col=RED, lw=2, hs=7)

        # ── RIGHT: Render image ────────────────────────────────────────────
        ri_y = sc_y - 14 - bh
        rbox(c, rx - bw/2, ri_y, bw, bh, colors.HexColor('#3B0764'), r=7)
        txt(c, rx, ri_y + bh/2 + 4, 'Render to Image', 'Helvetica-Bold', 10, WHITE)
        txt(c, rx, ri_y + bh/2 - 9, 'pdf2image @ 150 DPI', 'Helvetica', 7.5, LGRAY)
        arrow_down(c, rx, sc_y, ri_y + bh, col=RED, lw=2, hs=7)

        # ── RIGHT: Decision has tables? ────────────────────────────────────
        dec2_cy = ri_y - 14 - 26
        diamond(c, rx, dec2_cy, 170, 48, colors.HexColor('#6D28D9'), 'Has tables?')

        arrow_down(c, rx, ri_y, dec2_cy + 24, col=RED, lw=2, hs=7)

        # Has tables YES → VLM
        vlm_x = rx + 80
        vlm_y = dec2_cy - 26 - bh
        arrow_right(c, rx + 85, vlm_x + bw/2, dec2_cy, col=colors.HexColor('#A78BFA'), lw=2, hs=7)
        txt(c, rx + 87, dec2_cy + 6, 'YES', 'Helvetica-Bold', 8, colors.HexColor('#A78BFA'))

        # Has tables NO → Tesseract (same column, but shift left a bit)
        tes_x = rx - 80
        arrow_left(c, rx - 85, tes_x + bw/2 - 10, dec2_cy, col=MGRAY, lw=2, hs=7)
        txt(c, rx - 87, dec2_cy + 6, 'NO', 'Helvetica-Bold', 8, MGRAY, anchor='r')

        # VLM box
        vlm_bw = 155
        vlm_bx = W - vlm_bw - 8
        rbox(c, vlm_bx, vlm_y, vlm_bw, bh + 10, colors.HexColor('#4C1D95'), r=7,
             stroke=colors.HexColor('#7C3AED'), sw=1)
        txt(c, vlm_bx + vlm_bw/2, vlm_y + (bh+10)/2 + 6, 'GPT-4o-mini VLM', 'Helvetica-Bold', 9, WHITE)
        txt(c, vlm_bx + vlm_bw/2, vlm_y + (bh+10)/2 - 5, 'Vision API — 25 concurrent', 'Helvetica', 7, LGRAY)
        txt(c, vlm_bx + vlm_bw/2, vlm_y + (bh+10)/2 - 17, 'Returns JSON tables/rows', 'Helvetica', 7, LGRAY)
        arrow_down(c, rx + 80, dec2_cy - 26, vlm_y + bh + 10, col=colors.HexColor('#7C3AED'), lw=2, hs=7)

        # Tesseract box
        tes_bw = 130
        tes_bx = 8
        rbox(c, tes_bx, vlm_y + 5, tes_bw, bh, colors.HexColor('#1C3A2E'), r=7,
             stroke=MGRAY, sw=0.8)
        txt(c, tes_bx + tes_bw/2, vlm_y + 5 + bh/2 + 4, 'Tesseract OCR', 'Helvetica-Bold', 9, WHITE)
        txt(c, tes_bx + tes_bw/2, vlm_y + 5 + bh/2 - 8, 'Free, local OCR', 'Helvetica', 7, LGRAY)
        arrow_down(c, rx - 80, dec2_cy - 26, vlm_y + 5 + bh, col=MGRAY, lw=2, hs=7)

        # ── Merge back: both paths → output ───────────────────────────────
        out_y = vlm_y - 18
        # Left digital path line down
        line_seg(c, lx, te_y, lx, out_y + bh, col=colors.HexColor('#334155'), lw=1.5)

        # Merge horizontal line
        line_seg(c, lx, out_y + 17, W - 8, out_y + 17, col=colors.HexColor('#334155'), lw=1.5)

        # Output box centered
        out_bw = 200
        rbox(c, cx - out_bw/2, out_y - bh, out_bw, bh, colors.HexColor('#1E293B'), r=7,
             stroke=S1, sw=1.5)
        txt(c, cx, out_y - bh/2 + 4, 'pages[]  +  tables[]', 'Helvetica-Bold', 10, S1)
        txt(c, cx, out_y - bh/2 - 9, 'Structured extraction result', 'Helvetica', 7.5, LGRAY)
        arrow_down(c, cx, out_y + 17, out_y - 1, col=S1, lw=2, hs=7)


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 4 — STAGE 2: CLASSIFICATION CASCADE
# ══════════════════════════════════════════════════════════════════════════════

class ClassificationDiagram(DiagramFlowable):
    def __init__(self):
        super().__init__(DW, 500)

    def draw(self):
        c = self.canv
        W, H = self.width, self.height
        rbox(c, 0, 0, W, H, CARD, r=14)

        # Title banner
        rbox(c, 0, H - 38, W, 38, S2, r=14)
        rbox(c, 0, H - 38, W, 19, S2, r=0)
        txt(c, W/2, H - 24, 'STAGE 2 — CLASSIFICATION CASCADE', 'Helvetica-Bold', 13, WHITE)

        # Left column: decision tree
        # Right column: stats/labels
        lw = W * 0.62   # left column width
        lcx = lw / 2    # left column center x

        levels = [
            (colors.HexColor('#1E40AF'), colors.HexColor('#3B82F6'),
             'LEVEL 1', 'Header Fingerprinting', 'Table headers match known signatures',
             'FREE', '~30% pages', GREEN),
            (colors.HexColor('#4C1D95'), colors.HexColor('#7C3AED'),
             'LEVEL 2', 'Keyword Heuristics', 'High-signal keywords per doc type',
             'FREE', '~35% pages', GREEN),
            (colors.HexColor('#064E3B'), colors.HexColor('#059669'),
             'LEVEL 3', 'Carry-Forward', 'Similar to classified predecessor page',
             'FREE', '~17% pages', GREEN),
            (colors.HexColor('#7C2D12'), colors.HexColor('#EA580C'),
             'LEVEL 4', 'LLM Escalation', 'GPT-4o-mini with all 23 doc types listed',
             'PAID', '~18% pages', RED),
        ]

        bw, bh = lw - 36, 42
        gutter = 38   # space between levels (for arrows + MATCH diamonds)
        start_y = H - 80

        # Input
        rbox(c, 18, start_y, bw, 30, colors.HexColor('#1E3A5F'), r=6,
             stroke=S2, sw=1)
        txt(c, 18 + bw/2, start_y + 11, 'Page text + table headers (all 172 pages)', 'Helvetica-Bold', 9, LGRAY)
        arrow_down(c, lcx + 18, start_y, start_y - 12, col=S2, lw=2, hs=7)

        for i, (dark_col, bright_col, lvl_lbl, name, desc, cost, pct, cost_col) in enumerate(levels):
            by = start_y - 12 - bh - i * (bh + gutter)
            bx = 18

            # Level box
            rbox(c, bx, by, bw, bh, dark_col, r=8, stroke=bright_col, sw=1.2)

            # Level tag
            badge(c, bx + 8, by + bh - 18, 52, 13, bright_col, lvl_lbl, WHITE, 6.5)

            # Cost badge
            cost_bg = colors.HexColor('#14532D') if cost == 'FREE' else colors.HexColor('#7C1D1D')
            badge(c, bx + bw - 50, by + bh - 18, 44, 13, cost_bg, cost,
                  GREEN if cost == 'FREE' else RED, 6.5)

            txt(c, bx + bw/2, by + bh/2 + 3, name, 'Helvetica-Bold', 10.5, WHITE)
            txt(c, bx + bw/2, by + bh/2 - 10, desc, 'Helvetica', 7.5, LGRAY)

            # Right stats column
            rx = lw + 10
            rbox(c, rx, by, W - rx - 8, bh, colors.HexColor('#1E293B'), r=8,
                 stroke=bright_col, sw=0.8)
            txt(c, rx + (W - rx - 8)/2, by + bh/2 + 6, pct,
                'Helvetica-Bold', 14, bright_col)
            txt(c, rx + (W - rx - 8)/2, by + bh/2 - 8, 'classified here',
                'Helvetica', 7, MGRAY)

            # If not last level, draw arrow + MATCH decision
            if i < len(levels) - 1:
                mid_y = by - gutter/2

                # Down arrow from box bottom
                arrow_down(c, lcx + 18, by, mid_y + 14, col=DGRAY, lw=2, hs=7)

                # MATCH? diamond
                diamond(c, lcx + 18, mid_y, 160, 34, colors.HexColor('#1E293B'), 'MATCH?')
                # border
                c.setStrokeColor(bright_col)
                c.setLineWidth(0.8)
                p = c.beginPath()
                p.moveTo(lcx + 18,       mid_y + 17)
                p.lineTo(lcx + 18 + 80,  mid_y)
                p.lineTo(lcx + 18,       mid_y - 17)
                p.lineTo(lcx + 18 - 80,  mid_y)
                p.close()
                c.drawPath(p, fill=0, stroke=1)

                # YES → right exit
                arrow_right(c, lcx + 18 + 80, W - 8, mid_y, col=GREEN, lw=2, hs=7)
                txt(c, lcx + 18 + 84, mid_y + 5, 'YES', 'Helvetica-Bold', 8, GREEN)

                # Classify result box
                rbox(c, W - 110, mid_y - 14, 100, 28, colors.HexColor('#14532D'), r=6)
                txt(c, W - 60, mid_y - 14 + 10, 'CLASSIFY', 'Helvetica-Bold', 9, GREEN)
                txt(c, W - 60, mid_y - 14 - 2, 'doc_type assigned', 'Helvetica', 6.5, LGRAY)

                # NO → continue down
                txt(c, lcx + 18 - 40, mid_y - 8, 'NO', 'Helvetica-Bold', 8, RED)
                arrow_down(c, lcx + 18, mid_y - 17, by - gutter + bh + 8,
                           col=colors.HexColor('#475569'), lw=2, hs=7)

        # Final classify arrow from last level
        last_by = start_y - 12 - bh - (len(levels)-1) * (bh + gutter)
        arrow_down(c, lcx + 18, last_by, last_by - 16, col=RED, lw=2, hs=7)
        rbox(c, 18, last_by - 40, bw, 24, colors.HexColor('#7C1D1D'), r=6,
             stroke=RED, sw=1)
        txt(c, 18 + bw/2, last_by - 40 + 9, 'doc_type  assigned  (LLM result)',
            'Helvetica-Bold', 9, colors.HexColor('#FCA5A5'))


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 5 — STAGE 3: SEGMENTATION  +  STAGE 4: STITCHING
# ══════════════════════════════════════════════════════════════════════════════

class SegmentStitchDiagram(DiagramFlowable):
    def __init__(self):
        super().__init__(DW, 480)

    def draw(self):
        c = self.canv
        W, H = self.width, self.height
        rbox(c, 0, 0, W, H, CARD, r=14)

        half = (W - 6) / 2
        # Left: Segmentation (S3), Right: Stitching (S4)

        # ── LEFT PANEL — Segmentation ─────────────────────────────────────
        rbox(c, 0, 0, half, H, colors.HexColor('#0F1C2E'), r=14)

        # Stage banner
        rbox(c, 0, H - 38, half, 38, S3, r=14)
        rbox(c, 0, H - 38, half, 19, S3, r=0)
        txt(c, half/2, H - 24, 'STAGE 3 — SEGMENTATION', 'Helvetica-Bold', 10, WHITE)

        # Page stream visualization
        stream_top = H - 58
        page_types = [
            (S1, 'form_1008'), (S3, 'filler'), (S2, 'email'),
            (colors.HexColor('#4F46E5'), 'urla_1003'), (colors.HexColor('#4F46E5'), 'urla_1003'),
            (colors.HexColor('#4F46E5'), 'urla_1003'), (colors.HexColor('#D97706'), 'loan_est'),
            (colors.HexColor('#3B82F6'), 'bank_stmt'), (colors.HexColor('#3B82F6'), 'bank_stmt'),
            (colors.HexColor('#3B82F6'), 'bank_stmt'), (colors.HexColor('#3B82F6'), 'bank_stmt'),
            (S2, 'paystub'), (S3, 'filler'), (S5, 'credit'),
        ]
        n = len(page_types)
        pw = (half - 24) / n
        txt(c, half/2, stream_top + 8, 'Input: classified page stream', 'Helvetica', 7.5, MGRAY)

        for i, (col, label_t) in enumerate(page_types):
            px = 12 + i * pw
            rbox(c, px, stream_top - 32, pw - 2, 32, col, r=3)
            c.setFillColor(WHITE)
            c.setFont('Helvetica', 5)
            c.drawCentredString(px + (pw-2)/2, stream_top - 14, str(i))

        arrow_down(c, half/2, stream_top - 32, stream_top - 52, col=S3, lw=2, hs=7)

        # PSS algorithm box
        algo_y = stream_top - 52 - 38
        rbox(c, 12, algo_y, half - 24, 38, colors.HexColor('#065F46'), r=7,
             stroke=S3, sw=1)
        txt(c, half/2, algo_y + 24, 'PSS Algorithm', 'Helvetica-Bold', 10, WHITE)
        txt(c, half/2, algo_y + 11, 'Walk stream, detect type transitions', 'Helvetica', 7, LGRAY)
        txt(c, half/2, algo_y + 1, 'Extract distinguishing attributes', 'Helvetica', 7, LGRAY)

        arrow_down(c, half/2, algo_y, algo_y - 16, col=S3, lw=2, hs=7)

        # Output: grouped document instances
        grp_y = algo_y - 16 - 30
        txt(c, half/2, grp_y + 16, 'DocInstance groups', 'Helvetica-Bold', 8, S3)

        groups = [
            (colors.HexColor('#4F46E5'), 'urla_1003  p6–p10', 3),
            (colors.HexColor('#3B82F6'), 'bank_stmt  p18–p38', 5),
            (S2,                         'paystub  p15', 1),
            (colors.HexColor('#D97706'), 'loan_est  p12', 1),
        ]
        gw_total = half - 24
        gi = 0
        gy = grp_y - 6

        for gi, (col, glabel, width_units) in enumerate(groups):
            gw = width_units * 28
            gx = 12 + gi * (28 + 4)
            if gi == 0:
                rbox(c, 12, gy - 26, gw, 24, col, r=5)
                txt(c, 12 + gw/2, gy - 26 + 8, glabel, 'Helvetica', 6, WHITE)
            # simplified: just show 4 stacked group boxes
        # Show 4 instance boxes
        inst_items = [
            (colors.HexColor('#3B82F6'), 'bank_stmt #1  [CHASE]  p18–p38  21 pages', 1.0),
            (colors.HexColor('#4F46E5'), 'urla_1003 #1  p6–p10  5 pages', 0.7),
            (colors.HexColor('#059669'), 'paystub #1  p15  1 page', 0.5),
            (colors.HexColor('#D97706'), 'loan_est #1  p12  1 page', 0.5),
        ]
        for j, (col, lbl, _) in enumerate(inst_items):
            iy = gy - 14 - j * 32
            iw = half - 24
            rbox(c, 12, iy, iw, 26, col, r=5)
            txt(c, 12 + iw/2, iy + 9, lbl, 'Helvetica', 7, WHITE)

        # Output label
        out_y2 = gy - 14 - len(inst_items) * 32 - 10
        rbox(c, 12, out_y2, half - 24, 22, colors.HexColor('#14532D'), r=5, stroke=S3, sw=0.8)
        txt(c, half/2, out_y2 + 8, '39 DocInstances  (172 pages → 39 documents)',
            'Helvetica-Bold', 7.5, GREEN)

        # ── RIGHT PANEL — Stitching ───────────────────────────────────────
        rx_off = half + 6
        rbox(c, rx_off, 0, half, H, colors.HexColor('#1A1200'), r=14)

        # Stage banner
        rbox(c, rx_off, H - 38, half, 38, S4, r=14)
        rbox(c, rx_off, H - 38, half, 19, S4, r=0)
        txt(c, rx_off + half/2, H - 24, 'STAGE 4 — STITCHING', 'Helvetica-Bold', 10, WHITE)

        # Fragments visualization
        frag_top = H - 58
        frags = [
            ('F1 p18', ['Date', 'Desc', 'Amt'], 8),
            ('F2 p19', ['Date', 'Desc', 'Amt'], 7),
            ('F3 p20', ['Date', 'Desc', 'Amt'], 9),
            ('F4 p21', ['Trans#', 'Amount'], 5),
        ]
        txt(c, rx_off + half/2, frag_top + 8, 'Input: 183 table fragments', 'Helvetica', 7.5, MGRAY)
        fw = (half - 24) / len(frags)
        for i, (fname, heads, rows) in enumerate(frags):
            fx = rx_off + 12 + i * fw
            rbox(c, fx, frag_top - 36, fw - 3, 34, colors.HexColor('#292524'), r=4,
                 stroke=S4, sw=0.6)
            txt(c, fx + (fw-3)/2, frag_top - 14, fname, 'Helvetica-Bold', 6.5, S4)
            txt(c, fx + (fw-3)/2, frag_top - 25, '|'.join(heads[:2]), 'Helvetica', 5.5, MGRAY)
            txt(c, fx + (fw-3)/2, frag_top - 34, f'{rows} rows', 'Helvetica', 5.5, MGRAY)

        arrow_down(c, rx_off + half/2, frag_top - 36, frag_top - 54, col=S4, lw=2, hs=7)

        # PTT algorithm
        ptt_y = frag_top - 54 - 58
        rbox(c, rx_off + 12, ptt_y, half - 24, 58, colors.HexColor('#451A03'), r=7,
             stroke=S4, sw=1)
        txt(c, rx_off + half/2, ptt_y + 42, 'PTT Algorithm  (O(n) pass)', 'Helvetica-Bold', 10, WHITE)

        # Score criteria
        criteria = [
            ('Header overlap', 'Same column headers?'),
            ('Column count', 'Same number of columns?'),
            ('Page adjacency', 'Consecutive pages?'),
            ('Doc-type match', 'Same DocInstance?'),
        ]
        for j, (crit, qdesc) in enumerate(criteria):
            cy2 = ptt_y + 30 - j * 11
            c.setFillColor(S4)
            c.circle(rx_off + 20, cy2 + 2, 2, fill=1, stroke=0)
            txt(c, rx_off + 26, cy2, f'{crit}: {qdesc}', 'Helvetica', 6, LGRAY, anchor='l')

        arrow_down(c, rx_off + half/2, ptt_y, ptt_y - 16, col=S4, lw=2, hs=7)

        # Decision: score?
        sc_dec_y = ptt_y - 16 - 26
        diamond(c, rx_off + half/2, sc_dec_y, 160, 46, colors.HexColor('#292524'),
                'Score?', 'similarity 0–1')
        c.setStrokeColor(S4)
        c.setLineWidth(0.8)
        p = c.beginPath()
        p.moveTo(rx_off + half/2, sc_dec_y + 23)
        p.lineTo(rx_off + half/2 + 80, sc_dec_y)
        p.lineTo(rx_off + half/2, sc_dec_y - 23)
        p.lineTo(rx_off + half/2 - 80, sc_dec_y)
        p.close()
        c.drawPath(p, fill=0, stroke=1)

        # P > 0.9 → MERGE
        bm_y = sc_dec_y - 28
        arrow_down(c, rx_off + half/2 - 60, sc_dec_y - 23, bm_y - 22, col=GREEN, lw=2, hs=7)
        txt(c, rx_off + half/2 - 62, sc_dec_y - 30, 'P > 0.9', 'Helvetica-Bold', 7, GREEN, 'r')
        rbox(c, rx_off + 12, bm_y - 46, 78, 24, colors.HexColor('#14532D'), r=5)
        txt(c, rx_off + 12 + 39, bm_y - 46 + 9, 'AUTO-MERGE', 'Helvetica-Bold', 8.5, GREEN)
        txt(c, rx_off + 12 + 39, bm_y - 46 - 2, '78.9% of pairs', 'Helvetica', 6, LGRAY)

        # P < 0.3 → REJECT
        arrow_down(c, rx_off + half/2 + 60, sc_dec_y - 23, bm_y - 22, col=RED, lw=2, hs=7)
        txt(c, rx_off + half/2 + 62, sc_dec_y - 30, 'P < 0.3', 'Helvetica-Bold', 7, RED, 'l')
        rbox(c, rx_off + half - 90, bm_y - 46, 78, 24, colors.HexColor('#7C1D1D'), r=5)
        txt(c, rx_off + half - 90 + 39, bm_y - 46 + 9, 'AUTO-REJECT', 'Helvetica-Bold', 8.5, RED)
        txt(c, rx_off + half - 90 + 39, bm_y - 46 - 2, '21.1% of pairs', 'Helvetica', 6, LGRAY)

        # 0.3–0.9 → LLM
        mid_llm_y = sc_dec_y - 60
        rbox(c, rx_off + half/2 - 42, mid_llm_y - 26, 84, 22, colors.HexColor('#1C1917'), r=5,
             stroke=MGRAY, sw=0.8)
        txt(c, rx_off + half/2, mid_llm_y - 26 + 9, 'LLM arbiter  (rare: 0%)',
            'Helvetica', 7, MGRAY)
        txt(c, rx_off + half/2 - 2, sc_dec_y + 5, '0.3–0.9', 'Helvetica-Bold', 7, MGRAY)

        # Output
        out_stitch_y = bm_y - 78
        rbox(c, rx_off + 12, out_stitch_y, half - 24, 22, colors.HexColor('#451A03'), r=5,
             stroke=S4, sw=0.8)
        txt(c, rx_off + half/2, out_stitch_y + 8,
            '63 logical tables  from  183 fragments', 'Helvetica-Bold', 7.5, S4)


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 6 — PERFORMANCE + OUTPUT SCHEMA
# ══════════════════════════════════════════════════════════════════════════════

class PerformanceDiagram(DiagramFlowable):
    def __init__(self):
        super().__init__(DW, 480)

    def draw(self):
        c = self.canv
        W, H = self.width, self.height
        rbox(c, 0, 0, W, H, CARD, r=14)
        txt(c, W/2, H - 24, 'PERFORMANCE  &  OUTPUT SCHEMA', 'Helvetica-Bold', 12, LGRAY)

        half = (W - 6) / 2

        # ── LEFT: Accuracy bar chart ──────────────────────────────────────
        txt(c, half/2, H - 46, 'Classification Accuracy by Doc Type', 'Helvetica-Bold', 9, LGRAY)
        txt(c, half/2, H - 58, 'pkg_000003 · 172 pages · 91.9% overall', 'Helvetica', 7, MGRAY)

        acc_data = [
            ('bank_stmt', 1.00, 120, S1),
            ('urla_1003', 1.00, 5,  S2),
            ('paystub',   1.00, 5,  S3),
            ('closing_d', 1.00, 2,  S4),
            ('purchase',  1.00, 2,  S5),
            ('filler',    0.71, 17, MGRAY),
            ('loan_est',  0.67, 3,  MGRAY),
            ('credit_r',  0.50, 4,  colors.HexColor('#F59E0B')),
            ('letter_ex', 0.50, 2,  colors.HexColor('#F59E0B')),
            ('brokerage', 0.00, 3,  RED),
            ('check_img', 0.00, 1,  RED),
            ('du_finding',0.00, 1,  RED),
        ]

        bar_area_h = 270
        bar_area_y = H - 80 - bar_area_h
        bar_max_w  = half - 100
        row_h = bar_area_h / len(acc_data)

        for i, (name, acc, total, col) in enumerate(acc_data):
            by = bar_area_y + bar_area_h - (i + 1) * row_h + 3
            bh2 = row_h - 5

            # Label
            txt(c, 10, by + bh2/2 - 3, name, 'Helvetica', 6.5, LGRAY, anchor='l')

            # Background bar
            rbox(c, 72, by, bar_max_w, bh2, colors.HexColor('#1E293B'), r=3)

            # Filled bar
            filled_w = bar_max_w * acc
            if filled_w > 0:
                rbox(c, 72, by, filled_w, bh2, col, r=3)

            # Pct text
            acc_txt = f'{acc*100:.0f}%'
            txt_col = WHITE if acc >= 0.6 else (YELLOW if acc > 0 else RED)
            txt(c, 72 + bar_max_w + 4, by + bh2/2 - 3, acc_txt, 'Helvetica-Bold', 6.5, txt_col, anchor='l')
            txt(c, 72 + bar_max_w + 28, by + bh2/2 - 3, f'n={total}', 'Helvetica', 6, MGRAY, anchor='l')

        # Overall accuracy big label
        txt(c, half/2, bar_area_y - 14, '91.9% page-level accuracy  (158 / 172)',
            'Helvetica-Bold', 8.5, GREEN)

        # ── RIGHT: Output schema tree ─────────────────────────────────────
        rx = half + 6
        rw = W - rx - 6

        txt(c, rx + rw/2, H - 46, 'Output JSON Schema', 'Helvetica-Bold', 9, LGRAY)
        txt(c, rx + rw/2, H - 58, 'pipeline_output.json', 'Helvetica', 7, MGRAY)

        schema_nodes = [
            (0, 'root', '{  }', colors.HexColor('#1E3A5F'), S1),
            (1, 'schema_version', '"1.0.0"', colors.HexColor('#1E293B'), MGRAY),
            (1, 'package_id', '"pkg_000003"', colors.HexColor('#1E293B'), MGRAY),
            (1, 'total_pages', '172', colors.HexColor('#1E293B'), MGRAY),
            (1, 'documents', '[…]', colors.HexColor('#1C1744'), S2),
            (2, 'doc_instance_id', '"bank_stmt#1"', colors.HexColor('#1E293B'), MGRAY),
            (2, 'doc_type', '"bank_stmt_checking"', colors.HexColor('#1E293B'), MGRAY),
            (2, 'start_page / end_page', '18 / 38', colors.HexColor('#1E293B'), MGRAY),
            (2, 'distinguishing_attr', '"CHASE"', colors.HexColor('#1E293B'), MGRAY),
            (1, 'pages', '[…]', colors.HexColor('#0C2A1E'), S3),
            (2, 'doc_type / boundary', 'type + start|middle|end', colors.HexColor('#1E293B'), MGRAY),
            (2, 'table_ids', '["table_0040"]', colors.HexColor('#1E293B'), MGRAY),
            (1, 'tables', '[…]', colors.HexColor('#2C1A00'), S4),
            (2, 'headers', '["Date","Desc","Amt","Bal"]', colors.HexColor('#1E293B'), MGRAY),
            (2, 'rows', '[ … 847 rows … ]', colors.HexColor('#1E293B'), MGRAY),
        ]

        node_h = 19
        tree_top = H - 74
        indent_px = 14

        for i, (depth, key, val, bg, col) in enumerate(schema_nodes):
            ny = tree_top - i * (node_h + 2)
            nx = rx + 8 + depth * indent_px

            # Vertical connector line for children
            if depth > 0:
                line_seg(c, nx - 7, ny + node_h/2, nx - 2, ny + node_h/2, col=colors.HexColor('#334155'), lw=0.8)

            rbox(c, nx, ny, rw - 16 - depth * indent_px, node_h, bg, r=4)

            # Key
            key_x = nx + 6
            txt(c, key_x, ny + node_h/2 - 3, key, 'Helvetica-Bold', 6.5, col, anchor='l')

            # Value
            val_x = key_x + len(key) * 4.5 + 8
            txt(c, val_x, ny + node_h/2 - 3, val, 'Helvetica', 6, MGRAY, anchor='l')

        # Cost summary at bottom
        cost_y = 18
        cost_items = [
            ('Classification', '$0.0052', S2),
            ('Stitching LLM', '$0.0000', GREEN),
            ('Total', '$0.0052', GREEN),
        ]
        cw = rw / len(cost_items)
        txt(c, rx + rw/2, cost_y + 28, 'Cost Summary  (pkg_000003)', 'Helvetica-Bold', 7.5, LGRAY)
        for i, (lbl, val, col) in enumerate(cost_items):
            cx2 = rx + 8 + i * cw
            rbox(c, cx2, cost_y, cw - 4, 24, colors.HexColor('#1E293B'), r=5,
                 stroke=col, sw=0.6)
            txt(c, cx2 + (cw-4)/2, cost_y + 13, val, 'Helvetica-Bold', 10, col)
            txt(c, cx2 + (cw-4)/2, cost_y + 2, lbl, 'Helvetica', 6, MGRAY)


# ── Build document ─────────────────────────────────────────────────────────────

def build(path):
    doc = SimpleDocTemplate(
        path,
        pagesize=letter,
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=0.55 * inch, bottomMargin=0.55 * inch,
    )

    story = [
        CoverDiagram(),            PageBreak(),
        PipelineOverviewDiagram(), PageBreak(),
        ExtractionDiagram(),       PageBreak(),
        ClassificationDiagram(),   PageBreak(),
        SegmentStitchDiagram(),    PageBreak(),
        PerformanceDiagram(),
    ]

    doc.build(story)
    print(f'[done] → {path}')


if __name__ == '__main__':
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'InfrX_Pipeline_Flow.pdf')
    build(out)
