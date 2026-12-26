// Zabudowa w oddali: 11-piętrowe wieżowce i kopie bliższych bloków ze światłem policzonym na ich miejscu (narzedzia/wieze.py, dane/wieza_*.webp), latarnie i drzewa.
import * as THREE from 'three';
import { godziny, WIEZA_GAS } from './wieczor.js';
import { choinki } from './choinki.js';
import { ciepla, CIEPLO_G } from './cieplo.js';
import { M2, rozstaw } from './mapa2.js';
import { podmuruj } from './fundament.js';
import { wstazka } from './galezie.js';

export const LATARNIE = DRUGA ? M2.LATARNIE : [[-14, 83.5], [-42, 87], [-62, 112], [-20, 121], [6, 120], [-88, 72], [-96, 28], [-92, -12], [74, 66], [74, 94], [72, 118], [112, 100], [106, 50], [108, -10], [104, -62], [52, -88], [8, -86], [-34, -80], [-44, 123], [39, 123], [-99, 50], [-97, 5], [-57, -81], [-29, -88], [40, -94], [85, -82], [141, -2], [136, 57], [133, 107]];
const DRZEWA = DRUGA ? M2.DRZEWA : [['g_lipa', -52, 99, 40], ['g_lipa', 78, 108, 200], ['g_lipa', -6, 118, 110], ['g_topola', -70, 78, 0]];

const f1 = (v) => v.toFixed(2), DAL = `const int ND=${LATARNIE.length}; const vec3 DAL[ND]=vec3[ND](${LATARNIE.map(([x, z]) => `vec3(${f1(x)},7.90,${f1(z)})`).join(',')}); const vec3 DK=vec3(${ciepla([36, 23.8, 13.7]).map(f1).join(',')});
`;
const zam = (s, a, b) => { if (!s.includes(a)) throw new Error('Brak miejsca na łatkę: ' + a); return s.replaceAll(a, b); };
// plamy światła pod odległymi latarniami (poza kaflem z górką); na podwórku, które widać z bliska, rozjaśniają śnieg razem z jego brudem i śladami
export const terenOddal = (t) => zam(DAL + 'uniform sampler2D uDal; ' + t, '  o=vec4(c,1.); }', '  if(uGra>1.5) c*=1.+texture(uDal,vU).rgb/(dec(textureLod(uT,vU,8.).rgb,uS)+.01); else if(uDz.z>uDz.x){ vec3 dl=vec3(0.); for(int i=0;i<ND;i++){ vec3 l=DAL[i]-vP; float r2=dot(l,l); if(r2<900.) dl+=DK*l.y/(r2*sqrt(r2))*smoothstep(900.,250.,r2); } c+=dl*.72; }\n  o=vec4(c,1.); }');
/** To samo światło dla podwórka m policzone raz, na siatce n x n; na styku z kaflem z górką wygasa */
export function mapaLatarni(m, n, wys) {
  const o = new Uint16Array(n * n * 4), st = m.s / n, K = ciepla([36, 23.8, 13.7]), d = m.dziura, f = THREE.DataUtils.toHalfFloat; for (let j = 0, i = 0; j < n; j++) for (let q = 0; q < n; q++, i += 4) {
    const x = m.x0 + (q + .5) * st, y = m.y0 + (j + .5) * st, h = 7.9 - wys(x, -y), g = DRUGA ? 1 : Math.min(1, Math.hypot(Math.max(0, d[0] - x, x - d[2]), Math.max(0, d[1] - y, y - d[3])) / 14); let s = 0; if (g > 0) for (const [a, b] of LATARNIE) { const r2 = (a - x) ** 2 + (b + y) ** 2 + h * h; if (r2 < 900) { const t = Math.min(1, (900 - r2) / 650); s += h / (r2 * Math.sqrt(r2)) * t * t * (3 - 2 * t); } }
    s *= .72 * g * g * (3 - 2 * g); for (let k = 0; k < 3; k++) o[i + k] = f(K[k] * s); o[i + 3] = f(1);
  } return o;
}
// te same shadery, tylko z przesunięciem obiektu
export const ruchome = (S) => ({ ATLAS_V: zam(zam(S.ATLAS_V, 'vP=position;', 'vP=(modelMatrix*vec4(position,1.)).xyz;'), 'vec4(position,1.); }', 'vec4(vP,1.); }'), SZYBY_V: zam(zam(S.SZYBY_V, 'vP=position;', 'vP=(modelMatrix*vec4(position,1.)).xyz;'), 'viewMatrix*vec4(position,1.); }', 'viewMatrix*vec4(vP,1.); }'), DROBNE_V: zam(zam(S.DROBNE_V, 'length(uCam-p)', 'length(uCam-(modelMatrix*vec4(p,1.)).xyz)'), 'vP=p; vN=n;', 'p=(modelMatrix*vec4(p,1.)).xyz; n=mat3(modelMatrix)*n; vP=p; vN=n;') });

// elewacje: rzut prostokątny z Cycles, kanał alfa wskazuje szyby (osobna skala jasności i odbicie), balustrady to osobna warstwa z przezroczystością
const WIEZA_V = /* glsl */`out vec3 vP; out vec2 vU; void main(){ vP=position; vU=uv; gl_Position=projectionMatrix*viewMatrix*vec4(position,1.); }`;
const WIEZA_F = /* glsl */`in vec3 vP; in vec2 vU; out vec4 o; uniform sampler2D uT,uGas; uniform vec2 uS;
${CIEPLO_G}${WIEZA_GAS[0]}void main(){ vec4 t=texture(uT,vU); float m=clamp((1.-t.a)*2.008,0.,1.); vec3 c=dec(t.rgb,mix(uS.x,uS.y,m)); if(m>.03) c*=${WIEZA_GAS[1]}; c=mix(cieplo(c),c,m);
  if(m>.03){ vec3 n=normalize(cross(dFdx(vP),dFdy(vP))),v=normalize(vP-uCam); if(dot(n,v)>0.) n=-n; n=normalize(n+(h33(floor(vP/1.4))-.5)*.03); float f=.05+.95*pow(clamp(1.-dot(-v,n),0.,1.),5.); c=mix(c,c*(1.-f)+env(vP,reflect(v,n))*f*1.25,m); }
  o=vec4(c,1.); }`;
const BALU_F = /* glsl */`in vec3 vP; in vec2 vU; out vec4 o; uniform sampler2D uT; uniform float uS; ${CIEPLO_G}void main(){ vec4 t=texture(uT,vU); o=vec4(cieplo(dec(t.rgb,uS)),t.a); }`;
// pręty (anteny, maszty, latarnie): nigdy cieńsze niż piksel, wtedy tylko bledną
const PRET_V = /* glsl */`in vec3 aN; in vec3 aC; in float aR; out vec3 vC; out float vA; uniform float uPix; void main(){ float w=length(uCam-position)*uPix*.62; vA=clamp(aR/w*1.15,.05,1.); vC=aC; gl_Position=projectionMatrix*viewMatrix*vec4(position+aN*max(aR,w),1.); }`;
const PRET_F = /* glsl */`in vec3 vC; in float vA; out vec4 o; void main(){ o=vec4(vC,vA); }`;

// wieza_siatka.webp: obraz 1x1 z blokiem RIFF "SIAT" (nagłówek JSON i bufory, całość spakowana)
async function siatki(u8) {
  let p = 12; const d = new DataView(u8.buffer, u8.byteOffset, u8.byteLength); while (String.fromCharCode(...u8.subarray(p, p + 4)) !== 'SIAT') { p += 8 + d.getUint32(p + 4, true); p += p & 1; if (p >= u8.length) throw new Error('wieza_siatka: brak bloku SIAT'); }
  const a = await new Response(new Blob([u8.subarray(p + 8, p + 8 + d.getUint32(p + 4, true))]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer(), n = new DataView(a).getUint32(0, true), J = JSON.parse(new TextDecoder().decode(new Uint8Array(a, 4, n))), G = {};
  for (const [k, [t, o, m, c]] of Object.entries(J.b)) { const T = { int16: Int16Array, uint16: Uint16Array, uint8: Uint8Array, float32: Float32Array }[t], z = new T(a, 4 + n + o, m); if (!c) { G[k] = z; continue; } const w = new T(m), L = m / c; for (let j = 0; j < c; j++) for (let i = 0, s = 0, q = j; i < L; i++, q += c) { w[q] = s + z[j * L + i]; s = w[q]; } G[k] = w; }
  return { J, G };
}

/** Dostawia zabudowę do sceny. */
export async function dobuduj({ M, B, TX, scene, mat, S, obraz, b64 }) {
  const { J, G } = await siatki(b64('u-wieza_siatka')); if (DRUGA) J.kopie = [], J.wejscia = J.wejscia.flatMap((p) => rozstaw(p[0], p[2]).map((f) => { const [x, z] = f(p[0], p[2]); return [x, p[1], z]; })); const [TA, TG, ...TK] = await Promise.all([obraz('u-wieza_atlas'), obraz('u-wieza_gasnie'), ...J.kopie.map((_, i) => obraz('u-wieza_k' + i))]); M.wejscia.push(...J.wejscia);
  const V3 = (a) => new THREE.Vector3(...a), R = ruchome(S), ok = M.siatki.okolica, h = B[ok.h], grunt = (x, z) => { const i = Math.max(0, Math.min(ok.n, Math.round((x - ok.x0) / ok.s * ok.n))), j = Math.max(0, Math.min(ok.n, Math.round((-z - ok.y0) / ok.s * ok.n))); return ok.lo + h[j * (ok.n + 1) + i] / 65535 * (ok.hi - ok.lo); };
  const postaw = (g, m, X) => { const o = g.isMesh ? g : new THREE.Mesh(g, m); if (X) { o.matrixAutoUpdate = false; o.matrix.copy(X); o.matrixWorld.copy(X); o.matrixWorldAutoUpdate = false; } o.renderOrder = 1; scene.add(o); return o; }, BA = (a, n, k) => new THREE.BufferAttribute(a, n, k);
  const macierz = (cx, cz, x, y, z, k) => new THREE.Matrix4().makeTranslation(x, y, z).multiply(new THREE.Matrix4().makeRotationY(k)).multiply(new THREE.Matrix4().makeTranslation(-cx, 0, -cz));
  const czworokaty = (n) => { const I = new Uint32Array(n * 6); for (let i = 0; i < n; i++) I.set([0, 1, 2, 0, 2, 3].map((v) => v + i * 4), i * 6); return BA(I, 1); }, gotowa = (g) => { g.computeBoundingBox(); g.computeBoundingSphere(); return g; };
  const plaska = (p, u, k) => { const g = new THREE.BufferGeometry(); g.setAttribute('position', BA(p, 3)); g.setAttribute('uv', BA(u, 2, k)); g.setIndex(czworokaty(p.length / 12)); return gotowa(g); };
  const drobne = (n, c) => { const m = M.siatki[n], g = new THREE.BufferGeometry(); g.setAttribute('aP', BA(B[m.p], 4)); g.setAttribute('aN', BA(B[m.n], 4, true)); g.setAttribute('aC', c ? BA(c, 3) : BA(B[m.c], 4)); g.setIndex(BA(B[m.i], 1)); g.setDrawRange(0, B[m.i].length); g.boundingBox = new THREE.Box3(V3([m.lo[0], m.lo[2], -m.hi[1]]), V3([m.hi[0], m.hi[2], -m.lo[1]])); g.boundingSphere = g.boundingBox.getBoundingSphere(new THREE.Sphere()); return g; };
  const drMat = (n, sc) => { const m = M.siatki[n]; return mat(R.DROBNE_V, S.DROBNE_F, { uLo: { value: V3(m.lo) }, uHi: { value: V3(m.hi) }, uSc: { value: sc || m.s } }, { side: THREE.DoubleSide, alphaToCoverage: true }); };
  // kopie bloków: siatki wspólne ze źródłem, światło i barwy własne
  const mSz = mat(R.SZYBY_V, S.SZYBY_F, { uT: { value: TX.wnetrza }, uS: { value: M.teksturki.wnetrza.s } }, { side: THREE.DoubleSide }), sp = B[M.siatki.szyby.p];
  J.kopie.forEach((k, i) => {
    if (k.zam) { const m = M.siatki[k.n], d = M.siatki['g_' + k.n]; for (const o of scene.children) { const a = o.geometry?.attributes, u = o.material?.uniforms; if (a?.uv?.array === B[m.u]) { u.uT.value.dispose(); u.uT.value = TK[i]; u.uS.value = k.s; } else if (a?.aC?.array === B[d.c]) { o.geometry.setAttribute('aC', BA(G['c' + i], 3)); u.uSc.value = k.sg; } } return; }   // blok z Osiedla: ta sama siatka, lepsze wypalenie
    const X = macierz(k.cx, k.cz, k.x, k.y, k.z, k.st * Math.PI / 180), n = k.n, g = plaska(B[M.siatki[n].p], B[M.siatki[n].u]), b = g.boundingBox; postaw(g, mat(R.ATLAS_V, S.ATLAS_F, { uT: { value: TK[i] }, uS: { value: k.s } }, { side: THREE.DoubleSide }), X); postaw(drobne('g_' + n, G['c' + i]), drMat('g_' + n, k.sg), X);
    const P = [], UV = [], C = [], q = G['p' + i]; let j = 0; for (let e = 0; e < sp.length; e += 12) if (sp[e] > b.min.x - 1 && sp[e] < b.max.x + 1 && sp[e + 2] > b.min.z - 1 && sp[e + 2] < b.max.z + 1) { P.push(...sp.subarray(e, e + 12)); const c = q[j * 4], x = c % 4, y = c >> 2; UV.push(x + .004, y + .004, x + .996, y + .004, x + .996, y + .996, x + .004, y + .996); for (let v = 0; v < 4; v++) C.push(q[j * 4 + 1], q[j * 4 + 2], q[j * 4 + 3]); j++; }
    if (j * 4 !== q.length) throw new Error('kopia bloku: inna liczba szyb'); const s = plaska(new Float32Array(P), new Float32Array(UV.map((v) => v / 4))); s.setAttribute('aC', BA(new Float32Array(C), 3)); s.setAttribute('aGas', BA(godziny(P, C, i + 1), 1)); s.setAttribute('aCh', BA(choinki(P, C, i + 1), 3)); postaw(s, mSz, X);
  });
  const gd = {}; for (const [n, x, z, st] of DRZEWA) { gd[n] ||= [drobne(n), drMat(n)]; const b = gd[n][0].boundingBox; const X = macierz((b.min.x + b.max.x) / 2, (b.min.z + b.max.z) / 2, x, grunt(x, z), z, st * Math.PI / 180); postaw(...gd[n], X); for (const q of M.siatki[n].wst || []) postaw(wstazka(...q), null, X); }
  // wieżowce
  TG.minFilter = TG.magFilter = THREE.NearestFilter; TG.generateMipmaps = false; TG.anisotropy = 1; TG.needsUpdate = true;
  const m128 = (a) => Float32Array.from(a, (v) => v / 128), wszedzie = (p, uv) => {
    p = m128(p); if (!DRUGA) return [p, uv]; const P = [], K = []; for (let i = 0, j = 0; i < p.length; i += 12, j += 8) for (const f of rozstaw((p[i] + p[i + 6]) / 2, (p[i + 2] + p[i + 8]) / 2, [0, 3, 6, 9].map((e) => [p[i + e], p[i + e + 2]]))) { for (let e = 0; e < 12; e += 3) { const [x, z] = f(p[i + e], p[i + e + 2]); P.push(x, p[i + e + 1], z); } for (let e = 0; e < 8; e++) K.push(uv[j + e]); } return [new Float32Array(P), new uv.constructor(K)];
  }; postaw(plaska(...podmuruj(...wszedzie(G.p, G.u), .95, 2.4).slice(0, 2), true), mat(WIEZA_V, WIEZA_F, { uGas: { value: TG }, uT: { value: TA }, uS: { value: new THREE.Vector2(J.sw, J.sg) } }, { side: THREE.DoubleSide }));
  postaw(plaska(...wszedzie(G.bp, G.bu), true), mat(WIEZA_V, BALU_F, { uT: { value: TA }, uS: { value: J.sp } }, { side: THREE.DoubleSide, transparent: true, depthWrite: false }));
  // anteny, zwody i słupy latarni; światło liczone raz, na wierzchołkach
  const P = [], N = [], C = [], Q = [], I = [], t = V3([0, 0, 0]), a = V3([0, 0, 0]), b = V3([0, 0, 0]), e = V3([0, 0, 0]), DK = [36, 23.8, 13.7];
  const rura = (pp, rr, al, boki) => { const n0 = P.length / 3; pp.forEach((p, i) => { t.set(...pp[Math.min(i + 1, pp.length - 1)]).sub(e.set(...pp[Math.max(i - 1, 0)])).normalize(); a.set(Math.abs(t.y) > .9 ? 1 : 0, Math.abs(t.y) > .9 ? 0 : 1, 0).cross(t).normalize(); b.crossVectors(t, a);
    for (let j = 0; j < boki; j++) { const w = j / boki * Math.PI * 2, n = [0, 1, 2].map((q) => a.getComponent(q) * Math.cos(w) + b.getComponent(q) * Math.sin(w)), E = [.085, .080, .080]; for (const [lx, lz] of LATARNIE) { const l = [lx - p[0], 7.86 - p[1], lz - p[2]], r2 = l[0] ** 2 + l[1] ** 2 + l[2] ** 2 + .15; if (r2 > 1600) continue; const c = Math.max(0, .15 + .85 * (n[0] * l[0] + n[1] * l[1] + n[2] * l[2]) / Math.sqrt(r2)) / r2; for (let q = 0; q < 3; q++) E[q] += DK[q] * c; } P.push(...p); N.push(...n); C.push(al[0] * E[0], al[1] * E[1], al[2] * E[2]); Q.push(rr[i]); } if (i) for (let j = 0; j < boki; j++) { const u = n0 + (i - 1) * boki, v = u + boki, k = (j + 1) % boki; I.push(u + j, v + j, v + k, u + j, v + k, u + k); } }); };
  for (let i = 0; i < G.r.length; i += 8) { const r = G.r.subarray(i, i + 8); for (const f of DRUGA ? rozstaw(r[0], r[2]) : [(x, z) => [x, z]]) rura([0, 3].map((k) => { const [x, z] = f(r[k], r[k + 2]); return [x, r[k + 1], z]; }), [r[6], r[6]], r[7] ? [.10, .09, .085] : [.05, .05, .052], r[6] > .02 ? 6 : 3); }
  LATARNIE.forEach(([x, z], i) => { const k = i * 2.4, dx = Math.cos(k), dz = Math.sin(k), w = (d, y) => [x - dx * d, y, z - dz * d], y = grunt(...[0, 2].map((q) => w(1.5, 0)[q])); rura([w(1.5, y - .4), w(1.5, y + 2.6), w(1.5, y + 5.2), w(1.5, 6.6)], [.135, .115, .095, .08], [.36, .33, .28], 8); rura([w(1.5, 6.5), w(1.47, 7.3), w(1.2, 7.8), w(.75, 8.02), w(.3, 8.04)], [.045, .04, .036, .034, .034], [.24, .23, .21], 6); rura([w(.42, 8.05), w(.36, 8.04), w(-.12, 8.0), w(-.2, 7.99)], [.03, .10, .12, .03], [.30, .30, .28], 7); });
  const g = new THREE.BufferGeometry(); for (const [n, v, k] of [['position', P, 3], ['aN', N, 3], ['aC', C, 3], ['aR', Q, 1]]) g.setAttribute(n, BA(new Float32Array(v), k)); g.setIndex(BA(new Uint32Array(I), 1)); postaw(gotowa(g), mat(PRET_V, PRET_F, {}, { side: THREE.DoubleSide, alphaToCoverage: true }));
}
