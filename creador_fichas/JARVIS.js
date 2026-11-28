/* BrainSpark en modo «JARVIS»: asistente de voz presente en toda Pastelería 2.0.
   - Escucha continua (si la activas): detecta cuándo hablas, transcribe con la voz de BrainSpark (en tu PC)
     y solo atiende si empiezas por «BrainSpark» o «Jarvis». Tras cada respuesta queda unos segundos atento
     sin necesidad de repetir la palabra clave. También puedes pulsar el orbe o Ctrl+Espacio para hablarle.
   - Ve lo que tienes delante: sección, ficha, texto visible y los controles de la página.
   - Actúa: navega, abre fichas, cambia controles, pulsa botones (los delicados, con confirmación),
     temporizadores y recordatorios.
   - Avisa por iniciativa propia: temporizadores, recordatorios, BrainSpark apagado o de vuelta,
     trabajo sin guardar y cualquier aviso que mande una página (postMessage {type: "bobmoulds-aviso", texto}).
   Responde en voz (voz de BrainSpark; si no hay, la del navegador) y lo deja escrito en el panel BrainSpark. */
(function () {
  "use strict";
  const token = (document.querySelector('meta[name="bobmoulds-token"]') || {}).content || "";
  if (!token || token.indexOf("__") === 0) return;           // cuentas de solo lectura: sin asistente
  const WAKE = /^(?:oye\s+|hola\s+|eh\s+)?(brain\s*-?\s*spark?s?|brain\s*sparks?|brein\s*spar?k?s?|bren\s*spark|jarvis|yarvis|harvis|charvis|llarvis)\b[\s,.:;!¡¿?-]*/i;
  const SENSIBLE = /borrar|eliminar|quitar|restablecer|limpiar|moldboxer|blender|enviar|sincroniz|publicar|reiniciar|vaciar/i;
  const KEY = "bobmoulds.jarvis";
  const BLOCKED = ((document.querySelector('meta[name="bobmoulds-ocultar"]') || {}).content || "").split(",").filter(Boolean);
  const store = { get(k, d) { try { const v = JSON.parse(localStorage.getItem(KEY + "." + k)); return v ?? d; } catch { return d; } },
    set(k, v) { try { localStorage.setItem(KEY + "." + k, JSON.stringify(v)); } catch { /* sin almacenamiento */ } } };
  const norm = s => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9ñ ]+/g, " ").replace(/\s+/g, " ").trim();

  // ------------------------------------------------------------------ interfaz
  const css = document.createElement("style");
  css.textContent = `
  #jv{position:fixed;right:max(18px,env(safe-area-inset-right,0px));bottom:max(18px,env(safe-area-inset-bottom,0px));z-index:30;display:flex;flex-direction:column;align-items:flex-end;gap:10px;font:14px/1.45 var(--sans,system-ui,sans-serif)}
  #jv .orb{width:58px;height:58px;border-radius:50%;border:1px solid rgba(159,195,176,.7);cursor:pointer;position:relative;
    background:radial-gradient(circle at 50% 42%,#d9f2e4 0 8%,#9fc3b0 18%,#2d4a3d 52%,#13201a 72%);box-shadow:0 0 0 0 rgba(159,195,176,.5),0 8px 28px rgba(0,0,0,.45);transition:transform .2s}
  #jv .orb:hover{transform:scale(1.06)}#jv .orb:focus-visible{outline:2px solid var(--gold,#d9a36c);outline-offset:3px}
  #jv .orb::after{content:"";position:absolute;inset:-7px;border-radius:50%;border:2px solid transparent}
  #jv[data-s="escucha"] .orb::after{border-color:rgba(159,195,176,.55);animation:jvp 2.4s ease-in-out infinite}
  #jv[data-s="oye"] .orb{box-shadow:0 0 26px 6px rgba(159,195,176,.7)}#jv[data-s="oye"] .orb::after{border-color:#d9f2e4;animation:jvp .8s ease-in-out infinite}
  #jv[data-s="piensa"] .orb::after{border-top-color:var(--gold,#d9a36c);border-right-color:var(--gold,#d9a36c);animation:jvr 1s linear infinite}
  #jv[data-s="habla"] .orb{box-shadow:0 0 30px 8px rgba(217,163,108,.55)}#jv[data-s="habla"] .orb::after{border-color:var(--gold,#d9a36c);animation:jvp .55s ease-in-out infinite}
  #jv[data-s="off"] .orb{filter:grayscale(.85) brightness(.7)}
  @keyframes jvp{0%,100%{transform:scale(1);opacity:.9}50%{transform:scale(1.12);opacity:.35}}@keyframes jvr{to{transform:rotate(360deg)}}
  @media (prefers-reduced-motion:reduce){#jv .orb::after{animation:none!important}}
  body:has(#brain-panel:not([hidden])) #jv{right:calc(min(440px,100vw) + 18px)}
  @media (max-width:520px){body:has(#brain-panel:not([hidden])) #jv{right:max(18px,env(safe-area-inset-right,0px));bottom:auto;top:76px}}
  #jv .card{max-width:min(360px,calc(100vw - 36px));background:rgba(18,16,14,.94);color:#f3ece4;border:1px solid rgba(159,195,176,.45);border-radius:14px;padding:10px 12px;box-shadow:0 10px 30px rgba(0,0,0,.4)}
  #jv .card[hidden]{display:none}
  #jv .card small{display:block;color:#9fc3b0;font-size:.72rem;letter-spacing:.12em;text-transform:uppercase;margin-bottom:2px}
  #jv .card p{margin:0 0 4px}#jv .card .yo{color:#b3a595;font-style:italic}
  #jv .bar{display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end;margin-top:6px}
  #jv .bar button{border:1px solid rgba(159,195,176,.5);background:transparent;color:#d9f2e4;border-radius:999px;padding:4px 10px;font:inherit;font-size:.78rem;cursor:pointer}
  #jv .bar button[aria-pressed="true"]{background:#9fc3b0;color:#13201a;font-weight:700}`;
  document.head.appendChild(css);
  const box = document.createElement("div"); box.id = "jv"; box.dataset.s = "off";
  box.innerHTML = `<div class="card" id="jv-card" role="status" aria-live="polite" hidden><small>BrainSpark</small><p class="yo" id="jv-yo"></p><p id="jv-di"></p>
    <div class="bar"><button type="button" id="jv-escucha" aria-pressed="false">Escucha continua</button><button type="button" id="jv-voz" aria-pressed="true">Voz</button><button type="button" id="jv-movil" aria-pressed="false" title="Temporizadores, recordatorios y avisos también al móvil (WhatsApp de BrainSpark)">Al móvil</button><button type="button" id="jv-historial">Historial</button><button type="button" id="jv-cerrar" aria-label="Ocultar">×</button></div></div>
    <button type="button" class="orb" id="jv-orb" aria-label="Hablar con BrainSpark (Ctrl+Espacio)" title="Hablar con BrainSpark · Ctrl+Espacio"></button>`;
  document.body.appendChild(box);
  const $ = id => document.getElementById(id);
  const card = $("jv-card");
  let cardTimer = null;
  function show(yo, di, keep) {
    if (yo !== null) $("jv-yo").textContent = yo ? "«" + yo + "»" : ""; if (di !== null) $("jv-di").textContent = di || "";
    card.hidden = false; clearTimeout(cardTimer); if (!keep) cardTimer = setTimeout(() => { if (state !== "oye" && state !== "piensa") card.hidden = true; }, 14000);
  }
  let state = "off";
  const setState = s => { state = s; box.dataset.s = s; };
  function log(kind, text, label) {                       // también queda escrito en el panel BrainSpark
    const L = document.getElementById("brain-log"); if (!L) return;
    const d = document.createElement("div"); d.className = "brain-msg " + kind;
    if (label) { const sm = document.createElement("small"); sm.textContent = label; d.appendChild(sm); }
    d.appendChild(document.createTextNode(text)); const empty = L.querySelector(".brain-empty"); if (empty) empty.remove(); L.appendChild(d); L.scrollTop = L.scrollHeight;
  }

  // ------------------------------------------------------------------ hablar
  let voz = store.get("voz", true), audio = null, speakingUntil = 0;
  $("jv-voz").setAttribute("aria-pressed", String(voz));
  function stopSpeaking() { if (audio) { audio.pause(); audio = null; } try { speechSynthesis.cancel(); } catch { /* */ } speakingUntil = 0; if (state === "habla") setState(listening ? "escucha" : "off"); }
  async function say(text, opts = {}) {
    if (!text) return; show(opts.yo ?? null, text); log(opts.final ? "err" : "bs", text, opts.label || "BrainSpark");
    if (!voz) return; stopSpeaking(); setState("habla"); speakingUntil = Date.now() + 60000;
    const done = () => { speakingUntil = Date.now() + 700; setState(listening ? "escucha" : "off"); if (!opts.final) attentiveUntil = Date.now() + 10000; };
    try {
      const r = await fetch("/api/profesor/voz", { method: "POST", headers: { "Content-Type": "application/json", "X-Bobmoulds-Token": token }, body: JSON.stringify({ texto: text.replace(/\s*\[\d+\]/g, ""), idioma: "es" }) });
      if (!r.ok) throw new Error("sin voz");
      const url = URL.createObjectURL(await r.blob()); audio = new Audio(url);
      audio.onended = () => { URL.revokeObjectURL(url); audio = null; done(); }; audio.onerror = audio.onended; await audio.play();
    } catch {
      try { const u = new SpeechSynthesisUtterance(text.replace(/\s*\[\d+\]/g, "")); u.lang = "es-ES"; u.onend = done; u.onerror = done; speechSynthesis.speak(u); } catch { done(); }
    }
  }

  // ------------------------------------------------------------------ oír: detección de voz + WAV 16 kHz → transcripción en BrainSpark
  let listening = false, ctx = null, stream = null, proc = null, attentiveUntil = 0, manual = false;
  const RATE = 16000;
  let ring = [], inSpeech = false, speechMs = 0, silenceMs = 0, noise = 0.01, preroll = [];
  async function startMic() {
    if (ctx) { if (ctx.state === "suspended") await ctx.resume(); return true; }
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    } catch { say("No tengo acceso al micrófono. Permítelo en el navegador para hablar conmigo."); return false; }
    ctx = new (window.AudioContext || window.webkitAudioContext)();
    const src = ctx.createMediaStreamSource(stream); proc = ctx.createScriptProcessor(4096, 1, 1);
    src.connect(proc); proc.connect(ctx.destination);
    proc.onaudioprocess = e => frame(e.inputBuffer.getChannelData(0), e.inputBuffer.sampleRate);
    return true;
  }
  function stopMic() { if (proc) proc.disconnect(); if (stream) stream.getTracks().forEach(t => t.stop()); if (ctx) ctx.close(); ctx = stream = proc = null; }
  function down(buf, rate) { const k = rate / RATE, n = Math.floor(buf.length / k), out = new Float32Array(n); for (let i = 0; i < n; i++) out[i] = buf[Math.floor(i * k)]; return out; }
  function frame(data, rate) {
    if (!listening && !manual) return;
    if (Date.now() < speakingUntil) { inSpeech = false; ring = []; return; }        // no se escucha a sí mismo
    let e = 0; for (let i = 0; i < data.length; i++) e += data[i] * data[i]; const rms = Math.sqrt(e / data.length), ms = data.length / rate * 1000;
    const pcm = down(data, rate);
    if (!inSpeech) { noise = noise * 0.97 + Math.min(rms, 0.05) * 0.03; preroll.push(pcm); if (preroll.length > 3) preroll.shift(); }
    const thr = Math.max(0.012, noise * 3.2);
    if (rms > thr) { if (!inSpeech) { inSpeech = true; ring = preroll.slice(); speechMs = 0; if (manual || Date.now() < attentiveUntil) setState("oye"); } silenceMs = 0; }
    else if (inSpeech) silenceMs += ms;
    if (inSpeech) { ring.push(pcm); speechMs += ms;
      if (silenceMs > 750 || speechMs > 12000) { inSpeech = false; const seg = ring; ring = []; if (speechMs - silenceMs > 350) segment(seg); else if (!manual) setState(listening ? "escucha" : "off"); }
    }
  }
  function wav(chunks) {
    let n = 0; for (const c of chunks) n += c.length; const b = new ArrayBuffer(44 + n * 2), v = new DataView(b);
    const w = (o, s) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)); };
    w(0, "RIFF"); v.setUint32(4, 36 + n * 2, true); w(8, "WAVE"); w(12, "fmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
    v.setUint32(24, RATE, true); v.setUint32(28, RATE * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, "data"); v.setUint32(40, n * 2, true);
    let o = 44; for (const c of chunks) for (let i = 0; i < c.length; i++, o += 2) v.setInt16(o, Math.max(-1, Math.min(1, c[i])) * 0x7fff, true);
    return new Blob([b], { type: "audio/wav" });
  }
  let busy = false, sttDown = false;
  async function segment(chunks) {
    const direct = manual || Date.now() < attentiveUntil; manual = false;
    if (sttDown) { if (direct) offline(); else setState(listening ? "escucha" : "off"); return; }
    if (busy) return; busy = true;
    if (direct) { setState("piensa"); show("", "Te escucho…", true); }
    let text = "";
    try {
      const r = await fetch("/api/profesor/escucha", { method: "POST", headers: { "Content-Type": "audio/wav", "X-Bobmoulds-Token": token, "X-Idioma": "es" }, body: wav(chunks) });
      const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || "No te he entendido.");
      text = String(j.texto || "").trim();
    } catch (err) {
      busy = false;
      if (/no est[aá] en marcha|no responde/i.test(err.message)) { sttDown = true; offline(); return; }
      if (direct) say(err.message, { final: true }); else setState(listening ? "escucha" : "off"); return;
    }
    busy = false;
    const m = WAKE.exec(text);
    if (!direct && !m) { setState(listening ? "escucha" : "off"); return; }       // no iba conmigo
    const cmd = m ? text.slice(m[0].length).trim() : text;
    if (!cmd) { attentiveUntil = Date.now() + 9000; setState("oye"); say("¿Sí?"); return; }
    handle(cmd);
  }

  let offlineSaid = 0;
  function offline() {                                    // una sola vez cada 5 minutos, sin quedarse escuchando
    attentiveUntil = 0; setState(listening ? "escucha" : "off");
    if (Date.now() - offlineSaid < 300000) { show(null, "BrainSpark está apagado: arráncalo con BrainSpark.bat para hablarme."); return; }
    offlineSaid = Date.now();
    say("BrainSpark está apagado y no puedo entenderte por voz. Arráncalo con BrainSpark.bat; cuando vuelva, te aviso.", { final: true });
  }

  // ------------------------------------------------------------------ lo que hay en pantalla
  const sections = () => [...document.querySelectorAll('#sections [role="tab"][id^="tab-"]')].filter(b => !BLOCKED.includes(b.id.slice(4)))
    .map(b => ({ id: b.id.slice(4), nombre: b.textContent.trim().replace(/^\+\s*/, "") })).filter(s => s.id);
  const current = () => { const m = /^#\/([a-z]+)(?:\/([^/]+))?/.exec(location.hash) || []; let f = ""; try { f = decodeURIComponent(m[2] || ""); } catch { /* */ } return { seccion: m[1] || "inicio", ficha: f }; };
  function frameDoc() { const c = current(); const f = document.getElementById("view-" + c.seccion); try { return f && !f.hidden ? f.contentDocument : null; } catch { return null; } }
  function labelOf(el) {
    let t = "";
    if (el.labels && el.labels[0]) { const l = el.labels[0].cloneNode(true); l.querySelectorAll("output,select,input,textarea").forEach(n => n.remove()); t = l.textContent; }
    t = t || el.getAttribute("aria-label") || el.title || el.placeholder || (el.tagName === "BUTTON" ? el.textContent : "");
    return String(t).replace(/\s+/g, " ").trim().slice(0, 80);
  }
  function controls(doc) {
    const out = []; if (!doc) return out; let n = 0;
    for (const el of doc.querySelectorAll("input,select,textarea,button")) {
      if (out.length >= 140) break;
      if (el.closest("[hidden]") || ["hidden", "file", "password"].includes(el.type)) continue;
      if (!el.getClientRects().length && !el.closest("details:not([open])")) continue;
      const etiqueta = labelOf(el); if (!etiqueta) continue;
      let k = el.id; if (!k) { k = el.dataset.jarvis || ("j" + (++n)); el.dataset.jarvis = k; }
      const c = { k, etiqueta, tipo: el.tagName === "SELECT" ? "lista" : el.tagName === "BUTTON" || ["button", "submit"].includes(el.type) ? "boton" : el.type === "checkbox" ? "casilla" : el.type === "range" || el.type === "number" ? "numero" : "texto" };
      if (el.disabled) c.etiqueta += " (desactivado)";
      if (c.tipo === "numero") { c.valor = el.value; c.min = el.min; c.max = el.max; }
      else if (c.tipo === "casilla") c.valor = el.checked ? "sí" : "no";
      else if (c.tipo === "lista") { c.valor = el.selectedOptions[0] ? el.selectedOptions[0].textContent.trim() : ""; c.opciones = [...el.options].map(o => o.textContent.trim()).slice(0, 20); }
      else if (c.tipo === "texto") c.valor = String(el.value || "").slice(0, 60);
      out.push(c);
    }
    return out;
  }
  function view() {
    const c = current(), doc = frameDoc();
    let titulo = "", texto = "";
    try { if (doc) { titulo = (doc.querySelector("h1") || {}).textContent || doc.title || ""; texto = (doc.body.innerText || "").replace(/\s+/g, " ").slice(0, 1500); } } catch { /* */ }
    return { seccion: c.seccion, ficha: c.ficha, titulo: titulo.trim(), texto, secciones: sections(), controles: controls(doc) };
  }

  // ------------------------------------------------------------------ actuar
  let fichas = null;
  const loadFichas = () => fichas ? Promise.resolve(fichas) : fetch("/api/vr/datos").then(r => r.json()).then(d => (fichas = (d.fichas || []).map(f => ({ id: f.id, nombre: f.nombre })))).catch(() => (fichas = []));
  function go(seccion) { const t = document.getElementById("tab-" + seccion); if (!t) return false; t.click(); return true; }
  function openFicha(id) { location.hash = "#/catalogo/" + encodeURIComponent(id); return true; }
  function findControl(key) { const doc = frameDoc(); if (!doc) return null; return doc.getElementById(key) || doc.querySelector('[data-jarvis="' + CSS.escape(key) + '"]'); }
  function setControl(el, valor) {
    const d = el.closest("details:not([open])"); if (d) d.open = true;
    const v = String(valor ?? "").trim();
    if (el.tagName === "SELECT") {
      const want = norm(v); const o = [...el.options].find(op => norm(op.value) === want || norm(op.textContent) === want) || [...el.options].find(op => norm(op.textContent).includes(want) || want.includes(norm(op.value)));
      if (!o || o.disabled) return false; el.value = o.value;
    } else if (el.type === "checkbox") el.checked = /^(si|sí|true|1|activa|activar|marca|on)/i.test(v);
    else if (el.type === "range" || el.type === "number") {
      let x = parseFloat(v.replace(",", ".")); if (!isFinite(x)) return false;
      if (el.min !== "") x = Math.max(+el.min, x); if (el.max !== "") x = Math.min(+el.max, x); el.value = String(x);
    } else el.value = v;
    el.dispatchEvent(new Event("input", { bubbles: true })); el.dispatchEvent(new Event("change", { bubbles: true }));
    el.scrollIntoView({ block: "nearest", behavior: "smooth" }); return true;
  }
  let pending = null;
  function run(acciones) {
    const hechos = [];
    for (const a of acciones || []) {
      if (a.tipo === "navegar") { if (go(a.seccion)) hechos.push("abierto " + a.seccion); }
      else if (a.tipo === "ficha") { openFicha(a.id); hechos.push("ficha " + a.id); }
      else if (a.tipo === "poner") { const el = findControl(a.control); if (el && setControl(el, a.valor)) hechos.push(labelOf(el) + " → " + a.valor); }
      else if (a.tipo === "pulsar") {
        const el = findControl(a.control); if (!el || el.disabled) continue;
        if (SENSIBLE.test(labelOf(el))) { pending = el; say(`¿Pulso «${labelOf(el)}»? Dime sí para confirmar.`); attentiveUntil = Date.now() + 15000; return hechos; }
        el.click(); hechos.push("pulsado " + labelOf(el));
      }
      else if (a.tipo === "temporizador") timer(a.segundos, a.etiqueta || "Temporizador");
      else if (a.tipo === "recordatorio") timer(Math.round(a.minutos * 60), a.texto, true);
    }
    if (hechos.length) log("bs", "Hecho: " + hechos.join(" · "), "BrainSpark · acciones");
    return hechos;
  }

  // ------------------------------------------------------------------ temporizadores y recordatorios (sobreviven a recargar)
  let timers = store.get("timers", []).filter(t => t.at > Date.now() - 60000);
  const save = () => store.set("timers", timers);
  function arm(t) { setTimeout(() => { if (!timers.some(x => x.id === t.id)) return; timers = timers.filter(x => x.id !== t.id); save();
    notify(t.rec ? `Recordatorio: ${t.txt}.` : `Ha terminado el temporizador: ${t.txt}.`, true); }, Math.max(0, t.at - Date.now())); }
  function timer(seg, txt, rec) {
    const t = { id: Date.now() + Math.random(), at: Date.now() + seg * 1000, txt: txt || "temporizador", rec: !!rec }; timers.push(t); save(); arm(t);
    const mins = seg >= 60 ? `${Math.round(seg / 6) / 10} min` : `${seg} s`; log("bs", (rec ? "Recordatorio en " : "Temporizador de ") + mins + ": " + t.txt, "BrainSpark");
  }
  timers.forEach(arm);
  let movil = store.get("movil", false);
  function toPhone(text) {
    if (!movil) return;
    fetch("/api/cerebro/avisar", { method: "POST", headers: { "Content-Type": "application/json", "X-Bobmoulds-Token": token }, body: JSON.stringify({ texto: text }) })
      .then(r => r.json()).then(j => { if (!j.ok) log("err", "No llegó al móvil: " + (j.motivo || j.error || "error"), "BrainSpark · aviso"); }).catch(() => {});
  }
  function notify(text, phone) { say(text, { label: "BrainSpark · aviso" }); if (phone) toPhone(text); try { if (document.hidden && Notification.permission === "granted") new Notification("BrainSpark", { body: text }); } catch { /* */ } }

  // ------------------------------------------------------------------ órdenes que se resuelven aquí mismo (rápidas, también sin BrainSpark)
  const NUM = { un: 1, uno: 1, una: 1, dos: 2, tres: 3, cuatro: 4, cinco: 5, seis: 6, siete: 7, ocho: 8, nueve: 9, diez: 10, once: 11, doce: 12, trece: 13, catorce: 14, quince: 15, dieciseis: 16, diecisiete: 17, dieciocho: 18, diecinueve: 19, veinte: 20, veinticinco: 25, treinta: 30, cuarenta: 40, cuarenta_y_cinco: 45, cincuenta: 50, sesenta: 60, noventa: 90 };
  const num = w => { w = String(w).replace(",", "."); return isFinite(+w) ? +w : NUM[w.replace(/ y /g, "_y_")] ?? NaN; };
  function local(cmd) {
    const t = norm(cmd);
    if (pending) {
      if (/^(si|vale|confirmo|adelante|hazlo|claro|ok)\b/.test(t)) { const el = pending; pending = null; el.click(); say("Hecho."); return true; }
      if (/^(no|cancela|deja|olvidalo)\b/.test(t)) { pending = null; say("De acuerdo, no lo toco."); return true; }
      pending = null;
    }
    if (/^(para|calla|callate|silencio|basta|stop)\b/.test(t)) { stopSpeaking(); show(cmd, "…"); return true; }
    if (/(deja de escuchar|desactivate|apaga la escucha|no me escuches)/.test(t)) { toggleListen(false); say("Dejo de escuchar. Pulsa el orbe cuando me necesites."); return true; }
    if (/(que hora es|dime la hora)/.test(t)) { say("Son las " + new Date().toLocaleTimeString("es-ES", { hour: "2-digit", minute: "2-digit" }) + "."); return true; }
    let m = /(?:pon|programa|activa|crea)?\s*(?:un )?temporizador (?:de )?([\w,.]+(?: y [\w]+)?) (segundos?|minutos?|horas?)(?: (?:para|de) (.+))?/.exec(t) || /^(?:avisame en|cuenta) ([\w,.]+) (segundos?|minutos?|horas?)(?: (?:para|de) (.+))?/.exec(t);
    if (m) { const n = num(m[1]); if (isFinite(n) && n > 0) { const s = n * (m[2][0] === "s" ? 1 : m[2][0] === "m" ? 60 : 3600); timer(Math.round(s), m[3] || "temporizador"); say(`Temporizador de ${m[1]} ${m[2]}${m[3] ? " para " + m[3] : ""}. Te aviso.`, { yo: cmd }); return true; } }
    if (/media hora/.test(t) && /temporizador|avisame/.test(t)) { timer(1800, "media hora"); say("Temporizador de media hora en marcha.", { yo: cmd }); return true; }
    m = /^recuerdame en ([\w,.]+) (minutos?|horas?) (?:que )?(.+)/.exec(t);
    if (m) { const n = num(m[1]); if (isFinite(n) && n > 0) { timer(Math.round(n * (m[2][0] === "m" ? 60 : 3600)), m[3], true); say(`De acuerdo, en ${m[1]} ${m[2]} te recuerdo ${m[3]}.`, { yo: cmd }); return true; } }
    if (/(cuanto falta|que temporizadores)/.test(t)) {
      if (!timers.length) say("No hay ningún temporizador en marcha.");
      else say(timers.map(x => `${x.txt}: ${Math.max(0, Math.round((x.at - Date.now()) / 60000))} minutos`).join(". ") + "."); return true;
    }
    m = /^(?:abre|abreme|ve a|vamos a|llevame a|muestrame|ensename|ir a)\s+(?:la |el |los |las )?(?:seccion (?:de )?)?(.+)$/.exec(t);
    if (m) {
      const want = m[1].replace(/^(ficha|seccion|herramienta|pagina) (de |del )?/, "");
      const code = /\b(p\d{2}-?\d{2})\b/i.exec(want);
      if (code) { const id = code[1].toUpperCase().replace(/^P(\d{2})-?(\d{2})$/, "P$1-$2"); openFicha(id); say("Abro la ficha " + id + ".", { yo: cmd }); return true; }
      const sec = sections().find(s => norm(s.nombre) === want || norm(s.nombre).includes(want) || want.includes(norm(s.nombre)) || s.id === want.replace(/ /g, ""));
      if (sec) { go(sec.id); say("Abro " + sec.nombre + ".", { yo: cmd }); return true; }
      if (fichas) { const f = fichas.find(x => want.length > 3 && norm(x.nombre).includes(want)); if (f) { openFicha(f.id); say(`Abro la ficha ${f.id}, ${f.nombre}.`, { yo: cmd }); return true; } }
    }
    if (/^(inicio|ve al inicio|vuelve al inicio|pantalla principal)$/.test(t)) { location.hash = "#/inicio"; say("De vuelta al inicio.", { yo: cmd }); return true; }
    return false;
  }

  // ------------------------------------------------------------------ internet con fuentes
  function withSources(fuentes) {                         // enlaces bajo la última respuesta del panel
    const L = document.getElementById("brain-log"); if (!L || !fuentes || !fuentes.length) return;
    const last = L.querySelectorAll(".brain-msg.bs"); if (last.length && window.bobBrainSources) window.bobBrainSources(last[last.length - 1], fuentes);
    show(null, $("jv-di").textContent + ` (${fuentes.length} ${fuentes.length === 1 ? "fuente" : "fuentes"} en el historial)`);
  }
  async function research(cmd, pregunta) {
    setState("piensa"); show(cmd, "Buscando en internet…", true);
    try {
      const r = await fetch("/api/cerebro/investigar", { method: "POST", headers: { "Content-Type": "application/json", "X-Bobmoulds-Token": token }, body: JSON.stringify({ pregunta }) });
      const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || "No he podido buscarlo.");
      history.push({ yo: cmd, bs: j.respuesta }); await say(j.respuesta, { yo: cmd, label: "BrainSpark · internet" }); withSources(j.fuentes);
    } catch (err) { setState(listening ? "escucha" : "off"); if (/no responde|no est[aá] en marcha/i.test(err.message)) offline(); else say(err.message, { yo: cmd, final: true }); }
  }

  // ------------------------------------------------------------------ conversación
  let history = [];
  async function handle(cmd) {
    show(cmd, "…", true); log("me", cmd, "Tú (voz)");
    await loadFichas();
    if (local(cmd)) { attentiveUntil = Date.now() + 10000; return; }
    const web = /^(?:investiga|busca(?:me)? en internet|busca en la web|buscame|busca el precio|a cuanto esta|cuanto cuesta|que precio tiene)\b\s*(.*)$/.exec(norm(cmd));
    if (web) { research(cmd, web[1] && !/^busca|^investiga/.test(norm(cmd)) ? cmd : (web[1] || cmd)); return; }
    setState("piensa"); show(cmd, "Pensando…", true);
    try {
      const r = await fetch("/api/jarvis", { method: "POST", headers: { "Content-Type": "application/json", "X-Bobmoulds-Token": token },
        body: JSON.stringify({ texto: cmd, vista: view(), historial: history.slice(-6) }) });
      const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || "No he podido pensar la respuesta.");
      history.push({ yo: cmd, bs: j.di || "" }); if (history.length > 12) history.shift();
      run(j.acciones || []);
      if (!pending) { await say(j.di || "Hecho.", { yo: cmd, label: j.fuentes ? "BrainSpark · internet" : "BrainSpark" }); withSources(j.fuentes); }
    } catch (err) { setState(listening ? "escucha" : "off"); if (/no responde|no est[aá] en marcha/i.test(err.message)) { offline(); return; } say(err.message, { yo: cmd, final: true }); }
  }
  window.bobJarvis = { handle, say, view, timers: () => timers.slice() };     // para pruebas y para otras páginas

  // ------------------------------------------------------------------ controles
  async function toggleListen(on) {
    if (on && !(await startMic())) on = false;
    listening = !!on; store.set("escucha", listening); $("jv-escucha").setAttribute("aria-pressed", String(listening));
    if (!listening && !manual) stopMic();
    setState(listening ? "escucha" : "off");
  }
  async function talkNow() {
    stopSpeaking(); if (!(await startMic())) return;
    manual = true; attentiveUntil = Date.now() + 8000; setState("oye"); show("", "Te escucho…", true);
    setTimeout(() => { if (manual && !inSpeech) { manual = false; setState(listening ? "escucha" : "off"); if (!listening) stopMic(); card.hidden = true; } }, 8000);
  }
  $("jv-orb").addEventListener("click", () => { if (state === "habla") stopSpeaking(); else talkNow(); });
  $("jv-escucha").addEventListener("click", () => toggleListen(!listening).then(() => {
    if (!listening) return;
    if (sttDown) say("Escucha activada, pero BrainSpark está apagado: arráncalo con BrainSpark.bat y te aviso cuando pueda entenderte.", { final: true });
    else say("Escucha continua activada. Llámame diciendo BrainSpark.", { final: true });
  }));
  $("jv-voz").addEventListener("click", () => { voz = !voz; store.set("voz", voz); $("jv-voz").setAttribute("aria-pressed", String(voz)); if (!voz) stopSpeaking(); });
  $("jv-movil").setAttribute("aria-pressed", String(movil));
  $("jv-movil").addEventListener("click", () => { movil = !movil; store.set("movil", movil); $("jv-movil").setAttribute("aria-pressed", String(movil));
    if (movil) say("Temporizadores y recordatorios también te llegarán al móvil.", { final: true }); });
  $("jv-historial").addEventListener("click", () => { const b = document.getElementById("brain-open"); if (b && document.getElementById("brain-panel").hidden) b.click(); });
  $("jv-cerrar").addEventListener("click", () => { card.hidden = true; });
  document.addEventListener("keydown", e => { if (e.ctrlKey && e.code === "Space") { e.preventDefault(); talkNow(); } if (e.key === "Escape" && state === "habla") stopSpeaking(); });
  $("jv-orb").addEventListener("contextmenu", e => { e.preventDefault(); card.hidden = !card.hidden; });
  // la escucha continua se recuerda; el navegador exige un clic antes de abrir el audio
  if (store.get("escucha", false)) {
    $("jv-escucha").setAttribute("aria-pressed", "true");
    const resume = () => { document.removeEventListener("pointerdown", resume, true); toggleListen(true); };
    document.addEventListener("pointerdown", resume, true);
  }

  // ------------------------------------------------------------------ avisos por iniciativa propia
  let online = null;
  async function checkBrain() {
    try { const s = await (await fetch("/api/cerebro/estado")).json(); const now = !!s.brainspark;
      if (online === true && !now) notify("Se ha apagado BrainSpark: puedo navegar y poner temporizadores, pero no responder preguntas.");
      if (online === false && now) notify("BrainSpark vuelve a estar en marcha. Ya puedes hablarme.");
      online = now; sttDown = !now; if (!now) attentiveUntil = 0; } catch { /* */ }
  }
  checkBrain(); setInterval(checkBrain, 20000);
  let last = current().seccion;                               // trabajo sin guardar al salir de una herramienta
  setInterval(() => {
    const now = current().seccion; if (now === last) return;
    if (last === "bombon") { try { const w = document.getElementById("view-bombon").contentWindow; if (w.bombon && w.bombon.pendiente) notify("Te has dejado un bombón sin guardar en Diseña tu bombón."); } catch { /* */ } }
    last = now;
  }, 1500);
  window.addEventListener("message", e => { if (e.origin === location.origin && e.data && e.data.type === "bobmoulds-aviso" && typeof e.data.texto === "string") notify(e.data.texto.slice(0, 300), e.data.movil === true); });
})();
