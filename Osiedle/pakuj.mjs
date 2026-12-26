// Składa wszystko w jeden plik HTML, który działa po dwukliku (bez serwera).
import { build } from 'esbuild'; import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const D = path.dirname(fileURLToPath(import.meta.url)), r = (p) => path.join(D, p);
const js = (await build({ entryPoints: [r('src/main.js')], bundle: true, minify: true, format: 'iife', write: false, target: 'es2022', legalComments: 'none' })).outputFiles[0].text.replaceAll('</script', '<\\/script');
const meta = JSON.parse(fs.readFileSync(r('dane/scena.json'))), tag = (id, p) => `<script type="text/plain" id="${id}">${fs.readFileSync(p).toString('base64')}</script>\n`;
let d = `<script type="application/json" id="d-scena">${JSON.stringify(meta)}</script>\n` + tag('d-bin', r('dane/scena.bin')); for (const n of Object.keys(meta.teksturki)) d += tag('t-' + n, r(`dane/${n}.webp`));
const out = process.argv[2] ? path.resolve(process.argv[2]) : r('osiedle.html'); fs.writeFileSync(out, fs.readFileSync(r('src/szablon.html'), 'utf8').replace('<!--DANE-->', () => d + `<script>${js}</script>`)); console.log(out, (fs.statSync(out).size / 1e6).toFixed(1), 'MB');
