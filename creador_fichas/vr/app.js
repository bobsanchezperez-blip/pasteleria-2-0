// Pastelería 2.0 · experiencia VR/MR para Oculus Quest (WebXR + three.js, sin dependencias externas)
import * as THREE from './three.module.js';
import { createSala } from './sala.js';
import { createNeuro } from './neuro.js';
import { createMise } from './mise.js';

const GOLD = '#D9A36C', INK = '#12100E', TEXT = '#F3ECE4', MUTED = '#B3A595', SURFACE = '#1C1916', LINE = '#3A332C';
const STATE_COLORS = { ensayo: '#E3B65E', probada: '#93B9D0', liberada: '#8FD0A2' };
const SERIF = '"Iowan Old Style","Palatino Linotype",Georgia,serif';
const SANS = '"Segoe UI","Helvetica Neue",Arial,sans-serif';
const token = (document.querySelector('meta[name="bobmoulds-token"]') || {}).content || '';

// ---------- idioma y unidades (i18n.js) ----------
const I18N = window.bobI18n || null;
const T = (s) => (I18N ? I18N.t(String(s)) : String(s));
const cut = (s, n) => { const x = T(s); return x.length > n ? x.slice(0, n - 1) + '…' : x; };
const CJK = /[\u3000-\u9fff\uac00-\ud7af\uff00-\uffef]/;
let drawingLines = false; // wrap() ya tradujo el texto entero: sus líneas no se vuelven a traducir
if (I18N) {
  // Todo el texto de los paneles pasa por el traductor (y el conversor de unidades) al pintarse.
  const fill = CanvasRenderingContext2D.prototype.fillText;
  CanvasRenderingContext2D.prototype.fillText = function (text, x, y, maxWidth) {
    const out = drawingLines ? String(text) : T(text);
    return maxWidth === undefined ? fill.call(this, out, x, y) : fill.call(this, out, x, y, maxWidth);
  };
  I18N.onChange(() => { if (!(window.__bobXR && window.__bobXR())) location.reload(); });
}

// ---------- utilidades ----------
const plainNumbers = () => !!I18N && (I18N.lang !== 'es' || I18N.units !== 'metric');
const fmt = (g) => (g < 20 && Math.round(g * 10) / 10 !== Math.round(g))
  ? (Math.round(g * 10) / 10).toString().replace('.', plainNumbers() && I18N.lang !== 'fr' ? '.' : ',')
  : plainNumbers() ? String(Math.round(g)) : String(Math.round(g)).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const loadingEl = document.getElementById('loading');
const setLoading = (t) => { loadingEl.textContent = t || ''; };

function roundRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
}
function wrap(ctx, text, x, y, maxW, lineH, maxLines = 99) {
  drawingLines = true;
  try { return wrapLines(ctx, T(text), x, y, maxW, lineH, maxLines); } finally { drawingLines = false; }
}
function wrapLines(ctx, full, x, y, maxW, lineH, maxLines) {
  const cjk = CJK.test(full);
  const words = cjk ? Array.from(full.replace(/\s+/g, ' ')) : full.split(/\s+/); let line = '', lines = 0;
  for (let i = 0; i < words.length; i++) {
    const test = line ? line + (cjk ? '' : ' ') + words[i] : words[i];
    if (ctx.measureText(test).width > maxW && line) {
      lines++;
      if (lines >= maxLines) { ctx.fillText(line.replace(/[,.;:]?$/, '…'), x, y); return y + lineH; }
      ctx.fillText(line, x, y); y += lineH; line = words[i];
    } else line = test;
  }
  if (line) { ctx.fillText(line, x, y); y += lineH; }
  return y;
}
function sentences(text) {
  return String(text).split(/(?<=[.;])\s+(?=[A-ZÁÉÍÓÚÑ¿¡])/).map((s) => s.trim()).filter(Boolean);
}
const TIME = /(\d+(?:[.,]\d+)?)(?:\s*[–-]\s*(\d+(?:[.,]\d+)?))?\s*(segundos?|minutos?|min\b|horas?|h\b)/gi;
function timesIn(text) {
  const out = []; let m; TIME.lastIndex = 0;
  while ((m = TIME.exec(text))) {
    const unit = m[3].toLowerCase(), mult = /^s/.test(unit) ? 1 : /^h/.test(unit) ? 3600 : 60;
    const secs = Math.round(parseFloat(m[1].replace(',', '.')) * mult);
    if (secs > 0 && secs <= 172800 && !out.some((t) => t.label === m[0])) out.push({ secs, label: m[0] });
  }
  return out;
}
function clock(s) {
  s = Math.max(0, Math.ceil(s)); const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
  return (h ? h + ':' + String(m).padStart(2, '0') : m) + ':' + String(r).padStart(2, '0');
}

// ---------- paneles de texto dibujados en canvas ----------
class Panel {
  constructor(w, h, px = 1024) {
    this.w = w; this.h = h;
    this.canvas = document.createElement('canvas');
    this.canvas.width = px; this.canvas.height = Math.round((px * h) / w);
    this.ctx = this.canvas.getContext('2d');
    this.texture = new THREE.CanvasTexture(this.canvas);
    this.texture.colorSpace = THREE.SRGBColorSpace; this.texture.anisotropy = 4;
    this.mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, h),
      new THREE.MeshBasicMaterial({ map: this.texture, transparent: true, side: THREE.DoubleSide, toneMapped: false }));
    this.mesh.userData.panel = this;
    this.buttons = []; this.hoverKey = null; this.drawFn = null;
  }
  get W() { return this.canvas.width; }
  get H() { return this.canvas.height; }
  draw(fn) { this.drawFn = fn; this.redraw(); return this; }
  redraw() {
    const c = this.ctx; c.clearRect(0, 0, this.W, this.H); this.buttons = [];
    if (this.drawFn) this.drawFn(c, this);
    this.texture.needsUpdate = true;
  }
  background(radius = 36, fill = 'rgba(28,25,22,0.94)') {
    const c = this.ctx; roundRect(c, 4, 4, this.W - 8, this.H - 8, radius);
    c.fillStyle = fill; c.fill(); c.lineWidth = 3; c.strokeStyle = LINE; c.stroke();
  }
  button(key, x, y, w, h, label, onClick, opt = {}) {
    const c = this.ctx, hover = this.hoverKey === key, primary = opt.primary, active = opt.active;
    roundRect(c, x, y, w, h, opt.radius ?? Math.min(h / 2, 40));
    c.fillStyle = active ? GOLD : primary ? (hover ? '#E8B781' : GOLD) : hover ? '#3A332C' : '#26211D';
    c.fill(); c.lineWidth = 3; c.strokeStyle = active || primary ? GOLD : hover ? GOLD : LINE; c.stroke();
    c.fillStyle = active || primary ? INK : opt.color || TEXT;
    c.font = `${opt.weight || 600} ${opt.size || Math.round(h * 0.42)}px ${SANS}`;
    c.textAlign = opt.align || 'center'; c.textBaseline = 'middle';
    c.fillText(label, opt.align === 'left' ? x + 24 : x + w / 2, y + h / 2 + 1);
    c.textAlign = 'left'; c.textBaseline = 'alphabetic';
    this.buttons.push({ key, x, y, w, h, onClick, hold: opt.hold });
  }
  hit(uv) {
    if (!uv) return null;
    const x = uv.x * this.W, y = (1 - uv.y) * this.H;
    return this.buttons.find((b) => x >= b.x && x <= b.x + b.w && y >= b.y && y <= b.y + b.h) || null;
  }
  setHover(key) { if (key !== this.hoverKey) { this.hoverKey = key; this.redraw(); } }
}
function labelSprite(lines, opt = {}) {
  const canvas = document.createElement('canvas'), px = opt.px || 512;
  canvas.width = px; canvas.height = Math.round(px * (opt.ratio || 0.32));
  const c = canvas.getContext('2d');
  roundRect(c, 2, 2, canvas.width - 4, canvas.height - 4, 24); c.fillStyle = 'rgba(18,16,14,0.86)'; c.fill();
  c.textAlign = 'center'; let y = canvas.height * 0.42;
  lines.forEach((l, i) => {
    c.fillStyle = i === 0 ? TEXT : GOLD;
    c.font = i === 0 ? `500 ${Math.round(canvas.height * 0.27)}px ${SERIF}` : `600 ${Math.round(canvas.height * 0.17)}px ${SANS}`;
    wrap(c, l, canvas.width / 2, y, canvas.width - 30, canvas.height * 0.3, 1); y += canvas.height * 0.34;
  });
  const tex = new THREE.CanvasTexture(canvas); tex.colorSpace = THREE.SRGBColorSpace;
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false }));
  const w = opt.width || 0.42; sprite.scale.set(w, w * (canvas.height / canvas.width), 1);
  return sprite;
}

// ---------- escena y renderizador ----------
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
window.__bobXR = () => renderer.xr.isPresenting;
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.xr.enabled = true;
renderer.xr.setReferenceSpaceType('local-floor');
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(70, window.innerWidth / window.innerHeight, 0.02, 60);
camera.position.set(0, 1.6, 0);
scene.add(new THREE.HemisphereLight(0xfff1e0, 0x2a1f17, 1.1));
const key = new THREE.DirectionalLight(0xffe2c0, 1.6); key.position.set(1.5, 4, 2); scene.add(key);
const rim = new THREE.DirectionalLight(0xb9d0ff, 0.5); rim.position.set(-3, 2, -3); scene.add(rim);

const room = new THREE.Group(); scene.add(room);
const floor = new THREE.Mesh(new THREE.CircleGeometry(7, 72), new THREE.MeshStandardMaterial({ color: 0x1d1814, roughness: 0.85 }));
floor.rotation.x = -Math.PI / 2; room.add(floor);
const ring = new THREE.Mesh(new THREE.RingGeometry(2.28, 2.31, 128), new THREE.MeshBasicMaterial({ color: 0x8a6440 }));
ring.rotation.x = -Math.PI / 2; ring.position.y = 0.002; room.add(ring);
const dome = new THREE.Mesh(new THREE.SphereGeometry(20, 32, 16), new THREE.MeshBasicMaterial({ color: 0x0e0c0a, side: THREE.BackSide }));
room.add(dome);

const stage = new THREE.Group(); scene.add(stage);   // todo lo que se recoloca con A/X
let modeGroup = new THREE.Group(); stage.add(modeGroup);
const overlayGroup = new THREE.Group(); stage.add(overlayGroup); // ficha abierta, pieza a tamaño real

let interactives = [];
function addInteractive(obj, handlers) { Object.assign(obj.userData, handlers); interactives.push(obj); return obj; }
function removeInteractives(root) {
  const set = new Set(); root.traverse((o) => set.add(o));
  interactives = interactives.filter((o) => !set.has(o));
}
function clearGroup(group) {
  removeInteractives(group);
  while (group.children.length) {
    const child = group.children[0]; group.remove(child);
    child.traverse((o) => { if (o.geometry && !o.userData.sharedGeometry) o.geometry.dispose(); });
  }
}

// ---------- sonido y vibración ----------
let audio = null;
function ensureAudio() { try { audio = audio || new (window.AudioContext || window.webkitAudioContext)(); if (audio.state === 'suspended') audio.resume(); } catch (e) { /* sin audio */ } }
function tone(freq = 880, times = 3, len = 0.22) {
  if (!audio) return;
  for (let i = 0; i < times; i++) {
    const o = audio.createOscillator(), g = audio.createGain(); o.frequency.value = freq; g.gain.value = 0.12;
    o.connect(g); g.connect(audio.destination); o.start(audio.currentTime + i * 0.33); o.stop(audio.currentTime + i * 0.33 + len);
  }
}
function haptic(strength = 0.6, ms = 80) {
  const session = renderer.xr.getSession(); if (!session) return;
  for (const src of session.inputSources) {
    const act = src.gamepad && src.gamepad.hapticActuators && src.gamepad.hapticActuators[0];
    if (act && act.pulse) act.pulse(strength, ms).catch(() => {});
  }
}

// ---------- datos ----------
let DATA = { fichas: [], obrador: { fichas: {}, estados: {} }, piezas: {} };
const geometryCache = new Map();
const imageCache = new Map();
function recipeById(id) { return DATA.fichas.find((f) => f.id === id) || (DATA.panes || []).find((f) => f.id === id) || (DATA.macarons || []).find((f) => f.id === id); }
function workshop(id) { return (DATA.obrador.fichas || {})[id] || null; }

function loadImage(url) {
  if (!imageCache.has(url)) {
    imageCache.set(url, new Promise((resolve, reject) => {
      const img = new Image(); img.onload = () => resolve(img); img.onerror = reject; img.src = url;
    }));
  }
  return imageCache.get(url);
}
async function recipeTexture(recipe) {
  if (!recipe.imagen) return null;
  const img = await loadImage(recipe.imagen.url);
  const canvas = document.createElement('canvas'); canvas.width = 512; canvas.height = 640;
  const c = canvas.getContext('2d');
  let [sx, sy, sw, sh] = recipe.imagen.recorte || [0, 0, img.naturalWidth, img.naturalHeight];
  const target = canvas.width / canvas.height;
  if (sw / sh > target) { const nw = sh * target; sx += (sw - nw) / 2; sw = nw; } else { const nh = sw / target; sy += (sh - nh) / 2; sh = nh; }
  c.drawImage(img, sx, sy, sw, sh, 0, 0, canvas.width, canvas.height);
  const tex = new THREE.CanvasTexture(canvas); tex.colorSpace = THREE.SRGBColorSpace; return tex;
}
function parseSTL(buffer) {
  const view = new DataView(buffer), count = view.getUint32(80, true);
  const pos = new Float32Array(count * 9), nor = new Float32Array(count * 9);
  for (let i = 0; i < count; i++) {
    const o = 84 + i * 50, nx = view.getFloat32(o, true), ny = view.getFloat32(o + 4, true), nz = view.getFloat32(o + 8, true);
    for (let v = 0; v < 3; v++) {
      const p = o + 12 + v * 12, k = i * 9 + v * 3;
      pos[k] = view.getFloat32(p, true); pos[k + 1] = view.getFloat32(p + 4, true); pos[k + 2] = view.getFloat32(p + 8, true);
      nor[k] = nx; nor[k + 1] = ny; nor[k + 2] = nz;
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
  g.rotateX(-Math.PI / 2); g.scale(0.001, 0.001, 0.001);   // MoldBoxer: Z arriba y milímetros
  g.computeBoundingBox(); const b = g.boundingBox, cx = (b.min.x + b.max.x) / 2, cz = (b.min.z + b.max.z) / 2;
  g.translate(-cx, -b.min.y, -cz); g.computeBoundingBox(); g.computeBoundingSphere();
  return g;
}
function pieceGeometry(carpeta) {
  const info = DATA.piezas[carpeta]; if (!info) return Promise.resolve(null);
  if (!geometryCache.has(carpeta)) {
    geometryCache.set(carpeta, fetch(info.url).then((r) => { if (!r.ok) throw new Error('STL'); return r.arrayBuffer(); }).then(parseSTL).catch(() => null));
  }
  return geometryCache.get(carpeta);
}
// Las fichas creadas con el creador traen todas las capas en el mismo beige: se deduce un color por el nombre
const FLAVOR_COLORS = [
  [/chocolate blanco/, '#F2E6CF'], [/chocolate negro|cacao|ganache/, '#4A2A1E'], [/caf[eé]/, '#6B4226'], [/frambuesa/, '#C73E5A'],
  [/cereza|hibisco/, '#9B1B30'], [/fresa/, '#D85868'], [/coral/, '#E8735A'], [/sanguina/, '#C9472E'], [/naranja/, '#E0782B'],
  [/mango|maracuy/, '#EFA231'], [/yuzu|lim[oó]n/, '#EDD34A'], [/lima|verde/, '#9DBB55'], [/pistacho/, '#93AA4F'], [/pera/, '#D8D08A'],
  [/avellana|pralin/, '#A8743F'], [/crujiente|feuilletine|sabl[eé]|streusel/, '#B98A4E'], [/almendra|biscuit|bizcocho|financier|dacquoise|joconde/, '#D9B27C'],
  [/caramelo|toffee/, '#C27A2C'], [/vainilla|nata|mousse|crema|chantilly/, '#F3E6C8'], [/glaseado|espejo/, '#E7C9A4'],
];
function capaColor(capa, i, all) {
  const uniform = all.every((c) => String(c.color).toLowerCase() === String(all[0].color).toLowerCase());
  if (!uniform && /^#[0-9a-f]{6}$/i.test(capa.color)) return capa.color;
  const name = String(capa.nombre || '').toLowerCase().normalize('NFC');
  const hit = FLAVOR_COLORS.find(([re]) => re.test(name));
  const base = new THREE.Color(hit ? hit[1] : '#E8D1BA');
  return '#' + base.offsetHSL(0, 0, (i % 2 ? -0.04 : 0.02)).getHexString();
}
function capasConColor(recipe) { const all = recipe.capas || []; return all.map((c, i) => ({ ...c, color: capaColor(c, i, all) })); }
function layerColors(recipe) {
  const list = capasConColor(recipe).map((c) => c.color).filter((c) => /^#[0-9a-f]{6}$/i.test(c));
  return list.length ? list : ['#C9915F', '#E8D2B5', '#7A4A2E'];
}
function paintByHeight(geometry, colors) {
  const g = geometry.clone(), pos = g.attributes.position, height = g.boundingBox.max.y || 1;
  const cols = new Float32Array(pos.count * 3), stops = colors.map((c) => new THREE.Color(c)), tmp = new THREE.Color();
  for (let i = 0; i < pos.count; i++) {
    const t = 1 - pos.getY(i) / height, f = t * (stops.length - 1), a = Math.floor(f), b = Math.min(stops.length - 1, a + 1);
    tmp.copy(stops[a]).lerp(stops[b], f - a); cols[i * 3] = tmp.r; cols[i * 3 + 1] = tmp.g; cols[i * 3 + 2] = tmp.b;
  }
  g.setAttribute('color', new THREE.BufferAttribute(cols, 3)); return g;
}
// Entremet esquemático: capas apiladas en proporción a sus gramos (la primera capa de la ficha queda arriba)
function layeredCake(recipe, radius = 0.13, height = 0.15) {
  const group = new THREE.Group(), layers = (recipe.capas || []).length ? capasConColor(recipe) : [{ g: 1, color: '#C9915F' }];
  const total = layers.reduce((s, l) => s + (Number(l.g) || 1), 0); let y = 0;
  [...layers].reverse().forEach((l, i, arr) => {
    const h = Math.max(0.008, height * (Number(l.g) || 1) / total), top = i === arr.length - 1;
    const mat = top ? new THREE.MeshPhysicalMaterial({ color: l.color, roughness: 0.18, clearcoat: 1, clearcoatRoughness: 0.08 })
      : new THREE.MeshStandardMaterial({ color: l.color, roughness: 0.75 });
    const m = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, h, 56), mat); m.position.y = y + h / 2; y += h; group.add(m);
  });
  return group;
}
async function pieceObject(recipe, displaySize) {
  const info = workshop(recipe.id), carpeta = info && info.molde ? info.molde.carpeta : null;
  const geometry = carpeta ? await pieceGeometry(carpeta) : null;
  if (geometry) {
    const painted = paintByHeight(geometry, layerColors(recipe));
    const mesh = new THREE.Mesh(painted, new THREE.MeshPhysicalMaterial({ vertexColors: true, roughness: 0.3, clearcoat: 0.7, clearcoatRoughness: 0.15 }));
    const size = new THREE.Vector3(); painted.boundingBox.getSize(size);
    const scale = displaySize ? displaySize / Math.max(size.x, size.y, size.z) : 1;
    mesh.scale.setScalar(scale); mesh.userData.realScale = scale; mesh.userData.fromMold = carpeta; return mesh;
  }
  const cake = layeredCake(recipe); const scale = displaySize ? displaySize / 0.26 : 0.035 / 0.13;
  cake.scale.setScalar(scale); cake.userData.realScale = scale; return cake;
}

let practice = null;
let holding = null;

// ---------- punteros: mandos, manos y ratón ----------
const raycaster = new THREE.Raycaster(); const tmpMatrix = new THREE.Matrix4();
const pointers = [];
function makePointer(controller, grip) {
  const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, 0, 0), new THREE.Vector3(0, 0, -1)]),
    new THREE.LineBasicMaterial({ color: 0xd9a36c, transparent: true, opacity: 0.8 }));
  line.scale.z = 3; controller.add(line);
  const dot = new THREE.Mesh(new THREE.SphereGeometry(0.008, 12, 8), new THREE.MeshBasicMaterial({ color: 0xffe0b8 })); dot.visible = false; scene.add(dot);
  if (grip) {
    const body = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.024, 0.11, 16), new THREE.MeshStandardMaterial({ color: 0x2b2520, roughness: 0.5 }));
    body.rotation.x = Math.PI / 2.4; grip.add(body);
  }
  const p = { controller, line, dot, hit: null, hoverObj: null, grabbed: null, source: null };
  controller.addEventListener('connected', (e) => { p.source = e.data; line.visible = e.data.targetRayMode !== 'gaze'; });
  controller.addEventListener('disconnected', () => { p.source = null; });
  controller.addEventListener('selectstart', () => { ensureAudio(); activate(p); });
  controller.addEventListener('selectend', () => { endHold(); if (p.selectGrab) { p.selectGrab = false; release(p); } });
  controller.addEventListener('squeezestart', () => grab(p));
  controller.addEventListener('squeezeend', () => release(p));
  pointers.push(p);
}
for (let i = 0; i < 2; i++) {
  const c = renderer.xr.getController(i), grip = renderer.xr.getControllerGrip(i);
  scene.add(c); scene.add(grip); makePointer(c, grip);
}
// Manos sin mandos: se dibuja cada articulación con una esfera pequeña (el navegador no pinta las manos en WebXR)
const hands = [0, 1].map((i) => { const h = renderer.xr.getHand(i); scene.add(h); return h; });
const jointGeo = new THREE.SphereGeometry(0.0075, 10, 8), tipGeo = new THREE.SphereGeometry(0.0095, 10, 8);
const jointMat = new THREE.MeshStandardMaterial({ color: 0xe8c9a6, roughness: 0.6, emissive: 0x3a2a1c });
function updateHands() {
  hands.forEach((h) => {
    if (!h.joints) return;
    for (const [name, j] of Object.entries(h.joints)) {
      if (j.userData.vis) continue;
      const m = new THREE.Mesh(name.endsWith('tip') ? tipGeo : jointGeo, jointMat); j.add(m); j.userData.vis = m;
    }
  });
}

function castFrom(p) {
  tmpMatrix.identity().extractRotation(p.controller.matrixWorld);
  raycaster.ray.origin.setFromMatrixPosition(p.controller.matrixWorld);
  raycaster.ray.direction.set(0, 0, -1).applyMatrix4(tmpMatrix);
  raycaster.camera = camera;
  return raycaster.intersectObjects(interactives.filter((o) => o.visible !== false && o !== p.grabbed), true)[0] || null;
}
function owner(obj) { while (obj && !interactives.includes(obj)) obj = obj.parent; return obj; }
function updatePointer(p, hit) {
  p.hit = hit; const target = hit ? owner(hit.object) : null;
  if (p.hoverObj !== target) {
    if (p.hoverObj) { if (p.hoverObj.userData.panel) p.hoverObj.userData.panel.setHover(null); if (p.hoverObj.userData.onHover) p.hoverObj.userData.onHover(false); }
    if (target && target.userData.onHover) target.userData.onHover(true);
    p.hoverObj = target;
  }
  if (target && target.userData.panel) { const b = target.userData.panel.hit(hit.uv); target.userData.panel.setHover(b ? b.key : null); }
  if (p.line) p.line.scale.z = hit ? hit.distance : 3;
  if (p.dot) { p.dot.visible = !!hit; if (hit) p.dot.position.copy(hit.point); }
}
function activate(p) {
  const target = p.hit ? owner(p.hit.object) : null; if (!target) return;
  if (target.userData.panel) {
    const b = target.userData.panel.hit(p.hit.uv);
    if (b) { haptic(0.35, 40); if (b.hold) startHold(b); else b.onClick(); }
    else if (target.userData.grabbable) { grab(p); p.selectGrab = !!p.grabbed; }   // pellizco o gatillo fuera de los botones: mover la ventana
    return;
  }
  if (target.userData.grabOnSelect && target.userData.grabbable) { grab(p); p.selectGrab = !!p.grabbed; return; }   // pellizco o gatillo: coger
  if (target.userData.onSelect) { haptic(0.35, 40); target.userData.onSelect(p); }
}
function buttonAt(p) {
  const target = p.hit ? owner(p.hit.object) : null;
  return target && target.userData.panel ? target.userData.panel.hit(p.hit.uv) : null;
}
function startHold(b) {
  holding = { hold: b.hold, step: practice && practice.steps ? practice.steps[practice.i] : null };
  if (b.hold.start) b.hold.start();
}
function endHold() {
  if (!holding) return;
  const h = holding; holding = null;
  if (h.hold.end) h.hold.end();
  if (practice && practice.panel) practice.panel.redraw();
}
function grab(p) {
  const target = p.hit ? owner(p.hit.object) : null;
  if (!target || !target.userData.grabbable) return;
  let held = target;
  if (target.userData.onGrab) { held = target.userData.onGrab(p); if (!held) return; }   // p. ej. la despensa entrega una copia
  p.grabbed = held; p.controller.attach(held); haptic(0.4, 50);
  const off = held.userData.holdOffset; if (off) { held.position.set(off[0], off[1], off[2]); held.quaternion.identity(); }
}
function release(p) {
  if (!p.grabbed) return;
  const held = p.grabbed; p.grabbed = null;
  if (held.userData.onDrop) { held.userData.onDrop(held, p); return; }
  (held.userData.home || overlayGroup).attach(held);
}

// Ratón en el ordenador
const mouse = { x: 0, y: 0, down: false, moved: false, yaw: 0, pitch: -0.08, lx: 0, ly: 0 };
const mousePointer = { controller: null, hit: null, hoverObj: null, line: null, dot: null };
renderer.domElement.addEventListener('pointerdown', (e) => {
  mouse.down = true; mouse.moved = false; mouse.lx = e.clientX; mouse.ly = e.clientY; ensureAudio();
  const b = buttonAt(mousePointer); mouse.holding = !!(b && b.hold); if (mouse.holding) startHold(b);
  const t = mousePointer.hoverObj;
  if (!b && t && t.userData.grabbable) {   // arrastrar una pieza con el ratón (p. ej. un ingrediente al cuenco)
    const held = t.userData.onGrab ? t.userData.onGrab(mousePointer) : t;
    if (held) {
      const wp = new THREE.Vector3(); held.getWorldPosition(wp);
      mouse.drag = { obj: held, dist: wp.distanceTo(camera.position) }; mouse.holding = true;
      const off = held.userData.holdOffset; if (off) mouse.drag.dist = Math.max(0.5, mouse.drag.dist);
    }
  }
});
renderer.domElement.addEventListener('pointermove', (e) => {
  mouse.x = (e.clientX / window.innerWidth) * 2 - 1; mouse.y = -(e.clientY / window.innerHeight) * 2 + 1;
  if (mouse.drag) {
    raycaster.setFromCamera({ x: mouse.x, y: mouse.y }, camera);
    const point = raycaster.ray.origin.clone().addScaledVector(raycaster.ray.direction, mouse.drag.dist);
    const parent = mouse.drag.obj.parent; if (parent) mouse.drag.obj.position.copy(parent.worldToLocal(point));
    return;
  }
  if (mouse.down && !mouse.holding) {
    const dx = e.clientX - mouse.lx, dy = e.clientY - mouse.ly;
    if (Math.abs(dx) + Math.abs(dy) > 3) mouse.moved = true;
    mouse.yaw -= dx * 0.004; mouse.pitch = clamp(mouse.pitch - dy * 0.004, -1.2, 1.2); mouse.lx = e.clientX; mouse.ly = e.clientY;
  }
});
renderer.domElement.addEventListener('pointerup', () => {
  if (mouse.drag) { const held = mouse.drag.obj; mouse.drag = null; if (held.userData.onDrop) held.userData.onDrop(held, mousePointer); }
  else if (mouse.holding) endHold(); else if (mouse.down && !mouse.moved) activate(mousePointer);
  mouse.down = false; mouse.holding = false;
});
window.addEventListener('keydown', (e) => { if (e.key === 'ArrowLeft') turnCarousel(1); if (e.key === 'ArrowRight') turnCarousel(-1); });

// ---------- modos ----------
const cur = { id: null, receta: null, molde: null, ficha: null };   // lo que está abierto, para compartirlo en la sala
let neuro = null, mise = null;
let mode = 'vitrina', carousel = null, carouselTarget = 0, cook = null, timers = [], timersPanel = null, workshopGame = null;
const spinning = [];

function recenter() {
  if (sala && sala.active()) { sala.seat(); return; }   // en una sala cada uno tiene su asiento
  const dir = new THREE.Vector3(); camera.getWorldDirection(dir); dir.y = 0; if (dir.lengthSq() < 1e-4) return; dir.normalize();
  const pos = new THREE.Vector3(); camera.getWorldPosition(pos);
  stage.position.set(pos.x, 0, pos.z); stage.rotation.y = Math.atan2(-dir.x, -dir.z);
}
function inFront(obj, distance = 1.0, height = 1.45) { obj.position.set(0, height, -distance); obj.rotation.set(0, 0, 0); }

function dock() {
  const panel = new Panel(0.9, 0.12, 1200);
  const items = [['vitrina', 'Vitrina'], ['moldes', 'Moldes'], ['cocina', 'Cocina'], ['taller', 'Taller'], ['obrador', 'Obrador'], ['mise', 'Mise en place'], ['neuro', 'Neuro'], ['biblioteca', 'Biblioteca'], ['salir', 'Salir']];
  if (mode === 'obrador') items.splice(8, 0, ['avatar', 'Profesor']); // mostrar u ocultar al profesor en el obrador
  panel.draw((c, pn) => {
    pn.background(60, 'rgba(18,16,14,0.92)');
    const w = (pn.W - 60) / items.length;
    items.forEach(([k, label], i) => pn.button('dock-' + k, 30 + i * w + 6, 26, w - 12, pn.H - 52, label,
      () => (k === 'salir' ? exitVR() : k === 'avatar' ? (avatarShow(!AV.show), pn.redraw()) : switchMode(k)), { active: k === 'avatar' ? AV.show : mode === k, size: items.length > 9 ? 19 : items.length > 8 ? 21 : items.length > 7 ? 26 : 30 }));
  });
  panel.mesh.position.set(0, 0.82, -0.75); panel.mesh.rotation.x = -0.6;
  addInteractive(panel.mesh, {}); return panel;
}

async function switchMode(next, options = {}) {
  profStop();
  cur.id = options.id || options.focus || null; cur.receta = null; cur.molde = null; cur.ficha = null;
  pointers.forEach((p) => { if (p.grabbed) { removeInteractives(p.grabbed); if (p.grabbed.parent) p.grabbed.parent.remove(p.grabbed); p.grabbed = null; p.selectGrab = false; } }); mouse.drag = null; neuro = null; mise = null;
  mode = next; practice = null; holding = null; AV.obj = null; PROF.thinking = false; clearGroup(modeGroup);
  scene.environment = null; renderer.shadowMap.enabled = false; renderer.toneMapping = THREE.NoToneMapping; clearGroup(overlayGroup); spinning.length = 0; carousel = null; cook = null; workshopGame = null; timersPanel = null;
  const passthrough = renderer.xr.isPresenting && renderer.xr.getSession().environmentBlendMode && renderer.xr.getSession().environmentBlendMode !== 'opaque';
  room.visible = !passthrough; scene.background = passthrough ? null : new THREE.Color(0x0e0c0a);
  const d = dock(); modeGroup.add(d.mesh);
  if (next === 'obrador' || next === 'neuro' || next === 'mise') { d.mesh.position.set(0, 1.02, -0.4); d.mesh.rotation.x = -0.75; }
  if (next === 'mise') { d.mesh.position.set(0, 0.6, -0.42); d.mesh.rotation.x = -0.95; room.visible = false; }
  if (next === 'vitrina') await buildVitrina(options.focus);
  else if (next === 'moldes') await buildMoldes();
  else if (next === 'cocina') buildCocina(options.id);
  else if (next === 'taller') buildTaller(options.id);
  else if (next === 'biblioteca') buildBiblioteca();
  else if (next === 'neuro') { neuro = createNeuro({ THREE, camera, Panel, addInteractive, removeInteractives, labelSprite, haptic, tone, T, wrap, cut, clamp, colors: { GOLD, INK, TEXT, MUTED, SANS, SERIF } }); neuro.build(modeGroup); if (!renderer.xr.isPresenting) { mouse.pitch = -0.25; mouse.yaw = 0; } }
  else if (next === 'mise') { mise = createMise({ THREE, camera, Panel, addInteractive, removeInteractives, labelSprite, haptic, tone, T, wrap, cut, clamp, token, renderer, scene, kit: { kitTextures, kitEnvironment }, colors: { GOLD, INK, TEXT, MUTED, SANS, SERIF } }); mise.build(modeGroup); if (!renderer.xr.isPresenting) { mouse.pitch = -0.22; mouse.yaw = 0; } }
  else if (next === 'obrador') { buildObrador(options.id); if (!renderer.xr.isPresenting) { mouse.pitch = -0.2; mouse.yaw = 0; } }
}

// Biblioteca: glosario y cursos de la Escuela, para consultar sin salir de las gafas
function buildBiblioteca() {
  const st = { tab: 'gloss', page: 0, sel: 0 }, per = 7, panel = new Panel(1.7, 1.0, 1700);
  const items = () => st.tab === 'gloss'
    ? (DATA.glosario || []).map((t) => ({ title: t.termino, sub: t.categoria, body: [['Definición', t.definicion], ['Función', t.funcion], ['Control', t.control]] }))
    : (DATA.cursos || []).map((k) => ({ title: k.titulo, sub: k.nivel + ' · ' + k.horas + ' h', body: [['Curso', k.descripcion], ['Lecciones', (k.lecciones || []).map((x, i) => (i + 1) + '. ' + x).join('   ')]] }));
  panel.draw((c, pn) => {
    pn.background();
    const list = items(), pages = Math.max(1, Math.ceil(list.length / per)); st.page = Math.min(st.page, pages - 1);
    c.fillStyle = GOLD; c.font = `600 28px ${SANS}`; c.fillText('PASTELERÍA 2.0 · BIBLIOTECA', 60, 70);
    [['gloss', 'Glosario'], ['escuela', 'Escuela']].forEach(([k, label], i) => pn.button('tab-' + k, 60 + i * 250, 96, 236, 64, label, () => { st.tab = k; st.page = 0; st.sel = 0; panel.redraw(); }, { active: st.tab === k, size: 28 }));
    list.slice(st.page * per, st.page * per + per).forEach((it, i) => {
      const idx = st.page * per + i;
      pn.button('it-' + idx, 60, 190 + i * 88, 620, 78, cut(it.title, 30), () => { st.sel = idx; panel.redraw(); }, { size: 28, align: 'left', radius: 18, active: st.sel === idx });
    });
    pn.button('prev', 60, 820, 250, 64, '← Anteriores', () => { st.page = Math.max(0, st.page - 1); panel.redraw(); }, { size: 26 });
    pn.button('next', 430, 820, 250, 64, 'Siguientes →', () => { st.page = Math.min(pages - 1, st.page + 1); panel.redraw(); }, { size: 26 });
    c.fillStyle = MUTED; c.font = `400 24px ${SANS}`; c.fillText((st.page + 1) + ' / ' + pages + ' · ' + list.length + ' entradas', 60, 925);
    const it = list[st.sel]; if (!it) return;
    c.fillStyle = TEXT; c.font = `400 54px ${SERIF}`; let y = wrap(c, it.title, 730, 230, pn.W - 790, 60, 2);
    c.fillStyle = GOLD; c.font = `600 24px ${SANS}`; c.fillText(String(it.sub).toUpperCase(), 730, y + 6); y += 56;
    it.body.forEach(([h, t]) => {
      if (!t) return; c.fillStyle = GOLD; c.font = `600 22px ${SANS}`; c.fillText(h.toUpperCase(), 730, y); y += 36;
      c.fillStyle = TEXT; c.font = `400 28px ${SANS}`; y = wrap(c, t, 730, y, pn.W - 790, 38, 6) + 22;
    });
  });
  inFront(panel.mesh, 1.5, 1.5); modeGroup.add(panel.mesh); addInteractive(panel.mesh, {});
  return panel;
}

// Vitrina: pedestales en círculo alrededor del usuario
async function buildVitrina(focusId) {
  const R = 2.3, list = DATA.fichas, n = list.length || 1;
  carousel = new THREE.Group(); modeGroup.add(carousel); carouselTarget = 0;
  const title = new Panel(1.6, 0.34, 1200).draw((c, pn) => {
    c.fillStyle = GOLD; c.font = `600 34px ${SANS}`; c.textAlign = 'center'; c.fillText('BOBMOULDS · PASTELERÍA 2.0', pn.W / 2, 70);
    c.fillStyle = TEXT; c.font = `400 112px ${SERIF}`; c.fillText('La colección', pn.W / 2, 190);
    c.fillStyle = MUTED; c.font = `400 34px ${SANS}`; c.fillText(n + ' creaciones · señala una para abrir su ficha · joystick para girar', pn.W / 2, 262);
  });
  title.mesh.position.set(0, 2.75, -R - 0.3); modeGroup.add(title.mesh);
  const pedestalGeo = new THREE.CylinderGeometry(0.2, 0.24, 1.0, 40), pedestalMat = new THREE.MeshStandardMaterial({ color: 0x2b2420, roughness: 0.55 });
  const goldMat = new THREE.MeshStandardMaterial({ color: 0xd9a36c, metalness: 0.8, roughness: 0.3 });
  list.forEach((recipe, i) => {
    const a = (i / n) * Math.PI * 2, slot = new THREE.Group();
    slot.position.set(Math.sin(a) * R, 0, -Math.cos(a) * R); slot.rotation.y = -a; carousel.add(slot);
    const pedestal = new THREE.Mesh(pedestalGeo, pedestalMat); pedestal.userData.sharedGeometry = true; pedestal.position.y = 0.5; slot.add(pedestal);
    const rimTop = new THREE.Mesh(new THREE.TorusGeometry(0.2, 0.006, 8, 48), goldMat); rimTop.rotation.x = Math.PI / 2; rimTop.position.y = 1.0; slot.add(rimTop);
    const info = workshop(recipe.id) || {};
    const label = labelSprite([recipe.nombre, recipe.id + ' · ' + (info.estado_texto || 'En ensayo') + (info.molde ? ' · molde ' + info.molde.carpeta : '')], { width: 0.62 });
    label.position.set(0, 0.78, 0.36); slot.add(label);
    const frame = new THREE.Mesh(new THREE.PlaneGeometry(0.56, 0.7), new THREE.MeshBasicMaterial({ color: 0x26211d }));
    frame.position.set(0, 1.78, -0.32); slot.add(frame);
    const border = new THREE.Mesh(new THREE.PlaneGeometry(0.6, 0.74), new THREE.MeshBasicMaterial({ color: new THREE.Color(STATE_COLORS[info.estado] || STATE_COLORS.ensayo) }));
    border.position.set(0, 1.78, -0.325); slot.add(border);
    recipeTexture(recipe).then((tex) => { if (tex) { frame.material.map = tex; frame.material.color.set(0xffffff); frame.material.needsUpdate = true; } }).catch(() => {});
    const holder = new THREE.Group(); holder.position.y = 1.01; slot.add(holder); spinning.push(holder);
    pieceObject(recipe, 0.3).then((obj) => holder.add(obj));
    const hitbox = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.3, 2.3, 16), new THREE.MeshBasicMaterial({ visible: false }));
    hitbox.position.y = 1.15; slot.add(hitbox);
    addInteractive(hitbox, {
      onSelect: () => openRecipe(recipe),
      onHover: (on) => { holder.scale.setScalar(on ? 1.12 : 1); rimTop.material = on ? new THREE.MeshBasicMaterial({ color: 0xffd7a8 }) : goldMat; },
    });
  });
  if (focusId) { const idx = list.findIndex((r) => r.id === focusId); if (idx >= 0) { carouselTarget = (idx / n) * Math.PI * 2; carousel.rotation.y = carouselTarget; openRecipe(list[idx]); } }
}
function turnCarousel(dir) { if (!carousel) return; const n = (mode === 'vitrina' ? DATA.fichas.length : 12) || 1; carouselTarget += dir * (Math.PI * 2) / n; }

// Ficha flotante de una creación
function openRecipe(recipe) {
  clearGroup(overlayGroup); cur.receta = recipe.id; cur.molde = null; cur.ficha = null;
  const info = workshop(recipe.id) || {}, panel = new Panel(1.25, 1.0, 1250), pairing = recipe.maridaje || {};
  panel.draw((c, pn) => {
    pn.background();
    c.fillStyle = GOLD; c.font = `600 30px ${SANS}`; c.fillText(recipe.id, 60, 80);
    const st = info.estado || 'ensayo'; roundRect(c, 200, 50, 210, 44, 22); c.fillStyle = STATE_COLORS[st]; c.fill();
    c.fillStyle = INK; c.font = `700 24px ${SANS}`; c.fillText(info.estado_texto || 'En ensayo', 222, 80);
    c.fillStyle = TEXT; c.font = `400 66px ${SERIF}`; let y = wrap(c, recipe.nombre, 60, 160, pn.W - 120, 70, 2);
    c.fillStyle = MUTED; c.font = `400 28px ${SANS}`; y = wrap(c, recipe.perfil, 60, y + 6, pn.W - 120, 38, 3);
    y += 20; c.fillStyle = GOLD; c.font = `600 24px ${SANS}`; c.fillText('SECCIÓN · DE LA SUPERFICIE A LA BASE', 60, y); y += 16;
    capasConColor(recipe).slice(0, 6).forEach((l) => {
      y += 42; c.fillStyle = l.color; roundRect(c, 60, y - 26, 34, 34, 8); c.fill();
      c.fillStyle = TEXT; c.font = `400 28px ${SANS}`; c.fillText(cut(l.nombre, 62), 110, y);
      c.fillStyle = MUTED; c.textAlign = 'right'; c.fillText(l.g + ' g', pn.W - 60, y); c.textAlign = 'left';
    });
    y += 50; c.fillStyle = MUTED; c.font = `400 26px ${SANS}`;
    y = wrap(c, 'Alérgenos previstos: ' + (recipe.alergenos_lista.join(', ') || 'por revisar'), 60, y, pn.W - 120, 34, 2);
    if (info.molde) {
      c.fillStyle = TEXT; y = wrap(c, 'Molde ' + info.molde.carpeta + (info.molde.volumen_ml != null ? ' · ' + info.molde.volumen_ml + ' ml por pieza' : '') + (info.molde.silicona_g ? ' · ' + info.molde.silicona_g + ' g de silicona' : ''), 60, y + 4, pn.W - 120, 34, 1);
    }
    if (info.ajuste) { c.fillStyle = info.ajuste.nivel === 'ok' ? '#8FD0A2' : '#F0A07A'; y = wrap(c, info.ajuste.texto + (info.ajuste.nivel === 'ok' ? ' Encaja.' : ' Revisa la dosificación.'), 60, y + 4, pn.W - 120, 34, 2); }
    if (pairing.dominantes && pairing.dominantes.length) {
      y += 14; c.fillStyle = GOLD; c.font = `600 24px ${SANS}`; c.fillText('MARIDAJE · AROMA ' + pairing.dominantes.join(' · ').toUpperCase(), 60, y + 10); y += 22;
      c.fillStyle = TEXT; c.font = `400 26px ${SANS}`;
      (pairing.motivos || []).slice(0, 2).forEach((m) => { y = wrap(c, '· ' + m, 60, y + 18, pn.W - 120, 32, 2) - 14; });
    }
    const by = pn.H - 120, bw = (pn.W - 120 - 48) / 5;
    pn.button('cook', 60, by, bw, 80, 'Cocinar', () => switchMode('cocina', { id: recipe.id }), { primary: true, size: 30 });
    pn.button('practice', 60 + (bw + 12), by, bw, 80, 'Obrador', () => switchMode('obrador', { id: recipe.id }), { size: 30 });
    pn.button('build', 60 + (bw + 12) * 2, by, bw, 80, 'Montar', () => switchMode('taller', { id: recipe.id }), { size: 30 });
    pn.button('real', 60 + (bw + 12) * 3, by, bw, 80, 'Tamaño real', () => showRealSize(recipe), { size: 30 });
    pn.button('close', 60 + (bw + 12) * 4, by, bw, 80, 'Cerrar', () => clearGroup(overlayGroup), { size: 30 });
  });
  inFront(panel.mesh, 1.15, 1.42); panel.mesh.userData.grabbable = true; panel.mesh.userData.home = overlayGroup;
  overlayGroup.add(panel.mesh); addInteractive(panel.mesh, {});
}
async function showRealSize(recipe) {
  const obj = await pieceObject(recipe, 0); const holder = new THREE.Group(); holder.add(obj);
  holder.position.set(0.55, 1.15, -0.7); overlayGroup.add(holder); spinning.push(holder);
  const box = new THREE.Box3().setFromObject(obj), size = new THREE.Vector3(); box.getSize(size);
  const hit = new THREE.Mesh(new THREE.BoxGeometry(Math.max(size.x, 0.06) * 1.3, Math.max(size.y, 0.04) * 1.3, Math.max(size.z, 0.06) * 1.3), new THREE.MeshBasicMaterial({ visible: false }));
  hit.position.y = size.y / 2; holder.add(hit);
  const note = labelSprite(['Tamaño real', 'agárrala con el botón lateral'], { width: 0.28 }); note.position.y = size.y + 0.09; holder.add(note);
  holder.userData.grabbable = true; holder.userData.home = overlayGroup;
  addInteractive(holder, { onSelect: () => { removeInteractives(holder); overlayGroup.remove(holder); } });
}

// Moldes: estanterías en semicírculo con las piezas de MoldBoxer (Pastelería) o los moldes generados en Bobmoulds
let moldesFuente = new URLSearchParams(location.search).get('fuente') === 'bobmoulds' ? 'bobmoulds' : 'pasteleria', moldesPagina = 0;
const MOLDES_POR_PAGINA = 39;
const fuenteDe = (n) => (DATA.piezas[n] && DATA.piezas[n].fuente) || 'pasteleria';
const nombreMolde = (n) => (DATA.piezas[n] && DATA.piezas[n].nombre) || n.replace(/_/g, ' ');
async function buildMoldes() {
  const todas = Object.keys(DATA.piezas), cuenta = { pasteleria: 0, bobmoulds: 0 };
  todas.forEach((n) => { cuenta[fuenteDe(n)] = (cuenta[fuenteDe(n)] || 0) + 1; });
  const lista = todas.filter((n) => fuenteDe(n) === moldesFuente)
    .sort(moldesFuente === 'bobmoulds' ? (a, b) => b.localeCompare(a) : (a, b) => a.localeCompare(b, 'es'));
  const paginas = Math.max(1, Math.ceil(lista.length / MOLDES_POR_PAGINA)); moldesPagina = Math.min(moldesPagina, paginas - 1);
  const names = lista.slice(moldesPagina * MOLDES_POR_PAGINA, (moldesPagina + 1) * MOLDES_POR_PAGINA);
  const selector = new Panel(1.1, 0.16, 1100).draw((c, pn) => {
    const bw = 300;
    pn.button('f-p', 20, 20, bw, 120, 'Pastelería (' + cuenta.pasteleria + ')', () => { moldesFuente = 'pasteleria'; moldesPagina = 0; switchMode('moldes'); }, { primary: moldesFuente === 'pasteleria', size: 34 });
    pn.button('f-b', 40 + bw, 20, bw, 120, 'Bobmoulds (' + cuenta.bobmoulds + ')', () => { moldesFuente = 'bobmoulds'; moldesPagina = 0; switchMode('moldes'); }, { primary: moldesFuente === 'bobmoulds', size: 34 });
    if (paginas > 1) {
      pn.button('pg-a', 60 + 2 * bw, 20, 200, 120, '← ' + (moldesPagina + 1) + '/' + paginas, () => { moldesPagina = (moldesPagina + paginas - 1) % paginas; switchMode('moldes'); }, { size: 32 });
      pn.button('pg-s', 280 + 2 * bw, 20, 180, 120, 'Más →', () => { moldesPagina = (moldesPagina + 1) % paginas; switchMode('moldes'); }, { size: 32 });
    }
  });
  selector.mesh.position.set(0, 2.72, -2.0); modeGroup.add(selector.mesh); addInteractive(selector.mesh, {});
  const perRow = 13, R = 1.9, rows = [0.95, 1.4, 1.85];
  carousel = new THREE.Group(); modeGroup.add(carousel); carouselTarget = 0;
  const shelfMat = new THREE.MeshStandardMaterial({ color: 0x3a2e25, roughness: 0.6 });
  rows.forEach((y) => {
    const shelf = new THREE.Mesh(new THREE.CylinderGeometry(R + 0.18, R + 0.18, 0.03, 64, 1, true, -Math.PI * 0.62, Math.PI * 1.24), shelfMat);
    shelf.position.y = y - 0.02; shelf.rotation.y = Math.PI; carousel.add(shelf);
    const top = new THREE.Mesh(new THREE.RingGeometry(R - 0.16, R + 0.18, 64, 1, Math.PI * 0.5 - Math.PI * 0.62, Math.PI * 1.24), shelfMat);
    top.rotation.x = -Math.PI / 2; top.position.y = y - 0.005; carousel.add(top);
  });
  const silicone = new THREE.MeshPhysicalMaterial({ color: 0xece6dc, roughness: 0.45, transmission: 0.0, clearcoat: 0.3 });
  const linked = {}; Object.entries(DATA.obrador.fichas || {}).forEach(([id, f]) => { if (f.molde) linked[f.molde.carpeta] = id; });
  setLoading('Cargando ' + names.length + ' piezas…'); let loaded = 0;
  names.forEach((name, i) => {
    const row = Math.floor(i / perRow), col = i % perRow, count = Math.min(perRow, names.length - row * perRow);
    const a = ((col - (count - 1) / 2) / perRow) * Math.PI * 1.15;
    const slot = new THREE.Group(); slot.position.set(Math.sin(a) * R, rows[row] ?? 2.3, -Math.cos(a) * R); slot.rotation.y = -a; carousel.add(slot);
    const info = DATA.piezas[name];
    const label = labelSprite([cut(nombreMolde(name), 34), info.fuente === 'bobmoulds' ? (info.tipo === 'molde' ? 'molde' + (info.silicona_g ? ' · ' + info.silicona_g + ' g silicona' : '') : 'piezas') : (info.volumen_ml != null ? info.volumen_ml + ' ml' : '') + (linked[name] ? ' · ' + linked[name] : '')], { width: 0.24 });
    label.position.set(0, 0.03, 0.12); slot.add(label);
    const holder = new THREE.Group(); holder.position.y = 0.06; slot.add(holder); spinning.push(holder);
    const hit = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.22, 0.2), new THREE.MeshBasicMaterial({ visible: false })); hit.position.y = 0.12; slot.add(hit);
    pieceGeometry(name).then((g) => {
      loaded++; setLoading(loaded < names.length ? 'Cargando piezas ' + loaded + ' / ' + names.length : '');
      if (!g || mode !== 'moldes') return;
      const size = new THREE.Vector3(); g.boundingBox.getSize(size);
      const mesh = new THREE.Mesh(g, silicone); mesh.userData.sharedGeometry = true; mesh.scale.setScalar(0.17 / Math.max(size.x, size.y, size.z)); holder.add(mesh);
    });
    addInteractive(hit, { onSelect: () => openMold(name, linked[name]), onHover: (on) => holder.scale.setScalar(on ? 1.2 : 1) });
  });
  const title = new Panel(1.4, 0.24, 1200).draw((c, pn) => {
    c.textAlign = 'center'; c.fillStyle = TEXT; c.font = `400 96px ${SERIF}`; c.fillText('Taller de moldes', pn.W / 2, 110);
    c.fillStyle = MUTED; c.font = `400 32px ${SANS}`; c.fillText(moldesFuente === 'bobmoulds' ? lista.length + ' moldes creados en Bobmoulds · señala uno para ver sus datos' : lista.length + ' piezas de tu carpeta de MoldBoxer · señala una para ver sus datos', pn.W / 2, 175);
  });
  title.mesh.position.set(0, 2.45, -R - 0.1); modeGroup.add(title.mesh);
}
function openMold(name, recipeId) {
  clearGroup(overlayGroup); cur.molde = name; cur.ficha = recipeId || null; cur.receta = null;
  const info = DATA.piezas[name], mold = (DATA.obrador.moldes || []).find((m) => m.carpeta === name) || {};
  const panel = new Panel(0.95, 0.6, 1000).draw((c, pn) => {
    pn.background();
    c.fillStyle = GOLD; c.font = `600 26px ${SANS}`; c.fillText('MOLDE', 50, 70);
    c.fillStyle = TEXT; c.font = `400 58px ${SERIF}`; let y = wrap(c, nombreMolde(name), 50, 140, pn.W - 100, 62, 2);
    c.font = `400 30px ${SANS}`; c.fillStyle = TEXT;
    const rows = info.fuente === 'bobmoulds' ? [['Origen', 'Bobmoulds · pedido ' + String(info.pedido || '').slice(0, 15)], ['Medidas', info.medidas_mm ? info.medidas_mm.join(' × ') + ' mm' : '—'],
      ['Silicona', info.silicona_g ? info.silicona_g + ' g' : (info.tipo === 'piezas' ? 'sin molde exportado (se ven las piezas)' : '—')],
      ['Cavidades', info.cavidades != null ? String(info.cavidades) : '—']] : [['Volumen de la pieza', info.volumen_ml != null ? info.volumen_ml + ' ml' : '—'], ['Medidas', info.medidas_mm ? info.medidas_mm.join(' × ') + ' mm' : '—'],
      ['Silicona', mold.silicona_g ? mold.silicona_g + ' g · ' + mold.coste_silicona.toLocaleString('es-ES', { style: 'currency', currency: 'EUR' }) : 'sin dato en el archivo'],
      ['Ficha vinculada', recipeId || 'ninguna']];
    rows.forEach(([k, v]) => { y += 46; c.fillStyle = MUTED; c.fillText(k, 50, y); c.fillStyle = TEXT; c.textAlign = 'right'; c.fillText(v, pn.W - 50, y); c.textAlign = 'left'; });
    const by = pn.H - 110, bw = (pn.W - 112) / 2;
    if (recipeId) pn.button('see', 50, by, bw, 76, 'Ver la ficha', () => switchMode('vitrina', { focus: recipeId }), { primary: true });
    pn.button('close', recipeId ? 62 + bw : 50, by, recipeId ? bw : pn.W - 100, 76, 'Cerrar', () => clearGroup(overlayGroup));
  });
  inFront(panel.mesh, 1.0, 1.35); panel.mesh.userData.grabbable = true; panel.mesh.userData.home = overlayGroup;
  overlayGroup.add(panel.mesh); addInteractive(panel.mesh, {});
}

// Cocina: la ficha paso a paso flotando, con temporizadores
function chooser(title, onPick) {
  const list = mode === 'obrador' ? DATA.fichas.concat(DATA.panes || [], DATA.macarons || []) : DATA.fichas, panel = new Panel(1.2, 0.86, 1200); let page = 0; const per = 12;
  panel.draw((c, pn) => {
    pn.background();
    c.fillStyle = GOLD; c.font = `600 28px ${SANS}`; c.fillText(title.toUpperCase(), 60, 80);
    c.fillStyle = TEXT; c.font = `400 56px ${SERIF}`; c.fillText('Elige una creación', 60, 150);
    const items = list.slice(page * per, page * per + per), bw = (pn.W - 120 - 24) / 3;
    items.forEach((r, i) => {
      const col = i % 3, row = Math.floor(i / 3);
      pn.button('pick-' + r.id, 60 + col * (bw + 12), 190 + row * 116, bw, 100, r.id + ' · ' + cut(r.nombre, 22), () => onPick(r.id), { size: 28, align: 'left', radius: 18 });
    });
    if (list.length > per) {
      pn.button('prev', 60, pn.H - 100, 220, 70, '← Anteriores', () => { page = Math.max(0, page - 1); panel.redraw(); }, { size: 28 });
      pn.button('next', pn.W - 280, pn.H - 100, 220, 70, 'Siguientes →', () => { page = Math.min(Math.ceil(list.length / per) - 1, page + 1); panel.redraw(); }, { size: 28 });
    }
  });
  inFront(panel.mesh, 1.1, 1.4); modeGroup.add(panel.mesh); addInteractive(panel.mesh, {});
  return panel;
}
function cookSteps(recipe) {
  const steps = [{ type: 'intro' }];
  recipe.componentes.forEach((comp, i) => {
    steps.push({ type: 'pesar', comp, i });
    const parts = sentences(comp.proceso);
    for (let k = 0; k < parts.length; k += 4) steps.push({ type: 'proceso', comp, i, lines: parts.slice(k, k + 4), part: k / 4 + 1, parts: Math.ceil(parts.length / 4) });
  });
  const mont = sentences(recipe.montaje);
  for (let k = 0; k < mont.length; k += 4) steps.push({ type: 'montaje', lines: mont.slice(k, k + 4), part: k / 4 + 1, parts: Math.ceil(mont.length / 4) });
  steps.push({ type: 'cierre' });
  return steps;
}
function buildCocina(id) {
  if (!id) { chooser('Modo cocina', (pick) => switchMode('cocina', { id: pick })); return; }
  const recipe = recipeById(id); if (!recipe) return;
  cook = { recipe, steps: cookSteps(recipe), i: 0, pieces: recipe.unidades, checks: {}, message: '' };
  const panel = new Panel(1.15, 0.82, 1250); cook.panel = panel;
  panel.draw(drawCook);
  inFront(panel.mesh, 0.95, 1.45); panel.mesh.userData.grabbable = true; panel.mesh.userData.home = modeGroup;
  modeGroup.add(panel.mesh); addInteractive(panel.mesh, {});
  timersPanel = new Panel(0.42, 0.62, 520); timersPanel.draw(drawTimers);
  timersPanel.mesh.position.set(0.86, 1.45, -0.78); timersPanel.mesh.rotation.y = -0.45;
  timersPanel.mesh.userData.grabbable = true; timersPanel.mesh.userData.home = modeGroup;
  modeGroup.add(timersPanel.mesh); addInteractive(timersPanel.mesh, {});
}
function drawCook(c, pn) {
  const { recipe, steps } = cook, step = steps[cook.i], f = cook.pieces / recipe.unidades, info = workshop(recipe.id) || {};
  pn.background();
  c.fillStyle = GOLD; c.font = `600 26px ${SANS}`; c.fillText(`COCINA · ${recipe.id} · ${cook.pieces} PIEZAS · PASO ${cook.i + 1} DE ${steps.length}`, 56, 70);
  c.fillStyle = '#26211D'; c.fillRect(56, 88, pn.W - 112, 8); c.fillStyle = GOLD; c.fillRect(56, 88, (pn.W - 112) * (cook.i + 1) / steps.length, 8);
  const title = (t) => { c.fillStyle = TEXT; c.font = `400 54px ${SERIF}`; return wrap(c, t, 56, 168, pn.W - 112, 58, 2); };
  let y;
  if (step.type === 'intro') {
    y = title(recipe.nombre);
    c.fillStyle = MUTED; c.font = `400 30px ${SANS}`; y = wrap(c, 'Piezas para este lote (la ficha base es de ' + recipe.unidades + '):', 56, y + 10, pn.W - 112, 38);
    pn.button('minus', 56, y + 6, 96, 96, '−', () => { cook.pieces = Math.max(1, cook.pieces - 1); pn.redraw(); }, { size: 56 });
    c.fillStyle = TEXT; c.font = `400 86px ${SERIF}`; c.textAlign = 'center'; c.fillText(String(cook.pieces), 240, y + 86); c.textAlign = 'left';
    pn.button('plus', 330, y + 6, 96, 96, '+', () => { cook.pieces = Math.min(500, cook.pieces + 1); pn.redraw(); }, { size: 56 });
    pn.button('x2', 460, y + 18, 120, 72, '×2', () => { cook.pieces = recipe.unidades * 2; pn.redraw(); }, { size: 30 });
    y += 140; c.fillStyle = TEXT; c.font = `400 30px ${SANS}`;
    recipe.componentes.forEach((comp, i) => { y += 40; c.fillStyle = GOLD; c.fillText(String(i + 1).padStart(2, '0'), 56, y); c.fillStyle = TEXT; c.fillText(cut(comp.nombre, 70), 110, y); });
    y += 52; c.fillStyle = MUTED; c.font = `400 28px ${SANS}`; y = wrap(c, 'Alérgenos: ' + (recipe.alergenos_lista.join(', ') || 'por revisar'), 56, y, pn.W - 112, 36, 1);
    if (info.ajuste) { c.fillStyle = info.ajuste.nivel === 'ok' ? '#8FD0A2' : '#F0A07A'; wrap(c, info.ajuste.texto, 56, y + 2, pn.W - 112, 36, 2); }
  } else if (step.type === 'pesar') {
    y = title('Pesar · ' + step.comp.nombre);
    const rows = step.comp.ingredientes, h = rows.length > 9 ? Math.max(40, Math.floor(470 / rows.length)) : 54;
    c.fillStyle = MUTED; c.font = `400 26px ${SANS}`; c.fillText('Toca cada ingrediente cuando lo tengas pesado.', 56, y + 4); y += 24;
    rows.forEach(([name, g], j) => {
      const keyName = cook.i + '|' + j + '|' + cook.pieces, done = !!cook.checks[keyName];
      pn.button('ing-' + j, 56, y, pn.W - 112, h - 6, (done ? '✓  ' : '○  ') + cut(name, 54) + '  ·  ' + fmt(g * f) + ' g',
        () => { cook.checks[keyName] = !done; pn.redraw(); }, { align: 'left', size: Math.round(h * 0.48), radius: 14, color: done ? MUTED : TEXT });
      y += h;
    });
    c.fillStyle = MUTED; c.font = `400 26px ${SANS}`;
    c.fillText('Total ' + fmt(rows.reduce((s, r) => s + r[1], 0) * f) + ' g · se dosifican ' + fmt(step.comp.uso_g * f) + ' g en ' + cook.pieces + ' piezas', 56, y + 30);
  } else if (step.type === 'proceso' || step.type === 'montaje') {
    y = title((step.type === 'proceso' ? step.comp.nombre : 'Montaje') + (step.parts > 1 ? ` (${step.part}/${step.parts})` : ''));
    c.font = `400 33px ${SANS}`;
    step.lines.forEach((line, j) => {
      const keyName = 'p' + cook.i + '|' + j, done = !!cook.checks[keyName];
      c.fillStyle = done ? MUTED : TEXT; const top = y + 8;
      c.fillStyle = GOLD; c.font = `400 40px ${SERIF}`; c.fillText(String(j + 1), 60, top + 38);
      c.fillStyle = done ? '#6f655a' : TEXT; c.font = `400 33px ${SANS}`; y = wrap(c, line, 110, top + 36, pn.W - 170, 42, 4);
      pn.buttons.push({ key: 'line-' + j, x: 56, y: top, w: pn.W - 112, h: y - top, onClick: () => { cook.checks[keyName] = !done; pn.redraw(); } });
      y += 6;
    });
    const found = timesIn(step.lines.join(' ')).slice(0, 4);
    found.forEach((t, k) => pn.button('timer-' + k, 56 + k * 270, pn.H - 222, 256, 78, '⏱ ' + t.label, () => startTimer(t.secs, t.label, recipe.nombre), { size: 30 }));
  } else {
    y = title('Cierre del lote');
    c.fillStyle = MUTED; c.font = `400 30px ${SANS}`; y = wrap(c, 'Aceptación sensorial: ' + recipe.control, 56, y + 8, pn.W - 112, 40, 6);
    if (token && token.indexOf('__') !== 0) {
      c.fillStyle = TEXT; c.fillText('Marca cómo ha quedado la ficha:', 56, y + 20);
      ['ensayo', 'probada', 'liberada'].forEach((k, i) => pn.button('st-' + k, 56 + i * 300, y + 50, 280, 84, (DATA.obrador.estados || {})[k] || k, () => saveState(recipe.id, k), { active: (info.estado || 'ensayo') === k }));
    }
    if (cook.message) { c.fillStyle = '#8FD0A2'; c.fillText(cook.message, 56, pn.H - 170); }
  }
  const by = pn.H - 116;
  pn.button('prev', 56, by, 300, 86, '← Anterior', () => { if (cook.i > 0) { cook.i--; pn.redraw(); } }, { color: cook.i === 0 ? '#5e554c' : TEXT });
  pn.button('list', pn.W / 2 - 130, by, 260, 86, 'Otra receta', () => switchMode('cocina'), { size: 30 });
  pn.button('next', pn.W - 356, by, 300, 86, cook.i === steps.length - 1 ? 'Terminar' : 'Siguiente →', () => {
    if (cook.i < steps.length - 1) { cook.i++; pn.redraw(); } else switchMode('vitrina', { focus: recipe.id });
  }, { primary: true });
}
function saveState(id, estado) {
  fetch('/api/obrador/estado', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Bobmoulds-Token': token }, body: JSON.stringify({ id, estado, nota: 'Lote trabajado con el modo cocina VR (' + (cook ? cook.pieces : '') + ' piezas).' }) })
    .then((r) => r.json().then((j) => { if (!r.ok) throw new Error(j.error || 'No se pudo guardar'); return j; }))
    .then((j) => { DATA.obrador.fichas[id] = j.ficha; if (cook) { cook.message = 'Guardado: ' + j.ficha.estado_texto; cook.panel.redraw(); } haptic(0.5, 120); })
    .catch((e) => { if (cook) { cook.message = e.message; cook.panel.redraw(); } });
}
function startTimer(secs, label, owner) { ensureAudio(); timers.push({ secs, label, owner, end: performance.now() + secs * 1000, done: false }); if (timersPanel) timersPanel.redraw(); }
function drawTimers(c, pn) {
  pn.background(30);
  c.fillStyle = GOLD; c.font = `600 26px ${SANS}`; c.fillText('TEMPORIZADORES', 34, 60);
  if (!timers.length) { c.fillStyle = MUTED; c.font = `400 26px ${SANS}`; wrap(c, 'Pulsa un tiempo del paso para empezar a contar.', 34, 120, pn.W - 68, 34); return; }
  let y = 90;
  timers.slice(0, 5).forEach((t, i) => {
    const left = (t.end - performance.now()) / 1000;
    roundRect(c, 24, y, pn.W - 48, 120, 18); c.fillStyle = t.done ? GOLD : '#26211D'; c.fill();
    c.fillStyle = t.done ? INK : MUTED; c.font = `400 22px ${SANS}`; c.fillText(t.label, 44, y + 36);
    c.fillStyle = t.done ? INK : TEXT; c.font = `400 54px ${SERIF}`; c.fillText(t.done ? '¡Listo!' : clock(left), 44, y + 96);
    pn.button('rm-' + i, pn.W - 120, y + 30, 76, 60, '×', () => { timers.splice(i, 1); pn.redraw(); }, { size: 36 });
    y += 134;
  });
}

// Taller: montar la sección en el orden de la ficha
function buildTaller(id) {
  if (!id) { chooser('Taller de montaje', (pick) => switchMode('taller', { id: pick })); return; }
  const recipe = recipeById(id); if (!recipe) return;
  const layers = (recipe.capas || []).length ? capasConColor(recipe) : [{ nombre: 'Pieza', g: 1, color: '#C9915F' }];
  const game = workshopGame = { recipe, layers, next: 0, errors: 0, start: performance.now(), done: false, tokens: [] };
  const table = new THREE.Mesh(new THREE.BoxGeometry(1.3, 0.05, 0.62), new THREE.MeshStandardMaterial({ color: 0x4a3426, roughness: 0.7 }));
  table.position.set(0, 0.86, -0.72); modeGroup.add(table);
  const legs = new THREE.Mesh(new THREE.BoxGeometry(1.2, 0.84, 0.5), new THREE.MeshStandardMaterial({ color: 0x2a201a })); legs.position.set(0, 0.42, -0.72); modeGroup.add(legs);
  const mold = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.2, 48, 1, true), new THREE.MeshPhysicalMaterial({ color: 0xf0ebe3, transparent: true, opacity: 0.35, side: THREE.DoubleSide, roughness: 0.3 }));
  mold.position.set(0, 0.985, -0.82); modeGroup.add(mold);
  const base = new THREE.Mesh(new THREE.CircleGeometry(0.11, 48), new THREE.MeshStandardMaterial({ color: 0xe9e2d8 })); base.rotation.x = -Math.PI / 2; base.position.set(0, 0.887, -0.82); modeGroup.add(base);
  game.stackY = 0.888; game.total = layers.reduce((s, l) => s + (Number(l.g) || 1), 0);
  const order = layers.map((l, i) => i).sort(() => Math.random() - 0.5);
  order.forEach((idx, k) => {
    const l = layers[idx], spacing = Math.min(0.15, 1.1 / order.length);
    const token3d = new THREE.Group(); token3d.position.set((k - (order.length - 1) / 2) * spacing, 0.886, -0.55);
    const disc = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.025, 32), new THREE.MeshStandardMaterial({ color: l.color, roughness: 0.5 }));
    disc.position.y = 0.0125; token3d.add(disc);
    const label = labelSprite([cut(String(l.nombre).split(/[,(]/)[0], 30), l.g + ' g'], { width: 0.16 }); label.position.y = k % 2 ? 0.17 : 0.09; token3d.add(label);
    modeGroup.add(token3d); game.tokens.push(token3d);
    addInteractive(token3d, {
      onSelect: () => placeLayer(idx, token3d, disc),
      onHover: (on) => { disc.scale.setScalar(on ? 1.15 : 1); },
    });
  });
  game.panel = new Panel(1.2, 0.42, 1200); game.panel.draw(drawTaller);
  game.panel.mesh.position.set(0, 1.62, -1.0); modeGroup.add(game.panel.mesh); addInteractive(game.panel.mesh, {});
}
function placeLayer(idx, token3d, disc) {
  const game = workshopGame; if (!game || game.done) return;
  if (idx !== game.next) {
    game.errors++; haptic(1.0, 220); tone(220, 1, 0.25);
    disc.material.emissive = new THREE.Color(0x661a00); setTimeout(() => { disc.material.emissive = new THREE.Color(0x000000); }, 450);
    game.hint = 'Esa no toca todavía. El molde está boca abajo: entra primero la superficie.'; game.panel.redraw(); return;
  }
  haptic(0.5, 70); tone(660 + idx * 60, 1, 0.12);
  const l = game.layers[idx], h = Math.max(0.01, 0.18 * (Number(l.g) || 1) / game.total);
  const slab = new THREE.Mesh(new THREE.CylinderGeometry(0.108, 0.108, h, 48), new THREE.MeshStandardMaterial({ color: l.color, roughness: 0.6 }));
  slab.position.set(0, game.stackY + h / 2, -0.82); game.stackY += h; modeGroup.add(slab);
  removeInteractives(token3d); modeGroup.remove(token3d);
  game.next++; game.hint = '';
  if (game.next >= game.layers.length) { game.done = true; game.time = (performance.now() - game.start) / 1000; tone(880, 3, 0.18); haptic(0.8, 300); }
  game.panel.redraw();
}
function drawTaller(c, pn) {
  const game = workshopGame; pn.background();
  c.fillStyle = GOLD; c.font = `600 26px ${SANS}`; c.fillText('TALLER DE MONTAJE · ' + game.recipe.id, 50, 64);
  c.fillStyle = TEXT; c.font = `400 50px ${SERIF}`; c.fillText(cut(game.recipe.nombre, 38), 50, 126);
  if (!game.done) {
    c.fillStyle = MUTED; c.font = `400 28px ${SANS}`;
    wrap(c, game.hint || 'Toca las capas de la mesa en el orden en que entran al molde (boca abajo: de la superficie a la base).', 50, 180, pn.W - 100, 36, 2);
    c.fillStyle = TEXT; c.fillText(`Capas colocadas: ${game.next} de ${game.layers.length}   ·   Errores: ${game.errors}`, 50, 290);
    pn.button('restart', pn.W - 330, pn.H - 110, 280, 72, 'Empezar de nuevo', () => switchMode('taller', { id: game.recipe.id }), { size: 28 });
  } else {
    const stars = game.errors === 0 ? '★★★' : game.errors <= 2 ? '★★☆' : '★☆☆';
    c.fillStyle = GOLD; c.font = `400 60px ${SERIF}`; c.fillText(stars + '  ¡Pieza montada!', 50, 210);
    c.fillStyle = TEXT; c.font = `400 30px ${SANS}`; c.fillText(`${game.errors} errores · ${Math.round(game.time)} s`, 50, 262);
    const why = ((game.recipe.maridaje || {}).motivos || [])[0];
    if (why) { c.fillStyle = MUTED; c.font = `400 24px ${SANS}`; wrap(c, 'Por qué funciona: ' + why, 50, 300, pn.W - 100, 30, 1); }
    pn.button('again', 50, pn.H - 110, 280, 72, 'Repetir', () => switchMode('taller', { id: game.recipe.id }), { size: 28 });
    pn.button('other', 350, pn.H - 110, 280, 72, 'Otra pieza', () => switchMode('taller'), { size: 28 });
    pn.button('cook', 650, pn.H - 110, 330, 72, 'Cocinarla', () => switchMode('cocina', { id: game.recipe.id }), { primary: true, size: 28 });
  }
}

// ---------- obrador virtual: práctica guiada de las elaboraciones ----------
// Cada elaboración de la ficha se convierte en pasos jugables: pesar con báscula, calentar a la
// temperatura de la ficha, montar, emulsionar, hornear y enfriar al punto de aplicación. El montaje
// añade dosificar en el molde, colocar el inserto, congelar y glasear. Cada paso puntúa y explica el error.

const WEIGH_HELP = [
  [/gelatin|agar|pectin|kappa|gellan|goma/, 'Gelificante: un exceso deja la textura gomosa o rígida; un defecto no cuaja y la pieza se deforma al desmoldar.'],
  [/azucar|glucosa|miel|condensada|dextrosa|invertido|isomalt/, 'Azúcares: un exceso empalaga y ablanda el congelado; un defecto quita brillo, cuerpo y conservación.'],
  [/mantequilla|nata|chocolate|cobertura|manteca|aceite|praline|pasta de/, 'Grasa: un exceso hace la capa pesada y puede cortar la emulsión; un defecto la deja menos cremosa y con menos sabor.'],
  [/huevo|yema|clara/, 'Huevo: un exceso endurece y da sabor a huevo; un defecto no liga ni da estructura.'],
  [/harina|almidon|maicena|fecula|cacao en polvo|almendra en polvo|harina de almendra/, 'Secos: un exceso deja la masa seca o pastosa; un defecto no se sostiene y se hunde.'],
  [/pure|zumo|fruta|leche|agua|cafe/, 'Líquidos y fruta: un exceso añade agua y debilita el cuajado; un defecto apaga el sabor y espesa de más.'],
  [/sal|vainilla|ralladura|especia|canela|aroma/, 'Aromáticos: un exceso domina la pieza; un defecto la deja plana.'],
];
const WHIP_STAGES = [[0, 30, 'Líquida'], [30, 55, 'Semimontada'], [55, 82, 'Montada firme'], [82, 101, 'Cortada']];

function plainJS(v) { return String(v).toLocaleLowerCase('es').normalize('NFD').replace(/[̀-ͯ]/g, ''); }
function weighHelp(name) { const n = plainJS(name); const hit = WEIGH_HELP.find(([re]) => re.test(n)); return hit ? hit[1] : 'Una desviación cambia el equilibrio de la fórmula: pesa siempre en gramos.'; }
function heatHelp(target, value) {
  const over = value > target;
  if (target >= 100) return over ? 'Te has pasado: el almíbar se concentra de más, cristaliza o empieza a caramelizar.' : 'Te has quedado corto: el almíbar no tiene la concentración y el merengue o la pasta quedan inestables.';
  if (target >= 75) return over ? 'Por encima de unos 85 °C la yema cuaja: la crema se vuelve granulosa.' : 'Te has quedado corto: no espesa ni llega a pasteurizar.';
  if (target >= 40) return over ? 'Demasiado caliente: el chocolate se puede quemar o la gelatina pierde fuerza y la mezcla funde lo que toca.' : 'Demasiado frío: no se disuelven bien gelatina y chocolate y aparecen grumos.';
  return over ? 'Demasiado caliente para aplicar: queda líquido y fino, resbala y deja transparencias.' : 'Demasiado frío: queda espeso, con marcas y capa gruesa.';
}

function parsePhases(text) {
  const t = String(text), out = []; let m;
  const heat = /(calentar|cocer|cocinar|llevar|hervir|cuajar|espesar|fundir|derretir)[^.;]{0,70}?(\d{2,3})\s*°\s?C/gi;
  while ((m = heat.exec(t))) out.push({ type: 'calentar', target: Number(m[2]), idx: m.index });
  const cool = /(aplicar|verter|templar|enfriar|atemperar|utilizar|usar|incorporar|dosificar|glasear)[^.;]{0,50}?a\s*(\d{2})(?:\s*[–-]\s*(\d{2}))?\s*°\s?C/gi;
  while ((m = cool.exec(t))) { const lo = Number(m[2]), hi = Number(m[3] || m[2]); if (lo < 70) out.push({ type: 'enfriar', lo, hi, idx: m.index }); }
  const bake = /hornear[^.;]{0,60}?(\d{3})\s*°\s?C[^.;]{0,60}?(\d{1,2})(?:\s*[–-]\s*(\d{1,2}))?\s*min/i;
  if ((m = bake.exec(t))) out.push({ type: 'hornear', temp: Number(m[1]), tmin: Number(m[2]), tmax: Number(m[3] || m[2]), idx: m.index });
  const semi = /semimont/i.exec(t), mont = /\bmont(ar|ada|ado|ad)\b|merengue|batir hasta/i.exec(t);
  if (semi) out.push({ type: 'montar', goal: 'Semimontada', idx: semi.index });
  else if (mont) out.push({ type: 'montar', goal: 'Montada firme', idx: mont.index });
  const emu = /emulsion/i.exec(t);
  if (emu) out.push({ type: 'emulsionar', idx: emu.index });
  const seen = new Set();
  return out.sort((a, b) => a.idx - b.idx).filter((s) => { const k = s.type + (s.target || s.lo || ''); if (seen.has(k)) return false; seen.add(k); return true; }).slice(0, 5);
}

function practiceSteps(recipe, which) {
  if (recipe.pan) return breadSteps(recipe, which);
  if (which === 'montaje') {
    const mont = recipe.montaje || '', steps = [];
    const level = /dos tercios|2\/3/i.test(mont) ? 0.66 : /un tercio|1\/3|tercio/i.test(mont) ? 0.33 : /mitad/i.test(mont) ? 0.5 : 0.8;
    steps.push({ type: 'dosificar', level, label: level < 0.5 ? 'Dosifica la mousse hasta ' + (level === 0.33 ? 'un tercio' : 'la mitad') + ' del molde' : 'Dosifica la mousse en el molde' });
    steps.push({ type: 'insertar' });
    steps.push({ type: 'dosificar', level: 0.92, label: 'Cubre el inserto y enrasa casi hasta el borde' });
    const hours = /(\d{1,2})(?:\s*[–-]\s*(\d{1,2}))?\s*horas?/i.exec(mont);
    steps.push({ type: 'congelar', hmin: hours ? Number(hours[1]) : 8, hmax: hours ? Number(hours[2] || hours[1]) : 12 });
    const glaze = recipe.componentes.find((c) => /glase|espejo/i.test(c.nombre + ' ' + c.proceso));
    if (glaze) {
      const app = parsePhases(glaze.proceso).find((s) => s.type === 'enfriar');
      steps.push({ type: 'enfriar', lo: app ? app.lo : 30, hi: app ? app.hi : 32, glaze: true });
    }
    return steps;
  }
  const comp = recipe.componentes[which];
  const steps = comp.ingredientes.map(([name, g]) => ({ type: 'pesar', name, target: Number(g) }));
  return steps.concat(parsePhases(comp.proceso));
}



// ---------- panadería en el obrador: pasos propios del pan (amasar y decisiones de oficio) ----------
// Las opciones correctas salen siempre de la ficha de pan (TMD, tiempos, horno, greñado); el resto son errores típicos.
const KNEAD_STAGES = [[0, 35, 'Masa desligada'], [35, 62, 'Gluten en desarrollo'], [62, 85, 'Velo fino'], [85, 101, 'Sobreamasada']];
const range = (r, unit) => (r[0] === r[1] ? r[0] : r[0] + '–' + r[1]) + ' ' + unit;
function choice(title, right, wrong, ok, bad, station) {
  const opts = shuffle([right].concat(wrong.filter((w) => w !== right)).slice(0, 4));
  return { type: 'elegir', title, right, opts, ok, bad, station };
}
function waterFor(pan) {
  // Mismo cálculo que la calculadora: harina 20 °C, ambiente 22 °C, fricción 12 °C (+ prefermento a 20 °C)
  const tmd = (pan.tmd[0] + pan.tmd[1]) / 2, n = pan.prefermento ? 4 : 3, sum = 20 + 22 + 12 + (pan.prefermento ? 20 : 0);
  return Math.round(tmd * n - sum);
}
function breadSteps(recipe, which) {
  const pan = recipe.pan, steps = [];
  if (which === 'montaje') {
    const fin = range(pan.final_min, 'min');
    if (pan.frio_h && /formar/i.test(pan.notas || '')) {
      steps.push(choice('Retardo en frío tras formar', `${range(pan.frio_h, 'h')} a 4 °C`, [`${range(pan.frio_h, 'h')} a 24 °C`, '30 min a 4 °C', `${range(pan.frio_h, 'h')} a −18 °C`],
        'Correcto: el frío ralentiza la fermentación, desarrolla aroma y te deja hornear cuando te viene bien.',
        'A temperatura ambiente se pasaría de fermentación; congelada no fermenta; 30 min no da tiempo a desarrollar aroma.', 'freezer'));
    }
    steps.push(choice('Fermentación final', `${fin} a ${range(pan.tmd, '°C')}`, [`${fin} a 4 °C`, '5 min a 24 °C', `${pan.final_min[1] * 4} min a 30 °C`],
      'Correcto: la pieza crece y, al presionar con el dedo, la marca vuelve despacio.',
      'Con poca fermentación el pan revienta en el horno y la miga queda cerrada; con demasiada se hunde y pierde forma.', 'bowl'));
    if (!/sin greñado/i.test(pan.greñado)) {
      steps.push(choice('Greñado', pan.greñado, ['Cortes muy profundos en vertical, con la cuchilla recta', 'Sin cortes', 'Cortes antes de la fermentación final'],
        'Correcto: el corte guía la expansión en el horno y da la forma final.',
        'El corte equivocado hace que el pan se abra por donde quiere o que se desinfle.', 'mold'));
    }
    steps.push({ type: 'hornear', temp: pan.horno.temp, tmin: pan.horno.min[0], tmax: pan.horno.min[1] });
    steps.push(choice('Vapor en el horno', pan.horno.vapor ? 'Con vapor al principio' : 'Sin vapor', [pan.horno.vapor ? 'Sin vapor' : 'Con vapor al principio', 'Vapor durante todo el horneado'],
      pan.horno.vapor ? 'Correcto: el vapor mantiene la superficie flexible; el pan crece más y la corteza queda fina y brillante.' : 'Correcto: este pan no lleva vapor; se dora con su propia grasa, azúcar o pintado.',
      pan.horno.vapor ? 'Sin vapor la corteza se forma demasiado pronto: menos volumen y corteza gruesa y mate. Vapor todo el rato impide que la corteza se seque y cruja.' : 'Este pan no necesita vapor: con vapor quedaría pálido y blando por fuera.', 'oven'));
    steps.push(choice('¿Cuándo está cocido?', `${range(pan.interna, '°C')} en el centro`, ['70 °C en el centro', '120 °C en el centro', 'Cuando la corteza esté dorada, sin medir'],
      'Correcto: a esa temperatura la miga está cuajada. Enfría en rejilla antes de cortar.',
      'Por debajo la miga queda húmeda y pegajosa; el color de la corteza no dice cómo está el centro.', 'oven'));
    return steps;
  }
  const comp = recipe.componentes[which];
  comp.ingredientes.forEach(([name, g]) => steps.push({ type: 'pesar', name, target: Number(g) }));
  if (/poolish|biga|masa madre/i.test(comp.nombre)) {
    steps.push(choice('Maduración del ' + comp.nombre.toLowerCase(), pan.maduracion, ['30 min a 30 °C', '2 h a 4 °C', '48 h a 30 °C'],
      'Correcto: así el prefermento llega en su punto, con burbujas y aroma, antes de pasarse.',
      'Si madura poco no aporta aroma ni fuerza; si se pasa, se vuelve demasiado ácido y debilita la masa.', 'bowl'));
    return steps;
  }
  const water = waterFor(pan);
  steps.push(choice(`Temperatura del agua para ${range(pan.tmd, '°C')}`, water + ' °C', [(water + 9) + ' °C', (water - 9) + ' °C', (water + 18) + ' °C'],
    `Correcto: con harina a 20 °C, ambiente a 22 °C${pan.prefermento ? ', prefermento a 20 °C' : ''} y una fricción de 12 °C, el agua a ${water} °C deja la masa en su temperatura deseada.`,
    'La temperatura de la masa marca la velocidad de la fermentación: usa agua = TMD × n − (harina + ambiente + fricción).', 'bowl'));
  if (!pan.centeno) steps.push({ type: 'amasar', goal: 'Velo fino' });
  else steps.push(choice('Amasado del centeno', 'Mezclar poco, sin buscar velo', ['Amasar 20 min hasta velo fino', 'No mezclar nada'],
    'Correcto: el centeno no forma red de gluten útil; basta con mezclar bien.', 'El centeno no hace velo: amasar mucho solo lo vuelve más pegajoso.', 'mixer'));
  const bloque = range(pan.bloque_min, 'min');
  steps.push(choice('Fermentación en bloque', `${bloque} a ${range(pan.tmd, '°C')}` + (pan.pliegues ? ` con ${pan.pliegues} pliegue(s)` : ''),
    [`${bloque} a 4 °C`, '10 min a 24 °C', `${pan.bloque_min[1] * 3} min a 30 °C`],
    'Correcto: la masa gana volumen, fuerza y aroma.', 'Corta: la masa no gana fuerza ni aroma; larga y caliente: se pasa, se vuelve ácida y pierde fuerza.', 'bowl'));
  return steps;
}

// ---------- estantería de ingredientes y horno de panadero ----------
// Antes de pesar hay que ir a la estantería (pared derecha) y coger el ingrediente correcto: en ella están
// todos los ingredientes de la receta, así que los demás hacen de distractores. El horno de pisos (pared
// izquierda) es el que se usa con los panes.
const normName = (s) => plainJS(String(s || '')).replace(/\s*\(.*?\)\s*/g, ' ').replace(/\s+/g, ' ').trim();
function jarColor(name) {
  const n = plainJS(name);
  if (/agua/.test(n)) return [0x9cc8e8, 0.55];
  if (/leche|nata/.test(n)) return [0xf7f3ea, 0.95];
  if (/huevo|yema|clara/.test(n)) return [0xf2c46b, 0.95];
  if (/mantequilla|manteca/.test(n)) return [0xf3dc8a, 1];
  if (/chocolate negro|cacao|cafe/.test(n)) return [0x5a3523, 1];
  if (/chocolate blanco/.test(n)) return [0xf1e6cf, 1];
  if (/centeno|integral|salvado/.test(n)) return [0xb89a74, 1];
  if (/harina|almidon|fecula/.test(n)) return [0xf4efe4, 1];
  if (/sal\b|sal$/.test(n)) return [0xffffff, 1];
  if (/azucar|glucosa|miel|isomalt|dextrosa/.test(n)) return [0xfbf6ee, 1];
  if (/levadura|masa madre|poolish|biga/.test(n)) return [0xd9c09a, 1];
  if (/aceite/.test(n)) return [0xc9b03a, 0.8];
  if (/fresa|frambuesa|cereza|sanguina|coral|rojo/.test(n)) return [0xc8453b, 1];
  if (/lima|pistacho|verde|matcha/.test(n)) return [0x8fb85a, 1];
  if (/naranja|mango|maracuya|albaricoque/.test(n)) return [0xf0a03a, 1];
  if (/gelatina|agar|pectina/.test(n)) return [0xe9e2c8, 0.9];
  return [0xd8cbb8, 1];
}
function shelfIngredients(recipe) {
  const seen = new Set(), out = [];
  (recipe.componentes || []).forEach((c) => (c.ingredientes || []).forEach(([name]) => {
    const k = normName(name); if (k && !seen.has(k)) { seen.add(k); out.push(String(name)); }
  }));
  return out.slice(0, 24);
}
function buildShelf(parent, recipe) {
  const g = new THREE.Group(); g.position.set(1.88, 0, 0.3); g.rotation.y = -Math.PI / 2; parent.add(g);
  const wood = new THREE.MeshStandardMaterial({ color: 0x8a6a4a, roughness: 0.75 });
  const metal = new THREE.MeshStandardMaterial({ color: 0x6b6e72, metalness: 0.9, roughness: 0.45 });
  const W = 1.56, levels = [0.62, 0.98, 1.34, 1.7], fillOrder = [2, 1, 3, 0]; // se llena primero a la altura del pecho
  [-W / 2, W / 2].forEach((x) => { const post = new THREE.Mesh(new THREE.BoxGeometry(0.035, 1.9, 0.035), metal); post.position.set(x, 0.95, 0.16); g.add(post); const post2 = post.clone(); post2.position.z = -0.16; g.add(post2); });
  levels.forEach((y) => { const board = new THREE.Mesh(new THREE.BoxGeometry(W + 0.04, 0.025, 0.36), wood); board.position.set(0, y - 0.0125, 0); g.add(board); });
  const sign = labelPlane(T('Ingredientes'), 0.5, 0.09, '#12100E', GOLD); sign.position.set(0, 1.93, 0.17); g.add(sign);
  const glow = new THREE.Mesh(new THREE.RingGeometry(0.42, 0.45, 64), new THREE.MeshBasicMaterial({ color: 0xffc27a, transparent: true, opacity: 0.85, toneMapped: false }));
  glow.rotation.x = -Math.PI / 2; glow.position.set(0, 0.01, 0.55); glow.visible = false; g.add(glow);
  const names = shelfIngredients(recipe), perRow = 6, jars = [];
  names.forEach((name, i) => {
    const row = fillOrder[Math.floor(i / perRow)], col = i % perRow, [color, opacity] = jarColor(name);
    const slot = new THREE.Group(); slot.position.set(-W / 2 + 0.13 + col * ((W - 0.26) / (perRow - 1)), levels[row] + 0.002, 0.02); g.add(slot);
    const glass = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 0.15, 24), new THREE.MeshPhysicalMaterial({ color: 0xffffff, transparent: true, opacity: 0.35, roughness: 0.05, transmission: 0.6 }));
    glass.position.y = 0.075; slot.add(glass);
    const fill = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.11, 24), new THREE.MeshStandardMaterial({ color, roughness: 0.8, transparent: opacity < 1, opacity }));
    fill.position.y = 0.058; slot.add(fill);
    const lid = new THREE.Mesh(new THREE.CylinderGeometry(0.058, 0.058, 0.02, 24), metal); lid.position.y = 0.16; slot.add(lid);
    const tag = labelPlane(cut(name, 22), 0.2, 0.08); tag.position.set(0, 0.075, 0.06); slot.add(tag);
    const hit = new THREE.Mesh(new THREE.BoxGeometry(0.15, 0.2, 0.14), new THREE.MeshBasicMaterial({ visible: false })); hit.position.y = 0.09; slot.add(hit);
    slot.userData = { name, color, opacity };
    addInteractive(hit, { onSelect: () => pickIngredient(slot), onHover: (on) => { slot.scale.setScalar(on ? 1.12 : 1); } });
    jars.push(slot);
  });
  const tray = new THREE.Group(); parent.add(tray); // ingredientes ya cogidos, en fila sobre la mesa (mise en place)
  shadowed(g);
  return { group: g, glow, jars, tray };
}
function pickIngredient(slot) {
  const p = practice; if (!p || p.phase !== 'step') return;
  const s = p.steps[p.i];
  if (!s || s.type !== 'pesar' || s.picked || s.done) { tone(300, 1, 0.08); return; }
  if (normName(slot.userData.name) === normName(s.name)) {
    s.picked = true; s.pickMsg = ''; tone(880, 1, 0.1); haptic(0.4, 60);
    // copia del bote junto a la báscula
    const copy = slot.clone(true); copy.traverse((o) => { if (o.userData) o.userData = {}; });
    const tray = p.props.shelf.tray, n = tray.children.length;
    copy.position.set(-1.0 + (n % 6) * 0.13, 0.925, -0.5 + Math.floor(n / 6) * 0.13); copy.rotation.set(0, 0, 0); copy.scale.setScalar(1);
    tray.add(copy);
    const st = p.props.scale; Object.values(p.props).forEach((x) => { if (x && x.glow) x.glow.visible = false; }); if (st && st.glow) { st.glow.visible = true; avatarPoint(st.glow, 2500); }
  } else {
    s.wrong = (s.wrong || 0) + 1; tone(240, 1, 0.15); haptic(1, 160);
    s.pickMsg = T('Eso es') + ' «' + T(slot.userData.name) + '». ' + T('Buscas') + ' «' + T(s.name) + '».';
  }
  p.panel.redraw();
}
function buildDeck(parent) {
  // Horno de pisos de panadero: tres cámaras con suela de piedra, vapor y campana
  const g = new THREE.Group(); g.position.set(-1.62, 0, 0.75); g.rotation.y = Math.PI / 2; parent.add(g);
  const steel = new THREE.MeshStandardMaterial({ color: 0xb9bcc0, metalness: 1, roughness: 0.35 });
  const dark = new THREE.MeshStandardMaterial({ color: 0x2b2d30, metalness: 0.8, roughness: 0.5 });
  const W = 1.3, D = 0.9;
  const base = new THREE.Mesh(new THREE.BoxGeometry(W, 0.4, D), dark); base.position.y = 0.2; g.add(base);
  const body = new THREE.Mesh(new THREE.BoxGeometry(W, 1.35, D), steel); body.position.y = 0.4 + 0.675; g.add(body);
  const hood = new THREE.Mesh(new THREE.BoxGeometry(W + 0.1, 0.18, D + 0.15), steel); hood.position.set(0, 1.84, 0.05); g.add(hood);
  const decks = [0.62, 1.04, 1.46].map((y) => {
    const glass = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 0.26), new THREE.MeshPhysicalMaterial({ color: 0x120c08, roughness: 0.08, clearcoat: 1, emissive: 0x000000, emissiveIntensity: 1 }));
    glass.position.set(-0.12, y, D / 2 + 0.002); g.add(glass);
    const handle = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 0.8, 12), dark); handle.rotation.z = Math.PI / 2; handle.position.set(-0.12, y + 0.17, D / 2 + 0.035); g.add(handle);
    return glass;
  });
  const panel = new THREE.Mesh(new THREE.BoxGeometry(0.22, 1.2, 0.01), new THREE.MeshPhysicalMaterial({ color: 0x0b0b0c, roughness: 0.1, clearcoat: 1 })); panel.position.set(0.5, 1.07, D / 2 + 0.006); g.add(panel);
  const disp = display(0.16, 0.05); disp.mesh.position.set(0.5, 1.5, D / 2 + 0.013); g.add(disp.mesh); disp.set('---', '#ffb36b', '#140b03');
  const steamBtn = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.02, 24), new THREE.MeshStandardMaterial({ color: 0x3d7fbf, emissive: 0x000000 }));
  steamBtn.rotation.x = Math.PI / 2; steamBtn.position.set(0.5, 1.3, D / 2 + 0.016); g.add(steamBtn);
  const tag = labelPlane(T('Horno de pisos'), 0.4, 0.07, '#12100E', GOLD); tag.position.set(0, 1.84, D / 2 + 0.13); g.add(tag);
  const peel = new THREE.Group(); peel.position.set(0.82, 0, D / 2 - 0.1); peel.rotation.z = 0.08; g.add(peel);
  const blade = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.42, 0.012), new THREE.MeshStandardMaterial({ color: 0xc8a477, roughness: 0.8 })); blade.position.y = 1.45; peel.add(blade);
  const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.015, 1.25, 10), new THREE.MeshStandardMaterial({ color: 0xa88458 })); shaft.position.y = 0.62; peel.add(shaft);
  const light = new THREE.PointLight(0xff9a3c, 0, 1.2); light.position.set(-0.12, 1.04, D / 2 + 0.2); g.add(light);
  const steam = []; for (let i = 0; i < 6; i++) { const sp = new THREE.Mesh(new THREE.SphereGeometry(1, 10, 8), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0, depthWrite: false })); sp.userData.t = i / 6; g.add(sp); steam.push(sp); }
  const glow = new THREE.Mesh(new THREE.RingGeometry(0.4, 0.43, 64), new THREE.MeshBasicMaterial({ color: 0xffc27a, transparent: true, opacity: 0.85, toneMapped: false }));
  glow.rotation.x = -Math.PI / 2; glow.position.set(0, 0.01, D / 2 + 0.45); glow.visible = false; g.add(glow);
  shadowed(g); disp.mesh.castShadow = false;
  return { group: g, glow, decks, display: disp, light, steam, steamBtn, D };
}
function deckTick(dt, s) {
  const p = practice, dk = p && p.props && p.props.deck; if (!dk) return;
  const bread = !!p.recipe.pan, baking = bread && s && s.type === 'hornear';
  if (baking) dk.display.set(s.pick.t ? s.pick.t + '°' : '---', '#ffb36b', '#140b03');
  const lit = baking ? (s.done ? 0.3 : s.pick.t ? 1 : 0.2) : 0;
  dk.light.intensity = lit * 1.6; dk.decks.forEach((gl) => gl.material.emissive.setRGB(0.35 * lit, 0.15 * lit, 0.03 * lit));
  const steaming = bread && s && s.type === 'elegir' && /vapor/i.test(s.title) && s.done && /con vapor/i.test(s.pick || '');
  dk.steamBtn.material.emissive.setRGB(steaming ? 0.2 : 0, steaming ? 0.45 : 0, steaming ? 0.9 : 0);
  dk.steam.forEach((sp) => {
    sp.userData.t = (sp.userData.t + dt * 0.35) % 1; const u = sp.userData.t;
    sp.position.set(-0.12 + Math.sin(u * 8 + sp.id) * 0.2, 1.75 + u * 0.4, dk.D / 2 + 0.05 + u * 0.15);
    sp.scale.setScalar(0.05 + u * 0.12); sp.material.opacity = steaming ? 0.3 * (1 - u) : 0;
  });
}

const STATION = { amasar: 'mixer', pesar: 'scale', calentar: 'pot', enfriar: 'pot', emulsionar: 'bowl', montar: 'mixer', hornear: 'oven', dosificar: 'mold', insertar: 'mold', congelar: 'freezer' };

function buildObrador(id) {
  if (!id) { chooser('Obrador virtual', (pick) => switchMode('obrador', { id: pick })); return; }
  const recipe = recipeById(id); if (!recipe) return;
  practice = { recipe, phase: 'menu' };
  practice.props = buildWorkbench(); practice.props.shelf = buildShelf(practice.props.group, recipe); practice.props.deck = buildDeck(practice.props.group); buildAvatar(practice.props.group); room.visible = false; renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
  practice.panel = new Panel(1.25, 0.86, 1250);
  practice.panel.draw(drawPractice);
  practice.panel.mesh.position.set(0, 1.63, -1.12); practice.panel.mesh.rotation.x = -0.06;
  practice.panel.mesh.material.depthTest = false; practice.panel.mesh.renderOrder = 20; // la batidora no tapa los botones
  modeGroup.add(practice.panel.mesh); addInteractive(practice.panel.mesh, {});
}

// ---------- obrador realista: texturas procedurales, iluminación de cocina y equipos modelados ----------
const KIT = { env: null, tex: {} };

function canvasTexture(w, h, paint, repeat = [1, 1], color = true) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; paint(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(repeat[0], repeat[1]);
  if (color) t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
}
function rng(seed) { let s = seed; return () => { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; }; }
function kitTextures() {
  if (KIT.tex.marble) return KIT.tex;
  const r = rng(7);
  // Mármol blanco con vetas grises
  KIT.tex.marble = canvasTexture(1024, 512, (c, w, h) => {
    c.fillStyle = '#ecebe7'; c.fillRect(0, 0, w, h);
    for (let i = 0; i < 2600; i++) { c.fillStyle = `rgba(${200 + r() * 40},${200 + r() * 40},${200 + r() * 40},0.12)`; c.fillRect(r() * w, r() * h, 2 + r() * 30, 2 + r() * 10); }
    for (let v = 0; v < 14; v++) {
      let x = r() * w, y = r() * h; c.strokeStyle = `rgba(110,110,118,${0.12 + r() * 0.3})`; c.lineWidth = 0.6 + r() * 2.2; c.beginPath(); c.moveTo(x, y);
      for (let k = 0; k < 40; k++) { x += 10 + r() * 28; y += (r() - 0.5) * 26; c.lineTo(x, y); } c.stroke();
    }
  }, [1, 1]);
  // Azulejo metro blanco con junta
  KIT.tex.tiles = canvasTexture(512, 512, (c, w, h) => {
    c.fillStyle = '#c9c6bf'; c.fillRect(0, 0, w, h);
    const tw = 128, th = 64;
    for (let row = 0; row < h / th; row++) for (let col = -1; col < w / tw + 1; col++) {
      const x = col * tw + (row % 2 ? tw / 2 : 0), y = row * th, g = c.createLinearGradient(x, y, x, y + th);
      g.addColorStop(0, '#fbfaf7'); g.addColorStop(1, '#eceae4'); c.fillStyle = g; roundRect(c, x + 3, y + 3, tw - 6, th - 6, 6); c.fill();
    }
  }, [6, 3]);
  // Suelo antideslizante gris
  KIT.tex.floor = canvasTexture(512, 512, (c, w, h) => {
    c.fillStyle = '#6d6a66'; c.fillRect(0, 0, w, h);
    for (let i = 0; i < 9000; i++) { const g = 80 + r() * 50; c.fillStyle = `rgba(${g},${g - 3},${g - 6},0.5)`; c.fillRect(r() * w, r() * h, 1.5, 1.5); }
    c.strokeStyle = '#4a4744'; c.lineWidth = 4; for (let i = 0; i <= 2; i++) { c.beginPath(); c.moveTo(i * w / 2, 0); c.lineTo(i * w / 2, h); c.stroke(); c.beginPath(); c.moveTo(0, i * h / 2); c.lineTo(w, i * h / 2); c.stroke(); }
  }, [10, 10]);
  // Acero cepillado (rugosidad)
  KIT.tex.brushed = canvasTexture(512, 512, (c, w, h) => {
    c.fillStyle = '#8a8a8a'; c.fillRect(0, 0, w, h);
    for (let i = 0; i < 1600; i++) { const g = 100 + r() * 90; c.strokeStyle = `rgba(${g},${g},${g},0.35)`; c.beginPath(); const y = r() * h; c.moveTo(0, y); c.lineTo(w, y + (r() - 0.5) * 2); c.stroke(); }
  }, [2, 2], false);
  // Madera de estante
  KIT.tex.wood = canvasTexture(512, 128, (c, w, h) => {
    c.fillStyle = '#8b6142'; c.fillRect(0, 0, w, h);
    for (let i = 0; i < 70; i++) { c.strokeStyle = `rgba(${60 + r() * 40},${38 + r() * 20},${20 + r() * 14},0.45)`; c.lineWidth = 1 + r() * 2.5; c.beginPath(); let y = r() * h; c.moveTo(0, y); for (let x = 0; x < w; x += 16) { y += (r() - 0.5) * 3; c.lineTo(x, y); } c.stroke(); }
  }, [2, 1]);
  KIT.tex.soft = canvasTexture(64, 64, (c, w, h) => { const g = c.createRadialGradient(32, 32, 0, 32, 32, 32); g.addColorStop(0, 'rgba(255,255,255,0.9)'); g.addColorStop(1, 'rgba(255,255,255,0)'); c.fillStyle = g; c.fillRect(0, 0, w, h); });
  return KIT.tex;
}
function kitEnvironment() {
  if (KIT.env) return KIT.env;
  // Entorno propio para reflejos (sin cargar archivos): una sala clara con paneles de luz
  const envScene = new THREE.Scene(); envScene.background = new THREE.Color(0x8a8784);
  const box = new THREE.Mesh(new THREE.BoxGeometry(10, 5, 10), new THREE.MeshBasicMaterial({ color: 0x9a9792, side: THREE.BackSide })); box.position.y = 2; envScene.add(box);
  [[0, 4.4, 0, 6, 0.1, 2.5, 3.5], [-4.8, 2.5, 0, 0.1, 2, 5, 1.6], [4.8, 2.5, 0, 0.1, 2, 5, 1.2], [0, 2.5, -4.8, 6, 2, 0.1, 1.4]].forEach(([x, y, z, w, h, d, k]) => {
    const p = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshBasicMaterial({ color: new THREE.Color(1, 0.97, 0.92).multiplyScalar(k) })); p.position.set(x, y, z); envScene.add(p);
  });
  const floorE = new THREE.Mesh(new THREE.PlaneGeometry(10, 10), new THREE.MeshBasicMaterial({ color: 0x55524f })); floorE.rotation.x = -Math.PI / 2; floorE.position.y = -0.4; envScene.add(floorE);
  const pmrem = new THREE.PMREMGenerator(renderer); KIT.env = pmrem.fromScene(envScene, 0.04).texture; pmrem.dispose();
  return KIT.env;
}
function lathe(points, segments = 48) { return new THREE.LatheGeometry(points.map(([x, y]) => new THREE.Vector2(x, y)), segments); }
function display(w, h, px = 256) {
  const c = document.createElement('canvas'); c.width = px; c.height = Math.round(px * h / w); const ctx = c.getContext('2d');
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace;
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false }));
  let last = null;
  return { mesh, set(text, color = '#8ff5c2', bg = '#0b1410') {
    if (text === last) return; last = text; ctx.fillStyle = bg; ctx.fillRect(0, 0, c.width, c.height);
    ctx.fillStyle = color; ctx.font = `600 ${Math.round(c.height * 0.62)}px "Courier New",monospace`; ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
    ctx.fillText(text, c.width - 10, c.height / 2 + 2); tex.needsUpdate = true; } };
}
function labelPlane(text, w, h, bg = '#f6efe2', fg = '#3b2a1e') {
  const c = document.createElement('canvas'); c.width = 256; c.height = Math.round(256 * h / w); const x = c.getContext('2d');
  x.fillStyle = bg; x.fillRect(0, 0, c.width, c.height); x.fillStyle = fg; x.textAlign = 'center'; x.textBaseline = 'middle';
  x.font = `600 ${Math.round(c.height * 0.3)}px ${SANS}`; wrap(x, text, c.width / 2, c.height * 0.38, c.width - 16, c.height * 0.32, 2);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
  return new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshStandardMaterial({ map: t, roughness: 0.8 }));
}
function shadowed(obj) { obj.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } }); return obj; }

function buildWorkbench() {
  const T = kitTextures(), g = new THREE.Group(); modeGroup.add(g);
  scene.environment = kitEnvironment();
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  const steel = new THREE.MeshStandardMaterial({ color: 0xc8cacd, metalness: 1, roughness: 0.32, roughnessMap: T.brushed });
  const darkSteel = new THREE.MeshStandardMaterial({ color: 0x55585c, metalness: 0.9, roughness: 0.4 });
  const blackGlass = new THREE.MeshPhysicalMaterial({ color: 0x0b0b0c, roughness: 0.08, metalness: 0.1, clearcoat: 1, clearcoatRoughness: 0.05 });
  const props = { group: g };

  // Sala: suelo, paredes alicatadas, techo con paneles de luz
  const floorM = new THREE.Mesh(new THREE.PlaneGeometry(8, 8), new THREE.MeshStandardMaterial({ map: T.floor, roughness: 0.85 })); floorM.rotation.x = -Math.PI / 2; floorM.position.y = 0.002; floorM.receiveShadow = true; g.add(floorM);
  const wallMat = new THREE.MeshStandardMaterial({ map: T.tiles, roughness: 0.25, metalness: 0 });
  const back = new THREE.Mesh(new THREE.PlaneGeometry(4.2, 2.9), wallMat); back.position.set(0, 1.45, -1.32); back.receiveShadow = true; g.add(back);
  const sideMat = wallMat.clone(); sideMat.map = T.tiles.clone(); sideMat.map.needsUpdate = true; sideMat.map.repeat.set(5, 3);
  [-2.1, 2.1].forEach((x) => { const w = new THREE.Mesh(new THREE.PlaneGeometry(3.6, 2.9), sideMat); w.position.set(x, 1.45, 0.45); w.rotation.y = x < 0 ? Math.PI / 2 : -Math.PI / 2; w.receiveShadow = true; g.add(w); });
  const ceiling = new THREE.Mesh(new THREE.PlaneGeometry(4.2, 3.6), new THREE.MeshStandardMaterial({ color: 0xe9e6e0, roughness: 0.9 })); ceiling.rotation.x = Math.PI / 2; ceiling.position.set(0, 2.9, 0.45); g.add(ceiling);
  [[-0.8, -0.6], [0.8, -0.6], [0, 0.8]].forEach(([x, z]) => { const p = new THREE.Mesh(new THREE.PlaneGeometry(1.1, 0.5), new THREE.MeshBasicMaterial({ color: 0xfff8ec })); p.rotation.x = Math.PI / 2; p.position.set(x, 2.895, z); g.add(p); });

  // Luces de obrador: ambiente suave + luz principal con sombras + foco cálido sobre el banco
  const hemi = new THREE.HemisphereLight(0xfffaf2, 0x5a5048, 0.55); g.add(hemi);
  const keyL = new THREE.DirectionalLight(0xfff4e6, 1.6); keyL.position.set(0.6, 2.85, 0.2); keyL.target.position.set(0, 0.9, -0.75);
  keyL.castShadow = true; keyL.shadow.mapSize.set(1024, 1024); Object.assign(keyL.shadow.camera, { left: -1.6, right: 1.6, top: 1.2, bottom: -1.2, near: 0.5, far: 4 }); keyL.shadow.bias = -0.0005; keyL.shadow.normalBias = 0.02;
  g.add(keyL); g.add(keyL.target);
  const spot = new THREE.SpotLight(0xffe2bd, 6, 3.5, 0.75, 0.6, 1.5); spot.position.set(0, 2.6, -0.4); spot.target.position.set(0, 0.9, -0.8); g.add(spot); g.add(spot.target);

  // Mesa de pastelería: encimera de mármol, mueble de acero con puertas y tiradores
  const top = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.04, 0.72), new THREE.MeshPhysicalMaterial({ map: T.marble, roughness: 0.18, clearcoat: 0.6, clearcoatRoughness: 0.2 }));
  top.position.set(0, 0.9, -0.86); shadowed(top); g.add(top);
  const cab = new THREE.Mesh(new THREE.BoxGeometry(2.16, 0.84, 0.66), steel); cab.position.set(0, 0.46, -0.86); shadowed(cab); g.add(cab);
  for (let i = 0; i < 4; i++) {
    const door = new THREE.Mesh(new THREE.BoxGeometry(0.52, 0.74, 0.01), steel); door.position.set(-0.81 + i * 0.54, 0.47, -0.525); g.add(door);
    const handle = new THREE.Mesh(new THREE.CylinderGeometry(0.007, 0.007, 0.36, 12), darkSteel); handle.rotation.z = Math.PI / 2; handle.position.set(-0.81 + i * 0.54, 0.8, -0.51); g.add(handle);
  }
  const kick = new THREE.Mesh(new THREE.BoxGeometry(2.16, 0.04, 0.6), new THREE.MeshStandardMaterial({ color: 0x2a2a2a })); kick.position.set(0, 0.02, -0.86); g.add(kick);

  // Estante de pared con tarros etiquetados con los ingredientes de la ficha y barra de utensilios
  const shelf = new THREE.Mesh(new THREE.BoxGeometry(1.8, 0.035, 0.24), new THREE.MeshStandardMaterial({ map: T.wood, roughness: 0.6 })); shelf.position.set(0, 2.08, -1.2); shadowed(shelf); g.add(shelf);
  const glass = new THREE.MeshPhysicalMaterial({ color: 0xffffff, roughness: 0.05, transparent: true, opacity: 0.35 });
  const names = practice && practice.recipe ? practice.recipe.componentes.flatMap((c) => c.ingredientes.map((r) => r[0])).filter((n, i, a) => a.indexOf(n) === i).slice(0, 8) : [];
  names.forEach((n, i) => {
    const jar = new THREE.Group(); jar.position.set(-0.8 + i * 0.23, 2.1, -1.18);
    const body = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.16, 32), glass); body.position.y = 0.08; jar.add(body);
    const content = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 0.11, 24), new THREE.MeshStandardMaterial({ color: new THREE.Color().setHSL((i * 0.13) % 1, 0.25, 0.75), roughness: 0.9 })); content.position.y = 0.06; jar.add(content);
    const lid = new THREE.Mesh(new THREE.CylinderGeometry(0.062, 0.062, 0.02, 32), darkSteel); lid.position.y = 0.17; jar.add(lid);
    const lab = labelPlane(cut(String(n).split(',')[0], 22), 0.1, 0.05); lab.position.set(0, 0.08, 0.062); jar.add(lab);
    g.add(jar);
  });
  const rail = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, 1.4, 12), steel); rail.rotation.z = Math.PI / 2; rail.scale.y = 1.5; rail.position.set(0, 1.45, -1.29); g.add(rail);
  const hangTool = (x, make) => { const t = make(); t.position.set(x, 1.43, -1.27); g.add(shadowed(t)); };
  hangTool(-1.0, () => { const t = new THREE.Group(); const h = new THREE.Mesh(new THREE.CylinderGeometry(0.009, 0.009, 0.14, 12), darkSteel); h.position.y = -0.07; t.add(h);
    for (let k = 0; k < 6; k++) { const wire = new THREE.Mesh(new THREE.TorusGeometry(0.035, 0.0016, 6, 32, Math.PI), steel); wire.rotation.y = k * Math.PI / 6; wire.rotation.x = Math.PI; wire.scale.set(1, 2.4, 1); wire.position.y = -0.14; t.add(wire); } return t; });
  hangTool(-0.85, () => { const t = new THREE.Group(); const h = new THREE.Mesh(new THREE.BoxGeometry(0.018, 0.16, 0.01), new THREE.MeshStandardMaterial({ color: 0x1d1d1d })); h.position.y = -0.08; t.add(h);
    const b = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.12, 0.004), new THREE.MeshStandardMaterial({ color: 0xd0473f, roughness: 0.6 })); b.position.y = -0.22; t.add(b); return t; });
  hangTool(0.85, () => { const t = new THREE.Group(); const h = new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.12, 0.012), new THREE.MeshStandardMaterial({ color: 0x2b1d14 })); h.position.y = -0.06; t.add(h);
    const b = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.2, 0.002), steel); b.position.y = -0.22; t.add(b); return t; });
  hangTool(1.0, () => { const t = new THREE.Group(); const h = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.26, 10), steel); h.position.y = -0.13; t.add(h);
    const cup = new THREE.Mesh(new THREE.SphereGeometry(0.04, 24, 12, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2), steel); cup.position.y = -0.24; t.add(cup); return t; });

  const glow = (x, y = 0.923, z = -0.78) => { const r = new THREE.Mesh(new THREE.RingGeometry(0.15, 0.165, 64), new THREE.MeshBasicMaterial({ color: 0xffc27a, transparent: true, opacity: 0.85, toneMapped: false })); r.rotation.x = -Math.PI / 2; r.position.set(x, y, z); r.visible = false; g.add(r); return r; };

  // Báscula digital de precisión con pantalla LCD y bol de acero
  const scale = new THREE.Group(); scale.position.set(-0.78, 0.92, -0.78); g.add(scale);
  const sBase = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.03, 0.25), new THREE.MeshStandardMaterial({ color: 0x1f1f21, roughness: 0.4 })); sBase.position.y = 0.015; scale.add(sBase);
  const sPlate = new THREE.Mesh(new THREE.BoxGeometry(0.19, 0.006, 0.19), steel); sPlate.position.set(0, 0.033, -0.02); scale.add(sPlate);
  const sDisp = display(0.09, 0.025); sDisp.mesh.position.set(0.02, 0.031, 0.108); sDisp.mesh.rotation.x = -Math.PI / 2.6; scale.add(sDisp.mesh); sDisp.set('0 g');
  const sBowl = new THREE.Mesh(lathe([[0, 0], [0.05, 0], [0.085, 0.03], [0.1, 0.075], [0.104, 0.08]]), new THREE.MeshStandardMaterial({ color: 0xd9dbde, metalness: 1, roughness: 0.18, side: THREE.DoubleSide })); sBowl.position.set(0, 0.036, -0.02); scale.add(sBowl);
  const sFill = new THREE.Mesh(new THREE.CircleGeometry(1, 40), new THREE.MeshPhysicalMaterial({ color: 0xf2e6d2, roughness: 0.35, clearcoat: 0.3 })); sFill.rotation.x = -Math.PI / 2; sFill.position.set(0, 0.037, -0.02); sFill.scale.setScalar(0.001); scale.add(sFill);
  const pour = new THREE.Mesh(new THREE.CylinderGeometry(0.004, 0.006, 0.3, 10), new THREE.MeshPhysicalMaterial({ color: 0xf2e6d2, roughness: 0.3 })); pour.position.set(0, 0.24, -0.02); pour.visible = false; scale.add(pour);
  const jug = new THREE.Mesh(lathe([[0, 0], [0.045, 0], [0.05, 0.1], [0.044, 0.13]]), new THREE.MeshPhysicalMaterial({ color: 0xffffff, roughness: 0.05, transparent: true, opacity: 0.5, side: THREE.DoubleSide }));
  jug.position.set(0.04, 0.4, -0.02); jug.rotation.z = 2.2; jug.visible = false; scale.add(jug);
  shadowed(scale); sDisp.mesh.castShadow = false;
  props.scale = { glow: glow(-0.78), fill: sFill, display: sDisp, pour, jug };

  // Placa de inducción con cazo de acero, pantalla de temperatura y vapor
  const hob = new THREE.Group(); hob.position.set(-0.32, 0.92, -0.8); g.add(hob);
  const hBody = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.03, 0.38), blackGlass); hBody.position.y = 0.015; hob.add(hBody);
  const hRing = new THREE.Mesh(new THREE.RingGeometry(0.085, 0.1, 64), new THREE.MeshBasicMaterial({ color: 0x220800, toneMapped: false })); hRing.rotation.x = -Math.PI / 2; hRing.position.set(0, 0.031, -0.03); hob.add(hRing);
  const hDisp = display(0.08, 0.022); hDisp.mesh.position.set(0, 0.031, 0.15); hDisp.mesh.rotation.x = -Math.PI / 2; hob.add(hDisp.mesh); hDisp.set('-- °C', '#ff9b5c', '#140703');
  const pot = new THREE.Mesh(lathe([[0, 0.002], [0.09, 0.002], [0.095, 0.01], [0.095, 0.1], [0.1, 0.104]]), new THREE.MeshStandardMaterial({ color: 0xc8cbcf, metalness: 1, roughness: 0.22, side: THREE.DoubleSide }));
  pot.position.set(0, 0.032, -0.03); hob.add(pot);
  const pHandle = new THREE.Mesh(new THREE.BoxGeometry(0.17, 0.012, 0.025), darkSteel); pHandle.position.set(0.17, 0.12, -0.03); pHandle.rotation.z = 0.12; hob.add(pHandle);
  const liquid = new THREE.Mesh(new THREE.CircleGeometry(0.093, 48), new THREE.MeshPhysicalMaterial({ color: 0xf1e3c8, roughness: 0.15, clearcoat: 0.8 })); liquid.rotation.x = -Math.PI / 2; liquid.position.set(0, 0.09, -0.03); hob.add(liquid);
  const steam = []; for (let i = 0; i < 10; i++) { const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: T.soft, transparent: true, opacity: 0, depthWrite: false })); sp.position.set(0, 0.1, -0.03); sp.scale.setScalar(0.06); sp.userData.t = i / 10; hob.add(sp); steam.push(sp); }
  shadowed(hob); hDisp.mesh.castShadow = false;
  props.pot = { glow: glow(-0.32), liquid, ring: hRing, display: hDisp, steam };

  // Batidora planetaria (cuerpo esmaltado, cabezal, bol de acero y varilla de alambres) + túrmix
  const mixer = new THREE.Group(); mixer.position.set(0.18, 0.92, -0.86); g.add(mixer);
  const enamel = new THREE.MeshPhysicalMaterial({ color: 0xb8352d, roughness: 0.25, clearcoat: 1, clearcoatRoughness: 0.1 });
  const mBase = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.04, 0.3), enamel); mBase.position.set(0, 0.02, 0); mixer.add(mBase);
  const mCol = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.06, 0.28, 32), enamel); mCol.position.set(0, 0.17, -0.11); mixer.add(mCol);
  const head = new THREE.Group(); head.position.set(0, 0.33, -0.11); mixer.add(head);
  const mHead = new THREE.Mesh(new THREE.CapsuleGeometry(0.06, 0.2, 8, 24), enamel); mHead.rotation.x = Math.PI / 2; mHead.position.z = 0.1; head.add(mHead);
  const band = new THREE.Mesh(new THREE.CylinderGeometry(0.062, 0.062, 0.02, 32), steel); band.rotation.x = Math.PI / 2; band.position.z = 0.2; head.add(band);
  const mBowl = new THREE.Mesh(lathe([[0, 0], [0.04, 0], [0.085, 0.05], [0.11, 0.15], [0.115, 0.16]]), new THREE.MeshStandardMaterial({ color: 0xd9dbde, metalness: 1, roughness: 0.15, side: THREE.DoubleSide }));
  mBowl.position.set(0, 0.045, 0.06); mixer.add(mBowl);
  const foam = new THREE.Mesh(new THREE.SphereGeometry(0.1, 40, 16, 0, Math.PI * 2, 0, Math.PI / 2), new THREE.MeshStandardMaterial({ color: 0xfbf6ec, roughness: 0.95 }));
  foam.position.set(0, 0.07, 0.06); foam.scale.set(0.9, 0.12, 0.9); mixer.add(foam);
  const whisk = new THREE.Group(); whisk.position.set(0, 0.2, 0.06); mixer.add(whisk);
  const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.08, 10), steel); shaft.position.y = 0.06; whisk.add(shaft);
  for (let k = 0; k < 6; k++) { const wire = new THREE.Mesh(new THREE.TorusGeometry(0.045, 0.0018, 6, 40, Math.PI), steel); wire.rotation.set(Math.PI, k * Math.PI / 6, 0); wire.scale.set(1, 2.2, 1); wire.position.y = 0.02; whisk.add(wire); }
  const stick = new THREE.Group(); stick.position.set(0.42, 0.92, -0.62); stick.rotation.z = -0.25; g.add(stick);
  const sJug = new THREE.Mesh(lathe([[0, 0], [0.05, 0], [0.055, 0.15], [0.058, 0.155]]), new THREE.MeshPhysicalMaterial({ color: 0xffffff, roughness: 0.05, transparent: true, opacity: 0.45, side: THREE.DoubleSide }));
  sJug.rotation.z = 0.25; sJug.position.set(-0.02, -0.005, 0); stick.add(sJug);
  const sBody = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.028, 0.18, 24), new THREE.MeshStandardMaterial({ color: 0xf2f2f2, roughness: 0.4 })); sBody.position.y = 0.33; stick.add(sBody);
  const sShaft = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.011, 0.2, 16), steel); sShaft.position.y = 0.15; stick.add(sShaft);
  const sBell = new THREE.Mesh(lathe([[0.012, 0.04], [0.03, 0.01], [0.032, 0]]), new THREE.MeshStandardMaterial({ color: 0xcfd2d5, metalness: 1, roughness: 0.25, side: THREE.DoubleSide })); sBell.position.y = 0.03; stick.add(sBell);
  shadowed(mixer); shadowed(stick);
  props.mixer = { glow: glow(0.18, 0.923, -0.8), foam, whisk, head, stick };
  props.bowl = { glow: glow(0.42, 0.923, -0.62), foam, whisk: sShaft, stick };

  // Molde de silicona sobre bandeja perforada, manga pastelera e inserto congelado
  const mold = new THREE.Group(); mold.position.set(0.66, 0.92, -0.8); g.add(mold);
  const tray = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.008, 0.3), steel); tray.position.y = 0.004; mold.add(tray);
  const silicone = new THREE.MeshStandardMaterial({ color: 0xb23a33, roughness: 0.75 });
  const mOuter = new THREE.Mesh(lathe([[0.1, 0], [0.115, 0], [0.115, 0.085], [0.095, 0.09], [0.088, 0.085], [0.088, 0.012], [0, 0.012]]), new THREE.MeshStandardMaterial({ color: 0xb23a33, roughness: 0.75, side: THREE.DoubleSide }));
  mOuter.position.y = 0.008; mold.add(mOuter);
  const mFill = new THREE.Mesh(new THREE.CylinderGeometry(0.087, 0.087, 1, 48), new THREE.MeshPhysicalMaterial({ color: 0xf7ecd9, roughness: 0.55, sheen: 0.5 }));
  mFill.position.y = 0.02; mFill.scale.y = 0.001; mold.add(mFill);
  const insert = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 0.022, 40), new THREE.MeshPhysicalMaterial({ color: 0xe0672b, roughness: 0.3, clearcoat: 0.6 })); insert.visible = false; mold.add(insert);
  const bag = new THREE.Group(); bag.position.set(0.05, 0.28, 0); bag.rotation.z = 0.5; bag.visible = false; mold.add(bag);
  const bagBody = new THREE.Mesh(new THREE.ConeGeometry(0.05, 0.22, 24, 1, true), new THREE.MeshPhysicalMaterial({ color: 0xf3efe8, roughness: 0.2, transparent: true, opacity: 0.8, side: THREE.DoubleSide })); bagBody.rotation.x = Math.PI; bag.add(bagBody);
  const tip = new THREE.Mesh(new THREE.ConeGeometry(0.01, 0.03, 16), steel); tip.rotation.x = Math.PI; tip.position.y = -0.12; bag.add(tip);
  const bagStream = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.16, 10), new THREE.MeshStandardMaterial({ color: 0xf7ecd9, roughness: 0.6 })); bagStream.position.set(0, -0.2, 0); bagStream.visible = false; bag.add(bagStream);
  shadowed(mold); void silicone;
  props.mold = { glow: glow(0.66), fill: mFill, insert, bag, stream: bagStream };

  // Abatidor bajo encimera con pantalla
  const chill = new THREE.Group(); chill.position.set(1.42, 0, -0.86); g.add(chill);
  const cBody = new THREE.Mesh(new THREE.BoxGeometry(0.6, 0.86, 0.66), steel); cBody.position.y = 0.45; chill.add(cBody);
  const cTop = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.03, 0.68), steel); cTop.position.y = 0.895; chill.add(cTop);
  const cDoor = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.7, 0.02), new THREE.MeshStandardMaterial({ color: 0xd6d8db, metalness: 1, roughness: 0.28, roughnessMap: T.brushed })); cDoor.position.set(0, 0.42, 0.34); chill.add(cDoor);
  const cHandle = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.02, 0.03), darkSteel); cHandle.position.set(0, 0.74, 0.36); chill.add(cHandle);
  const cDisp = display(0.12, 0.035); cDisp.mesh.position.set(0, 0.82, 0.336); chill.add(cDisp.mesh); cDisp.set('+4 °C', '#7fd4ff', '#04121a');
  shadowed(chill); cDisp.mesh.castShadow = false;
  props.freezer = { glow: glow(1.42, 0.915, -0.86), door: cDoor, display: cDisp };

  // Horno de convección sobre soporte, con puerta de cristal, luz interior y mandos
  const oven = new THREE.Group(); oven.position.set(-1.38, 0, -0.86); g.add(oven);
  const stand = new THREE.Mesh(new THREE.BoxGeometry(0.66, 0.9, 0.62), steel); stand.position.y = 0.45; oven.add(stand);
  const oBody = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.56, 0.64), new THREE.MeshStandardMaterial({ color: 0xbfc2c6, metalness: 1, roughness: 0.3, roughnessMap: T.brushed })); oBody.position.y = 1.18; oven.add(oBody);
  const oGlass = new THREE.Mesh(new THREE.PlaneGeometry(0.44, 0.34), new THREE.MeshPhysicalMaterial({ color: 0x15100c, roughness: 0.05, clearcoat: 1, emissive: 0x000000, emissiveIntensity: 1 })); oGlass.position.set(-0.06, 1.17, 0.321); oven.add(oGlass);
  const oHandle = new THREE.Mesh(new THREE.CylinderGeometry(0.01, 0.01, 0.42, 12), darkSteel); oHandle.rotation.z = Math.PI / 2; oHandle.position.set(-0.06, 1.37, 0.35); oven.add(oHandle);
  const oPanel = new THREE.Mesh(new THREE.BoxGeometry(0.13, 0.46, 0.01), blackGlass); oPanel.position.set(0.27, 1.18, 0.322); oven.add(oPanel);
  const oDisp = display(0.1, 0.03); oDisp.mesh.position.set(0.27, 1.33, 0.329); oven.add(oDisp.mesh); oDisp.set('---', '#ffb36b', '#140b03');
  [1.2, 1.08].forEach((y) => { const k = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.02, 24), darkSteel); k.rotation.x = Math.PI / 2; k.position.set(0.27, y, 0.335); oven.add(k); });
  const oLight = new THREE.PointLight(0xff9a3c, 0, 0.8); oLight.position.set(-0.06, 1.17, 0.2); oven.add(oLight);
  shadowed(oven); oDisp.mesh.castShadow = false;
  props.oven = { glow: glow(-1.38, 0.905, -0.5), glass: oGlass, display: oDisp, light: oLight };
  props.oven.glow.position.set(-1.38, 0.903, -0.5);

  // Rejilla de glaseado con pieza congelada y jarra de glaseado
  const rack = new THREE.Group(); rack.position.set(0.95, 0.92, -0.72); g.add(rack);
  const rTray = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.012, 0.26), steel); rTray.position.y = 0.006; rack.add(rTray);
  for (let k = -5; k <= 5; k++) { const bar = new THREE.Mesh(new THREE.CylinderGeometry(0.002, 0.002, 0.24, 6), steel); bar.rotation.x = Math.PI / 2; bar.position.set(k * 0.022, 0.045, 0); rack.add(bar); }
  const piece = new THREE.Mesh(lathe([[0, 0], [0.07, 0], [0.072, 0.04], [0.06, 0.055], [0, 0.058]]), new THREE.MeshPhysicalMaterial({ color: 0xf1e7d8, roughness: 0.8 })); piece.position.y = 0.047; rack.add(piece);
  const gJug = new THREE.Group(); gJug.position.set(0.12, 0.2, 0); gJug.rotation.z = 0.9; rack.add(gJug);
  const gBody = new THREE.Mesh(lathe([[0, 0], [0.045, 0], [0.05, 0.1], [0.04, 0.12]]), new THREE.MeshStandardMaterial({ color: 0xdedfe1, metalness: 1, roughness: 0.2, side: THREE.DoubleSide })); gJug.add(gBody);
  const gStream = new THREE.Mesh(new THREE.CylinderGeometry(0.005, 0.009, 0.16, 12), new THREE.MeshPhysicalMaterial({ color: 0xe06b4a, roughness: 0.05, clearcoat: 1 })); gStream.position.set(-0.11, -0.04, 0); gStream.rotation.z = -0.9; gStream.visible = false; gJug.add(gStream);
  shadowed(rack);
  props.rack = { glow: glow(0.95, 0.923, -0.72), piece, stream: gStream, jug: gJug };
  return props;
}

function kitchenTick(dt, s, holdingNow) {
  const p = practice; if (!p || !p.props || !p.props.scale) return;
  const pr = p.props, t = performance.now() / 1000;
  deckTick(dt, s);
  // Báscula
  if (s && s.type === 'pesar') {
    pr.scale.display.set(fmt(s.value) + ' g');
    const k = Math.min(1, s.value / Math.max(s.target, 0.1));
    pr.scale.fill.scale.setScalar(Math.max(0.001, 0.05 + 0.045 * k)); pr.scale.fill.position.y = 0.04 + 0.05 * k;
    pr.scale.pour.visible = holdingNow; pr.scale.jug.visible = holdingNow || s.value > 0;
  } else { pr.scale.pour.visible = false; pr.scale.jug.visible = false; }
  // Placa, cazo y vapor
  const heating = s && (s.type === 'calentar' || s.type === 'enfriar');
  const temp = heating ? s.value : 20;
  pr.pot.display.set(heating ? Math.round(temp) + ' °C' : '-- °C', '#ff9b5c', '#140703');
  const on = s && s.type === 'calentar' && holdingNow;
  pr.pot.ring.material.color.setRGB(on ? 1 : 0.15 + Math.max(0, temp - 40) / 200, on ? 0.25 : 0.04, 0);
  const hot = clamp((temp - 50) / 50, 0, 1);
  pr.pot.steam.forEach((sp) => {
    sp.userData.t = (sp.userData.t + dt * 0.5) % 1; const u = sp.userData.t;
    sp.position.set(Math.sin(u * 9 + sp.id) * 0.03, 0.1 + u * 0.35, -0.03 + Math.cos(u * 7 + sp.id) * 0.02);
    sp.scale.setScalar(0.04 + u * 0.12); sp.material.opacity = hot * 0.35 * (1 - u);
  });
  if (heating) { const tc = clamp((temp - 20) / 100, 0, 1); pr.pot.liquid.material.color.setRGB(0.95, 0.9 - tc * 0.3, 0.8 - tc * 0.5); pr.pot.liquid.position.y = 0.09 + Math.sin(t * 20) * 0.0008 * hot; }
  // Batidora y túrmix
  const whipping = s && (s.type === 'montar' || s.type === 'amasar') && holdingNow, blending = s && s.type === 'emulsionar' && holdingNow;
  if (whipping) { pr.mixer.whisk.rotation.y += dt * 30; pr.mixer.whisk.position.x = Math.sin(t * 6) * 0.015; pr.mixer.head.rotation.x = Math.sin(t * 40) * 0.004; }
  if (s && s.type === 'amasar') { const v = s.value / 100; pr.mixer.foam.scale.set(0.8, 0.3 + v * 0.35, 0.8); pr.mixer.foam.material.color.set(s.value >= 85 ? 0xd8c6a0 : 0xead9b5); pr.mixer.foam.material.roughness = 0.95; }
  if (s && s.type === 'montar') { const v = s.value / 100; pr.mixer.foam.scale.set(0.9, 0.12 + v * 0.95, 0.9); pr.mixer.foam.material.color.set(s.value >= 82 ? 0xe8dcc0 : 0xfbf7ee); pr.mixer.foam.material.roughness = s.value >= 82 ? 1 : 0.9 - v * 0.2; }
  pr.bowl.stick.position.y = 0.92 + (blending ? Math.sin(t * 50) * 0.0015 : 0);
  // Molde y manga
  if (s && s.type === 'dosificar') { pr.mold.fill.scale.y = Math.max(0.001, 0.075 * s.value); pr.mold.fill.position.y = 0.02 + 0.0375 * s.value; pr.mold.bag.visible = true; pr.mold.stream.visible = holdingNow; }
  else { pr.mold.bag.visible = false; }
  if (s && s.type === 'insertar') { pr.mold.insert.visible = true; pr.mold.insert.position.set(Math.sin(s.phaseT * 2.2) * 0.04, 0.02 + pr.mold.fill.scale.y * 0.9, 0); }
  // Abatidor
  if (s && s.type === 'congelar') pr.freezer.display.set(s.pick && s.pick.startsWith('−18') ? '-18 °C' : (s.pick || '+4 °C').split(' ·')[0].replace('−', '-'), '#7fd4ff', '#04121a');
  // Horno
  if (s && s.type === 'hornear') { pr.oven.display.set(s.pick.t ? s.pick.t + '°' : '---', '#ffb36b', '#140b03'); const lit = s.done ? 0 : s.pick.t ? 1 : 0.2; pr.oven.light.intensity = lit * 1.5; pr.oven.glass.material.emissive.setRGB(0.35 * lit, 0.16 * lit, 0.03 * lit); }
  // Glaseado
  const glazing = s && s.type === 'enfriar' && s.glaze;
  pr.rack.stream.visible = !!(glazing && s.done && s.feedback && s.feedback.score > 0 && (t % 3) < 2.2);
  if (glazing && s.done) { const ok = s.feedback.ok; pr.rack.piece.material.color.set(ok ? 0xd8553a : 0xc9a28a); pr.rack.piece.material.roughness = ok ? 0.04 : 0.5; pr.rack.piece.material.clearcoat = ok ? 1 : 0.2; }
}

function brainOk() { return !!token && token.indexOf('__') !== 0; }

// ---------- profesor por voz (extensión de BrainSpark: mismas fuentes verificadas, ahora en voz alta) ----------
const PROF = { on: (() => { try { return localStorage.getItem('bobmoulds.profesor_voz') !== 'off'; } catch (e) { return true; } })(), audio: null, seq: 0, listening: false, talking: false, thinking: false, analyser: null, buf: null };
const profLang = () => (I18N ? I18N.lang : 'es');
function profStop() { PROF.seq++; PROF.talking = false; if (PROF.audio) { PROF.audio.pause(); PROF.audio = null; } if (window.speechSynthesis) window.speechSynthesis.cancel(); }
async function profSay(text, interrupt = true) {
  if (!PROF.on || !text) return;
  if (interrupt) profStop();
  const my = ++PROF.seq, lang = profLang();
  if (brainOk()) {
    try {
      const r = await fetch('/api/profesor/voz', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Bobmoulds-Token': token }, body: JSON.stringify({ texto: text, idioma: lang }) });
      if (r.ok) {
        const blob = await r.blob(); if (my !== PROF.seq) return;
        // El audio suena solo con <audio>, sin pasar por Web Audio (en las Quest eso dejaba mudas las frases
        // siguientes). Los labios leen la envolvente de volumen calculada del propio WAV.
        try { PROF.env = wavEnvelope(await blob.arrayBuffer()); } catch (e) { PROF.env = null; }
        const url = URL.createObjectURL(blob);
        const el = new Audio(url); PROF.audio = el;
        const played = await new Promise((done) => {
          const fin = (ok) => { URL.revokeObjectURL(url); if (my === PROF.seq) PROF.talking = false; done(ok); };
          el.onended = () => fin(true); el.onerror = () => fin(false);
          el.onplaying = () => { if (my === PROF.seq) PROF.talking = true; };
          const pr = el.play(); if (pr && pr.catch) pr.catch(() => fin(false));
        });
        if (played || my !== PROF.seq) return;
        // si el navegador no dejó reproducir el audio, se dice con la voz del navegador
      }
    } catch (e) { /* sin BrainSpark: voz del navegador */ }
  }
  if (my !== PROF.seq || !window.speechSynthesis) return;
  const u = new SpeechSynthesisUtterance(String(text).replace(/\s*\[F\d{1,2}\]/g, ''));
  u.lang = ({ es: 'es-ES', en: 'en-GB', fr: 'fr-FR', zh: 'zh-CN', ko: 'ko-KR', ja: 'ja-JP' })[lang] || 'es-ES';
  PROF.env = null;
  return new Promise((done) => {
    u.onstart = () => { if (my === PROF.seq) PROF.talking = true; };
    u.onend = u.onerror = () => { if (my === PROF.seq) PROF.talking = false; done(); };
    window.speechSynthesis.speak(u);
  });
}
function profComment(s) {
  const p = practice, f = s.feedback;
  const said = profSay((f.ok ? T('Bien.') + ' ' : '') + T(f.text));
  if (!f.ok) { let key = s.type === 'elegir' ? s.station : s.type === 'enfriar' && s.glaze ? 'rack' : STATION[s.type]; if (p.recipe.pan && key === 'oven') key = 'deck'; const st = p.props[key]; if (st && st.glow) avatarPoint(st.glow, 3500); }
  if (f.ok || !brainOk()) return;
  const comp = typeof p.which === 'number' ? p.recipe.componentes[p.which].nombre : p.title;
  s.tip = ''; s.tipLoading = true;
  fetch('/api/profesor', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Bobmoulds-Token': token },
    body: JSON.stringify({ modo: 'comentar', pregunta: `${stepTitle(s)} (${comp}): ${f.text}`, leccion: { tipo: 'ficha', ref: p.recipe.id, titulo: comp }, idioma: profLang() }) })
    .then((r) => r.json()).then((j) => {
      s.tipLoading = false;
      if (j.texto && !['sin_fuentes', 'verificacion_fallida', 'brainspark_offline', 'sin_modelo'].includes(j.motivo)) {
        s.tip = j.texto; s.tipFuente = (j.citas && j.citas[0]) ? j.citas[0].titulo + ' · ' + j.citas[0].origen : '';
        if (p.steps[p.i] === s) Promise.resolve(said).then(() => { if (p.steps[p.i] === s && !p.answer) profSay(s.tip, false); });
      }
      p.panel.redraw();
    }).catch(() => { s.tipLoading = false; p.panel.redraw(); });
}
async function profListen() {
  const p = practice; if (PROF.listening || !p) return;
  if (!brainOk() || !navigator.mediaDevices || !window.MediaRecorder) { p.askMsg = T('El micrófono no está disponible en esta conexión (en las Quest por Wi-Fi hace falta HTTPS).'); p.panel.redraw(); return; }
  profStop();
  let stream; try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); } catch (e) { p.askMsg = T('Sin permiso para usar el micrófono.'); p.panel.redraw(); return; }
  const rec = new MediaRecorder(stream), chunks = [];
  PROF.listening = true; p.answer = ''; p.askQ = ''; p.askMsg = T('Te escucho… pregunta ahora (5 s)'); p.panel.redraw(); tone(660, 1, 0.08);
  rec.ondataavailable = (e) => { if (e.data && e.data.size) chunks.push(e.data); };
  rec.onstop = async () => {
    stream.getTracks().forEach((t) => t.stop()); PROF.listening = false; PROF.thinking = true; p.askMsg = T('Pensando con tus fuentes…'); p.panel.redraw();
    try {
      const blob = new Blob(chunks, { type: rec.mimeType || 'audio/webm' });
      const r = await fetch('/api/profesor/escucha', { method: 'POST', headers: { 'Content-Type': (blob.type || 'audio/webm').split(';')[0], 'X-Bobmoulds-Token': token, 'X-Idioma': profLang() }, body: blob });
      const j = await r.json(); if (!r.ok) throw new Error(j.error || 'Error');
      const q = (j.texto || '').trim(); if (!q) { p.askMsg = T('No te he entendido. Prueba otra vez.'); p.panel.redraw(); return; }
      p.askQ = q; p.panel.redraw();
      const a = await (await fetch('/api/profesor', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Bobmoulds-Token': token },
        body: JSON.stringify({ modo: 'libre', pregunta: q, leccion: { tipo: 'ficha', ref: p.recipe.id, titulo: p.title }, idioma: profLang() }) })).json();
      PROF.thinking = false; p.askMsg = ''; p.answer = a.texto || a.error || ''; p.panel.redraw(); profSay(p.answer);
    } catch (e) { PROF.thinking = false; p.askMsg = e.message; p.panel.redraw(); }
  };
  rec.start(); setTimeout(() => { if (rec.state !== 'inactive') rec.stop(); }, 5000);
}
function drawProfesor(c, pn, y) {
  const p = practice, s = p.steps[p.i];
  const text = p.askMsg ? p.askMsg : p.answer ? p.answer : s && s.tipLoading ? T('El profesor está preparando un comentario…') : s && s.tip ? s.tip : '';
  if (!text) return;
  c.fillStyle = '#9FC3B0'; c.font = `600 22px ${SANS}`; c.fillText(p.answer && p.askQ ? (T('PROFESOR') + ' · «' + cut(p.askQ, 50) + '»') : T('PROFESOR'), 56, y);
  c.fillStyle = TEXT; c.font = `400 24px ${SANS}`; wrap(c, String(text).replace(/\s*\[F\d{1,2}\]/g, ''), 56, y + 32, pn.W - 112, 30, 2);
}

// ---------- avatar del profesor (fase 3): presencia en el obrador, mismas palabras verificadas ----------
// Modelo propio generado con Tripo y riggeado (esqueleto tipo Mixamo) en vr/avatar/profesor.glb.
// No dice nada por su cuenta: solo pone presencia y gestos a lo que ya dice profSay().
// Las poses se calculan en cada fotograma apuntando los huesos (brazos, cabeza), sin clips de animación.
const AV = { show: (() => { try { return localStorage.getItem('bobmoulds.profesor_avatar') !== 'off'; } catch (e) { return true; } })(), obj: null, pointAt: null, pointUntil: 0, level: 0, t: 0, url: '/vr/avatar/profesor.glb', height: 1.7, mouthLift: 0.135, mouthWide: 1.25 };
const _v = new THREE.Vector3(), _w = new THREE.Vector3(), _d = new THREE.Vector3(), _q = new THREE.Quaternion(), _q2 = new THREE.Quaternion();
async function loadGLB(url) {
  // lector GLB mínimo: jerarquía de nodos, mallas (también con esqueleto) y texturas JPEG/PNG, sin dependencias
  const res = await fetch(url); if (!res.ok) throw new Error('HTTP ' + res.status + ' ' + url); const buf = await res.arrayBuffer(), dv = new DataView(buf);
  if (dv.getUint32(0, true) !== 0x46546C67) throw new Error('No es un GLB');
  const jl = dv.getUint32(12, true), json = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 20, jl)));
  const binStart = 20 + jl + 8;
  const view = (i) => { const bv = json.bufferViews[i]; return { off: binStart + (bv.byteOffset || 0), len: bv.byteLength, stride: bv.byteStride || 0 }; };
  const TYPES = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 }, CT = { 5121: Uint8Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array };
  const raw = (i) => {
    const a = json.accessors[i], v = view(a.bufferView), n = TYPES[a.type], C = CT[a.componentType];
    const off = v.off + (a.byteOffset || 0), es = C.BYTES_PER_ELEMENT * n;
    if (!v.stride || v.stride === es) return { arr: new C(buf.slice(off, off + a.count * es)), n, norm: !!a.normalized };
    const out = new C(a.count * n), src = new DataView(buf); // datos entrelazados
    for (let k = 0; k < a.count; k++) for (let c = 0; c < n; c++) {
      const p = off + k * v.stride + c * C.BYTES_PER_ELEMENT;
      out[k * n + c] = C === Float32Array ? src.getFloat32(p, true) : C === Uint32Array ? src.getUint32(p, true) : C === Uint16Array ? src.getUint16(p, true) : src.getUint8(p);
    }
    return { arr: out, n, norm: !!a.normalized };
  };
  const attr = (i) => { const r = raw(i); return new THREE.BufferAttribute(r.arr, r.n, r.norm); };
  const texCache = {};
  const texture = async (i, srgb) => {
    if (i === undefined) return null; const key = i + (srgb ? 's' : 'l'); if (texCache[key]) return texCache[key];
    const img = json.images[json.textures[i].source], v = view(img.bufferView);
    const bmp = await createImageBitmap(new Blob([new Uint8Array(buf, v.off, v.len)], { type: img.mimeType || 'image/jpeg' }), { imageOrientation: 'none' });
    const t = new THREE.Texture(bmp); t.flipY = false; t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.anisotropy = 4; t.needsUpdate = true;
    return (texCache[key] = t);
  };
  const material = async (idx) => {
    const m = (json.materials || [])[idx] || {}, pbr = m.pbrMetallicRoughness || {};
    const mat = new THREE.MeshStandardMaterial({
      color: pbr.baseColorFactor ? new THREE.Color().fromArray(pbr.baseColorFactor) : 0xffffff,
      map: await texture(pbr.baseColorTexture && pbr.baseColorTexture.index, true),
      normalMap: await texture(m.normalTexture && m.normalTexture.index, false),
      metalnessMap: await texture(pbr.metallicRoughnessTexture && pbr.metallicRoughnessTexture.index, false),
      metalness: pbr.metallicFactor ?? 1, roughness: pbr.roughnessFactor ?? 1 });
    mat.roughnessMap = mat.metalnessMap; return mat;
  };
  const jointSet = new Set(); (json.skins || []).forEach((s) => s.joints.forEach((j) => jointSet.add(j)));
  const objs = json.nodes.map((n, i) => { const o = jointSet.has(i) ? new THREE.Bone() : new THREE.Group(); o.name = n.name || ''; return o; });
  const skinned = [];
  for (let i = 0; i < json.nodes.length; i++) {
    const n = json.nodes[i], o = objs[i];
    if (n.matrix) new THREE.Matrix4().fromArray(n.matrix).decompose(o.position, o.quaternion, o.scale);
    if (n.translation) o.position.fromArray(n.translation);
    if (n.rotation) o.quaternion.fromArray(n.rotation);
    if (n.scale) o.scale.fromArray(n.scale);
    (n.children || []).forEach((c) => o.add(objs[c]));
    if (n.mesh === undefined) continue;
    for (const pr of json.meshes[n.mesh].primitives) {
      const g = new THREE.BufferGeometry(), A = pr.attributes;
      g.setAttribute('position', attr(A.POSITION));
      if (A.NORMAL !== undefined) g.setAttribute('normal', attr(A.NORMAL));
      if (A.TEXCOORD_0 !== undefined) g.setAttribute('uv', attr(A.TEXCOORD_0));
      if (pr.indices !== undefined) g.setIndex(attr(pr.indices));
      if (!g.attributes.normal) g.computeVertexNormals();
      const mat = await material(pr.material);
      let mesh;
      if (n.skin !== undefined && A.JOINTS_0 !== undefined) {
        const jr = raw(A.JOINTS_0), wr = raw(A.WEIGHTS_0);
        g.setAttribute('skinIndex', new THREE.BufferAttribute(jr.arr instanceof Float32Array ? jr.arr : new Uint16Array(jr.arr), 4));
        let w = wr.arr; if (!(w instanceof Float32Array)) { const s = w instanceof Uint8Array ? 255 : 65535; w = Float32Array.from(w, (x) => x / s); }
        g.setAttribute('skinWeight', new THREE.BufferAttribute(w, 4));
        mesh = new THREE.SkinnedMesh(g, mat); mesh.normalizeSkinWeights(); skinned.push([mesh, n.skin]);
      } else mesh = new THREE.Mesh(g, mat);
      mesh.frustumCulled = false; o.add(mesh);
    }
  }
  const scene = new THREE.Group();
  const roots = json.scenes ? json.scenes[json.scene || 0].nodes : json.nodes.map((_, i) => i).filter((i) => !json.nodes.some((n) => (n.children || []).includes(i)));
  roots.forEach((i) => scene.add(objs[i]));
  scene.updateMatrixWorld(true);
  for (const [mesh, si] of skinned) {
    const s = json.skins[si], bones = s.joints.map((j) => objs[j]), inv = [];
    if (s.inverseBindMatrices !== undefined) { const m = raw(s.inverseBindMatrices).arr; for (let k = 0; k < bones.length; k++) inv.push(new THREE.Matrix4().fromArray(m, k * 16)); }
    mesh.bind(new THREE.Skeleton(bones, inv.length ? inv : undefined), mesh.matrixWorld);
  }
  return scene;
}
function rigBones(model) {
  const B = {}; model.traverse((o) => { if (o.isBone) B[o.name.replace(/^mixamorig\d*:?/i, '')] = o; });
  if (!B.LeftArm || !B.RightArm || !B.Head) return null;
  Object.values(B).forEach((b) => { b.userData.rest = b.quaternion.clone(); });
  return B;
}
// Labios: el esqueleto de Tripo no trae mandíbula, así que se crea un «morph» de boca abierta a partir de la malla:
// la zona del labio inferior y la barbilla (delante de la cabeza, por debajo de la boca) baja con caída suave.
function addMouthMorph(model, bones) {
  let mesh = null; model.traverse((o) => { if (o.isSkinnedMesh && !mesh) mesh = o; });
  if (!mesh || !bones.Head || !bones.HeadTop_End) return null;
  const sk = mesh.skeleton, hi = sk.bones.indexOf(bones.Head), ti = sk.bones.indexOf(bones.HeadTop_End);
  if (hi < 0 || ti < 0) return null;
  const at = (i) => new THREE.Vector3().setFromMatrixPosition(sk.boneInverses[i].clone().invert()); // hueso en el espacio de la malla
  const H = at(hi), Top = at(ti), span = Top.y - H.y; if (span <= 0) return null;
  const pos = mesh.geometry.attributes.position, si = mesh.geometry.attributes.skinIndex, sw = mesh.geometry.attributes.skinWeight;
  const mouthY = H.y + 0.09 * span, lowY = H.y - 0.30 * span, halfW = 0.55 * span, front = H.z + 0.04 * span / 0.156;
  const drop = 0.24 * span, d = new Float32Array(pos.count * 3); let n = 0;
  const smooth = (e0, e1, x) => { const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0))); return t * t * (3 - 2 * t); };
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), y = pos.getY(i), z = pos.getZ(i);
    if (y > mouthY + 0.01 * span || y < lowY || z < front || Math.abs(x - H.x) > halfW) continue;
    let wh = 0; for (let c = 0; c < 4; c++) if (si.getComponent(i, c) === hi) wh += sw.getComponent(i, c);
    if (wh < 0.3) continue;
    const fy = 1 - smooth(mouthY - 0.035 * span, mouthY + 0.01 * span, y);  // por encima de la boca no se mueve
    const fx = 1 - smooth(0.55 * halfW, halfW, Math.abs(x - H.x));          // se atenúa hacia las mejillas
    const fz = smooth(front, front + 0.25 * span, z);                        // solo la cara, no la nuca
    const f = fy * fx * fz * wh; if (f <= 0.001) continue;
    d[i * 3 + 1] = -drop * f; d[i * 3 + 2] = -0.05 * span * f; n++;
  }
  if (!n) return null;
  mesh.geometry.morphAttributes.position = [new THREE.BufferAttribute(d, 3)];
  mesh.geometry.morphTargetsRelative = true;
  mesh.updateMorphTargets(); mesh.morphTargetInfluences[0] = 0;
  // interior de la boca: óvalo oscuro pegado a la cara (sigue al hueso de la cabeza) que crece al abrir la mandíbula
  let zMax = -1e9, wx = 0; for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), y = pos.getY(i), z = pos.getZ(i);
    if (Math.abs(x - H.x) < 0.07 * span && y > mouthY - 0.12 * span && y < mouthY + 0.02 * span && z > zMax) zMax = z;
  }
  for (let i = 0; i < pos.count; i++) { const y = pos.getY(i), z = pos.getZ(i); if (Math.abs(y - mouthY) < 0.03 * span && z > zMax - 0.06 * span) wx = Math.max(wx, Math.abs(pos.getX(i) - H.x)); }
  const c = document.createElement('canvas'); c.width = 128; c.height = 64; const g = c.getContext('2d');
  const grad = g.createRadialGradient(64, 32, 4, 64, 32, 62); grad.addColorStop(0, 'rgba(40,8,10,1)'); grad.addColorStop(0.65, 'rgba(70,16,18,0.95)'); grad.addColorStop(1, 'rgba(70,16,18,0)');
  g.fillStyle = grad; g.beginPath(); g.ellipse(64, 32, 63, 31, 0, 0, Math.PI * 2); g.fill();
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace;
  const inner = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false }));
  inner.renderOrder = 2; inner.frustumCulled = false;
  const holder = new THREE.Group(); // en el espacio de la malla y luego pasado al del hueso Head
  holder.position.set(H.x, mouthY + AV.mouthLift * span, zMax + 0.004 * span);
  holder.applyMatrix4(sk.boneInverses[hi]); holder.add(inner); bones.Head.add(holder);
  const mw = Math.min(0.75 * span, Math.max(0.35 * span, 1.5 * wx)) * AV.mouthWide;
  inner.scale.set(mw, 0.001, 1);
  mesh.userData.mouthInner = { inner, w: mw, h: drop * 1.1, top: 0 };
  return mesh;
}
// gira un hueso para que la dirección hueso->hijo apunte a dirWorld, suavizado
function aimBone(bone, child, dirWorld, k) {
  bone.getWorldPosition(_v); child.getWorldPosition(_w); _d.subVectors(_w, _v).normalize();
  _q.setFromUnitVectors(_d, dirWorld.clone().normalize());
  bone.getWorldQuaternion(_q2); _q.multiply(_q2);                  // nueva rotación en el mundo
  bone.parent.getWorldQuaternion(_q2); _q2.invert().multiply(_q);   // pasada a local
  bone.quaternion.slerp(_q2, k); bone.updateMatrixWorld(true);
}
function buildAvatar(parent) {
  const root = new THREE.Group(); root.position.set(-0.95, 0, -0.05); root.name = 'profesor'; // delante del horno con espacio libre: el brazo no atraviesa el horno al señalar
  const body = new THREE.Group(); root.add(body);
  // anillo de estado sobre la cabeza: verde = te escucha, dorado = consulta sus fuentes
  const halo = new THREE.Mesh(new THREE.TorusGeometry(0.13, 0.007, 8, 48), new THREE.MeshBasicMaterial({ color: 0x8fd0a2, transparent: true, opacity: 0.9, toneMapped: false }));
  halo.rotation.x = Math.PI / 2; halo.position.y = AV.height + 0.12; halo.visible = false; root.add(halo);
  // flecha dorada que baja sobre el puesto del paso (además de señalarlo con el brazo)
  const arrow = new THREE.Mesh(new THREE.ConeGeometry(0.025, 0.06, 20), new THREE.MeshBasicMaterial({ color: 0xffc27a, toneMapped: false }));
  arrow.rotation.x = Math.PI; arrow.visible = false; parent.add(arrow);
  // zona para pulsar: tocar al profesor = preguntarle en voz alta
  const hit = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.3, 1.0, 12), new THREE.MeshBasicMaterial({ visible: false })); hit.position.y = 1.25; root.add(hit);
  parent.add(root);
  addInteractive(hit, { onSelect: () => profListen(), onHover: (on) => { body.scale.setScalar(on ? 1.02 : 1); } });
  const A = { root, body, halo, arrow, model: null, bones: null }; AV.obj = A; AV.pointAt = null; AV.level = 0;
  root.visible = AV.show; hit.visible = AV.show;
  loadGLB(AV.url).then((model) => {
    if (AV.obj !== A) return; // ya se salió del obrador
    model.updateMatrixWorld(true);
    const bones = rigBones(model);
    // altura: del suelo a la punta de la cabeza (en pose T la anchura engaña)
    const box = new THREE.Box3().setFromObject(model), size = box.getSize(new THREE.Vector3());
    const k = AV.height / (size.y || 1); model.scale.multiplyScalar(k);
    model.position.set(-(box.min.x + size.x / 2) * k, -box.min.y * k, -(box.min.z + size.z / 2) * k);
    model.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
    body.add(model); A.model = model; A.bones = bones;
    if (!bones) { avatarDiag('el modelo no tiene huesos con nombres Mixamo (LeftArm, Head…)'); return; }
    try { A.mouth = addMouthMorph(model, bones); } catch (e) { A.mouth = null; console.warn('Sin labios:', e.message); }
    // fija una pose de reposo con los brazos bajados: aunque falle la animación, nunca queda en pose T
    try {
      A.root.updateMatrixWorld(true);
      const down = (x) => new THREE.Vector3(x, -1, 0.06).applyQuaternion(A.root.quaternion);
      ['Left', 'Right'].forEach((S) => {
        const arm = bones[S + 'Arm'], fore = bones[S + 'ForeArm'], hand = bones[S + 'Hand']; if (!arm || !fore || !hand) return;
        const side = S === 'Left' ? 1 : -1;
        aimBone(arm, fore, down(side * 0.18), 1); aimBone(fore, hand, down(side * 0.08).add(new THREE.Vector3(0, 0, 0.25)), 1);
        arm.userData.rest = arm.quaternion.clone(); fore.userData.rest = fore.quaternion.clone();
      });
    } catch (e) { avatarDiag(e.message); }
  }).catch((e) => { console.warn('Avatar del profesor no disponible:', e.message); if (practice && practice.panel) { practice.askMsg = T('No se pudo cargar el avatar del profesor') + ' (' + e.message + ')'; practice.panel.redraw(); } });
  return A;
}
function avatarDiag(msg) {
  // diagnóstico visible en el panel (una vez): así un fallo del avatar no pasa desapercibido
  console.warn('Avatar del profesor:', msg);
  if (AV.diag) return; AV.diag = msg;
  if (practice && practice.panel) { practice.askMsg = T('Avatar del profesor') + ': ' + msg; practice.panel.redraw(); }
}
function avatarShow(on) {
  // botón «Profesor» del muelle y selector del vestíbulo: el profesor sigue hablando aunque no se vea
  AV.show = !!on;
  try { localStorage.setItem('bobmoulds.profesor_avatar', AV.show ? 'on' : 'off'); } catch (e) { /* sin almacenamiento */ }
  const A = AV.obj; if (A) { A.root.visible = AV.show; A.root.traverse((o) => { if (o.userData.onSelect) o.visible = AV.show; }); }
  const sel = document.getElementById('pref-avatar'); if (sel) sel.value = AV.show ? 'on' : 'off';
}
function avatarPoint(target, ms = 4500) { if (!AV.obj || !target) return; AV.pointAt = target; AV.pointUntil = performance.now() + ms; }
function wavEnvelope(buf) {
  // volumen (RMS) cada 1/60 s de un WAV PCM de 16 bits, normalizado a 0..1
  const dv = new DataView(buf); let off = 12, ch = 1, rate = 22050, bits = 16, data = null, len = 0;
  while (off + 8 <= dv.byteLength) {
    const id = String.fromCharCode(dv.getUint8(off), dv.getUint8(off + 1), dv.getUint8(off + 2), dv.getUint8(off + 3)), size = dv.getUint32(off + 4, true);
    if (id === 'fmt ') { ch = dv.getUint16(off + 10, true); rate = dv.getUint32(off + 12, true); bits = dv.getUint16(off + 22, true); }
    if (id === 'data') { data = off + 8; len = Math.min(size, dv.byteLength - data); break; }
    off += 8 + size + (size & 1);
  }
  if (data == null || bits !== 16) return null;
  const n = Math.floor(len / 2 / ch), win = Math.max(1, Math.floor(rate / 60)), env = new Float32Array(Math.ceil(n / win)); let max = 1e-6;
  for (let w = 0; w < env.length; w++) {
    let sum = 0, c = 0;
    for (let i = w * win; i < Math.min(n, (w + 1) * win); i++) { const v = dv.getInt16(data + i * 2 * ch, true) / 32768; sum += v * v; c++; }
    env[w] = Math.sqrt(sum / Math.max(1, c)); if (env[w] > max) max = env[w];
  }
  for (let w = 0; w < env.length; w++) env[w] = Math.min(1, env[w] / (max * 0.7));
  return env;
}
function avatarVoice(el) {
  // volumen real de la voz para animar al profesor; si el audio no está activo, la voz suena igual sin analizador
  PROF.analyser = null;
  try {
    ensureAudio(); if (!audio || audio.state !== 'running') return;
    const src = audio.createMediaElementSource(el), an = audio.createAnalyser(); an.fftSize = 512;
    src.connect(an); an.connect(audio.destination); PROF.analyser = an; PROF.buf = new Uint8Array(an.fftSize);
  } catch (e) { PROF.analyser = null; }
}
function avatarPose(A, dt, pointing) {
  const B = A.bones; if (!B) return;
  const k = Math.min(1, dt * 6), t = AV.t, lvl = AV.level;
  const local = (x, y, z) => new THREE.Vector3(x, y, z).applyQuaternion(A.root.quaternion); // del cuerpo al mundo
  // respiración en la columna y leve inclinación al hablar
  if (B.Spine1) { B.Spine1.quaternion.copy(B.Spine1.userData.rest); B.Spine1.rotateX(0.015 * Math.sin(t * 1.6) + 0.04 * lvl); }
  A.root.updateMatrixWorld(true);
  const target = pointing ? AV.pointAt.getWorldPosition(new THREE.Vector3()) : null;
  ['Left', 'Right'].forEach((S) => {
    const arm = B[S + 'Arm'], fore = B[S + 'ForeArm'], hand = B[S + 'Hand']; if (!arm || !fore || !hand) return;
    arm.getWorldPosition(_v); const side = Math.sign(_v.clone().sub(A.root.getWorldPosition(new THREE.Vector3())).applyQuaternion(A.root.quaternion.clone().invert()).x) || (S === 'Left' ? 1 : -1);
    const tSide = target ? Math.sign(target.clone().sub(A.root.position).applyQuaternion(A.root.quaternion.clone().invert()).x) || 1 : 0;
    let up, lo;
    if (target && tSide === side) { _d.subVectors(target, _v); up = _d.clone(); lo = _d.clone(); }                 // señala el puesto
    else if (PROF.listening && side > 0) { up = local(side * 0.5, -0.35, 0.35); lo = local(-side * 0.25, 0.95, 0.15); } // mano a la oreja
    else if (PROF.talking && !target) { const g = Math.sin(t * 2.2 + side); up = local(side * 0.25, -1, 0.25); lo = local(side * 0.15, -0.15 + 0.15 * g * lvl, 0.95); } // gesticula
    else { up = local(side * 0.18, -1, 0.06); lo = local(side * 0.08, -1, 0.3); }                                        // reposo
    aimBone(arm, fore, up, k); aimBone(fore, hand, lo, k);
  });
  // cabeza: te mira (o mira el puesto) y asiente con la voz
  const head = B.Head; head.quaternion.copy(head.userData.rest); head.updateMatrixWorld(true);
  const look = target || camera.getWorldPosition(new THREE.Vector3());
  head.getWorldPosition(_v); _d.subVectors(look, _v).normalize();
  const fwd = local(0, 0, 1); const ang = fwd.angleTo(_d); if (ang > 1.0) _d.lerp(fwd, 1 - 1.0 / ang).normalize();
  _q.setFromUnitVectors(fwd, _d); head.getWorldQuaternion(_q2); _q.multiply(_q2);
  head.parent.getWorldQuaternion(_q2); _q2.invert().multiply(_q);
  if (!A.headQ) A.headQ = _q2.clone(); A.headQ.slerp(_q2, Math.min(1, dt * 5));
  head.quaternion.copy(A.headQ); head.rotateX(0.07 * lvl * Math.sin(t * 7));
}
function avatarTick(dt) {
  const A = AV.obj; if (!A || !A.root.parent) return;
  const now = performance.now(); AV.t += dt;
  let lvl = 0;
  if (PROF.talking) {
    if (PROF.env && PROF.audio) { const i = Math.floor((PROF.audio.currentTime || 0) * 60); lvl = PROF.env[Math.min(PROF.env.length - 1, i)] || 0; }
    else lvl = 0.25 + 0.45 * Math.abs(Math.sin(AV.t * 11)) * Math.abs(Math.sin(AV.t * 6.3));
  }
  if (AV.debugMouth != null) lvl = AV.debugMouth;
  AV.level += (lvl - AV.level) * Math.min(1, dt * 10);
  // labios: siguen el volumen casi sin retraso (sílabas), con un umbral para que no tiemblen en silencio
  // si el analizador no da señal (audio no enrutado en las gafas), se usa un ritmo de sílabas mientras habla
  const syl = 0.35 + 0.65 * Math.max(0, Math.sin(AV.t * 12.5)) * (0.6 + 0.4 * Math.sin(AV.t * 3.7));
  let open = 0;
  if (AV.debugMouth != null) open = AV.debugMouth;
  else if (PROF.talking) { const real = lvl > 0.04 ? Math.min(1, (lvl - 0.04) * 2.2) : 0; AV.lastVoice = real > 0.05 ? AV.t : (AV.lastVoice || 0); open = (PROF.env && AV.t - AV.lastVoice < 0.6) ? real : syl; }
  AV.mouth = (AV.mouth || 0) + (open - (AV.mouth || 0)) * Math.min(1, dt * 24);
  if (A.mouth) {
    A.mouth.morphTargetInfluences[0] = AV.mouth;
    const m = A.mouth.userData.mouthInner;
    if (m) { const h = Math.max(0.0001, m.h * AV.mouth); m.inner.visible = AV.mouth > 0.03; m.inner.scale.y = h; m.inner.position.y = -h / 2; }
  }
  // el cuerpo se gira hacia ti; con esqueleto, brazos y cabeza hacen el resto
  const pointing = AV.pointAt && now < AV.pointUntil;
  camera.getWorldPosition(_v); A.root.getWorldPosition(_w);
  let yaw = Math.atan2(_v.x - _w.x, _v.z - _w.z);
  if (pointing && !A.bones) { const t = AV.pointAt.getWorldPosition(new THREE.Vector3()); yaw = yaw * 0.5 + 0.5 * Math.atan2(t.x - _w.x, t.z - _w.z); }
  let d = yaw - A.root.rotation.y; d = Math.atan2(Math.sin(d), Math.cos(d)); A.root.rotation.y += d * Math.min(1, dt * 3);
  if (A.bones && !A.poseOff && AV.show) { try { avatarPose(A, dt, pointing); } catch (e) { A.poseOff = true; avatarDiag(e.message); } }
  else { A.body.rotation.x = -0.035 * AV.level; A.body.scale.y = 1 + 0.006 * Math.sin(AV.t * 1.6) + 0.01 * AV.level; }
  // estado
  const p = practice, s = p && p.steps ? p.steps[p.i] : null;
  const thinking = PROF.thinking || !!(s && s.tipLoading);
  A.halo.visible = PROF.listening || thinking;
  if (A.halo.visible) { A.halo.material.color.set(PROF.listening ? 0x8fd0a2 : 0xd9a36c); A.halo.material.opacity = 0.55 + 0.4 * Math.sin(AV.t * 6); A.halo.rotation.z += dt * 2; }
  A.arrow.visible = !!pointing;
  if (pointing) { AV.pointAt.getWorldPosition(_w); A.arrow.position.set(_w.x, _w.y + 0.16 + Math.abs(Math.sin(AV.t * 4)) * 0.06, _w.z); A.arrow.rotation.y += dt * 2; }
}

function startPractice(which) {
  const p = practice; p.which = which; p.advice = ''; p.thinking = false; p.saved = false; p.steps = practiceSteps(p.recipe, which); p.i = 0; p.results = []; p.phase = 'step';
  p.title = which === 'montaje' ? (p.recipe.pan ? 'Formado y horneado' : 'Montaje y glaseado') : p.recipe.componentes[which].nombre;
  p.props.mold.insert.visible = false; p.props.mold.fill.scale.y = 0.001;
  if (p.props.shelf) p.props.shelf.tray.clear();
  initStep(); p.panel.redraw();
}

function initStep() {
  const p = practice, s = p.steps[p.i]; s.value = 0; s.done = false; s.retries = s.retries || 0; s.feedback = null; s.vel = 0;
  if (s.type === 'calentar') s.value = 20;
  if (s.type === 'enfriar') { s.value = s.hi + 14 + Math.round(Math.random() * 4); }
  if (s.type === 'insertar') { s.phaseT = 0; }
  if (s.type === 'hornear') { s.optT = shuffle([s.temp, s.temp + 30, s.temp - 30, s.temp + 60]); s.optM = shuffle([`${s.tmin}${s.tmax !== s.tmin ? '–' + s.tmax : ''} min`, `${s.tmin * 2} min`, `${Math.max(3, Math.round(s.tmin / 2))} min`, `${s.tmax + 15} min`]); s.pick = {}; }
  if (s.type === 'congelar') { s.opts = shuffle([`−18 °C · ${s.hmin}${s.hmax !== s.hmin ? '–' + s.hmax : ''} h`, '−5 °C · 2 h', '+4 °C · 12 h', '−18 °C · 1 h']); }
  Object.values(p.props).forEach((x) => { if (x && x.glow) x.glow.visible = false; });
  let key = s.type === 'elegir' ? s.station : s.type === 'enfriar' && s.glaze ? 'rack' : STATION[s.type];
  if (p.recipe.pan && key === 'oven') key = 'deck';
  if (s.type === 'pesar') { if (s.picked === undefined) s.picked = !p.props.shelf; if (!s.picked) key = 'shelf'; }
  const st = p.props[key]; if (st && st.glow) st.glow.visible = true; if (st && st.glow) avatarPoint(st.glow);
  if (s.type === 'pesar') p.props.scale.fill.scale.y = 0.001;
  if (s.type === 'montar' || s.type === 'amasar') { p.props.mixer.foam.scale.y = 0.15; }
  if (s.type === 'elegir') s.pick = '';
  p.answer = ''; p.askQ = ''; p.askMsg = ''; s.tip = ''; s.tipLoading = false;
  if (p.phase === 'step') profSay(T('Paso') + ' ' + (p.i + 1) + '. ' + T(stepTitle(s)) + '.');
}
function shuffle(a) { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; }

function holdFor(s) {
  if (s.type === 'pesar' && !s.picked) return null;
  if (s.type === 'pesar') { const rate = Math.max(0.6, s.target / 3.2); return { label: 'Mantén para verter', start: () => { s.vel = 0; }, hold: (dt) => { s.vel = Math.min(rate * 1.6, s.vel + rate * dt * 1.4); s.value += s.vel * dt; }, end: () => { s.coast = s.vel * 0.12; } }; }
  if (s.type === 'calentar') return { label: 'Mantén para calentar', hold: (dt) => { s.vel = Math.min(s.target > 90 ? 9 : 6, s.vel + dt * 5); s.value += s.vel * dt; }, end: () => { s.coast = s.vel * 0.6; s.vel = 0; } };
  if (s.type === 'enfriar') return { label: 'Mantén para remover', hold: (dt) => { s.value -= 2.6 * dt; } };
  if (s.type === 'montar') return { label: 'Mantén para batir', hold: (dt) => { s.value = Math.min(100, s.value + 11 * dt); } };
  if (s.type === 'amasar') return { label: 'Mantén para amasar', hold: (dt) => { s.value = Math.min(100, s.value + 9 * dt); } };
  if (s.type === 'emulsionar') return { label: 'Mantén la túrmix sumergida', hold: (dt) => { s.value += dt; } };
  if (s.type === 'dosificar') return { label: 'Mantén para dosificar', hold: (dt) => { s.vel = Math.min(0.32, s.vel + dt * 0.5); s.value = Math.min(1, s.value + s.vel * dt); }, end: () => { s.coast = s.vel * 0.08; s.vel = 0; } };
  return null;
}

function evaluate() {
  const p = practice, s = p.steps[p.i]; let score = 0, ok = false, text = '';
  if (s.type === 'pesar') {
    const err = s.value - s.target, rel = Math.abs(err) / Math.max(s.target, 0.1), tol = s.target < 10 ? 0.1 : 0.02;
    score = Math.max(0, Math.round(100 - (rel / tol) * 25)); ok = rel <= tol;
    text = `${fmt(s.value)} g de ${fmt(s.target)} g (${err >= 0 ? '+' : ''}${fmt(err)} g). ` + (ok ? 'Dentro de tolerancia.' : weighHelp(s.name));
    if (s.wrong) { score = Math.max(0, score - 15 * s.wrong); text += ` ${T('Antes cogiste')} ${s.wrong} ${T('ingrediente(s) equivocado(s) de la estantería')}.`; }
  } else if (s.type === 'calentar') {
    const d = s.value - s.target; score = Math.max(0, Math.round(100 - Math.abs(d) * 12)); ok = Math.abs(d) <= 2;
    text = `${Math.round(s.value)} °C para un objetivo de ${s.target} °C. ` + (ok ? 'Punto correcto.' : heatHelp(s.target, s.value));
  } else if (s.type === 'enfriar') {
    const v = s.value, d = v < s.lo ? s.lo - v : v > s.hi ? v - s.hi : 0; score = Math.max(0, Math.round(100 - d * 18)); ok = d === 0;
    text = `${Math.round(v * 10) / 10} °C, rango ${s.lo}–${s.hi} °C. ` + (ok ? (s.glaze ? 'Glaseado perfecto: capa fina, brillante y sin marcas.' : 'Temperatura de aplicación correcta.') : heatHelp(s.lo, v));
  } else if (s.type === 'montar') {
    const stage = WHIP_STAGES.find(([a, b]) => s.value >= a && s.value < b)[2]; ok = stage === s.goal;
    const center = s.goal === 'Semimontada' ? 42 : 68; score = stage === 'Cortada' ? 0 : Math.max(0, Math.round(100 - Math.abs(s.value - center) * 3));
    text = `Has parado en «${stage}» y la ficha pide «${s.goal.toLowerCase()}». ` + (ok ? 'Textura correcta para incorporar.' : stage === 'Cortada' ? 'La grasa se ha separado: en el obrador habría que empezar de nuevo.' : s.value < (s.goal === 'Semimontada' ? 30 : 55) ? 'Falta aire: la mousse quedará líquida y no se sostendrá.' : 'Demasiado montada: la mousse queda granulosa y pesada, y cuesta integrarla sin perder aire.');
  } else if (s.type === 'emulsionar') {
    ok = s.value >= 5 && s.value <= 12; score = ok ? 100 : Math.max(0, Math.round(100 - Math.min(Math.abs(s.value - 5), Math.abs(s.value - 12)) * 20));
    text = `${Math.round(s.value)} s de túrmix. ` + (ok ? 'Emulsión lisa y brillante, sin burbujas.' : s.value < 5 ? 'Poco tiempo: la emulsión queda inestable y puede cortarse.' : 'Demasiado tiempo: se calienta y acaba entrando aire, que deja burbujas en el glaseado.');
  } else if (s.type === 'hornear') {
    const okT = s.pick.t === s.temp, rightM = `${s.tmin}${s.tmax !== s.tmin ? '–' + s.tmax : ''} min`, mOk = s.pick.m === rightM;
    score = (okT ? 50 : 0) + (mOk ? 50 : 0); ok = okT && mOk;
    text = `La ficha indica ${s.temp} °C durante ${rightM}. ` + (ok ? 'Programa correcto.' : 'Con más temperatura se seca o se dora de más por fuera; con menos queda crudo en el centro. El tiempo corto deja la base blanda y el largo la seca.');
  } else if (s.type === 'dosificar') {
    const d = Math.abs(s.value - s.level); score = Math.max(0, Math.round(100 - d * 400)); ok = d <= 0.05;
    text = `Has llenado el ${Math.round(s.value * 100)} % del molde (objetivo ${Math.round(s.level * 100)} %). ` + (ok ? 'Dosificación regular.' : s.value > s.level ? 'Demasiada mousse: el inserto queda alto o rebosa al cerrar con la base.' : 'Poca mousse: el inserto se ve por fuera y quedan huecos.');
  } else if (s.type === 'insertar') {
    const off = Math.abs(Math.sin(s.phaseT * 2.2)); score = Math.max(0, Math.round(100 - off * 160)); ok = off <= 0.12;
    text = ok ? 'Inserto centrado: la sección queda simétrica al cortar.' : 'Inserto descentrado: al cortar se ve torcido y la capa de mousse queda fina en un lado.';
    practice.props.mold.insert.visible = true; practice.props.mold.insert.position.set(Math.sin(s.phaseT * 2.2) * 0.03, Math.max(0.01, practice.props.mold.fill.scale.y - 0.012), 0);
  } else if (s.type === 'amasar') {
    const stage = KNEAD_STAGES.find(([a, b]) => s.value >= a && s.value < b)[2]; ok = stage === s.goal;
    score = stage === 'Sobreamasada' ? 20 : Math.max(0, Math.round(100 - Math.abs(s.value - 73) * 3));
    text = `Has parado en «${stage}». ` + (ok ? 'Prueba de la ventana superada: la masa se estira en una lámina fina sin romperse.' : s.value < 62 ? 'Todavía se rompe al estirarla: le falta amasado para retener el gas.' : 'Sobreamasada: la masa se calienta, se vuelve pegajosa y pierde fuerza.');
  } else if (s.type === 'elegir') {
    ok = s.pick === s.right; score = ok ? 100 : 0;
    text = ok ? s.ok : `La ficha indica: ${s.right}. ` + s.bad;
  } else if (s.type === 'congelar') {
    const right = s.opts.find((o) => o.startsWith('−18') && !o.endsWith('1 h')); ok = s.pick === right; score = ok ? 100 : 0;
    text = ok ? 'Correcto: congelar hasta el núcleo permite desmoldar limpio y glasear sin que se funda.' : 'Así no llega a −18 °C en el núcleo: al desmoldar se deforma y el glaseado no agarra.';
  }
  s.done = true; s.feedback = { score, ok, text }; p.results.push({ type: s.type, label: stepTitle(s), score, ok, text });
  haptic(ok ? 0.4 : 1, ok ? 80 : 220); tone(ok ? 880 : 240, 1, 0.15);
  profComment(s);
  p.panel.redraw();
}

function stepTitle(s) {
  return ({ pesar: `Pesa ${fmt(s.target)} g de ${s.name}`, calentar: `Calienta a ${s.target} °C`, enfriar: s.glaze ? `Glasea entre ${s.lo} y ${s.hi} °C` : `Lleva la mezcla a ${s.lo}${s.hi !== s.lo ? '–' + s.hi : ''} °C`,
    montar: `Monta hasta «${(s.goal || '').toLowerCase()}»`, emulsionar: 'Emulsiona con la túrmix', hornear: 'Programa el horno', dosificar: s.label || 'Dosifica en el molde',
    insertar: 'Coloca el inserto centrado', congelar: 'Congela la pieza', amasar: 'Amasa hasta velo fino', elegir: s.title })[s.type];
}

function gauge(c, x, y, w, h, value, max, lo, hi, label) {
  roundRect(c, x, y, w, h, h / 2); c.fillStyle = '#26211D'; c.fill();
  const zx = x + (lo / max) * w, zw = Math.max(6, ((hi - lo) / max) * w); c.fillStyle = 'rgba(143,208,162,0.35)'; c.fillRect(zx, y, zw, h);
  const vx = x + clamp(value / max, 0, 1) * w; c.fillStyle = GOLD; c.fillRect(vx - 4, y - 8, 8, h + 16);
  if (label) { c.fillStyle = MUTED; c.font = `400 22px ${SANS}`; c.fillText(label, x, y + h + 34); }
}

function drawPractice(c, pn) {
  const p = practice; pn.background();
  c.fillStyle = GOLD; c.font = `600 24px ${SANS}`;
  if (p.phase === 'menu') {
    c.fillText('OBRADOR VIRTUAL · ' + p.recipe.id + ' · PRÁCTICA GUIADA', 56, 66);
    c.fillStyle = TEXT; c.font = `400 54px ${SERIF}`; wrap(c, p.recipe.nombre, 56, 140, pn.W - 112, 58, 1);
    c.fillStyle = MUTED; c.font = `400 28px ${SANS}`; c.fillText('Elige qué elaborar. Cada paso se puntúa y te explica el error.', 56, 190);
    const items = p.recipe.componentes.map((comp, i) => [i, comp.nombre]).concat([['montaje', p.recipe.pan ? 'Formado, fermentación final y horneado' : 'Montaje, congelado y glaseado']]);
    items.slice(0, 7).forEach(([k, name], i) => pn.button('pick-' + k, 56, 220 + i * 76, pn.W - 112, 64, (k === 'montaje' ? '★ ' : String(Number(k) + 1).padStart(2, '0') + '  ') + cut(name, 60), () => startPractice(k), { align: 'left', size: 28, radius: 16 }));
    pn.button('other', pn.W - 336, pn.H - 92, 280, 64, 'Otra receta', () => switchMode('obrador'), { size: 26 });
    return;
  }
  if (p.phase === 'summary') return drawSummary(c, pn);
  const s = p.steps[p.i], total = p.results.reduce((a, r) => a + r.score, 0);
  c.fillText(`OBRADOR · ${p.recipe.id} · ${T(p.title).toUpperCase()} · PASO ${p.i + 1}/${p.steps.length} · ${total} PTS`, 56, 66, pn.W - 112);
  c.fillStyle = '#26211D'; c.fillRect(56, 82, pn.W - 112, 8); c.fillStyle = GOLD; c.fillRect(56, 82, (pn.W - 112) * (p.i + (s.done ? 1 : 0)) / p.steps.length, 8);
  c.fillStyle = TEXT; c.font = `400 52px ${SERIF}`; wrap(c, stepTitle(s), 56, 160, pn.W - 112, 56, 1);
  // Lectura grande y medidor
  c.font = `400 96px ${SERIF}`; c.fillStyle = s.done ? (s.feedback.ok ? '#8FD0A2' : '#F0A07A') : TEXT;
  let reading = '', hint = '';
  if (s.type === 'pesar' && !s.picked) { reading = T('Coge el ingrediente'); hint = s.pickMsg || (T('Ve a la estantería de la derecha y coge') + ' «' + T(s.name) + '».'); }
  else if (s.type === 'pesar') { reading = fmt(s.value) + ' g'; gauge(c, 56, 300, pn.W - 112, 26, s.value, s.target * 1.6, s.target * (s.target < 10 ? 0.9 : 0.98), s.target * (s.target < 10 ? 1.1 : 1.02), 'Zona verde: ±' + (s.target < 10 ? '10' : '2') + ' %'); hint = 'Suelta un poco antes: lo que cae del cazo sigue sumando en la báscula.'; }
  else if (s.type === 'calentar') { reading = Math.round(s.value) + ' °C'; gauge(c, 56, 300, pn.W - 112, 26, s.value, Math.max(130, s.target + 30), s.target - 2, s.target + 2, 'Objetivo ' + s.target + ' °C · ±2 °C'); hint = 'Al soltar, la temperatura sigue subiendo un poco por la inercia del cazo.'; }
  else if (s.type === 'enfriar') { reading = (Math.round(s.value * 10) / 10) + ' °C'; gauge(c, 56, 300, pn.W - 112, 26, s.value, 70, s.lo, s.hi, 'Rango ' + s.lo + '–' + s.hi + ' °C'); hint = 'Remueve sin meter aire para que baje más rápido y aplica en cuanto entre en el rango.'; }
  else if (s.type === 'montar') { const st = WHIP_STAGES.find(([a, b]) => s.value >= a && s.value < b); reading = st[2]; const z = s.goal === 'Semimontada' ? [30, 55] : [55, 82]; gauge(c, 56, 300, pn.W - 112, 26, s.value, 100, z[0], z[1], 'Líquida → semimontada → montada firme → cortada'); hint = s.goal === 'Semimontada' ? 'Semimontada: hace picos blandos que se doblan.' : 'Montada firme: picos que se sostienen, sin llegar a granular.'; }
  else if (s.type === 'emulsionar') { reading = Math.round(s.value) + ' s'; gauge(c, 56, 300, pn.W - 112, 26, s.value, 18, 5, 12, 'Entre 5 y 12 s, con la túrmix inclinada y siempre sumergida'); hint = 'Si sale la cuchilla a la superficie entra aire: burbujas en el glaseado.'; }
  else if (s.type === 'dosificar') { reading = Math.round(s.value * 100) + ' %'; gauge(c, 56, 300, pn.W - 112, 26, s.value * 100, 100, Math.max(0, s.level * 100 - 5), Math.min(100, s.level * 100 + 5), 'Llenado del molde'); hint = 'Con la manga, del centro hacia los bordes para que no queden burbujas.'; }
  else if (s.type === 'insertar') { const off = Math.sin(s.phaseT * 2.2); reading = off > 0.12 ? '→' : off < -0.12 ? '←' : '● centro'; gauge(c, 56, 300, pn.W - 112, 26, (off + 1) * 50, 100, 44, 56, 'Pulsa cuando el inserto esté en el centro'); hint = 'Hunde el inserto congelado hasta que la mousse lo cubra por los lados.'; }
  else if (s.type === 'hornear') { reading = (s.pick.t ? s.pick.t + ' °C' : '— °C') + ' · ' + (s.pick.m || '— min'); hint = 'Elige la temperatura y el tiempo que indica la ficha.'; }
  else if (s.type === 'amasar') { const st = KNEAD_STAGES.find(([a, b]) => s.value >= a && s.value < b); reading = T(st[2]); gauge(c, 56, 300, pn.W - 112, 26, s.value, 100, 62, 85, T('Desligada → gluten en desarrollo → velo fino → sobreamasada')); hint = 'Para cuando un trozo estirado forme una lámina fina y translúcida sin romperse (prueba de la ventana).'; }
  else if (s.type === 'elegir') { reading = s.pick ? cut(s.pick, 34) : T('Elige una opción'); hint = 'Elige lo que indica la ficha de pan.'; }
  else if (s.type === 'congelar') { reading = s.pick || 'Elige el programa'; hint = 'La pieza tiene que congelarse hasta el núcleo antes de desmoldar y glasear.'; }
  c.fillStyle = s.done ? (s.feedback.ok ? '#8FD0A2' : '#F0A07A') : TEXT; c.font = `400 ${s.type === 'congelar' || s.type === 'hornear' || s.type === 'elegir' || s.type === 'amasar' || (s.type === 'pesar' && !s.picked) ? 56 : 96}px ${SERIF}`; c.fillText(reading, 56, 270);
  if (!s.done) {
    c.fillStyle = MUTED; c.font = `400 26px ${SANS}`; wrap(c, hint, 56, 400, pn.W - 112, 34, 2);
    const by = pn.H - 200, hold = holdFor(s);
    if (hold) {
      pn.button('hold', 56, by, 560, 120, hold.label, () => {}, { primary: true, size: 34, hold });
      pn.button('stop', 640, by, 260, 120, s.type === 'enfriar' ? 'Aplicar' : 'Listo', () => evaluate(), { size: 34 });
      if (s.type === 'pesar' || s.type === 'dosificar') pn.button('reset', 924, by, 270, 120, 'Repetir', () => { s.retries++; initStep(); pn.redraw(); }, { size: 30 });
    } else if (s.type === 'insertar') {
      pn.button('drop', 56, by, pn.W - 112, 120, 'Insertar ahora', () => evaluate(), { primary: true, size: 36 });
    } else if (s.type === 'hornear') {
      s.optT.forEach((t, i) => pn.button('t' + i, 56 + i * 285, 460, 270, 80, t + ' °C', () => { s.pick.t = t; pn.redraw(); }, { active: s.pick.t === t, size: 30 }));
      s.optM.forEach((m, i) => pn.button('m' + i, 56 + i * 285, 560, 270, 80, m, () => { s.pick.m = m; pn.redraw(); }, { active: s.pick.m === m, size: 30 }));
      if (s.pick.t && s.pick.m) pn.button('bake', pn.W - 336, pn.H - 92, 280, 70, 'Hornear', () => evaluate(), { primary: true, size: 30 });
    } else if (s.type === 'elegir') {
      s.opts.forEach((o, i) => pn.button('o' + i, 56 + (i % 2) * 575, 470 + Math.floor(i / 2) * 100, 560, 84, cut(o, 40), () => { s.pick = o; evaluate(); }, { size: 24 }));
    } else if (s.type === 'congelar') {
      s.opts.forEach((o, i) => pn.button('o' + i, 56 + (i % 2) * 575, 470 + Math.floor(i / 2) * 100, 560, 84, o, () => { s.pick = o; evaluate(); }, { size: 30 }));
    }
  } else {
    const f = s.feedback; roundRect(c, 56, 380, pn.W - 112, 230, 20); c.fillStyle = f.ok ? 'rgba(143,208,162,0.12)' : 'rgba(240,160,122,0.12)'; c.fill();
    c.fillStyle = f.ok ? '#8FD0A2' : '#F0A07A'; c.font = `600 30px ${SANS}`; c.fillText((f.ok ? '✓ ' : '✗ ') + f.score + ' / 100', 84, 428);
    c.fillStyle = TEXT; c.font = `400 27px ${SANS}`; wrap(c, f.text, 84, 474, pn.W - 168, 36, 4);
    drawProfesor(c, pn, 650);
    if (brainOk()) pn.button('ask', 372, pn.H - 112, pn.W - 380 - 372 - 16, 84, PROF.listening ? T('Escuchando…') : T('Pregunta al profesor'), () => profListen(), { size: 28 });
    pn.button('next', pn.W - 380, pn.H - 112, 324, 84, p.i === p.steps.length - 1 ? 'Ver resultado' : 'Siguiente →', () => { if (p.i < p.steps.length - 1) { p.i++; initStep(); } else p.phase = 'summary'; pn.redraw(); }, { primary: true, size: 32 });
    pn.button('again', 56, pn.H - 112, 300, 84, 'Repetir paso', () => { p.results.pop(); s.retries++; initStep(); pn.redraw(); }, { size: 28 });
  }
}

function drawSummary(c, pn) {
  const p = practice, total = p.results.length ? Math.round(p.results.reduce((a, r) => a + r.score, 0) / p.results.length) : 0;
  const stars = total >= 90 ? '★★★' : total >= 70 ? '★★☆' : total >= 45 ? '★☆☆' : '☆☆☆';
  c.fillText('RESULTADO · ' + p.recipe.id + ' · ' + T(p.title).toUpperCase(), 56, 66, pn.W - 112);
  c.fillStyle = GOLD; c.font = `400 76px ${SERIF}`; c.fillText(stars + '  ' + total + ' / 100', 56, 160);
  const fails = p.results.filter((r) => !r.ok);
  c.fillStyle = TEXT; c.font = `400 28px ${SANS}`;
  c.fillText(p.advice ? 'Consejo para el obrador real:' : fails.length ? 'Lo que conviene repasar:' : 'Todos los pasos dentro de tolerancia. Lista para el obrador real.', 56, 216);
  let y = 256; c.font = `400 24px ${SANS}`;
  if (p.advice) {
    c.fillStyle = '#9FC3B0'; c.font = `600 24px ${SANS}`; c.fillText('BRAINSPARK', 56, y); c.fillStyle = TEXT; c.font = `400 25px ${SANS}`;
    wrap(c, p.advice, 56, y + 38, pn.W - 112, 33, 10);
  } else fails.slice(0, brainOk() ? 3 : 5).forEach((r) => { c.fillStyle = '#F0A07A'; c.fillText('✗ ' + cut(r.label, 60) + ' · ' + r.score, 56, y); c.fillStyle = MUTED; y = wrap(c, r.text, 86, y + 32, pn.W - 150, 30, 2) + 8; });
  const by = pn.H - 112;
  if (brainOk()) pn.button('brain', 56, by - 96, pn.W - 112, 76, p.thinking ? 'BrainSpark está pensando…' : p.advice ? 'Ver los pasos a repasar' : 'Pide consejo a BrainSpark', () => {
    if (p.thinking) return;
    if (p.advice) { p.advice = ''; pn.redraw(); return; }
    p.thinking = true; pn.redraw();
    const detail = p.results.map((r) => `${r.ok ? 'OK' : 'FALLO'} ${r.label}: ${r.score}/100 · ${r.text}`).join('\n');
    fetch('/api/cerebro/preguntar', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Bobmoulds-Token': token },
      body: JSON.stringify({ ficha: p.recipe.id, pregunta: `Acabo de practicar «${p.title}» en el obrador virtual y saqué ${total}/100. Dame 2 o 3 consejos concretos para mejorar en el obrador real (máximo 70 palabras).`, contexto: detail.slice(0, 1500), idioma: I18N ? I18N.lang : 'es' }) })
      .then((r) => r.json().then((j) => { if (!r.ok) throw new Error(j.error || 'Error'); return j; }))
      .then((j) => { p.advice = j.respuesta; }).catch((e) => { p.advice = 'No se pudo consultar: ' + e.message; })
      .finally(() => { p.thinking = false; pn.redraw(); });
  }, { size: 28, radius: 16 });
  pn.button('again', 56, by, 280, 84, 'Repetir', () => startPractice(p.which), { size: 28 });
  pn.button('menu', 352, by, 300, 84, 'Otra elaboración', () => { p.phase = 'menu'; pn.redraw(); }, { size: 28 });
  if (token && token.indexOf('__') !== 0) pn.button('save', 668, by, pn.W - 724, 84, p.saved ? 'Guardado en el registro' : 'Guardar en el registro', () => {
    fetch('/api/obrador/estado', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Bobmoulds-Token': token }, body: JSON.stringify({ id: p.recipe.id, nota: `Obrador virtual · ${p.title}: ${total}/100 (${fails.length} pasos a repasar).` }) })
      .then((r) => { if (r.ok) { p.saved = true; pn.redraw(); } });
  }, { primary: !p.saved, size: 28 });
}

function practiceTick(dt) {
  const p = practice; if (!p || p.phase !== 'step') return;
  const s = p.steps[p.i]; if (!s) return;
  if (s.done) { kitchenTick(dt, s, false); return; }
  let changed = false;
  if (s.coast) { const k = Math.min(s.coast, s.coast * dt * 8 + 0.0001); if (s.type === 'calentar') s.value += k * 1.0; else s.value += k; s.coast -= k; if (s.coast < 0.001) s.coast = 0; changed = true; }
  if (s.type === 'enfriar' && !(holding && holding.step === s)) { s.value -= 0.7 * dt; changed = true; }
  if (s.type === 'insertar') { s.phaseT += dt; changed = true; }
  if (holding && holding.step === s) changed = true;
  kitchenTick(dt, s, !!(holding && holding.step === s));
  if (changed && (!p.lastDraw || performance.now() - p.lastDraw > 90)) { p.lastDraw = performance.now(); p.panel.redraw(); }
}

// ---------- sesión XR ----------
const lobby = document.getElementById('lobby'), back = document.getElementById('back'), statusEl = document.getElementById('status');
(function avatarPref() {
  const v = document.getElementById('pref-avatar'); if (!v) return;
  v.value = AV.show ? 'on' : 'off';
  v.addEventListener('change', () => avatarShow(v.value === 'on'));
})();
(function vozPref() {
  const v = document.getElementById('pref-voz'); if (!v) return;
  v.value = PROF.on ? 'on' : 'off';
  v.addEventListener('change', () => { PROF.on = v.value === 'on'; try { localStorage.setItem('bobmoulds.profesor_voz', v.value); } catch (e) { /* sin almacenamiento */ } if (!PROF.on) profStop(); });
})();
(function prefs() {
  const l = document.getElementById('pref-lang'), u = document.getElementById('pref-units');
  if (!l || !u) return;
  if (!I18N) { l.parentNode.hidden = true; return; }
  l.value = I18N.lang; u.value = I18N.units;
  l.addEventListener('change', () => I18N.set(l.value, null));
  u.addEventListener('change', () => I18N.set(null, u.value));
})();
let support = { vr: false, ar: false };
async function checkSupport() {
  if (!navigator.xr) { statusEl.innerHTML = '<b>Este navegador no tiene WebXR.</b> Puedes previsualizar con el ratón; en las Quest abre esta dirección en el navegador Meta Quest Browser.'; return; }
  try { support.vr = await navigator.xr.isSessionSupported('immersive-vr'); } catch (e) { /* no */ }
  try { support.ar = await navigator.xr.isSessionSupported('immersive-ar'); } catch (e) { /* no */ }
  if (!window.isSecureContext) statusEl.innerHTML = '<b>Conexión no segura.</b> Abre la página como http://localhost:8765/vr (cable USB) o con el enlace https del portal.';
  else statusEl.innerHTML = support.vr ? '<b>Gafas listas.</b> ' + (support.ar ? 'Passthrough disponible para la cocina.' : 'Sin passthrough: la cocina se abrirá en VR.') : 'Sin gafas detectadas: el botón abre una previsualización en la pantalla.';
}
async function enter(next) {
  ensureAudio();
  if (sala) next = sala.preferMode(next);   // si sigues al organizador, entras en lo que él está haciendo
  if (support.vr || support.ar) {
    const wantAR = next === 'cocina' && support.ar;
    try {
      const session = await navigator.xr.requestSession(wantAR ? 'immersive-ar' : 'immersive-vr', { optionalFeatures: ['local-floor', 'bounded-floor', 'hand-tracking'] });
      renderer.xr.setFoveation(1);
      await renderer.xr.setSession(session);
      session.addEventListener('end', () => { lobby.hidden = false; back.hidden = true; });
      lobby.hidden = true; await switchMode(next); setTimeout(recenter, 400); return;
    } catch (e) { statusEl.textContent = 'No se pudo abrir la sesión: ' + e.message; }
  }
  lobby.hidden = true; back.hidden = false; await switchMode(next);
}
function exitVR() { const s = renderer.xr.getSession(); if (s) s.end(); else { lobby.hidden = false; back.hidden = true; } }
back.addEventListener('click', () => { lobby.hidden = false; back.hidden = true; });
document.querySelectorAll('[data-mode]').forEach((b) => b.addEventListener('click', () => enter(b.dataset.mode)));

// ---------- sala compartida (vr/sala.js) ----------
const SHARED_MODES = ['vitrina', 'moldes', 'cocina', 'taller', 'obrador'];
function shareState() {            // lo que el organizador está mostrando
  const open = overlayGroup.children.length > 0;
  return { modo: mode, id: cur.id, receta: open ? cur.receta : null, molde: open ? cur.molde : null, ficha: open ? cur.ficha : null, giro: Math.round(carouselTarget * 1000) / 1000 };
}
let applying = Promise.resolve();
async function doApply(s) {
  if (!s || !SHARED_MODES.includes(s.modo)) return;
  const free = s.modo === 'vitrina' || s.modo === 'moldes';
  if (s.modo !== mode || (!free && (s.id || null) !== (cur.id || null))) await switchMode(s.modo, { id: s.id || undefined });
  if (free) carouselTarget = Number(s.giro) || 0;
  if (s.receta && cur.receta !== s.receta) { const r = recipeById(s.receta); if (r) openRecipe(r); }
  else if (s.molde && cur.molde !== s.molde) { if (DATA.piezas && DATA.piezas[s.molde]) openMold(s.molde, s.ficha || undefined); }
  else if (!s.receta && !s.molde && overlayGroup.children.length) { clearGroup(overlayGroup); cur.receta = cur.molde = cur.ficha = null; }
}
const applyShared = (s) => { applying = applying.then(() => doApply(s)).catch(() => {}); return applying; };
const sala = createSala({ scene, stage, camera, renderer, Panel, labelSprite, addInteractive, T, getState: shareState, applyState: applyShared,
  setYaw: (y) => { mouse.yaw = y; },
  loadData: async () => { if (DATA.fichas.length) return; await loadData(); await switchMode(mode, { id: cur.id || undefined }); } });

// ---------- bucle ----------
const clockFrame = new THREE.Clock(); const stickLatch = new WeakMap(); let lastTimerDraw = 0;
renderer.setAnimationLoop(() => {
  const dt = Math.min(clockFrame.getDelta(), 0.05), now = performance.now();
  spinning.forEach((g) => { g.rotation.y += dt * 0.35; });
  if (holding && holding.hold.hold) holding.hold.hold(dt);
  practiceTick(dt);
  if (neuro) neuro.tick(dt);
  if (mise) mise.tick(dt);
  if (renderer.xr.isPresenting) updateHands();
  avatarTick(dt);
  if (carousel) carousel.rotation.y += (carouselTarget - carousel.rotation.y) * Math.min(1, dt * 6);
  if (sala) sala.frame(dt);
  // temporizadores
  let rang = false;
  timers.forEach((t) => { if (!t.done && now >= t.end) { t.done = true; rang = true; } });
  if (rang) { tone(880, 3); haptic(1.0, 400); }
  if (timersPanel && timers.length && now - lastTimerDraw > 500) { lastTimerDraw = now; timersPanel.redraw(); }
  if (renderer.xr.isPresenting) {
    pointers.forEach((p) => updatePointer(p, p.source ? castFrom(p) : null));
    const session = renderer.xr.getSession();
    for (const src of session.inputSources) {
      const gp = src.gamepad; if (!gp) continue;
      const x = gp.axes[2] || 0, latched = stickLatch.get(src);
      if (Math.abs(x) > 0.7 && !latched) { stickLatch.set(src, true); turnCarousel(x > 0 ? -1 : 1); }
      if (Math.abs(x) < 0.3) stickLatch.set(src, false);
      const a = !!(gp.buttons[4] && gp.buttons[4].pressed);
      if (a && !stickLatch.get(gp)) recenter();
      stickLatch.set(gp, a);
    }
  } else {
    camera.rotation.set(mouse.pitch, mouse.yaw, 0, 'YXZ');
    raycaster.setFromCamera({ x: mouse.x, y: mouse.y }, camera);
    updatePointer(mousePointer, raycaster.intersectObjects(interactives.filter((o) => o.visible !== false), true)[0] || null);
    renderer.domElement.style.cursor = mousePointer.hoverObj ? 'pointer' : 'grab';
  }
  renderer.render(scene, camera);
});
window.addEventListener('resize', () => { camera.aspect = window.innerWidth / window.innerHeight; camera.updateProjectionMatrix(); renderer.setSize(window.innerWidth, window.innerHeight); });

// Atajos para pruebas desde la consola del navegador
window.bobmouldsVR = { camera, neuro: () => neuro, mise: () => mise, sala, state: shareState, switchMode, openRecipe: (id) => openRecipe(recipeById(id)), data: () => DATA, practice: () => practice, cook: () => cook, game: () => game, startPractice, initStep, evaluate, profesor: PROF, avatar: AV, pick: (name) => { const j = practice && practice.props.shelf.jars.find((x) => x.userData.name === name); if (j) pickIngredient(j); return !!j; }, profSay, profListen };

// ---------- arranque ----------
async function loadData() {
  const r = await fetch('/api/vr/datos');
  if (!r.ok) { const e = new Error('HTTP ' + r.status); e.status = r.status; throw e; }
  DATA = await r.json(); setLoading('');
}
(async function start() {
  if (I18N && I18N.ready) { try { await I18N.ready; } catch (e) { /* sigue en español */ } }
  checkSupport();
  setLoading(T('Cargando la colección…'));
  try { await loadData(); }
  catch (e) {
    if (e.status === 403) { setLoading(''); statusEl.innerHTML = '<b>Sala privada.</b> Introduce el código de tu sala más abajo para cargar la colección.'; }
    else setLoading('No se pudieron cargar los datos: ' + e.message);
  }
  const params = new URLSearchParams(location.search), wanted = params.get('modo');
  if (wanted && ['vitrina', 'moldes', 'cocina', 'taller', 'obrador', 'biblioteca', 'neuro', 'mise'].includes(wanted)) {
    lobby.hidden = true; back.hidden = false; await switchMode(wanted, { id: params.get('id') || undefined });
  } else await switchMode('vitrina');
})();
