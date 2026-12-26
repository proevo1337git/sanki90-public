# python narzedzia/drewno.py  ->  dane/drewno.webp: spękane, siwe drewno na bramki (R: jasność słojów, G: wysokość, B: próg łuszczenia farby)
# Cztery pasy = cztery belki; wzdłuż 2 m, w poprzek pełny obwód. Zawija się w obu osiach pasa.
import numpy as np, os
from PIL import Image
W, H = 2048, 256; TU = os.path.dirname(os.path.abspath(__file__)); r = np.random.default_rng(1987); fy, fx = np.fft.fftfreq(H)[:, None] * H, np.fft.rfftfreq(W)[None] * W
def szum(lx, ly, p=1.6):                                          # szum zawijany; lx, ly: wielkość plam w pikselach
    k = np.hypot(fx * lx / W, fy * ly / H); s = np.fft.irfft2(np.fft.rfft2(r.standard_normal((H, W))) / (1 + k ** 2) ** p, (H, W)); return (s - s.mean()) / s.std()
gl = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)); Y, X = np.mgrid[0:H, 0:W].astype(float); pasy = []
for _ in range(4):
    dx = lambda a: (X - a + W / 2) % W - W / 2; dy = lambda a: (Y - a + H / 2) % H - H / 2
    faza = Y / H * 26 + szum(700, 60) * .9 + szum(260, 22) * .22; sek = np.zeros((H, W)); obw = np.zeros((H, W))
    for _ in range(int(r.integers(4, 7))):                        # sęki odginają słoje
        a, b, q = r.uniform(0, W), r.uniform(0, H), r.uniform(7, 15); d = np.hypot(dx(a) / 1.5, dy(b)); faza += np.sign(dy(b)) * 1.7 * np.exp(-(dx(a) / (q * 4.5)) ** 2 - (np.abs(dy(b)) / (q * 2.2)) ** 2); sek = np.maximum(sek, 1 - gl(q * .75, q, d)); obw = np.maximum(obw, np.exp(-((d - q) / 2.2) ** 2)); faza = np.where(d < q, d / 2.6, faza)
    sloj = faza % 1; sloj = gl(0, .62, sloj) * (1 - gl(.80, 1, sloj)); wl = szum(150, 1.2, 1.) * .6 + szum(46, .9, 1.) * .4; pek = np.zeros((H, W))
    for _ in range(46):                                           # pęknięcia wzdłuż włókien
        a, b, L, g = r.uniform(0, W), r.uniform(0, H), r.lognormal(5.0, .7), r.uniform(.7, 2.6); u = dx(a) / L; tor = np.cumsum(r.normal(0, .10, W)); tor -= np.linspace(0, tor[-1], W); w = g * np.sqrt(np.clip(1 - u * u, 0, 1)); pek = np.maximum(pek, (1 - gl(.35, 1.15, np.abs(dy(b) - tor[None]) / np.maximum(w, 1e-3))) * (np.abs(u) < 1) * min(1, g / 1.5))
    pl = szum(330, 40); jas = .52 + .20 * (sloj - .5) + .085 * wl + .075 * pl - .30 * sek - .22 * obw; jas = jas * (1 - .80 * pek); wys = .55 + .15 * (.5 - sloj) + .10 * wl - .45 * pek + .10 * sek
    far = .5 + .17 * szum(90, 20, 1.2) + .10 * szum(26, 7, 1.) + .05 * szum(6, 3, .8) - .22 * pek + .07 * (sloj - .5) - .10 * obw; pasy.append(np.stack([jas, wys, far], -1))
Image.fromarray((np.clip(np.vstack(pasy), 0, 1) * 255 + .5).astype('uint8')).save(os.path.join(TU, '..', 'dane', 'drewno.webp'), quality=88, method=6)
