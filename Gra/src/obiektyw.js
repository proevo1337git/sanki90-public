// Obiektyw: rozmycie w ruchu (z głębi obrazu, z pominięciem rąk i sanek) oraz śnieg osiadający na szkle.
import * as THREE from 'three';

export const SMUGA_F = /* glsl */`
in vec2 vU; out vec4 o; uniform sampler2D tC,tA; uniform mat4 uRe; uniform float uSt,uAsp; uniform int uIle;
float ign(vec2 p){ return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715)))); }
// 1 = świat, 0 = ręce, sanki, nogi i sznurek (jadą razem z kamerą, więc zostają ostre)
float swiat(vec2 u){ return texture(tA,u).a*smoothstep(.58,.80,lin(texture(tD,u).r)); }
void main(){ vec3 c0=textureLod(tC,vU,0.).rgb; float m=swiat(vU); if(m<.02){ o=vec4(c0,1.); return; }
  vec4 p=uRe*vec4(vec3(vU,texture(tD,vU).r)*2.-1.,1.); vec2 v=p.w>0.?(vU-(p.xy/p.w*.5+.5))*uSt*m:vec2(0.); float L=length(v*vec2(1.,1./uAsp)); v*=min(1.,.055/max(L,1e-5));
  if(L<.0006){ o=vec4(c0,1.); return; }
  vec3 s=c0; float W=1.,j=ign(gl_FragCoord.xy); float N=float(uIle); for(int i=0;i<uIle;i++){ vec2 u=vU+v*((float(i)+j)/N-.5); if(u.x<0.||u.x>1.||u.y<0.||u.y>1.) continue; float w=swiat(u); s+=min(textureLod(tC,u,0.).rgb,24.)*w; W+=w; } o=vec4(s/W,1.); }`;

// ---------------------------------------------------------------- płatki na szkle
const N = 360, aF = new Float32Array(N * 4), aG = new Float32Array(N * 4), P = [];
const V = /* glsl */`precision highp float; in vec3 position; in vec4 aF,aG; out vec2 q; flat out vec4 vG; flat out float vS; uniform float uAsp;
void main(){ q=position.xy*1.5; vG=aG; vS=aF.z; float c=cos(aG.z),s=sin(aG.z); vec2 r=mat2(c,s,-s,c)*q; r.y*=1.+aG.w; gl_Position=aF.w<=0.?vec4(2.,2.,2.,1.):vec4(aF.xy+r*aF.z*vec2(1./uAsp,1.),0.,1.); }`;
const F = /* glsl */`precision highp float; in vec2 q; flat in vec4 vG; flat in float vS; out vec4 o;
float h(vec2 p){ return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); } float vn(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h(i),h(i+vec2(1.,0.)),f.x),mix(h(i+vec2(0.,1.)),h(i+vec2(1.,1.)),f.x),f.y); }
void main(){ float a=atan(q.y,q.x),r=length(q),s=vG.x*40.,me=vG.y; vec2 kr=vec2(cos(a),sin(a)); float R=.66+(1.-me)*(.62*(vn(kr*1.1+s)-.5)+.34*(vn(kr*2.9+s*2.)-.5)); float k=smoothstep(R,R*mix(.12,.45,me),r+.16*(1.-me)*(vn(q*5.+s)-.5)); if(k<=0.) discard;
  float zi=.62+.55*vn(q*3.6+s)*vn(q*8.+s*3.); float bi=k*zi*(1.-smoothstep(.0,.8,me))*.92; o=vec4(bi,-q*k*vS*mix(.5,1.5,me)*(1.-smoothstep(.86,1.,me)),0.); }`;
const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, -1, 0, 1, 1, 0, -1, 1, 0]), 3));
const bF = new THREE.InstancedBufferAttribute(aF, 4), bG = new THREE.InstancedBufferAttribute(aG, 4); g.setAttribute('aF', bF); g.setAttribute('aG', bG); g.instanceCount = N;
export const uAsp = { value: 1.78 }; const m = new THREE.Mesh(g, new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: V, fragmentShader: F, uniforms: { uAsp }, depthTest: false, depthWrite: false, transparent: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor })); m.frustumCulled = false; export const szklo = new THREE.Scene(); szklo.add(m);
const los = (a, b) => a + Math.random() * (b - a); let dlug = 0, gdzie = 0;
export function platek(duzy = 0, wsz = 0) {                       // środek kadru zostaje czystszy niż brzegi, żeby dało się grać
  let x, y, i = 0; do { x = los(-1, 1); y = los(-1, 1); } while (!wsz && Math.random() > .05 + .95 * Math.min(1, ((x * x + y * y) * .62) ** 1.5) && ++i < 20);
  P[gdzie] = { x, y, r: duzy ? los(.05, .14) : .014 + .066 * Math.random() ** 2.2, s: Math.random(), k: los(0, 6.3), t: 0, z: duzy ? los(3, 7) : los(9, 22), w: 0, vy: 0 }; gdzie = (gdzie + 1) % N;
}
/** tempo: ile płatków na sekundę siada na szkle; v: prędkość jazdy (pęd powietrza rozwiewa płatki na boki) */
export function sniegNaSzkle(dt, tempo, v = 0) {
  dlug += tempo * dt; while (dlug > 1) { dlug--; platek(); }
  for (let i = 0; i < N; i++) {
    const p = P[i]; if (!p) { aF[i * 4 + 3] = 0; continue; } p.t += dt * (1 + v * .10); const me = Math.max(0, (p.t / p.z - .45) / .55); if (me >= 1) { P[i] = null; aF[i * 4 + 3] = 0; continue; }
    if (me > .35 && p.r > .014) p.vy += dt * p.r * 1.6; p.y -= p.vy * dt; p.w = Math.min(.35, p.vy * 5); const R = Math.hypot(p.x, p.y) + .05, w = v * v * .0011 * dt * (.4 + me); p.x += p.x / R * w; p.y += p.y / R * w;
    const na = Math.min(1, p.t / .07); aF.set([p.x, p.y, p.r * (.7 + .3 * na), 1], i * 4); aG.set([p.s, me, p.w > .05 ? 0 : p.k, p.w], i * 4);
  } bF.needsUpdate = bG.needsUpdate = true;
}
/** Rękawiczka zgarnia płatki ze szkła wokół punktu (x, y w układzie ekranu -1..1, r w połowach wysokości, asp: proporcje). */
export function zetrzyj(x, y, r, asp) { for (let i = 0; i < N; i++) { const p = P[i]; if (p && Math.hypot((p.x - x) * asp, p.y - y) < r) P[i] = null; } }
/** Resztki dużych płatów po przetarciu topią się szybciej. */
export const roztop = () => { for (const p of P) if (p && p.r > .06) p.t = Math.max(p.t, p.z * .70); };
/** Ile dużych, jeszcze nieroztopionych płat śniegu siedzi na szkle. */
export const zasypane = () => { let n = 0; for (const p of P) if (p && p.r > .082 && p.t / p.z < .6) n++; return n; };
export const czyste = () => { P.length = 0; };
