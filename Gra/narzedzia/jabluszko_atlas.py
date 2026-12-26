# Atlas jabłuszka: z lewej wierzch, z prawej spód. jab_kolor.webp = barwa, jab_dane.webp = R, G normalna (rysy), B szorstkość.
import os, numpy as np
from PIL import Image
TU = os.path.dirname(os.path.abspath(__file__)); Z = os.path.join(TU, '../../Jabluszko/tekstury'); C = os.path.join(TU, '../dane'); Image.MAX_IMAGE_PIXELS = None
X0, X1, Y0, Y1 = -.222, .222, -.186, .346; W, H = 1024, 1228
def wez(n): a = Image.open(os.path.join(Z, n + '.png')).convert('RGB'); N = a.size[0]; k = N / .6; return a.crop((round((X0 + .3) * k), round(N - (Y1 + .22) * k), round((X1 + .3) * k), round(N - (Y0 + .22) * k)))
kol, dan = [], []
for s in ('gora', 'dol'):
    kol.append(np.asarray(wez(s + '_kolor').resize((W, H), Image.LANCZOS)))
    a = np.asarray(wez(s + '_szorstkosc'), np.float32) / 255; h = a[..., 0]; k = .00035 * .55 / (.6 / 4096) * 1.8; gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2 * k; gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2 * k
    d = np.stack([.5 - gx.clip(-1, 1) / 2, .5 + gy.clip(-1, 1) / 2, a[..., 1]], -1); dan.append(np.asarray(Image.fromarray((d * 255 + .5).astype(np.uint8)).resize((W, H), Image.BOX)))
for n, t, q in (('jab_kolor', kol, 90), ('jab_dane', dan, 88)): p = os.path.join(C, n + '.webp'); Image.fromarray(np.concatenate(t, 1)).save(p, quality=q, method=6); print(n, os.path.getsize(p))
