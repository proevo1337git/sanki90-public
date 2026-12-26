// Barwa latarń. Jedna liczba na całą grę: mnożnik RGB względem barwy, z jaką scena była wypalana w Blenderze.
export const CIEP = [1.09, .915, .71];
export const ciepla = (c) => c.map((v, i) => v * CIEP[i]);
const PROG = .05;                                                 // poniżej tej jasności świeci już tylko niebo i ono zostaje chłodne
/** Wypalone światło: im jaśniej, tym większy udział latarń, więc tym mocniej dostaje nową barwę. */
export const CIEPLO_G = `vec3 cieplo(vec3 c){ float L=max(c.r,max(c.g,c.b)); return c*mix(vec3(1.),vec3(${CIEP.map((v) => v.toFixed(3)).join(',')}),L/(L+${PROG})); }\n`;
export function cieplo(o) { const L = Math.max(o[0], o[1], o[2]), w = L / (L + PROG); for (let i = 0; i < 3; i++) o[i] *= 1 + (CIEP[i] - 1) * w; return o; }
/** f0: shader sprzed łatek, f: po łatkach */
export function zCieplo(f0, f, S) {
  const z = (a, b) => { if (!f.includes(a)) console.warn('cieplo: brak miejsca', a); return CIEPLO_G + f.replace(a, b); };
  if (f0 === S.TEREN_F) return z('dec(texture(uT,poza(vU)).rgb,uS)', 'cieplo(dec(texture(uT,poza(vU)).rgb,uS))');
  if (f0 === S.ATLAS_F) return z('dec(texture(uT,vU).rgb,uS)', 'cieplo(dec(texture(uT,vU).rgb,uS))');
  if (f0 === S.DROBNE_F || f0 === S.KORA_F || (DRUGA && f0 === S.BRAM_F)) return z('vec3 c=vC;', 'vec3 c=cieplo(vC);');
  return f;
}
