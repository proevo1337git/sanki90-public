// Odczyt pliku GLB wklejonego w stronę: tablice, obrazy i kości (bez GLTFLoadera).
import * as THREE from 'three';
import { b64, gl } from './scena.js';
const TY = { 5120: Int8Array, 5121: Uint8Array, 5122: Int16Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array }, ILE = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };
/** { J, acc(i), tex(i), kosci: { nazwy, stawy, rodzice, kolej, idx } }: w spoczynku kości nie mają obrotów, więc wystarczą położenia stawów. */
export function czytaj(id) {
  const b = b64(id), dv = new DataView(b.buffer, b.byteOffset, b.byteLength), n = dv.getUint32(12, true), J = JSON.parse(new TextDecoder().decode(b.subarray(20, 20 + n))), bin = b.byteOffset + 28 + n, N = J.nodes, rodz = {};
  const acc = (i) => { const a = J.accessors[i], w = J.bufferViews[a.bufferView], T = TY[a.componentType], k = ILE[a.type], o = bin + (w.byteOffset || 0) + (a.byteOffset || 0); return { a: new T(b.buffer.slice(o, o + a.count * k * T.BYTES_PER_ELEMENT)), k, n: a.count, norm: !!a.normalized }; };
  const tex = async (i) => { const im = J.images[J.textures[i].source], w = J.bufferViews[im.bufferView], bm = await createImageBitmap(new Blob([new Uint8Array(b.buffer, bin + (w.byteOffset || 0), w.byteLength)], { type: im.mimeType }), { imageOrientation: 'none', premultiplyAlpha: 'none', colorSpaceConversion: 'none' }), t = new THREE.Texture(bm); t.flipY = false; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.anisotropy = 4; t.colorSpace = THREE.NoColorSpace; t.needsUpdate = true; gl.initTexture(t); return t; };
  if (!J.skins) return { J, acc, tex };
  N.forEach((q, i) => (q.children || []).forEach((c) => { rodz[c] = i; })); const jt = J.skins[0].joints, glob = (i) => { const t = N[i].translation || [0, 0, 0], r = rodz[i]; if (r === undefined) return t; const g = glob(r); return [g[0] + t[0], g[1] + t[1], g[2] + t[2]]; };
  const nazwy = jt.map((i) => N[i].name), stawy = jt.map((i) => new THREE.Vector3(...glob(i))), rodzice = jt.map((i) => jt.indexOf(rodz[i])), kolej = [], idx = Object.fromEntries(nazwy.map((q, i) => [q, i])), doda = (i) => { if (kolej.includes(i)) return; if (rodzice[i] >= 0) doda(rodzice[i]); kolej.push(i); }; nazwy.forEach((_, i) => doda(i));
  return { J, acc, tex, kosci: { nazwy, stawy, rodzice, kolej, idx } };
}
/** Sztywny model z jednym materiałem: { czesci: { nazwa: { p: położenie, g: [geometrie], dz: [nazwy dzieci] } }, u: { uT, uNm, uSz } }. */
export async function statyczny(id) {
  const G = czytaj(id), czesci = {}, M = G.J.materials[G.J.meshes[0].primitives[0].material], t = async (i) => ({ value: await G.tex(i.index) });
  for (const q of G.J.nodes) if (q.mesh !== undefined) czesci[q.name] = { p: q.translation || [0, 0, 0], dz: (q.children || []).map((i) => G.J.nodes[i].name), g: G.J.meshes[q.mesh].primitives.map((p) => { const g = new THREE.BufferGeometry(); for (const [n, i] of [['position', p.attributes.POSITION], ['normal', p.attributes.NORMAL], ['uv', p.attributes.TEXCOORD_0]]) { const c = G.acc(i); g.setAttribute(n, new THREE.BufferAttribute(c.a, c.k, c.norm)); } g.setIndex(new THREE.BufferAttribute(G.acc(p.indices).a, 1)); return g; }) };
  return { czesci, u: { uT: await t(M.pbrMetallicRoughness.baseColorTexture), uNm: await t(M.normalTexture), uSz: await t(M.pbrMetallicRoughness.metallicRoughnessTexture) } };
}
