# Naklejka na przednią nartę (zwykły Python z PIL): python naklejka.py -> naklejka.png
import os, numpy as np
from PIL import Image, ImageDraw, ImageFont
X, Y = 880, 200; im = Image.new('RGB', (X, Y), (205, 200, 190)); d = ImageDraw.Draw(im); d.rectangle((40, 62, X - 40, 158), fill=(168, 30, 32)); f = lambda k, n='arialbi.ttf': ImageFont.truetype(os.path.join(os.environ.get('WINDIR', 'C:/Windows'), 'Fonts', n), k)
d.text((X / 2, 110), 'NARTOSANKI', font=f(92), fill=(226, 216, 204), anchor='mm'); d.text((X / 2, 34), 'DLA DZIECI OD LAT 5     MAX 50 KG', font=f(30, 'arialbd.ttf'), fill=(35, 33, 33), anchor='mm'); d.text((X / 2, 180), 'NIE ZJEŻDŻAĆ W STRONĘ ULICY', font=f(20, 'arialbd.ttf'), fill=(60, 56, 54), anchor='mm'); a = np.asarray(im).astype(float) / 255; g = np.random.default_rng(4)
for i in range(420): x, y = g.integers(X), g.integers(Y); q = g.integers(2, 26); a[y:y + g.integers(1, 4), x:x + q] *= g.uniform(.25, .9)
Image.fromarray((np.clip(a * (1 - .12 * g.random((Y, X, 1))), 0, 1) * 255).astype('uint8')).save(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'naklejka.png'))
