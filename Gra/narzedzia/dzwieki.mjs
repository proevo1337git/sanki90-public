// Generuje brakujące dźwięki w ElevenLabs. Użycie: node narzedzia/dzwieki.mjs <plik-z-kluczem | env> [nazwa,nazwa...]   (env = klucz w zmiennej ELEVENLABS_API_KEY)
// Klucz jest czytany z pliku i nigdzie nie zapisywany. Istniejących plików nie rusza (chyba że podasz nazwę).
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const D = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'dzwieki'), key = (process.argv[2] && process.argv[2] !== 'env' ? fs.readFileSync(process.argv[2], 'utf8') : process.env.ELEVENLABS_API_KEY || '').trim(), only = process.argv[3]?.split(',');
if (!key) { console.error('Brak klucza: podaj plik z kluczem albo ustaw ELEVENLABS_API_KEY.'); process.exit(1); }
const L = JSON.parse(fs.readFileSync(path.join(D, 'lista.json'), 'utf8')); let sek = 0, zle = 0;
for (const [n, w] of Object.entries(L)) {
  // [sekundy, pętla, wierność, opis] = efekt dźwiękowy; ["glos", id głosu, tekst] = mowa po polsku (Eleven v3)
  const mowa = w[0] === 'glos', [s, loop, infl, text] = mowa ? [0] : w;
  const f = path.join(D, n + '.mp3'); if (only ? !only.includes(n) : fs.existsSync(f)) continue;
  for (let p = 0; p < 4; p++) {
    const r = await fetch(`https://api.elevenlabs.io/v1/${mowa ? 'text-to-speech/' + w[1] : 'sound-generation'}?output_format=mp3_44100_128`, { method: 'POST', headers: { 'xi-api-key': key, 'Content-Type': 'application/json' }, body: JSON.stringify(mowa ? { text: w[2], model_id: 'eleven_v3', language_code: 'pl', voice_settings: { stability: 0 } } : { text, duration_seconds: s, prompt_influence: infl, loop: !!loop, model_id: 'eleven_text_to_sound_v2' }) });
    if (r.ok) { fs.writeFileSync(f, Buffer.from(await r.arrayBuffer())); sek += s; console.log('ok', n, s + ' s', r.headers.get('character-cost') ?? ''); break; }
    const t = (await r.text()).slice(0, 300); console.log('blad', n, r.status, t); if (t.includes('missing_permissions')) { console.log('  klucz nie ma uprawnienia Text to Speech: włącz je w ustawieniach klucza w ElevenLabs'); zle++; break; } if (r.status === 401 || r.status === 402 || r.status === 422) { if (r.status !== 422) process.exit(1); zle++; break; } await new Promise((q) => setTimeout(q, 4000 * (p + 1)));
  }
}
console.log('razem', sek, 's, bledy', zle);
