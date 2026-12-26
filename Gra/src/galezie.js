// Cienkie gałązki jako wstążki zwrócone do kamery (narzedzia/odchudz.py): kilka razy mniej trójkątów niż rurki, a z bliska i z daleka wyglądają tak samo.
// Im dalej od kamery, tym mniej gałązek się rysuje (najpierw znikają najdrobniejsze), a reszta gęstnieje, żeby korona nie zrzedła.
import * as THREE from 'three';
export const GESTE = { value: new THREE.Vector2(26, .16) };          // do ilu metrów rysują się wszystkie i jaka część zostaje najdalej
export const GAL_V = /* glsl */`
in vec4 aP; in vec4 aN; in vec4 aC; in vec4 aD; out vec3 vP; out vec3 vN; out vec3 vC; out float vA; out float vG; out float vR; uniform vec3 uLo,uHi; uniform float uPix,uSc,uWind; uniform vec2 uGest;
void main(){
  vec3 b=mix(uLo,uHi,aP.xyz/65535.),p=(modelMatrix*vec4(b.x,b.z,-b.y,1.)).xyz,t=normalize(mat3(modelMatrix)*aN.xyz+vec3(0.,1e-5,0.)),e=uCam-p; float R=floor(aP.w/256.)/2000.,d=max(length(e),.01); vG=mod(aP.w,256.)/255.; vR=R; e/=d;
  vec3 s=cross(t,e); float sl=length(s); s=sl>.02?s/sl:normalize(cross(t,vec3(.31,.2,.93))); float f=clamp(uGest.x/d,uGest.y,1.),z=aC.w/255.,k=f<1.?smoothstep(f,f*.84,z):1.,g=pow(f,.8),want=d*uPix*.62,W=R/g;
  vA=clamp(W/want*1.15,.06,1.)*k; W=max(W,want)*step(.004,k); float bok=sign(aN.w);
  if(R<.02&&uWind>0.){ float a=(1.-R/.02)*uWind; p+=vec3(sin(uTime*1.3+p.y*.7+p.x*.5),0.,cos(uTime*1.1+p.y*.6))*.012*a*smoothstep(1.,6.,p.y); }
  vec3 c=mix(aD.rgb,aC.rgb,clamp(.5+.55*(s.y*bok*.85+e.y*.55),0.,1.))/255.; vC=c*c*c*uSc; vN=normalize(s*bok*.8+e*.6); vP=p+s*bok*W; gl_Position=projectionMatrix*viewMatrix*vec4(vP,1.); }`;
/** m: opis siatki (m.gal), B: bufory; pudla: [x0, x1, y0, y1], w których gałązek ma nie być; podnies: poprawka wysokości na stoku. Zwraca geometrie kafli. */
export function galezie(m, B, pudla, podnies) {
  const { p, c, l, ch, k } = m.gal, Q = B[p], K = B[c], L = B[l], r = Q.length / 4; for (let i = 0; i < r; i++) for (let j = 0; j < 3; j++) Q[i * 4 + j] *= k[j]; const opis = { ...m }; if (podnies) podnies(opis, Q); const { lo, hi } = opis, sk = [0, 1, 2].map((j) => (hi[j] - lo[j]) / 65535);
  const P = new Uint16Array(r * 8), N = new Int8Array(r * 8), C = new Uint8Array(r * 8), D = new Uint8Array(r * 8), I = new Uint32Array((r - L.length) * 6), kafle = []; let a = 0, g = 0, n = 0;
  for (const ile of ch) {
    const od = n, kon = new Uint32Array(ile), mn = [1e9, 1e9, 1e9], mx = [-1e9, -1e9, -1e9];
    for (let q = 0; q < ile; q++, g++) {
      const w = L[g], z = Math.round(q / ile * 255); let tnij = false;
      for (let i = 0; i < w; i++) {
        const e = a + i, u = e - (i > 0), v = e + (i < w - 1), t = [0, 1, 2].map((j) => (Q[v * 4 + j] - Q[u * 4 + j]) * sk[j]), d = 127 / (Math.hypot(...t) || 1); for (let j = 0; j < 3; j++) { const x = lo[j] + Q[e * 4 + j] * sk[j]; if (x < mn[j]) mn[j] = x; if (x > mx[j]) mx[j] = x; }
        if (pudla) { const x = lo[0] + Q[e * 4] * sk[0], y = lo[1] + Q[e * 4 + 1] * sk[1]; for (const s of pudla) if (x > s[0] && x < s[1] && y > s[2] && y < s[3]) tnij = true; }
        for (let b = 0; b < 2; b++) { const o = (e * 2 + b) * 4; for (let j = 0; j < 4; j++) P[o + j] = Q[e * 4 + j]; N[o] = t[0] * d; N[o + 1] = t[2] * d; N[o + 2] = -t[1] * d; N[o + 3] = b ? 127 : -127; for (let j = 0; j < 3; j++) { C[o + j] = K[e * 6 + j] * 4; D[o + j] = K[e * 6 + 3 + j] * 4; } C[o + 3] = z; }
      }
      if (!tnij) for (let i = 0; i < w - 1; i++) { const o = (a + i) * 2; I[n++] = o; I[n++] = o + 1; I[n++] = o + 2; I[n++] = o + 1; I[n++] = o + 3; I[n++] = o + 2; }
      kon[q] = n; a += w;
    }
    kafle.push({ od, kon, box: new THREE.Box3(new THREE.Vector3(mn[0] - .1, mn[2] - .1, -mx[1] - .1), new THREE.Vector3(mx[0] + .1, mx[2] + .1, .1 - mn[1])) });
  }
  const at = { aP: new THREE.BufferAttribute(P, 4), aN: new THREE.BufferAttribute(N, 4, true), aC: new THREE.BufferAttribute(C, 4), aD: new THREE.BufferAttribute(D, 4) }, ix = new THREE.BufferAttribute(I, 1);
  return { lo, hi, kafle: kafle.map((q) => { const e = new THREE.BufferGeometry(); for (const [i, v] of Object.entries(at)) e.setAttribute(i, v); e.setIndex(ix); e.setDrawRange(q.od, q.kon[q.kon.length - 1] - q.od); e.boundingBox = q.box; e.boundingSphere = q.box.getBoundingSphere(new THREE.Sphere()); e.userData = q; return e; }) };
}
const s0 = new THREE.Vector3();
/** Siatka kafla: przed rysowaniem skraca zakres do tylu gałązek, ile z tej odległości ma sens. */
export function wstazka(g, mt) {
  const o = new THREE.Mesh(g, mt), { od, kon } = g.userData; o.onBeforeRender = (_, __, cam) => { const b = g.boundingSphere, d = s0.copy(b.center).applyMatrix4(o.matrixWorld).distanceTo(cam.position) - b.radius, f = d <= GESTE.value.x ? 1 : Math.max(GESTE.value.y, GESTE.value.x / d); g.setDrawRange(od, kon[Math.min(kon.length - 1, Math.ceil(f * kon.length))] - od); }; o.userData.pelne = () => g.setDrawRange(od, kon[kon.length - 1] - od); return o;
}
