// La pagina delle registrazioni dentro un browser vero, con un microfono finto.
// La CI non la fa girare: serve Playwright con Chromium.
//
//     NODE_PATH=$(npm root -g) node prove/prova_pagina.js [CARTELLA_SCHERMATE]
//
// Prova il giro intero, le interruzioni, il microfono negato o assente, la
// pagina aperta come file e senza JavaScript, a 360 e 390 px, con i caratteri
// normali e raddoppiati. Quello che non prova: un telefono vero, Safari, WhatsApp.
'use strict';
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const http = require('http'), fs = require('fs'), os = require('os'), path = require('path');
const assert = require('assert');

const RADICE = path.dirname(__dirname);
const PAGINA = path.join(RADICE, 'registrazioni', 'pagina.html');
const foto = process.argv[2];
const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'pagina-'));
const richieste = [];
let errori = [], n = 0;

const server = http.createServer((q, r) => {
  richieste.push(q.url);
  r.setHeader('content-type', 'text/html; charset=utf-8');
  r.end(fs.readFileSync(PAGINA));
});

async function apri(browser, opzioni, indirizzo, prima) {
  const c = await browser.newContext(Object.assign({
    viewport: { width: 360, height: 640 }, hasTouch: true, isMobile: true, locale: 'it-IT', acceptDownloads: true }, opzioni));
  c.setDefaultTimeout(7000);
  const p = await c.newPage();
  p.on('pageerror', (e) => errori.push(String(e)));
  p.on('console', (m) => { if (m.type() === 'error') errori.push(m.text()); });
  p.on('request', (q) => { if (!/^(blob|data|file):/.test(q.url())) richieste.push(q.url()); });
  if (prima) await p.addInitScript(prima);
  await p.goto(indirizzo);
  return p;
}
// Una persona non tocca prima di aver visto la schermata: la pagina ignora i tocchi entro 350 ms.
const tocca = async (p, t) => { await p.waitForTimeout(380); await p.getByRole('button', { name: t }).click(); await p.waitForTimeout(380); };
const titolo = (p) => p.locator('#app h1').textContent();
async function largo(p, dove) {      // niente esce di lato, nessun tasto è piccolo
  const m = await p.evaluate(() => {
    const w = document.documentElement.clientWidth;
    const fuori = [].filter.call(document.querySelectorAll('main *'), (e) => {
      const r = e.getBoundingClientRect(); return r.width && (r.right > w + 1 || r.left < -1); });
    const piccoli = [].filter.call(document.querySelectorAll('button, .bottone, .scelta'), (e) => {
      const r = e.getBoundingClientRect(); return r.height && r.height < 48; });
    return [document.documentElement.scrollWidth - w, fuori.length, piccoli.length];
  });
  assert.deepStrictEqual(m, [0, 0, 0], dove);
  if (foto) await p.screenshot({ path: path.join(foto, String(++n).padStart(2, '0') + '-' + dove + '.png'), fullPage: true });
}
async function finoAllaVoce(p, dove) {
  const vedi = async (s) => { if (dove) await largo(p, dove + '-' + s); };
  await vedi('benvenuto'); await tocca(p, 'Cominciamo');
  await vedi('perche'); await tocca(p, 'Avanti');
  await tocca(p, 'Avanti');
  assert.match(await p.locator('#app .avviso').first().textContent(), /almeno una/);
  await p.locator('#app').getByText('Solo uso interno').click();
  await p.locator('#app').getByText('Si può usare nel videogioco').click();
  assert.strictEqual(await p.locator('#app input:checked').count(), 1, 'uso interno e gioco non stanno insieme');
  await p.locator('#app').getByText('Si può pubblicare sul sito').click();
  await vedi('usi'); await tocca(p, 'Avanti');
  await p.locator('#app').getByText('Sì, la registrazione può').click();
  await vedi('programma'); await tocca(p, 'Avanti');
  await tocca(p, 'Avanti');
  assert.match(await p.locator('#app .avviso').first().textContent(), /Tocca una risposta/);
  await p.locator('#app').getByText('Sì, un programma può').click(); await p.locator('#app').getByText('No, la mia voce').click();
  assert.strictEqual(await p.locator('#app input:checked').count(), 1, 'sì e no non stanno insieme');
  await vedi('imita'); await tocca(p, 'Avanti');
  await tocca(p, 'Avanti');
  assert.strictEqual(await titolo(p), 'Che nome scriviamo?');
  await p.fill('#nome', 'una voce di prova'); await vedi('chi'); await tocca(p, 'Avanti');
  await p.fill('#luogo', 'Bondeno');
  await tocca(p, 'Avanti');
  assert.match(await p.locator('#app .avviso').first().textContent(), /Non lo so/);
  await p.getByText('Verso Bondeno').click(); await vedi('dove'); await tocca(p, 'Avanti');
  await tocca(p, 'Avanti');
  assert.match(await p.locator('#app .avviso').first().textContent(), /adulte/);
  await p.check('#adulto'); await p.check('#accordo'); await vedi('ripensarci'); await tocca(p, 'Avanti');
  assert.strictEqual(await titolo(p), 'Una prova, prima di cominciare');
  await vedi('voce');
}
async function registra(p, ms) {
  await tocca(p, 'Registra'); await p.getByRole('button', { name: 'Ho finito' }).waitFor();
  await p.waitForTimeout(ms || 1200); await tocca(p, 'Ho finito');
  await p.getByRole('button', { name: 'Riascolta' }).waitFor();
}
function apriFile(file, uscita) {
  return execFileSync('python3', [path.join(RADICE, 'registrazioni', 'apri_registrazioni.py'), file, '--in', uscita], { encoding: 'utf8' });
}
const righe = (u) => fs.readFileSync(path.join(u, 'audio.jsonl'), 'utf8').trim().split('\n').map((r) => JSON.parse(r));

const prove = {
  'il giro intero, a 390 px, e il file che si riapre': async (b, u) => {
    const p = await apri(b, { viewport: { width: 390, height: 844 }, permissions: ['microphone'] }, u);
    await finoAllaVoce(p, '390');
    await registra(p); await largo(p, '390-voce-fatta'); await tocca(p, 'Avanti, alle frasi');
    await largo(p, '390-frase');
    await tocca(p, 'Registra'); await p.waitForTimeout(700); await largo(p, '390-parla'); await p.waitForTimeout(700); await tocca(p, 'Ho finito');
    await p.getByRole('button', { name: 'Riascolta' }).waitFor(); await largo(p, '390-fatta');
    await tocca(p, 'Riascolta'); await p.getByRole('button', { name: 'Ferma' }).waitFor();
    await p.getByRole('button', { name: 'Riascolta' }).waitFor({ timeout: 5000 });   // finisce da sola
    assert.strictEqual(await p.locator('#app .avviso').count(), 0);
    await tocca(p, 'Rifalla'); await p.waitForTimeout(1450); await tocca(p, 'Ho finito');
    await p.getByText('2 secondi').waitFor();
    await tocca(p, 'Va bene, avanti');
    await tocca(p, 'Voglio anche scriverla'); await p.fill('#scritto', "a n'agh ved brisa"); await tocca(p, 'Va bene così');
    for (let i = 3; i <= 12; i++) await tocca(p, 'Salta questa');
    await largo(p, '390-pausa'); await tocca(p, 'Continuo con le parole');
    assert.match(await p.locator('.dove').textContent(), /Parola 1 di 12, da sola/); await largo(p, '390-parola'); await registra(p); await tocca(p, 'Va bene, avanti');
    assert.match(await p.locator('.dove').textContent(), /Parola 1 di 12, in una frase/); await largo(p, '390-parola-frase'); await registra(p); await tocca(p, 'Va bene, avanti');
    assert.match(await p.locator('.dove').textContent(), /Parola 2 di 12, da sola/);
    for (let i = 3; i <= 24; i++) await tocca(p, 'Salta questa');
    await tocca(p, 'Continuo con i modi');
    await largo(p, '390-modo'); await registra(p); await tocca(p, 'Per oggi basta');
    await p.getByRole('button', { name: 'Salva il file' }).waitFor(); await largo(p, '390-fine');
    const [d] = await Promise.all([p.waitForEvent('download'), tocca(p, 'Salva il file')]);
    const file = path.join(temp, 'giro.txt'); await d.saveAs(file); await largo(p, '390-salvato');
    const uscita = path.join(temp, 'giro'), detto = apriFile(file, uscita), r = righe(uscita);
    assert.deepStrictEqual(r.map((x) => x.riferimento), ['F0001', 'V0019', '', 'F0021']);
    assert.ok(r[0].durata > 1.8 && r[0].durata < 4, 'durata ' + r[0].durata);
    assert.ok(r.every((x) => x.file.endsWith('.mp3') && x.consenso === 'verbale' && x.varieta === 'occidentale'));
    assert.match(detto, /F0002 {2}non ci vedo niente {2}-> {2}a n'agh ved brisa/);
    assert.match(detto, /Saltate.*F0061/);
    assert.match(r[0].nota, /uso scelto: gioco, sito; programma: misura; voce artificiale: no/);
    assert.match(detto, /NON si fa nessuna voce/);
    await p.context().close();
  },
  'chiusa a metà e riaperta: si continua, e poi si cancella': async (b, u) => {
    const p = await apri(b, { permissions: ['microphone'] }, u);
    await finoAllaVoce(p); await registra(p); await tocca(p, 'Avanti, alle frasi'); await registra(p); await tocca(p, 'Va bene, avanti');
    await tocca(p, 'Registra'); await p.waitForTimeout(900);       // e qui arriva una telefonata
    await p.evaluate(() => { Object.defineProperty(document, 'hidden', { value: true, configurable: true }); document.dispatchEvent(new Event('visibilitychange')); });
    await p.getByRole('button', { name: 'Riascolta' }).waitFor();
    await tocca(p, 'Va bene, avanti'); await p.waitForTimeout(400); await p.close();
    const q = await p.context().newPage(); await q.goto(u);
    await q.getByText('hai fatto 2 frasi').waitFor(); await largo(q, '360-riaperta');
    await tocca(q, 'Continua da dove eri');
    assert.match(await q.locator('.dove').textContent(), /Frase 3 di 12/);
    await q.goBack();                                               // il tasto del telefono
    assert.match(await q.locator('.dove').textContent(), /Frase 2 di 12/);
    await tocca(q, 'Riascolta'); await q.getByRole('button', { name: 'Ferma' }).waitFor();
    await tocca(q, 'Per oggi basta');
    q.on('dialog', (d) => d.accept());
    await tocca(q, 'Cancella tutto'); await q.getByText('Ho cancellato tutto').waitFor();
    await q.reload(); await q.getByRole('button', { name: 'Cominciamo' }).waitFor();
    assert.strictEqual(await q.evaluate(() => new Promise((ok) => {
      const r = indexedDB.open('registrazioni-ferrarese', 1);
      r.onsuccess = () => { const c = r.result.transaction('cose').objectStore('cose').getAllKeys(); c.onsuccess = () => ok(c.result.filter((k) => k !== 'stato').length); };
    })), 0, 'nessun audio rimasto');
    await p.context().close();
  },
  'la condivisione del telefono (finta)': async (b, u) => {
    const p = await apri(b, { permissions: ['microphone'] }, u, () => {
      navigator.canShare = (d) => d.files.every((f) => /\.txt$/.test(f.name) && f.type === 'text/plain');
      navigator.share = async (d) => {
        if (!navigator.userActivation.isActive) throw new DOMException('', 'NotAllowedError');
        if (!window.volte) { window.volte = 1; throw new DOMException('', 'AbortError'); }
        window.mandato = await d.files[0].text();
      };
    });
    await finoAllaVoce(p); await registra(p); await tocca(p, 'Avanti, alle frasi'); await registra(p); await tocca(p, 'Per oggi basta');
    await p.getByRole('button', { name: 'Manda con WhatsApp' }).waitFor(); await largo(p, '360-manda');
    await tocca(p, 'Manda con WhatsApp'); await p.getByText('Non è partito niente').waitFor();
    await tocca(p, 'Manda con WhatsApp'); await p.getByText('Guarda nella chat').waitFor(); await largo(p, '360-mandato');
    const file = path.join(temp, 'c.txt'); fs.writeFileSync(file, await p.evaluate(() => window.mandato));
    apriFile(file, path.join(temp, 'c')); assert.strictEqual(righe(path.join(temp, 'c')).length, 1);
    await p.context().close();
  },
  'microfono negato, poi l\'app del telefono': async (b, u) => {
    const p = await apri(b, {}, u, () => {
      navigator.mediaDevices.getUserMedia = async () => { throw new DOMException('', 'NotAllowedError'); };
    });
    await finoAllaVoce(p); await tocca(p, 'Registra'); await p.getByText('Il microfono è chiuso').waitFor(); await largo(p, '360-negato');
    await tocca(p, 'Registro con l\'app'); await largo(p, '360-app');
    const wav = path.join(temp, 'v.wav');
    execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=d=1.5', wav]);
    const m4a = path.join(temp, 'v.m4a'), gp = path.join(temp, 'v.3gp'), mov = path.join(temp, 'v.mov');
    execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', wav, m4a]);
    execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', wav, '-c:a', 'aac', '-f', '3gp', gp]);
    execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', wav, mov]);
    await p.locator('input[type=file]').first().setInputFiles(m4a); await tocca(p, 'Avanti');
    await p.locator('input[type=file]').nth(1).setInputFiles({ name: 'v.mov', mimeType: 'video/quicktime', buffer: fs.readFileSync(mov) });
    await p.getByText('Questo è un video').waitFor();
    await p.locator('input[type=file]').nth(1).setInputFiles({ name: 'v.3gp', mimeType: 'video/3gpp', buffer: fs.readFileSync(gp) });
    await tocca(p, 'Va bene, avanti');
    await p.locator('input[type=file]').first().setInputFiles({ name: 'v.m4a', mimeType: '', buffer: fs.readFileSync(m4a) });
    await p.getByRole('button', { name: 'Riascolta' }).waitFor(); await tocca(p, 'Per oggi basta');
    const [d] = await Promise.all([p.waitForEvent('download'), tocca(p, 'Salva il file')]);
    const f = path.join(temp, 'n.txt'); await d.saveAs(f); apriFile(f, path.join(temp, 'n'));
    const r = righe(path.join(temp, 'n'));
    assert.ok(r.length === 2 && r.every((x) => x.file.endsWith('.mp3') && x.durata > 1.2), JSON.stringify(r));
    await p.context().close();
  },
  'aperta come file, senza microfono e senza memoria': async (b) => {
    const p = await apri(b, {}, 'file://' + PAGINA, () => {     // come un content:// di Android
      Object.defineProperty(navigator, 'mediaDevices', { value: undefined });
      Object.defineProperty(window, 'indexedDB', { get() { throw new DOMException('', 'SecurityError'); } });
    });
    await largo(p, '360-file'); await finoAllaVoce(p);
    await tocca(p, 'Non ci riesco');
    await p.locator('input[type=file]').first().setInputFiles(path.join(temp, 'v.m4a'));
    await p.getByText('Non chiudere questa pagina').waitFor(); await tocca(p, 'Per oggi basta');
    const [d] = await Promise.all([p.waitForEvent('download'), tocca(p, 'Salva il file')]);
    const f = path.join(temp, 'f.txt'); await d.saveAs(f);
    assert.match(apriFile(f, path.join(temp, 'f')), /consenso a voce non c'e'/);
    await p.context().close();
  },
  'aperta come file, dove il microfono c\'è': async (b) => {
    const p = await apri(b, {}, 'file://' + PAGINA);
    await finoAllaVoce(p); await registra(p); await p.context().close();
  },
  'senza JavaScript, e su un telefono troppo vecchio': async (b, u) => {
    const p = await apri(b, { javaScriptEnabled: false }, u);
    assert.ok(await p.locator('#foglio').isVisible());
    assert.strictEqual(await p.locator('#frasi li:visible').count(), 61);
    if (foto) await p.screenshot({ path: path.join(foto, 'foglio.png'), fullPage: true });
    await p.context().close();
    const q = await apri(b, {}, u, () => { delete window.Promise; });
    assert.ok(await q.locator('#foglio').isVisible());
    errori = errori.filter((e) => !/Promise/.test(e)); await q.context().close();
  },
  'memoria piena mentre si registra': async (b, u) => {
    const p = await apri(b, { permissions: ['microphone'] }, u, () => {
      const vero = IDBObjectStore.prototype.put;
      IDBObjectStore.prototype.put = function (v, k) { if (/^audio-F/.test(k)) throw new DOMException('', 'QuotaExceededError'); return vero.call(this, v, k); };
    });
    await finoAllaVoce(p); await registra(p); await tocca(p, 'Avanti, alle frasi'); await registra(p);
    await p.getByText('Non chiudere questa pagina').waitFor(); await tocca(p, 'Per oggi basta');
    await p.getByRole('button', { name: 'Salva il file' }).waitFor(); await p.context().close();
  },
  'caratteri di sistema raddoppiati, a 360 px': async (b, u) => {
    const p = await apri(b, { permissions: ['microphone'] }, u, () => {
      document.addEventListener('DOMContentLoaded', () => { document.documentElement.style.fontSize = '32px'; });
    });
    await finoAllaVoce(p, '360x2'); await registra(p); await largo(p, '360x2-voce-fatta'); await tocca(p, 'Avanti, alle frasi');
    await largo(p, '360x2-frase'); await registra(p); await largo(p, '360x2-fatta');
    await tocca(p, 'Voglio anche scriverla'); await largo(p, '360x2-scrivi');
    await tocca(p, 'Per oggi basta'); await p.getByRole('button', { name: 'Salva il file' }).waitFor(); await largo(p, '360x2-fine');
    await p.context().close();
  }
};

(async () => {
  await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
  const u = 'http://localhost:' + server.address().port + '/';
  const b = await chromium.launch({ args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=document-user-activation-required'] });
  let male = 0;
  for (const [nome, prova] of Object.entries(prove)) {
    errori = [];
    try { await prova(b, u); assert.deepStrictEqual(errori, []); console.log('ok     ' + nome); }
    catch (e) { male++; console.log('MALE   ' + nome + '\n' + (e.stack || e).toString().split('\n').slice(0, 14).join('\n') + '\n' + errori.join('\n')); }
  }
  const estranee = richieste.filter((r) => !(r === '/' || r === u));
  if (estranee.length) { male++; console.log('MALE   richieste di rete: ' + estranee.join(' ')); }
  await b.close(); server.close(); fs.rmSync(temp, { recursive: true, force: true });
  process.exit(male ? 1 : 0);
})();
