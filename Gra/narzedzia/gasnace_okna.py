"""dane/wieza_gasnie.webp: o której gaśnie każde okno wieżowców. Czyta dane/wieza_atlas.webp (szyby mają alfę ok. 0.5).
Wartość 0..254 to chwila zgaśnięcia, 255 = pali się do końca albo to nie okno. Użycie: python narzedzia/gasnace_okna.py [podglad.png]"""
import os, sys
import numpy as np
from PIL import Image
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dane")
im = Image.open(os.path.join(D, "wieza_atlas.webp")).convert("RGBA"); A = np.asarray(im)[::2, ::2]; al = A[..., 3].astype(int); m = (al > 100) & (al < 150); H, W = m.shape
# spójne obszary: odcinki w wierszach łączone z odcinkami wiersza wyżej
par, seg = [], []
def f(a):
    while par[a] != a: par[a] = par[par[a]]; a = par[a]
    return a
prev = []
for y in range(H):
    d = np.diff(np.r_[0, m[y].astype(np.int8), 0]); s, e = np.flatnonzero(d == 1), np.flatnonzero(d == -1); cur = []; k = 0
    for a, b in zip(s.tolist(), e.tolist()):
        i = len(par); par.append(i); seg.append((y, a, b)); cur.append((a, b, i))
        while k < len(prev) and prev[k][1] <= a: k += 1
        j = k
        while j < len(prev) and prev[j][0] < b: par[f(i)] = f(prev[j][2]); j += 1
    prev = cur
ob = {}
for i, (y, a, b) in enumerate(seg): ob.setdefault(f(i), []).append((y, a, b))
rgb = (A[..., :3].astype(np.float32) / 255) ** 3; ok = []
for q in ob.values():
    n = sum(b - a for _, a, b in q)
    if n < 12: continue
    c = sum(rgb[y, a:b].sum(0) for y, a, b in q) / n; ok.append(dict(q=q, n=n, c=c, x0=min(a for _, a, _ in q), x1=max(b for _, _, b in q), y0=q[0][0], y1=max(y for y, _, _ in q) + 1))
jas = np.array([o["c"].max() for o in ok]); print("okien", len(ok), "jasność", np.round(np.percentile(jas, [5, 25, 50, 75, 95]), 4)); PR = .012
DOL = [744, 1014, 1296, 1656, 2042]                              # dolne krawędzie elewacji w atlasie: przy nich są drzwi klatek, te palą się całą noc
sw = sorted([o for o in ok if o["c"].max() > PR and not any(-10 < o["y1"] - d < 14 for d in DOL)], key=lambda o: (o["y0"], o["x0"])); gr = list(range(len(sw)))
def g(a):
    while gr[a] != a: a = gr[a]
    return a
for i, o in enumerate(sw):                                       # sąsiednie szyby tej samej barwy to jedno mieszkanie
    for j in range(i + 1, len(sw)):
        p = sw[j]
        if p["y0"] > o["y1"]: break
        if min(o["y1"], p["y1"]) - max(o["y0"], p["y0"]) > .5 * min(o["y1"] - o["y0"], p["y1"] - p["y0"]) and max(o["x0"], p["x0"]) - min(o["x1"], p["x1"]) < .6 * (o["x1"] - o["x0"]):
            u, v = o["c"] / o["c"].max(), p["c"] / p["c"].max()
            if abs(u - v).max() < .10 and .4 < o["c"].max() / p["c"].max() < 2.5: gr[g(j)] = g(i)
r = np.random.default_rng(90); kiedy = {k: (int(r.integers(0, 255)) if r.random() < .58 else 255) for k in sorted({g(i) for i in range(len(sw))})}
out = np.full((H, W), 255, np.uint8)
for i, o in enumerate(sw):
    v = kiedy[g(i)]
    if v < 255:
        for y, a, b in o["q"]: out[max(0, y - 1):y + 2, max(0, a - 1):b + 1] = np.where(m[max(0, y - 1):y + 2, max(0, a - 1):b + 1], out[max(0, y - 1):y + 2, max(0, a - 1):b + 1], v); out[y, a:b] = v
Image.fromarray(out).convert("RGB").save(os.path.join(D, "wieza_gasnie.webp"), lossless=True, method=6)
print("świeci", len(sw), "mieszkań", len(kiedy), "zgaśnie", sum(v < 255 for v in kiedy.values()), os.path.getsize(os.path.join(D, "wieza_gasnie.webp")), "B")
if len(sys.argv) > 1: P = A[..., :3].copy(); P[out < 255] = [255, 0, 90]; Image.fromarray(np.concatenate([A[..., :3], P], 1)).resize((2048, 1024)).save(sys.argv[1])
