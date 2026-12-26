// Il sito dentro un browser vero, con un microfono e un server finti.
// La CI non la fa girare: serve Playwright con Chromium.
//
//     NODE_PATH=$(npm root -g) node prove/prova_sito.js [CARTELLA_SCHERMATE]
'use strict';
const { chromium } = require('playwright');
const http = require('http'), fs = require('fs'), path = require('path'), assert = require('assert');
const SITO = path.join(path.dirname(__dirname), 'sito'), foto = process.argv[2];
const CHIAVE = 'chiave-di-prova-lunga-abbastanza', TIPI = { html: 'text/html', js: 'text/javascript', svg: 'image/svg+xml' };
const server = http.createServer((q, r) => {
  const f = path.join(SITO, path.basename(q.url.split('?')[0]) || 'index.html');
  if (!fs.existsSync(f)) { r.statusCode = 404; return r.end(); }
  r.setHeader('content-type', TIPI[f.split('.').pop()] + '; charset=utf-8'); r.end(fs.readFileSync(f));
});
let errori = [], n = 0;
// Le stesse regole di public.raccogli(), in piccolo.
function archivio() {
  const a = { righe: {}, voci: {}, consenso: '', rete: true, chiamate: 0, rifiuta: null };
  a.rispondi = (c) => {
    a.chiamate++;
    if (c.chiave !== CHIAVE) return { ok: false, motivo: 'link' };
    const q = c.richiesta;
    if (q.azione === 'leggi') return { ok: true, consenso: a.consenso, righe: Object.values(a.righe).map((x) => Object.assign({ voce: !!a.voci[x.id] }, x)) };
    if (q.azione === 'accordo') { a.consenso = q.testo; return { ok: true }; }
    if (q.azione === 'togli') { delete a.righe[q.id]; delete a.voci[q.id]; return { ok: true }; }
    if (q.azione === 'togli_tutto') { a.righe = {}; a.voci = {}; a.consenso = ''; return { ok: true }; }
    if (!a.consenso) return { ok: false, motivo: 'consenso' };
    assert.match(q.riga.id, /^[A-Za-z0-9_-]{1,64}$/); assert.ok(['scritta', 'giusta', 'cambiata', 'non_so', 'detta'].includes(q.riga.esito), q.riga.esito);
    a.righe[q.riga.id] = q.riga; if (q.voce) a.voci[q.riga.id] = q.voce;
    return { ok: true };
  };
  return a;
}
async function apri(browser, a, opz, hash, contesto) {
  const c = contesto || await browser.newContext(Object.assign({ viewport: { width: 360, height: 740 }, hasTouch: true, isMobile: true, locale: 'it-IT', permissions: ['microphone'] }, opz));
  c.setDefaultTimeout(7000);
  if (!contesto) await c.route('https://*.supabase.co/**', async (r) => {
    if (!a.rete) return r.abort();
    const testa = { 'access-control-allow-origin': '*', 'access-control-allow-headers': '*' };
    if (r.request().method() === 'OPTIONS') return r.fulfill({ status: 200, headers: testa });
    const corpo = r.request().postDataJSON();
    if (a.rifiuta && corpo.richiesta.riga && corpo.richiesta.riga.id === a.rifiuta) return r.fulfill({ status: 400, headers: testa, json: { code: '23514' } });
    await r.fulfill({ status: 200, headers: testa, json: a.rispondi(corpo) });
  });
  const p = await c.newPage();
  p.on('pageerror', (e) => errori.push(String(e)));
  p.on('console', (m) => { if (m.type() === 'error' && !/ERR_FAILED|status of 400/.test(m.text())) errori.push(m.text()); });
  await p.goto(`http://127.0.0.1:${server.address().port}/index.html${hash === undefined ? '#k=' + CHIAVE : hash}`);
  await p.waitForFunction(() => window.paginaPronta);
  return p;
}
const tocca = async (p, t) => { await p.waitForTimeout(380); await p.getByRole('button', { name: t }).first().click(); await p.waitForTimeout(150); };
const invio = (p, t) => p.waitForFunction((x) => new RegExp(x).test((document.getElementById('invio') || {}).textContent), t);
async function largo(p, dove) {
  const m = await p.evaluate(() => {
    const w = document.documentElement.clientWidth;
    return [document.documentElement.scrollWidth - w,
      [].filter.call(document.querySelectorAll('main *'), (e) => { const r = e.getBoundingClientRect(); return r.width && (r.right > w + 1 || r.left < -1); }).length,
      [].filter.call(document.querySelectorAll('button, .bottone'), (e) => { const r = e.getBoundingClientRect(); return r.height && r.height < 44; }).length];
  });
  assert.deepStrictEqual(m, [0, 0, 0], dove);
  if (foto) await p.screenshot({ path: path.join(foto, String(++n).padStart(2, '0') + '-' + dove + '.png') });
}
async function registra(p, quale) { await tocca(p, quale || /Dilla a voce/); await p.getByText('Parla adesso').waitFor(); await p.waitForTimeout(1100); await largo(p, 'registra'); await tocca(p, 'Ho finito'); await p.getByText('Registrata.').waitFor().catch(async (e) => { console.error(await p.locator('main').innerText()); throw e; }); }

async function giro(browser, opz, nome) {
  const a = archivio(), p = await apri(browser, a, opz), h = () => p.locator('h1').textContent();
  await largo(p, nome + '-benvenuto');
  await tocca(p, 'Va bene, cominciamo'); await largo(p, nome + '-casa');
  // Scrivi, con una lettera accentata dal tastierino e la voce.
  await tocca(p, /^Scrivi/); await p.getByLabel('In ferrarese').fill('La z'); await tocca(p, 'ó'); await p.getByLabel('In ferrarese').pressSequentially('ca');
  await p.getByLabel('In italiano').fill('La zucca'); await largo(p, nome + '-scrivi'); await registra(p);
  assert.strictEqual(await p.getByLabel('In ferrarese').inputValue(), 'La zóca'); await largo(p, nome + '-scrivi-voce');
  await tocca(p, 'Riascolta'); await p.getByRole('button', { name: 'Riascolta' }).waitFor();
  await tocca(p, 'Salva'); await p.getByText('Salvata, grazie').waitFor(); await invio(p, 'Tutto mandato');
  const [s] = Object.values(a.righe); assert.strictEqual(s.ferrarese + '|' + s.italiano, 'La zóca|La zucca');
  assert.ok(a.voci[s.id].base64.length > 1000); assert.match(a.voci[s.id].tipo, /^audio\//);
  // Correggi.
  await tocca(p, 'Indietro'); await tocca(p, /^Correggi/); await largo(p, nome + '-argomenti'); await tocca(p, /^In casa/); await largo(p, nome + '-correggi');
  await tocca(p, /è giusta/); await tocca(p, /dico diversa|La scrivo io/); await p.locator('textarea').fill('Smorza la lus'); await largo(p, nome + '-diversa'); await tocca(p, 'Salva');
  await tocca(p, 'Non lo so'); await invio(p, 'Tutto mandato');
  const c = Object.values(a.righe).filter((x) => x.parte === 'correggi').map((x) => x.esito); assert.deepStrictEqual(c, ['giusta', 'cambiata', 'non_so']);
  // Chi torna indietro vede la sua risposta; chi rientra riparte dalla prima non fatta.
  await tocca(p, 'Indietro'); await p.getByText('3 di 15').waitFor(); await tocca(p, /^In casa/); await p.getByText('4 di 15').waitFor();
  // Senza rete: resta in attesa, sopravvive alla chiusura, parte quando torna.
  a.rete = false; await tocca(p, 'Indietro'); await tocca(p, 'Indietro'); await tocca(p, /^Pronuncia/); await tocca(p, /^Parole di casa/); await largo(p, nome + '-pronuncia');
  await registra(p); await largo(p, nome + '-pronuncia-fatta'); await tocca(p, 'Va bene, avanti'); await invio(p, 'Da mandare: 1'); await largo(p, nome + '-senza-rete');
  await p.close(); const q = await apri(browser, a, null, '', p.context()); await invio(q, 'Da mandare: 1');
  a.rete = true; await q.evaluate(() => window.dispatchEvent(new Event('online'))); await invio(q, 'Tutto mandato');
  assert.strictEqual(a.righe.V0019.esito, 'detta'); assert.ok(a.voci.V0019);
  // Quello che ho fatto: riaprire, cambiare, cancellare.
  await tocca(q, /Quello che ho fatto/); await largo(q, nome + '-mie'); await tocca(q, /La zóca/); await q.getByLabel('In italiano').fill('Zucca'); await tocca(q, 'Salva'); await invio(q, 'Tutto mandato');
  assert.strictEqual(a.righe[s.id].italiano, 'Zucca'); assert.ok(a.voci[s.id], 'la voce resta');
  q.on('dialog', (d) => d.accept()); await tocca(q, /La zóca/); await tocca(q, 'Cancella'); await invio(q, 'Tutto mandato'); assert.ok(!a.righe[s.id] && !a.voci[s.id]);
  // Il tasto indietro del telefono.
  await q.goBack(); await q.getByText('Il ferrarese di casa').waitFor();
  // Una riga che il server rifiuta non ferma le altre.
  a.rifiuta = 'P002'; await tocca(q, /^Correggi/); await tocca(q, /^Due chiacchiere/); await q.waitForTimeout(100);
  await tocca(q, 'Non lo so'); await tocca(q, 'Non lo so'); a.rifiuta = null;
  await tocca(q, 'Indietro'); await tocca(q, 'Indietro'); await tocca(q, /serve, e i miei dati/); await largo(q, nome + '-dati'); await tocca(q, 'Cancella tutto');
  await q.getByText('Ho cancellato tutto').waitFor(); assert.deepStrictEqual([a.righe, a.voci, a.consenso], [{}, {}, '']);
  await q.context().close();
}
(async () => {
  await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
  const browser = await chromium.launch({ args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required'] });
  try {
    await Promise.all([giro(browser, {}, '360'), giro(browser, { viewport: { width: 412, height: 915 } }, '412')]);
    // Un altro telefono con lo stesso link ritrova tutto e non richiede l'accordo.
    const a = archivio(); a.consenso = '2026-12-26-a'; a.righe.V0019 = { id: 'V0019', parte: 'pronuncia', domanda: 'V0019', italiano: 'Pane', proposta: 'Pan', ferrarese: '', esito: 'detta', quando: '2026-12-26T10:00:00+00:00' }; a.voci.V0019 = {};
    let p = await apri(browser, a); await p.getByRole('button', { name: /Quello che ho fatto 1/ }).waitFor(); await tocca(p, /Quello che ho/); await tocca(p, /Pan/); await p.getByText('La voce c\'è già').waitFor(); await p.context().close();
    // Link sbagliato, e nessun link.
    p = await apri(browser, archivio(), {}, '#k=una-chiave-che-non-vale-piu'); await tocca(p, 'Va bene, cominciamo'); await invio(p, 'non vale'); await p.getByText('Questo link non funziona').waitFor().catch(async () => { await tocca(p, /^Scrivi/); await tocca(p, 'Indietro'); await p.getByText('Questo link non funziona').waitFor(); }); await p.context().close();
    const senza = archivio(); p = await apri(browser, senza, {}, ''); await tocca(p, 'Va bene, cominciamo'); await invio(p, 'Prova'); assert.strictEqual(senza.chiamate, 0); await p.context().close();
    // Microfono negato.
    p = await apri(browser, archivio()); await p.evaluate(() => { navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException('no', 'NotAllowedError')); });
    await tocca(p, 'Va bene, cominciamo'); await tocca(p, /^Pronuncia/); await tocca(p, /^Parole di casa/); await tocca(p, /Dilla a voce/); await p.getByText('Il microfono è chiuso').waitFor(); await largo(p, 'negato'); await tocca(p, 'Registro con l\'app');
    await p.locator('input[type=file]').setInputFiles({ name: 'a.m4a', mimeType: 'audio/mp4', buffer: Buffer.alloc(5000, 1) }); await p.getByText('Registrata.').waitFor(); await p.context().close();
    // Caratteri raddoppiati sul telefono più stretto.
    p = await apri(browser, archivio(), { viewport: { width: 320, height: 640 } }); await p.addStyleTag({ content: 'html{font-size:32px}' }); await tocca(p, 'Va bene, cominciamo'); await largo(p, 'grandi-casa'); await tocca(p, /^Scrivi/); await largo(p, 'grandi-scrivi'); await tocca(p, 'Indietro'); await tocca(p, /^Correggi/); await largo(p, 'grandi-argomenti'); await tocca(p, /^In casa/); await largo(p, 'grandi-correggi');
    assert.deepStrictEqual(errori, []); console.log('tutto bene');
  } finally { await browser.close(); server.close(); }
})().catch((e) => { console.error(e, errori); process.exit(1); });
