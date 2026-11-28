// Disco de piedra con relieve · interfaz
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/OrbitControls.js';
import * as G from '/disco/geometria.js';

const $ = (id) => document.getElementById(id);
const token = (document.querySelector('meta[name="bobmoulds-token"]') || {}).content || '';
const DENSIDAD = 1.3; // g/cm³ chocolate
const MAXPX = 560;

const fmt = {
  Umbral: v => Math.round(v * 100) + ' %', Limpieza: v => v.toFixed(1), Diametro: v => v + ' mm', Ovalo: v => (+v).toFixed(2),
  Base: v => (+v).toFixed(1) + ' mm', Textura: v => (+v).toFixed(2), Canto: v => (+v).toFixed(1) + ' mm', Relieve: v => (+v).toFixed(1) + ' mm',
  Proporcion: v => Math.round(v * 100) + ' %', Dy: v => (+v).toFixed(1) + ' mm', Volumen: v => Math.round(v * 100) + ' %',
  Esquina: v => (+v).toFixed(1) + ' mm', Margen: v => (+v).toFixed(2) + ' mm',
  Detalle: v => Math.round(v * 100) + ' %', Finura: v => Math.round(v * 100) + ' %', Suave: v => (+v).toFixed(1),
};
const num = (k) => parseFloat($('p' + k).value);
for (const k of Object.keys(fmt)) {
  const el = $('p' + k), out = $('o' + k);
  const pinta = () => { out.textContent = fmt[k](parseFloat(el.value)); };
  pinta(); el.addEventListener('input', () => { pinta(); programa(grupo(k)); });
}
function grupo(k) { return ['Umbral', 'Limpieza'].includes(k) ? 'mascara' : ['Volumen', 'Detalle', 'Finura', 'Suave'].includes(k) ? 'campo' : 'malla'; }
document.querySelectorAll('input[name=modo]').forEach(r => r.addEventListener('change', () => { ajustaPanel(); programa('mascara'); }));
document.querySelectorAll('input[name=forma]').forEach(r => r.addEventListener('change', () => {
  const f = forma();
  // con el contorno de la foto, por defecto el relieve la llena entera
  const pr = $('pProporcion'), pon = (v) => { pr.value = v; pr.dispatchEvent(new Event('input')); };
  if (f === 'foto' && num('Proporcion') < 0.98) { propDisco = num('Proporcion'); pon(1); }
  else if (f === 'disco' && propDisco !== null) { pon(propDisco); propDisco = null; }
  ajustaPanel(); programa('malla'); if (objeto) setTimeout(() => vista('persp'), 200);
}));
let propDisco = null;
const modo = () => document.querySelector('input[name=modo]:checked').value;
const forma = () => document.querySelector('input[name=forma]:checked').value;
const AYUDA = {
  disco: 'Disco de piedra ovalado con el motivo en relieve en el centro.',
  foto: 'El bombón tiene la forma de la foto: un rectángulo con sus proporciones. Con «Sin recorte», toda la foto es relieve.',
  silueta: 'El bombón sigue el contorno del motivo recortado, con una pestaña de piedra alrededor (como la placa de la sabina).',
};
function ajustaPanel() {
  const f = forma(), m = modo();
  document.querySelectorAll('[data-si-forma]').forEach(e => { e.hidden = e.dataset.siForma !== f; });
  document.querySelectorAll('[data-no-forma]').forEach(e => { e.hidden = e.dataset.noForma === f; });
  document.querySelectorAll('[data-si-modo]').forEach(e => { e.hidden = e.dataset.siModo !== m; });
  $('lDiametro').textContent = f === 'disco' ? 'Diámetro' : 'Tamaño (lado mayor)';
  $('ayudaProp').textContent = f === 'foto' ? 'Tamaño de la foto dentro del bombón: 100 % = llega hasta el borde.' : 'Qué parte del diámetro ocupa el motivo.';
  $('ayudaForma').textContent = AYUDA[f] + (f === 'silueta' && m !== 'auto' ? ' Sin recorte, la silueta es el rectángulo de la foto.' : '');
}
ajustaPanel();
$('pInvertir').addEventListener('change', () => programa('campo'));
$('pPaso').addEventListener('change', () => programa('malla'));

// ---------- estado ----------
let img = null;      // {rgba, w, h}
let mask = null, campo = null, malla = null;
let pendiente = null, temporizador = 0;
const NIVEL = { mascara: 3, campo: 2, malla: 1 };
function programa(que) {
  if (!img) return;
  if (!pendiente || NIVEL[que] > NIVEL[pendiente]) pendiente = que;
  clearTimeout(temporizador);
  temporizador = setTimeout(() => { const q = pendiente; pendiente = null; recalcula(q); }, 120);
}

function recalcula(desde) {
  const t0 = performance.now();
  try {
    if (desde === 'mascara' || !mask) {
      mask = G.mascara(img.rgba, img.w, img.h, { modo: modo(), umbral: num('Umbral'), suavizado: num('Limpieza') });
      let n = 0; for (const v of mask) n += v;
      if (n < img.w * img.h * 0.004) { mensaje('No encuentro el motivo: baja la sensibilidad o usa «Foto completa».', 'err'); }
      else if (n > img.w * img.h * 0.9 && modo() === 'auto') { mensaje('El recorte ocupa casi toda la foto: sube la sensibilidad o prueba «Foto completa».', 'err'); }
      else mensaje('');
      desde = 'campo';
    }
    if (desde === 'campo' || !campo) {
      campo = G.campoRelieve(img.rgba, img.w, img.h, mask, { volumen: num('Volumen'), detalle: num('Detalle'), finura: num('Finura'), suave: num('Suave'), invertir: $('pInvertir').checked });
      pintaPrevias();
    }
    malla = G.construyeDisco(campo, img.w, img.h, mask, {
      forma: forma(), esquina: num('Esquina'), margen: num('Margen'),
      diametro: num('Diametro'), ovalo: num('Ovalo'), base: num('Base'), relieve: num('Relieve'), proporcion: num('Proporcion'),
      dy: num('Dy'), textura: num('Textura'), radioBorde: num('Canto'), paso: parseFloat($('pPaso').value),
    });
    muestra3d(malla);
    resumen(malla, performance.now() - t0);
    $('bStl').disabled = $('bStl2').disabled = $('bTaller').disabled = false;
  } catch (e) { console.error(e); mensaje('Error al generar: ' + e.message, 'err'); }
}

// ---------- carga de la foto ----------
async function carga(file) {
  if (!file || !/^image\//.test(file.type)) { mensaje('Ese archivo no es una imagen.', 'err'); return; }
  try {
    const bmp = await createImageBitmap(file);
    const k = Math.min(1, MAXPX / Math.max(bmp.width, bmp.height));
    const w = Math.max(8, Math.round(bmp.width * k)), h = Math.max(8, Math.round(bmp.height * k));
    const c = document.createElement('canvas'); c.width = w; c.height = h;
    const cx = c.getContext('2d', { willReadFrequently: true }); cx.drawImage(bmp, 0, 0, w, h);
    img = { rgba: cx.getImageData(0, 0, w, h).data, w, h, canvas: c };
    mask = campo = null;
    const base = file.name.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' ').trim();
    if (base && $('pNombre').value === 'Disco con relieve') $('pNombre').value = ('Disco ' + base).slice(0, 80);
    $('vacio').hidden = true;
    recalcula('mascara');
  } catch (e) { mensaje('No pude leer la imagen: ' + e.message, 'err'); }
}
const zona = $('soltar');
$('archivo').addEventListener('change', e => carga(e.target.files[0]));
zona.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); $('archivo').click(); } });
zona.addEventListener('dragover', e => { e.preventDefault(); zona.classList.add('sobre'); });
zona.addEventListener('dragleave', () => zona.classList.remove('sobre'));
zona.addEventListener('drop', e => { e.preventDefault(); zona.classList.remove('sobre'); carga(e.dataTransfer.files[0]); });
window.addEventListener('paste', e => { const f = [...(e.clipboardData?.files || [])].find(f => f.type.startsWith('image/')); if (f) carga(f); });

function pintaPrevias() {
  const ajusta = (cv) => { cv.width = img.w; cv.height = img.h; return cv.getContext('2d'); };
  const a = ajusta($('cFoto')); a.drawImage(img.canvas, 0, 0);
  const capa = a.getImageData(0, 0, img.w, img.h), d = capa.data;
  for (let i = 0; i < img.w * img.h; i++) if (mask[i] < 0.5) { d[4 * i] *= 0.25; d[4 * i + 1] *= 0.25; d[4 * i + 2] = d[4 * i + 2] * 0.25 + 40; }
  a.putImageData(capa, 0, 0);
  const b = ajusta($('cRelieve')), r = b.createImageData(img.w, img.h);
  for (let i = 0; i < img.w * img.h; i++) { const v = Math.round(campo[i] * 255); r.data[4 * i] = v; r.data[4 * i + 1] = v * 0.92; r.data[4 * i + 2] = v * 0.82; r.data[4 * i + 3] = 255; }
  b.putImageData(r, 0, 0);
}

// ---------- visor 3D ----------
const cont = $('vista3d');
const render = new THREE.WebGLRenderer({ antialias: true, alpha: true });
render.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
cont.appendChild(render.domElement);
const escena = new THREE.Scene();
const camara = new THREE.PerspectiveCamera(35, 1, 0.5, 2000);
camara.up.set(0, 0, 1); camara.position.set(0, -80, 70);
const ctrl = new OrbitControls(camara, render.domElement); ctrl.enableDamping = true;
escena.add(new THREE.HemisphereLight(0xfff4e6, 0x2a1d14, 0.9));
const sol = new THREE.DirectionalLight(0xffffff, 1.6); sol.position.set(-40, -30, 80); escena.add(sol);
const contra = new THREE.DirectionalLight(0xffd9b0, 0.5); contra.position.set(50, 40, 30); escena.add(contra);
const material = new THREE.MeshStandardMaterial({ color: 0x5a3622, roughness: 0.55, metalness: 0.05 });
let objeto = null;
function muestra3d(m) {
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(m.V, 3));
  geo.setIndex(new THREE.BufferAttribute(m.T, 1));
  geo.computeVertexNormals();
  const primero = !objeto;
  if (objeto) { objeto.geometry.dispose(); escena.remove(objeto); }
  objeto = new THREE.Mesh(geo, material); escena.add(objeto);
  if (primero) vista('persp');
}
function vista(v) {
  const D = num('Diametro') * 1.9;
  ctrl.target.set(0, 0, num('Base') / 2);
  if (v === 'planta') camara.position.set(0, -0.01, D * 1.15);
  else if (v === 'lado') camara.position.set(0, -D * 1.2, num('Base'));
  else camara.position.set(0, -D * 0.85, D * 0.75);
  ctrl.update();
}
document.querySelectorAll('[data-vista]').forEach(b => b.addEventListener('click', () => vista(b.dataset.vista)));
function redimensiona() { const w = cont.clientWidth || 600, h = cont.clientHeight || 420; render.setSize(w, h, false); camara.aspect = w / h; camara.updateProjectionMatrix(); }
new ResizeObserver(redimensiona).observe(cont); redimensiona();
(function bucle() { requestAnimationFrame(bucle); ctrl.update(); render.render(escena, camara); })();

// ---------- resumen y salidas ----------
function resumen(m, ms) {
  const med = G.medidas(m), ml = med.volumen_mm3 / 1000;
  const filas = [
    `<b>${m.info.ancho_total.toFixed(1)} × ${m.info.alto_total.toFixed(1)} × ${med.altura_mm.toFixed(1)} mm</b>`,
    `Motivo: ${m.info.ancho.toFixed(1)} × ${m.info.alto.toFixed(1)} mm`,
    `Volumen ${ml.toFixed(2)} ml · ≈ ${(ml * DENSIDAD).toFixed(1)} g de chocolate`,
    `${med.triangulos.toLocaleString('es')} triángulos · ${Math.round(ms)} ms`,
  ];
  const estanca = G.esEstanca(m);
  filas.push(estanca ? '<span class="be-ok">Malla cerrada, lista para el molde</span>' : '<span class="be-aviso">La malla no es estanca</span>');
  if (m.info.forma === 'disco' && m.info.margenMotivo < num('Canto') + 0.5) filas.push('<span class="be-aviso">El motivo llega al canto: baja la proporción.</span>');
  $('resumen').innerHTML = filas.join('<br>'); $('resumen').hidden = false;
}
function nombreArchivo() { return ('bombon_' + ($('pNombre').value || 'disco').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '')).slice(0, 70) + '.stl'; }
function descarga() {
  if (!malla) return;
  const blob = new Blob([G.aSTL(malla, $('pNombre').value)], { type: 'model/stl' });
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = nombreArchivo();
  document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  mensaje('STL descargado: ' + a.download, 'ok');
}
$('bStl').addEventListener('click', descarga); $('bStl2').addEventListener('click', descarga);

async function post(body) {
  const r = await fetch('/api/taller', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Bobmoulds-Token': token }, body: JSON.stringify(body) });
  const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || ('Error ' + r.status)); return j;
}
function aBase64(buf) { const u = new Uint8Array(buf); let s = ''; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000)); return btoa(s); }
$('bTaller').addEventListener('click', async () => {
  if (!malla) return;
  const b = $('bTaller'); b.disabled = true;
  try {
    mensaje('Guardando en el taller…');
    const med = G.medidas(malla);
    const nombre = $('pNombre').value.trim() || 'Disco con relieve';
    const idea = `Bombón de piedra con relieve desde foto (${{ disco: 'disco ovalado', foto: 'contorno de la foto', silueta: 'silueta del motivo' }[forma()]}, ${modo() === 'sin' ? 'sin recorte' : 'recortado'}). Lado mayor ${num('Diametro')} mm, base ${num('Base')} mm, relieve ${num('Relieve')} mm, proporción ${Math.round(num('Proporcion') * 100)} %. Volumen ${(med.volumen_mm3 / 1000).toFixed(2)} ml.`;
    const r = await post({ accion: 'guardar', nombre, idea, tipo_molde: 'bombón · una pieza', objetivo: { alto_mm: +med.altura_mm.toFixed(1), lado_mm: num('Diametro'), volumen_ml: +(med.volumen_mm3 / 1000).toFixed(2) } });
    mensaje('Subiendo el STL y revisando la pieza…');
    await post({ accion: 'subir', id: r.id, nombre_archivo: nombreArchivo(), datos: aBase64(G.aSTL(malla, nombre)) });
    mensaje('Enviado al taller de moldes como «' + nombre + '» (' + r.id + ').', 'ok');
  } catch (e) { mensaje('No se pudo enviar al taller: ' + e.message, 'err'); }
  finally { b.disabled = false; }
});
function mensaje(t, tipo) { const m = $('msg'); m.textContent = t; m.className = 'dr-msg' + (tipo ? ' ' + tipo : ''); }
