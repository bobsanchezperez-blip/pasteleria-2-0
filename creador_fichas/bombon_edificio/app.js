// Bombón arquitectónico · Pastelería 2.0 › Moldes — interfaz (ruta /edificio)
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/OrbitControls.js';
import Module from 'manifold-3d';
import {
  construir, malla, stlBinario, resumen, PRESET_PUNTAGRANDE, alturaTejado, paredes, fachadaDesdeFoto, FACHADA_POR_DEFECTO,
  huecosEnPared, perfilDesdeSilueta, TEXTURA_POR_DEFECTO, MATERIAL_TEXTURA, areaPoligono,
} from './geometria.js';
import * as DT from './detalle.js';

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const clonar = (o) => JSON.parse(JSON.stringify(o));
const CLAVE = 'pasteleria2.bombonEdificio.v1';
// Colores del lienzo tomados de la hoja común (tema oscuro de Pastelería 2.0)
const css = getComputedStyle(document.documentElement);
const C = {
  oro: (css.getPropertyValue('--gold') || '#D9A36C').trim(), texto: (css.getPropertyValue('--text') || '#F3ECE4').trim(),
  tarjeta: (css.getPropertyValue('--raised') || '#26211D').trim(), sel: '#F08A5D',
  oroSuave: 'rgba(217,163,108,.18)', rejilla: 'rgba(243,236,228,.07)', guia: 'rgba(243,236,228,.28)',
};

// ---------------------------------------------------------------------
//  Estado
// ---------------------------------------------------------------------
const PRESETS = {
  puntagrande: PRESET_PUNTAGRANDE,
  casa: {
    nombre: 'Casa canaria sencilla',
    escala: 2.5,
    planta: [[-6, 0], [6, 0], [6, 7], [-6, 7]],
    muro: { grosorPretil: 0.5, alturaPretil: 0.5, hundidoCubierta: 0.2 },
    tejado: [{ x: -7, h: 6, curva: 'recta' }, { x: 7, h: 6, curva: 'recta' }],
    elementos: [
      ...[0.2, 0.5, 0.8].map((pos) => ({ tipo: 'hueco', pared: 0, pos, z: 3.6, ancho: 1, alto: 1.5 })),
      { tipo: 'hueco', pared: 0, pos: 0.5, z: 0, ancho: 1.2, alto: 2.3 },
      { tipo: 'hueco', pared: 0, pos: 0.2, z: 0.9, ancho: 1, alto: 1.5 },
      { tipo: 'hueco', pared: 0, pos: 0.8, z: 0.9, ancho: 1, alto: 1.5 },
    ],
    salientes: [],
    base: { tipo: 'losa', alto: 3, margen: 0.6, semilla: 1, bultos: 6, rugosidad: 0.15 },
    rebajeHuecos: 0.7, relieveElementos: 0.4,
  },
};

let P = clonar(PRESET_PUNTAGRANDE);
let refs = [];                 // [{id, src, nombre, rol}]
let calib = { superior: null, alzado: null, fachada: null };
// Dos tipos de bombón: 'edificio' (3D desde la planta) y 'fachada' (la silueta de la fachada es el contorno y la
// fachada es la cara superior). En modo fachada, el lienzo de «2 · Contorno» trabaja sobre la foto de la fachada.
const esFachada = () => P.modo === 'fachada';
const CP = () => (esFachada() ? 'fachada' : 'superior');
let alternos = {};   // los parámetros del otro modo, para poder volver sin perderlos
// superior: {img, mPorPx, rot, tx, ty}  (mundo = R(rot)·(px·m, −py·m) + t)
// alzado:   {img, a:[px,py], b:[px,py]} (a = extremo izq. a ras de suelo, b = extremo dcho.)

function guardarLocal() {
  try { localStorage.setItem(CLAVE, JSON.stringify({ P, refs, calib })); }
  catch { try { localStorage.setItem(CLAVE, JSON.stringify({ P, refs: [], calib })); } catch { /* sin almacenamiento */ } }
}
function cargarLocal() {
  try {
    const d = JSON.parse(localStorage.getItem(CLAVE) || 'null');
    if (d?.P) { P = d.P; refs = d.refs || []; calib = { fachada: null, ...(d.calib || calib) }; }
  } catch { /* nada guardado */ }
}

// ---------------------------------------------------------------------
//  Motor 3D
// ---------------------------------------------------------------------
let wasm, modeloActual, mallaActual;
const visor = $('#vista3d');
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
visor.appendChild(renderer.domElement);
const escena = new THREE.Scene();
const camara = new THREE.PerspectiveCamera(35, 1, 0.1, 2000);
camara.up.set(0, 0, 1);
const controles = new OrbitControls(camara, renderer.domElement);
controles.enableDamping = true;
escena.add(new THREE.HemisphereLight(0xfff4e6, 0x2a1a10, 1.0));
const sol = new THREE.DirectionalLight(0xffffff, 2.2); sol.position.set(-40, -60, 80); escena.add(sol);
const contra = new THREE.DirectionalLight(0xffe0c0, 0.6); contra.position.set(50, 40, 30); escena.add(contra);
const material = new THREE.MeshStandardMaterial({ color: 0x6e4029, roughness: 0.42, metalness: 0.05, flatShading: true });
const objeto = new THREE.Mesh(new THREE.BufferGeometry(), material);
escena.add(objeto);
const rejilla = new THREE.GridHelper(120, 24, 0x5a4b3e, 0x302822);
rejilla.rotation.x = Math.PI / 2; escena.add(rejilla);

function ajustarTamano() {
  const r = visor.getBoundingClientRect();
  renderer.setSize(r.width, r.height, false);
  camara.aspect = r.width / Math.max(r.height, 1); camara.updateProjectionMatrix();
}
new ResizeObserver(ajustarTamano).observe(visor);
(function bucle() { controles.update(); renderer.render(escena, camara); requestAnimationFrame(bucle); })();

function encuadrar(vista = 'iso') {
  const g = objeto.geometry; if (!g.boundingBox) return;
  const bb = g.boundingBox, c = bb.getCenter(new THREE.Vector3()), t = bb.getSize(new THREE.Vector3());
  const d = Math.max(t.x, t.y, t.z) * 2.4;
  const dirs = { frente: [0, -1, 0.15], iso: [-0.7, -1, 0.75], arriba: [0, -0.001, 1], lado: [1, -0.15, 0.2] };
  const v = new THREE.Vector3(...dirs[vista]).normalize().multiplyScalar(d);
  camara.position.copy(c).add(v); controles.target.copy(c); controles.update();
}
$$('.be-vistas button').forEach((b) => b.onclick = () => encuadrar(b.dataset.vista));

let pendiente = null, primeraVez = true, ultimoEncuadre = null;
function regenerar() {
  guardarLocal(); pintarGuia();
  clearTimeout(pendiente);
  pendiente = setTimeout(() => {
    if (!wasm) return;
    if (P.planta.length < 3) {
      $('#resumen').innerHTML = '<span>Aún no hay contorno. Pulsa <b>Generar vista previa</b> para empezar con un borrador, o trázalo sobre la foto en <b>2 · Planta</b>.</span>';
      objeto.visible = false; pintarAvisos(); return;
    }
    try {
      const nuevo = construir(wasm, P);
      try { modeloActual?.delete?.(); } catch { /* ya liberado */ }
      modeloActual = nuevo; objeto.visible = true;
      mallaActual = malla(modeloActual);
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(mallaActual.posiciones, 3));
      g.setIndex(new THREE.BufferAttribute(mallaActual.indices, 1));
      g.computeVertexNormals(); g.computeBoundingBox();
      objeto.geometry.dispose(); objeto.geometry = g;
      pintarResumen(resumen(modeloActual));
      // re-encuadra la cámara la primera vez o si el modelo se ha movido / cambiado mucho de tamaño
      const c = g.boundingBox.getCenter(new THREE.Vector3()), t = g.boundingBox.getSize(new THREE.Vector3()).length();
      if (primeraVez || !ultimoEncuadre || c.distanceTo(ultimoEncuadre.c) > 0.4 * t || t / ultimoEncuadre.t > 1.6 || ultimoEncuadre.t / t > 1.6) {
        encuadrar('iso'); primeraVez = false; ultimoEncuadre = { c, t };
      }
    } catch (e) {
      console.error(e); modeloActual = null; mallaActual = null;
      $('#resumen').innerHTML = `<span class="be-error">No se pudo generar: ${e.message || e}. Revisa la planta (sin cruces) y los valores.</span>`;
    }
    pintarAvisos();
  }, 180);
}

function pintarResumen(r) {
  const [x, y, z] = r.tam.map((v) => v.toFixed(1));
  $('#resumen').innerHTML = `
    <b>${x} × ${y} × ${z} mm</b>
    <span>${r.volumen.toFixed(2)} cm³ · ≈ ${r.gramos.toFixed(1)} g de chocolate macizo</span>
    <span class="${r.genus === 0 ? 'be-ok' : 'be-error'}">${r.genus === 0 ? '✔ Sólido cerrado' : '⚠ Revisa la geometría'} · ${r.triangulos} triángulos</span>`;
}

// ---------------------------------------------------------------------
//  Pasos / navegación
// ---------------------------------------------------------------------
$$('#pasos button').forEach((b) => b.onclick = () => {
  $$('#pasos button').forEach((x) => x.classList.toggle('activo', x === b));
  $$('.be-paso').forEach((s) => s.hidden = s.dataset.paso !== b.dataset.paso);
  if (b.dataset.paso === 'planta') redibujarPlanta();
  if (b.dataset.paso === 'tejado') redibujarPerfil();
  if (b.dataset.paso === 'detalle') pintarDetalle();
});

// ---------------------------------------------------------------------
//  1 · Referencias
// ---------------------------------------------------------------------
function añadirImagen(src, nombre, rolForzado) {
  const id = 'r' + Date.now().toString(36) + Math.random().toString(36).slice(2, 5);
  const rol = rolForzado || (!refs.some((r) => r.rol === 'superior') ? 'superior' : !refs.some((r) => r.rol === 'alzado') ? 'alzado' : 'otra');
  refs.push({ id, src, nombre, rol });
  pintarGaleria(); guardarLocal();
  return id;
}
function leerArchivo(f) {
  if (!f.type.startsWith('image/')) return;
  const r = new FileReader();
  r.onload = () => reducirImagen(r.result, 1600).then((src) => añadirImagen(src, f.name));
  r.readAsDataURL(f);
}
function reducirImagen(src, max) {
  return new Promise((ok) => {
    const im = new Image();
    im.onload = () => {
      const k = Math.min(1, max / Math.max(im.width, im.height));
      if (k === 1) return ok(src);
      const c = document.createElement('canvas'); c.width = im.width * k; c.height = im.height * k;
      c.getContext('2d').drawImage(im, 0, 0, c.width, c.height);
      ok(c.toDataURL('image/jpeg', 0.85));
    };
    im.onerror = () => ok(src);
    im.src = src;
  });
}
$('#subirFotos').onchange = (e) => [...e.target.files].forEach(leerArchivo);
const zona = $('#zonaSoltar');
zona.ondragover = (e) => { e.preventDefault(); zona.classList.add('sobre'); };
zona.ondragleave = () => zona.classList.remove('sobre');
zona.ondrop = (e) => { e.preventDefault(); zona.classList.remove('sobre'); [...e.dataTransfer.files].forEach(leerArchivo); };
document.addEventListener('paste', (e) => {
  for (const it of e.clipboardData?.items || []) if (it.type.startsWith('image/')) leerArchivo(it.getAsFile());
});

$('#btnEnlace').onclick = () => {
  const url = $('#enlace').value.trim(); if (!url) return;
  const aviso = $('#avisoEnlace'); aviso.hidden = true;
  const gm = url.match(/google\.[^/]+\/maps.*@(-?\d+\.\d+),(-?\d+\.\d+)/) || url.match(/maps\.app\.goo\.gl|goo\.gl\/maps/);
  if (gm) {
    const sat = gm[1] ? `https://www.google.com/maps/@${gm[1]},${gm[2]},45m/data=!3m1!1e3` : url;
    aviso.innerHTML = `Es un enlace de mapas: no se puede incrustar la imagen. <a href="${sat}" target="_blank" rel="noopener">Abre la vista satélite</a>, quita las etiquetas (Capas → Más → Etiquetas), haz una captura de la cubierta <b>con la barra de escala visible</b> (<kbd>Win+Mayús+S</kbd>) y pégala aquí con <kbd>Ctrl+V</kbd>.`;
    aviso.hidden = false; return;
  }
  const im = new Image();
  im.onload = () => { añadirImagen(url, url.split('/').pop().split('?')[0] || 'enlace'); $('#enlace').value = ''; };
  im.onerror = () => {
    aviso.innerHTML = 'No se pudo cargar esa imagen (puede que la página no permita mostrarla fuera). Ábrela, guárdala o cópiala y pégala aquí con <kbd>Ctrl+V</kbd>.';
    aviso.hidden = false;
    window.open(url, '_blank', 'noopener');
  };
  im.src = url;
};

function pintarGaleria() {
  const g = $('#galeria'); g.innerHTML = '';
  refs.forEach((r) => {
    const d = document.createElement('div'); d.className = 'be-foto';
    d.innerHTML = `<img src="${r.src}" alt="">
      <select>${['superior', 'alzado', 'otra'].map((x) => `<option value="${x}" ${x === r.rol ? 'selected' : ''}>${{ superior: 'Vista superior', alzado: 'Alzado', otra: 'Otra' }[x]}</option>`).join('')}</select>
      <button title="Quitar">✕</button>`;
    d.querySelector('select').onchange = (e) => { r.rol = e.target.value; rellenarSelectoresImg(); guardarLocal(); };
    d.querySelector('button').onclick = () => { refs = refs.filter((x) => x !== r); pintarGaleria(); guardarLocal(); };
    g.appendChild(d);
  });
  rellenarSelectoresImg();
  rellenarFotoAuto();
  rellenarDetalles();
  pintarGuia();
}
function irA(paso) { $(`#pasos [data-paso="${paso}"]`).click(); }
function pintarGuia() {
  const g = $('#guia'); if (!g) return;
  const sup = refs.some((r) => r.rol === 'superior'), alz = refs.some((r) => r.rol === 'alzado');
  const cal = !!calib[CP()]?.mPorPx, cont = P.planta.length >= 3, perf = !!calib.alzado?.a;
  const paso = (ok, txt) => `<li class="${ok ? 'hecho' : 'pend'}">${ok ? '✔' : '○'} ${txt}</li>`;
  g.innerHTML = `<b>Siguientes pasos</b><ol>
    ${paso(sup, 'Foto de la vista superior (satélite o dron)')}
    ${paso(cal, 'Calibrar su escala en «2 · Planta» (barra de escala del mapa)')}
    ${paso(cont, 'Trazar el contorno del edificio sobre la foto')}
    ${paso(alz && perf, 'Alzado calibrado y alturas del tejado en «3 · Alturas» (opcional)')}
  </ol>
  <div class="be-fila">
    ${!cont && sup ? '<button type="button" class="btn" data-ir="planta">Ir a trazar el contorno →</button>' : ''}
    ${cont && alz && !perf ? '<button type="button" class="btn" data-ir="tejado">Ir a las alturas →</button>' : ''}
    <button type="button" class="btn ghost" data-gen>${cont ? 'Actualizar vista previa' : 'Vista previa con un borrador'}</button>
  </div>`;
  $$('[data-ir]', g).forEach((b) => b.onclick = () => irA(b.dataset.ir));
  $('[data-gen]', g).onclick = generarVistaPrevia;
}
function rellenarFotoAuto() {
  const s = $('#autoFoto'); if (!s) return; const v = s.value;
  const lista = refs.filter((r) => r.src.startsWith('data:image/'));
  s.innerHTML = '<option value="">— sin foto —</option>' + lista.map((r) => `<option value="${r.id}">${esc(r.nombre || 'foto')}</option>`).join('');
  if (v === '' && s.dataset.elegido) s.value = '';
  else if (lista.some((r) => r.id === v)) s.value = v;
  else { const alz = lista.find((r) => r.rol !== 'superior'); s.value = alz ? alz.id : ''; }
}
function rellenarSelectoresImg() {
  for (const [sel, rol, key] of [['#imgSuperior', esFachada() ? 'alzado' : 'superior', CP()], ['#imgAlzado', 'alzado', 'alzado']]) {
    const s = $(sel), act = calib[key]?.img;
    const lista = refs.filter((r) => r.rol === rol || r.id === act || (key === 'fachada' && r.rol !== 'superior'));
    s.innerHTML = '<option value="">— ninguna —</option>' + lista.map((r, i) => `<option value="${r.id}">${r.nombre || rol + ' ' + (i + 1)}</option>`).join('');
    s.value = act && lista.some((r) => r.id === act) ? act : (lista[0]?.id || '');
    if (s.value && calib[key]?.img !== s.value) calib[key] = { ...(calib[key] || {}), img: s.value };
  }
}
const imgCache = {};
function imagen(id) {
  const r = refs.find((x) => x.id === id); if (!r) return null;
  if (!imgCache[id]) { const im = new Image(); im.onload = () => { redibujarPlanta(); redibujarPerfil(); }; im.src = r.src; imgCache[id] = im; }
  return imgCache[id].complete ? imgCache[id] : null;
}

// ---------------------------------------------------------------------
//  Lienzo 2D genérico con zoom/desplazamiento
// ---------------------------------------------------------------------
function crearLienzo(canvas, opciones) {
  const L = { canvas, ctx: canvas.getContext('2d'), z: 20, ox: 0, oy: 0, ...opciones };
  const ajustar = () => {
    const r = canvas.getBoundingClientRect();
    if (r.width < 10) return;
    canvas.width = r.width * devicePixelRatio; canvas.height = r.height * devicePixelRatio;
    L.dibujar();
  };
  new ResizeObserver(ajustar).observe(canvas);
  L.sincronizar = () => {
    const r = canvas.getBoundingClientRect();
    const w = Math.round(r.width * devicePixelRatio), h = Math.round(r.height * devicePixelRatio);
    if (r.width >= 10 && (canvas.width !== w || canvas.height !== h)) { canvas.width = w; canvas.height = h; }
    return r.width >= 10;
  };
  L.aPantalla = (x, y) => [L.ox + x * L.z, L.oy - y * L.z];
  L.aMundo = (sx, sy) => [(sx - L.ox) / L.z, (L.oy - sy) / L.z];
  L.evento = (e) => { const r = canvas.getBoundingClientRect(); return [(e.clientX - r.left) * devicePixelRatio, (e.clientY - r.top) * devicePixelRatio]; };
  canvas.addEventListener('wheel', (e) => {
    e.preventDefault();
    const [sx, sy] = L.evento(e), [wx, wy] = L.aMundo(sx, sy);
    L.z *= e.deltaY < 0 ? 1.15 : 1 / 1.15;
    L.ox = sx - wx * L.z; L.oy = sy + wy * L.z; L.dibujar();
  }, { passive: false });
  let pan = null;
  canvas.addEventListener('pointerdown', (e) => {
    if (e.button === 1 || e.button === 2 || e.shiftKey) { pan = [e.clientX, e.clientY, L.ox, L.oy]; e.preventDefault(); return; }
    L.abajo?.(e);
  });
  canvas.addEventListener('pointermove', (e) => {
    if (pan) { L.ox = pan[2] + (e.clientX - pan[0]) * devicePixelRatio; L.oy = pan[3] + (e.clientY - pan[1]) * devicePixelRatio; L.dibujar(); return; }
    L.mover?.(e);
  });
  addEventListener('pointerup', (e) => { if (pan) { pan = null; return; } L.arriba?.(e); });
  canvas.addEventListener('contextmenu', (e) => e.preventDefault());
  canvas.addEventListener('dblclick', (e) => L.doble?.(e));
  L.encuadrar = (x0, y0, x1, y1) => {
    const W = canvas.width, H = canvas.height, m = 40 * devicePixelRatio;
    L.z = Math.min((W - 2 * m) / Math.max(x1 - x0, 1e-6), (H - 2 * m) / Math.max(y1 - y0, 1e-6));
    L.ox = W / 2 - ((x0 + x1) / 2) * L.z; L.oy = H / 2 + ((y0 + y1) / 2) * L.z;
  };
  return L;
}

// ---------------------------------------------------------------------
//  2 · Planta
// ---------------------------------------------------------------------
let modoPlanta = 'dibujar', selV = -1, arrastre = null, puntosCalib = [];
const LP = crearLienzo($('#lienzoPlanta'), {});
let plantaEncuadrada = false;

const rot = (x, y, a) => [x * Math.cos(a) - y * Math.sin(a), x * Math.sin(a) + y * Math.cos(a)];
function pxAMundoSup([px, py]) {
  const c = calib[CP()]; const [x, y] = rot(px * c.mPorPx, -py * c.mPorPx, c.rot || 0);
  return [x + (c.tx || 0), y + (c.ty || 0)];
}
function mundoAPxSup([x, y]) {
  const c = calib[CP()]; const [a, b] = rot(x - (c.tx || 0), y - (c.ty || 0), -(c.rot || 0));
  return [a / c.mPorPx, -b / c.mPorPx];
}

LP.dibujar = function () {
  if (!LP.sincronizar()) return;
  const { ctx, canvas } = LP; const dpr = devicePixelRatio;
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (!plantaEncuadrada && canvas.clientWidth > 10) {
    const xs = P.planta.map((p) => p[0]), ys = P.planta.map((p) => p[1]);
    if (xs.length) LP.encuadrar(Math.min(...xs) - 3, Math.min(...ys) - 3, Math.max(...xs) + 3, Math.max(...ys) + 3);
    plantaEncuadrada = true;
  }
  // rejilla de 1 m
  const [wx0, wy1] = LP.aMundo(0, 0), [wx1, wy0] = LP.aMundo(canvas.width, canvas.height);
  ctx.strokeStyle = C.rejilla; ctx.lineWidth = 1;
  const paso = LP.z < 6 ? 5 : 1;
  for (let x = Math.floor(wx0 / paso) * paso; x < wx1; x += paso) { const [sx] = LP.aPantalla(x, 0); ctx.beginPath(); ctx.moveTo(sx, 0); ctx.lineTo(sx, canvas.height); ctx.stroke(); }
  for (let y = Math.floor(wy0 / paso) * paso; y < wy1; y += paso) { const [, sy] = LP.aPantalla(0, y); ctx.beginPath(); ctx.moveTo(0, sy); ctx.lineTo(canvas.width, sy); ctx.stroke(); }
  // imagen de referencia
  const c = calib[CP()], im = c?.img && imagen(c.img);
  if (im) {
    ctx.save();
    ctx.globalAlpha = +$('#opSuperior').value;
    if (c.mPorPx) {
      const [sx, sy] = LP.aPantalla(c.tx || 0, c.ty || 0);
      ctx.translate(sx, sy); ctx.rotate(-(c.rot || 0)); ctx.scale(c.mPorPx * LP.z, c.mPorPx * LP.z);
      ctx.drawImage(im, 0, 0);
    } else {
      // sin calibrar: se muestra a 1 px = 2 cm para poder marcar los puntos de calibración
      const [sx, sy] = LP.aPantalla(0, 0); ctx.translate(sx, sy); ctx.scale(0.02 * LP.z, 0.02 * LP.z); ctx.drawImage(im, 0, 0);
    }
    ctx.restore();
  }
  // puntos de calibración
  ctx.fillStyle = C.sel;
  puntosCalib.forEach((p) => { const [sx, sy] = LP.aPantalla(...p); ctx.beginPath(); ctx.arc(sx, sy, 5 * dpr, 0, 7); ctx.fill(); });
  if (puntosCalib.length === 2) { ctx.strokeStyle = C.sel; ctx.lineWidth = 2 * dpr; ctx.beginPath(); ctx.moveTo(...LP.aPantalla(...puntosCalib[0])); ctx.lineTo(...LP.aPantalla(...puntosCalib[1])); ctx.stroke(); }
  // planta
  const pts = P.planta.map((p) => LP.aPantalla(...p));
  if (pts.length) {
    ctx.beginPath(); pts.forEach((p, i) => (i ? ctx.lineTo(...p) : ctx.moveTo(...p))); ctx.closePath();
    ctx.fillStyle = C.oroSuave; ctx.fill();
    ctx.strokeStyle = C.oro; ctx.lineWidth = 2.5 * dpr; ctx.stroke();
    ctx.font = `${11 * dpr}px system-ui`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    paredes(P.planta).forEach(([a, b], i) => {
      const [sx, sy] = LP.aPantalla((a[0] + b[0]) / 2, (a[1] + b[1]) / 2);
      const L = Math.hypot(b[0] - a[0], b[1] - a[1]);
      ctx.fillStyle = C.tarjeta; ctx.fillRect(sx - 32 * dpr, sy - 9 * dpr, 64 * dpr, 18 * dpr);
      ctx.fillStyle = C.texto; ctx.fillText(`P${i} · ${L.toFixed(1)} m`, sx, sy);
    });
    pts.forEach((p, i) => { ctx.fillStyle = i === selV ? C.sel : C.oro; ctx.beginPath(); ctx.arc(...p, (i === selV ? 6 : 4.5) * dpr, 0, 7); ctx.fill(); });
  }
};
function redibujarPlanta() { if (!$('[data-paso="planta"].be-paso').hidden) LP.dibujar(); }
function verticeCerca(sx, sy) {
  const r = 10 * devicePixelRatio;
  return P.planta.findIndex((p) => { const [a, b] = LP.aPantalla(...p); return Math.hypot(a - sx, b - sy) < r; });
}
LP.abajo = (e) => {
  const [sx, sy] = LP.evento(e), w = LP.aMundo(sx, sy);
  if (modoPlanta === 'calibrar') {
    if (puntosCalib.length >= 2) puntosCalib = [];
    puntosCalib.push(w); infoCalibracion(); LP.dibujar(); return;
  }
  const i = verticeCerca(sx, sy);
  if (i >= 0) { selV = i; arrastre = i; }
  else { P.planta.push(w.map((v) => +v.toFixed(2))); selV = P.planta.length - 1; arrastre = selV; cambioPlanta(); }
  LP.dibujar();
};
LP.mover = (e) => {
  if (arrastre == null) return;
  const w = LP.aMundo(...LP.evento(e)); P.planta[arrastre] = w.map((v) => +v.toFixed(2)); LP.dibujar(); pintarTablaPlanta();
};
LP.arriba = () => { if (arrastre != null) { arrastre = null; cambioPlanta(); } };
LP.doble = (e) => {
  const [sx, sy] = LP.evento(e); const w = LP.aMundo(sx, sy);
  let mejor = -1, dmin = 12 / LP.z;
  paredes(P.planta).forEach(([a, b], i) => {
    const dx = b[0] - a[0], dy = b[1] - a[1], t = Math.max(0, Math.min(1, ((w[0] - a[0]) * dx + (w[1] - a[1]) * dy) / (dx * dx + dy * dy)));
    const d = Math.hypot(a[0] + dx * t - w[0], a[1] + dy * t - w[1]); if (d < dmin) { dmin = d; mejor = i; }
  });
  if (mejor >= 0) { P.planta.splice(mejor + 1, 0, w.map((v) => +v.toFixed(2))); selV = mejor + 1; cambioPlanta(); }
};
$$('#herrPlanta [data-modo]').forEach((b) => b.onclick = () => {
  modoPlanta = b.dataset.modo; puntosCalib = [];
  $$('#herrPlanta [data-modo]').forEach((x) => x.classList.toggle('activo', x === b)); infoCalibracion(); LP.dibujar();
});
function infoCalibracion() {
  const el = $('#calibInfo'), c = calib[CP()];
  if (modoPlanta !== 'calibrar') {
    el.innerHTML = c?.mPorPx ? `Escala de la foto: 1 px = ${(c.mPorPx * 100).toFixed(1)} cm.` : (c?.img ? 'Foto sin calibrar: pulsa «Calibrar escala».' : '');
    return;
  }
  if (!c?.img) { el.innerHTML = 'Elige primero una vista superior.'; return; }
  if (puntosCalib.length < 2) { el.innerHTML = `Marca dos puntos de distancia conocida (por ejemplo, los extremos de la barra de escala del mapa). ${puntosCalib.length}/2`; return; }
  el.innerHTML = `Distancia real entre los puntos: <input id="distCalib" type="number" step="0.1" value="5" style="width:6em"> m <button id="okCalib" class="btn">Aplicar</button>`;
  $('#okCalib').onclick = () => {
    const dReal = +$('#distCalib').value; if (!(dReal > 0)) return;
    const pxA = c.mPorPx ? mundoAPxSup(puntosCalib[0]) : puntosCalib[0].map((v, i) => (i ? -v : v) / 0.02);
    const pxB = c.mPorPx ? mundoAPxSup(puntosCalib[1]) : puntosCalib[1].map((v, i) => (i ? -v : v) / 0.02);
    calib[CP()] = { ...c, mPorPx: dReal / Math.hypot(pxB[0] - pxA[0], pxB[1] - pxA[1]), rot: c.rot || 0, tx: c.tx || 0, ty: c.ty || 0 };
    puntosCalib = []; modoPlanta = 'dibujar';
    $$('#herrPlanta [data-modo]').forEach((x) => x.classList.toggle('activo', x.dataset.modo === 'dibujar'));
    const im = imagen(c.img);
    if (im) { const a = pxAMundoSup([0, 0]), b = pxAMundoSup([im.width, im.height]); LP.encuadrar(Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[0], b[0]), Math.max(a[1], b[1])); }
    infoCalibracion(); LP.dibujar(); guardarLocal();
  };
}
$('#imgSuperior').onchange = (e) => { calib[CP()] = e.target.value ? { img: e.target.value } : null; plantaEncuadrada = false; infoCalibracion(); LP.dibujar(); guardarLocal(); };
$('#opSuperior').oninput = () => LP.dibujar();
$('#btnBorrarVertice').onclick = () => { if (selV >= 0 && P.planta.length > 3) { P.planta.splice(selV, 1); selV = -1; cambioPlanta(); } };
$('#btnLimpiarPlanta').onclick = () => { if (confirm('¿Vaciar el contorno?')) { P.planta = []; selV = -1; cambioPlanta(); } };
$('#btnAlinear').onclick = () => alinearPared(+$('#paredAlinear').value);
function alinearPared(i) {
  const [a, b] = paredes(P.planta)[i] || [];
  if (!a) return;
  const th = -Math.atan2(b[1] - a[1], b[0] - a[0]);
  const cx = P.planta.reduce((s, p) => s + p[0], 0) / P.planta.length, cy = P.planta.reduce((s, p) => s + p[1], 0) / P.planta.length;
  let nuevos = P.planta.map(([x, y]) => { const [u, v] = rot(x - cx, y - cy, th); return [u, v]; });
  const xs = nuevos.map((p) => p[0]), ys = nuevos.map((p) => p[1]);
  const dx = -(Math.min(...xs) + Math.max(...xs)) / 2, dy = -Math.min(...ys);
  nuevos = nuevos.map(([x, y]) => [+(x + dx).toFixed(2), +(y + dy).toFixed(2)]);
  if (calib[CP()]?.mPorPx) { // la foto gira con la planta
    const c = calib[CP()]; const [t1, t2] = rot((c.tx || 0) - cx, (c.ty || 0) - cy, th);
    calib[CP()] = { ...c, rot: (c.rot || 0) + th, tx: t1 + dx, ty: t2 + dy };
  }
  // los volúmenes (torres, cuerpos) giran con la planta
  for (const v of P.volumenes || []) v.planta = v.planta.map(([x, y]) => { const [u, w] = rot(x - cx, y - cy, th); return [+(u + dx).toFixed(2), +(w + dy).toFixed(2)]; });
  P.planta = nuevos; plantaEncuadrada = false; cambioPlanta();
}
function pintarTablaPlanta() {
  const t = $('#tablaPlanta');
  t.innerHTML = '<tr><th>#</th><th>x</th><th>y</th></tr>' + P.planta.map((p, i) =>
    `<tr><td>${i}</td><td><input type="number" step="0.05" value="${p[0]}" data-i="${i}" data-c="0"></td><td><input type="number" step="0.05" value="${p[1]}" data-i="${i}" data-c="1"></td></tr>`).join('');
  $$('input', t).forEach((inp) => inp.onchange = () => { P.planta[+inp.dataset.i][+inp.dataset.c] = +inp.value; cambioPlanta(); });
}
function cambioPlanta() {
  pintarTablaPlanta(); rellenarSelectoresPared(); LP.dibujar(); redibujarPerfil(); pintarElementos(); pintarSalientes();
  if (P.planta.length >= 3) regenerar();
}
function rellenarSelectoresPared() {
  const ops = paredes(P.planta).map((_, i) => `<option value="${i}">P${i}</option>`).join('');
  for (const s of ['#paredAlinear', '#serPared']) { const v = $(s).value; $(s).innerHTML = ops; if (v) $(s).value = v; }
}

// ---------------------------------------------------------------------
//  3 · Alturas (perfil del tejado)
// ---------------------------------------------------------------------
let modoPerfil = 'puntos', selP = -1, arrP = null, clicksAlz = [];
const LT = crearLienzo($('#lienzoPerfil'), {});
let perfilEncuadrado = false;
const rangoX = () => { const xs = P.planta.map((p) => p[0]); return xs.length ? [Math.min(...xs), Math.max(...xs)] : [-10, 10]; };
function pxAlzAMundo([px, py]) {
  const c = calib.alzado, [x0, x1] = rangoX(), k = (x1 - x0) / (c.b[0] - c.a[0]);
  return [x0 + (px - c.a[0]) * k, ((c.a[1] + c.b[1]) / 2 - py) * k];
}
LT.dibujar = function () {
  if (!LT.sincronizar()) return;
  const { ctx, canvas } = LT, dpr = devicePixelRatio;
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, canvas.width, canvas.height);
  const [x0, x1] = rangoX(), hmax = Math.max(...P.tejado.map((p) => p.h), 4);
  if (!perfilEncuadrado && canvas.clientWidth > 10) { LT.encuadrar(x0 - 1.5, -1, x1 + 1.5, hmax + 2); perfilEncuadrado = true; }
  const c = calib.alzado, im = c?.img && imagen(c.img);
  if (im) {
    ctx.save(); ctx.globalAlpha = +$('#opAlzado').value;
    if (c.a && c.b) {
      const k = (x1 - x0) / (c.b[0] - c.a[0]), [sx, sy] = LT.aPantalla(x0, 0);
      ctx.translate(sx, sy); ctx.scale(k * LT.z, k * LT.z); ctx.translate(-c.a[0], -(c.a[1] + c.b[1]) / 2);
    } else { const [sx, sy] = LT.aPantalla(x0, hmax + 1); ctx.translate(sx, sy); const k = ((x1 - x0) * LT.z) / im.width; ctx.scale(k, k); }
    ctx.drawImage(im, 0, 0); ctx.restore();
  }
  // suelo y extremos
  ctx.strokeStyle = C.guia; ctx.lineWidth = dpr; ctx.setLineDash([4 * dpr, 4 * dpr]);
  ctx.beginPath(); ctx.moveTo(...LT.aPantalla(x0 - 50, 0)); ctx.lineTo(...LT.aPantalla(x1 + 50, 0)); ctx.stroke();
  for (const x of [x0, x1]) { ctx.beginPath(); ctx.moveTo(...LT.aPantalla(x, 0)); ctx.lineTo(...LT.aPantalla(x, hmax + 3)); ctx.stroke(); }
  ctx.setLineDash([]);
  // perfil
  ctx.beginPath();
  for (let i = 0; i <= 300; i++) { const x = x0 + (x1 - x0) * (i / 300); const p = LT.aPantalla(x, alturaTejado(P.tejado, x)); i ? ctx.lineTo(...p) : ctx.moveTo(...p); }
  ctx.lineTo(...LT.aPantalla(x1, 0)); ctx.lineTo(...LT.aPantalla(x0, 0)); ctx.closePath();
  ctx.fillStyle = C.oroSuave; ctx.fill(); ctx.strokeStyle = C.oro; ctx.lineWidth = 2.5 * dpr; ctx.stroke();
  P.tejado.forEach((p, i) => { const [sx, sy] = LT.aPantalla(p.x, p.h); ctx.fillStyle = i === selP ? C.sel : C.oro; ctx.beginPath(); ctx.arc(sx, sy, 5 * dpr, 0, 7); ctx.fill(); });
  ctx.fillStyle = C.sel; clicksAlz.forEach((p) => { ctx.beginPath(); ctx.arc(...LT.aPantalla(...p), 5 * dpr, 0, 7); ctx.fill(); });
};
function redibujarPerfil() { if (!$('[data-paso="tejado"].be-paso').hidden) LT.dibujar(); pintarTablaTejado(); }
LT.abajo = (e) => {
  const [sx, sy] = LT.evento(e), w = LT.aMundo(sx, sy);
  if (modoPerfil === 'calibrarAlzado') {
    const c = calib.alzado; const im = c?.img && imagen(c.img); if (!im) return;
    // convertir clic de pantalla a píxel de imagen con la transformación sin calibrar
    const [x0, x1] = rangoX(), hmax = Math.max(...P.tejado.map((p) => p.h), 4);
    const [ox, oy] = LT.aPantalla(x0, hmax + 1), k = ((x1 - x0) * LT.z) / im.width;
    clicksAlz.push([(sx - ox) / k, (sy - oy) / k]);
    if (clicksAlz.length === 2) {
      calib.alzado = { ...c, a: clicksAlz[0], b: clicksAlz[1] }; clicksAlz = []; modoPerfil = 'puntos';
      $$('#herrPerfil [data-modo]').forEach((x) => x.classList.toggle('activo', x.dataset.modo === 'puntos')); guardarLocal();
    }
    infoAlzado(); LT.dibujar(); return;
  }
  const r = 10 * devicePixelRatio;
  const i = P.tejado.findIndex((p) => { const [a, b] = LT.aPantalla(p.x, p.h); return Math.hypot(a - sx, b - sy) < r; });
  if (i >= 0) { selP = i; arrP = i; }
  else { P.tejado.push({ x: +w[0].toFixed(2), h: +Math.max(0.5, w[1]).toFixed(2), curva: 'recta' }); P.tejado.sort((a, b) => a.x - b.x); selP = -1; cambioTejado(); }
  LT.dibujar();
};
LT.mover = (e) => {
  if (arrP == null) return;
  const w = LT.aMundo(...LT.evento(e)); const p = P.tejado[arrP]; p.x = +w[0].toFixed(2); p.h = +Math.max(0.5, w[1]).toFixed(2); LT.dibujar();
};
LT.arriba = () => { if (arrP != null) { arrP = null; const p = P.tejado[selP]; P.tejado.sort((a, b) => a.x - b.x); selP = P.tejado.indexOf(p); cambioTejado(); } };
$$('#herrPerfil [data-modo]').forEach((b) => b.onclick = () => {
  modoPerfil = b.dataset.modo; clicksAlz = [];
  if (modoPerfil === 'calibrarAlzado' && calib.alzado) { calib.alzado = { img: calib.alzado.img }; }
  $$('#herrPerfil [data-modo]').forEach((x) => x.classList.toggle('activo', x === b)); infoAlzado(); LT.dibujar();
});
function infoAlzado() {
  const el = $('#calibAlzInfo');
  if (modoPerfil === 'calibrarAlzado') el.innerHTML = `Marca en la foto, a ras de suelo, el extremo <b>izquierdo</b> y luego el <b>derecho</b> del edificio (los mismos que en la planta). ${clicksAlz.length}/2`;
  else el.innerHTML = calib.alzado?.a ? 'Alzado calibrado: clic sobre la foto para añadir puntos del tejado, arrastra para ajustarlos.' : (calib.alzado?.img ? 'Calibra el alzado para dibujar el perfil encima de la foto.' : 'Clic para añadir puntos; arrastra para moverlos.');
}
$('#imgAlzado').onchange = (e) => { calib.alzado = e.target.value ? { img: e.target.value } : null; infoAlzado(); LT.dibujar(); guardarLocal(); };
$('#opAlzado').oninput = () => LT.dibujar();
function pintarTablaTejado() {
  pintarVolumenes();
  const t = $('#tablaTejado');
  t.innerHTML = '<tr><th>x (m)</th><th>altura (m)</th><th>tramo que llega</th><th></th></tr>' + P.tejado.map((p, i) => `
    <tr><td><input type="number" step="0.1" value="${p.x}" data-i="${i}" data-k="x"></td>
    <td><input type="number" step="0.1" value="${p.h}" data-i="${i}" data-k="h"></td>
    <td><select data-i="${i}" data-k="curva">${['recta', 'suave', 'concava', 'convexa'].map((c) => `<option ${c === p.curva ? 'selected' : ''} value="${c}">${{ recta: 'Recta', suave: 'Suave (S)', concava: 'Cóncava', convexa: 'Convexa' }[c]}</option>`).join('')}</select></td>
    <td><button data-borrar="${i}" class="be-mini">✕</button></td></tr>`).join('');
  $$('[data-k]', t).forEach((inp) => inp.onchange = () => { const p = P.tejado[+inp.dataset.i]; p[inp.dataset.k] = inp.dataset.k === 'curva' ? inp.value : +inp.value; P.tejado.sort((a, b) => a.x - b.x); cambioTejado(); });
  $$('[data-borrar]', t).forEach((b) => b.onclick = () => { if (P.tejado.length > 1) { P.tejado.splice(+b.dataset.borrar, 1); cambioTejado(); } });
}
$('#btnPuntoTejado').onclick = () => { const [x0, x1] = rangoX(); P.tejado.push({ x: +((x0 + x1) / 2).toFixed(2), h: P.tejado[0]?.h || 6, curva: 'recta' }); P.tejado.sort((a, b) => a.x - b.x); cambioTejado(); };
function pintarVolumenes() {
  const box = $('#bloqueVolumenes'); if (!box) return;
  box.hidden = esFachada() || !(P.volumenes || []).some((v) => !v.auto);
  if (box.hidden) return;
  const t = document.createElement('table'); t.className = 'be-tabla be-compacta';
  t.innerHTML = '<tr><th>Volumen</th><th>Vértices</th><th>Desde (m)</th><th>Altura (m)</th><th>Cúpula (m)</th><th></th></tr>';
  P.volumenes.forEach((v, i) => {
    if (v.auto) return;   // los del «7 · Detalle» se gestionan allí
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${esc(v.nombre || 'Cuerpo ' + (i + 1))}${v.oculto ? ' <i>(sustituido por el cabeceo)</i>' : ''}</td><td>${v.planta.length}</td><td><input type="number" step="0.1" min="0" value="${v.z0 || 0}" title="Altura a la que empieza (0 = desde el suelo; sirve para vuelos, lamas y coronaciones)"></td><td><input type="number" step="0.5" min="0.5" value="${v.h}"></td><td><input type="number" step="0.1" min="0" value="${v.cupula?.alto || 0}" title="Altura de la cúpula redondeada encima (0 = plano)"></td><td><button class="be-mini">✕</button></td>`;
    const [inZ, inH, inC] = tr.querySelectorAll('input');
    inZ.onchange = (e) => { const z = Math.max(0, +e.target.value || 0); if (z > 0) v.z0 = z; else delete v.z0; regenerar(); };
    inH.onchange = (e) => { v.h = +e.target.value; regenerar(); };
    inC.onchange = (e) => { const c = Math.max(0, +e.target.value || 0); if (c > 0) v.cupula = { alto: c }; else delete v.cupula; regenerar(); };
    tr.querySelector('button').onclick = () => { P.volumenes.splice(i, 1); pintarVolumenes(); regenerar(); };
    t.appendChild(tr);
  });
  $('#listaVolumenes').replaceChildren(t);
}
function cambioTejado() { pintarTablaTejado(); LT.dibujar(); regenerar(); }

// ---------------------------------------------------------------------
//  Campos numéricos genéricos
// ---------------------------------------------------------------------
function campos(cont, obj, defs, alCambiar = regenerar) {
  cont.innerHTML = '';
  for (const d of defs) {
    const l = document.createElement('label');
    if (d.opciones) {
      l.innerHTML = `${d.t}<select>${d.opciones.map(([v, n]) => `<option value="${v}">${n}</option>`).join('')}</select>`;
      l.querySelector('select').value = obj[d.k];
      l.querySelector('select').onchange = (e) => { obj[d.k] = e.target.value; alCambiar(); };
    } else if (d.bool) {
      l.className = 'be-check';
      l.innerHTML = `<input type="checkbox" ${obj[d.k] ? 'checked' : ''}> ${d.t}`;
      l.querySelector('input').onchange = (e) => { obj[d.k] = e.target.checked; alCambiar(); };
    } else {
      l.innerHTML = `${d.t}<input type="number" step="${d.paso || 0.1}" ${d.min != null ? `min="${d.min}"` : ''} ${d.max != null ? `max="${d.max}"` : ''} value="${obj[d.k]}">${d.u ? `<small>${d.u}</small>` : ''}`;
      l.querySelector('input').onchange = (e) => { obj[d.k] = +e.target.value; alCambiar(); };
    }
    if (d.ayuda) l.title = d.ayuda;
    cont.appendChild(l);
  }
}

// ---------------------------------------------------------------------
//  4 · Fachadas
// ---------------------------------------------------------------------
function opcionesPared(sel) { return paredes(P.planta).map((_, i) => `<option value="${i}" ${i === sel ? 'selected' : ''}>P${i}</option>`).join(''); }
function pintarElementosFachada() {
  const c = $('#listaElementos'); c.innerHTML = '';
  const t = document.createElement('table'); t.className = 'be-tabla be-compacta';
  t.innerHTML = '<tr><th>Tipo</th><th>x (centro)</th><th>z (abajo)</th><th>Ancho</th><th>Alto</th><th>Marco</th><th></th></tr>';
  [...P.elementos.keys()].sort((a, b) => P.elementos[a].z - P.elementos[b].z || P.elementos[a].x - P.elementos[b].x).forEach((i) => {
    const e = P.elementos[i]; const tr = document.createElement('tr');
    tr.innerHTML = `<td><select data-k="tipo"><option value="hueco">Hueco</option><option value="relieve">Relieve</option></select></td>
      ${['x', 'z', 'ancho', 'alto', 'marco'].map((k) => `<td><input type="number" step="${k === 'marco' ? 0.02 : 0.1}" data-k="${k}" value="${e[k] ?? 0}"></td>`).join('')}
      <td><button class="be-mini" data-dup>⧉</button><button class="be-mini" data-del>✕</button></td>`;
    tr.querySelector('[data-k="tipo"]').value = e.tipo;
    $$('[data-k]', tr).forEach((inp) => inp.onchange = () => { e[inp.dataset.k] = inp.dataset.k === 'tipo' ? inp.value : +inp.value; regenerar(); });
    tr.querySelector('[data-dup]').onclick = () => { P.elementos.push({ ...e, x: +(e.x + e.ancho * 1.6).toFixed(2) }); pintarElementos(); regenerar(); };
    tr.querySelector('[data-del]').onclick = () => { P.elementos.splice(i, 1); pintarElementos(); regenerar(); };
    t.appendChild(tr);
  });
  c.appendChild(t);
}
function pintarPlanos() {
  const box = $('#bloquePlanos'); box.hidden = !esFachada() || !(P.planos || []).length;
  if (box.hidden) return;
  const NOMBRE = { saliente: 'Saliente', balcon: 'Balcón', cornisa: 'Cornisa', banda: 'Banda', zocalo: 'Zócalo', escalera: 'Escalera', barandilla: 'Barandilla', rehundido: 'Rehundido' };
  const t = document.createElement('table'); t.className = 'be-tabla be-compacta';
  t.innerHTML = '<tr><th>Volumen</th><th>Vértices</th><th>Nivel (mm)</th><th></th></tr>';
  P.planos.forEach((pl, i) => {
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${NOMBRE[pl.tipo] || esc(pl.tipo)}</td><td>${pl.contorno.length}</td><td><input type="number" step="0.1" value="${pl.nivel}"></td><td><button class="be-mini">✕</button></td>`;
    tr.querySelector('input').onchange = (e) => { pl.nivel = +e.target.value; regenerar(); };
    tr.querySelector('button').onclick = () => { P.planos.splice(i, 1); pintarElementos(); regenerar(); };
    t.appendChild(tr);
  });
  $('#listaPlanos').replaceChildren(t);
}
function rellenarDetalles() {
  const s = $('#detFoto'); if (!s) return; const v = s.value;
  const lista = refs.filter((r) => r.src.startsWith('data:image/') && r.rol !== 'superior');
  s.innerHTML = lista.length ? lista.map((r) => `<option value="${r.id}">${esc(r.nombre || 'foto')}</option>`).join('') : '<option value="">— sube una foto de frente —</option>';
  if (lista.some((r) => r.id === v)) s.value = v;
  else if (calib.alzado?.img && lista.some((r) => r.id === calib.alzado.img)) s.value = calib.alzado.img;
  $('#filaDetPared').hidden = esFachada();
  const pv = $('#detPared').value;
  $('#detPared').innerHTML = paredes(P.planta).map((_, i) => `<option value="${i}">P${i}</option>`).join('');
  if (pv && +pv < P.planta.length) $('#detPared').value = pv;
  else if (P.planta.length >= 3) $('#detPared').value = paredParaFachada(null);
  $('#detReemplazar').closest('label').hidden = esFachada();
}
$('#btnDetalles').onclick = async () => {
  const ref = refs.find((r) => r.id === $('#detFoto').value), est = $('#detEstado');
  if (!ref) { est.textContent = 'Sube primero una foto de frente del edificio.'; return; }
  if (!TOKEN) { est.textContent = 'Abre esta herramienta desde Pastelería 2.0 para usar Codex.'; return; }
  $('#btnDetalles').disabled = true; est.textContent = 'Codex está analizando la foto… (uno o dos minutos)';
  try {
    const r = await api('vistas', { imagenes: [await reducirImagen(ref.src, 1400)], nombre: analisis?.id?.nombre || P.nombre || '' });
    const v = r.vistas[0];
    if (!v?.fachada) { est.textContent = v ? `Codex ve una vista ${ETIQUETA_VISTA[v.vista]}, no una fachada de frente. Prueba con otra foto.` : 'Codex no pudo analizar la foto.'; return; }
    const dims = await dimensiones(ref.src);
    if (esFachada()) {
      analisis = { ...(analisis || {}), fachadaDet: v.fachada, fachadaRef: ref, fachadaImg: dims };
      montarFachada(v.fachada, ref, dims);
      est.textContent = `Hecho: silueta, ${P.elementos.length} huecos y carteles, ${(P.planos || []).length} volúmenes y textura de ${P.textura?.tipo || 'ninguna'}.`;
    } else {
      const pared = +$('#detPared').value;
      const n = detallesEnPared(v.fachada, dims, pared, $('#detReemplazar').checked);
      calib.alzado = { img: ref.id };
      todoDeNuevo();
      est.textContent = n ? `Hecho: ${n} huecos en la pared P${pared}${P.textura?.tipo !== 'ninguna' ? ' y textura de ' + P.textura.tipo : ''}.` : 'Codex no encontró huecos en esa fachada.';
    }
  } catch (e) { est.textContent = e.message; }
  finally { $('#btnDetalles').disabled = false; }
};
function pintarElementos() {
  pintarPlanos(); rellenarDetalles();
  $('#serPared').closest('label').hidden = esFachada();
  if (esFachada()) return pintarElementosFachada();
  const c = $('#listaElementos'); c.innerHTML = '';
  const porPared = [...P.elementos.keys()].sort((a, b) => P.elementos[a].pared - P.elementos[b].pared || P.elementos[a].z - P.elementos[b].z || P.elementos[a].pos - P.elementos[b].pos);
  const t = document.createElement('table'); t.className = 'be-tabla be-compacta';
  t.innerHTML = '<tr><th>Tipo</th><th>Pared</th><th>Pos</th><th>z</th><th>Ancho</th><th>Alto</th><th>Marco</th><th></th></tr>';
  for (const i of porPared) {
    const e = P.elementos[i]; const tr = document.createElement('tr');
    tr.innerHTML = `<td><select data-k="tipo"><option value="hueco">Hueco</option><option value="relieve">Relieve</option></select></td>
      <td><select data-k="pared">${opcionesPared(e.pared)}</select></td>
      ${['pos', 'z', 'ancho', 'alto', 'marco'].map((k) => `<td><input type="number" step="${k === 'pos' ? 0.01 : k === 'marco' ? 0.02 : 0.1}" min="0" data-k="${k}" value="${e[k] ?? 0}"></td>`).join('')}
      <td><button class="be-mini" data-dup>⧉</button><button class="be-mini" data-del>✕</button></td>`;
    tr.querySelector('[data-k="tipo"]').value = e.tipo;
    $$('[data-k]', tr).forEach((inp) => inp.onchange = () => { e[inp.dataset.k] = inp.dataset.k === 'tipo' ? inp.value : +inp.value; regenerar(); });
    tr.querySelector('[data-dup]').onclick = () => { P.elementos.push({ ...e, pos: Math.min(1, e.pos + 0.1) }); pintarElementos(); regenerar(); };
    tr.querySelector('[data-del]').onclick = () => { P.elementos.splice(i, 1); pintarElementos(); regenerar(); };
    t.appendChild(tr);
  }
  c.appendChild(t);
  $('#serPared').innerHTML = opcionesPared(+$('#serPared').value || 0);
}
$('#btnElemento').onclick = () => {
  const xs = P.planta.map((p) => p[0]);
  P.elementos.push(esFachada() ? { tipo: 'hueco', x: +((Math.min(...xs) + Math.max(...xs)) / 2).toFixed(2), z: 1, ancho: 1, alto: 1.5 }
    : { tipo: 'hueco', pared: 0, pos: 0.5, z: 1, ancho: 1, alto: 1.5 });
  pintarElementos(); regenerar();
};
$('#btnSerie').onclick = () => {
  const n = +$('#serN').value, pared = +$('#serPared').value;
  if (esFachada()) {   // fila de huecos repartida a lo ancho de la silueta
    const xs = P.planta.map((p) => p[0]), x0 = Math.min(...xs), x1 = Math.max(...xs);
    for (let i = 0; i < n; i++) P.elementos.push({ tipo: 'hueco', x: +(x0 + (x1 - x0) * (i + 0.5) / n).toFixed(2), z: +$('#serZ').value, ancho: +$('#serAncho').value, alto: +$('#serAlto').value });
    pintarElementos(); regenerar(); return;
  }
  for (let i = 0; i < n; i++) P.elementos.push({ tipo: 'hueco', pared, pos: +((i + 0.5) / n).toFixed(3), z: +$('#serZ').value, ancho: +$('#serAncho').value, alto: +$('#serAlto').value });
  pintarElementos(); regenerar();
};

// ---------------------------------------------------------------------
//  5 · Salientes
// ---------------------------------------------------------------------
function pintarSalientes() {
  const c = $('#listaSalientes'); c.innerHTML = '';
  P.salientes.forEach((s, i) => {
    const card = document.createElement('div'); card.className = 'be-tarjeta';
    card.innerHTML = `<div class="be-tarjeta-cab"><b>Saliente ${i + 1}</b><button class="be-mini" data-del>✕</button></div>
      <div class="be-rejilla" data-campos></div><h4>Huecos en sus caras</h4><div data-huecos></div><button class="be-mini" data-addh>+ hueco</button>`;
    campos($('[data-campos]', card), s, [
      { k: 'pared', t: 'Pared', opciones: paredes(P.planta).map((_, j) => [j, 'P' + j]) },
      { k: 'forma', t: 'Forma', opciones: [['triangulo', 'Triangular'], ['trapecio', 'Trapecio'], ['rectangulo', 'Rectangular']] },
      { k: 'desde', t: 'Desde (0–1)', paso: 0.01, min: 0, max: 1 },
      { k: 'hasta', t: 'Hasta (0–1)', paso: 0.01, min: 0, max: 1 },
      { k: 'angulo', t: 'Ángulo con la fachada', u: '°', paso: 1, min: 5, max: 85 },
      { k: 'fondo', t: 'Fondo (rect./trap.)', u: 'm' },
      { k: 'alto', t: 'Altura', u: 'm' },
      { k: 'zocalo', t: 'Zócalo para desmoldar', u: 'mm' },
      { k: 'antepecho', t: 'Terraza con antepecho', bool: true },
    ], () => { s.pared = +s.pared; regenerar(); });
    const hc = $('[data-huecos]', card);
    (s.huecos ||= []).forEach((h, j) => {
      const fila = document.createElement('div'); fila.className = 'be-rejilla be-hueco';
      campos(fila, h, [
        { k: 'cara', t: 'Cara', opciones: [['izquierda', 'Izquierda'], ['frente', 'Frente'], ['derecha', 'Derecha']] },
        { k: 'pos', t: 'Pos', paso: 0.05 }, { k: 'z', t: 'z', u: 'm' }, { k: 'ancho', t: 'Ancho', u: 'm' }, { k: 'alto', t: 'Alto', u: 'm' },
      ]);
      const x = document.createElement('button'); x.className = 'be-mini'; x.textContent = '✕';
      x.onclick = () => { s.huecos.splice(j, 1); pintarSalientes(); regenerar(); }; fila.appendChild(x); hc.appendChild(fila);
    });
    $('[data-addh]', card).onclick = () => { s.huecos.push({ cara: 'derecha', pos: 0.5, z: 0, ancho: 0.9, alto: 2.2 }); pintarSalientes(); regenerar(); };
    $('[data-del]', card).onclick = () => { P.salientes.splice(i, 1); pintarSalientes(); regenerar(); };
    c.appendChild(card);
  });
}
$('#btnSaliente').onclick = () => {
  P.salientes.push({ pared: 0, desde: 0.3, hasta: 0.5, forma: 'triangulo', angulo: 30, fondo: 1.5, alto: 3, antepecho: true, zocalo: 1.8, huecos: [] });
  pintarSalientes(); regenerar();
};

// ---------------------------------------------------------------------
//  6 · Molde
// ---------------------------------------------------------------------
const objetivo = { largo: 0 };
function pintarTextura() {
  P.textura ||= { ...TEXTURA_POR_DEFECTO };
  campos($('#camposTextura'), P.textura, [
    { k: 'tipo', t: 'Material', opciones: [['ninguna', 'Liso (sin textura)'], ['piedra', 'Piedra (hiladas irregulares)'], ['ladrillo', 'Ladrillo (aparejo)']] },
    { k: 'paso', t: 'Altura de hilada', u: 'mm', paso: 0.1, min: 0.6 },
    { k: 'profundidad', t: 'Profundidad de junta', u: 'mm', paso: 0.05, min: 0.1, max: 0.6 },
    { k: 'semilla', t: 'Variación', paso: 1 },
  ]);
}
function pintarMolde() {
  pintarTextura();
  const tipo = { modo: P.modo || 'edificio' };
  campos($('#camposTipo'), tipo, [{ k: 'modo', t: 'Tipo de bombón', opciones: [['edificio', 'Edificio en 3D (desde la planta)'], ['fachada', 'Fachada en relieve (silueta)']] }],
    () => cambiarModo(tipo.modo));
  $('#ayudaTipo').textContent = esFachada()
    ? 'La silueta de la fachada es el contorno del bombón y la fachada, con sus huecos y relieves, su cara superior. Es lo que se usa cuando solo se ve la fachada.'
    : 'El bombón es el edificio en volumen: contorno en planta, alturas a lo largo del eje X, fachadas, salientes y base.';
  if (esFachada()) {
    P.fachada ||= { ...FACHADA_POR_DEFECTO };
    const ys = P.planta.map((p) => p[1]), xs = P.planta.map((p) => p[0]);
    const mayor = xs.length ? Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)) || 1 : 1;
    campos($('#camposMolde'), P.fachada, [
      { k: 'grosor', t: 'Grosor del bombón', u: 'mm', paso: 0.5, min: 2 },
      { k: 'bisel', t: 'Bisel del canto', u: 'mm', paso: 0.1, min: 0 },
    ]);
    const extra = document.createElement('div');
    campos(extra, P, [
      { k: 'escala', t: 'Escala', u: 'mm por metro', paso: 0.05, min: 0.1 },
      { k: 'rebajeHuecos', t: 'Profundidad de huecos', u: 'mm', paso: 0.1 },
      { k: 'relieveElementos', t: 'Altura de relieves', u: 'mm', paso: 0.1 },
    ], () => { pintarMolde(); regenerar(); });
    const l = document.createElement('label');
    l.innerHTML = `Lado mayor del bombón<input type="number" step="1" value="${+(mayor * P.escala).toFixed(1)}"><small>mm (ajusta la escala)</small>`;
    l.querySelector('input').onchange = (e) => { P.escala = +(+e.target.value / mayor).toFixed(3); pintarMolde(); regenerar(); };
    $('#camposMolde').prepend(l); $('#camposMolde').append(...extra.childNodes);
    return;
  }
  const [x0, x1] = rangoX(); objetivo.largo = +((x1 - x0) * P.escala).toFixed(1);
  campos($('#camposMolde'), P, [
    { k: 'escala', t: 'Escala', u: 'mm por metro', paso: 0.05, min: 0.1 },
    { k: 'rebajeHuecos', t: 'Profundidad de huecos', u: 'mm', paso: 0.1 },
    { k: 'relieveElementos', t: 'Altura de relieves', u: 'mm', paso: 0.1 },
  ], () => { pintarMolde(); regenerar(); });
  const l = document.createElement('label');
  l.innerHTML = `Largo del edificio en el bombón<input type="number" step="1" value="${objetivo.largo}"><small>mm (ajusta la escala)</small>`;
  l.querySelector('input').onchange = (e) => { const [a, b] = rangoX(); P.escala = +(+e.target.value / (b - a)).toFixed(3); pintarMolde(); regenerar(); };
  $('#camposMolde').prepend(l);
  campos($('#camposMuro'), P.muro, [
    { k: 'grosorPretil', t: 'Grosor del pretil', u: 'm', paso: 0.05 },
    { k: 'alturaPretil', t: 'Altura del pretil', u: 'm', paso: 0.05 },
    { k: 'hundidoCubierta', t: 'Cubierta rehundida', u: 'm', paso: 0.05 },
  ]);
  campos($('#camposBase'), P.base, [
    { k: 'tipo', t: 'Tipo', opciones: [['roca', 'Roca volcánica'], ['losa', 'Losa'], ['ninguna', 'Sin base']] },
    { k: 'alto', t: 'Altura', u: 'mm', paso: 0.5 },
    { k: 'margen', t: 'Margen alrededor', u: 'm', paso: 0.1 },
    { k: 'semilla', t: 'Semilla de la roca', paso: 1 },
    { k: 'bultos', t: 'Nº de bloques', paso: 1, min: 2, max: 20 },
    { k: 'rugosidad', t: 'Rugosidad', paso: 0.05, min: 0, max: 0.5 },
  ]);
}

// Comprobaciones pensadas para moldes de silicona de bombón
function pintarAvisos() {
  const av = [], S = P.escala;
  const mm = (m) => m * S;
  if (P.planta.length < 3) av.push(['error', 'La planta necesita al menos 3 vértices.']);
  const fino = P.elementos.filter((e) => mm(Math.min(e.ancho, e.alto)) < 1.2);
  if (fino.length) av.push(['aviso', `${fino.length} hueco(s)/relieve(s) miden menos de 1,2 mm: el chocolate no los marcará bien.`]);
  if (mm(P.muro.grosorPretil) < 0.8) av.push(['aviso', `El pretil mide ${mm(P.muro.grosorPretil).toFixed(1)} mm: por debajo de 0,8 mm se rompe al desmoldar.`]);
  if (P.rebajeHuecos > 1.5) av.push(['aviso', 'Huecos de más de 1,5 mm de fondo retienen chocolate en la silicona.']);
  if (P.textura && P.textura.tipo !== 'ninguna') {
    if (P.textura.profundidad < 0.2) av.push(['aviso', 'Juntas de menos de 0,2 mm apenas se notarán en el chocolate.']);
    if (P.textura.paso < 1) av.push(['aviso', 'Hiladas de menos de 1 mm: la textura se verá como un rayado fino.']);
  }
  if (esFachada() && (P.fachada?.grosor ?? 7) > 12) av.push(['aviso', 'Más de 12 mm de grosor da un bombón muy macizo para una fachada.']);
  if (!esFachada()) P.salientes.forEach((s, i) => {
    if (!(s.zocalo > 0)) av.push(['aviso', `Saliente ${i + 1} sin zócalo: añade 1,5–2 mm para poder desmoldar.`]);
    if (s.forma === 'triangulo' && s.angulo < 20) av.push(['aviso', `Saliente ${i + 1}: ángulo muy cerrado (${s.angulo}°), la punta quedará frágil.`]);
  });
  if (modeloActual) {
    const r = resumen(modeloActual);
    const mayor = Math.max(...r.tam);
    if (mayor > 60) av.push(['aviso', `El bombón mide ${mayor.toFixed(0)} mm: grande para una cavidad estándar (30–45 mm). Baja la escala.`]);
    if (r.gramos > 25) av.push(['aviso', `≈ ${r.gramos.toFixed(0)} g macizo: piénsalo como pieza hueca o reduce la escala.`]);
    if (mayor + 2 * 5 > 260) av.push(['error', 'La caja del molde superaría el límite de la impresora (260 mm).']);
    if (r.genus !== 0) av.push(['aviso', 'El sólido tiene agujeros pasantes: revisa salientes y huecos.']);
  }
  if (!av.length) av.push(['ok', 'Todo listo para MoldBoxer.']);
  $('#avisos').innerHTML = av.map(([t, m]) => `<li class="be-${t}">${m}</li>`).join('');
}

// ---------------------------------------------------------------------
//  Análisis automático (POST /api/edificio en el servidor de Pastelería)
// ---------------------------------------------------------------------
const TOKEN = (document.querySelector('meta[name="bobmoulds-token"]') || {}).content || '';
async function api(accion, datos = {}) {
  const r = await fetch('/api/edificio', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Bobmoulds-Token': TOKEN }, body: JSON.stringify({ accion, ...datos }) });
  let j = {}; try { j = await r.json(); } catch { /* sin cuerpo */ }
  if (!r.ok) throw new Error(j.error || `Error ${r.status}`);
  return j;
}
function esc(t) { return String(t ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); }
const PASOS_AUTO = [
  ['identificar', 'Identificar el edificio (Codex + búsqueda web)'],
  ['contrastar', 'Contrastar datos con fuentes (BrainSpark)'],
  ['mapa', 'Contorno de OpenStreetMap y vista aérea de Esri'],
  ['medios', 'Fotos y vídeos libres (Wikimedia Commons)'],
  ['videos', 'Vídeos de dron (YouTube)'],
  ['vistas', 'Clasificar las vistas: superior, fachadas, laterales (Codex)'],
  ['montar', 'Montar el bombón'],
];
function dimensiones(src) {
  return new Promise((ok) => { const im = new Image(); im.onload = () => ok({ w: im.naturalWidth, h: im.naturalHeight }); im.onerror = () => ok(null); im.src = src; });
}
// ---------- Lo que pide el propio navegador (conecta bien aunque el Python del servidor no) ----------
const R_TIERRA = 6378137, RAD = Math.PI / 180;
const aMetros = (lat, lon, lat0, lon0) => [+((lon - lon0) * RAD * R_TIERRA * Math.cos(lat0 * RAD)).toFixed(2), +((lat - lat0) * RAD * R_TIERRA).toFixed(2)];
const ccwPol = (p) => (areaPoligono(p) >= 0 ? p : [...p].reverse());
function dentro(pol, x, y) {
  let d = false;
  for (let i = 0, j = pol.length - 1; i < pol.length; j = i++) {
    const [xi, yi] = pol[i], [xj, yj] = pol[j];
    if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / ((yj - yi) || 1e-12) + xi) d = !d;
  }
  return d;
}
const metrosEtiqueta = (v) => { const m = String(v ?? '').match(/^\s*(\d+(?:[.,]\d+)?)\s*(m|metros?)?\s*$/); return m ? +m[1].replace(',', '.') : null; };
async function conTiempo(url, ms = 20000) {
  const c = new AbortController(), t = setTimeout(() => c.abort(), ms);
  try { const r = await fetch(url, { signal: c.signal }); if (!r.ok) throw new Error(`${new URL(url).hostname} respondió con error ${r.status}`); return r; }
  catch (e) { throw new Error(e.name === 'AbortError' ? `${new URL(url).hostname} no respondió a tiempo` : e.message); }
  finally { clearTimeout(t); }
}
/** Edificios de OpenStreetMap alrededor de las coordenadas (API principal: rápida; Overpass se cuelga a menudo). */
async function contornosNavegador(lat, lon, radio = 90) {
  const dlat = radio / 111320, dlon = radio / (111320 * Math.max(0.2, Math.cos(lat * RAD)));
  const url = `https://api.openstreetmap.org/api/0.6/map.json?bbox=${(lon - dlon).toFixed(6)},${(lat - dlat).toFixed(6)},${(lon + dlon).toFixed(6)},${(lat + dlat).toFixed(6)}`;
  const d = await (await conTiempo(url)).json();
  const nodos = new Map(), vias = new Map();
  for (const e of d.elements || []) { if (e.type === 'node') nodos.set(e.id, e); else if (e.type === 'way') vias.set(e.id, e); }
  const geom = (v) => (v.nodes || []).filter((n) => nodos.has(n)).map((n) => [nodos.get(n).lat, nodos.get(n).lon]);
  const anillos = [];
  for (const v of vias.values()) if (v.tags?.building || v.tags?.['building:part']) anillos.push({ id: 'way/' + v.id, tags: v.tags, g: geom(v) });
  for (const r of d.elements || []) {
    if (r.type !== 'relation' || !(r.tags?.building || r.tags?.['building:part'])) continue;
    const tramos = (r.members || []).filter((m) => m.type === 'way' && m.role === 'outer' && vias.has(m.ref)).map((m) => geom(vias.get(m.ref)));
    let anillo = tramos.shift() || [];
    const igual = (a, b) => a && b && Math.abs(a[0] - b[0]) < 1e-7 && Math.abs(a[1] - b[1]) < 1e-7;
    while (tramos.length) {
      const fin = anillo[anillo.length - 1], i = tramos.findIndex((t) => igual(t[0], fin) || igual(t[t.length - 1], fin));
      if (i < 0) break;
      const t = tramos.splice(i, 1)[0]; anillo = anillo.concat((igual(t[0], fin) ? t : [...t].reverse()).slice(1));
    }
    anillos.push({ id: 'relation/' + r.id, tags: r.tags, g: anillo });
  }
  const cands = [];
  for (const { id, tags, g } of anillos) {
    const pts = g.map(([la, lo]) => aMetros(la, lo, lat, lon));
    if (pts.length > 1 && pts[0][0] === pts[pts.length - 1][0] && pts[0][1] === pts[pts.length - 1][1]) pts.pop();
    if (pts.length < 3 || Math.abs(areaPoligono(pts)) < 4) continue;
    const cx = pts.reduce((s, p) => s + p[0], 0) / pts.length, cy = pts.reduce((s, p) => s + p[1], 0) / pts.length;
    const niveles = metrosEtiqueta(tags['building:levels']);
    cands.push({ osm: id, nombre: tags.name || '', planta: pts, area_m2: +Math.abs(areaPoligono(pts)).toFixed(1), contiene_punto: dentro(pts, 0, 0),
      distancia_m: +Math.hypot(cx, cy).toFixed(1), altura_m: metrosEtiqueta(tags.height), plantas: niveles ? Math.round(niveles) : null, tejado: tags['roof:shape'] || '',
      parte: !tags.building && !!tags['building:part'] });
  }
  cands.sort((a, b) => (b.contiene_punto - a.contiene_punto) || a.distancia_m - b.distancia_m);
  return cands;
}
/** Si el edificio está dibujado en varias piezas contiguas (salas, cuerpos), propone también su unión como «conjunto». */
function conjunto(cands, base = 0) {
  if (cands.length < 2 || !wasm) return null;
  const { CrossSection: CS } = wasm, basura = [], k = (x) => (basura.push(x), x);
  try {
    const css = cands.map((c) => k(k(new CS([ccwPol(c.planta)])).offset(1.5, 'Miter')));   // piezas a menos de 3 m
    const grupo = new Set([base]), cola = [base];
    while (cola.length) {
      const i = cola.shift();
      css.forEach((c, j) => { if (!grupo.has(j) && cands[j].distancia_m < 250 && k(c.intersect(css[i])).area() > 0.5) { grupo.add(j); cola.push(j); } });
    }
    if (grupo.size < 2) return null;
    const miembros = [...grupo].map((i) => cands[i]);
    let u = css[base]; for (const i of [...grupo].filter((g) => g !== base)) u = k(u.add(css[i]));
    const polis = k(u.offset(-1.5, 'Miter')).toPolygons();
    const mayor = polis.reduce((a, b) => (Math.abs(areaPoligono(b)) > Math.abs(areaPoligono(a)) ? b : a));
    const planta = ccwPol(mayor.map(([x, y]) => [+x.toFixed(2), +y.toFixed(2)]));
    const nombres = [...new Set(miembros.map((c) => c.nombre).filter(Boolean))];
    const alturas = miembros.map((c) => c.altura_m).filter(Boolean), plantas = miembros.map((c) => c.plantas).filter(Boolean);
    return { osm: 'conjunto', nombre: `Conjunto de ${grupo.size} piezas${nombres.length ? ' (' + nombres.join(', ') + ')' : ''}`, planta,
      area_m2: +Math.abs(areaPoligono(planta)).toFixed(1), contiene_punto: cands[base].contiene_punto, distancia_m: cands[base].distancia_m, partes: grupo.size,
      miembros, altura_m: alturas.length ? Math.max(...alturas) : null, plantas: plantas.length ? Math.max(...plantas) : null, tejado: '' };
  } catch (e) { console.warn('conjunto', e); return null; }
  finally { for (const x of basura) { try { x.delete(); } catch { /* ya liberado */ } } }
}
/** Une las teselas de Esri en una sola imagen calibrada. */
async function aereaDesdeTeselas(a) {
  const c = document.createElement('canvas'); c.width = a.ancho_px; c.height = a.alto_px;
  const ctx = c.getContext('2d'); ctx.fillStyle = '#222'; ctx.fillRect(0, 0, c.width, c.height);
  await Promise.all(a.teselas.map((t) => new Promise((ok) => {
    const im = new Image(); im.onload = () => { ctx.drawImage(im, t.x * 256 - a.origen_px[0], t.y * 256 - a.origen_px[1]); ok(); }; im.onerror = ok; im.src = t.imagen;
  })));
  return c.toDataURL('image/jpeg', 0.88);
}
const blobADataURL = (b) => new Promise((ok) => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(b); });
/** Fotogramas de un vídeo libre (Commons) con el reproductor del navegador: sin ffmpeg. */
function fotogramasVideo(url, n = 6) {
  return new Promise((ok) => {
    const v = document.createElement('video'), fotos = [];
    v.crossOrigin = 'anonymous'; v.muted = true; v.preload = 'auto'; v.src = url;
    const fin = setTimeout(() => ok(fotos), 60000);
    v.onerror = () => { clearTimeout(fin); ok(fotos); };
    v.onloadedmetadata = async () => {
      const d = v.duration || 0; if (!d) { clearTimeout(fin); return ok(fotos); }
      const c = document.createElement('canvas'), esc = Math.min(1, 1280 / (v.videoWidth || 1280));
      c.width = (v.videoWidth || 1280) * esc; c.height = (v.videoHeight || 720) * esc;
      for (let i = 1; i <= n; i++) {
        const t = d * i / (n + 1);
        await new Promise((r) => { v.onseeked = r; v.currentTime = t; setTimeout(r, 8000); });
        try { c.getContext('2d').drawImage(v, 0, 0, c.width, c.height); fotos.push({ segundo: +t.toFixed(1), imagen: c.toDataURL('image/jpeg', 0.85) }); } catch { break; }
      }
      clearTimeout(fin); ok(fotos);
    };
  });
}
/** Fotos y vídeos con licencia libre de Wikimedia Commons, desde el navegador. Prueba varias consultas, de la más concreta a la más corta. */
async function mediosNavegador(id, texto) {
  const corto = (id.nombre || '').split(/\s+y\s+|,|\(/)[0].trim();
  const consultas = [...new Set([texto, id.nombre, corto && id.municipio ? corto + ' ' + id.municipio : '', corto].filter((q) => q && q.length > 3))];
  for (const q of consultas) {
    const url = 'https://commons.wikimedia.org/w/api.php?' + new URLSearchParams({ action: 'query', format: 'json', origin: '*', generator: 'search',
      gsrnamespace: '6', gsrlimit: '15', gsrsearch: q, prop: 'imageinfo', iiprop: 'url|mime|extmetadata|size', iiurlwidth: '1280' });
    const j = await (await conTiempo(url)).json();
    const paginas = Object.values(j.query?.pages || {}).sort((a, b) => (a.index ?? 99) - (b.index ?? 99));
    if (!paginas.length) continue;
    const fotos = [], videos = [];
    for (const pg of paginas) {
      const info = pg.imageinfo?.[0] || {}, meta = info.extmetadata || {};
      const ficha = { titulo: (pg.title || '').replace(/^File:/, ''), autor: (meta.Artist?.value || '').replace(/<[^>]+>/g, '').trim().slice(0, 120),
        licencia: (meta.LicenseShortName?.value || '').slice(0, 60), pagina: info.descriptionurl || '' };
      const u = info.thumburl || info.url || '';
      if (/^image\/(jpeg|png)$/.test(info.mime) && fotos.length < 6 && u.startsWith('https://upload.wikimedia.org/')) {
        try { fotos.push({ ...ficha, imagen: await blobADataURL(await (await conTiempo(u)).blob()) }); } catch { /* se salta */ }
      } else if ((info.mime || '').startsWith('video/') && videos.length < 2 && (info.url || '').startsWith('https://upload.wikimedia.org/')) {
        videos.push({ ...ficha, url: info.url, fotogramas: await fotogramasVideo(info.url) });
      }
    }
    if (fotos.length || videos.length) return { fotos, videos, consulta: q };
  }
  return { fotos: [], videos: [], consulta: consultas[0] || '' };
}
/** Qué contorno usar. Base: la pieza en el punto que Codex marca en la vista aérea (si lo hay), si no la que lleva el
 *  nombre del edificio cerca, si no la de las coordenadas o la más cercana. El conjunto (piezas pegadas a la base) solo
 *  se elige si alguna de sus piezas lleva el nombre del edificio: así una manzana de casas adosadas no se une entera. */
const normaliza = (t) => (t || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim();
function prepararCandidatos(cands, nombre, punto) {
  if (!cands?.length) return { lista: [], elegido: null, base: null };
  const n = normaliza(nombre);
  const coincide = (c) => { const m = normaliza(c.nombre); return m.length > 3 && (n.includes(m) || m.includes(n)); };
  const centro = (c) => [c.planta.reduce((s, p) => s + p[0], 0) / c.planta.length, c.planta.reduce((s, p) => s + p[1], 0) / c.planta.length];
  const mayor = (lista) => lista.reduce((a, b) => (b.area_m2 > a.area_m2 ? b : a));
  let baseC = null;
  if (punto) {
    // de todas las piezas que tienen el punto dentro: la del nombre; si no, el edificio (no una parte) más grande
    const con = cands.filter((c) => dentro(c.planta, punto[0], punto[1]));
    if (con.length) baseC = con.filter(coincide).length ? mayor(con.filter(coincide)) : con.filter((c) => !c.parte).length ? mayor(con.filter((c) => !c.parte)) : mayor(con);
    else {
      const d = cands.map((c) => Math.hypot(centro(c)[0] - punto[0], centro(c)[1] - punto[1]));
      const i = d.indexOf(Math.min(...d)); if (d[i] < 40) baseC = cands[i];
    }
  }
  if (!baseC) { const nom = cands.filter((c) => coincide(c) && c.distancia_m < 80); if (nom.length) baseC = mayor(nom); }
  if (!baseC) { const con = cands.filter((c) => c.contiene_punto); if (con.length) baseC = con.filter((c) => !c.parte).length ? mayor(con.filter((c) => !c.parte)) : mayor(con); }
  if (!baseC) baseC = cands.find((c) => !c.parte) || cands[0];
  // conjunto de edificios pegados (sin partes); se elige solo si DOS o más piezas llevan el nombre buscado
  const edificios = cands.filter((c) => !c.parte);
  const conj = !baseC.parte && edificios.includes(baseC) ? conjunto(edificios, edificios.indexOf(baseC)) : null;
  const elegido = conj && conj.partes <= 8 && conj.miembros.filter(coincide).length >= 2 ? conj : baseC;
  // volúmenes: partes del edificio que quedan dentro del contorno elegido (cuerpos, torres, linternas), con su anidamiento
  const dentroDe = (c, contenedor) => { const [x, y] = centro(c); return dentro(contenedor.planta, x, y); };
  const partes = cands.filter((c) => c !== elegido && c.parte && c.area_m2 < 0.95 * elegido.area_m2 && dentroDe(c, elegido));
  const volumenes = partes.map((c) => ({ planta: c.planta.map((p) => [...p]), altura_m: c.altura_m, plantas: c.plantas, nombre: c.nombre,
    nivel: 1 + partes.filter((o) => o !== c && o.area_m2 > c.area_m2 && dentroDe(c, o)).length }));
  const conVol = volumenes.length ? { ...elegido, volumenes } : elegido;
  const lista = (conj ? [conj, ...cands] : cands).map((c) => (c === elegido ? conVol : c)).slice(0, 10);
  return { lista, elegido: conVol, base: baseC };
}
const ETIQUETA_VISTA = { superior: 'vista superior', frontal: 'fachada frontal', lateral: 'lateral', oblicua: 'oblicua', interior: 'interior', otra: 'otra vista' };
/** Pared del edificio 3D que corresponde a una fachada fotografiada: la de largo más parecido (o la más larga). */
function paredParaFachada(det) {
  const muros = paredes(P.planta).map(([a, b], i) => ({ i, L: Math.hypot(b[0] - a[0], b[1] - a[1]) }));
  if (det?.ancho_m) return muros.reduce((m, w) => (Math.abs(w.L - det.ancho_m) < Math.abs(m.L - det.ancho_m) ? w : m), muros[0]).i;
  return muros.reduce((m, w) => (w.L > m.L ? w : m), muros[0]).i;
}
/** Detalles de una foto frontal sobre una pared del edificio 3D: huecos reales con marcos y material del muro. */
function detallesEnPared(det, dims, pared, reemplazar = true, conPerfil = true) {
  const [a, b] = paredes(P.planta)[pared]; const L = Math.hypot(b[0] - a[0], b[1] - a[1]);
  const ccw = areaPoligono(P.planta) >= 0;
  const [izq, dcha] = ccw ? [a, b] : [b, a];   // vista desde fuera: en planta antihoraria la pared va de izquierda a derecha
  const nuevos = huecosEnPared(det, dims.w, dims.h, pared, L).map((e) => (ccw ? e : { ...e, pos: +(1 - e.pos).toFixed(3) }))
    .filter((e) => Math.min(e.ancho, e.alto) * P.escala >= 0.9)    // lo que mide menos de 0,9 mm no se marca en chocolate
    .filter((e) => e.ancho <= 0.35 * L && e.alto <= 0.6 * Math.max(...P.tejado.map((t) => t.h)));   // un «hueco» enorme es un acristalamiento o una sombra
  // las alturas del edificio a lo largo de esa fachada salen de su silueta (tramos altos, curvas del remate)
  if (conPerfil && !(P.volumenes || []).length) {   // con volúmenes de OSM, la forma ya la dan ellos
    const perfil = perfilDesdeSilueta(det, dims.w, dims.h, izq, dcha);
    if (perfil) P.tejado = perfil;
  }
  if (!nuevos.length) return 0;
  if (reemplazar) P.elementos = P.elementos.filter((e) => e.pared !== pared);
  P.elementos.push(...nuevos);
  if (MATERIAL_TEXTURA[det.material]) P.textura = { ...TEXTURA_POR_DEFECTO, ...MATERIAL_TEXTURA[det.material] };
  return nuevos.length;
}
/** Bombón de fachada: la silueta detectada en la foto es el contorno y la fachada es la cara superior. */
function montarFachada(det, ref, dims) {
  if (!det || !ref || !dims) return false;
  const id = analisis?.id || {}, c = analisis?.candidato || {};
  const alto = det.alto_m || c.altura_m || (c.plantas ? c.plantas * 3.1 + 0.4 : null) || id.altura_m || (id.plantas ? id.plantas * 3.1 + 0.4 : null);
  const f = fachadaDesdeFoto(det, dims.w, dims.h, { ancho_m: det.ancho_m, alto_m: alto });
  if ((P.modo || 'edificio') !== 'fachada') alternos[P.modo || 'edificio'] = clonar(P);
  P = { ...clonar(P), modo: 'fachada', nombre: id.nombre || P.nombre, planta: f.planta, elementos: f.elementos, salientes: [],
    planos: f.planos, textura: f.textura || { ...TEXTURA_POR_DEFECTO },
    fachada: { ...FACHADA_POR_DEFECTO }, escala: +(40 / Math.max(f.ancho, f.alto)).toFixed(3) };
  ref.rol = 'alzado';
  calib.fachada = { img: ref.id, ...f.calib };
  plantaEncuadrada = false; primeraVez = true; todoDeNuevo();
  return true;
}
let analisis = null;
function pasoAuto(id, estado, nota = '') {
  const li = $(`#autoPasos [data-p="${id}"]`); if (!li) return;
  li.className = estado; li.querySelector('small').textContent = nota;
}
function alturaEstimada(a) {
  const c = a.candidato || {}, id = a.id || {};
  if (c.altura_m) return { h: c.altura_m, de: 'altura de OpenStreetMap' };
  if (id.altura_m) return { h: id.altura_m, de: 'altura según las fuentes de Codex' };
  if (c.plantas) return { h: c.plantas * 3.1 + 0.4, de: `${c.plantas} plantas (OpenStreetMap)` };
  if (id.plantas) return { h: id.plantas * 3.1 + 0.4, de: `${id.plantas} plantas (Codex)` };
  return { h: 6.5, de: 'valor por defecto (2 plantas): ajústalo en «3 · Alturas»' };
}
function huecosAutomaticos(H) {
  const pisos = Math.max(1, Math.round((H - 0.5) / 3.1)), el = [];
  const muros = paredes(P.planta).map(([a, b], i) => ({ i, L: Math.hypot(b[0] - a[0], b[1] - a[1]) }));
  const larga = muros.reduce((m, w) => (w.L > m.L ? w : m), muros[0]);
  for (const { i, L } of muros) {
    if (L < 2.5) continue;
    const k = Math.max(1, Math.floor(L / 3.6));
    for (let f = 0; f < pisos; f++) for (let j = 0; j < k; j++) {
      const pos = +((j + 0.5) / k).toFixed(3);
      const puerta = f === 0 && i === larga.i && j === Math.floor(k / 2);
      el.push(puerta ? { tipo: 'hueco', pared: i, pos, z: 0, ancho: 1.0, alto: 2.2 }
        : { tipo: 'hueco', pared: i, pos, z: +(f * 3.1 + (f ? 0.8 : 0.9)).toFixed(2), ancho: 1.0, alto: 1.4 });
    }
  }
  return el;
}
function montarDesdeAnalisis() {
  const a = analisis; if (!a?.candidato) return false;
  if (esFachada()) { alternos.fachada = clonar(P); P = { ...clonar(PRESET_PUNTAGRANDE), modo: 'edificio' }; }
  P.planta = a.candidato.planta.map((p) => [...p]);
  P.salientes = []; P.nombre = a.id?.nombre || P.nombre;
  let { h } = alturaEstimada(a);
  // volúmenes interiores (partes de OSM): la altura total es la del más alto; el cuerpo principal queda por debajo
  const vols = a.candidato.volumenes || [];
  if (vols.length) {
    const hMax = h, nMax = Math.max(...vols.map((v) => v.nivel));
    const alturaParte = (v) => v.altura_m || (v.plantas ? v.plantas * 3.1 + 0.4 : null);
    h = a.candidato.altura_m || +(hMax * 0.6).toFixed(2);
    P.volumenes = vols.map((v) => ({ nombre: v.nombre || '', planta: v.planta.map((p) => [...p]),
      h: +(alturaParte(v) && alturaParte(v) > h ? alturaParte(v) : h + (hMax - h) * v.nivel / nMax).toFixed(2) }));
    P.volumenes.sort((x, y) => x.h - y.h);
    for (const v of P.volumenes) v.h = Math.max(v.h, h + 0.5);
  } else P.volumenes = [];
  // los volúmenes giran con la planta: se colocan antes de alinear
  // eje largo en horizontal (la foto aérea y los volúmenes giran con la planta)
  const muros = paredes(P.planta).map(([p, q], i) => ({ i, L: Math.hypot(q[0] - p[0], q[1] - p[1]) }));
  alinearPared(muros.reduce((m, w) => (w.L > m.L ? w : m), muros[0]).i);
  const xs = P.planta.map((p) => p[0]), x0 = Math.min(...xs), x1 = Math.max(...xs);
  P.tejado = [{ x: +(x0 - 1).toFixed(2), h: +h.toFixed(2), curva: 'recta' }, { x: +(x1 + 1).toFixed(2), h: +h.toFixed(2), curva: 'recta' }];
  const mayor = Math.max(x1 - x0, ...P.planta.map((p) => p[1]), h, ...(P.volumenes || []).map((v) => v.h)) || 10;
  P.escala = +Math.min(6, Math.max(0.2, 45 / mayor)).toFixed(3);   // ≈ 45 mm el lado mayor
  // medidas mínimas moldeables (en mm) pasadas a metros según la escala: en edificios grandes el pretil engorda
  P.muro = { grosorPretil: +Math.max(0.5, 1.0 / P.escala).toFixed(2), alturaPretil: +Math.max(0.4, 0.7 / P.escala).toFixed(2), hundidoCubierta: +Math.max(0.2, 0.4 / P.escala).toFixed(2) };
  // ventanas de cuadrícula solo si a esta escala miden al menos 1 mm; si no, la fachada queda lisa (con textura)
  P.elementos = P.escala >= 1 ? huecosAutomaticos(h) : [];
  if (!P.base || P.base.tipo === 'ninguna') P.base = clonar(PRESET_PUNTAGRANDE.base);
  todoDeNuevo(); pintarResultado();
  return true;
}
function elegirCandidato(i) {
  analisis.candidato = analisis.mapa.edificios[i];
  if (calib.superior?.img === analisis.aereaId) calib.superior = { ...analisis.calibAerea };   // vuelve a la foto sin girar
  montarDesdeAnalisis();
}
function pintarResultado() {
  const a = analisis, box = $('#autoResultado'); if (!a) { box.innerHTML = ''; return; }
  const id = a.id || {}, m = a.mapa;
  const fuentes = (id.fuentes || []).map((f) => `<li><a href="${esc(f.url)}" target="_blank" rel="noopener">${esc(f.titulo)}</a></li>`).join('');
  const bs = a.contraste;
  const cands = (m?.edificios || []).map((c, i) => `<label><input type="radio" name="cand" value="${i}" ${a.candidato === c ? 'checked' : ''}>
      ${esc(c.nombre || 'Edificio ' + (i + 1))} · ${c.area_m2} m²${c.contiene_punto ? ' · en las coordenadas' : ` · a ${c.distancia_m} m`}${c.altura_m ? ' · ' + c.altura_m + ' m' : c.plantas ? ' · ' + c.plantas + ' plantas' : ''}</label>`).join('');
  const alt = a.candidato ? alturaEstimada(a) : null;
  const vids = (a.videos?.videos || []).map((v) => `<li><a href="${esc(v.url)}" target="_blank" rel="noopener">${esc(v.titulo)}</a> <small>${esc(v.canal)} · ${esc(v.licencia)}</small>${v.libre ? ` <span class="be-libre">· ${v.fotogramas.length} fotogramas añadidos</span>` : ''}</li>`).join('');
  box.innerHTML = `<div class="be-res">
    ${id.nombre ? `<div><b>${esc(id.nombre)}</b><br>${esc([id.direccion, id.municipio, id.pais].filter(Boolean).join(', '))}<br>
      <small>${id.lat}, ${id.lon} · confianza ${Math.round((id.confianza || 0) * 100)} %</small>
      · <a href="https://www.google.com/maps/@${id.lat},${id.lon},60m/data=!3m1!1e3" target="_blank" rel="noopener">Google Maps</a>
      · <a href="https://www.openstreetmap.org/?mlat=${id.lat}&mlon=${id.lon}#map=19/${id.lat}/${id.lon}" target="_blank" rel="noopener">OpenStreetMap</a></div>` : ''}
    ${id.dudas ? `<div><small>Dudas de Codex: ${esc(id.dudas)}</small></div>` : ''}
    ${fuentes ? `<div>Fuentes de Codex<ul>${fuentes}</ul></div>` : ''}
    ${bs?.respuesta ? `<details><summary>Contraste de BrainSpark</summary><p>${esc(bs.respuesta)}</p><ul>${(bs.fuentes || []).map((f) => `<li><a href="${esc(f.url)}" target="_blank" rel="noopener">${esc(f.titulo || f.url)}</a></li>`).join('')}</ul></details>` : ''}
    ${cands ? `<div class="be-cands"><b>Contorno de OpenStreetMap</b>${cands}</div>` : ''}
    ${a.punto ? `<div><small>Codex señaló el edificio en la vista aérea; la pieza elegida es la que está en ese punto.</small></div>` : ''}
    ${(P.volumenes || []).length ? `<div>Volúmenes del edificio (partes de OpenStreetMap): ${P.volumenes.map((v) => `${esc(v.nombre || 'cuerpo')} ${v.h.toFixed(1)} m`).join(' · ')}. Se editan en «3 · Alturas».</div>` : ''}
    ${alt ? `<div>Altura usada: <b>${alt.h.toFixed(1)} m</b> <small>(${esc(alt.de)})</small>. Ventanas colocadas automáticamente: revísalas en «4 · Fachadas».</div>` : ''}
    ${vids ? `<div>Vídeos encontrados<ul>${vids}</ul><small>${esc(a.videos.nota)}</small></div>` : ''}
    ${a.vistasRes ? `<div>Vistas revisadas: ${a.vistasRes.vistas.length}. Tipo de bombón: <b>${esFachada() ? 'fachada en relieve' : 'edificio en 3D'}</b>${a.fachadaDet && !esFachada() ? ' · <button type="button" class="be-mini" data-modo-f>Probar como fachada</button>' : ''}${esFachada() && a.candidato ? ' · <button type="button" class="be-mini" data-modo-e>Volver al 3D</button>' : ''}</div>` : ''}
    ${(m?.avisos || []).map((t) => `<div><small>⚠ ${esc(t)}</small></div>`).join('')}
    ${m ? `<div><small>${(m.atribucion || []).map(esc).join(' · ')}</small></div>` : ''}
  </div>`;
  $$('input[name="cand"]', box).forEach((r) => r.onchange = () => elegirCandidato(+r.value));
  const bf = $('[data-modo-f]', box); if (bf) bf.onclick = () => { cambiarModo('fachada'); pintarResultado(); };
  const be = $('[data-modo-e]', box); if (be) be.onclick = () => { cambiarModo('edificio'); pintarResultado(); };
}
function formularioCoordenadas(motivo) {
  const box = $('#autoResultado');
  box.insertAdjacentHTML('beforeend', `<div class="be-res"><div>${esc(motivo)}</div>
    <div class="be-fila"><input id="autoCoords" type="text" placeholder="Coordenadas (28.1234, -15.4321) o enlace de Google Maps">
    <button id="autoSeguir" type="button" class="btn">Seguir con estas coordenadas</button></div></div>`);
  $('#autoSeguir').onclick = () => {
    const t = $('#autoCoords').value, m = t.match(/@?(-?\d{1,2}\.\d+)\s*,\s*(-?\d{1,3}\.\d+)/);
    if (!m) { alert('No encuentro unas coordenadas en ese texto.'); return; }
    analisis.id = { ...(analisis.id || {}), identificado: true, lat: +m[1], lon: +m[2], nombre: analisis.id?.nombre || $('#autoEdificio').value.trim() || 'Edificio' };
    seguirAnalisis();
  };
}
$('#autoFoto').onchange = (e) => { e.target.dataset.elegido = '1'; };
async function analizarAuto() {
  const ref = refs.find((r) => r.id === $('#autoFoto').value);
  const edificio = $('#autoEdificio').value.trim();
  if (!ref && !edificio) { aviso('Escribe qué edificio es o sube una foto suya.'); $('#autoEdificio').focus(); return; }
  if (!TOKEN) { aviso('Abre esta herramienta desde Pastelería 2.0 (http://127.0.0.1:8765/catalogo) para usar el análisis automático.'); return; }
  $('#btnAuto').disabled = true;
  const pasos = $('#autoPasos'); pasos.hidden = false;
  pasos.innerHTML = PASOS_AUTO.map(([k, t]) => `<li data-p="${k}">${t}<small></small></li>`).join('');
  analisis = { pista: $('#autoPista').value, edificio }; pintarResultado();
  try {
    pasoAuto('identificar', 'curso', (edificio ? `Buscando «${edificio}»${ref ? ' y comparándolo con la foto' : ''}` : 'Mirando la foto') + '… puede tardar uno o dos minutos');
    analisis.id = await api('identificar', { ...(ref ? { imagen: ref.src } : {}), edificio, pista: analisis.pista });
    const id = analisis.id;
    if (!id.nombre && edificio) id.nombre = edificio;                  // el nombre que diste es la base de las búsquedas
    pasoAuto('identificar', id.identificado ? 'ok' : 'aviso', id.identificado ? `${id.nombre} · confianza ${Math.round(id.confianza * 100)} %` : 'No se pudo identificar con seguridad');
    pintarResultado();
    if (!id.identificado) {
      ['contrastar', 'mapa', 'montar', 'medios', 'videos'].forEach((p) => pasoAuto(p, '', 'en espera de coordenadas'));
      formularioCoordenadas(edificio ? `No he podido situar «${edificio}» con seguridad. Prueba a añadir la ciudad o la isla, o pega aquí sus coordenadas o el enlace de Google Maps.`
        : 'No estoy seguro de qué edificio es. Escribe su nombre arriba y vuelve a analizar, o pega aquí sus coordenadas o el enlace de Google Maps.');
      return;
    }
    await seguirAnalisis();
  } catch (e) {
    pasoAuto('identificar', 'error', e.message);
    formularioCoordenadas('Si sabes dónde está, pega sus coordenadas o el enlace de Google Maps y sigo desde ahí.');
  } finally { $('#btnAuto').disabled = false; }
}
async function seguirAnalisis() {
  const id = analisis.id;
  $('#btnAuto').disabled = true;
  try {
    // 2 · contraste (no bloquea: si BrainSpark no está, se sigue)
    pasoAuto('contrastar', 'curso');
    const contraste = id.nombre && id.nombre !== 'Edificio' ? api('contrastar', id).then((r) => { analisis.contraste = r; pasoAuto('contrastar', 'ok', `${(r.fuentes || []).length} fuentes`); pintarResultado(); })
      .catch((e) => pasoAuto('contrastar', 'aviso', e.message)) : (pasoAuto('contrastar', 'aviso', 'sin nombre que contrastar'), null);
    // 3 · mapa: contorno real y vista aérea calibrada
    pasoAuto('mapa', 'curso', 'Contorno en OpenStreetMap…');
    let edificios = null, avisoOSM = '';
    try { edificios = await contornosNavegador(id.lat, id.lon); } catch (e) { avisoOSM = 'OpenStreetMap (navegador): ' + e.message; }
    const extension = edificios?.[0] ? Math.max(...['0', '1'].map((k) => { const v = edificios[0].planta.map((p) => p[+k]); return Math.max(...v) - Math.min(...v); })) : 0;
    pasoAuto('mapa', 'curso', 'Vista aérea (teselas de Esri)…');
    const m = analisis.mapa = await api('mapa', { lat: id.lat, lon: id.lon, contorno: !edificios, lado_m: Math.min(600, Math.max(140, extension * 1.7)) });
    if (edificios) m.edificios = edificios;
    analisis.crudos = m.edificios;
    const prep = prepararCandidatos(m.edificios, analisis.edificio || id.nombre, null);
    m.edificios = prep.lista;
    if (avisoOSM) m.avisos.unshift(avisoOSM);
    if (m.aerea?.teselas) {
      m.aerea.imagen = await aereaDesdeTeselas(m.aerea);
      analisis.aereaId = añadirImagen(m.aerea.imagen, `Vista aérea Esri · ${id.nombre || ''}`.trim(), 'superior');
      const k = m.aerea.m_por_px;
      analisis.calibAerea = { img: analisis.aereaId, mPorPx: k, rot: 0, tx: -m.aerea.ancho_px / 2 * k, ty: m.aerea.alto_px / 2 * k };
      calib.superior = { ...analisis.calibAerea };
    }
    analisis.candidato = prep.elegido;
    pasoAuto('mapa', analisis.candidato ? 'ok' : 'aviso',
      analisis.candidato ? `${m.edificios.length} edificio(s) en OpenStreetMap · vista aérea ${m.aerea ? 'calibrada' : 'no disponible'}` : (m.avisos[0] || 'Sin contorno en OpenStreetMap'));
    // Con contorno ya se puede enseñar el bombón 3D mientras se buscan las vistas
    pasoAuto('montar', 'curso', analisis.candidato ? '' : 'Esperando a las vistas…');
    if (analisis.candidato && montarDesdeAnalisis()) pasoAuto('montar', 'curso', 'Bombón 3D provisional; falta revisar las vistas');
    // 4 y 5 · buscar las demás vistas: fotos libres y vídeos de dron
    const reunidas = [];   // ids de las imágenes que se revisarán
    const fotoUsuario = refs.find((r) => r.id === $('#autoFoto').value);
    if (fotoUsuario) reunidas.push(fotoUsuario.id);
    pasoAuto('medios', 'curso'); pasoAuto('videos', 'curso', 'Buscando y extrayendo fotogramas…');
    const medios = mediosNavegador(id, analisis.edificio).catch((e) => api('medios', id).catch(() => { throw e; })).then((r) => {
      r.fotos.forEach((f) => reunidas.push(añadirImagen(f.imagen, `${f.titulo} · ${f.autor || 'Commons'} · ${f.licencia}`, 'otra')));
      r.videos.forEach((v) => v.fotogramas.slice(0, 3).forEach((f) => reunidas.push(añadirImagen(f.imagen, `${v.titulo} · ${f.segundo}s · ${v.licencia}`, 'otra'))));
      pasoAuto('medios', r.fotos.length || r.videos.length ? 'ok' : 'aviso', r.fotos.length || r.videos.length ? `${r.fotos.length} fotos y ${r.videos.length} vídeos libres («${r.consulta}»)` : `Sin fotos libres para «${r.consulta}»`);
    }).catch((e) => pasoAuto('medios', 'aviso', e.message));
    const vids = api('videos', { consulta: id.busqueda_videos || (analisis.edificio ? analisis.edificio + ' dron' : ''), nombre: id.nombre, municipio: id.municipio }).then((r) => {
      analisis.videos = r; let n = 0;
      r.videos.forEach((v) => v.fotogramas.forEach((f, j) => { n++; const rid = añadirImagen(f.imagen, `${v.titulo} · ${f.segundo}s · ${v.canal} · ${v.licencia}`, 'otra'); if (j % 2 === 0) reunidas.push(rid); }));
      pasoAuto('videos', 'ok', `${r.videos.length} vídeos · ${n} fotogramas de vídeos con licencia libre`); pintarResultado();
    }).catch((e) => pasoAuto('videos', 'aviso', e.message));
    await Promise.all([contraste, medios, vids]);
    // 6 · clasificar todas las vistas
    if (analisis.aereaId) reunidas.push(analisis.aereaId);
    const ids = [...new Set(reunidas)].slice(0, 10);
    let mejorFachada = null;
    if (ids.length) {
      pasoAuto('vistas', 'curso', `Revisando ${ids.length} imágenes…`);
      try {
        const imagenes = await Promise.all(ids.map((rid) => reducirImagen(refs.find((r) => r.id === rid).src, 1024)));
        const c = analisis.candidato || {};
        const r = analisis.vistasRes = await api('vistas', { imagenes, nombre: id.nombre, plantas: c.plantas || id.plantas || undefined, alto_m: c.altura_m || id.altura_m || undefined });
        const cuenta = {};
        for (const v of r.vistas) {
          const ref = refs.find((x) => x.id === ids[v.indice]); if (!ref) continue;
          v.ref = ref;
          cuenta[v.vista] = (cuenta[v.vista] || 0) + (v.es_este_edificio ? 1 : 0);
          if (ref.id !== analisis.aereaId) {
            ref.rol = v.vista === 'superior' ? 'superior' : v.vista === 'frontal' ? 'alzado' : 'otra';
            ref.nombre = `${ETIQUETA_VISTA[v.vista]}${v.es_este_edificio ? '' : ' (otro edificio)'} · ${ref.nombre}`;
          }
          if (v.fachada && v.es_este_edificio && (!mejorFachada || v.calidad > mejorFachada.calidad)) mejorFachada = v;
        }
        pintarGaleria();
        pasoAuto('vistas', 'ok', Object.entries(cuenta).filter(([, n]) => n).map(([k, n]) => `${n} ${ETIQUETA_VISTA[k]}`).join(' · ') || 'Ninguna imagen muestra bien el edificio');
      } catch (e) { pasoAuto('vistas', 'aviso', e.message); }
    } else pasoAuto('vistas', 'aviso', 'No hay imágenes que revisar');
    // 6b · el punto que Codex marca en la vista aérea decide qué pieza de OpenStreetMap es el edificio
    const sup = analisis.vistasRes?.vistas.find((v) => v.vista === 'superior' && v.centro && v.ref?.id === analisis.aereaId);
    if (sup && analisis.crudos?.length && analisis.calibAerea) {
      const k = analisis.calibAerea.mPorPx, A = analisis.mapa.aerea;
      const punto = [sup.centro.u * A.ancho_px * k + analisis.calibAerea.tx, -sup.centro.v * A.alto_px * k + analisis.calibAerea.ty];
      analisis.punto = punto;
      const prep = prepararCandidatos(analisis.crudos, analisis.edificio || id.nombre, punto);
      analisis.mapa.edificios = prep.lista;
      const cambia = prep.elegido && (prep.elegido.osm !== analisis.candidato?.osm || (prep.elegido.volumenes || []).length !== (analisis.candidato?.volumenes || []).length);
      if (prep.elegido) analisis.candidato = prep.elegido;   // mismo objeto que en la lista (para marcarlo)
      if (cambia) {
        calib.superior = { ...analisis.calibAerea };
        montarDesdeAnalisis();
        pasoAuto('vistas', 'ok', `Codex ha señalado el edificio en la vista aérea: ${prep.elegido.nombre || 'pieza de ' + prep.elegido.area_m2 + ' m²'}`);
      }
    }
    // 7 · decidir el tipo de bombón
    if (mejorFachada) {
      analisis.fachadaDet = mejorFachada.fachada; analisis.fachadaRef = mejorFachada.ref;
      analisis.fachadaImg = await dimensiones(mejorFachada.ref.src);
    }
    if (analisis.candidato) {
      let n = 0, pared = -1;
      if (mejorFachada) {
        calib.alzado = { img: mejorFachada.ref.id };
        pared = paredParaFachada(mejorFachada.fachada);
        n = detallesEnPared(mejorFachada.fachada, analisis.fachadaImg, pared);
        todoDeNuevo();
      }
      pasoAuto('montar', 'ok', 'Edificio en 3D (hay contorno en planta)' + (mejorFachada ? `; ${n} huecos de la foto en la pared P${pared}${P.textura?.tipo && P.textura.tipo !== 'ninguna' ? ' y textura de ' + P.textura.tipo : ''}; la foto queda como alzado` : ''));
    } else if (mejorFachada && montarFachada(analisis.fachadaDet, analisis.fachadaRef, analisis.fachadaImg)) {
      pasoAuto('montar', 'ok', `Solo se ve la fachada: silueta como contorno, ${P.elementos.length} huecos y carteles, ${(P.planos || []).length} volúmenes${P.textura?.tipo !== 'ninguna' ? ', textura de ' + P.textura.tipo : ''}`);
      aviso('Solo se ve la fachada: he hecho el bombón con su silueta como contorno y la fachada como cara superior. Ajusta la silueta en «2 · Contorno».');
      irA('planta');
    } else {
      pasoAuto('montar', 'aviso', analisis.aereaId ? 'Traza el contorno sobre la vista aérea en «2 · Planta» (ya está calibrada)' : 'No encontré ni planta ni fachada: sube una foto de frente o traza el contorno');
      irA('planta');
    }
    pintarResultado();
  } catch (e) {
    pasoAuto('mapa', 'error', e.message);
  } finally { $('#btnAuto').disabled = false; }
}
$('#btnAuto').onclick = analizarAuto;

// ---------------------------------------------------------------------
//  Generar vista previa (siempre disponible)
// ---------------------------------------------------------------------
function generarVistaPrevia() {
  if (!wasm) { $('#resumen').textContent = 'El motor 3D aún se está cargando…'; return; }
  if (P.planta.length < 3 && esFachada()) {
    P.planta = [[0, 0], [12, 0], [12, 7], [0, 7]]; plantaEncuadrada = false; cambioPlanta();
    aviso('Borrador de fachada de 12 × 7 m: ajusta la silueta sobre la foto de la fachada en «2 · Contorno».'); irA('planta');
  } else if (P.planta.length < 3) {
    // Borrador: rectángulo de 12 × 6 m centrado en la foto calibrada (o en el origen) y tejado plano de 6 m
    let cx = 0, cy = 0;
    const c = calib[CP()], im = c?.mPorPx && imagen(c.img);
    if (im) [cx, cy] = pxAMundoSup([im.width / 2, im.height / 2]);
    const r = (v) => +v.toFixed(2);
    P.planta = [[r(cx - 6), r(cy - 3)], [r(cx + 6), r(cy - 3)], [r(cx + 6), r(cy + 3)], [r(cx - 6), r(cy + 3)]];
    if (!P.tejado.length) P.tejado = [{ x: r(cx - 20), h: 6, curva: 'recta' }, { x: r(cx + 20), h: 6, curva: 'recta' }];
    plantaEncuadrada = false; cambioPlanta();
    aviso('Borrador creado: un rectángulo de 12 × 6 m. Ajusta sus vértices sobre la foto en «2 · Planta» y el bombón se actualiza solo.');
    irA('planta');
  }
  primeraVez = true; regenerar();
}
function aviso(txt) {
  let el = $('#beToast');
  if (!el) { el = document.createElement('div'); el.id = 'beToast'; el.className = 'be-toast'; el.setAttribute('role', 'status'); $('.be-visor').appendChild(el); }
  el.textContent = txt; el.hidden = false; clearTimeout(aviso.t); aviso.t = setTimeout(() => { el.hidden = true; }, 10000);
}
$('#btnGenerar').onclick = generarVistaPrevia;

// ---------------------------------------------------------------------
//  Archivos y plantillas
// ---------------------------------------------------------------------
const nombreArchivo = () => (P.nombre || 'bombon-edificio').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^\w]+/g, '-').replace(/^-|-$/g, '').toLowerCase();
function descargar(datos, nombre, tipo) {
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([datos], { type: tipo })); a.download = nombre; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
$('#btnStl').onclick = () => { if (mallaActual) descargar(stlBinario(mallaActual), nombreArchivo() + '.stl', 'model/stl'); };
$('#btnJson').onclick = () => {
  const n = prompt('Nombre del bombón', P.nombre || ''); if (n != null) P.nombre = n;
  descargar(JSON.stringify({ tipo: 'bombon-edificio', version: 1, parametros: P, referencias: refs, calibracion: calib }, null, 1), nombreArchivo() + '.json', 'application/json');
};
$('#abrirJson').onchange = async (e) => {
  const f = e.target.files[0]; if (!f) return;
  try {
    const d = JSON.parse(await f.text());
    P = d.parametros || d; refs = d.referencias || []; calib = { fachada: null, ...(d.calibracion || { superior: null, alzado: null }) };
    todoDeNuevo();
  } catch { alert('Ese archivo no es un proyecto de bombón válido.'); }
};
const sel = $('#preset');
sel.innerHTML = '<option value="">Plantillas…</option>' + Object.entries(PRESETS).map(([k, v]) => `<option value="${k}">${v.nombre}</option>`).join('');
sel.onchange = () => { if (sel.value && confirm(`¿Cargar «${PRESETS[sel.value].nombre}»? Se sustituyen los parámetros actuales.`)) { P = clonar(PRESETS[sel.value]); todoDeNuevo(); } sel.value = ''; };
// Limpiar: vuelve al estado inicial (fotos, contorno, análisis, detalles y lo guardado en este navegador).
// No toca nada fuera de la página: los STL y JSON descargados siguen donde estén.
function limpiarTodo() {
  P = { ...clonar(PRESETS.casa), modo: 'edificio', nombre: 'Nuevo edificio', planta: [], elementos: [], salientes: [], planos: [],
    textura: { ...TEXTURA_POR_DEFECTO }, tejado: [{ x: -20, h: 6, curva: 'recta' }, { x: 20, h: 6, curva: 'recta' }] };
  refs = []; calib = { superior: null, alzado: null, fachada: null }; alternos = {}; analisis = null;
  for (const id of Object.keys(imgCache)) delete imgCache[id];
  try { localStorage.removeItem(CLAVE); } catch { /* sin almacenamiento */ }
  for (const id of ['#autoEdificio', '#autoPista', '#enlace']) $(id).value = '';
  delete $('#autoFoto').dataset.elegido;
  $('#autoPasos').innerHTML = ''; $('#autoPasos').hidden = true; $('#autoResultado').innerHTML = '';
  $('#detEstado').textContent = ''; $('#avisoEnlace').hidden = true;
  const toast = $('#beToast'); if (toast) toast.hidden = true;
  $('#btnAuto').disabled = false; $('#btnDetalles').disabled = false;
  modoPlanta = 'dibujar'; puntosCalib = []; selV = -1; clicksAlz = []; selP = -1; modoPerfil = 'puntos';
  $$('#herrPlanta [data-modo]').forEach((x) => x.classList.toggle('activo', x.dataset.modo === 'dibujar'));
  $$('#herrPerfil [data-modo]').forEach((x) => x.classList.toggle('activo', x.dataset.modo === 'puntos'));
  ultimoEncuadre = null;
  todoDeNuevo();
  irA('ref');
}
$('#btnNuevo').onclick = () => {
  if (!confirm('¿Limpiar todo y empezar de cero?\n\nSe borran las fotos, el contorno, el análisis y los detalles de este bombón, también lo guardado en este navegador. Los STL y JSON que hayas descargado no se tocan.')) return;
  limpiarTodo();
  aviso('Todo limpio: empieza escribiendo qué edificio es o subiendo una foto.');
};
function aplicarModoUI() {
  const f = esFachada();
  $('#pasoPlanta').textContent = f ? '2 · Contorno' : '2 · Planta';
  $('#tituloContorno').textContent = f ? 'Silueta de la fachada (contorno del bombón)' : 'Contorno en planta';
  $('#rotuloFotoContorno').textContent = f ? 'Foto de la fachada' : 'Vista superior';
  $('#filaAlinear').hidden = f; $('#btnAlinear').hidden = f;
  for (const paso of ['tejado', 'salientes']) $(`#pasos [data-paso="${paso}"]`).hidden = f;
  $('#tituloBase').hidden = f; $('#camposBase').hidden = f;
  const ayuda = $('#ayudaContorno');
  ayuda.dataset.planta ||= ayuda.innerHTML;
  ayuda.innerHTML = f ? 'Clic: añadir vértice · arrastrar: mover · doble clic sobre un lado: insertar vértice. Ajusta la silueta exterior de la fachada (paredes y remate del tejado) sobre la foto: será el contorno del bombón. <b>x</b> es el ancho y <b>y</b> la altura, en metros.' : ayuda.dataset.planta;
}
function cambiarModo(modo) {
  if ((P.modo || 'edificio') === modo) return;
  alternos[P.modo || 'edificio'] = clonar(P);
  if (alternos[modo]) P = alternos[modo];
  else if (modo === 'fachada' && analisis?.fachadaDet && montarFachada(analisis.fachadaDet, analisis.fachadaRef, analisis.fachadaImg)) return;
  else if (modo === 'fachada') {
    P = { ...clonar(P), modo: 'fachada', planta: [[0, 0], [12, 0], [12, 7], [0, 7]], elementos: [], salientes: [], fachada: { ...FACHADA_POR_DEFECTO }, escala: 3.3 };
  } else P = { ...clonar(PRESET_PUNTAGRANDE), modo: 'edificio' };
  plantaEncuadrada = false; todoDeNuevo();
}
function todoDeNuevo() {
  aplicarModoUI();
  plantaEncuadrada = false; perfilEncuadrado = false; primeraVez = true; selV = -1; selP = -1;
  pintarGaleria(); cambioPlanta(); pintarTablaTejado(); pintarMolde(); infoCalibracion(); infoAlzado(); regenerar();
}


// ---------------------------------------------------------------------
//  7 · Detalle automático (detalle.js): molduras, ventanas, cuerpo bajo, entrada, torreones, lamas, cabeceo, diagnóstico
// ---------------------------------------------------------------------
const num = (id) => +$('#' + id).value;
function pintarDetalle() {
  const muros = paredes(P.planta).map(([a, b], i) => ({ i, L: Math.hypot(b[0] - a[0], b[1] - a[1]) }));
  const marcadas = new Set((P.detalleParedes || []).map(Number));
  $('#dtParedes').innerHTML = muros.map(({ i, L }) => `<label class="be-check"><input type="checkbox" value="${i}" ${marcadas.has(i) ? 'checked' : ''}> P${i} · ${L.toFixed(1)} m</label>`).join('');
  $('#dtEnP').innerHTML = opcionesPared(P.detalleEntrada ?? muros.reduce((m, w) => (w.L > m.L ? w : m), muros[0] || { i: 0, L: 0 }).i);
  const vols = (P.volumenes || []).filter((v) => !v.auto);
  $('#dtCaV').innerHTML = vols.length ? vols.map((v, i) => `<option value="${i}">${esc(v.nombre || 'Cuerpo ' + (i + 1))} · ${v.h} m</option>`).join('') : '<option value="-1">(sin volúmenes)</option>';
}
function aplicarDetalle(que) {
  if (!wasm) return aviso('El motor 3D aún se está cargando.');
  P.volumenes = P.volumenes || []; P.elementos = P.elementos || [];
  try {
    if (que === 'redondear') DT.esquinasRedondeadas(wasm, P, { radio: num('dtRadio'), volumenes: $('#dtRadioVol').checked });
    else if (que === 'molduras') DT.molduras(wasm, P, { zocalo: num('dtZoc'), vueloZocalo: num('dtZocV'), imposta: num('dtImp'), vueloImposta: num('dtImpV'), cornisa: num('dtCor'), vueloCornisa: num('dtCorV') });
    else if (que === 'ventanas') DT.ventanas(P, { paso: num('dtVPaso'), ancho: num('dtVAncho'), margen: num('dtVMargen'), pisos: $('#dtVPisos').value, pilastras: $('#dtVPil').checked, pilastraDesde: num('dtVPilDe'), pilastraHasta: num('dtVPilA') });
    else if (que === 'cuerpoBajo') {
      P.detalleParedes = $$('#dtParedes input:checked').map((x) => +x.value);
      if (!P.detalleParedes.length) return aviso('Marca las paredes de la fachada principal.');
      DT.cuerpoBajo(wasm, P, { paredes: P.detalleParedes, fondo: num('dtCbF'), alto: num('dtCbH') });
    } else if (que === 'entrada') { P.detalleEntrada = +$('#dtEnP').value; DT.entradaArco(P, { pared: P.detalleEntrada, pos: num('dtEnPos'), ancho: num('dtEnA'), fondo: num('dtEnF'), alto: num('dtEnH'), flecha: num('dtEnFl') }); }
    else if (que === 'torreon' || que === 'torreonCodos') {
      const o = { apotema: num('dtToAp'), alto: num('dtToH'), cupula: num('dtToC'), balconada: num('dtToB') };
      const sitios = que === 'torreon' ? [{ x: num('dtToX'), y: num('dtToY') }] : DT.codosInteriores(P);
      if (!sitios.length) return aviso('La planta no tiene esquinas interiores.');
      sitios.forEach((p) => DT.torreon(P, { ...o, x: p.x, y: p.y }));
    } else if (que === 'lamas') DT.lamas(wasm, P, { paso: num('dtLaP'), desde: num('dtLaD'), vuelo: num('dtLaV'), grosor: num('dtLaG') });
    else if (que === 'cabeceo') {
      if (+$('#dtCaV').value < 0) return aviso('Primero hace falta un volumen (torre) en 3 · Alturas.');
      DT.cabeceo(P, { volumen: +$('#dtCaV').value, lado: $('#dtCaL').value, desde: num('dtCaD'), vuelo: num('dtCaVu'), recoge: num('dtCaR'), tramoRecoge: num('dtCaT') });
    } else if (que === 'diagnostico') {
      $('#dtDiag').textContent = 'Comprobando… (puede tardar unos segundos)';
      setTimeout(() => {
        const r = DT.diagnosticar(wasm, P, construir, resumen);
        if (r.ok) { $('#dtDiag').innerHTML = '✔ El sólido está cerrado.'; return; }
        if (!r.culpables.length) { $('#dtDiag').innerHTML = `El sólido tiene ${r.genus} túnel(es) y no hay una sola pieza responsable. Prueba a quitar el detalle automático por partes.`; return; }
        $('#dtDiag').innerHTML = 'Lo provoca: ' + r.culpables.map((c, k) => `<button class="be-mini" data-culpa="${k}">Quitar ${esc(c.nombre)}</button>`).join(' ');
        $$('#dtDiag [data-culpa]').forEach((b) => b.onclick = () => {
          const c = r.culpables[+b.dataset.culpa];
          if (c.tipo === 'volumen') P.volumenes.splice(c.i, 1);
          else P.elementos = P.elementos.filter((e) => !(e.pared === c.pared && e.tipo === c.clase));
          $('#dtDiag').textContent = 'Quitado.'; pintarVolumenes(); pintarElementos(); regenerar();
        });
      }, 30);
      return;
    }
  } catch (e) { console.error(e); return aviso('No se pudo aplicar: ' + (e.message || e)); }
  pintarVolumenes(); pintarElementos(); cambioPlanta(); regenerar();
}
$$('[data-dt]').forEach((b) => b.onclick = () => aplicarDetalle(b.dataset.dt));
$$('[data-dt-quitar]').forEach((b) => b.onclick = () => {
  const m = b.dataset.dtQuitar;
  if (m === 'cabeceo' || !m) for (const v of P.volumenes || []) delete v.oculto;
  DT.quitarAuto(P, m); pintarVolumenes(); pintarElementos(); cambioPlanta(); regenerar();
});

// ---------------------------------------------------------------------
//  Arranque
// ---------------------------------------------------------------------
cargarLocal();
todoDeNuevo();
Module().then((w) => { w.setup(); wasm = w; regenerar(); })
  .catch((e) => { $('#resumen').innerHTML = `<span class="be-error">No se pudo cargar el motor 3D (${e.message}).</span>`; });

// Acceso para depuración desde la consola del navegador
window.bombonEdificio = { objeto, camara, get parametros() { return P; }, get calibracion() { return calib; }, lienzoPlanta: LP, lienzoPerfil: LT, regenerar };
