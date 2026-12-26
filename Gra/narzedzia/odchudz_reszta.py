"""Lżejsze kopie reszty danych gry: python odchudz_reszta.py [dzwieki] [obrazy] [modele]   (bez argumentów: wszystko; dane/ -> dane/lekkie/wsp, 1, 2; dzwieki/ -> dzwieki/lekkie)
Obrazy: WebP z niższą jakością. Modele: obrazy JPEG i PNG -> WebP, geometria jako „skrzynka”: liczby zaokrąglone, różnice, rozdzielone bajty, deflate; src/skrzynka.js odtwarza z niej zwykły plik.
Skrzynka: u32 długość nagłówka, JSON {n, s: [{o, z, n, t, k, d, q}]}, dane. o: miejsce w wyniku, z i n: miejsce i długość w skrzynce, q: krok zaokrąglenia liczb zmiennoprzecinkowych, r: wprost."""
import glob, io, json, os, struct, subprocess, sys, numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from odchudz import koduj, zaokr, wczytaj, T
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); DANE = os.path.join(D, 'dane'); L = os.path.join(DANE, 'lekkie'); MB = lambda n: f'{n / 1e6:.2f}'
Image.MAX_IMAGE_PIXELS = None

def webp(im, q, wym=None):
    if wym and max(im.size) > wym: im = im.resize((round(im.width * wym / max(im.size)), round(im.height * wym / max(im.size))), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, 'WEBP', quality=q, method=6, exact=True, use_sharp_yuv=True, **({'alpha_quality': 100} if im.mode == 'RGBA' else {})); return b.getvalue()

def obrazy():
    # siatka i gasnie to dane, nie obrazy; małe pliki zostają, bo nic się na nich nie zyska
    JAK = {'teren': 91, 'podworko': 90, 'wieza_atlas': 80, 'sanie_normal': 85, 'jab_dane': 85, 'nar_dane': 85}; suma = [0, 0]
    for kat, cel in ((DANE, 'wsp'), (os.path.join(D, '..', 'Osiedle', 'dane'), '1'), (os.path.join(D, '..', 'Gorka2', 'dane'), '2')):
        os.makedirs(os.path.join(L, cel), exist_ok=True)
        for p in sorted(glob.glob(os.path.join(kat, '*.webp'))):
            n = os.path.basename(p)[:-5]; s = os.path.getsize(p); c = os.path.join(L, '1' if cel == 'wsp' and n == 'podworko' else cel, n + '.webp'); suma[0] += s
            if n in ('wieza_siatka', 'wieza_gasnie') or s < 60000: suma[1] += s; continue
            im = Image.open(p); im.load(); b = webp(im, JAK.get(n, 78))
            if len(b) > .85 * s: suma[1] += s; os.path.exists(c) and os.remove(c); continue
            open(c, 'wb').write(b); suma[1] += len(b); print('  ', cel, n, im.size, s // 1000, '->', len(b) // 1000, 'KB')
    print('obrazy', MB(suma[0]), '->', MB(suma[1]), 'MB')

def skrzynka(n, kaw):
    """kaw: [(miejsce w wyniku, tablica, kolumny, krok albo None)]; bajty (uint8 z kolumnami 0) idą wprost"""
    S, dane, z = [], [], 0
    for o, a, k, q in kaw:
        if k == 0: b = a.tobytes(); m = {'r': 1}
        else:
            m = {}
            if q: a = np.round(a.astype('f8') / q).astype('<i4').view('<u4'); m['q'] = float(q)
            b, d = koduj(a, k); m.update(t='uint32' if q else {v: x for x, v in T.items()}.get(a.dtype.str.replace('|', ''), 'uint16'), k=k); m.update({'d': 1} if d else {})
        S.append({'o': o, 'z': z, 'n': len(b), **m}); dane.append(b); z += len(b)
    j = json.dumps({'n': n, 's': S}, separators=(',', ':')).encode(); return struct.pack('<I', len(j)) + j + b''.join(dane)

def glb(n, normalne=None, reszta=None):
    b = open(os.path.join(DANE, n + '.glb'), 'rb').read(); dl = struct.unpack('<I', b[12:16])[0]; J = json.loads(b[20:20 + dl]); bin = b[28 + dl:]; ob = {i['bufferView']: i for i in J.get('images', [])}; ac = {}
    for m in J['meshes']:
        for p in m['primitives']:
            for k, i in p['attributes'].items(): ac[J['accessors'][i]['bufferView']] = (k, J['accessors'][i])
            ac[J['accessors'][p['indices']]['bufferView']] = ('I', J['accessors'][p['indices']])
    kaw, o, czesci = [], 0, []
    for i, v in enumerate(J['bufferViews']):
        d = bin[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]
        if i in ob:
            im = Image.open(io.BytesIO(d)); im.load(); nz = ob[i].get('name', ''); nr = 'normal' in nz; w = webp(im.convert('RGBA' if im.mode in ('RGBA', 'LA', 'PA') else 'RGB'), 80 if nr else 78, normalne if nr else reszta if not nz.endswith('kolor') else None)
            if len(w) < len(d): d = w; ob[i]['mimeType'] = 'image/webp'
            v['byteLength'] = len(d); kaw.append((o, np.frombuffer(d, 'u1'), 0, None))
        elif i in ac:
            nz, a = ac[i]; k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]; x = np.frombuffer(d, {5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}[a['componentType']]); q = None; assert not v.get('byteStride') or v['byteStride'] == k * x.itemsize, (n, nz)
            if x.dtype.kind == 'f': q = 2. ** -8 if nz in ('NORMAL', 'WEIGHTS_0') else 2. ** -13 if nz.startswith('TEXCOORD') else 2. ** np.floor(np.log2(max(np.ptp(x), 1e-6) / 32768)) if nz == 'POSITION' else 2. ** -12
            if x.dtype.kind == 'i': x = x.view('u' + str(x.itemsize))
            if nz == 'I': k = 3 if len(x) % 3 == 0 else 1
            kaw.append((o, x, k, q))
        else: kaw.append((o, np.frombuffer(d, 'u1'), 0, None))
        v['byteOffset'] = o; o += v['byteLength']; o += -o % 4
    J['buffers'] = [{'byteLength': o}]; j = json.dumps(J, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4); g = struct.pack('<4sIIII', b'glTF', 2, 28 + len(j) + o, len(j), 0x4E4F534A) + j + struct.pack('<II', o, 0x004E4942)
    s = skrzynka(len(g) + o, [(0, np.frombuffer(g, 'u1'), 0, None)] + [(len(g) + p, *r) for p, *r in kaw]); open(os.path.join(L, 'wsp', n + '.glb'), 'wb').write(s); print('  ', n, len(b) // 1000, '->', len(s) // 1000, 'KB'); return len(b), len(s)

def rzadsze(m, b):
    """lekka siatka auta na dal: wierzchołki sklejone w kostkach 8 cm (osobno strony, tafle i części atlasu), zostają tylko nowe indeksy"""
    A = lambda q, k: np.frombuffer(b, T[q['t']], q['n'], q['o']).reshape(-1, k); lo, hi = np.array(m['lo']), np.array(m['hi']); P = lo + A(m['p'], 3) / 65535 * (hi - lo); N = A(m['n'], 4)[:, :3] / 127.; U = A(m['u'], 2) / 65535.; G = A(m['g'], 2); C = A(m['c'], 4); I = A(m['i'], 3)
    os_ = np.abs(N).argmax(1); K = np.column_stack([np.floor(P / .08), os_ * 2 + (N[np.arange(len(N)), os_] > 0), np.floor(U * 8), G // 86, C[:, 3:] // 128]).astype('i8'); _, L_ = np.unique(K, axis=0, return_inverse=True); L_ = L_.reshape(-1)
    n = L_.max() + 1; sr = np.zeros((n, 3)); np.add.at(sr, L_, P); sr /= np.bincount(L_)[:, None]; d = np.linalg.norm(P - sr[L_], axis=1); kol = np.lexsort((d, L_)); rep = np.zeros(n, 'i8'); rep[L_[kol][::-1]] = kol[::-1]; t = rep[L_[I]]; t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]; s = np.sort(t, 1); _, u = np.unique(s, axis=0, return_index=True); return t[np.sort(u)].astype('<u4').reshape(-1)

def modele():
    os.makedirs(os.path.join(L, 'wsp'), exist_ok=True); w = [glb('balwan', 1024, 1024), glb('pan', 1024, 1024), glb('resorak', 1024, 1024), glb('pies', 1024, 1024), glb('kapsle'), glb('nartosanki'), glb('jabluszko')]
    J = json.load(open(os.path.join(DANE, 'auta.json'))); b = open(os.path.join(DANE, 'auta.bin'), 'rb').read(); kaw, o = [], 0
    for n, m in J.items():
        i2 = rzadsze(m, b); print('   auto', n, m['i']['n'] // 3, '->', len(i2) // 3, 'trójkątów z daleka')
        for k in list('pnucgi') + ['i2']:
            if k == 'i2': a = i2; q = m['i2'] = {'n': len(a), 't': 'uint32'}
            else: q = m[k]; a = np.frombuffer(b, T[q['t']], q['n'], q['o'])
            if k == 'p': a = zaokr(a, 8)
            if k == 'n': a = np.where(np.arange(len(a)) % 4 < 3, np.clip(np.round(a / 4.) * 4, -127, 127), a).astype('i1')
            if k == 'c': a = np.where(np.arange(len(a)) % 4 < 3, zaokr(a, 3), a).astype('u1')
            q['o'] = o; kaw.append((o, a.view('u1') if a.dtype.kind == 'i' else a, {'p': 3, 'n': 4, 'u': 2, 'c': 4, 'g': 2}.get(k, 3), None)); o += a.nbytes; o += -o % 4
    s = skrzynka(o, kaw); open(os.path.join(L, 'wsp', 'auta.bin'), 'wb').write(s); json.dump(J, open(os.path.join(L, 'wsp', 'auta.json'), 'w'), separators=(',', ':')); print('   auta', len(b) // 1000, '->', len(s) // 1000, 'KB'); w.append((len(b), len(s)))
    # ręce, sanki i nogi: bez nieużywanych póz, z mniejszą dokładnością
    M = json.load(open(os.path.join(DANE, 'gra.json'))); raw = open(os.path.join(DANE, 'gra.bin'), 'rb').read(); B = wczytaj_bufory(M, raw); out, bufory, o = [], {}, 0
    for n, m in M['bufory'].items():
        if n in ZBEDNE: continue
        a = B[n]
        if m['t'] == 'uint16' and '_p' in n: a = zaokr(a, 4)
        if m['t'] == 'uint16' and '_uv' in n and n not in ('rekawiczka_uv', 'meszek_uv'): a = zaokr(a, 8)
        if m['t'] == 'int8': a = np.clip(np.round(a / 3.) * 3, -127, 127).astype('i1')
        z, d = koduj(a, m['k']); q = {k: v for k, v in m.items() if k not in 'ond'}; bufory[n] = {**q, 'o': o, 'n': len(z), 'b': 1, **({'d': 1} if d else {})}; out.append(z); o += len(z)
    M['bufory'] = bufory; json.dump(M, open(os.path.join(L, 'wsp', 'gra.json'), 'w'), separators=(',', ':')); open(os.path.join(L, 'wsp', 'gra.bin'), 'wb').write(b''.join(out)); print('   gra', len(raw) // 1000, '->', o // 1000, 'KB'); w.append((len(raw), o)); print('modele', MB(sum(q[0] for q in w)), '->', MB(sum(q[1] for q in w)), 'MB')

ZBEDNE = {'rekawiczka_p0', 'rekawiczka_p1', 'meszek_p0', 'meszek_p1'} | {f'{e}_{c}{i}' for e in ('sciagacz', 'rekaw') for c in 'pn' for i in (1, 2)}
def wczytaj_bufory(M, raw):
    import zlib; B = {}
    for n, m in M['bufory'].items():
        a = np.frombuffer(zlib.decompress(raw[m['o']:m['o'] + m['n']]), T[m['t']])
        if m.get('d'): q = a.reshape(m['k'], -1); a = np.cumsum(q.astype('i8'), axis=1).astype(q.dtype).T.reshape(-1)
        B[n] = a.copy()
    return B

def dzwieki():
    """odgłosy z oddali i zza ścian grają w jednym punkcie i przez filtr, więc wystarcza im mono; reszta zostaje w stereo z niższą przepływnością"""
    DAL = ('pies', 'maluch', 'lopata', 'trzepak', 'drzwi', 'okno', 'telewizor', 'pociag', 'dzwon', 'dzieci', 'wrony', 'gwizd', 'karetka', 'kot', 'hustawka', 'auto', 'sasiad', 'matka', 'pan_', 'kaszel', 'lampa'); src = os.path.join(D, 'dzwieki'); cel = os.path.join(src, 'lekkie'); os.makedirs(cel, exist_ok=True); s = [0, 0]
    for p in sorted(glob.glob(os.path.join(src, '*.mp3'))):
        n = os.path.basename(p); c = os.path.join(cel, n); mono = n.startswith(DAL); subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', p, '-map', '0:a', '-map_metadata', '-1', *(['-ac', '1', '-b:a', '56k'] if mono else ['-b:a', '80k']), '-joint_stereo', '1', '-c:a', 'libmp3lame', '-compression_level', '0', c], check=True)
        a, b = os.path.getsize(p), os.path.getsize(c); s[0] += a
        if b > .9 * a: os.remove(c); b = a
        s[1] += b
    print('dźwięki', MB(s[0]), '->', MB(s[1]), 'MB')

if __name__ == '__main__':
    co = sys.argv[1:] or ['obrazy', 'modele', 'dzwieki']; [globals()[n]() for n in co]
