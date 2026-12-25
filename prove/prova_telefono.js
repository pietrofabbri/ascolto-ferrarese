// La prova che la guida chiedeva di fare con il telefono, fatta con dei simulatori.
//
//     NODE_PATH=$(npm root -g) node prove/prova_telefono.js [CARTELLA_SCHERMATE] [PAROLA]
//
// Con una PAROLA gira solo le prove che la hanno nel nome. Serve Playwright con
// Chromium, ffmpeg, espeak-ng; con AXE=/percorso/axe.min.js controlla anche
// l'accessibilità con axe-core.
//
// La voce e' sintetica, in italiano: serve a muovere il livello del microfono,
// non e' ferrarese e non finisce nel repository. «iPhone» qui vuol dire Chromium
// con il nome, lo schermo e il formato di registrazione di un iPhone (mp4): non
// e' un iPhone. Il motore piu' vicino a Safari lo prova `prova_webkit.py`.
'use strict';
const { chromium, devices } = require('playwright');
const { execFileSync } = require('child_process');
const http = require('http'), fs = require('fs'), os = require('os'), path = require('path');
const assert = require('assert');

const RADICE = path.dirname(__dirname), PAGINA = path.join(RADICE, 'registrazioni', 'pagina.html');
const foto = process.argv[2] && process.argv[2] !== '-' ? process.argv[2] : '', solo = process.argv[3] || '';
const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'telefono-'));
const f = (n) => path.join(temp, n);
const ff = (...a) => execFileSync('ffmpeg', ['-v', 'error', '-y', ...a]);
const HTML = fs.readFileSync(PAGINA, 'utf8');
const IDS = [...HTML.matchAll(/data-id="([FV]\d+f?)"/g)].map((m) => m[1]);
// La frase con dentro una parola non ha riferimento: si riconosce dalla nota.
const chi = (x) => x.riferimento || x.nota.match(/contiene la voce (V\d+)/)[1] + 'f';
const ANDROID = devices['Galaxy S9+'], IPHONE = devices['iPhone SE'];
const VECCHIO = 'Mozilla/5.0 (Linux; Android 8.1.0; SM-J530F) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/88.0.4324.93 Mobile Safari/537.36';

/* ---------- I suoni ---------- */
execFileSync('espeak-ng', ['-v', 'it', '-s', '130', '-w', f('v.wav'), 'Questa è una voce finta, serve solo per la prova del microfono. Uno, due, tre.']);
const suoni = {
  voce: ['-i', f('v.wav'), '-af', 'volume=0.9,apad=pad_dur=0.5'],
  silenzio: ['-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=mono', '-t', '5'],
  bassa: ['-i', f('v.wav'), '-af', 'volume=0.05,apad=pad_dur=0.5'],
  forte: ['-i', f('v.wav'), '-af', 'volume=20dB,apad=pad_dur=0.5'],
  rumore: ['-i', f('v.wav'), '-f', 'lavfi', '-i', 'anoisesrc=c=pink:a=0.8:d=7', '-filter_complex', '[0]volume=0.2[a];[a][1]amix=2:normalize=0'],
  poco: ['-i', f('v.wav'), '-f', 'lavfi', '-i', 'anoisesrc=c=pink:a=0.03:d=7', '-filter_complex', '[0]volume=0.8[a];[a][1]amix=2:normalize=0']
};
for (const n in suoni) ff(...suoni[n], '-ar', '48000', '-ac', '1', '-c:a', 'pcm_s16le', f(n + '.wav'));

/* ---------- Attrezzi ---------- */
const server = http.createServer((q, r) => {
  r.setHeader('content-type', 'text/html; charset=utf-8');
  if (q.url === '/chiusa') {          // origine opaca vera, come un content:// di Android
    r.end('<body style="margin:0"><iframe name="x" sandbox="allow-scripts allow-modals" style="border:0;width:100vw;height:100vh" src="/"></iframe>');
  } else r.end(HTML);
});
let u = '', n = 0;
const browser = {};
async function lancia(suono, opzioni) {
  const chiave = suono + JSON.stringify(opzioni || {});
  if (!browser[chiave]) browser[chiave] = chromium.launch({ channel: opzioni && opzioni.chiede ? 'chromium' : undefined, args: [
    '--use-fake-device-for-media-stream', '--use-file-for-fake-audio-capture=' + f(suono + '.wav'),
    '--host-resolver-rules=MAP pagina.test 127.0.0.1', '--autoplay-policy=document-user-activation-required']
    .concat(opzioni && opzioni.chiede ? [] : ['--use-fake-ui-for-media-stream']) });
  return browser[chiave];
}
// Il consenso gia' dato: la strada per arrivarci la prova `prova_pagina.js`.
const PRONTO = { passo: 'benvenuto', ultimo: 'F0001', salvato: 1, mandato: '', frasi: {}, voce: {},
  consenso: { usi: ['gioco'], programma: ['misura'], imita: ['no'], adulto: true, accordo: '2026-12-24T09:00:00.000Z' },
  persona: { voce: 'prova', luogo: 'Bondeno', varieta: 'occidentale' } };
async function apri(suono, o) {
  o = o || {};
  const b = await lancia(suono || 'voce', o.lancio);
  const c = await b.newContext(Object.assign({}, o.telefono || ANDROID, { locale: 'it-IT', acceptDownloads: true }, o.contesto));
  c.setDefaultTimeout(8000);
  c.errori = [];
  if (o.prima) await c.addInitScript(o.prima, o.dato);
  if (o.con) await o.con(c);
  const p = await nuovaScheda(c, o.indirizzo || u);
  if (o.vuota) return p;
  await p.evaluate((s) => new Promise((ok) => {
    const r = indexedDB.open('registrazioni-ferrarese', 1);
    r.onsuccess = () => { const t = r.result.transaction('cose', 'readwrite'); t.objectStore('cose').put(s, 'stato'); t.oncomplete = () => { r.result.close(); ok(); }; };
  }), PRONTO);
  await p.reload();
  await tocca(p, 'Continua da dove eri');
  return p;
}
async function nuovaScheda(c, indirizzo) {
  const p = await c.newPage();
  p.on('pageerror', (e) => c.errori.push(String(e)));
  await p.goto(indirizzo);
  await p.locator('h1:visible, iframe').first().waitFor();
  return p;
}
const pausa = (ms) => new Promise((ok) => setTimeout(ok, ms));
async function tocca(p, t) { await pausa(370); await p.getByRole('button', { name: t }).click(); await pausa(60); }
async function registra(p, ms, tasto) {
  await tocca(p, tasto || 'Registra'); await p.getByRole('button', { name: 'Ho finito' }).waitFor();
  await pausa(ms || 900); await tocca(p, 'Ho finito'); await p.getByRole('button', { name: 'Riascolta' }).waitFor();
}
const avvisi = (p) => p.locator('#app .avviso').allTextContents().then((t) => t.join(' | '));
const dove = (p) => p.locator('#app .dove').first().textContent();
async function scatta(p, nome) { if (foto) await p.screenshot({ path: path.join(foto, 't' + String(++n).padStart(2, '0') + '-' + nome + '.png'), fullPage: true }); }
async function salvaFile(p, nome) {
  const [d] = await Promise.all([p.waitForEvent('download', { timeout: 60000 }), tocca(p, /Salva il file|Manda in un altro modo/)]);
  await d.saveAs(f(nome + '.txt')); return f(nome + '.txt');
}
function riapri(file, nome, ...altro) {
  const detto = execFileSync('python3', [path.join(RADICE, 'registrazioni', 'apri_registrazioni.py'), ...[].concat(file), '--in', f(nome), ...altro], { encoding: 'utf8' });
  return { detto, righe: fs.readFileSync(path.join(f(nome), 'audio.jsonl'), 'utf8').trim().split('\n').filter(Boolean).map((r) => JSON.parse(r)) };
}
const archivio = (p) => p.evaluate(() => new Promise((ok) => {      // ogni audio com'e' sul telefono
  const r = indexedDB.open('registrazioni-ferrarese', 1);
  r.onsuccess = () => {
    const s = r.result.transaction('cose').objectStore('cose'), k = s.getAllKeys(), v = s.getAll();
    s.transaction.oncomplete = () => {
      const o = {};
      k.result.forEach((x, i) => { if (/^audio-/.test(x)) o[x.slice(6)] = btoa([].reduce.call(new Uint8Array(v.result[i]), (t, c) => t + String.fromCharCode(c), '')); });
      r.result.close(); ok(o);
    };
  };
}));
// La nota di un mp3, contando i passaggi per lo zero.
function nota(mp3) {
  const b = execFileSync('ffmpeg', ['-v', 'error', '-i', mp3, '-ss', '0.3', '-t', '0.5', '-ac', '1', '-ar', '8000', '-f', 's16le', '-']);
  let z = 0; for (let i = 2; i < b.length; i += 2) if ((b.readInt16LE(i - 2) < 0) !== (b.readInt16LE(i) < 0)) z++;
  return z / 2 / (b.length / 2 / 8000);
}
// Un MediaRecorder che fa come Safari: solo mp4, il tipo senza codec, un pezzo solo.
const comeSafari = () => {
  Object.defineProperty(navigator, 'vendor', { value: 'Apple Computer, Inc.' });
  window.MediaRecorder = class extends EventTarget {
    static isTypeSupported(t) { return /^audio\/mp4/.test(t); }
    constructor(s, o) { super(); if (o && o.mimeType && !/^audio\/mp4/.test(o.mimeType)) throw new DOMException('', 'NotSupportedError'); this.state = 'inactive'; this.mimeType = 'audio/mp4'; }
    start() { this.state = 'recording'; }
    stop() {
      if (this.state === 'inactive') throw new DOMException('', 'InvalidStateError');
      this.state = 'inactive';
      if (window.sordo) return;
      window.brano().then((b) => {
        const d = Uint8Array.from(atob(b), (c) => c.charCodeAt(0));
        this.ondataavailable({ data: new Blob([d], { type: 'audio/mp4' }) }); this.onstop();
      });
    }
  };
};
// Un telefono che dà il microfono com'è: Chrome da solo alza la voce e toglie il rumore.
const comEra = () => {
  const vero = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
  navigator.mediaDevices.getUserMedia = () => vero({ audio: { channelCount: 1, autoGainControl: false, noiseSuppression: false, echoCancellation: false } });
};
// Senza `--use-fake-ui`, il Chromium intero nega il microfono finche' non lo si concede.
const concedi = (p) => p.context().grantPermissions(['microphone']);
const tieniFlusso = () => {
  const vero = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
  navigator.mediaDevices.getUserMedia = (q) => vero(q).then((s) => (window.flusso = s));
};

/* ---------- Le prove ---------- */
const prove = {};
for (const [suono, atteso] of Object.entries({ voce: /^$/, poco: /^$/, silenzio: /quasi niente/, bassa: /un po' bassa/, forte: /troppo forte/, rumore: /rumore forte/ })) {
  prove['microfono: ' + suono] = async () => {
    const p = await apri(suono, { prima: comEra }); await registra(p, 2600);
    assert.match(await avvisi(p), atteso); await scatta(p, suono);
    await tocca(p, 'Per oggi basta');
    const r = riapri(await salvaFile(p, suono), suono);
    assert.strictEqual(r.righe.length, 1);
    assert.ok(r.righe[0].durata > 2 && r.righe[0].durata < 4.5, 'durata ' + r.righe[0].durata);
    if (atteso.source === '^$') assert.doesNotMatch(r.detto, /riascoltare per primi/);
    else assert.match(r.detto, /riascoltare per primi/);
    return p;
  };
}
Object.assign(prove, {
  'permesso negato due volte, poi concesso': async () => {
    const p = await apri('voce', { lancio: { chiede: 1 } });
    await tocca(p, 'Registra'); await p.getByText('Il microfono è chiuso').waitFor(); await scatta(p, 'negato');
    await tocca(p, 'Riprova'); await p.getByText('Il microfono è ancora chiuso').waitFor();
    await tocca(p, 'Torna indietro'); assert.match(await dove(p), /Frase 1 di 12/);
    await concedi(p);
    await registra(p); assert.match(await p.locator('.bene').textContent(), /Registrata/);
    return p;
  },
  'iPhone: 61 registrazioni in mp4, ognuna torna al suo posto': async () => {
    const brani = [];
    for (let i = 0; i < 63; i++) {
      ff('-f', 'lavfi', '-i', `sine=f=${300 + i * 25}:d=1.2`, '-c:a', 'aac', '-b:a', '64k', f(`i${i}.m4a`)); brani.push(fs.readFileSync(f(`i${i}.m4a`)).toString('base64')); }
    let k = 0;
    const p = await apri('voce', { telefono: IPHONE, prima: comeSafari, con: (c) => c.exposeFunction('brano', () => brani[k++]) });
    await tocca(p, 'Torna indietro');                             // la prova della voce: brano 0
    await registra(p, 500); await tocca(p, 'Avanti, alle frasi');
    for (let i = 0; i < 61; i++) {
      await registra(p, 420);
      if (i === 4) { await registra(p, 420, 'Rifalla'); }          // la quinta rifatta: tutte le note dopo salgono di una
      await tocca(p, 'Va bene, avanti'); if (i === 11 || i === 35) await tocca(p, 'Continuo con');
    }
    await p.getByText('Hai fatto 61 frasi').waitFor(); await scatta(p, 'iphone-fine');
    const file = await salvaFile(p, 'iphone'), r = riapri(file, 'iphone');
    assert.deepStrictEqual(r.righe.map(chi), IDS);
    r.righe.forEach((x, i) => {
      assert.ok(x.file.endsWith('.mp3'), x.file);
      const attesa = 300 + 25 * (i + 1 + (i >= 4 ? 1 : 0)), vera = nota(path.join(f('iphone'), 'audio', x.file));
      assert.ok(Math.abs(attesa - vera) < 9, `${x.riferimento}: ${vera} invece di ${attesa}`);
    });
    assert.ok(fs.readFileSync(path.join(f('iphone'), 'grezzi', 'consenso.m4a')).equals(Buffer.from(brani[0], 'base64')));
    return p;
  },
  'Android: 61 registrazioni vere in webm, byte per byte, e il peso': async () => {
    const p = await apri('voce', { contesto: { userAgent: VECCHIO, viewport: { width: 360, height: 640 } } });
    for (let i = 0; i < 61; i++) { await registra(p, 3000 / 2); await tocca(p, 'Va bene, avanti'); if (i === 11 || i === 35) await tocca(p, 'Continuo con'); }
    const file = await salvaFile(p, 'android'), r = riapri(file, 'android'), su = await archivio(p);
    assert.strictEqual(r.righe.length, 61);
    let secondi = 0;
    r.righe.forEach((x) => {
      secondi += x.durata;
      assert.ok(fs.readFileSync(path.join(f('android'), 'grezzi', x.id + '.webm')).equals(Buffer.from(su[chi(x)], 'base64')), x.riferimento);
    });
    const kb = fs.statSync(file).size / 1000;
    console.log(`       ${Math.round(secondi)} secondi di voce: ${Math.round(kb)} KB, cioè ${(kb / secondi).toFixed(1)} KB al secondo`);
    assert.ok(kb / secondi < 15, 'troppo pesante');
    return p;
  },
  'telefonata: la pagina va dietro, e poi torna': async () => {
    const p = await apri('voce'); await tocca(p, 'Registra'); await p.getByText('Parla adesso').waitFor(); await pausa(1100);
    await p.evaluate(() => { Object.defineProperty(document, 'hidden', { value: true, configurable: true }); document.dispatchEvent(new Event('visibilitychange')); });
    await p.getByRole('button', { name: 'Riascolta' }).waitFor();
    assert.match(await avvisi(p), /si è fermata da sola/); await scatta(p, 'telefonata');
    await p.evaluate(() => { Object.defineProperty(document, 'hidden', { value: false, configurable: true }); document.dispatchEvent(new Event('visibilitychange')); });
    await registra(p, 900, 'Rifalla'); assert.strictEqual(await avvisi(p), '');
    return p;
  },
  'telefonata: il microfono tace, o viene tolto': async () => {
    const p = await apri('voce', { prima: tieniFlusso });
    for (const come of ['mute', 'ended', 'stop']) {
      await tocca(p, 'Registra'); await p.getByText('Parla adesso').waitFor(); await pausa(900);
      await p.evaluate((c) => { const t = window.flusso.getAudioTracks()[0]; if (c === 'stop') t.stop(); else t.dispatchEvent(new Event(c)); }, come);
      await p.getByRole('button', { name: 'Riascolta' }).waitFor(); assert.match(await avvisi(p), /si è fermata da sola/, come);
      await tocca(p, 'Va bene, avanti');
    }
    await tocca(p, 'Registra'); await p.getByText('Parla adesso').waitFor();        // un attimo di silenzio non ferma
    await p.evaluate(() => { const t = window.flusso.getAudioTracks()[0]; t.dispatchEvent(new Event('mute')); setTimeout(() => t.dispatchEvent(new Event('unmute')), 300); });
    await pausa(2000); await p.getByText('Parla adesso').waitFor(); await tocca(p, 'Ho finito');
    await p.getByRole('button', { name: 'Riascolta' }).waitFor(); assert.strictEqual(await avvisi(p), '');
    return p;
  },
  'la domanda sul microfono non compare mai': async () => {
    const p = await apri('voce', { prima: () => { navigator.mediaDevices.getUserMedia = () => new Promise(() => {}); } });
    await tocca(p, 'Registra'); await p.getByText('Non succede niente').waitFor({ timeout: 12000 }); await scatta(p, 'senza-risposta');
    await tocca(p, 'Registro con l\'app'); assert.strictEqual(await p.locator('input[type=file]').count(), 2);
    return p;
  },
  'il telefono non restituisce la registrazione': async () => {
    const p = await apri('voce', { telefono: IPHONE, prima: comeSafari });
    await p.evaluate(() => { window.sordo = true; });
    await tocca(p, 'Registra'); await p.getByText('Parla adesso').waitFor(); await pausa(500); await tocca(p, 'Ho finito');
    await p.getByText('non mi ha dato la registrazione').waitFor(); assert.ok(await p.getByRole('button', { name: 'Registra' }).isVisible());
    return p;
  },
  'un minuto intero, poi si ferma da sola': async () => {
    const p = await apri('voce'); await tocca(p, 'Registra');
    await p.getByRole('button', { name: 'Riascolta' }).waitFor({ timeout: 70000 }); assert.match(await avvisi(p), /Dopo un minuto/);
    await tocca(p, 'Per oggi basta'); const r = riapri(await salvaFile(p, 'minuto'), 'minuto');
    assert.ok(Math.abs(r.righe[0].durata - 60) < 2, r.righe[0].durata);
    return p;
  },
  'tocchi doppi: nessuna frase saltata, nessuna registrazione fermata': async () => {
    const p = await apri('voce');
    const doppio = async (t) => { await pausa(370); const b = await p.getByRole('button', { name: t }).boundingBox(); const x = b.x + b.width / 2, y = b.y + b.height / 2; await p.touchscreen.tap(x, y); await pausa(120); await p.touchscreen.tap(x, y); await pausa(200); };
    await doppio('Registra'); await p.getByText('Parla adesso').waitFor(); await pausa(900);
    await doppio('Ho finito'); await p.getByRole('button', { name: 'Riascolta' }).waitFor();
    await doppio('Va bene, avanti'); assert.match(await dove(p), /Frase 2 di 12/);
    await doppio('Salta questa'); assert.match(await dove(p), /Frase 3 di 12/);
    return p;
  },
  'ricarica a metà registrazione, frase saltata e ripresa': async () => {
    const p = await apri('voce'); await registra(p); await tocca(p, 'Va bene, avanti'); await tocca(p, 'Salta questa');
    await tocca(p, 'Registra'); await p.getByText('Parla adesso').waitFor(); await pausa(500);
    p.on('dialog', (d) => d.accept()); await p.reload();
    await p.getByText('hai fatto una frase').waitFor(); await tocca(p, 'Continua da dove eri'); assert.match(await dove(p), /Frase 3/);
    await tocca(p, 'Torna indietro'); await registra(p); await tocca(p, 'Per oggi basta');     // la saltata, ripresa
    const r = riapri(await salvaFile(p, 'saltata'), 'saltata');
    assert.deepStrictEqual(r.righe.map((x) => x.riferimento), ['F0001', 'F0002']); assert.doesNotMatch(r.detto, /Saltate/);
    return p;
  },
  'la pagina aperta due volte': async () => {
    const p = await apri('voce'), q = await nuovaScheda(p.context(), u);
    await tocca(q, 'Continua da dove eri'); await registra(q); await tocca(q, 'Va bene, avanti'); await registra(q); await q.close();
    await p.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));        // si torna alla prima
    await p.getByText('Frase 2 di 12').waitFor(); await tocca(p, 'Va bene, avanti'); await registra(p); await tocca(p, 'Per oggi basta');
    assert.strictEqual(riapri(await salvaFile(p, 'doppia'), 'doppia').righe.length, 3);
    return p;
  },
  'memoria piena: quello che era salvato resta, e si può mandare': async () => {
    const p = await apri('voce', { prima: () => {
      const vero = IDBObjectStore.prototype.put;
      IDBObjectStore.prototype.put = function (v, k) { if (/^audio-F000[2-9]/.test(k)) throw new DOMException('', 'QuotaExceededError'); return vero.call(this, v, k); };
    } });
    await registra(p); await tocca(p, 'Va bene, avanti'); await registra(p); assert.match(await avvisi(p), /Non chiudere questa pagina/); await scatta(p, 'piena');
    await tocca(p, 'Per oggi basta'); assert.strictEqual(riapri(await salvaFile(p, 'piena'), 'piena').righe.length, 2);
    p.on('dialog', (d) => d.accept()); await p.reload(); await p.getByText('hai fatto una frase').waitFor();
    await tocca(p, 'Continua da dove eri'); await tocca(p, 'Per oggi basta'); assert.strictEqual(riapri(await salvaFile(p, 'piena2'), 'piena2').righe.length, 1);
    return p;
  },
  'il telefono ha perso un audio, o chiuso l\'archivio': async () => {
    const p = await apri('voce', { prima: () => {
      const vero = IDBDatabase.prototype.transaction;
      IDBDatabase.prototype.transaction = function (...a) { if (window.chiudi) { window.chiudi = false; this.close(); } return vero.apply(this, a); };
    } });
    await registra(p); await p.evaluate(() => { window.chiudi = true; });                 // Safari, dopo una pausa lunga
    await tocca(p, 'Va bene, avanti'); await registra(p); assert.strictEqual(await avvisi(p), '');
    const via = () => p.evaluate(() => new Promise((ok) => { const r = indexedDB.open('registrazioni-ferrarese', 1); r.onsuccess = () => { const t = r.result.transaction('cose', 'readwrite'); t.objectStore('cose').delete('audio-F0001'); t.oncomplete = () => { r.result.close(); ok(); }; }; }));
    await via(); await p.reload(); await p.getByText('hai fatto una frase').waitFor(); await tocca(p, 'Continua da dove eri');
    await tocca(p, 'Torna indietro'); await registra(p); await p.reload(); await tocca(p, 'Continua da dove eri'); await via();   // e adesso a pagina aperta
    await tocca(p, 'Per oggi basta'); await p.getByText('ha perso una registrazione').waitFor(); await scatta(p, 'perso');
    assert.strictEqual(riapri(await salvaFile(p, 'perso'), 'perso').righe.length, 1);
    return p;
  },
  'condivisione: annullata, rifiutata, senza risposta, assente': async () => {
    const p = await apri('voce', { prima: () => {
      window.volte = 0; navigator.canShare = () => window.come !== 'no';
      navigator.share = () => { window.volte++; return window.come === 'mai' ? new Promise(() => {}) : window.come ? Promise.reject(new DOMException('', window.come)) : Promise.resolve(); };
    } });
    await registra(p); await tocca(p, 'Per oggi basta');
    const come = (c) => p.evaluate((x) => { window.come = x; window.volte = 0; }, c);
    await come('AbortError'); await tocca(p, 'Manda con WhatsApp'); await p.getByText('Non è partito niente').waitFor(); await scatta(p, 'annullata');
    await come('NotAllowedError'); await tocca(p, 'Manda con WhatsApp'); await p.getByText('Da qui non riesco').waitFor();
    await come('mai'); await tocca(p, 'Manda con WhatsApp'); await tocca(p, 'Manda con WhatsApp'); assert.strictEqual(await p.evaluate(() => window.volte), 1, 'il doppio tocco apre una volta sola');
    assert.strictEqual(riapri(await salvaFile(p, 'altro'), 'altro').righe.length, 1);
    await pausa(3100); await come(''); await tocca(p, 'Manda con WhatsApp'); await p.getByText('Guarda nella chat').waitFor();
    await tocca(p, 'Torna alle frasi'); await come('no'); await tocca(p, 'Per oggi basta'); await p.getByRole('button', { name: 'Salva il file' }).waitFor();
    return p;
  },
  'il telefono che corregge da solo la voce bassa': async () => {
    const p = await apri('bassa'); await registra(p, 2600); console.log('       con le correzioni di Chrome: ' + (await avvisi(p) || 'nessun avviso')); return p;
  },
  'dentro un\'altra app (WhatsApp, Facebook)': async () => {
    for (const ua of [VECCHIO.replace(' Mobile', ' Mobile').replace('SM-J530F)', 'SM-J530F; wv)'), IPHONE.userAgent.replace(/ Safari\/\S+| Version\/\S+/g, '') + ' [FBAN/FBIOS]']) {
      const p = await apri('voce', { vuota: 1, contesto: { userAgent: ua } });
      assert.match(await avvisi(p), /dentro un'altra app/); assert.ok(await p.getByRole('button', { name: 'Preferisco i messaggi vocali' }).isVisible());
      await scatta(p, 'altra-app'); if (/FBAN/.test(ua)) return p; await p.context().close();
    }
  },
  'browser normali: nessun allarme sulle altre app': async () => {
    for (const ua of [VECCHIO, IPHONE.userAgent, ANDROID.userAgent, IPHONE.userAgent.replace(/Version\/\S+/, 'CriOS/131.0.6778.73')]) {
      const p = await apri('voce', { vuota: 1, contesto: { userAgent: ua } }); assert.strictEqual(await avvisi(p), '', ua); await p.context().close(); }
  },
  'indirizzo http, senza la s': async () => {
    const p = await apri('voce', { vuota: 1, indirizzo: u.replace('localhost', 'pagina.test') });
    assert.match(await avvisi(p), /non può usare il microfono/); await scatta(p, 'http');
    await tocca(p, 'Preferisco i messaggi vocali'); assert.strictEqual(await p.locator('#frasi li:visible').count(), 61);
    await p.goBack(); await p.getByRole('button', { name: 'Cominciamo' }).waitFor();
    return p;
  },
  'allegato di Android (content://), origine chiusa davvero': async () => {
    const p = await apri('voce', { vuota: 1, indirizzo: u + 'chiusa' }), q = p.frame('x');
    await q.locator('#app h1').waitFor();
    assert.strictEqual(await q.evaluate(() => { try { indexedDB.open('x'); return 'aperto'; } catch (e) { return e.name; } }), 'SecurityError');
    const t = async (x) => { await pausa(370); await q.getByRole('button', { name: x }).click(); await pausa(370); };
    await t('Cominciamo'); await t('Avanti'); await q.locator('#app').getByText('Solo uso interno').click(); await t('Avanti');
    await q.locator('#app').getByText('No.', { exact: true }).click(); await t('Avanti'); await q.locator('#app').getByText('No, la mia voce').click(); await t('Avanti'); await q.fill('#nome', 'x'); await t('Avanti');
    await q.fill('#luogo', 'Goro'); await q.locator('#app').getByText('Verso il mare').click(); await t('Avanti'); await pausa(400); await q.check('#adulto'); await q.check('#accordo'); await t('Avanti');
    await t('Registra'); await q.getByText(/Il microfono è chiuso|Non riesco a usare/).waitFor();
    if (await q.getByRole('button', { name: 'Registro con l\'app' }).count()) await t('Registro con l\'app');
    await q.locator('input[type=file]').first().setInputFiles({ name: 'v.wav', mimeType: 'audio/wav', buffer: fs.readFileSync(f('voce.wav')) });
    await t('Avanti, alle frasi');
    await q.locator('input[type=file]').first().setInputFiles({ name: 'v.wav', mimeType: 'audio/wav', buffer: fs.readFileSync(f('voce.wav')) });
    await q.getByText('Non chiudere questa pagina').waitFor(); await t('Per oggi basta'); await q.getByRole('button', { name: 'Salva il file' }).waitFor();
    return p;
  },
  'il file più pesante possibile': async () => {
    const p = await apri('voce', { prima: () => { delete window.MediaRecorder; navigator.canShare = () => true; navigator.share = async (d) => { window.peso = d.files[0].size; window.testo = await d.files[0].slice(-3).text(); }; } });
    ff('-f', 'lavfi', '-i', 'anoisesrc=d=61', '-ar', '48000', '-ac', '1', f('grosso.wav'));
    const buffer = fs.readFileSync(f('grosso.wav')); assert.ok(buffer.length > 5.8e6 && buffer.length < 6e6);
    for (let i = 0; i < 6; i++) {
      await p.locator('input[type=file]').first().setInputFiles({ name: 'g.wav', mimeType: 'audio/wav', buffer });
      if (i < 5) { await p.getByRole('button', { name: 'Riascolta' }).waitFor(); await tocca(p, 'Va bene, avanti'); }
    }
    await p.getByText('Per un file solo basta così').waitFor(); await tocca(p, 'Per oggi basta');
    await tocca(p, 'Manda con WhatsApp'); await p.getByText('Guarda nella chat').waitFor();
    const peso = await p.evaluate(() => window.peso); console.log(`       il più pesante: ${Math.round(peso / 1e6)} MB`);
    assert.ok(peso < 50 * 1024 * 1024, 'oltre il limite di Chrome'); return p;
  },
  '320 px, caratteri doppi, contrasto e lettore di schermo': async () => {
    const axe = process.env.AXE; if (!axe) console.log('       (senza AXE= il contrasto non si misura)');
    for (const doppi of [false, true]) {
      const p = await apri('bassa', { vuota: 1, lancio: { chiede: 1 }, contesto: { viewport: { width: 320, height: 568 } },
        prima: (d) => { if (d) document.addEventListener('DOMContentLoaded', () => { document.documentElement.style.fontSize = '32px'; }); }, dato: doppi });
      const guarda = async (nome) => {
        await pausa(100);
        const m = await p.evaluate(() => {
          const w = document.documentElement.clientWidth, visibili = [].filter.call(document.querySelectorAll('main *'), (e) => e.getBoundingClientRect().width);
          return { fuori: visibili.filter((e) => { const r = e.getBoundingClientRect(); return r.right > w + 1 || r.left < -1; }).length + document.documentElement.scrollWidth - w,
            tagliati: visibili.filter((e) => /^(BUTTON|P|LABEL|H1|SPAN)$/.test(e.tagName) && e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).display !== 'inline').map((e) => e.textContent),
            piccoli: [].filter.call(document.querySelectorAll('button, .bottone, .scelta'), (e) => { const h = e.getBoundingClientRect().height; return h && h < 48; }).length,
            // Una parola di un tasto, di un titolo o di una frase spezzata in due righe.
            spezzate: [].reduce.call(document.querySelectorAll('#app button, #app h1, #app .frase, #app .bene, #app .scelta span'), (t, e) => {
              const g = document.createTreeWalker(e, NodeFilter.SHOW_TEXT); let x;
              while ((x = g.nextNode())) for (const m of x.data.matchAll(/[^\s']+/g)) {
                const r = document.createRange(); r.setStart(x, m.index); r.setEnd(x, m.index + m[0].length);
                if (new Set([].map.call(r.getClientRects(), (q) => Math.round(q.top))).size > 1) t.push(m[0]);
              } return t; }, []),
            fuoco: document.activeElement && document.activeElement.tagName };
        });
        assert.deepStrictEqual(m, { fuori: 0, tagliati: [], piccoli: 0, spezzate: [], fuoco: 'H1' }, nome);
        const nomi = (await p.locator('#app').ariaSnapshot()).split('\n').filter((r) => /button|checkbox|radio|textbox/.test(r));
        nomi.forEach((r) => { assert.match(r, /"[^"]{3,}"/, nome + ' senza nome: ' + r); assert.doesNotMatch(r, /[●■▶‹]/, nome + ': ' + r); });
        if (axe) {
          await p.evaluate(fs.readFileSync(axe, 'utf8') + ';0');
          const v = await p.evaluate(() => window.axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] }).then((r) => r.violations.map((x) => x.id + ': ' + x.nodes.map((k) => k.html.slice(0, 90)).join(' ; '))));
          assert.deepStrictEqual(v, [], nome);
        }
        await scatta(p, '320' + (doppi ? 'x2' : '') + '-' + nome);
      };
      await guarda('benvenuto'); await tocca(p, 'Cominciamo'); await guarda('perche'); await tocca(p, 'Avanti'); await tocca(p, 'Avanti'); await guarda('usi-avviso');
      await pausa(400); await p.locator('#app').getByText('Si può usare nel').click(); await tocca(p, 'Avanti'); await guarda('programma'); await pausa(300); await p.locator('#app').getByText('Sì, la registrazione').click(); await tocca(p, 'Avanti'); await guarda('imita'); await pausa(300); await p.locator('#app').getByText('No, la mia voce').click(); await tocca(p, 'Avanti');
      await guarda('chi'); await p.fill('#nome', 'una voce'); await tocca(p, 'Avanti'); await guarda('dove'); await p.fill('#luogo', 'Goro'); await pausa(400); await p.getByText('Verso il mare').click(); await tocca(p, 'Avanti');
      await guarda('ripensarci'); await pausa(300); await p.check('#adulto'); await p.check('#accordo'); await tocca(p, 'Avanti'); await guarda('voce');
      await tocca(p, 'Registra'); await p.getByText('Il microfono è chiuso').waitFor(); await guarda('negato');
      await concedi(p);
      await tocca(p, 'Riprova'); await p.getByText('Parla adesso').waitFor(); await guarda('parla'); await pausa(1200); await tocca(p, 'Ho finito'); await p.getByRole('button', { name: 'Riascolta' }).waitFor(); await guarda('fatta');
      await tocca(p, 'Avanti, alle frasi'); await guarda('frase');
      for (let i = 0; i < 12; i++) await tocca(p, 'Salta questa'); await guarda('pausa'); await tocca(p, 'Continuo'); await guarda('parola'); for (let i = 0; i < 24; i++) await tocca(p, 'Salta questa'); await tocca(p, 'Continuo con i modi'); await guarda('modo'); await registra(p); await tocca(p, 'Per oggi basta');
      await p.getByRole('button', { name: 'Salva il file' }).waitFor(); 
      await p.evaluate(() => { const t = document.querySelector('#app h1'); document.querySelectorAll('#frasi li').forEach((l) => { const q = document.createElement('p'); q.className = 'frase'; q.textContent = l.textContent; t.after(q); }); });
      await guarda('tutte-le-frasi'); await p.evaluate(() => document.querySelectorAll('#app .frase').forEach((q) => q.remove()));
      await guarda('fine'); assert.deepStrictEqual(p.context().errori, []);
      if (doppi) return p; await p.context().close();
    }
  }
});

(async () => {
  await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
  u = 'http://localhost:' + server.address().port + '/';
  const coda = Object.entries(prove).filter(([k]) => k.includes(solo)); let male = 0;
  await Promise.all([0, 1, 2].map(async () => {      // tre alla volta: quasi tutto è attesa
    for (let x; (x = coda.shift());) {
      const da = Date.now();
      try {
        const p = await x[1](); if (p) { assert.deepStrictEqual(p.context().errori, []); await p.context().close(); }
        console.log(`ok     ${x[0]} (${Math.round((Date.now() - da) / 1000)} s)`);
      } catch (e) { male++; console.log('MALE   ' + x[0] + '\n' + (e.stack || e).toString().split('\n').slice(0, 22).join('\n')); }
    }
  }));
  for (const b of Object.values(browser)) await (await b).close();
  server.close(); fs.rmSync(temp, { recursive: true, force: true });
  process.exit(male ? 1 : 0);
})();
