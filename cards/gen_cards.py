#!/usr/bin/env python3
"""Generate per-coin identification cards for Numistoria.

Each physical coin slot gets a small card that sits in the recess under the
capsule: NUMISTORIA wordmark, coin name, authority / date, a QR to the coin's
page (numistoria.danmat.dev/c/<slug>), and a NUM catalog id.

Shapes follow the storage: the 13 ancient worlds (12 coins) use round MAGIC
capsules -> round 40 mm cards; the 7 later worlds (20 coins) use square QUADRUM
capsules -> square 45 mm cards. Sizes come from Dan's tape measurements of the
recesses (round recess ~44 mm, square compartment ~48 mm).

Outputs (under cards/):
  single/<NUM>-<slug>.pdf   one card each, trim size + 1.5 mm bleed (per-design upload)
  sheets/round-NN.pdf       round cards laid out N-up on US Letter, grey cut guides
  sheets/square-NN.pdf      square cards laid out N-up
  preview.pdf               one round + one square sheet, for a quick look
"""
import json, os, math, re
import segno
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor, black, white, Color
from reportlab.lib.pagesizes import letter
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

pdfmetrics.registerFont(TTFont("Geo", "/System/Library/Fonts/Supplemental/Georgia.ttf"))
pdfmetrics.registerFont(TTFont("GeoB", "/System/Library/Fonts/Supplemental/Georgia Bold.ttf"))

IVORY = HexColor(0xF4EEDD)
GOLD  = HexColor(0xA9872F)
INK   = HexColor(0x2B2419)
FAINT = HexColor(0x8A7C5F)
CUT   = Color(0.72, 0.72, 0.72)

QR_BASE   = "https://numistoria.danmat.dev/c/"   # scanned
SHOW_BASE = "numistoria.danmat.dev/c/"           # (not printed; QR only)

ROUND_D = 44 * mm      # round card diameter (fills the ~46 mm MAGIC recess; reads through the clear cap)
SQUARE_S = 48 * mm     # square card side (fills the 50x50 mm QUADRUM compartment)
BLEED = 1.5 * mm

# ---------- helpers ----------
def qr_matrix(slug):
    return segno.make(QR_BASE + slug, error="m").matrix

def draw_qr(c, slug, x, y, box):
    m = qr_matrix(slug); n = len(m)
    pad = box * 0.05; inner = box - 2 * pad; ms = inner / n
    c.setFillColor(white); c.rect(x, y, box, box, stroke=0, fill=1)
    c.setFillColor(black)
    for r, row in enumerate(m):
        for col, d in enumerate(row):
            if d:
                c.rect(x + pad + col * ms, y + pad + inner - (r + 1) * ms, ms, ms, stroke=0, fill=1)

def wrap(c, txt, font, size, maxw):
    out, cur = [], ""
    for w in txt.split():
        t = (cur + " " + w).strip()
        if c.stringWidth(t, font, size) <= maxw or not cur:
            cur = t
        else:
            out.append(cur); cur = w
    out.append(cur); return out

def fit_lines(c, txt, font, start, maxw, maxlines, floor):
    """Largest font (down to floor) whose wrap fits in <=maxlines lines."""
    size = start
    while size > floor:
        lines = wrap(c, txt, font, size, maxw)
        if len(lines) <= maxlines:
            return size, lines
        size -= 0.4
    return floor, wrap(c, txt, font, floor, maxw)[:maxlines]

def clean_date(d):
    """Concise date for the card: drop any parenthetical detail (it's on the scan)."""
    return re.sub(r"\s*\([^)]*\)", "", d or "").strip()

def trim_meta(c, auth, date, font, size, maxw):
    """authority + date on one line; trim authority (keep date whole) to fit."""
    auth = (auth or "").strip(); date = (date or "").strip()
    if not auth:
        return date
    full = f"{auth} \u00b7 {date}" if date else auth
    if c.stringWidth(full, font, size) <= maxw:
        return full
    while auth and c.stringWidth(f"{auth.rstrip(' ,-\u2014')}\u2026 \u00b7 {date}", font, size) > maxw:
        auth = auth[:-1]
    return f"{auth.rstrip(' ,-\u2014')}\u2026 \u00b7 {date}" if auth else date

# ---------- card faces ----------
def draw_round(c, cx, cy, R, coin, num, bleed=0.0):
    if bleed:
        c.setFillColor(IVORY); c.circle(cx, cy, R + bleed, stroke=0, fill=1)
    c.setFillColor(IVORY); c.setStrokeColor(GOLD)
    c.setLineWidth(1.1); c.circle(cx, cy, R, stroke=0, fill=1)
    c.setLineWidth(0.8); c.circle(cx, cy, R - 2.2, stroke=1, fill=0)
    W = R * 1.42
    c.setFillColor(GOLD); c.setFont("Geo", R * 0.08)
    c.drawCentredString(cx, cy + R * 0.74, "N U M I S T O R I A")
    # name: shrink to fit up to 3 lines, no truncation; block centered in its zone
    fs, lines = fit_lines(c, coin["name"], "GeoB", R * 0.13, W, 3, R * 0.072)
    lh = fs * 1.04
    top = cy + R * 0.46 + (len(lines) - 1) * lh / 2
    c.setFillColor(INK); c.setFont("GeoB", fs)
    for ln in lines:
        c.drawCentredString(cx, top, ln); top -= lh
    # date only (authority is too long for a 40 mm circle; it's on the scan).
    # Keep the core range, drop trailing qualifiers, and shrink to fit the width.
    dt = clean_date(coin.get("date")).split(",")[0].strip()
    if dt:
        ds = R * 0.1
        while ds > R * 0.068 and c.stringWidth(dt, "Geo", ds) > R * 1.46:
            ds -= 0.3
        c.setFillColor(INK); c.setFont("Geo", ds)
        c.drawCentredString(cx, cy + R * 0.235, dt)
    box = R * 0.72; draw_qr(c, coin["id"], cx - box / 2, cy - R * 0.53, box)
    c.setFillColor(FAINT); c.setFont("Geo", R * 0.095); c.drawCentredString(cx, cy - R * 0.70, num)

def draw_square(c, x, y, S, coin, num, bleed=0.0):
    if bleed:
        c.setFillColor(IVORY); c.rect(x - bleed, y - bleed, S + 2 * bleed, S + 2 * bleed, stroke=0, fill=1)
    c.setFillColor(IVORY); c.setStrokeColor(GOLD)
    c.setLineWidth(1.2); c.roundRect(x, y, S, S, S * 0.05, stroke=1, fill=1)
    c.setLineWidth(0.6); c.roundRect(x + 2.5, y + 2.5, S - 5, S - 5, S * 0.04, stroke=1, fill=0)
    cx = x + S / 2; W = S - 11
    c.setFillColor(GOLD); c.setFont("Geo", S * 0.062)
    c.drawCentredString(cx, y + 0.87 * S, "N U M I S T O R I A")
    c.setStrokeColor(GOLD); c.setLineWidth(0.5); c.line(x + 0.24 * S, y + 0.845 * S, x + 0.76 * S, y + 0.845 * S)
    fs, lines = fit_lines(c, coin["name"], "GeoB", S * 0.1, W, 3, S * 0.056)
    lh = fs * 1.04
    top = y + 0.665 * S + (len(lines) - 1) * lh / 2
    c.setFillColor(INK); c.setFont("GeoB", fs)
    for ln in lines:
        c.drawCentredString(cx, top, ln); top -= lh
    meta = trim_meta(c, coin.get("authority"), clean_date(coin.get("date")), "Geo", S * 0.058, W)
    c.setFillColor(INK); c.setFont("Geo", S * 0.058); c.drawCentredString(cx, y + 0.52 * S, meta)
    box = S * 0.38; draw_qr(c, coin["id"], cx - box / 2, y + 0.10 * S, box)
    c.setFillColor(FAINT); c.setFont("Geo", S * 0.062); c.drawCentredString(cx, y + 0.05 * S, num)

def draw_template(c, cx, cy, R, bleed=0.0):
    """Blank/base card: static frame + wordmark, with faint placeholders marking the
    variable zones (coin name, date, QR, number). The 'PDF without the variable
    information' that Smartpress asks for alongside the per-piece files."""
    if bleed:
        c.setFillColor(IVORY); c.circle(cx, cy, R + bleed, stroke=0, fill=1)
    c.setFillColor(IVORY); c.setStrokeColor(GOLD)
    c.setLineWidth(1.1); c.circle(cx, cy, R, stroke=0, fill=1)
    c.setLineWidth(0.8); c.circle(cx, cy, R - 2.2, stroke=1, fill=0)
    c.setFillColor(GOLD); c.setFont("Geo", R * 0.08)
    c.drawCentredString(cx, cy + R * 0.74, "N U M I S T O R I A")
    c.setFillColor(FAINT)
    c.setFont("GeoB", R * 0.13); c.drawCentredString(cx, cy + R * 0.40, "[ Coin name ]")
    c.setFont("Geo", R * 0.1);  c.drawCentredString(cx, cy + R * 0.235, "[ date ]")
    box = R * 0.72
    c.setStrokeColor(FAINT); c.setLineWidth(0.6); c.setDash(2.2, 2.2)
    c.rect(cx - box / 2, cy - R * 0.53, box, box, stroke=1, fill=0); c.setDash()
    c.setFont("Geo", R * 0.1); c.drawCentredString(cx, cy - R * 0.53 + box / 2 - R * 0.035, "[ QR ]")
    c.setFont("Geo", R * 0.095); c.drawCentredString(cx, cy - R * 0.70, "[ N of M ]")

def gen_template():
    fn = os.path.join(HERE, "TEMPLATE-blank-card.pdf")
    pg = ROUND_D + 2 * BLEED
    c = canvas.Canvas(fn, pagesize=(pg, pg))
    draw_template(c, pg / 2, pg / 2, ROUND_D / 2, bleed=BLEED)
    c.save()
    return fn

# ---------- build ----------
def load():
    d = json.load(open(os.path.join(ROOT, "public", "collection.json")))
    ws = sorted(d["worlds"], key=lambda w: w["order"])
    cards = []
    for w in ws:
        total = len(w["coins"])
        shape = "round"   # all-circle: every coin gets a 1.73" round sticker (fits round + square slots)
        coins = sorted(w["coins"], key=lambda c: (c.get("seq") or c.get("order") or 0))
        for i, c in enumerate(coins, 1):
            seq = c.get("seq") or i
            cards.append({"num": f"{seq} of {total}", "seq": seq, "total": total,
                          "shape": shape, "coin": c, "world": w})
    return cards

def gen_singles(cards):
    out = os.path.join(HERE, "single"); os.makedirs(out, exist_ok=True)
    for e in cards:
        coin, num, shape = e["coin"], e["num"], e["shape"]
        fn = os.path.join(out, f"{e['world']['order']+1:02d}-{e['seq']:02d}-{coin['id']}.pdf")
        if shape == "round":
            pg = ROUND_D + 2 * BLEED
            c = canvas.Canvas(fn, pagesize=(pg, pg))
            draw_round(c, pg / 2, pg / 2, ROUND_D / 2, coin, num, bleed=BLEED)
        else:
            pg = SQUARE_S + 2 * BLEED
            c = canvas.Canvas(fn, pagesize=(pg, pg))
            draw_square(c, BLEED, BLEED, SQUARE_S, coin, num, bleed=BLEED)
        c.save()

def gen_sheets(cards, shape, trim, is_round, prefix, margin=11 * mm, gap=4 * mm):
    out = os.path.join(HERE, "sheets"); os.makedirs(out, exist_ok=True)
    PW, PH = letter
    pitch = trim + gap
    cols = int((PW - 2 * margin + gap) // pitch)
    rows = int((PH - 2 * margin + gap) // pitch)
    per = cols * rows
    items = [e for e in cards if e["shape"] == shape]
    sheets = math.ceil(len(items) / per)
    for s in range(sheets):
        fn = os.path.join(out, f"{prefix}-{s+1:02d}.pdf")
        c = canvas.Canvas(fn, pagesize=letter)
        c.setFillColor(white); c.rect(0, 0, PW, PH, stroke=0, fill=1)
        grid = items[s * per:(s + 1) * per]
        gw = cols * pitch - gap; gh = rows * pitch - gap
        ox = (PW - gw) / 2; oy = (PH - gh) / 2
        for i, e in enumerate(grid):
            col = i % cols; row = i // cols
            x = ox + col * pitch; y = PH - oy - row * pitch - trim  # top-down
            # cut guide
            c.setStrokeColor(CUT); c.setLineWidth(0.4)
            if is_round:
                c.circle(x + trim / 2, y + trim / 2, trim / 2, stroke=1, fill=0)
                draw_round(c, x + trim / 2, y + trim / 2, trim / 2, e["coin"], e["num"])
            else:
                c.rect(x, y, trim, trim, stroke=1, fill=0)
                draw_square(c, x, y, trim, e["coin"], e["num"])
        c.save()
    return sheets, per, cols, rows

def gen_preview(cards):
    fn = os.path.join(HERE, "preview.pdf")
    PW, PH = letter
    c = canvas.Canvas(fn, pagesize=(297 * mm, 210 * mm))
    c.setFillColor(black); c.rect(0, 0, 297 * mm, 210 * mm, stroke=0, fill=1)
    c.setFillColor(white); c.setFont("GeoB", 13)
    c.drawString(15 * mm, 195 * mm, "Numistoria coin cards \u2014 actual size (round 44 mm \u00b7 square 48 mm)")
    rounds = [e for e in cards if e["shape"] == "round"][:4]
    squares = [e for e in cards if e["shape"] == "square"][:3]
    x = 40 * mm
    for e in rounds:
        draw_round(c, x, 150 * mm, ROUND_D / 2, e["coin"], e["num"])
        x += 52 * mm
    x = 55 * mm
    for e in squares:
        draw_square(c, x - SQUARE_S / 2, 70 * mm, SQUARE_S, e["coin"], e["num"])
        x += 70 * mm
    c.save()

if __name__ == "__main__":
    cards = load()
    gen_singles(cards)
    rs = gen_sheets(cards, "round", ROUND_D, True, "round")
    ss = gen_sheets(cards, "square", SQUARE_S, False, "square", margin=8 * mm, gap=2 * mm)
    owned = [e for e in cards if e["coin"].get("status") == "owned"]
    ors = gen_sheets(owned, "round", ROUND_D, True, "owned-round")
    oss = gen_sheets(owned, "square", SQUARE_S, False, "owned-square", margin=8 * mm, gap=2 * mm)
    gen_template()
    gen_preview(cards)
    print(f"cards: {len(cards)} ({sum(1 for e in cards if e['shape']=='round')} round, "
          f"{sum(1 for e in cards if e['shape']=='square')} square)")
    print(f"full sheets: {rs[0]} round + {ss[0]} square ({rs[2]}x{rs[3]} = {rs[1]}/sheet)")
    print(f"owned coins: {len(owned)} -> owned sheets: {ors[0]} round + {oss[0]} square")
