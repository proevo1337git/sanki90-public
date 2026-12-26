// Fizyka zjazdu i przeszkody. Układ: x = wschód, z = południe, y = góra; metry, sekundy.
import { M2, lod } from './mapa2.js';
export const G = 9.81, OCZY = 1.24, SIED = .83;
const obr = (x, y, d) => { const a = d * Math.PI / 180; return [x * Math.cos(a) - y * Math.sin(a), x * Math.sin(a) + y * Math.cos(a)]; };
export const KOLA = [], PUDLA = [];                               // {x,z,r,t} oraz {x,z,hx,hz,c,s,t}
const kolo = (t, x, y, r) => KOLA.push({ x, z: -y, r, t }), pudlo = (t, x, y, hx, hy, a = 0) => { const q = -a * Math.PI / 180; PUDLA.push({ x, z: -y, hx, hz: hy, c: Math.cos(q), s: Math.sin(q), t }); };
if (DRUGA) { for (const [t, x, y, r] of M2.J.kola) kolo(t, x, y, r); for (const p of M2.J.pudla) pudlo(...p); } else {
for (const [x, y, r] of [[17.4, -4.5, .2], [8.8, -33, .2], [4.3, -25.8, .28], [-7, -24, .28], [-2.1, -4.2, .25], [52.4, 1.8, .3], [39, -3.9, .2], [.5, -8.5, .18]]) kolo('drzewo', x, y, r);
for (const [x, y, r] of [[39.7, -15.6, .12], [40.3, -34.5, .12], [25, -58.5, .12], [50.6, -1.2, .12], [20.4, -5.6, .1], [9.7, -5.7, .22], [44.2, -5, .22]]) kolo('slup', x, y, r);
for (const [x, y, r] of [[1.2, -10.6, .35], [5.1, -24.4, .35], [22.4, -4.9, .7], [25.3, -3, .45], [56, -36, .7]]) kolo('krzak', x, y, r);
// podwórko dookoła: drzewa, latarnie i drugi placyk
for (const [x, y, r] of [[-16, -9, .24], [-19, -20, .26], [-34, -26, .25], [-42, -8, .18], [-30, -52, .25], [-6, -62, .23], [28, -76, .25], [56, -70, .23], [6, -70, .18]]) kolo('drzewo', x, y, r);
for (const [x, y, r] of [[-12.4, -.5, .1], [-30, -12, .1], [-38, -34, .12], [12, -72, .12], [-15.5, -83.5, .13], [-40.9, -86, .13], [72.6, -65.5, .13]]) kolo('slup', x, y, r);
for (const a of [0, 3.1]) for (const b of [0, 2.2]) { const [x, y] = obr(a, b, 20); kolo('trzepak', -14 + x, -26 + y, .05); }
for (const a of [-1.62, 1.62]) for (const b of [-.85, .85]) { const [x, y] = obr(a, b, 80); kolo('slup', -9.5 + x, -11.5 + y, .05); }
pudlo('lawka', -12, -15, .95, .3, 80);
for (const a of [0, 3.1]) for (const b of [0, 2.2]) { const [x, y] = obr(a, b, -17); kolo('trzepak', 31.6 + x, -21.9 + y, .05); }
for (const a of [-1.62, 1.62]) for (const b of [-.85, .85]) { const [x, y] = obr(a, b, 3); kolo('slup', 34.6 + x, -7.8 + y, .05); }
pudlo('slup', 38.4, -12.7, 1.0, .85, 4); pudlo('lawka', 26.2, -5.2, .95, .3); pudlo('lawka', -4.5, -14, .3, .95);
for (const [x, y, L] of [[48.4, -2.6, 3.05], [48.5, -10.6, 4.22], [48.45, -15.9, 4.27], [48.6, -24.6, 4.22], [48.5, -29.6, 3.05]]) pudlo('auto', x, y, .80, L / 2);
for (const [a, b] of [[2.2, 7.6], [14.6, 16.6], [18.4, 20.8], [23.2, 28], [32.2, 35.6], [36.4, 38.2], [40.2, 43.4]]) pudlo('zywoplot', (a + b) / 2, -2, (b - a) / 2, .42);
pudlo('zywoplot', 54.6, -11, .5, 6); pudlo('zywoplot', 54.6, -23.7, .5, 3.3); pudlo('zywoplot', -7, -14.5, .45, 5.5); pudlo('mur', 22.6, 2, 20.9, 2.2); pudlo('mur', 62.7, -24, 5.5, 22);
}
// granice: na wschodzie x1 wzdłuż bloku, a za jego szczytem (z > zw) dalej, do x2
export const SWIAT = DRUGA ? M2.SWIAT : { x0: -56, x1: 56.9, x2: 74, zw: 46.6, z0: .6, z1: 93 };

// na skraju osiedla leży głęboki, nieruszony śnieg: ostatnie metry łagodnie wyhamowują sanki, zanim dojadą do granicy; pod Wielorybem, gdzie sanki są dużo szybsze, na dole stoku ma 16 m zamiast 7
const skraj = (x, z) => { const W = SWIAT, t = Math.max(0, Math.min(1, 1 - (DRUGA ? Math.min(x - W.x0, W.x2 - x, (W.z1 - z) * 7 / 16, z - W.z0) : Math.min(x - W.x0, W.x2 - x, W.z1 - z, x > 67 ? z - W.zw : 9, x < 1 ? z - W.z0 : 9)) / 7)); return .34 * t * (2 - t); };
// najgłębsza kolizja koła (x,z,r): {nx,nz,g,t} albo null
export function kolizja(x, z, r, prog = 0) {
  let b = null; const daj = (nx, nz, g, t, k) => { if (g > prog && (!b || g > b.g)) b = { nx, nz, g, t, k }; };
  for (const k of KOLA) { const dx = x - k.x, dz = z - k.z, R = r + k.r; if (Math.abs(dx) > R || Math.abs(dz) > R) continue; const d = Math.hypot(dx, dz) || 1e-4; if (d < R) daj(dx / d, dz / d, R - d, k.t, k); }
  for (const k of PUDLA) { const dx = x - k.x, dz = z - k.z, u = dx * k.c + dz * k.s, v = -dx * k.s + dz * k.c, cu = Math.max(-k.hx, Math.min(k.hx, u)), cv = Math.max(-k.hz, Math.min(k.hz, v)); let nu = u - cu, nv = v - cv, d = Math.hypot(nu, nv), g; if (d > r) continue; if (d < 1e-5) { const pu = k.hx - Math.abs(u), pv = k.hz - Math.abs(v); if (pu < pv) { nu = Math.sign(u) || 1; nv = 0; g = pu + r; } else { nu = 0; nv = Math.sign(v) || 1; g = pv + r; } } else { nu /= d; nv /= d; g = r - d; } daj(nu * k.c - nv * k.s, nu * k.s + nv * k.c, g, k.t); }
  const W = SWIAT; if (x < W.x0) daj(1, 0, W.x0 - x + .01, 'kraniec'); if (x > W.x2) daj(-1, 0, x - W.x2 + .01, 'kraniec'); if (x > W.x1 && z < W.zw) x - W.x1 < W.zw - z ? daj(-1, 0, x - W.x1 + .01, 'kraniec') : daj(0, 1, W.zw - z + .01, 'kraniec'); if (z < W.z0) daj(0, 1, W.z0 - z + .01, !DRUGA && x > 1 && x < 44 ? 'mur' : 'kraniec'); if (z > W.z1) daj(0, -1, z - W.z1 + .01, 'kraniec');
  return b;
}

// tarcie z jasności i trawiastości podłoża; sciezka = ubicie przez własne wcześniejsze przejazdy (0..1)
export function tarcie(L, trawa, ubite = 0) {
  if (trawa > .06) return { mu: .07 + .16 * Math.min(1, trawa * 1.6), t: 'trawa' };
  if (L < .30) return { mu: .085 + .40 * (.30 - L), t: 'droga' };
  const s = Math.max(0, Math.min(1, (.80 - L) / .22)); let mu = .067 - .033 * s; mu -= (mu - .034) * ubite * .8; return { mu, t: s > .5 || ubite > .5 ? 'tor' : 'snieg' };
}

export class Sanki {
  constructor(wys, naw) { Object.assign(this, { wys, naw, x: 0, z: 0, y: 0, vx: 0, vz: 0, vy: 0, kurs: 0, pochyl: 0, przechyl: 0, lot: false, tLot: 0, mu: .05, teren: 'snieg', skret: 0, hamulec: 0, poslizg: 0, wir: 0, ladowanie: 0, zdarzenie: null }); }
  // cztery punkty płóz; przód to -z obrócone o kurs
  podloze() {
    const c = Math.cos(this.kurs), s = Math.sin(this.kurs), w = (a, b) => this.wys(this.x + a * c + b * s, this.z - a * s + b * c), L = this.jab ? .22 : .34, B = this.jab ? .15 : this.nar ? .22 : .167;
    const pl = (w(-B, -L) + w(-B, -L * .5)) / 2, pp = (w(B, -L) + w(B, -L * .5)) / 2, tl = (w(-B, L) + w(-B, L * .5)) / 2, tp = (w(B, L) + w(B, L * .5)) / 2; return { y: (pl + pp + tl + tp) / 4, gp: ((pl + pp) - (tl + tp)) / 2 / (1.5 * L), gb: ((pp + tp) - (pl + tl)) / 2 / (2 * B) };
  }
  ustaw(x, z, kurs, v = 0) { this.x = x; this.z = z; this.kurs = kurs; this.vx = -Math.sin(kurs) * v; this.vz = -Math.cos(kurs) * v; this.vy = 0; this.lot = false; this.odb = this.skok = null; this.vyS = undefined; this.lod = this.chw = this.wir = 0; const p = this.podloze(); this.y = p.y; this.pochyl = Math.atan(p.gp); this.przechyl = Math.atan(p.gb); this.wPoch = this.wPrz = 0; }
  get v() { return Math.hypot(this.vx, this.vz); }
  // skret -1..1 (lewo ujemny), hamulec 0..1, pchniecie m/s2
  krok(dt, skret, hamulec, pchniecie = 0) {
    const n = Math.max(1, Math.ceil(dt / .006)); dt /= n; this.zdarzenie = null; this.ladowanie = 0; this.skok = null;
    for (let i = 0; i < n && !this.zdarzenie; i++) this.mini(dt, skret, hamulec, pchniecie);
  }
  mini(dt, skret, hamulec, pchniecie) {
    const J = this.jab; this.skret += (skret - this.skret) * Math.min(1, dt * (J ? 4.5 : 7)); this.hamulec += (hamulec - this.hamulec) * Math.min(1, dt * 9); const p = this.podloze(), s = Math.sin(this.kurs), c = Math.cos(this.kurs); let fx = -s, fz = -c, rx = c, rz = -s, vf = this.vx * fx + this.vz * fz, vb = this.vx * rx + this.vz * rz;
    if (this.lot) { this.vy -= G * dt; this.y += this.vy * dt; this.tLot += dt; this.kurs -= (this.skret * .25 + this.wir) * dt; if (this.y <= p.y) { this.ladowanie = Math.max(this.ladowanie, Math.min(1, (this.vyTer(p, vf, vb) - this.vy) / 4.8)); this.lot = false; this.y = p.y;
        // na pochyłości część opadania zamienia się w jazdę wzdłuż stoku
        const zysk = Math.max(0, (vf + this.vy * p.gp) / (1 + p.gp * p.gp) - vf) * .8 * Math.sign(vf); vf += zysk; this.vx += fx * zysk; this.vz += fz * zysk; this.vyS = this.vy = this.vyTer(p, vf, vb); if (this.odb) this.skok = { t: this.tLot, m: Math.hypot(this.x - this.odb.x, this.z - this.odb.z) }; this.odb = null; } }
    else {
      const N = this.naw(this.x, this.z), t = tarcie(N.L, N.g, N.u); this.mu = t.mu; this.teren = t.t; const L = DRUGA ? this.lodowisko(dt) : 0; if (this.zdarzenie) return; if (this.wir) return this.baczek(dt, p, t, L, vf, vb, fx, fz, rx, rz), this.ruch(dt, p); const nk = 1 / (1 + p.gp * p.gp + p.gb * p.gb), v = Math.abs(vf);
      let af = -G * p.gp * nk * (1 + .98 * L), ab = -G * p.gb * nk; const mu = (t.mu + (.008 - t.mu) * L) + (J ? .002 * (1 - L) : 0) + skraj(this.x, this.z) + .045 * Math.abs(this.skret) * Math.min(1, v / 3) + (this.brz ? .23 : J ? .30 : .33) * this.hamulec * (1 - .78 * L), op = (mu * G * Math.sqrt(nk) * (this.brz ? .95 : 1) + (this.brz ? .0050 : .0070) * (1 - .85 * L) * v * v + (DRUGA && this.z > 100 ? .0090 * (1 - L) * Math.min(1, (this.z - 100) / 30) * v * v : 0)) * dt; vf += (af + pchniecie) * dt; vf = Math.abs(vf) < op && Math.abs(af) < mu * G ? 0 : vf - Math.sign(vf) * op;
      // płozy trzymają kierunek: ruch w bok szybko gaśnie, część idzie w skręt; gładki spód jabłuszka niesie bokiem i łatwo się obraca
      this.poslizg = Math.abs(vb); const dvb = vb * Math.min(1, dt * (J ? 2.7 : 7.5)); vb += ab * dt * .55 - dvb; vf -= Math.sign(vf) * Math.min(Math.abs(vf), Math.abs(dvb) * (J ? .04 : .10));
      const om = this.skret * (this.brz ? 1.08 : J ? 1.55 : this.nar ? 1.60 : 1.35) * Math.min(1, v / 1.6) / (1 + v * .085) + ab * (J ? .10 : .055) * Math.min(1, v / 1.5); this.kurs -= om * dt;
      this.vx = fx * vf + rx * vb; this.vz = fz * vf + rz * vb; const vt = this.vyTer(p, vf, vb), y1 = this.y + (this.vy - G * dt) * dt;
      // płozy odrywają się, gdy śnieg ucieka szybciej, niż opada tor swobodny; do 3,5 cm to jeszcze tylko odciążenie, dalej lot. Prędkość wybicia jest wygładzona, żeby drobne nierówności nie podrzucały sanek
      this.vyS = (this.vyS ?? vt) + (vt - (this.vyS ?? vt)) * Math.min(1, dt * 22); if (y1 > p.y && v > .6) { this.odb ??= { x: this.x, z: this.z, t: 0 }; this.odb.t += dt; this.y = y1; this.vy -= G * dt; if (y1 > p.y + .035) { this.lot = true; this.tLot = this.odb.t; } } else { this.y = p.y; this.vy = Math.min(vt, this.vyS); this.odb = null; }
    }
    this.ruch(dt, p);
  }
  // jabłuszko rozkręcone na lodzie: sunie tam, dokąd niosą je pęd i stok, i kręci się wokół własnej osi; na śniegu szybko przestaje i ustawia się przodem do jazdy
  baczek(dt, p, t, L, vf, vb, fx, fz, rx, rz) {
    const nk = 1 / (1 + p.gp * p.gp + p.gb * p.gb), F = -G * nk * (1 + .75 * L) * dt; vf += p.gp * F; vb += p.gb * F; const v = Math.hypot(vf, vb), op = ((t.mu + (.010 - t.mu) * L + skraj(this.x, this.z) + .25 * this.hamulec * (1 - .78 * L)) * G * Math.sqrt(nk) + .0070 * (1 - .8 * L) * v * v) * dt, k = v > op ? 1 - op / v : 0; vf *= k; vb *= k; this.poslizg = Math.abs(vb);
    this.vx = fx * vf + rx * vb; this.vz = fz * vf + rz * vb; this.wir += (this.skret * 1.6 * L - this.wir * (.38 + 1.9 * (1 - L) + .5 * this.hamulec)) * dt; this.kurs -= this.wir * dt;
    let d = Math.atan2(-this.vx, -this.vz) - this.kurs; d = Math.atan2(Math.sin(d), Math.cos(d)); const w = Math.abs(this.wir), a = Math.max(0, 1 - w / 1.5); this.kurs += d * Math.min(1, dt * 3.2 * a * a); if (w < .9 && Math.abs(d) < .14 || v < .5) { this.wir = 0; this.chw = 0; }
    const vt = this.vyTer(p, vf, vb), y1 = this.y + (this.vy - G * dt) * dt; this.vyS = (this.vyS ?? vt) + (vt - (this.vyS ?? vt)) * Math.min(1, dt * 22); if (y1 > p.y && v > .6) { this.odb ??= { x: this.x, z: this.z, t: 0 }; this.odb.t += dt; this.y = y1; this.vy -= G * dt; if (y1 > p.y + .035) { this.lot = true; this.tLot = this.odb.t; } } else { this.y = p.y; this.vy = Math.min(vt, this.vyS); this.odb = null; }
  }
  ruch(dt, p) {
    this.x += this.vx * dt; this.z += this.vz * dt;
    const gl = (a, cel, w, f) => { this[w] = (this[w] || 0) + ((cel - this[a]) * f * f - this[w] * 1.3 * f) * dt; this[a] += this[w] * dt; }; gl('pochyl', this.lot ? Math.atan(this.vy / Math.max(1.5, this.v)) * .55 : Math.atan(p.gp), 'wPoch', this.lot ? 5 : 16); gl('przechyl', Math.atan(p.gb), 'wPrz', 16);
    // zderzaki: przód i środek
    for (const o of [.42, -.1]) {
      const k = kolizja(this.x - Math.sin(this.kurs) * o, this.z - Math.cos(this.kurs) * o, .215); if (!k) continue;
      // bałwan się rozsypuje, a sanki jadą dalej, tylko wolniej
      if (k.t === 'balwan' && this.v > 1.7) { this.rozbite = { vx: this.vx, vz: this.vz }; k.k.x = k.k.z = 999; this.vx *= .72; this.vz *= .72; continue; }
      const vn = this.vx * k.nx + this.vz * k.nz, v = this.v; this.x += k.nx * k.g; this.z += k.nz * k.g;
      // granica Górki Wieloryb jest niewidoczna, więc tylko zatrzymuje sanki, bez wywrotki
      if (DRUGA && k.t === 'kraniec') { if (vn < 0) { this.vx = this.vz = 0; this.otarcie = -vn; } continue; }
      if (vn < 0) { const cz = -vn / Math.max(v, .01); if (v > 1.7 && (cz > .42 || k.t === 'zywoplot' || k.t === 'krzak')) { this.zdarzenie = { t: k.t, v, sila: -vn, nx: k.nx, nz: k.nz }; return; } this.vx -= k.nx * vn * 1.15; this.vz -= k.nz * vn * 1.15; const kv = Math.atan2(-this.vx, -this.vz); if (v > .8) { let d = kv - this.kurs; d = Math.atan2(Math.sin(d), Math.cos(d)); this.kurs += d * .5; } this.otarcie = -vn; }
    }
  }
  // lód: sanki niosą jak szalone, ale każdy skręt narasta w zachwianie, a zachwianie powyżej 1 to upadek (na jabłuszku: kręcenie się w kółko, patrz baczek)
  lodowisko(dt) {
    const L = lod(this.x, this.z), v = this.v, bylo = this.lod || 0; this.lod = L; if (L > .5) this.teren = 'lod'; if (this.wir) return L; let c = this.chw || 0;
    c += L * Math.abs(this.skret) * Math.max(0, v - 3.5) * .56 * dt - c * 1.1 * dt; if (bylo > .5 && L <= .5 && v > 8 && Math.abs(this.x - M2.J.lod.x) > .8) c += .10 + .022 * v; this.chw = c;
    if (c > 1 && v > 4) { const s = Math.sign(this.skret) || 1; if (this.jab) { this.wir = s * (4.2 + .10 * Math.min(v, 20)); this.chw = 0; this.zakrecony = 1; return L; } this.zdarzenie = { t: 'lod', v, sila: v * .32, nx: -Math.cos(this.kurs) * s, nz: Math.sin(this.kurs) * s }; } return L;
  }
  vyTer(p, vf, vb) { return p.gp * vf + p.gb * vb; }
}
export const punkty = (m, kmh) => Math.round(m * kmh);
