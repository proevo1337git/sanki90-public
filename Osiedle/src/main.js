import * as THREE from 'three';
import * as S from './shadery.js';

const $ = (q) => document.querySelector(q), qs = new URLSearchParams(location.search), HEAD = qs.has('test');
const REDUCE = matchMedia('(prefers-reduced-motion: reduce)').matches;

// ---------------------------------------------------------------- dane
const b64 = (id) => { const e = document.getElementById(id), t = e.textContent.trim(); e.remove(); if (Uint8Array.fromBase64) return Uint8Array.fromBase64(t); const s = atob(t), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u; };
const inflate = async (u8) => new Uint8Array(await new Response(new Blob([u8]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer());
const T = { float32: Float32Array, uint16: Uint16Array, uint32: Uint32Array, int8: Int8Array, uint8: Uint8Array };
const krok = (p, t) => { $('#pasek i').style.scale = `${p} 1`; $('#stan').textContent = t; return new Promise((r) => setTimeout(r, 0)); };

async function dane() {
  await krok(.05, 'Rozpakowuję geometrię');
  const M = JSON.parse(document.getElementById('d-scena').textContent), bin = b64('d-bin'), B = {}, names = Object.entries(M.bufory); let k = 0;
  await Promise.all(names.map(async ([n, m]) => {
    const raw = await inflate(bin.subarray(m.o, m.o + m.n)), a = new T[m.t](raw.buffer); k++;
    if (!m.d) { B[n] = a; return; }
    const c = m.k, L = a.length / c, o = new T[m.t](a.length); for (let j = 0; j < c; j++) { let s = 0; for (let i = 0, p = j * L, q = j; i < L; i++, q += c) { o[q] = s += a[p + i]; s = o[q]; } } B[n] = o;
  }));
  return { M, B };
}

const canvas = $('#kadr'); let gl;
try { gl = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance', alpha: false, stencil: false, depth: false, preserveDrawingBuffer: HEAD }); } catch (e) { $('#stan').textContent = 'Ta przeglądarka nie udostępnia WebGL 2. Otwórz plik w aktualnym Chrome, Edge albo Firefoksie z włączoną akceleracją sprzętową.'; throw e; }
gl.outputColorSpace = THREE.LinearSRGBColorSpace; gl.toneMapping = THREE.NoToneMapping; gl.autoClear = false; gl.info.autoReset = false;
const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(30, 2.39, .12, 600), HF = THREE.HalfFloatType;
const U = { uLampP: { value: [] }, uLampC: { value: [] }, uCam: { value: new THREE.Vector3() }, uTime: { value: 0 }, uPix: { value: .001 }, uGlint: { value: 1 }, uWind: { value: 1 },
  tD: { value: null }, uNF: { value: new THREE.Vector2(.12, 600) }, uFoc: { value: new THREE.Vector3(0, 20, 40) }, uRes: { value: new THREE.Vector2() }, uFpx: { value: 1000 }, uSq: { value: .52 } };
const mat = (v, f, u = {}, o = {}) => new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: S.COMMON + v, fragmentShader: S.COMMON + f, uniforms: { ...U, ...u }, ...o });
const raw = (v, f, u = {}, o = {}) => new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: S.COMMON + v, fragmentShader: S.COMMON + S.DEPTH + f, uniforms: { ...U, ...u }, depthTest: false, depthWrite: false, transparent: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, ...o });
const V3 = (a) => new THREE.Vector3(...a);

let H = null, LAMPY = [];
const wys = (x, z) => { const y = -z, i = (x - H.x0) / H.s * H.n, j = (y - H.y0) / H.s * H.n; if (i < 0 || j < 0 || i >= H.n || j >= H.n) return -.2; const a = i | 0, b = j | 0, f = i - a, g = j - b, w = H.n + 1, q = (p) => H.lo + H.a[p] / 65535 * (H.hi - H.lo); return (q(b * w + a) * (1 - f) + q(b * w + a + 1) * f) * (1 - g) + (q((b + 1) * w + a) * (1 - f) + q((b + 1) * w + a + 1) * f) * g; };

function teren(m, h, tex, s) {
  const n = m.n, w = n + 1, P = new Float32Array(w * w * 3), N = new Int8Array(w * w * 4), st = m.s / n, k = (m.hi - m.lo) / 65535;
  for (let j = 0, i = 0; j < w; j++) for (let q = 0; q < w; q++, i++) {
    P[i * 3] = m.x0 + q * st; P[i * 3 + 1] = m.lo + h[i] * k; P[i * 3 + 2] = -(m.y0 + j * st);
    if (m.dziura) { const x = P[i * 3], y = -P[i * 3 + 2], d = m.dziura; if (x > d[0] - .4 && x < d[2] + .4 && y > d[1] - .4 && y < d[3] + .4) P[i * 3 + 1] -= .22; }
    const dx = (h[q < n ? i + 1 : i] - h[q ? i - 1 : i]) * k / (2 * st), dy = (h[j < n ? i + w : i] - h[j ? i - w : i]) * k / (2 * st), l = 127 / Math.hypot(dx, dy, 1); N[i * 4] = -dx * l; N[i * 4 + 1] = l; N[i * 4 + 2] = dy * l;
  }
  const C = 85, g0 = [];                                        // kafle do odrzucania poza kadrem
  const pa = new THREE.BufferAttribute(P, 3), na = new THREE.BufferAttribute(N, 4, true), mt = mat(S.TEREN_V, S.TEREN_F, { uT: { value: tex }, uS: { value: s }, uTile: { value: new THREE.Vector4(m.x0, m.y0, m.s, 0) }, uDz: { value: new THREE.Vector4(...(m.dziura || [0, 0, 0, 0])) } });
  for (let by = 0; by < n; by += C) for (let bx = 0; bx < n; bx += C) {
    const I = []; for (let j = by; j < Math.min(n, by + C); j++) for (let q = bx; q < Math.min(n, bx + C); q++) { if (m.dziura) { const x = m.x0 + (q + .5) * st, y = m.y0 + (j + .5) * st, d = m.dziura; if (x > d[0] && x < d[2] && y > d[1] && y < d[3]) continue; } const a = j * w + q; I.push(a, a + 1, a + w + 1, a, a + w + 1, a + w); }
    if (!I.length) continue; const g = new THREE.BufferGeometry(); g.setAttribute('position', pa); g.setAttribute('normal', na); g.setIndex(new THREE.BufferAttribute(new Uint32Array(I), 1));
    const e = Math.min(n, by + C), f = Math.min(n, bx + C); g.boundingBox = new THREE.Box3(new THREE.Vector3(m.x0 + bx * st, m.lo, -(m.y0 + e * st)), new THREE.Vector3(m.x0 + f * st, m.hi, -(m.y0 + by * st))); g.boundingSphere = g.boundingBox.getBoundingSphere(new THREE.Sphere()); const o = new THREE.Mesh(g, mt); o.renderOrder = 2; scene.add(o);
  }
}

async function buduj() {
  const { M, B } = await dane(); await krok(.4, 'Wczytuję wypalone światło'); const TX = {}; let k = 0, all = Object.keys(M.teksturki).length;
  for (const n of Object.keys(M.teksturki)) {
    const bm = await createImageBitmap(new Blob([b64('t-' + n)], { type: 'image/webp' }), { imageOrientation: 'flipY', premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
    const t = new THREE.Texture(bm); t.flipY = false; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.anisotropy = Math.min(12, gl.capabilities.getMaxAnisotropy()); t.needsUpdate = true; t.colorSpace = THREE.NoColorSpace; gl.initTexture(t); bm.close?.(); TX[n] = t; await krok(.4 + .45 * ++k / all, 'Wczytuję wypalone światło');
  }
  await krok(.88, 'Ustawiam scenę');
  LAMPY = M.lampy; const q = 1 / (4 * Math.PI ** 2); U.uLampP.value = LAMPY.map((l) => V3(l.p)); U.uLampC.value = LAMPY.map((l) => new THREE.Vector4(l.c[0] * l.P * q, l.c[1] * l.P * q, l.c[2] * l.P * q, l.k === 'uliczna' ? 1 : 0));
  for (const [n, m] of Object.entries(M.siatki)) {
    if (m.typ === 'teren') { if (n === 'teren') H = { ...m, a: B[m.h] }; teren(m, B[m.h], TX[n], M.teksturki[n].s); continue; }
    const g = new THREE.BufferGeometry(); let mt;
    if (m.typ === 'drobne') {
      g.setAttribute('aP', new THREE.BufferAttribute(B[m.p], 4)); g.setAttribute('aN', new THREE.BufferAttribute(B[m.n], 4, true)); g.setAttribute('aC', new THREE.BufferAttribute(B[m.c], 4)); g.setIndex(new THREE.BufferAttribute(B[m.i], 1)); g.setDrawRange(0, B[m.i].length);
      mt = mat(S.DROBNE_V, S.DROBNE_F, { uLo: { value: V3(m.lo) }, uHi: { value: V3(m.hi) }, uSc: { value: m.s } }, { side: THREE.DoubleSide, alphaToCoverage: true });
      const lo = m.lo, hi = m.hi; g.boundingBox = new THREE.Box3(V3([lo[0], lo[2], -hi[1]]), V3([hi[0], hi[2], -lo[1]]));
    } else {
      const p = B[m.p], nq = p.length / 12, I = new Uint32Array(nq * 6); for (let i = 0; i < nq; i++) I.set([0, 1, 2, 0, 2, 3].map((v) => v + i * 4), i * 6);
      g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('uv', new THREE.BufferAttribute(B[m.u], 2)); g.setIndex(new THREE.BufferAttribute(I, 1)); g.computeBoundingBox();
      if (m.typ === 'szyby') { g.setAttribute('aC', new THREE.BufferAttribute(B[m.c], 3)); mt = mat(S.SZYBY_V, S.SZYBY_F, { uT: { value: TX.wnetrza }, uS: { value: M.teksturki.wnetrza.s } }, { side: THREE.DoubleSide }); }
      else mt = mat(S.ATLAS_V, S.ATLAS_F, { uT: { value: TX[n] }, uS: { value: M.teksturki[n].s } }, { side: THREE.DoubleSide });
    }
    g.boundingSphere = g.boundingBox.getBoundingSphere(new THREE.Sphere()); const o = new THREE.Mesh(g, mt); o.renderOrder = m.typ === 'atlas' ? 0 : 1; scene.add(o);
  }
  const sk = new THREE.Mesh(new THREE.SphereGeometry(10, 32, 16), mat(S.NIEBO_V, S.NIEBO_F, {}, { side: THREE.BackSide, depthWrite: false, depthFunc: THREE.LessEqualDepth })); sk.frustumCulled = false; sk.renderOrder = 9; scene.add(sk);
  const sg = new THREE.SphereGeometry(1, 20, 12);
  for (const l of LAMPY) { const c = new THREE.Vector3(...l.c), o = new THREE.Mesh(sg, mat(S.ZAR_V, S.ZAR_F, { uK: { value: c.multiplyScalar(7) } })); o.position.set(...l.p); if (l.k === 'uliczna') { o.scale.set(.23, .05, .09); o.rotation.y = Math.atan2(-l.d[2], l.d[0]); o.position.y += .055; } else o.scale.set(.13, .16, .13); scene.add(o); }
  punkty(M); post(); return M;
}

// ---------------------------------------------------------------- śnieg, światła, duszki
const QUAD = new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, -1, 0, 1, 1, 0, -1, 1, 0]); const fx = new THREE.Scene(), fl = new THREE.Scene(); let sniegi = [], uCamV = { value: new THREE.Vector3() }, uGain = { value: 1 }, uShut = { value: 1 / 60 };
const inst = (n, attrs, m, sc) => { const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(QUAD, 3)); for (const [k, a, s] of attrs) g.setAttribute(k, new THREE.InstancedBufferAttribute(a, s)); g.instanceCount = n; const o = new THREE.Mesh(g, m); o.frustumCulled = false; sc.add(o); return o; };
function punkty(M) {
  let sd = 7; const rnd = () => ((sd = (sd * 48271) % 2147483647) / 2147483647), seeds = (n) => { const a = new Float32Array(n * 4); for (let i = 0; i < a.length; i++) a[i] = rnd(); return a; }, vel = { value: new THREE.Vector3(.38, -.95, .16) };
  const add = (n, box, org) => { const u = { uBox: { value: V3(box) }, uOrg: { value: new THREE.Vector3() }, uVel: vel, uCamV, uGain, uShut }; const o = inst(n, [['aS', seeds(n), 4]], raw(S.SNIEG_V, S.SNIEG_F, u), fx); sniegi.push({ o, n, u, box, org }); };
  add(52000, [22, 13, 22], null); add(16000, [7, 5, 7], null); for (const i of [0, 1, 2, 3]) { const p = LAMPY[i].p, h = p[1] + .6; add(i === 3 ? 7000 : 11000, [11, h, 11], [p[0] - 5.5, p[1] + .9 - h, p[2] - 5.5]); }
  const L = [], K = []; for (const l of LAMPY) { L.push(...l.p); const s = l.k === 'uliczna' ? 150 : 95; K.push(l.c[0] * s, l.c[1] * s, l.c[2] * s, l.k === 'uliczna' ? .16 : .13); } for (const p of M.wejscia) { L.push(...p); K.push(26, 14, 6, .06); }
  // odległe światła miasta między blokami
  for (let i = 0; i < 46; i++) { const a = rnd() * 6.283, r = 120 + rnd() * 130; const w = rnd(); L.push(22 + Math.cos(a) * r, 1.5 + rnd() * 9, 25 + Math.sin(a) * r); const s = 10 + 26 * rnd(); K.push(...(w < .7 ? [s, s * .6, s * .3] : w < .88 ? [s, s * .86, s * .66] : [s * .55, s * .8, s]), .16); }
  inst(L.length / 3, [['aL', new Float32Array(L), 3], ['aK', new Float32Array(K), 4]], raw(S.PUNKT_V, S.PUNKT_F), fx);
  const G = [[-.32, .13, 0, .08], [-.55, .055, 0, .55], [-.78, .22, 1, .62], [-1.05, .34, 0, .70], [-1.28, .10, 0, .30], [-1.55, .62, 1, .02], [.42, .045, 0, .45], [.66, .09, 0, .92], [1.55, .30, 0, .60], [-.16, .32, 2, .10], [-2.0, .95, 0, .66]], gL = [], gK = [], gG = [], str = [.022, .055, .010, .005, .038, .006, .06, .028, .005, .008, .0025];
  LAMPY.slice(0, 6).forEach((l) => G.forEach((g, i) => { gL.push(...l.p); gK.push(l.c[0] * str[i] * 5, l.c[1] * str[i] * 5, l.c[2] * str[i] * 5, .16); gG.push(...g); }));
  inst(gG.length / 4, [['aL', new Float32Array(gL), 3], ['aK', new Float32Array(gK), 4], ['aG', new Float32Array(gG), 4]], raw(S.DUCH_V, S.DUCH_F), fl);
}

// ---------------------------------------------------------------- potok obrazu
const fsG = new THREE.BufferGeometry(); fsG.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3)); const fsS = new THREE.Scene(), fsM = new THREE.Mesh(fsG); fsM.frustumCulled = false; fsS.add(fsM); const fsC = new THREE.Camera();
let P = {}, R = {}, bl = [], sm = [], W = 0, HH = 0;
const full = (f, u, common = true) => new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: S.FS_V, fragmentShader: (common ? S.COMMON : 'precision highp float; precision highp int; precision highp sampler2D;\n') + f, uniforms: u, depthTest: false, depthWrite: false });
const pass = (m, rt) => { fsM.material = m; gl.setRenderTarget(rt); gl.render(fsS, fsC); };
const v2 = () => ({ value: new THREE.Vector2() }), t_ = () => ({ value: null }), f_ = (v) => ({ value: v });
function post() {
  P.mgla = full(S.MGLA_F, { ...U, tC: t_(), uRight: f_(new THREE.Vector3()), uUp: f_(new THREE.Vector3()), uFwd: f_(new THREE.Vector3()), uTan: v2(), uFog: f_(1) }); P.pol = full(S.POL_F, { ...U, tC: t_(), uPx: v2() }); P.dof = full(S.DOF_F, { tC: t_(), uPx: v2(), uMax: f_(10), uSq: U.uSq, uAsp: f_(2.39), uN: f_(110) }, false); P.dofb = full(S.DOFB_F, { tC: t_(), uPx: v2() }, false);
  P.zloz = full(S.ZLOZ_F, { ...U, tC: t_(), tB: t_() }); P.down = full(S.DOWN_F, { tC: t_(), uPx: v2(), uFirst: f_(0) }, false); P.up = full(S.UP_F, { tC: t_(), tB: t_(), uPx: v2(), uW: f_(.6) }, false); P.s0 = full(S.SMUGA0_F, { tC: t_(), uPx: v2() }, false); P.sd = full(S.SMUGAD_F, { tC: t_(), uPx: v2() }, false); P.su = full(S.SMUGAU_F, { tC: t_(), tB: t_(), uPx: v2() }, false);
  P.fin = full(S.FINAL_F, { tC: t_(), tBl: t_(), tHal: t_(), tSm: t_(), tDu: t_(), uRes: U.uRes, uExp: f_(1), uFl: f_(1), uSm: f_(1), uBl: f_(.1), uGr: f_(.05), uCA: f_(.003), uDi: f_(.035), uFade: f_(0), uVig: f_(1), uTime: U.uTime }, false); P.af = full(S.AF_F, { ...U, uP: f_(new THREE.Vector2(.5, .5)) });
}
function cele(w, h) {
  for (const r of [...Object.values(R), ...bl, ...sm]) { r.depthTexture?.dispose(); r.dispose(); } W = w; HH = h; const mk = (a, b, o = {}) => new THREE.WebGLRenderTarget(Math.max(1, a | 0), Math.max(1, b | 0), { type: HF, depthBuffer: false, generateMipmaps: false, ...o });
  const dt = new THREE.DepthTexture(w, h, THREE.FloatType); dt.format = THREE.DepthFormat; R.a = mk(w, h, { samples: Math.min(4, gl.capabilities.maxSamples), depthBuffer: true, depthTexture: dt }); R.b = mk(w, h); R.c = mk(w, h); const a = w >> 1, b = h >> 1; R.h = mk(a, b, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter }); R.d = mk(a, b); R.e = mk(a, b); R.du = mk(w / 3, h / 3); R.af = new THREE.WebGLRenderTarget(1, 1, { type: THREE.FloatType, depthBuffer: false });
  bl = []; for (let i = 1; i < 8; i++) bl.push(mk(w >> i, h >> i)); for (let i = 1; i < 7; i++) bl.push(mk(w >> i, h >> i)); sm = []; for (let i = 0; i < 9; i++) sm.push(mk(w >> (i + 1), h >> 2)); for (let i = 0; i < 8; i++) sm.push(mk(w >> (i + 1), h >> 2)); U.uRes.value.set(w, h);
}
const uz = new THREE.Vector3(), ax = new THREE.Vector3(), ay = new THREE.Vector3();
function rysuj() {
  gl.info.reset(); U.uCam.value.copy(cam.position); const ty = Math.tan(cam.fov * Math.PI / 360), tx = ty * cam.aspect; U.uPix.value = 2 * ty / HH; U.uFpx.value = HH / (2 * ty); const s = O.ostr, fm = ST.mm / 1000; U.uFoc.value.set(fm / ST.f * fm / Math.max(.05, s - fm) / .036 * W / 2, s, W / 26);
  gl.setRenderTarget(R.a); gl.clear(true, true, false); gl.render(scene, cam); U.tD.value = R.a.depthTexture;
  let u = P.mgla.uniforms; u.tC.value = R.a.texture; cam.matrixWorld.extractBasis(ax, ay, uz); u.uRight.value.copy(ax); u.uUp.value.copy(ay); u.uFwd.value.copy(uz).negate(); u.uTan.value.set(tx, ty); u.uFog.value = .55 + .55 * ST.snieg; pass(P.mgla, R.b);
  u = P.pol.uniforms; u.tC.value = R.b.texture; u.uPx.value.set(1 / W, 1 / HH); pass(P.pol, R.h); u = P.dof.uniforms; u.tC.value = R.h.texture; u.uPx.value.set(2 / W, 2 / HH); const K = U.uFoc.value; u.uMax.value = Math.min(K.z * .5, Math.max(1.5, Math.max(K.x, K.x * Math.abs(.6 - s) / .6) * .5)); u.uN.value = JAK.n; pass(P.dof, R.d); u = P.dofb.uniforms; u.tC.value = R.d.texture; u.uPx.value.set(2 / W, 2 / HH); pass(P.dofb, R.e);
  u = P.zloz.uniforms; u.tC.value = R.b.texture; u.tB.value = R.e.texture; pass(P.zloz, R.c);
  const box = sniegi; for (const q of box) { q.o.visible = ST.snieg > .01; q.o.geometry.instanceCount = q.n * Math.min(1, ST.snieg / 1.6); q.org ? q.u.uOrg.value.set(...q.org) : q.u.uOrg.value.copy(cam.position).addScaledVector(uz, -q.box[2] * .36).sub(uv3.set(q.box[0] / 2, q.box[1] / 2, q.box[2] / 2)); }
  gl.setRenderTarget(R.c); gl.render(fx, cam); gl.setRenderTarget(R.du); gl.clear(true, false, false); if (ST.flary > .01) gl.render(fl, cam);
  u = P.down.uniforms; for (let i = 0; i < 7; i++) { const src = i ? bl[i - 1] : R.c; u.tC.value = src.texture; u.uPx.value.set(1 / src.width, 1 / src.height); u.uFirst.value = i ? 0 : 1; pass(P.down, bl[i]); }
  u = P.up.uniforms; for (let i = 5; i >= 0; i--) { const src = i === 5 ? bl[6] : bl[7 + i + 1]; u.tC.value = src.texture; u.tB.value = bl[i].texture; u.uPx.value.set(1 / src.width, 1 / src.height); u.uW.value = .62; pass(P.up, bl[7 + i]); }
  u = P.s0.uniforms; u.tC.value = R.c.texture; u.uPx.value.set(1 / W, 1.3 / HH); pass(P.s0, sm[0]); u = P.sd.uniforms; for (let i = 1; i < 9; i++) { u.tC.value = sm[i - 1].texture; u.uPx.value.set(1 / sm[i - 1].width, 0); pass(P.sd, sm[i]); } u = P.su.uniforms; for (let i = 7; i >= 0; i--) { const src = i === 7 ? sm[8] : sm[9 + i + 1]; u.tC.value = src.texture; u.tB.value = sm[i].texture; u.uPx.value.set(1 / src.width, 0); pass(P.su, sm[9 + i]); }
  u = P.fin.uniforms; u.tC.value = R.c.texture; u.tBl.value = bl[7].texture; u.tHal.value = bl[9].texture; u.tSm.value = sm[9].texture; u.tDu.value = R.du.texture; u.uExp.value = 2 ** ST.eksp * 2.15; u.uFl.value = ST.flary; u.uSm.value = .20 * ST.flary; u.uBl.value = .05 + .05 * ST.flary; u.uGr.value = .055 * ST.ziarno; pass(P.fin, null);
}
const uv3 = new THREE.Vector3(), afb = new Float32Array(4);
const mierz = (x, y) => { P.af.uniforms.uP.value.set(x, y); pass(P.af, R.af); gl.readRenderTargetPixels(R.af, 0, 0, 1, 1, afb); return Math.min(150, Math.max(.45, afb[0])); };

// ---------------------------------------------------------------- kamera
const ST = { mm: 40, f: .7, snieg: 1, flary: 1, eksp: 0, ziarno: 1, auto: true, bary: true }, O = { ostr: 20, cel: 20 }, JAK = { n: 150, sk: 1 };
let KADRY = [], kadr = 0, jazda = !REDUCE, pauza = false, tK = 0; const poz = new THREE.Vector3(), od = { y: 0, p: 0 }, klaw = new Set(), afP = [.5, .5];
const kat = (f) => ({ y: Math.atan2(-f[0], -f[2]), pi: Math.asin(f[1] / Math.hypot(...f)) });
function kadry(M) {
  const c = M.kamery, L = (p, t) => kat([t[0] - p[0], t[1] - p[1], t[2] - p[2]]), n = (x, y, h) => [x, wys(x, -y) + h, -y], w = (nazwa, p, t, mm, f, ost, dr) => ({ nazwa, p, ...L(p, t), mm, f, ost, dr });
  return [{ nazwa: 'Górka', p: c[0].p, ...kat(c[0].f), mm: 29, f: .45, ost: 30, dr: [1.5, .12, -1.6] }, { nazwa: 'Droga', p: c[1].p, ...kat(c[1].f), mm: 27, f: .45, ost: 26, dr: [-1.6, .1, -1] }, { nazwa: 'Brzoza', p: c[3].p, ...kat(c[3].f), mm: 28, f: .3, ost: 19.5, dr: [1.4, 0, -1.2] },
    w('Huśtawka', n(33.0, -3.5, .95), [36.2, 1.9, 24], 35, .4, 4.6, [.5, .05, .3]), w('Pod latarnią', n(35.2, -24.5, 1.5), [40.6, 6.6, 15.6], 40, .8, 11, [.5, .1, -.6]), w('Trawa', n(19.6, -35.2, .34), [26.7, 1.05, 28], 50, .6, 3.1, [.3, .02, -.2]), w('Szczyt', n(21.2, -13.6, 1.55), [42, 3.5, 24.5], 28, .4, 17, [.8, .05, -.5]), w('Śnieg', n(14, -44, 1.6), [37.6, 7.4, 12.6], 75, .9, 5, [.5, .05, -.4])];
}
function ustaw(i, od0 = true) { kadr = i; const k = KADRY[i]; poz.set(...k.p); od.y = k.y; od.p = k.pi; ST.mm = k.mm; ST.f = k.f; ST.auto = !k.ost; afP[0] = afP[1] = .5; O.cel = k.ost || O.cel; if (od0) O.ostr = O.cel; tK = 0; fade = 0; ui(); if (!k.ost) szybkiAF = 3; }
let fade = 0, szybkiAF = 0, tSwob = 0; const kv = new THREE.Vector3(), pp = new THREE.Vector3(), prev = new THREE.Vector3(), eu = new THREE.Euler(0, 0, 0, 'YXZ'), q0 = new THREE.Quaternion();
function kamera(dt, t) {
  const k = KADRY[kadr]; tK += dt; const fast = klaw.has('ShiftLeft') ? 3.2 : 1; kv.set((klaw.has('KeyD') || klaw.has('ArrowRight') ? 1 : 0) - (klaw.has('KeyA') || klaw.has('ArrowLeft') ? 1 : 0), (klaw.has('KeyE') ? 1 : 0) - (klaw.has('KeyQ') ? 1 : 0), (klaw.has('KeyS') || klaw.has('ArrowDown') ? 1 : 0) - (klaw.has('KeyW') || klaw.has('ArrowUp') ? 1 : 0));
  if (kv.lengthSq()) { jazda = false; const y = kv.y; kv.y = 0; kv.applyAxisAngle(uv3.set(0, 1, 0), od.y); kv.y = y; const g0 = wys(poz.x, poz.z); poz.addScaledVector(kv, dt * 2.2 * fast); const g1 = wys(poz.x, poz.z); poz.y += g1 - g0; poz.x = Math.min(56, Math.max(-7, poz.x)); poz.z = Math.min(59, Math.max(1.6, poz.z)); poz.y = Math.min(24, poz.y); }
  poz.y = Math.max(poz.y, wys(poz.x, poz.z) + .22); cam.position.copy(poz); let ry = od.y, rp = od.p;
  if (jazda && k) { const e = Math.min(1, tK / 26), s = (e * e * (3 - 2 * e) - .35); cam.position.x += k.dr[0] * s; cam.position.y += k.dr[1] * s; cam.position.z += k.dr[2] * s; if (tK > 24 && !HEAD) { ustaw((kadr + 1) % KADRY.length); return kamera(0, t); } }
  if (!REDUCE) { const a = ST.mm > 60 ? .0011 : .0019; ry += a * (Math.sin(t * .7) + .5 * Math.sin(t * 1.73 + 1)); rp += a * .8 * (Math.sin(t * .83 + 2) + .5 * Math.sin(t * 1.9)); }
  eu.set(rp, ry, REDUCE ? 0 : .0016 * Math.sin(t * .5)); cam.quaternion.setFromEuler(eu); cam.fov = 2 * Math.atan(18 / ST.mm / cam.aspect) * 180 / Math.PI; cam.updateProjectionMatrix(); cam.updateMatrixWorld(true);
  if (dt > 0) { pp.copy(cam.position).sub(prev).divideScalar(dt); if (pp.length() > 12) pp.set(0, 0, 0); uCamV.value.copy(pp).applyQuaternion(q0.copy(cam.quaternion).invert()); } prev.copy(cam.position);
}

// ---------------------------------------------------------------- interfejs
const fmt = (f) => 'f/' + (f < 1 ? f.toFixed(2) : f < 10 ? f.toFixed(1) : f.toFixed(0)).replace('.', ','); const SUW = [['przyslona', () => Math.log2(ST.f), (v) => { ST.f = 2 ** v; }, () => fmt(ST.f)], ['ogniskowa', () => Math.log2(ST.mm), (v) => { ST.mm = 2 ** v; }, () => Math.round(ST.mm) + ' mm'], ['ostrosc', () => Math.log2(O.cel), (v) => { O.cel = 2 ** v; ST.auto = false; }, () => O.cel.toFixed(O.cel < 10 ? 1 : 0).replace('.', ',') + ' m'], ['snieg', () => ST.snieg, (v) => { ST.snieg = v; }, () => Math.round(ST.snieg * 100) + '%'], ['flary', () => ST.flary, (v) => { ST.flary = v; }, () => Math.round(ST.flary * 100) + '%'], ['ekspozycja', () => ST.eksp, (v) => { ST.eksp = v; }, () => (ST.eksp > 0 ? '+' : ST.eksp < 0 ? '−' : '') + Math.abs(ST.eksp).toFixed(1).replace('.', ',') + ' EV']];
function ui() { for (const [id, g, , f] of SUW) { const e = document.getElementById(id); if (document.activeElement !== e || !e.matches(':active')) e.value = g(); e.nextElementSibling.textContent = f(); } $('#af').setAttribute('aria-pressed', ST.auto); $('#jazda').setAttribute('aria-pressed', jazda); $('#pauza').setAttribute('aria-pressed', pauza); $('#pauza').textContent = pauza ? 'Wznów' : 'Pauza'; document.querySelectorAll('#kadry button').forEach((b, i) => b.setAttribute('aria-current', i === kadr)); }
function sterowanie() {
  KADRY.forEach((k, i) => { const b = document.createElement('button'); b.textContent = k.nazwa; b.onclick = () => ustaw(i); $('#kadry').append(b); });
  for (const [id, , s] of SUW) document.getElementById(id).addEventListener('input', (e) => { s(+e.target.value); ui(); });
  $('#af').onclick = () => { ST.auto = !ST.auto; ui(); }; $('#jazda').onclick = () => { jazda = !jazda; tK = 0; ui(); }; $('#pauza').onclick = () => { pauza = !pauza; ui(); }; $('#format').onclick = () => { ST.bary = !ST.bary; $('#format').setAttribute('aria-pressed', ST.bary); rozmiar(true); }; $('#ukryj').onclick = () => document.body.classList.add('czysto');
  $('#zapis').onclick = () => { rysuj(); canvas.toBlob((b) => { const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = 'osiedle.png'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); }); };
  let dr = null, mv = 0; canvas.addEventListener('pointerdown', (e) => { dr = [e.clientX, e.clientY]; mv = 0; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener('pointermove', (e) => { if (!dr) return; const dx = e.clientX - dr[0], dy = e.clientY - dr[1]; mv += Math.abs(dx) + Math.abs(dy); if (mv < 5) return; const k = cam.fov * Math.PI / 180 / canvas.clientHeight; od.y += dx * k; od.p = Math.min(1.35, Math.max(-1.2, od.p + dy * k)); dr = [e.clientX, e.clientY]; });
  canvas.addEventListener('pointerup', (e) => { if (dr && mv < 5) { if (document.body.classList.contains('czysto')) document.body.classList.remove('czysto'); else { const r = canvas.getBoundingClientRect(); afP[0] = (e.clientX - r.left) / r.width; afP[1] = 1 - (e.clientY - r.top) / r.height; O.cel = mierz(...afP); ST.auto = false; const c = $('#celownik'); c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px'; c.classList.remove('on'); void c.offsetWidth; c.classList.add('on'); ui(); } } dr = null; }); canvas.addEventListener('pointercancel', () => { dr = null; });
  canvas.addEventListener('wheel', (e) => { e.preventDefault(); ST.mm = Math.min(200, Math.max(18, ST.mm * 2 ** (-e.deltaY / 900))); ui(); }, { passive: false });
  addEventListener('keydown', (e) => { if (e.ctrlKey || e.metaKey || e.altKey) return; const inp = e.target.matches?.('input,button'); if (e.code === 'KeyH' || (e.code === 'Escape' && document.body.classList.contains('czysto'))) document.body.classList.toggle('czysto'); else if (e.code === 'Space' && !inp) { e.preventDefault(); pauza = !pauza; ui(); } else if (/^Digit[1-8]$/.test(e.code)) ustaw(+e.code[5] - 1); else if (!(inp && e.code.startsWith('Arrow'))) { klaw.add(e.code); if (e.code.startsWith('Arrow')) e.preventDefault(); } }); addEventListener('keyup', (e) => klaw.delete(e.code)); addEventListener('blur', () => klaw.clear());
  addEventListener('resize', () => rozmiar()); 
}
function rozmiar(force) {
  const vw = innerWidth, vh = innerHeight, asp = ST.bary ? Math.max(vw / vh, 2.39) : vw / vh, cw = vw, ch = Math.round(vw / asp); const pr = Math.max(1.25, Math.min(devicePixelRatio, 2)) * JAK.sk; let w = Math.round(cw * pr), h = Math.round(ch * pr); const mx = 2560; if (w > mx) { h = Math.round(h * mx / w); w = mx; } w &= ~1; h &= ~1; canvas.style.width = cw + 'px'; canvas.style.height = ch + 'px'; if (!force && w === W && h === HH) return; gl.setPixelRatio(1); gl.setSize(w, h, false); cam.aspect = w / h; cele(w, h);
}
// ---------------------------------------------------------------- pętla
let last = 0, czas = 20, akum = 0, klat = 0, lic = 0, okres = 0, dobre = 0, sufit = 1;
function petla(now) {
  if (document.hidden) { last = 0; return; } requestAnimationFrame(petla); const dt = last ? Math.min(.1, (now - last) / 1000) : .016; last = now; klatka(dt); akum += dt; klat++;
  if (akum > 1.6) { const ms = akum / klat * 1000; akum = klat = 0; if (++okres < 3) return; if (ms > 24 && JAK.sk > .4) { sufit = JAK.sk * .97; JAK.sk = Math.max(.4, JAK.sk * (ms > 40 ? .7 : .85)); JAK.n = Math.max(56, JAK.n - 18); dobre = 0; rozmiar(true); } else if (ms < 17.5 && ++dobre > 4 && JAK.sk * 1.15 < sufit) { JAK.sk *= 1.15; dobre = 0; rozmiar(true); } }
}
function klatka(dt) {
  const d = pauza ? 0 : dt; czas += d; U.uTime.value = czas; if (!pauza || klaw.size) kamera(pauza ? dt : d, czas); else kamera(0, czas);
  O.ostr = Math.exp(Math.log(O.ostr) + (Math.log(O.cel) - Math.log(O.ostr)) * (1 - Math.exp(-dt * 3.2))); fade = Math.min(1, fade + dt * 1.1); P.fin.uniforms.uFade.value = REDUCE ? 1 : fade * fade * (3 - 2 * fade); rysuj();
  if (ST.auto && lic++ % (szybkiAF ? 1 : 12) === 0) { O.cel = mierz(...afP); if (szybkiAF) { O.ostr = O.cel; szybkiAF--; } if (!$('#ostrosc').matches(':active')) ui(); }
}
buduj().then(async (M) => {
  KADRY = kadry(M); sterowanie(); rozmiar(true); ustaw(0); await krok(.95, 'Kompiluję shadery'); await gl.compileAsync(scene, cam); klatka(.016); mierz(.5, .5); klatka(.016); mierz(.5, .5); await krok(1, ''); $('#start').classList.add('koniec'); setTimeout(() => $('#start').remove(), 1200);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) { last = 0; requestAnimationFrame(petla); } });
  if (HEAD) { window.T = { ustaw, ST, O, krok: (n = 30, dt = .033) => { for (let i = 0; i < n; i++) klatka(dt); }, poz, od, jazda: (v) => { jazda = v; }, info: () => ({ ...gl.info.render, W, HH }), stop: () => { fade = 1; }, KADRY, gl, U }; } else requestAnimationFrame(petla);
  window.gotowe = true;
}).catch((e) => { console.error(e.stack || e); $('#stan').textContent = 'Nie udało się uruchomić sceny: ' + e.message; });
