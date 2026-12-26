// Rozpakowywanie danych z narzedzia/odchudz.py i odchudz_reszta.py: kolumna po kolumnie, w kolumnie najpierw młodsze bajty; d: różnice z zygzakiem, q: krok zaokrąglonych liczb zmiennoprzecinkowych.
const T = { float32: Float32Array, uint16: Uint16Array, uint32: Uint32Array, int8: Int8Array, uint8: Uint8Array };
export const inflate = async (u8) => new Uint8Array(await new Response(new Blob([u8]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer());
export const kolumny = (raw, m) => {
  const s = T[m.t].BYTES_PER_ELEMENT, N = raw.length / s, c = m.k, L = N / c, o = new (s === 1 ? Uint8Array : s === 2 ? Uint16Array : Uint32Array)(N);
  for (let j = 0; j < c; j++) { const b = j * L * s; let v = 0; for (let i = 0, q = j; i < L; i++, q += c) { let e = raw[b + i]; if (s > 1) e |= raw[b + L + i] << 8; if (s > 2) e |= raw[b + 2 * L + i] << 16 | raw[b + 3 * L + i] << 24; o[q] = m.d ? (v = v + (e >>> 1 ^ -(e & 1)) | 0) : e; } }
  return m.q ? Float32Array.from(new Int32Array(o.buffer), (v) => v * m.q) : new T[m.t](o.buffer);
};
/** Odtwarza ze skrzynki zwykły plik (GLB albo bufory aut). */
export async function otworz(u8) {
  const n = new DataView(u8.buffer, u8.byteOffset).getUint32(0, true), J = JSON.parse(new TextDecoder().decode(u8.subarray(4, 4 + n))), wy = new Uint8Array(J.n);
  await Promise.all(J.s.map(async (m) => { const z = u8.subarray(4 + n + m.z, 4 + n + m.z + m.n); if (m.r) { wy.set(z, m.o); return; } const a = kolumny(await inflate(z), m); wy.set(new Uint8Array(a.buffer), m.o); })); return wy;
}
