// Graffiti na ścianach bloków: farba z kanałem alfa (dane/graf_*.webp, robi je narzedzia/graffiti.py).
// Mnoży kolor ściany przez stosunek barwy farby do barwy tynku, więc przejmuje wypalone światło, cienie i brud ze ściany.
import * as THREE from 'three';
import { M2 } from './mapa2.js';
const V = /* glsl */`out vec2 vU; out vec3 vP; void main(){ vP=position; vU=uv; gl_Position=projectionMatrix*viewMatrix*vec4(position,1.); }`;
const F = /* glsl */`in vec2 vU; in vec3 vP; out vec4 o; uniform sampler2D uT; uniform vec3 uTynk; uniform float uMoc;
void main(){ vec4 t=texture(uT,vU); vec3 f=pow(t.rgb,vec3(2.2)); float a=t.a*uMoc; o=vec4(mix(vec3(1.),f/uTynk,a),1.); }`;
// [obraz, środek x, y, z, szerokość, kierunek ściany (0: +z, 1: +x, 2: -z, 3: -x), siła]
const NAPISY = DRUGA ? M2.NAPISY : [
  ['super', 33.95, 1.59, 0, 5.2, 0, 1],                            // pod oknami obok klatki, naprzeciw górki
  ['pany', 14.62, 1.6, 0, 1.25, 0, 1],                             // wąski pas ściany obok drugiej klatki
  ['mural', 43.5, 3.05, -5.1, 6.6, 1, 1],                          // szczyt bloku przy parkingu
  ['pany', 57.2, 2.15, 40.1, 1.8, 3, 1],                           // blok po prawej, między oknami
  ['super', 62.45, 1.95, 44.8, 9.3, 0, 1],                       // pusta ściana szczytowa
  ['pany', 1.7, 2.45, -5.2, 4.2, 3, 1], ['super', -6.25, 2.0, -14, 9.2, 0, 1],
];
export async function maluj({ scene, mat, obraz }) {
  const TX = {}; await Promise.all([...new Set(NAPISY.map((n) => n[0]))].map(async (n) => { TX[n] = await obraz('u-graf_' + n); }));
  for (const [n, x, y, z, sz, k, moc] of NAPISY) {
    const w = TX[n].image.width, h = TX[n].image.height, a = sz / 2, b = a * h / w, c = [1, 0, -1, 0][k], s = [0, 1, 0, -1][k], e = .012, q = (u, v) => [x + u * c + e * s, y + v, z - u * s + e * c];
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([q(-a, -b), q(a, -b), q(a, b), q(-a, b)].flat()), 3)); g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array([0, 0, 1, 0, 1, 1, 0, 1]), 2)); g.setIndex([0, 1, 2, 0, 2, 3]);
    const o = new THREE.Mesh(g, mat(V, F, { uT: { value: TX[n] }, uTynk: { value: new THREE.Vector3(.215, .172, .118) }, uMoc: { value: moc } }, { transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4, blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.DstColorFactor, blendDst: THREE.ZeroFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor })); scene.add(o);
  }
}
