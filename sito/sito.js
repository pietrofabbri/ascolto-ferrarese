/* Il ferrarese di casa: scrivere, correggere, pronunciare.

   Tutto si salva prima sul telefono (IndexedDB) e poi parte da solo verso il
   server. Se manca la rete resta in attesa e riparte. Il registratore viene da
   registrazioni/pagina.html, provato su telefoni veri e simulati. */
(function () {
  'use strict';
  const SERVER = 'https://bqkpaijsrbmxxrybdbpl.supabase.co/rest/v1/rpc/raccogli';
  // Chiave pubblicabile: non apre niente da sola. Serve anche quella del link.
  const PUBBLICA = 'sb_publishable_yR6D3CztXgJe6vfLA_4HCA_UxaMePhZ';
  const TESTO_ACCORDO = '2026-12-26-a';
  const MAX_SECONDI = 60, MAX_FILE = 1.4e6;
  const D = window.DOMANDE;
  const IDEE = ['Un modo di dire che usavano i tuoi nonni', 'Come si chiama una cosa che c\'è in cucina', 'Una frase che dicevi ai figli da piccoli',
    'Un piatto che si faceva la domenica', 'Una parola che oggi non usa più nessuno', 'Come si dice quando uno è testardo', 'Un soprannome, e perché',
    'Una frase per quando c\'è la nebbia', 'Come si chiama un attrezzo di campagna', 'Quello che si dice quando uno arriva tardi',
    'Un proverbio sul tempo', 'Un modo gentile di dire a uno che sbaglia', 'Una parola che a Ferrara si dice e in campagna no'];

  /* ---------- La chiave del link ---------- */
  const app = document.getElementById('app');
  let chiave = (location.hash.match(/[#&]k=([\w-]{20,100})/) || [])[1] || '';
  try { if (chiave) localStorage.setItem('ferrarese-chiave', chiave); else chiave = localStorage.getItem('ferrarese-chiave') || ''; } catch (e) {}
  const DISPENSA = 'ferrarese-' + (chiave ? chiave.slice(0, 8) : 'prova');

  /* ---------- Quello che la pagina ricorda ---------- */
  const nuovo = () => ({ accordo: '', accordoMandato: false, righe: {}, punto: {} });
  let stato = nuovo(), base = null, memoria = {}, salvaQui = false;
  function apriBase() {
    return new Promise((ok) => {
      let finito = false;
      const fine = (b) => { if (!finito) { finito = true; base = b; salvaQui = !!b; ok(); } };
      setTimeout(() => fine(null), 3000);
      try {
        const r = indexedDB.open(DISPENSA, 1);
        r.onupgradeneeded = () => r.result.createObjectStore('cose');
        r.onsuccess = () => fine(r.result);
        r.onerror = r.onblocked = () => fine(null);
      } catch (e) { fine(null); }
    });
  }
  function unaVolta(modo, fai) {
    return new Promise((ok, no) => {
      try {
        const t = base.transaction('cose', modo), r = fai(t.objectStore('cose'));
        t.oncomplete = () => ok(r && r.result);
        t.onerror = t.onabort = () => no(t.error);
      } catch (e) { no(e); }
    });
  }
  // Dopo una pausa lunga alcuni telefoni chiudono l'archivio: si riapre una volta.
  const conBase = (modo, fai) => unaVolta(modo, fai).catch((e) => {
    if (e && e.name === 'QuotaExceededError') throw e;
    return apriBase().then(() => { if (!base) throw e; return unaVolta(modo, fai); });
  });
  function metti(k, v) {
    memoria[k] = v;
    if (!salvaQui) return Promise.resolve();
    return conBase('readwrite', (s) => s.put(v, k)).then(() => { if (k !== 'stato') delete memoria[k]; }, () => { salvaQui = false; });
  }
  function prendi(k) {
    if (k in memoria) return Promise.resolve(memoria[k]);
    return base ? conBase('readonly', (s) => s.get(k)).catch(() => undefined) : Promise.resolve(undefined);
  }
  function togli(k) { delete memoria[k]; return base ? conBase('readwrite', (s) => s.delete(k)).catch(() => {}) : Promise.resolve(); }
  const salva = () => metti('stato', JSON.parse(JSON.stringify(stato)));

  /* ---------- Il server ---------- */
  let mandando = false, prossimo = 0, guasto = '', ripeti = false;
  async function chiama(richiesta) {
    const c = new AbortController(), t = setTimeout(() => c.abort(), 45000);
    try {
      const r = await fetch(SERVER, { method: 'POST', signal: c.signal, credentials: 'omit', referrerPolicy: 'no-referrer',
        headers: { 'content-type': 'application/json', apikey: PUBBLICA }, body: JSON.stringify({ chiave: chiave, richiesta: richiesta }) });
      if (r.status === 400 || r.status === 413) return { ok: false, motivo: 'rifiutata' };   // non passerà mai: non blocca le altre
      if (!r.ok) throw new Error('server ' + r.status);
      return await r.json();
    } finally { clearTimeout(t); }
  }
  const inAttesa = () => Object.values(stato.righe).filter((r) => (r.daMandare && !r.rifiutata) || r.daTogliere).length;
  function base64(buffer) {
    return new Promise((ok, no) => {
      const r = new FileReader();
      r.onload = () => ok(r.result.slice(r.result.indexOf(',') + 1)); r.onerror = () => no(r.error);
      r.readAsDataURL(new Blob([buffer]));
    });
  }
  function serve(risposta) {     // il link non vale più: si smette di provare
    if (!risposta.ok && risposta.motivo === 'link') { guasto = 'link'; throw new Error('link'); }
    return risposta;
  }
  async function manda() {
    if (!chiave || guasto === 'link' || occupato) return;
    if (mandando) { ripeti = true; return; }
    mandando = true; ripeti = false; clearTimeout(prossimo); segnaInvio();
    try {
      if (stato.accordo && !stato.accordoMandato) {
        if (serve(await chiama({ azione: 'accordo', testo: stato.accordo })).ok) { stato.accordoMandato = true; await salva(); }
      }
      for (const id of Object.keys(stato.righe)) {
        const r = stato.righe[id];
        if (!r || occupato) continue;
        if (r.daTogliere) {
          if (serve(await chiama({ azione: 'togli', id: id })).ok && stato.righe[id] === r && r.daTogliere) { delete stato.righe[id]; await salva(); }
        } else if (r.daMandare && !r.rifiutata) {
          const quando = r.quando, conVoce = r.voce && r.voce.mandata !== r.voce.quando, quale = conVoce && r.voce.quando;
          const richiesta = { azione: 'salva', riga: { id: id, parte: r.parte, domanda: r.domanda || '', italiano: r.italiano || '',
            proposta: r.proposta || '', ferrarese: r.ferrarese || '', esito: r.esito, quando: quando } };
          if (conVoce) {
            const x = await prendi('audio-' + id);
            if (x) richiesta.voce = { tipo: r.voce.tipo, durata: r.voce.durata, avvisi: r.voce.avvisi, quando: quale, base64: await base64(x) };
          }
          const esito = serve(await chiama(richiesta));
          if (esito.ok) { if (conVoce && r.voce.quando === quale) r.voce.mandata = quale; if (r.quando === quando) r.daMandare = false; }
          else if (esito.motivo === 'consenso') { stato.accordoMandato = false; ripeti = true; break; }
          else r.rifiutata = true;
          await salva();
        }
        segnaInvio();
      }
      guasto = '';
    } catch (e) { if (guasto !== 'link') guasto = 'rete'; ripeti = false; }
    mandando = false; segnaInvio();
    if (ripeti) prossimo = setTimeout(manda, 500);
    else if (inAttesa() && guasto !== 'link') prossimo = setTimeout(manda, 30000);
  }
  async function recupera() {      // quello che c'è già sul server, fatto da un altro telefono o prima di una pulizia
    if (!chiave) return;
    try {
      const r = serve(await chiama({ azione: 'leggi' }));
      if (!r.ok) return;
      guasto = '';
      if (!stato.accordo && r.consenso === TESTO_ACCORDO) { stato.accordo = r.consenso; stato.accordoMandato = true; }
      r.righe.forEach((x) => {
        const mia = stato.righe[x.id];
        if (mia && (mia.daMandare || mia.daTogliere || new Date(mia.quando) >= new Date(x.quando))) return;
        stato.righe[x.id] = { parte: x.parte, domanda: x.domanda, italiano: x.italiano, proposta: x.proposta, ferrarese: x.ferrarese,
          esito: x.esito, quando: x.quando, voceLontana: x.voce };
      });
      await salva();
    } catch (e) { if (guasto !== 'link') guasto = 'rete'; }
  }
  function segnaInvio() {
    const s = document.getElementById('invio'); if (!s) return;
    const n = inAttesa(), rifiutate = Object.values(stato.righe).filter((r) => r.rifiutata).length;
    let t = '', male = false;
    if (!chiave) { t = 'Prova: non parte niente'; male = true; }
    else if (guasto === 'link') { t = 'Il link non vale più'; male = true; }
    else if (n) { t = mandando ? 'Sto mandando…' : 'Da mandare: ' + n; male = !mandando && !!guasto; }
    else if (rifiutate) { t = 'Non mandate: ' + rifiutate; male = true; }
    else if (tutte().length) t = '✓ Tutto mandato';
    if (s.textContent !== t) s.textContent = t;
    s.className = male ? 'fermo' : '';
  }
  window.addEventListener('online', manda);

  /* ---------- Piccoli aiuti ---------- */
  function el(nome, attr, ...figli) {
    const n = document.createElement(nome);
    for (const k in attr || {}) {
      if (k === 'click') n.addEventListener('click', attr[k]);
      else if (attr[k] !== null && attr[k] !== false && attr[k] !== undefined) n.setAttribute(k, attr[k] === true ? '' : attr[k]);
    }
    figli.flat(9).forEach((f) => { if (f) n.append(f); });
    return n;
  }
  const p = (testo, classe) => el('p', { 'class': classe }, testo);
  const tasto = (testo, classe, fai) => el('button', { type: 'button', 'class': classe, click: fai }, testo);
  const segno = (s, testo) => [el('span', { 'aria-hidden': 'true' }, s + ' '), testo];
  const titolo = (t) => el('h1', { tabindex: '-1' }, t);
  const avviso = (t) => el('p', { 'class': 'avviso', role: 'alert' }, t);
  const tutte = () => Object.keys(stato.righe).filter((k) => !stato.righe[k].daTogliere);
  const riga = (id) => { const r = stato.righe[id]; return r && !r.daTogliere ? r : null; };
  const adesso = () => new Date().toISOString();

  /* ---------- Le schermate ---------- */
  let vista = { nome: 'casa' }, giro = 0, cambiata = 0, occupato = null, suono = null, indirizzo = '', usaApp = false, bozza = null;
  // Un tocco doppio cadrebbe sul tasto della schermata dopo: il secondo non conta.
  document.addEventListener('click', (e) => {
    if (Date.now() - cambiata < 350 && e.detail > 0 && app.contains(e.target)) { e.preventDefault(); e.stopPropagation(); }
  }, true);
  function schermo(cose, senzaTesta) {
    app.textContent = '';
    if (!senzaTesta) app.append(el('div', { 'class': 'testa' },
      vista.nome === 'casa' ? el('span') : tasto(segno('‹', 'Indietro'), 'piano', indietro),
      el('span', { id: 'invio', role: 'status' })));
    cose.flat(9).forEach((c) => { if (c) app.append(c); });
    cambiata = Date.now(); window.scrollTo(0, 0); segnaInvio();
    const h = app.querySelector('h1'); if (h) h.focus({ preventScroll: true });
  }
  function mostra(messaggio) {
    giro++; fermaSuono();
    if (!stato.accordo) { vista = { nome: 'casa' }; return schermo([messaggio ? avviso(messaggio) : null, benvenuto()], true); }
    schermo([messaggio ? avviso(messaggio) : null,
      !salvaQui && chiave && inAttesa() ? avviso('Non chiudere la pagina finché in alto non leggi «Tutto mandato»: questo telefono non riesce a conservarla.') : null,
      SCHERMATE[vista.nome]()]);
  }
  function vai(v) { if (vista.nome === 'casa' && v.nome !== 'casa') segna(); vista = v; bozza = null; mostra(); manda(); }
  function genitore() {
    if (vista.nome === 'scheda') return vista.da === 'mie' ? { nome: 'mie' } : { nome: 'argomenti', parte: vista.parte };
    if (vista.nome === 'scrivi' && vista.id && vista.da === 'mie') return { nome: 'mie' };
    return { nome: 'casa' };
  }
  function perso() { return bozza && bozza.cambiata && !window.confirm('Non hai salvato quello che hai scritto. Esci lo stesso?'); }
  function indietro() { if (!perso()) vai(genitore()); }
  function segna() { try { history.pushState({ dentro: 1 }, ''); } catch (e) {} }
  window.addEventListener('popstate', () => {
    if (occupato) { if (occupato.ferma) occupato.ferma(); segna(); return; }
    if (vista.nome === 'casa') return;
    if (perso()) { segna(); return; }
    const v = genitore(); vai(v); if (v.nome !== 'casa') segna();
  });
  window.addEventListener('beforeunload', (e) => {
    if (occupato || (bozza && bozza.cambiata) || (!salvaQui && chiave && inAttesa())) { e.preventDefault(); e.returnValue = ''; }
  });

  function accordo() { return document.getElementById('t-accordo').content.cloneNode(true); }
  function benvenuto() {
    return [titolo('Il ferrarese di casa'), p('Qui puoi scrivere, correggere e dire a voce il ferrarese come lo parli tu.'),
      dentroApp ? avviso('La pagina è aperta dentro un\'altra app, e il microfono può non andare. Tocca i tre puntini in alto e scegli «Apri nel browser».') : null,
      accordo(), p('Toccando il tasto dici che sei d\'accordo e che hai più di 18 anni.', 'aiuto'),
      tasto('Va bene, cominciamo', 'avanti', () => { stato.accordo = TESTO_ACCORDO; stato.accordoMandato = false; salva(); mostra(); manda(); })];
  }
  const fatte = (righe) => righe.filter((d) => riga(d.id)).length;
  const SCHERMATE = {
    casa() {
      const n = tutte().length;
      const porta = (c, nome, testo, v) => tasto([el('b', {}, nome), el('span', {}, testo)], 'porta ' + c, () => vai(v));
      return [titolo('Il ferrarese di casa'),
        guasto === 'link' ? avviso('Questo link non funziona più. Quello che hai fatto è ancora qui: avvisa chi te l\'ha mandato.') : null,
        porta('p1', 'Scrivi', 'Una parola o una frase che ti viene in mente', { nome: 'scrivi' }),
        porta('p2', 'Correggi', 'Guarda come l\'ho scritta io: è giusta?', { nome: 'argomenti', parte: 'correggi' }),
        porta('p3', 'Pronuncia', 'Leggi e dilla a voce', { nome: 'argomenti', parte: 'pronuncia' }),
        n ? tasto(['Quello che ho fatto', el('small', {}, String(n))], 'voce', () => vai({ nome: 'mie' })) : null,
        tasto('A che cosa serve, e i miei dati', 'piano', () => vai({ nome: 'dati' }))];
    },
    argomenti() {
      const parte = vista.parte;
      return [titolo(parte === 'correggi' ? 'Che cosa correggiamo?' : 'Che cosa mi dici?'),
        p('Scegli un argomento. Puoi fermarti quando vuoi.', 'aiuto'),
        D[parte].map((g, i) => {
          const f = fatte(g.righe);
          return tasto([el('span', {}, g.titolo), el('small', {}, f === g.righe.length ? '✓ finito' : f + ' di ' + g.righe.length)], 'voce', () => {
            let k = g.righe.findIndex((d) => !riga(d.id)); if (k < 0) k = 0;
            vai({ nome: 'scheda', parte: parte, g: i, k: k });
          });
        })];
    },
    scheda: scheda,
    scrivi: scrivi,
    mie() {
      const ids = tutte().sort((a, b) => stato.righe[b].quando < stato.righe[a].quando ? -1 : 1);
      return [titolo('Quello che ho fatto'), ids.length ? p('Tocca una riga per cambiarla o cancellarla.', 'aiuto') : p('Non c\'è ancora niente.'),
        ids.slice(0, vista.quante || 40).map((id) => {
          const r = stato.righe[id], voce = r.voce || r.voceLontana;
          return tasto([el('span', {}, r.ferrarese || r.proposta || (voce ? 'Solo a voce' : '…'), el('em', {}, r.italiano || '')),
            el('small', {}, r.rifiutata ? 'non mandata' : (r.esito === 'non_so' ? 'non lo so' : r.esito === 'giusta' ? 'giusta' : r.esito === 'cambiata' ? 'corretta' : '') + (voce ? ' 🎤' : ''))], 'voce', () => riapri(id));
        }),
        ids.length > (vista.quante || 40) ? tasto('Fammi vedere le altre', '', () => { vista.quante = (vista.quante || 40) + 40; mostra(); }) : null];
    },
    dati() {
      return [titolo('A che cosa serve'), accordo(), el('hr'),
        tasto('Cancella tutto quello che ho mandato', 'piano', cancellaTutto)];
    }
  };
  async function cancellaTutto() {
    if (!window.confirm('Cancello tutte le parole e tutte le registrazioni, da qui e dall\'archivio?')) return;
    if (chiave && guasto !== 'link') {
      try { if (!serve(await chiama({ azione: 'togli_tutto' })).ok) throw 0; }
      catch (e) { if (guasto !== 'link') return mostra('Non sono riuscita a cancellare: forse manca internet. Riprova tra poco.'); }
    }
    if (base) await conBase('readwrite', (s) => s.clear()).catch(() => {});
    memoria = {}; stato = nuovo(); bozza = null; vista = { nome: 'casa' }; mostra('Ho cancellato tutto. Grazie lo stesso.');
  }
  function riapri(id) {
    const r = stato.righe[id];
    if (r.parte === 'scrivi') return vai({ nome: 'scrivi', id: id, da: 'mie' });
    for (const parte of ['correggi', 'pronuncia']) for (let g = 0; g < D[parte].length; g++) {
      const k = D[parte][g].righe.findIndex((d) => d.id === id);
      if (k >= 0) return vai({ nome: 'scheda', parte: parte, g: g, k: k, da: 'mie' });
    }
    // La domanda non c'è più nel sito nuovo: la riga si può ancora cambiare.
    vai({ nome: 'scheda', parte: r.parte, sola: { id: id, i: r.italiano, p: r.proposta }, da: 'mie' });
  }

  // Una riga cambia: si salva qui, e poi parte.
  function segnaRiga(id, dati) {
    const r = riga(id) || (stato.righe[id] = {});
    Object.assign(r, dati, { quando: adesso(), daMandare: true }); delete r.rifiutata;
    return salva();
  }
  function cancellaRiga(id) {
    if (!window.confirm('La cancello, voce compresa?')) return;
    if (chiave) stato.righe[id] = { daTogliere: true, quando: adesso() }; else delete stato.righe[id];
    salva().then(() => togli('audio-' + id)); vai(vista.da === 'mie' ? { nome: 'mie' } : genitore());
  }
  const LETTERE = ['à', 'è', 'é', 'ì', 'ò', 'ó', 'ù', 'ś', 'ź', 'ć', 'î', '\''];
  function campo(testo, valore, cambia, lettere) {
    const id = 'c' + Math.random().toString(36).slice(2), t = el('textarea', { id: id, rows: 2, maxlength: 500, autocapitalize: 'sentences',
      autocorrect: lettere ? 'off' : null, spellcheck: lettere ? 'false' : null, autocomplete: 'off' });
    t.value = valore || '';
    t.addEventListener('input', () => cambia(t.value));
    const blocco = el('div', {}, el('label', { 'for': id }, testo), t);
    if (lettere) blocco.append(el('div', { 'class': 'lettere', role: 'group', 'aria-label': 'Lettere con l\'accento' }, LETTERE.map((x) => {
      const b = tasto(x, '', () => {
        t.setRangeText(x, t.selectionStart, t.selectionEnd, 'end'); t.focus(); cambia(t.value);
      });
      b.addEventListener('pointerdown', (e) => e.preventDefault());      // la tastiera resta aperta
      if (x === '\'') b.setAttribute('aria-label', 'apostrofo');
      return b;
    })));
    blocco.campo = t;
    return blocco;
  }

  /* ---------- Correggi e Pronuncia: la stessa scheda ---------- */
  function scheda() {
    const v = vista, g = v.sola ? { titolo: 'Da rivedere', righe: [v.sola] } : D[v.parte][v.g], k = v.k || 0, d = g.righe[k];
    const r = riga(d.id), pronuncia = v.parte === 'pronuncia', haVoce = r && (r.voce || r.voceLontana);
    const dati = (altro) => Object.assign({ parte: v.parte, domanda: d.id, italiano: d.i, proposta: d.p }, altro);
    const passa = (n) => {
      if (v.da === 'mie' || v.sola) return vai({ nome: 'mie' });
      if (k + n >= g.righe.length) { vista = { nome: 'argomenti', parte: v.parte }; bozza = null; mostra(); app.querySelector('h1').after(p('Hai finito «' + g.titolo + '». Grazie!', 'bene')); return manda(); }
      vai({ nome: 'scheda', parte: v.parte, g: v.g, k: Math.max(0, k + n) });
    };
    const scritto = (esito, ferrarese) => segnaRiga(d.id, dati({ esito: esito, ferrarese: ferrarese }));
    const registratore = () => registra(d.id, () => dati(r ? {} : { esito: 'detta', ferrarese: '' }));
    const foglio = pronuncia
      ? el('div', { 'class': 'foglio' }, p(r && r.esito === 'cambiata' ? r.ferrarese : d.p, 'fe'), p(d.i, 'it'))
      : el('div', { 'class': 'foglio' }, p(d.i, 'it'), p(r && r.esito === 'cambiata' ? r.ferrarese : d.p, 'fe'));
    const testa = [p(g.titolo + (g.righe.length > 1 ? ' · ' + (k + 1) + ' di ' + g.righe.length : ''), 'dove'),
      g.righe.length > 1 ? el('div', { 'class': 'barra', 'aria-hidden': 'true' }, (() => { const b = el('i'); b.style.width = Math.round((k + 1) / g.righe.length * 100) + '%'; return b; })()) : null];

    if (bozza && bozza.scrivi) {
      const c = campo('Come la dici tu?', bozza.testo, (t) => { bozza.testo = t; bozza.cambiata = true; ok.disabled = !t.trim(); }, true);
      const ok = tasto('Salva', 'avanti', () => { const t = bozza.testo.trim(); bozza = null; scritto('cambiata', t).then(() => pronuncia ? mostra() : passa(1)); });
      ok.disabled = !bozza.testo.trim();
      setTimeout(() => { if (c.isConnected) { c.campo.focus(); c.campo.setSelectionRange(c.campo.value.length, c.campo.value.length); } }, 0);
      return [testa, titolo('Scrivila come la dici tu'), p(d.i, 'aiuto'), c, p('Non preoccuparti di come si scrive: va bene come ti viene.', 'aiuto'), ok,
        tasto('Lascia stare', 'piano', () => { bozza = null; mostra(); })];
    }
    const correggi = () => { bozza = { scrivi: true, testo: r && r.esito === 'cambiata' ? r.ferrarese : d.p, cambiata: false }; mostra(); };
    const fine = [r ? tasto('Cancella questa risposta', 'piano', () => cancellaRiga(d.id)) : null];
    if (pronuncia) return [testa, titolo('Dilla a voce'), foglio,
      haVoce ? [ascolta(d.id, r), tasto(v.da === 'mie' ? 'Va bene così' : 'Va bene, avanti', 'avanti', () => passa(1)), tasto('Rifalla', '', registratore)]
        : [registraTasti(d.id, registratore, 'grande'), v.da === 'mie' ? null : tasto('Salta questa', '', () => passa(1))],
      tasto('Io la dico in un altro modo', 'piano', correggi), haVoce ? fine : null];
    const gia = r && { giusta: 'Hai detto che è giusta.', cambiata: 'L\'hai corretta tu.', non_so: 'Hai detto che non la sai.' }[r.esito];
    return [testa, titolo(d.b ? 'Come si dice?' : 'È giusta?'),
      foglio, d.b && !(r && r.esito === 'cambiata') ? p('Qui non so dire ' + d.b.map((x) => '«' + x + '»').join(', ') + '. Mi aiuti?', 'aiuto') : null,
      gia ? p(gia, 'bene') : null,
      d.b ? null : tasto('Sì, è giusta', 'avanti', () => scritto('giusta', d.p).then(() => passa(1))),
      tasto(d.b ? 'La scrivo io' : 'No, la dico diversa', d.b ? 'avanti' : '', correggi),
      d.b ? tasto('È giusta così', '', () => scritto('giusta', d.p).then(() => passa(1))) : null,
      haVoce ? [ascolta(d.id, r), tasto('Rifai la voce', 'piano', registratore)] : registraTasti(d.id, registratore, ''),
      gia || haVoce ? tasto('Avanti', '', () => passa(1)) : tasto('Non lo so', '', () => scritto('non_so', '').then(() => passa(1))),
      fine];
  }

  /* ---------- Scrivi ---------- */
  function scrivi() {
    const r = vista.id && riga(vista.id);
    if (!bozza) bozza = { fe: r ? r.ferrarese : '', it: r ? r.italiano : '', idea: '', cambiata: false };
    const id = vista.id = vista.id || 's-' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
    const haVoce = r && (r.voce || r.voceLontana), dati = () => ({ parte: 'scrivi', esito: 'scritta', ferrarese: bozza.fe.trim(), italiano: bozza.it.trim() });
    const idea = p(bozza.idea, 'foglio'); idea.hidden = !bozza.idea;
    const controlla = () => { ok.disabled = !bozza.fe.trim() && !(riga(id) && haVoce); };
    const ok = tasto('Salva', 'avanti', () => {
      const da = vista.da;
      segnaRiga(id, dati()).then(() => { vai(da ? { nome: da } : { nome: 'scrivi' }); if (!da) app.querySelector('h1').after(p('Salvata, grazie! Ne scrivi un\'altra?', 'bene')); });
    });
    controlla();
    return [titolo(r ? 'La tua parola' : 'Scrivi in ferrarese'), idea,
      campo('In ferrarese', bozza.fe, (t) => { bozza.fe = t; bozza.cambiata = true; controlla(); }, true),
      campo('In italiano vuol dire', bozza.it, (t) => { bozza.it = t; bozza.cambiata = true; }),
      haVoce ? [ascolta(id, r), tasto('Rifai la voce', 'piano', () => registra(id, dati))] : registraTasti(id, () => registra(id, dati), ''),
      ok,
      r || bozza.fe ? null : tasto('Non mi viene in mente niente', 'piano', () => {
        let x; do { x = IDEE[Math.floor(Math.random() * IDEE.length)]; } while (x === bozza.idea);
        bozza.idea = x; idea.textContent = x; idea.hidden = false; }),
      r ? tasto('Cancella', 'piano', () => cancellaRiga(id)) : null];
  }

  /* ---------- Registrare e riascoltare (da registrazioni/pagina.html) ---------- */
  const microfono = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder);
  const UA = navigator.userAgent || '';
  const dentroApp = /; wv\)|FBAN|FBAV|Instagram|WhatsApp/.test(UA) || (/iPhone|iPad|iPod/.test(UA) && !/Safari\//.test(UA));
  const AVVISI = {
    interrotta: 'La registrazione si è fermata da sola, forse per una telefonata. Se manca un pezzo, rifalla.',
    lunga: 'Dopo un minuto mi fermo da sola. Se manca un pezzo, rifalla più corta.',
    muta: 'Non ho sentito quasi niente. Se non si sente, rifalla più vicino al telefono.',
    bassa: 'La voce è un po\' bassa. Se si sente poco, rifalla più vicino al telefono.',
    forte: 'La voce è troppo forte. Se gracchia, rifalla più lontano dal telefono.',
    rumore: 'C\'è un rumore forte intorno. Se copre la voce, rifalla in un posto più tranquillo.'
  };
  function giudica(picchi, tagliati) {
    if (picchi.length < 6) return '';
    const ordine = picchi.slice().sort((a, b) => a - b), alto = ordine[ordine.length - 1], fondo = ordine[Math.floor(ordine.length / 10)];
    if (alto < 0.015) return 'muta';
    if (tagliati >= 3 && tagliati > picchi.length / 8) return 'forte';
    if (picchi.length >= 10 && fondo > 0.05 && alto < fondo * 3) return 'rumore';
    return alto < 0.06 ? 'bassa' : '';
  }
  function registraTasti(id, fai, classe) {
    if (microfono && !usaApp) return tasto(segno('●', 'Dilla a voce'), 'registra ' + classe, fai);
    const i = el('input', { type: 'file', accept: 'audio/*', capture: true, 'aria-label': 'Registra con l\'app del telefono' });
    i.addEventListener('change', () => {
      const f = i.files && i.files[0]; if (!f) return;
      const tipo = f.type || 'audio/' + (f.name.split('.').pop() || 'mp4').toLowerCase();
      if (!/^audio\/|^video\/3gpp/.test(tipo)) return mostra('Questo non è un audio. Provane un altro.');
      if (f.size > MAX_FILE) return mostra('Questo audio è troppo lungo. Registrane uno più corto.');
      if (f.size < 200) return mostra('Questo audio è vuoto. Riprova.');
      tieni(id, f, tipo, 0, [], datiDi(id));
    });
    return [el('label', { 'class': 'bottone registra ' + classe }, 'Registra con l\'app del telefono', i),
      microfono ? tasto('Riprova con il microfono', 'piano', () => { usaApp = false; mostra(); }) : null];
  }
  // I dati della riga per una voce arrivata dall'app del telefono.
  function datiDi(id) {
    if (vista.nome === 'scrivi') return () => ({ parte: 'scrivi', esito: 'scritta', ferrarese: bozza.fe.trim(), italiano: bozza.it.trim() });
    const d = vista.sola || D[vista.parte][vista.g].righe[vista.k];
    return () => Object.assign({ parte: vista.parte, domanda: d.id, italiano: d.i, proposta: d.p }, riga(id) ? {} : { esito: 'detta', ferrarese: '' });
  }
  function tieni(id, blob, tipo, durata, avvisi, dati) {
    const r = new FileReader();
    r.onerror = () => mostra('Non riesco a leggere l\'audio. Riprova.');
    r.onload = () => {
      // Prima l'audio, poi la riga: niente resta segnato come detto senza esserlo.
      metti('audio-' + id, r.result).then(() => segnaRiga(id, Object.assign(dati(), { voceLontana: false,
        voce: { tipo: tipo.slice(0, 100), durata: Math.round(durata * 10) / 10, avvisi: avvisi, quando: adesso() } })))
        .then(() => { if (bozza) bozza.cambiata = false; mostra(); });
    };
    r.readAsArrayBuffer(blob);
  }
  function formato() {
    const mp4 = ['audio/mp4;codecs=mp4a.40.2', 'audio/mp4'], altri = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus'];
    const prova = /^Apple/.test(navigator.vendor || '') ? mp4.concat(altri) : altri.concat(mp4);
    return MediaRecorder.isTypeSupported ? prova.find((t) => MediaRecorder.isTypeSupported(t)) || '' : '';
  }
  const spegni = (flusso) => flusso.getTracks().forEach((t) => { t.onended = null; t.stop(); });
  function registra(id, dati) {
    if (occupato) return;
    fermaSuono();
    const qui = ++giro, r = occupato = {};
    const fermo = el('div', { hidden: true }, p('Non succede niente? Torna indietro e riprova, oppure registra con l\'app del telefono.', 'avviso'),
      tasto('Registro con l\'app del telefono', '', () => { occupato = null; usaApp = true; mostra(); }));
    setTimeout(() => { fermo.hidden = false; }, 8000);
    schermo([titolo('Un momento…'), p('Se il telefono chiede di usare il microfono, tocca «Consenti».'), fermo,
      tasto(segno('‹', 'Torna indietro'), 'piano', () => { occupato = null; mostra(); })], true);
    navigator.mediaDevices.getUserMedia({ audio: {
      // La pulizia del rumore può mangiarsi le consonanti in fondo alla parola: si spegne.
      channelCount: 1, noiseSuppression: false, echoCancellation: false, autoGainControl: true } }).then((flusso) => {
      if (qui !== giro) { spegni(flusso); return; }
      r.flusso = flusso;
      const pezzi = [], tipo = formato(), opzioni = { audioBitsPerSecond: 128000 }, traccia = flusso.getAudioTracks()[0];
      if (tipo) opzioni.mimeType = tipo;
      let m, finita = false, sordo;
      try { m = new MediaRecorder(flusso, opzioni); } catch (e) { m = new MediaRecorder(flusso); }
      m.ondataavailable = (e) => { if (e.data && e.data.size) pezzi.push(e.data); };
      m.onerror = () => r.ferma('interrotta');
      r.chiudi = () => {
        finita = true; clearInterval(r.orologio); clearTimeout(sordo); clearTimeout(r.attesa);
        traccia.onmute = traccia.onunmute = null; spegni(flusso);
        if (r.contesto) try { r.contesto.close(); } catch (e) {}
      };
      m.onstop = () => {
        if (finita) return;
        const durata = ((r.a || Date.now()) - r.da) / 1000, avvisi = [r.a ? r.perche : 'interrotta', giudica(r.picchi, r.tagliati)].filter(Boolean);
        r.chiudi(); occupato = null;
        const blob = new Blob(pezzi, { type: m.mimeType || tipo });
        if (blob.size < 200 || durata < 0.4) return mostra('È durata troppo poco. Premi, parla, e poi premi «Ho finito».');
        if (blob.size > MAX_FILE) return mostra('È troppo lunga. Rifalla più corta.');
        tieni(id, blob, blob.type || 'audio/mp4', durata, avvisi, dati);
      };
      r.ferma = (perche) => {
        if (r.a || finita) return;
        r.a = Date.now(); r.perche = perche || '';
        // Un po' di silenzio dopo la parola: serve a chi poi ne studia i suoni.
        setTimeout(() => { if (m.state !== 'inactive') m.stop(); }, perche ? 0 : 300);
        r.attesa = setTimeout(() => { if (finita) return; r.chiudi(); occupato = null; mostra('Il telefono non mi ha dato la registrazione. Riprova.'); }, 5000);
      };
      traccia.onended = () => r.ferma('interrotta');
      traccia.onmute = () => { clearTimeout(sordo); sordo = setTimeout(() => r.ferma('interrotta'), 1500); };
      traccia.onunmute = () => clearTimeout(sordo);
      r.da = Date.now(); r.picchi = []; r.tagliati = 0;
      m.start();
      const x = dati();
      schermoRegistra(r, flusso, x.parte === 'scrivi' ? [x.ferrarese, x.italiano] : [(riga(id) && riga(id).ferrarese) || x.proposta, x.italiano]);
    }).catch((e) => {
      if (r.chiudi) r.chiudi(); else if (r.flusso) spegni(r.flusso);
      if (qui !== giro) return;
      occupato = null;
      const nome = e && e.name;
      if (nome !== 'NotAllowedError' && nome !== 'SecurityError') { usaApp = true; return mostra('Non riesco a usare il microfono da qui. Puoi registrare con l\'app del telefono.'); }
      schermo([titolo('Il microfono è chiuso'), p('Il telefono non mi lascia ascoltare. Forse è stato toccato «Blocca»: succede.'),
        dentroApp ? p('La pagina è aperta dentro un\'altra app: tocca i tre puntini in alto e scegli «Apri nel browser».') : null,
        p('Con Chrome: tocca il simbolo accanto all\'indirizzo, in alto, poi «Autorizzazioni», e accendi il microfono.'),
        p('Con iPhone: tocca il simbolo accanto all\'indirizzo, poi «Impostazioni sito web», «Microfono», «Consenti».'),
        tasto('Riprova', 'avanti', () => registra(id, dati)),
        tasto('Registro con l\'app del telefono', '', () => { usaApp = true; mostra(); }),
        tasto(segno('‹', 'Torna indietro'), 'piano', () => mostra())], true);
    });
  }
  function schermoRegistra(r, flusso, testi) {
    const tempo = p('0 secondi', 'dove'), ago = el('i');
    schermo([titolo('Parla adesso'), testi[0] || testi[1] ? el('div', { 'class': 'foglio' }, testi[0] ? p(testi[0], 'fe') : null, testi[1] ? p(testi[1], 'it') : null) : null,
      el('div', { 'class': 'livello', 'aria-hidden': 'true' }, ago), tasto(segno('■', 'Ho finito'), 'ferma grande', () => r.ferma()), tempo,
      p('Dilla con calma, come la dici di solito.', 'aiuto')], true);
    let analisi, dati;
    try {
      r.contesto = new (window.AudioContext || window.webkitAudioContext)();
      analisi = r.contesto.createAnalyser(); analisi.fftSize = 1024; dati = new Uint8Array(1024);
      r.contesto.createMediaStreamSource(flusso).connect(analisi);
      if (r.contesto.state === 'suspended') r.contesto.resume();
    } catch (e) { analisi = null; }
    r.orologio = setInterval(() => {
      const s = Math.floor((Date.now() - r.da) / 1000);
      tempo.textContent = s + (s === 1 ? ' secondo' : ' secondi');
      if (analisi && r.contesto.state === 'running') {
        analisi.getByteTimeDomainData(dati);
        let m = 0, pieni = 0;
        for (let i = 0; i < dati.length; i++) { m = Math.max(m, Math.abs(dati[i] - 128) / 128); if (dati[i] <= 1 || dati[i] >= 254) pieni++; }
        r.picchi.push(m); if (pieni >= 8) r.tagliati++;
        ago.style.width = Math.min(100, Math.round(Math.sqrt(m) * 100)) + '%';
      }
      if (s >= MAX_SECONDI) r.ferma('lunga');
    }, 120);
  }
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) { if (occupato && occupato.ferma) occupato.ferma('interrotta'); } else manda();
  });
  function fermaSuono() {
    if (suono) { suono.onended = suono.onerror = null; suono.pause(); suono = null; }
    if (indirizzo) { URL.revokeObjectURL(indirizzo); indirizzo = ''; }
  }
  function ascolta(id, r) {
    if (!r.voce) return p('La voce c\'è già: l\'hai registrata in un altro momento.', 'bene');
    const avvisi = r.voce.avvisi || [], esito = el('div');
    const b = tasto(segno('▶', 'Riascolta'), '', () => {
      const ferma = () => { fermaSuono(); b.replaceChildren(...segno('▶', 'Riascolta')); };
      if (suono) return ferma();
      const a = suono = new Audio(), male = () => { if (suono === a) { ferma(); esito.replaceChildren(avviso('Questo telefono non riesce a farla riascoltare. La registrazione c\'è lo stesso.')); } };
      b.replaceChildren(...segno('■', 'Ferma'));
      a.onended = () => { if (suono === a) ferma(); }; a.onerror = male;
      if (!b.pronto) return male();      // preparato prima del tocco: Safari vuole che il suono parta dal gesto
      indirizzo = URL.createObjectURL(b.pronto); a.src = indirizzo; const q = a.play(); if (q) q.catch(male);
    });
    b.disabled = true;
    prendi('audio-' + id).then((x) => { if (x) b.pronto = new Blob([x], { type: r.voce.tipo }); b.disabled = false; });
    return el('div', {}, p('Registrata.', 'bene'), avvisi.length ? avviso(avvisi.map((a) => AVVISI[a]).join(' ')) : null, b, esito);
  }

  /* ---------- Si parte ---------- */
  apriBase().then(() => prendi('stato')).then((s) => {
    if (s && s.righe) stato = s;
    if (stato.accordo !== TESTO_ACCORDO) stato.accordo = '';      // se il testo cambia, si richiede
    if (salvaQui && navigator.storage && navigator.storage.persist) navigator.storage.persist().catch(() => {});
    if (!stato.accordo) return Promise.race([recupera(), new Promise((ok) => setTimeout(ok, 4000))]);
    recupera().then(() => { if (vista.nome === 'casa' && !occupato) mostra(); });
  }).then(() => { mostra(); window.paginaPronta = true; manda(); });
})();
