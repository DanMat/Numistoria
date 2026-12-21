# Numistoria box labels

Print-ready labels for the physical coin boxes — one museum-style plate per hall,
with a QR code to the short link (`numistoria.danmat.dev/w/NN`, served by the
Worker in `../worker/index.ts`).

- **`numistoria-world-labels.pdf`** — 40 labels (two per world), 3 × 0.5 in each,
  laid out on US Letter with faint corner crop marks.
- **`gen_labels.py`** — regenerates the PDF from `../public/collection.json`
  (ordered by the narrative `order` field, so the numbers match the `/w/NN`
  redirects). Run: `python labels/gen_labels.py`. Needs `segno` + `reportlab`.

QR codes encode the full `https://` URL so they open as a link on any phone; the
printed text under each name is the short form.

Before ordering a full set: print one at **100% / Actual size** and scan it with a
phone, and measure the usable flat area on each box (below the lid seam on the
SIENA boxes, beside the handle on the smoked trays) — manufacturer dimensions
include the whole enclosure, not the labelable surface.
