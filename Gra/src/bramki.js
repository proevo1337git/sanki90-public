// Drewniane bramki na boisku drugiej górki. Światło zostaje to wypalone w Blenderze, a gładkie klocki z modelu zastępują tu ociosane belki z prawdziwą fakturą.
import * as THREE from 'three';
const GDZIE = [[-20.5, 129], [20.5, 128]], R2 = 3.5 ** 2, BIALE = new Set([0, 3, 6]);      // środki; belki malowane kiedyś na biało: słupki i poprzeczka
const ziarno = (i, j) => { const s = Math.sin(i * 127.1 + j * 311.7) * 43758.5453; return s - Math.floor(s); };
/** Wycina bramki z siatki placu zabaw (m, P, C, I: opis, pozycje, światło, trójkąty) i stawia nowe */
export async function bramki({ m, P, N, C, I, scene, mat, S, obraz }) {
  const v3 = (i) => { const f = (k) => m.lo[k] + (m.hi[k] - m.lo[k]) * P[i * 4 + k] / 65535; return new THREE.Vector3(f(0), f(2), -f(1)); }, kol = (i) => [0, 1, 2].map((k) => (C[i * 4 + k] / 255) ** 3 * m.s);
  const poz = [], nor = [], tan = [], sw = [], uv = [], rodz = [], ind = [], sruby = [], pkt = (p, n, t, c, u, r) => { poz.push(p.x, p.y, p.z); nor.push(n.x, n.y, n.z); tan.push(t.x, t.y, t.z); sw.push(...c); uv.push(...u); rodz.push(...r); return poz.length / 3 - 1; };
  GDZIE.forEach(([gx, gz], nr) => {
    const T = []; for (let i = 0; i < I.length; i += 3) { const a = v3(I[i]); if ((a.x - gx) ** 2 + (a.z - gz) ** 2 < R2 && a.y < 3.2) T.push(i); }
    const kl = T.slice(0, 108), rury = T.slice(108), dol = Math.min(...rury.map((i) => v3(I[i]).y)) - .06; if (T.length < 108) return console.warn('bramki: brak klocków', T.length);
    for (let b = 0; b < 9; b++) {                                  // klocek: ściany -u, +u, -v, +v, początek, koniec
      const sc = Array.from({ length: 6 }, (_, f) => { const q = [...new Set([0, 1].flatMap((t) => [0, 1, 2].map((k) => I[kl[b * 12 + f * 2 + t] + k])))].map((i) => ({ p: v3(i), c: kol(i) })); q.o = q.reduce((a, w) => a.add(w.p), new THREE.Vector3()).divideScalar(q.length); return q; });
      const os = [0, 2, 4].map((f) => sc[f + 1].o.clone().sub(sc[f].o)), hu = os[0].length() / 2, hv = os[1].length() / 2, L = os[2].length(), o = sc[4].o, [u, v, d] = os.map((q) => q.normalize()), pion = Math.abs(d.y) > .7, mal = BIALE.has(b) ? 1 : 0;
      const jasno = (f, a, t) => { const w = f < 2 ? v : u, h = f < 2 ? hv : hu, s = [0, 0, 0]; let W = 0; for (const q of sc[f]) { const e = q.p.clone().sub(o), k = Math.max(0, 1 - Math.abs(e.dot(d) / L - t)) * Math.max(.02, 1 - Math.abs(e.dot(w) / h - a) / 2); W += k; for (let i = 0; i < 3; i++) s[i] += q.c[i] * k; } return s.map((x) => x / (W || 1)); };
      const r = .013, ob = []; for (let k = 0; k < 4; k++) for (let j = 0; j < 4; j++) { const a = (k + j / 3) * Math.PI / 2 - Math.PI / 4 * 0, sx = [1, -1, -1, 1][k], sy = [1, 1, -1, -1][k]; ob.push([sx * (hu - r) + Math.cos(a) * r, sy * (hv - r) + Math.sin(a) * r, Math.cos(a), Math.sin(a), j % 3 ? 1 : 0]); }
      ob.push(ob[0]); let dl = 0; const luk = ob.map((q, i) => i ? dl += Math.hypot(q[0] - ob[i - 1][0], q[1] - ob[i - 1][1]) : 0), nn = Math.max(4, Math.ceil(L / .14)), pas = (b * 5 + nr * 3) % 4, prz = ziarno(b, nr) * .9, baza = poz.length / 3;
      const st = [0, .006, ...Array.from({ length: nn - 1 }, (_, i) => L * (i + 1) / nn), L - .006, L];
      st.forEach((s, i) => { const kr = i === 0 || i === st.length - 1 ? .90 : 1, kx = (ziarno(i, b * 7 + nr) - .5) * .004, ky = (ziarno(i, b * 7 + nr + 40) - .5) * .004;
        ob.forEach(([x, y, nx, ny, kt], j) => { const gr = 1 + (ziarno(i * 3 + b, j % 16 + nr * 20) - .5) * (kt ? .035 : .016), p = o.clone().addScaledVector(u, x * kr * gr + kx).addScaledVector(v, y * kr * gr + ky).addScaledVector(d, s), n = u.clone().multiplyScalar(nx).addScaledVector(v, ny), c = [0, 0, 0]; let W = 0;
          for (const [f, w, a] of [[0, -nx, y / hv], [1, nx, y / hv], [2, -ny, x / hu], [3, ny, x / hu]]) if (w > .01) { const e = jasno(f, a, s / L); W += w * w; for (let k = 0; k < 3; k++) c[k] += e[k] * w * w; }
          pkt(p, n, d, c.map((q) => q / W), [s / 2 + prz, (pas + .01 + .98 * luk[j] / dl) / 4], [s, p.y - dol, mal, kt]); }); });
      const w = ob.length; for (let i = 0; i < st.length - 1; i++) for (let j = 0; j < w - 1; j++) { const a = baza + i * w + j; ind.push(a, a + w, a + 1, a + 1, a + w, a + w + 1); }
      for (const [i, f, z] of [[0, 4, -1], [st.length - 1, 5, 1]]) { const c = [0, 1, 2].map((k) => sc[f].reduce((a, q) => a + q.c[k], 0) / sc[f].length), n = d.clone().multiplyScalar(z), g = poz.length / 3, sr = pkt(o.clone().addScaledVector(d, st[i]), n, u, c, [.5, .5], [0, 1, 3, 0]); ob.forEach(([x, y]) => pkt(o.clone().addScaledVector(d, st[i]).addScaledVector(u, x * .9).addScaledVector(v, y * .9), n, u, c, [.5 + x, .5 + y], [0, 1, 3, 0])); for (let j = 0; j < w - 1; j++) ind.push(sr, g + 1 + j, g + 2 + j); }
      if (b === 6) for (const s of [.10, L - .10]) for (const z of [-.026, .026]) for (const f of [0, 1, 2, 3]) {   // śruby poprzeczki, z obu boków
        const n = [u.clone().negate(), u.clone(), v.clone().negate(), v.clone()][f], h = f < 2 ? hu : hv; if (Math.abs(n.y) > .5) continue; const c = jasno(f, 0, s / L), x = o.clone().addScaledVector(d, s + z).addScaledVector(n, h), e = new THREE.Vector3().crossVectors(n, d), g = poz.length / 3; x.y += z; sruby.push(new THREE.Vector4(x.x, x.y, x.z, .35 + .65 * ziarno(s * 10, z * 99 + f))); const sr = pkt(x.clone().addScaledVector(n, .009), n, d, c, [0, 0], [0, 1, -1, 0]);
        for (const [q, w_] of [[.007, .008], [.0125, .004], [.0125, -.004]]) for (let j = 0; j <= 8; j++) { const a = j * Math.PI / 4, m_ = d.clone().multiplyScalar(Math.cos(a)).addScaledVector(e, Math.sin(a)); pkt(x.clone().addScaledVector(m_, q).addScaledVector(n, w_), n.clone().multiplyScalar(q < .01 ? 1 : .4).add(m_).normalize(), d, c, [0, 0], [0, 1, -1, 0]); }
        for (let j = 0; j < 8; j++) { ind.push(sr, g + 1 + j, g + 2 + j); for (const k of [0, 9]) { const a = g + 1 + k + j; ind.push(a, a + 9, a + 1, a + 1, a + 9, a + 10); } } }
    }
    const mapa = new Map(); for (const i of rury) for (let k = 0; k < 3; k++) { const a = I[i + k]; if (!mapa.has(a)) mapa.set(a, pkt(v3(a), new THREE.Vector3(N[a * 4], N[a * 4 + 1], N[a * 4 + 2]).normalize(), new THREE.Vector3(1, 0, 0), kol(a), [0, 0], [0, 1, 2, 0])); ind.push(mapa.get(a)); }   // śnieg na belkach
    for (const i of T) I[i] = I[i + 1] = I[i + 2] = 0;
  });
  if (!ind.length) return; const g = new THREE.BufferGeometry(), at = (n, a, k) => g.setAttribute(n, new THREE.Float32BufferAttribute(a, k)); at('position', poz, 3); at('aN', nor, 3); at('aT', tan, 3); at('aC', sw, 3); at('aU', uv, 2); at('aB', rodz, 4); g.setIndex(ind); g.computeBoundingSphere(); while (sruby.length < 16) sruby.push(new THREE.Vector4(0, -99, 0, 0));
  const o = new THREE.Mesh(g, mat(S.BRAM_V, S.BRAM_F, { uDr: { value: await obraz('u-drewno', true) }, uSr: { value: sruby.slice(0, 16) } }, { side: THREE.DoubleSide })); o.renderOrder = 1; scene.add(o); return o;
}
