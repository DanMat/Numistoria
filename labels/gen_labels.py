#!/usr/bin/env python3
"""Generate a print-ready PDF of Numistoria box labels.

One label per coin-box: a museum-plate design (ivory + gold, Georgia serif) with
the hall number, its name, and a QR code that points at the short link
(numistoria.danmat.dev/w/NN). Two copies per world, laid out on US Letter with
faint corner crop marks for trimming (or as a proof for a label print service).

Run:  python labels/gen_labels.py   ->  labels/numistoria-world-labels.pdf
Data comes from public/collection.json, ordered by the narrative `order` field,
so the numbers match the /w/NN redirects frozen in worker/index.ts.
"""
import json
from pathlib import Path

import segno
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch, mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent.parent
SERIF = "/System/Library/Fonts/Supplemental/Georgia.ttf"
SERIF_B = "/System/Library/Fonts/Supplemental/Georgia Bold.ttf"
pdfmetrics.registerFont(TTFont("Georgia", SERIF))
pdfmetrics.registerFont(TTFont("Georgia-Bold", SERIF_B))

IVORY = HexColor(0xF4EEDD)
GOLD = HexColor(0xAD8A33)
GOLD_SOFT = HexColor(0xC9B06A)
INK = HexColor(0x362B1A)
FAINT = HexColor(0x9A8A64)

LW, LH = 3.0 * inch, 0.5 * inch          # label size
COPIES = 1                                # labels per world (one per hall)
QR_BASE = "https://numistoria.danmat.dev/w/"   # encoded in the QR (scheme = opens as a link on any phone)
SHOW_BASE = "numistoria.danmat.dev/w/"         # printed under the name (kept short + clean)


def worlds():
    d = json.loads((ROOT / "public" / "collection.json").read_text())
    out = []
    for i, w in enumerate(sorted(d["worlds"], key=lambda w: w.get("order", 0)), start=1):
        out.append((f"{i:02d}", w["name"]))
    return out


def fit_name(c, name, max_w, size=9.0):
    """Largest font <=9pt that fits on one line; else two greedy lines at 7.5pt."""
    while size >= 7.0 and c.stringWidth(name, "Georgia-Bold", size) > max_w:
        size -= 0.25
    if c.stringWidth(name, "Georgia-Bold", size) <= max_w:
        return [name], size
    size = 7.5
    words, line, lines = name.split(), "", []
    for wd in words:
        t = (line + " " + wd).strip()
        if c.stringWidth(t, "Georgia-Bold", size) <= max_w or not line:
            line = t
        else:
            lines.append(line)
            line = wd
    lines.append(line)
    return lines[:2], size


def draw_qr(c, matrix, x, y, box):
    n = len(matrix)
    m = box / n
    c.setFillColor(INK)
    for r, row in enumerate(matrix):
        for col, dark in enumerate(row):
            if dark:
                c.rect(x + col * m, y + box - (r + 1) * m, m, m, stroke=0, fill=1)


def crop_marks(c, x, y, w, h):
    c.setStrokeColor(FAINT)
    c.setLineWidth(0.3)
    t = 5
    for cx, cy in ((x, y), (x + w, y), (x, y + h), (x + w, y + h)):
        c.line(cx - t, cy, cx - 1, cy) if cx > x else c.line(cx + 1, cy, cx + t, cy)
        c.line(cx, cy - t, cx, cy - 1) if cy > y else c.line(cx, cy + 1, cx, cy + t)


def draw_label(c, x, y, code, name, mx=5, my=5, border_inset=0, fill_rect=False):
    """Draw one label in the LWxLH box at (x,y).

    mx / my = horizontal / vertical margins for the content (keep my small so the
    QR stays tall enough to scan). border_inset pulls the gold border in from the
    edge. fill_rect first floods the whole box with ivory so, after a print
    service trims into the edge, there is no white gap — only the border/content
    margins protect the important bits."""
    if fill_rect:
        c.setFillColor(IVORY)
        c.rect(x, y, LW, LH, stroke=0, fill=1)
    bi = border_inset
    c.setFillColor(IVORY)
    c.setStrokeColor(GOLD)
    c.setLineWidth(0.8)
    c.roundRect(x + bi, y + bi, LW - 2 * bi, LH - 2 * bi, 3, stroke=1, fill=1)

    # QR from the short link (uses the full height minus a small vertical margin)
    qr = segno.make(QR_BASE + code, error="m")
    box = LH - 2 * my
    draw_qr(c, qr.matrix, x + mx, y + my, box)
    qx = x + mx + box + 7

    # hall number (gold, right side)
    c.setFillColor(GOLD)
    c.setFont("Georgia-Bold", 15)
    num_w = c.stringWidth(code, "Georgia-Bold", 15)
    nx = x + LW - mx - num_w
    c.drawString(nx, y + LH / 2 - 5.2, code)
    c.setFont("Georgia", 4.3)
    c.setFillColor(GOLD_SOFT)
    c.drawRightString(x + LW - mx, y + LH - my - 3, "HALL")

    # name + url, between QR and number
    text_w = nx - qx - 8
    lines, fs = fit_name(c, name, text_w)
    c.setFillColor(INK)
    c.setFont("Georgia-Bold", fs)
    if len(lines) == 1:
        c.drawString(qx, y + LH * 0.52, lines[0])
    else:
        c.drawString(qx, y + LH * 0.60, lines[0])
        c.drawString(qx, y + LH * 0.60 - fs * 1.05, lines[1])
    c.setFillColor(FAINT)
    c.setFont("Georgia", 4.6)
    c.drawString(qx, y + my - 1, (SHOW_BASE + code).upper())


def singles():
    """One PDF per hall, sized to the label plus a 2mm bleed, for uploading into a
    print service's per-label editor (e.g. Avery WePrint 'edit individual labels')."""
    outdir = ROOT / "labels" / "single"
    outdir.mkdir(exist_ok=True)
    # Page is the exact label size (so Avery's uploader fills the die, no gap).
    # Ivory floods to the edge; the border and content carry generous margins so a
    # trim into the edge only eats ivory. my stays small to keep the QR scannable.
    for code, name in worlds():
        c = canvas.Canvas(str(outdir / f"{code}.pdf"), pagesize=(LW, LH))
        draw_label(c, 0, 0, code, name, mx=11, my=5, border_inset=5, fill_rect=True)
        c.save()
    print(f"wrote {len(worlds())} per-label PDFs (exact size, safe margins) to {outdir}")


def combined():
    """One multi-page PDF, one label per page (halls 01..20). For a print service
    that maps each uploaded PDF page to a label slot (e.g. Avery WePrint 'Upload a
    Complete Design'): page N becomes label N, aligned to their die automatically."""
    bleed = 2 * mm
    pw, ph = LW + 2 * bleed, LH + 2 * bleed
    c = canvas.Canvas(str(ROOT / "labels" / "numistoria-labels-combined.pdf"), pagesize=(pw, ph))
    for code, name in worlds():
        c.setFillColor(IVORY)
        c.rect(0, 0, pw, ph, stroke=0, fill=1)
        draw_label(c, bleed, bleed, code, name)
        c.showPage()
    c.save()
    print("wrote labels/numistoria-labels-combined.pdf (20 pages, one hall per page)")


def main():
    out = ROOT / "labels" / "numistoria-world-labels.pdf"
    c = canvas.Canvas(str(out), pagesize=letter)
    pw, ph = letter
    cols = 2
    col_gap = 0.35 * inch
    row_gap = 0.14 * inch
    grid_w = cols * LW + (cols - 1) * col_gap
    mx = (pw - grid_w) / 2
    top = ph - 0.6 * inch
    rows_per_page = int((top - 0.5 * inch) // (LH + row_gap))

    items = [(code, name) for code, name in worlds() for _ in range(COPIES)]
    i = 0
    while i < len(items):
        for r in range(rows_per_page):
            for col in range(cols):
                if i >= len(items):
                    break
                x = mx + col * (LW + col_gap)
                y = top - LH - r * (LH + row_gap)
                code, name = items[i]
                draw_label(c, x, y, code, name)
                crop_marks(c, x, y, LW, LH)
                i += 1
            if i >= len(items):
                break
        # footer
        c.setFillColor(FAINT)
        c.setFont("Georgia", 7)
        c.drawCentredString(pw / 2, 0.32 * inch,
                            "Numistoria — print at 100% (Actual size), matte removable vinyl, 3 x 0.5 in")
        if i < len(items):
            c.showPage()
    c.save()
    print(f"wrote {out}  ({len(items)} labels)")


if __name__ == "__main__":
    main()
    singles()
