"""Gładkie skórowanie psa do gry (odmiana direct delta mush): Pies/pies_gra.glb -> Gra/dane/pies.glb.

Zwykłe wagi łamią skórę w mocno zgiętych stawach (garb na udzie w siadzie, szczelina pod pachą w galopie). Tutaj skóra
po ruchu kości jest z góry wygładzona po siatce: smooth(sum w M p) jest liniowe względem macierzy kości, więc dla każdego
wierzchołka wystarczą 4 kości i po jednym wektorze c = (w*p po wygładzeniu + w*szczegół, w). W shaderze: p = sum M * c.
W spoczynku sum c.xyz = położenie wierzchołka, więc kształt psa się nie zmienia.

Przy okazji schodzi niżej nadgarstek i staw śródręcza z palcami (STAWY): w pies_gra.glb nadgarstek leży na 39% wysokości
łokcia, jak u jelenia, a u psa na ok. 27%, tuż nad wilczym pazurem. Siatka zostaje, zmieniają się tylko stawy i wagi.

  python popraw_wagi.py [--iter 14]
"""
import argparse, json, os, struct
import numpy as np

T = os.path.dirname(os.path.abspath(__file__)); A = argparse.ArgumentParser(); A.add_argument("--iter", type=int, default=14); A.add_argument("--we", default=os.path.join(T, "pies_gra.glb")); A.add_argument("--wy", default=os.path.join(T, "..", "Gra", "dane", "pies.glb")); A = A.parse_args()
TY = {5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}; IL = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
b = open(A.we, "rb").read(); n = struct.unpack_from("<I", b, 12)[0]; J = json.loads(b[20:20 + n]); B = b[28 + n:]


def acc(i):
    a = J["accessors"][i]; w = J["bufferViews"][a["bufferView"]]; t = TY[a["componentType"]]; k = IL[a["type"]]; o = w.get("byteOffset", 0) + a.get("byteOffset", 0)
    return np.frombuffer(B[o:o + a["count"] * k * t().nbytes], t).reshape(-1, k)


def sm(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


prim = next(m for m in J["meshes"] if m["name"] == "Pies")["primitives"][0]; at = prim["attributes"]
P, JO, WA, F = acc(at["POSITION"]).astype(float), acc(at["JOINTS_0"]).astype(int), acc(at["WEIGHTS_0"]).astype(float), acc(prim["indices"]).reshape(-1, 3).astype(int)
KO = [J["nodes"][i]["name"] for i in J["skins"][0]["joints"]]; ix = {k: i for i, k in enumerate(KO)}
# szwy UV dzielą wierzchołki: sklejenie po położeniu, żeby skóra nie pękła
_, pier, W2 = np.unique(np.round(P * 1e5).astype(int), axis=0, return_index=True, return_inverse=True); W2 = W2.ravel(); Q = P[pier]; nq = len(Q)
w = np.zeros((nq, len(KO)));
for j in range(4): np.add.at(w, (np.arange(nq), JO[pier, j]), WA[pier, j])
w /= w.sum(1, keepdims=True); e = np.vstack([W2[F[:, [0, 1]]], W2[F[:, [1, 2]]], W2[F[:, [2, 0]]]]); e = np.vstack([e, e[:, ::-1]]); e = np.unique(e[e[:, 0] != e[:, 1]], axis=0); ile = np.maximum(np.bincount(e[:, 0], minlength=nq), 1)
# gdzie wygładzać: barki, pachy, uda, kolana; bez łap, głowy, szyi z obrożą i ogona
sz = w[:, [ix[k] for k in ("szyja1", "szyja2", "glowa", "zuchwa", "ucho_l", "ucho_p")]].sum(1); og = w[:, [ix[f"ogon{i}"] for i in range(1, 6)]].sum(1)
m = sm(Q[:, 1], .14, .25) * (1 - sm(sz, .10, .45)) * (1 - sm(og, .15, .6))
st = np.arange(nq); par = st.copy()                          # oczy, nos i pazury to osobne kawałki: zostają sztywne
while True:
    p2 = par.copy(); np.minimum.at(p2, e[:, 0], par[e[:, 1]])
    if (p2 == par).all(): break
    par = p2
m[par != np.bincount(par).argmax()] = 0


# przednie łapy: nowe położenia stawów (prawa strona, m) i podział wag przedramię / śródręcze / łapa wzdłuż nogi
STAWY = {"srodrecze": (.0858, .068, -.150), "lapa_p": (.0867, .030, -.166)}; PRZEJ = (.013, .010); PALCE = (.088, .012, -.225)
WZ = {q["name"]: i for i, q in enumerate(J["nodes"])}; RODZ = {c: i for i, q in enumerate(J["nodes"]) for c in q.get("children", [])}; B = bytearray(B)


def staw(i): t = np.array(J["nodes"][i].get("translation", (0, 0, 0)), float); return t + staw(RODZ[i]) if i in RODZ else t


for s, zn in (("l", -1), ("p", 1)):
    nk = ["przedramie_" + s, "srodrecze_" + s, "lapa_p" + s]; lam = [staw(WZ[nk[0]])] + [np.array(q) * (zn, 1, 1) for q in (*STAWY.values(), PALCE)]
    for j in (1, 2):
        J["nodes"][WZ[nk[j]]]["translation"] = [round(float(x), 6) for x in lam[j] - lam[j - 1]]
        for sk in J["skins"]: a = J["accessors"][sk["inverseBindMatrices"]]; struct.pack_into("<3f", B, J["bufferViews"][a["bufferView"]].get("byteOffset", 0) + a.get("byteOffset", 0) + 64 * sk["joints"].index(WZ[nk[j]]) + 48, *-lam[j])   # stawy nie mają obrotu, więc macierz odwrotna to samo przesunięcie
    naj = np.full(nq, 9.); dr = np.zeros(nq); gr = [0]
    for a, c in zip(lam, lam[1:]): d = np.linalg.norm(c - a); u = (c - a) / d; h = np.clip((Q - a) @ u, 0, d); r = np.linalg.norm(Q - a - h[:, None] * u, axis=1); dr = np.where(r < naj, gr[-1] + h, dr); naj = np.minimum(naj, r); gr.append(gr[-1] + d)
    k1, k2 = (sm(dr, gr[j + 1] - PRZEJ[j], gr[j + 1] + PRZEJ[j]) for j in (0, 1)); k2 = np.maximum(k2, sm(-Q[:, 1], -.036, -.018)); k1 = np.maximum(k1, k2); dz = np.stack([1 - k1, k1 * (1 - k2), k1 * k2], 1)
    for _ in range(3): S = np.zeros_like(dz); np.add.at(S, e[:, 0], dz[e[:, 1]]); dz += .5 * (S / ile[:, None] - dz)     # podeszwa cała trzyma się łapy
    for q in np.unique(par[par != np.bincount(par).argmax()]): dz[par == q] = dz[par == q].mean(0)       # pazury i opuszki zostają sztywne
    ii = [ix[k] for k in nk]; w[:, ii] = w[:, ii].sum(1)[:, None] * dz


def wygladz(X, il):
    s = X.shape; X = X.reshape(nq, -1).copy()
    for _ in range(il):
        S = np.zeros_like(X); np.add.at(S, e[:, 0], X[e[:, 1]]); X += (.7 * m)[:, None] * (S / ile[:, None] - X)
    return X.reshape(s)


C = np.concatenate([w[:, :, None] * Q[:, None, :], w[:, :, None]], 2); C = wygladz(C, A.iter); gl = C[..., 3]; C[..., :3] += gl[..., None] * (Q - C[..., :3].sum(1))[:, None]
top = np.argsort(-gl, 1)[:, :4]; c4 = np.take_along_axis(C, top[..., None], 1); c4[c4[..., 3] < .004] = 0; c4 /= c4[..., 3].sum(1)[:, None, None]; c4[..., :3] += c4[..., 3:] * (Q - c4[..., :3].sum(1))[:, None]
print("wierzcholki", nq, "obcieta waga max", round(float((1 - np.take_along_axis(gl, top, 1).sum(1)).max()), 3), "|c| max", round(float(np.abs(c4).max()), 3))
c4 = c4[W2]; top = top[W2]; top[c4[..., 3] == 0] = 0


# zapis: JOINTS_0 i WEIGHTS_0 psa podmienione, do tego cztery atrybuty _C0.._C3 (int16 znormalizowany)
nowe = {"JOINTS_0": (top.astype(np.uint8), 5121, "VEC4", False), "WEIGHTS_0": (c4[..., 3].astype(np.float32), 5126, "VEC4", False), **{f"_C{j}": (np.round(np.clip(c4[:, j], -1, 1) * 32767).astype(np.int16), 5122, "VEC4", True) for j in range(4)}}
uz = {}; wy = bytearray(); BV = []


def dopisz(d, cel=None):
    while len(wy) % 4: wy.append(0)
    BV.append({"buffer": 0, "byteOffset": len(wy), "byteLength": len(d), **({"target": cel} if cel else {})}); wy.extend(d); return len(BV) - 1


stare = {at["JOINTS_0"], at["WEIGHTS_0"]}
for i, a in enumerate(J["accessors"]):
    if i in stare: continue
    q = a["bufferView"]
    if q not in uz: v = J["bufferViews"][q]; uz[q] = dopisz(B[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]], v.get("target"))
    a["bufferView"] = uz[q]
for im in J["images"]: v = J["bufferViews"][im["bufferView"]]; im["bufferView"] = dopisz(B[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]])
for k, (d, ct, ty, no) in nowe.items():
    a = {"bufferView": dopisz(d.tobytes(), 34962), "componentType": ct, "count": len(d), "type": ty, **({"normalized": True} if no else {})}
    if k in at: J["accessors"][at[k]] = a
    else: at[k] = len(J["accessors"]); J["accessors"].append(a)
J["bufferViews"] = BV
while len(wy) % 4: wy.append(0)
J["buffers"][0]["byteLength"] = len(wy); j = json.dumps(J, separators=(",", ":")).encode(); j += b" " * (-len(j) % 4)
open(A.wy, "wb").write(struct.pack("<III", 0x46546C67, 2, 28 + len(j) + len(wy)) + struct.pack("<II", len(j), 0x4E4F534A) + j + struct.pack("<II", len(wy), 0x004E4942) + wy); print(A.wy, os.path.getsize(A.wy))
