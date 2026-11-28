// Pastelería 2.0 · sala VR compartida: avatares, estado dirigido por el organizador y voz (WebRTC)
// Habla con vr/sala.py por WebSocket. Sin dependencias externas salvo el STUN de Google para la voz (ver SALA_ICE).
import * as THREE from './three.module.js';

// Asientos en el sistema de coordenadas de la escena (x, z): el 0 es del organizador. Todos miran hacia -z,
// que es hacia donde las fichas, el obrador y la cocina colocan sus paneles.
const SEATS = [[0, 0], [0.8, 0.25], [-0.8, 0.25], [1.6, 0.7], [-1.6, 0.7], [0.4, 1.2], [-0.4, 1.2], [1.2, 1.4]];
const UP = new THREE.Vector3(0, 1, 0);
const GOLD = '#D9A36C', TEXT = '#F3ECE4', MUTED = '#B3A595', INK = '#12100E';

export function createSala(api) {
  const { scene, stage, camera, renderer, Panel, labelSprite, addInteractive, T } = api;
  const $ = (id) => document.getElementById(id);
  const ui = { nombre: $('sala-nombre'), codigo: $('sala-codigo'), entrar: $('sala-entrar'), clave: $('sala-clave'), crear: $('sala-crear'),
    estado: $('sala-estado'), gente: $('sala-gente'), invitar: $('sala-invitar'), enlace: $('sala-enlace'), copiar: $('sala-copiar'), salir: $('sala-salir'),
    formulario: $('sala-form'), listaCodigo: $('sala-codigo-visible') };

  const me = { id: '', rol: 'invitado', asiento: 1, color: GOLD, nombre: '', codigo: '', ticket: '' };
  const S = { ws: null, conectada: false, voluntaria: false, reintentos: 0, ping: 0, sondeo: 0, envio: 0, ice: [], estado: null, ultimoEstado: '',
    seguir: true, mic: null, micOn: false, gente: new Map(), avatares: new Map(), rtc: new Map(), panel: null, desk: { x: 0, z: 0 } };
  const peersGroup = new THREE.Group(); stage.add(peersGroup);

  const msg = (t) => { if (ui.estado) ui.estado.textContent = t ? T(t) : ''; };
  const active = () => S.conectada;
  const send = (o) => { if (S.ws && S.ws.readyState === 1) S.ws.send(JSON.stringify(o)); };
  const seatXZ = (i) => SEATS[Math.max(0, Math.min(SEATS.length - 1, i))];

  // ---------- entrada / conexión ----------
  async function post(ruta, cuerpo) {
    const r = await fetch(ruta, { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) });
    let datos = {}; try { datos = await r.json(); } catch (e) { /* respuesta vacía */ }
    if (r.status === 404 && ruta.startsWith('/vr/sala/')) {
      // Esta página la sirve el servidor de Pastelería (8765), que no aloja salas: las salas viven en la puerta VR (vr/servidor_red.py).
      throw new Error('Las salas solo funcionan desde la puerta VR. Abre VR_WIFI.cmd (misma wifi) o VR_SALA.cmd (invitados por internet) '
        + 'y entra por la dirección https que te muestran; en este PC: https://' + location.hostname + ':8443/vr');
    }
    if (!r.ok) throw new Error(datos.error || ('HTTP ' + r.status));
    return datos;
  }
  async function unirse(esOrganizador) {
    const nombre = (ui.nombre.value || '').trim().slice(0, 24) || (esOrganizador ? 'Organizador' : 'Invitado');
    try { localStorage.setItem('bobmoulds.sala_nombre', nombre); } catch (e) { /* sin almacenamiento */ }
    ui.entrar.disabled = ui.crear.disabled = true; msg('Conectando con la sala…');
    try {
      let datos;
      if (esOrganizador) {
        datos = await post('/vr/sala/crear', { clave: ui.clave.value });
        me.ticket = datos.ticket; ui.clave.value = '';
        try { sessionStorage.setItem('bobmoulds.sala_org', JSON.stringify({ c: datos.codigo, t: datos.ticket })); } catch (e) { /* sin almacenamiento */ }
      } else {
        datos = await post('/vr/sala/entrar', { codigo: ui.codigo.value });
        me.ticket = '';
      }
      me.codigo = datos.codigo; me.nombre = nombre; S.ice = datos.ice || [];
      if (api.loadData) await api.loadData();     // por internet los datos solo se sirven con la cookie de la sala
      await micStart();
      await abrir();
    } catch (e) { msg(e.message || 'No se pudo entrar en la sala.'); ui.entrar.disabled = ui.crear.disabled = false; }
  }

  function abrir() {
    return new Promise((ok, ko) => {
      const ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/vr/sala/ws');
      let listo = false; S.ws = ws; S.voluntaria = false;
      const plazo = setTimeout(() => { if (!listo) { try { ws.close(); } catch (e) { /* ya cerrado */ } ko(new Error('La sala no responde.')); } }, 10000);
      ws.onopen = () => ws.send(JSON.stringify({ t: 'hola', codigo: me.codigo, nombre: me.nombre, org: me.ticket || undefined }));
      ws.onmessage = (ev) => {
        let m; try { m = JSON.parse(ev.data); } catch (e) { return; }
        if (m.t === 'ok' && !listo) { listo = true; clearTimeout(plazo); alEntrar(m); ok(); return; }
        if (m.t === 'error' && !listo) { clearTimeout(plazo); ko(new Error(m.texto || 'Sala no disponible.')); return; }
        alMensaje(m);
      };
      ws.onerror = () => { if (!listo) { clearTimeout(plazo); ko(new Error('No se pudo abrir la conexión con la sala.')); } };
      ws.onclose = () => {
        clearInterval(S.ping); S.conectada = false;
        if (S.voluntaria || !listo) return;
        if (S.reintentos < 5) { S.reintentos++; msg('Conexión perdida: reintentando…'); setTimeout(() => { if (!S.voluntaria) abrir().then(() => { S.reintentos = 0; }).catch(() => {}); }, 1500 * S.reintentos); }
        else { msg('Se perdió la conexión con la sala.'); limpiar(); }
      };
    });
  }

  function alEntrar(m) {
    Object.assign(me, { id: m.id, rol: m.rol, asiento: m.asiento, color: m.color }); S.conectada = true;
    S.ice = m.ice || S.ice; S.gente.clear();
    peersGroup.children.slice().forEach((c) => peersGroup.remove(c)); S.avatares.clear();
    rtcCerrarTodo();
    (m.gente || []).forEach((g) => { S.gente.set(g.id, g); crearAvatar(g); });
    S.gente.set(me.id, { id: me.id, nombre: me.nombre, rol: me.rol, color: me.color, asiento: me.asiento, mic: S.micOn, yo: true });
    // el recién llegado llama a los que ya estaban (la voz se negocia por parejas)
    (m.gente || []).forEach((g) => ofertar(g.id));
    clearInterval(S.ping); S.ping = setInterval(() => send({ t: 'ping' }), 15000);
    if (ui.formulario) ui.formulario.hidden = true; if (ui.salir) ui.salir.hidden = false;
    if (ui.listaCodigo) ui.listaCodigo.textContent = me.codigo;
    if (ui.invitar) ui.invitar.hidden = me.rol !== 'organizador';
    if (ui.enlace) ui.enlace.value = location.origin + '/vr?sala=' + me.codigo;
    msg(me.rol === 'organizador' ? 'Eres el organizador: lo que abras lo verán todos.' : 'Dentro de la sala. Sigues al organizador.');
    if (me.rol === 'organizador') { S.ultimoEstado = ''; clearInterval(S.sondeo); S.sondeo = setInterval(sondeoEstado, 250); }
    else { clearInterval(S.sondeo); if (m.estado && m.estado.modo) { S.estado = m.estado; if (S.seguir) api.applyState(m.estado); } }
    seatMe(); montarPanel(); lista();
  }

  function alMensaje(m) {
    if (m.t === 'entra' && m.gente) { S.gente.set(m.gente.id, m.gente); crearAvatar(m.gente); lista(); }
    else if (m.t === 'sale') { quitar(m.id); lista(); }
    else if (m.t === 'pose') poseRemota(m);
    else if (m.t === 'estado' && m.e) { S.estado = m.e; if (S.seguir && me.rol !== 'organizador') api.applyState(m.e); }
    else if (m.t === 'reunir' && S.seguir && me.rol !== 'organizador') llevarA(m.pos, m.yaw);
    else if (m.t === 'mic') { const g = S.gente.get(m.id); if (g) { g.mic = !!m.on; lista(); } }
    else if (m.t === 'rtc') recibir(m.de, m.d);
  }

  // ---------- estado dirigido por el organizador ----------
  function sondeoEstado() {
    if (me.rol !== 'organizador' || !S.conectada) return;
    const e = api.getState(), sig = JSON.stringify(e);
    if (sig !== S.ultimoEstado) { S.ultimoEstado = sig; send({ t: 'estado', e }); }
  }
  function preferMode(next) { return S.conectada && S.seguir && me.rol !== 'organizador' && S.estado && S.estado.modo ? S.estado.modo : next; }

  // ---------- posición propia ----------
  function headYaw() { const d = new THREE.Vector3(); camera.getWorldDirection(d); return Math.atan2(-d.x, -d.z); }
  function headWorld() { const p = new THREE.Vector3(); camera.getWorldPosition(p); return p; }
  function colocar(xz, yawLocal) {            // mueve el escenario para que mi cabeza quede en xz (coords de escena) mirando a yawLocal
    if (!renderer.xr.isPresenting) { S.desk = { x: xz[0], z: xz[1] }; if (api.setYaw) api.setYaw(yawLocal); return; }
    const head = headWorld(), rot = headYaw() - yawLocal, off = new THREE.Vector3(xz[0], 0, xz[1]).applyAxisAngle(UP, rot);
    stage.rotation.y = rot; stage.position.set(head.x - off.x, 0, head.z - off.z);
  }
  function seatMe() { if (S.conectada) colocar(seatXZ(me.asiento), 0); }
  function llevarA(pos, yaw) {                // «ven conmigo»: me coloco junto al organizador, mirando donde mira él
    const [gx, gz] = seatXZ(me.asiento), [ox, oz] = seatXZ(0), d = new THREE.Vector3(gx - ox, 0, gz - oz).applyAxisAngle(UP, yaw);
    colocar([pos[0] + d.x, pos[2] + d.z], yaw);
  }
  function reunirATodos() {
    const m = new THREE.Matrix4().copy(stage.matrixWorld).invert().multiply(camera.matrixWorld), p = new THREE.Vector3(), q = new THREE.Quaternion();
    m.decompose(p, q, new THREE.Vector3());
    const yaw = new THREE.Euler().setFromQuaternion(q, 'YXZ').y;
    send({ t: 'reunir', pos: [p.x, p.y, p.z], yaw });
  }

  // ---------- poses ----------
  const _m = new THREE.Matrix4(), _inv = new THREE.Matrix4(), _p = new THREE.Vector3(), _q = new THREE.Quaternion(), _s = new THREE.Vector3();
  function localPose(obj) {
    stage.updateMatrixWorld(); _inv.copy(stage.matrixWorld).invert(); _m.multiplyMatrices(_inv, obj.matrixWorld); _m.decompose(_p, _q, _s);
    return [_p.x, _p.y, _p.z, _q.x, _q.y, _q.z, _q.w].map((v) => Math.round(v * 1000) / 1000);
  }
  const hands = [0, 1].map((i) => { const c = renderer.xr.getController(i); c.addEventListener('connected', (e) => { c.userData.mano = e.data.handedness; }); c.addEventListener('disconnected', () => { c.userData.mano = null; }); return c; });
  function enviarPose() {
    if (renderer.xr.isPresenting) {
      camera.updateMatrixWorld();
      const o = { t: 'pose', h: localPose(camera), l: null, r: null };
      hands.forEach((c, i) => { if (!c.visible || !c.userData.mano) return; const k = c.userData.mano === 'left' ? 'l' : c.userData.mano === 'right' ? 'r' : (i === 0 ? 'l' : 'r'); o[k] = localPose(c); });
      send(o);
    } else {
      const [x, z] = [S.desk.x, S.desk.z], q = camera.quaternion;
      send({ t: 'pose', h: [x, 1.6, z, q.x, q.y, q.z, q.w], l: null, r: null });
    }
  }

  // ---------- avatares ----------
  function crearAvatar(g) {
    if (!g || g.id === me.id || S.avatares.has(g.id)) return;
    const color = new THREE.Color(g.color || GOLD), grupo = new THREE.Group(), cabeza = new THREE.Group();
    const mat = new THREE.MeshStandardMaterial({ color, roughness: 0.55 });
    cabeza.add(new THREE.Mesh(new THREE.SphereGeometry(0.1, 20, 14), mat));
    const visor = new THREE.Mesh(new THREE.BoxGeometry(0.17, 0.07, 0.06), new THREE.MeshStandardMaterial({ color: 0x14110f, roughness: 0.3, metalness: 0.4 }));
    visor.position.set(0, 0.015, -0.085); cabeza.add(visor);
    const nombre = labelSprite([g.nombre || 'Invitado', g.rol === 'organizador' ? 'Organizador' : ' '], { width: 0.34 }); nombre.position.set(0, 0.24, 0); cabeza.add(nombre);
    const cuerpo = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.17, 0.5, 18), new THREE.MeshStandardMaterial({ color: color.clone().multiplyScalar(0.55), roughness: 0.7 }));
    grupo.add(cabeza, cuerpo);
    const mano = () => { const h = new THREE.Group(); h.add(new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.05, 0.11), mat)); h.visible = false; return h; };
    const l = mano(), r = mano(); grupo.add(l, r);
    if (g.rol === 'organizador') {
      const rayo = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, 0, -0.06), new THREE.Vector3(0, 0, -1.8)]), new THREE.LineBasicMaterial({ color: 0xffd7a8, transparent: true, opacity: 0.85 }));
      r.add(rayo); l.add(rayo.clone());
    }
    const [sx, sz] = seatXZ(g.asiento || 0);
    cabeza.position.set(sx, 1.6, sz); cuerpo.position.set(sx, 1.15, sz);
    peersGroup.add(grupo);
    S.avatares.set(g.id, { grupo, cabeza, cuerpo, l, r, objetivo: null, nombre });
  }
  function poseRemota(m) {
    const a = S.avatares.get(m.id); if (!a) return;
    a.objetivo = { h: m.h, l: m.l, r: m.r };
    if (!a.visto) { a.visto = true; const h = m.h; a.cabeza.position.set(h[0], h[1], h[2]); a.cabeza.quaternion.set(h[3], h[4], h[5], h[6]); }
  }
  function quitar(id) {
    const a = S.avatares.get(id); if (a) { peersGroup.remove(a.grupo); a.grupo.traverse((o) => { if (o.geometry) o.geometry.dispose(); }); S.avatares.delete(id); }
    S.gente.delete(id); rtcCerrar(id);
  }
  const _t = new THREE.Quaternion(), _e = new THREE.Euler();
  function frame(dt) {
    if (!S.conectada) return;
    if (!renderer.xr.isPresenting) camera.position.set(S.desk.x, 1.6, S.desk.z);
    const k = Math.min(1, dt * 14), ahora = performance.now();
    if (ahora - S.envio > 66) { S.envio = ahora; enviarPose(); }
    S.avatares.forEach((a) => {
      const o = a.objetivo; if (!o) return;
      a.cabeza.position.lerp(_p.set(o.h[0], o.h[1], o.h[2]), k);
      a.cabeza.quaternion.slerp(_t.set(o.h[3], o.h[4], o.h[5], o.h[6]), k);
      _e.setFromQuaternion(a.cabeza.quaternion, 'YXZ');
      a.cuerpo.position.set(a.cabeza.position.x, Math.max(0.3, a.cabeza.position.y - 0.45), a.cabeza.position.z); a.cuerpo.rotation.set(0, _e.y, 0);
      [['l', a.l], ['r', a.r]].forEach(([n, mano]) => {
        const v = o[n]; mano.visible = !!v; if (!v) return;
        mano.position.lerp(_p.set(v[0], v[1], v[2]), k); mano.quaternion.slerp(_t.set(v[3], v[4], v[5], v[6]), k);
      });
    });
  }

  // ---------- panel de la sala (dentro de la escena) ----------
  function lista() {
    const gente = [...S.gente.values()].sort((a, b) => (a.asiento || 0) - (b.asiento || 0));
    if (ui.gente) ui.gente.textContent = gente.map((g) => (g.rol === 'organizador' ? '★ ' : '') + g.nombre + (g.yo ? ' (tú)' : '') + (g.mic ? ' 🎙' : '')).join(' · ');
    if (S.panel) S.panel.redraw();
  }
  function montarPanel() {
    if (S.panel) { stage.remove(S.panel.mesh); S.panel = null; }
    const panel = new Panel(0.8, 0.8, 800).draw((c, pn) => {
      pn.background(40, 'rgba(18,16,14,0.92)');
      c.fillStyle = GOLD; c.font = '600 26px "Segoe UI",Arial,sans-serif'; c.fillText('SALA COMPARTIDA', 36, 58);
      c.fillStyle = TEXT; c.font = '400 54px "Iowan Old Style",Georgia,serif'; c.fillText(me.codigo, 36, 120);
      const gente = [...S.gente.values()].sort((a, b) => (a.asiento || 0) - (b.asiento || 0)); let y = 176;
      gente.slice(0, 8).forEach((g) => {
        c.fillStyle = g.color || GOLD; c.beginPath(); c.arc(50, y - 10, 11, 0, Math.PI * 2); c.fill();
        c.fillStyle = TEXT; c.font = '500 30px "Segoe UI",Arial,sans-serif';
        c.fillText((g.rol === 'organizador' ? '★ ' : '') + (g.nombre || '') + (g.yo ? ' (tú)' : ''), 76, y);
        c.fillStyle = g.mic ? '#8FD0A2' : MUTED; c.font = '600 22px "Segoe UI",Arial,sans-serif'; c.textAlign = 'right'; c.fillText(g.mic ? 'HABLA' : 'mic apagado', pn.W - 36, y); c.textAlign = 'left';
        y += 42;
      });
      const by = pn.H - 270, w = pn.W - 72;
      pn.button('mic', 36, by, w, 62, S.mic ? (S.micOn ? 'Micrófono encendido' : 'Micrófono apagado') : 'Sin micrófono (solo escuchas)', toggleMic, { active: S.micOn && !!S.mic, size: 28 });
      if (me.rol === 'organizador') {
        pn.button('reunir', 36, by + 74, w, 62, 'Todos conmigo (mi sitio y mi mirada)', reunirATodos, { primary: true, size: 28 });
        pn.button('seat', 36, by + 148, w, 62, 'Volver a mi asiento', seatMe, { size: 28 });
      } else {
        pn.button('seguir', 36, by + 74, w, 62, S.seguir ? 'Siguiendo al organizador' : 'Vista libre (no sigo)', () => { S.seguir = !S.seguir; if (S.seguir && S.estado) api.applyState(S.estado); pn.redraw(); }, { active: S.seguir, size: 28 });
        pn.button('seat', 36, by + 148, w, 62, 'Volver a mi asiento', seatMe, { size: 28 });
      }
    });
    panel.mesh.position.set(-1.05, 1.3, -0.55); panel.mesh.rotation.y = 0.75; panel.mesh.userData.grabbable = true; panel.mesh.userData.home = stage;
    stage.add(panel.mesh); addInteractive(panel.mesh, {}); S.panel = panel;
  }

  // ---------- voz: WebRTC entre navegadores ----------
  async function micStart() {
    S.mic = null; S.micOn = false;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return;
    try {
      S.mic = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true }, video: false });
      S.micOn = true;
    } catch (e) { S.mic = null; }
  }
  function toggleMic() {
    if (!S.mic) { msg('Este navegador no ha dado permiso de micrófono: solo escuchas.'); return; }
    S.micOn = !S.micOn; S.mic.getAudioTracks().forEach((t) => { t.enabled = S.micOn; });
    const yo = S.gente.get(me.id); if (yo) yo.mic = S.micOn;
    send({ t: 'mic', on: S.micOn }); lista();
  }
  function conexion(id) {
    if (S.rtc.has(id)) return S.rtc.get(id);
    const pc = new RTCPeerConnection({ iceServers: S.ice }), rec = { pc, pend: [], audio: null, ofertante: false, reinicios: 0 };
    if (S.mic) S.mic.getTracks().forEach((t) => pc.addTrack(t, S.mic)); else pc.addTransceiver('audio', { direction: 'recvonly' });
    pc.onicecandidate = (e) => { if (e.candidate) send({ t: 'rtc', a: id, d: { ice: e.candidate } }); };
    pc.ontrack = (e) => {
      if (!rec.audio) { rec.audio = document.createElement('audio'); rec.audio.autoplay = true; rec.audio.playsInline = true; rec.audio.style.display = 'none'; document.body.appendChild(rec.audio); }
      rec.audio.srcObject = e.streams[0]; const jugar = rec.audio.play(); if (jugar && jugar.catch) jugar.catch(() => {});
    };
    pc.onconnectionstatechange = () => {
      if (pc.connectionState === 'failed' && rec.ofertante && rec.reinicios < 2) { rec.reinicios++; try { pc.restartIce(); } catch (e) { /* sin soporte */ } ofertar(id); }
    };
    S.rtc.set(id, rec); return rec;
  }
  async function ofertar(id) {
    try { const rec = conexion(id); rec.ofertante = true; const o = await rec.pc.createOffer(); await rec.pc.setLocalDescription(o); send({ t: 'rtc', a: id, d: { sdp: rec.pc.localDescription } }); } catch (e) { /* sin voz con esta persona */ }
  }
  async function recibir(de, d) {
    if (!S.gente.has(de) || !d) return;
    try {
      const rec = conexion(de);
      if (d.sdp) {
        await rec.pc.setRemoteDescription(d.sdp);
        while (rec.pend.length) await rec.pc.addIceCandidate(rec.pend.shift()).catch(() => {});
        if (d.sdp.type === 'offer') { await rec.pc.setLocalDescription(await rec.pc.createAnswer()); send({ t: 'rtc', a: de, d: { sdp: rec.pc.localDescription } }); }
      } else if (d.ice) {
        if (rec.pc.remoteDescription) await rec.pc.addIceCandidate(d.ice).catch(() => {}); else rec.pend.push(d.ice);
      }
    } catch (e) { /* mensaje de voz descartado */ }
  }
  function rtcCerrar(id) {
    const rec = S.rtc.get(id); if (!rec) return;
    try { rec.pc.close(); } catch (e) { /* ya cerrada */ }
    if (rec.audio) { rec.audio.srcObject = null; rec.audio.remove(); }
    S.rtc.delete(id);
  }
  function rtcCerrarTodo() { [...S.rtc.keys()].forEach(rtcCerrar); }

  // ---------- salir ----------
  function limpiar() {
    clearInterval(S.ping); clearInterval(S.sondeo); S.conectada = false; rtcCerrarTodo();
    peersGroup.children.slice().forEach((c) => peersGroup.remove(c)); S.avatares.clear(); S.gente.clear();
    if (S.panel) { stage.remove(S.panel.mesh); S.panel = null; }
    if (S.mic) { S.mic.getTracks().forEach((t) => t.stop()); S.mic = null; S.micOn = false; }
    if (ui.formulario) ui.formulario.hidden = false; if (ui.salir) ui.salir.hidden = true; if (ui.invitar) ui.invitar.hidden = true;
    if (ui.entrar) ui.entrar.disabled = false; if (ui.crear) ui.crear.disabled = false; if (ui.gente) ui.gente.textContent = '';
    camera.position.set(0, 1.6, 0);
  }
  function salir() { S.voluntaria = true; try { S.ws && S.ws.close(); } catch (e) { /* ya cerrado */ } limpiar(); me.ticket = ''; try { sessionStorage.removeItem('bobmoulds.sala_org'); } catch (e) { /* sin almacenamiento */ } msg('Has salido de la sala.'); }

  // ---------- lobby ----------
  if (ui.entrar) ui.entrar.addEventListener('click', () => unirse(false));
  if (ui.crear) ui.crear.addEventListener('click', () => unirse(true));
  if (ui.salir) ui.salir.addEventListener('click', salir);
  if (ui.copiar) ui.copiar.addEventListener('click', async () => { try { await navigator.clipboard.writeText(ui.enlace.value); msg('Enlace copiado: envíalo a tus invitados.'); } catch (e) { ui.enlace.select(); msg('Copia el enlace con Ctrl+C.'); } });
  if (ui.codigo) ui.codigo.addEventListener('input', () => { ui.codigo.value = ui.codigo.value.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 6); });
  try { const n = localStorage.getItem('bobmoulds.sala_nombre'); if (n && ui.nombre) ui.nombre.value = n; } catch (e) { /* sin almacenamiento */ }
  const url = new URLSearchParams(location.search).get('sala');
  if (url && ui.codigo) { ui.codigo.value = url.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 6); const d = $('sala'); if (d) d.scrollIntoView(); }
  // el organizador que recarga la página recupera su sala mientras siga abierta
  try { const g = JSON.parse(sessionStorage.getItem('bobmoulds.sala_org') || 'null'); if (g && g.c && g.t && ui.codigo) { ui.codigo.value = g.c; msg('Tu sala ' + g.c + ' sigue abierta: pulsa «Volver a mi sala».'); if ($('sala-reanudar')) { $('sala-reanudar').hidden = false; $('sala-reanudar').addEventListener('click', async () => { me.ticket = g.t; me.codigo = g.c; me.nombre = (ui.nombre.value || 'Organizador').trim().slice(0, 24); try { const d = await post('/vr/sala/entrar', { codigo: g.c }); S.ice = d.ice || []; if (api.loadData) await api.loadData(); await micStart(); await abrir(); $('sala-reanudar').hidden = true; } catch (e) { msg(e.message); } }); } } } catch (e) { /* sin sala previa */ }

  const debug = () => ({ conectada: S.conectada, yo: { ...me, ticket: undefined }, gente: [...S.gente.values()].map((g) => g.nombre + (g.mic ? '*' : '')), avatares: S.avatares.size,
    voz: [...S.rtc.entries()].map(([id, r]) => ({ id, estado: r.pc.connectionState, ice: r.pc.iceConnectionState, audio: !!(r.audio && r.audio.srcObject) })), micOn: S.micOn, seguir: S.seguir,
    pos: [...S.avatares.values()].map((a) => a.cabeza.position.toArray().map((v) => Math.round(v * 100) / 100)) });
  return { active, frame, seat: seatMe, preferMode, salir, debug, estadoModo: () => (S.estado && S.estado.modo) || null };
}
