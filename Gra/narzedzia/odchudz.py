"""Odchudza wypaloną scenę do gry: python odchudz.py  (Osiedle/dane i Gorka2/dane -> Gra/dane/lekkie/1 i 2)
Cienkie gałązki (rurki) stają się wstążkami zwracanymi do kamery w shaderze: środek pierścienia, promień i dwie barwy, górna i dolna.
Reszta siatek zostaje, tylko z mniejszą dokładnością. Bufory: różnice, zygzak, rozdzielone bajty, deflate."""
import json, os, sys, zlib, numpy as np
D = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(D, '..', '..'); T = {'float32': '<f4', 'uint16': '<u2', 'uint32': '<u4', 'int8': 'i1', 'uint8': 'u1'}
CIENKIE = .012; KAFEL = 24.; WSTAZKI = ['g_brzoza', 'g_brzoza2', 'g_lipa', 'g_lipa2', 'g_topola', 'g_jablon', 'g_krzaki', 'g_tlo', 'g_tlo2', 'g_zywoplot']; ZBEDNE = {'g_auta'}   # auta stawia auta.js

def wczytaj(kat):
    M = json.load(open(os.path.join(kat, 'scena.json'), encoding='utf-8')); raw = open(os.path.join(kat, 'scena.bin'), 'rb').read(); B = {}
    for n, m in M['bufory'].items():
        a = np.frombuffer(zlib.decompress(raw[m['o']:m['o'] + m['n']]), T[m['t']])
        if m.get('d'): q = a.reshape(m['k'], -1); a = np.cumsum(q.astype('i8'), axis=1).astype(q.dtype).T.reshape(-1)
        B[n] = a.copy()
    return M, B

def deflate(b):
    r = min((zlib.compressobj(9, zlib.DEFLATED, 15, 9, s) for s in (zlib.Z_DEFAULT_STRATEGY, zlib.Z_FILTERED)), key=lambda c: 0); w = []
    for s in (zlib.Z_DEFAULT_STRATEGY, zlib.Z_FILTERED): c = zlib.compressobj(9, zlib.DEFLATED, 15, 9, s); w.append(c.compress(b) + c.flush())
    return min(w, key=len)

def koduj(a, c):
    """c kolumn; zwraca (bajty, d): d=1 różnice z zygzakiem, 0 wprost; zawsze kolumnami, a w kolumnie najpierw młodsze bajty"""
    naj = None
    for d in (1, 0):
        q = a.reshape(-1, c).T; s = q.dtype.itemsize
        if q.dtype.kind == 'f': q = q.view('<u4')
        if d:
            q = np.diff(q, axis=1, prepend=np.zeros((q.shape[0], 1), q.dtype)); z = q.astype({1: 'i1', 2: '<i2', 4: '<i4'}[s]); q = ((z << 1) ^ (z >> (8 * s - 1))).astype(q.dtype if q.dtype.kind == 'u' else 'u1')
        b = np.ascontiguousarray(q).view('u1').reshape(c, -1, s); b = deflate(b.transpose(0, 2, 1).tobytes())
        if naj is None or len(b) < len(naj[0]): naj = (b, d)
    return naj

def zaokr(a, k, g=None):
    """zaokrągla do wielokrotności k (z zachowaniem skrajnych wartości typu)"""
    i = np.iinfo(a.dtype); return np.clip(np.round(a.astype('f8') / k) * k, i.min, i.max).astype(a.dtype)

def skladowe(I, n):
    t = I.reshape(-1, 3).astype('i8'); L = np.arange(n)
    while True:
        m = L[t].min(1); K = L.copy(); [np.minimum.at(K, t[:, j], m) for j in range(3)]; K = K[K]
        if (K == L).all(): return L
        L = K

def uprosc(P, tol):
    """Douglas-Peucker na łamanej: maska zostających punktów"""
    n = len(P); z = np.zeros(n, bool); z[0] = z[-1] = True; st = [(0, n - 1)]
    while st:
        a, b = st.pop()
        if b - a < 2: continue
        u = P[b] - P[a]; L = u @ u; w = P[a + 1:b] - P[a]; t = np.clip(w @ u / max(L, 1e-12), 0, 1); d = np.linalg.norm(w - t[:, None] * u, axis=1); i = d.argmax()
        if d[i] > tol: z[a + 1 + i] = True; st += [(a, a + 1 + i), (a + 1 + i, b)]
    return z

def wstazki(n, m, B, los):
    P = B[m['p']].reshape(-1, 4); N = B[m['n']].reshape(-1, 4)[:, :3]; C = B[m['c']].reshape(-1, 4)[:, :3]; I = B[m['i']]; lo = np.array(m['lo']); sk = (np.array(m['hi']) - lo) / 65535; X = lo + P[:, :3] * sk
    L = skladowe(I, len(P)); pocz, ile = np.unique(L, return_counts=True); tr = np.bincount(np.searchsorted(pocz, L[I[::3]]), minlength=len(pocz)); rr = P[:, 3] >> 8; zost = np.ones(len(pocz), bool); G = []
    tol = .0045 if n in ('g_tlo', 'g_tlo2') else .003; kr = .004 if n in ('g_tlo', 'g_tlo2') else .002
    for k, (a, v, t) in enumerate(zip(pocz, ile, tr)):
        # rurka o s bokach i r pierścieniach: v = s r, t = 2 s (r - 1)
        s = v - t / 2
        if s < 3 or s != int(s) or v % s or rr[a:a + v].max() >= 250 or rr[a:a + v].max() / 2000 > CIENKIE: continue
        s = int(s); r = v // s; x = X[a:a + v].reshape(r, s, 3); c = x.mean(1); w = P[a:a + v, 3].reshape(r, s); nn = N[a:a + v].reshape(r, s, 3) / 127.; col = C[a:a + v].reshape(r, s, 3).astype('f8')
        if np.linalg.norm(x - c[:, None], axis=2).max() > CIENKIE * 1.6: continue       # to nie rurka z pierścieniami po kolei
        z = uprosc(c, tol); ny = nn[:, :, 1]; gw = np.clip(ny, 0, 1) + 1e-3; dw = np.clip(-ny, 0, 1) + 1e-3; sr = col.mean(1); g = (col * gw[:, :, None]).sum(1) / gw.sum(1)[:, None]; d = (col * dw[:, :, None]).sum(1) / dw.sum(1)[:, None]
        h = np.clip(np.abs(ny).max(1) * 1.4, 0, 1)[:, None]; g = sr + (g - sr) * h; d = sr + (d - sr) * h; dl = np.linalg.norm(np.diff(c, axis=0), axis=1).sum(); R = (w >> 8).mean() / 2000
        G.append((c[z], np.round((w[z] >> 8).mean(1)) * 256 + (w[z] & 255).max(1), g[z], d[z], dl * R)); zost[k] = False
    # co zostaje jako rurki
    zv = zost[np.searchsorted(pocz, L)]; nr = np.cumsum(zv) - 1; It = I.reshape(-1, 3); It = It[zv[It[:, 0]]]; B[m['i']] = nr[It].reshape(-1).astype('<u4'); B[m['p']] = P[zv].reshape(-1); B[m['n']] = B[m['n']].reshape(-1, 4)[zv].reshape(-1); B[m['c']] = B[m['c']].reshape(-1, 4)[zv].reshape(-1)
    if not G: return 0, 0
    kaf = np.array([[int(np.floor(q[0][0][0] / KAFEL)), int(np.floor(q[0][0][1] / KAFEL))] for q in G]) if n in ('g_krzaki', 'g_tlo', 'g_tlo2', 'g_zywoplot') else np.zeros((len(G), 2), int); waz = np.array([q[4] for q in G]); klucz = los.random(len(G)) / np.sqrt(waz + 1e-5); ch = []; kol = []
    for u in np.unique(kaf, axis=0): i = np.flatnonzero((kaf == u).all(1)); i = i[np.argsort(klucz[i])]; ch.append(len(i)); kol += i.tolist()
    # ważniejsze gałązki najpierw: z daleka rysuje się tylko początek kafla
    G = [G[i] for i in kol]; p = np.concatenate([q[0] for q in G]); krok = np.maximum(1, np.round(kr / sk)); q3 = np.clip(np.round((p - lo) / sk / krok) * krok, 0, 65535); w = np.concatenate([q[1] for q in G])
    m['gal'] = {'p': n + '_gp', 'c': n + '_gc', 'l': n + '_gl', 'ch': ch, 'k': krok.astype(int).tolist()}
    B[n + '_gp'] = np.column_stack([q3 / krok, w]).astype('<u2').reshape(-1); c = np.concatenate([np.column_stack([q[2], q[3]]) for q in G]); c = np.round(c / 4); c[:, 3:] = np.clip(c[:, 3:], 0, 63); B[n + '_gc'] = np.clip(c, 0, 63).astype('u1').reshape(-1); B[n + '_gl'] = np.array([len(q[0]) for q in G], 'u1')
    return len(G), len(p)

def scena(kat, cel):
    M, B = wczytaj(kat); los = np.random.default_rng(5); stare = os.path.getsize(os.path.join(kat, 'scena.bin')); t0 = sum(len(B[m['i']]) // 3 for m in M['siatki'].values() if 'i' in m); K = {n: m.get('k') or 1 for n, m in M['bufory'].items()}; tg = 0
    for n in ZBEDNE & set(M['siatki']):
        m = M['siatki'].pop(n); [B.pop(m[k]) for k in 'pnci']
    for n, m in M['siatki'].items():
        if m['typ'] == 'teren': krok = max(1, round(.0006 / ((m['hi'] - m['lo']) / 65535))); B[m['h']] = zaokr(B[m['h']], krok)
        if m['typ'] != 'drobne': continue
        if n in WSTAZKI:
            g, p = wstazki(n, m, B, los); tg += 2 * (p - g)
            if g: K[n + '_gp'] = 4; K[n + '_gc'] = 6; K[n + '_gl'] = 1
        P = B[m['p']].reshape(-1, 4); sk = (np.array(m['hi']) - np.array(m['lo'])) / 65535; kr = .0012 if n in ('g_plac', 'g_latarnie', 'g_trawa') else .002
        for j in range(3): P[:, j] = zaokr(P[:, j], max(1, round(kr / sk[j])))
        N = B[m['n']].reshape(-1, 4); N[:, :3] = np.clip(np.round(N[:, :3] / 9.) * 9, -127, 127); C = B[m['c']].reshape(-1, 4)
        if n != 'g_latarnie': C[:, :3] = zaokr(C[:, :3], 3 if n not in WSTAZKI else 4)
    bufory, out, o = {}, [], 0
    for n, a in B.items(): c = K[n]; b, d = koduj(a, c); bufory[n] = {'o': o, 'n': len(b), 't': {v: k for k, v in T.items()}[a.dtype.str.replace('|', '')], 'k': c, 'b': 1, **({'d': 1} if d else {})}; out.append(b); o += len(b)
    M['bufory'] = bufory; os.makedirs(cel, exist_ok=True); json.dump(M, open(os.path.join(cel, 'scena.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); open(os.path.join(cel, 'scena.bin'), 'wb').write(b''.join(out))
    print(kat, f'{stare / 1e6:.2f} -> {o / 1e6:.2f} MB, trójkąty {t0} -> {sum(len(B[m["i"]]) // 3 for m in M["siatki"].values() if "i" in m)} + wstążki {tg}'); w = sorted(((m['n'], n) for n, m in bufory.items()), reverse=True)[:16]; print('  ', w)

if __name__ == '__main__':
    scena(os.path.join(ROOT, 'Osiedle', 'dane'), os.path.join(D, '..', 'dane', 'lekkie', '1')); scena(os.path.join(ROOT, 'Gorka2', 'dane'), os.path.join(D, '..', 'dane', 'lekkie', '2'))
