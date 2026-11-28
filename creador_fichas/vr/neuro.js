// Neurogastronomía VR: coge ingredientes de la enciclopedia de sabores (FlavorDB2 + base propia de maridaje),
// suéltalos en el cuenco y mira cómo combinan: hilos de moléculas de aroma compartidas entre ingredientes,
// veredicto, mapa sensorial y sugerencias. Los datos vienen de /api/vr/neuro; el cálculo es neuro_core.js.
import { prepare, combine, pairOf, aromaNotes, profile, MAX_BOWL, TASTES } from './neuro_core.js';

const GROUP_COLORS = { pasteleria: '#D9A36C', fruta: '#C9475E', hierbas: '#6E9F4E', especias: '#A4552C', secos: '#B88A52', lacteos: '#D9C6A0', cereal: '#C9A66B', verdura: '#7FA05A', bebidas: '#8E6FAE', mar_carne: '#6F9FB5', otros: '#9A9A9A' };
const NOTE_COLORS = {
  'cítrico': '#E2B13C', 'limón': '#EDD34A', 'naranja': '#E0782B', floral: '#B676B1', rosa: '#D985A8', violeta: '#8E6FAE', 'jazmín': '#E8D8F0',
  dulce: '#F0B56A', caramelo: '#C27A2C', miel: '#E3B65E', afrutado: '#C9475E', fruta: '#C9475E', fresa: '#D85868', frambuesa: '#C73E5A', 'manzana': '#B8D060',
  verde: '#6E9F4E', herbal: '#6E9F4E', 'herbáceo': '#6E9F4E', menta: '#7FD0B0', fresco: '#8FD0C8', especiado: '#A4552C', clavo: '#A4552C', canela: '#B5663A',
  'anís': '#B58A4A', amaderado: '#8A6240', madera: '#8A6240', tostado: '#9C6A35', 'a fruto seco': '#B88A52', almendra: '#D9B27C', cremoso: '#EADFC0',
  mantecoso: '#EAD58A', 'lácteo': '#EADFC0', graso: '#D9C9A0', ceroso: '#CFC39A', cacao: '#7A4A34', 'café': '#8A5A3A', amargo: '#8DB06A', 'ácido': '#D6D86A',
  quemado: '#8C5B3A', ahumado: '#8A7A6A', vainilla: '#F3E6C8', coco: '#F2EBDD', 'piña': '#EFC84A', 'plátano': '#F0DD6A', 'melocotón': '#F2A66A',
};
const noteColor = (w) => NOTE_COLORS[w] || '#E8C48C';
const VERDICT = { si: ['Sí, combinan', '#8FD0A2'], probable: ['Muy probable', '#93B9D0'], posible: ['Posible', '#E3B65E'], arriesgado: ['Arriesgado', '#E08A78'], desconocido: ['Sin datos', '#B3A595'] };
const SCORE = { si: 3, probable: 2, posible: 1, arriesgado: 0, desconocido: -1 };
const LEVEL_COLOR = { alta: '#F7C98B', media: '#D9A36C', baja: '#8A7A68', nula: '#5A5047', desconocido: '#5A5047' };
const BOWL = { x: 0, y: 0.915, z: -0.78, rim: 0.22 };
const PER_PAGE = 12;
const SLOT_Y = 1.07;
const ARC_N = 24;   // puntos de cada arco entre dos esferas del cuenco
const bez = (a, c, b, u, out) => out.set((1 - u) * (1 - u) * a.x + 2 * (1 - u) * u * c.x + u * u * b.x, (1 - u) * (1 - u) * a.y + 2 * (1 - u) * u * c.y + u * u * b.y, (1 - u) * (1 - u) * a.z + 2 * (1 - u) * u * c.z + u * u * b.z);

let dataPromise = null;   // la enciclopedia se baja una sola vez por sesión
let P = null;
function loadNeuro() {
  if (P) return Promise.resolve(P);
  if (!dataPromise) {
    dataPromise = fetch('/api/vr/neuro').then((r) => { if (!r.ok) { const e = new Error('HTTP ' + r.status); e.status = r.status; throw e; } return r.json(); })
      .then((d) => { P = prepare(d); return P; }).catch((e) => { dataPromise = null; throw e; });
  }
  return dataPromise;
}

export function createNeuro(env) {
  const { THREE, camera, Panel, addInteractive, removeInteractives, labelSprite, haptic, tone, T, wrap, cut, clamp, colors } = env;
  const { GOLD, INK, TEXT, MUTED, SANS, SERIF } = colors;
  let sphereGeo = null, haloGeo = null;
  const st = {
    group: 'pasteleria', page: 0, hover: null, bowl: [], orbs: new Map(), shelfOrbs: [], dying: [], result: null, prof: null, pair: 0, sorted: [],
    sug: null, error: '', loading: true, time: 0, lastDraw: 0, dirty: { left: true, right: true, top: true, arbol: true }, focus: null, socios: new Map(), threads: [], parts: null, partMeta: [],
  };
  let root = null, panels = {}, bowlGlow = null, bridge = null, dotTexture = null;
  const tmpV = new THREE.Vector3();
  function dotTex() {
    if (dotTexture) return dotTexture;
    const cv = document.createElement('canvas'); cv.width = cv.height = 64; const x = cv.getContext('2d');
    const g = x.createRadialGradient(32, 32, 2, 32, 32, 30); g.addColorStop(0, 'rgba(255,255,255,1)'); g.addColorStop(0.45, 'rgba(255,255,255,0.7)'); g.addColorStop(1, 'rgba(255,255,255,0)');
    x.fillStyle = g; x.fillRect(0, 0, 64, 64); dotTexture = new THREE.CanvasTexture(cv); return dotTexture;
  }

  const itemColor = (it) => {
    const fam = it.f && it.f[0] && P.families.get(it.f[0]);
    return fam ? fam.color : (GROUP_COLORS[it.c] || '#D9A36C');
  };
  const groupItems = () => P.items.filter((it) => it.c === st.group);
  const pages = () => Math.max(1, Math.ceil(groupItems().length / PER_PAGE));

  // ---------- esferas ----------
  function makeOrb(index, opts = {}) {
    const it = P.items[index], color = new THREE.Color(itemColor(it));
    const g = new THREE.Group();
    const body = new THREE.Mesh(sphereGeo, new THREE.MeshStandardMaterial({ color, roughness: 0.28, metalness: 0.05, emissive: color, emissiveIntensity: 0.22 }));
    body.userData.sharedGeometry = true;
    const halo = new THREE.Mesh(haloGeo, new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.16, depthWrite: false, side: THREE.BackSide }));
    halo.userData.sharedGeometry = true;
    const sub = it.m.length ? it.m.length + ' moléculas' : 'base propia';
    const label = labelSprite([cut(it.n, 18), sub], { width: opts.small ? 0.2 : 0.22, px: 384 });
    label.position.y = -0.085; label.renderOrder = 5; label.material.depthTest = false;
    g.add(body, halo, label);
    g.userData.ing = index; g.userData.body = body; g.userData.halo = halo; g.userData.label = label;
    return g;
  }
  function setLabel(orb, inBowl) {
    const it = P.items[orb.userData.ing], old = orb.userData.label;
    const next = inBowl ? labelSprite([cut(it.n, 16)], { width: 0.19, px: 320, ratio: 0.26 })
      : labelSprite([cut(it.n, 18), it.m.length ? it.m.length + ' moléculas' : 'base propia'], { width: 0.2, px: 384 });
    next.position.y = inBowl ? 0.075 : -0.085; next.renderOrder = 5; next.material.depthTest = false;
    orb.remove(old); old.material.map.dispose(); old.material.dispose(); orb.add(next); orb.userData.label = next;
  }
  function interactiveOrb(orb, source) {
    addInteractive(orb, {
      grabbable: true, grabOnSelect: true, holdOffset: [0, 0, -0.13],
      onHover: (on) => { orb.scale.setScalar(on ? 1.18 : (st.bowl.includes(orb.userData.ing) && orb.userData.inBowl ? 0.9 : 1)); st.hover = on ? orb.userData.ing : st.hover; st.dirty.left = true; },
      onGrab: (p) => {
        if (source !== 'shelf' && orb.userData.inBowl) setLabel(orb, false);
        if (source === 'shelf') {                   // la despensa no se vacía: se coge una copia
          const copy = makeOrb(orb.userData.ing); copy.position.copy(orb.position); copy.quaternion.copy(orb.quaternion); copy.scale.copy(orb.scale);
          root.add(copy); interactiveOrb(copy, 'held'); return copy;
        }
        if (orb.userData.inBowl) { orb.userData.inBowl = false; st.bowl = st.bowl.filter((i) => i !== orb.userData.ing); st.orbs.delete(orb.userData.ing); refresh(); }
        return orb;
      },
      onDrop: (o) => drop(o),
    });
  }
  function drop(orb) {
    const world = new THREE.Vector3(); orb.getWorldPosition(world);
    root.attach(orb);                                // vuelve al grupo del modo conservando su sitio
    const p = root.worldToLocal(world.clone()); orb.position.copy(p); orb.quaternion.identity();
    const inside = Math.hypot(p.x - BOWL.x, p.z - BOWL.z) < BOWL.rim + 0.06 && p.y > BOWL.y - 0.05 && p.y < BOWL.y + 0.7;
    const ing = orb.userData.ing;
    if (inside && !st.bowl.includes(ing) && st.bowl.length < MAX_BOWL) {
      st.bowl.push(ing); st.orbs.set(ing, orb); orb.userData.inBowl = true; orb.scale.setScalar(0.9); setLabel(orb, true); st.focus = ing;
      haptic(0.5, 70); tone(520 + st.bowl.length * 60, 1, 0.12); refresh(true);
    } else {
      removeInteractives(orb); orb.userData.dying = 1; st.dying.push(orb);
      haptic(0.2, 40); tone(inside && st.bowl.includes(ing) ? 330 : 260, 1, 0.1);
      if (inside && st.bowl.length >= MAX_BOWL) { st.error = 'El cuenco admite ' + MAX_BOWL + ' ingredientes. Saca uno para añadir otro.'; st.dirty.right = true; }
    }
  }
  function addToBowl(index) {                        // desde las sugerencias: aparece directamente en el cuenco
    if (st.bowl.includes(index) || st.bowl.length >= MAX_BOWL) return;
    const orb = makeOrb(index); orb.position.set(BOWL.x, SLOT_Y + 0.25, BOWL.z); orb.scale.setScalar(0.9); setLabel(orb, true);
    root.add(orb); interactiveOrb(orb, 'bowl'); orb.userData.inBowl = true; st.bowl.push(index); st.orbs.set(index, orb);
    tone(600, 1, 0.12); haptic(0.4, 60); refresh(true);
  }
  // Receta importada desde la web (Neurogastronomía · receta a la inversa): sus ingredientes pasan al cuenco
  function loadRecipe() {
    fetch('/api/vr/neuro/receta').then((r) => (r.ok ? r.json() : {})).then((j) => {
      const ids = (j && Array.isArray(j.indices) ? j.indices : []).filter((k) => Number.isInteger(k) && k >= 0 && k < P.items.length);
      if (!ids.length) { st.recipe = ''; st.error = 'No hay receta enviada. En la web: Conocimiento › Neurogastronomía › «Enviar al cuenco de la sala VR».'; st.dirty.right = true; st.dirty.top = true; return; }
      clearBowl(); ids.slice(0, MAX_BOWL).forEach((k) => addToBowl(k)); st.focus = ids[0]; st.recipe = String(j.titulo || 'Receta importada').slice(0, 60);
      st.dirty.top = true; st.dirty.arbol = true;
    }).catch(() => { st.error = 'No se pudo leer la receta importada.'; st.dirty.right = true; });
  }
  function clearBowl() {
    for (const orb of st.orbs.values()) { removeInteractives(orb); orb.userData.dying = 1; st.dying.push(orb); }
    st.orbs.clear(); st.bowl = []; st.sug = null; st.error = ''; st.focus = null; refresh(); tone(300, 1, 0.1);
  }

  // ---------- despensa ----------
  function buildShelf() {
    st.shelfOrbs.forEach((o) => { removeInteractives(o); root.remove(o); }); st.shelfOrbs = [];
    const list = groupItems().slice(st.page * PER_PAGE, (st.page + 1) * PER_PAGE);
    list.forEach((it, k) => {
      const row = Math.floor(k / 6), col = k % 6, orb = makeOrb(it.i, { small: true });
      orb.position.set(-0.58 + col * 0.232, 1.36 - row * 0.21, -1.1 - row * 0.02); orb.userData.home = orb.position.clone();
      root.add(orb); interactiveOrb(orb, 'shelf'); st.shelfOrbs.push(orb);
    });
    st.dirty.left = true;
  }

  // ---------- hilos de moléculas ----------
  function clearThreads() {
    st.threads.forEach((t) => { root.remove(t.mesh); if (t.sprite) root.remove(t.sprite); t.mesh.geometry.dispose(); t.mesh.material.dispose(); if (t.sprite) { t.sprite.material.map.dispose(); t.sprite.material.dispose(); } });
    st.threads = [];
    if (st.parts) { root.remove(st.parts); st.parts.geometry.dispose(); st.parts.material.dispose(); st.parts = null; }
    st.partMeta = [];
    if (bridge) bridge.visible = false;
  }
  function rebuildThreads() {
    clearThreads();
    const res = st.result; if (!res || res.parejas.length === 0) return;
    const top3 = new Set(res.parejas.map((p, i) => [p.compartidas || 0, i]).sort((x, y) => y[0] - x[0]).slice(0, 3).map(([, i]) => i));
    res.parejas.forEach((pair, idx) => {
      const lvl = pair.nivel, mat = new THREE.LineBasicMaterial({ color: LEVEL_COLOR[lvl] || '#5A5047', transparent: true, opacity: lvl === 'alta' ? 0.85 : lvl === 'media' ? 0.6 : 0.3, depthWrite: false });
      // arco de 24 puntos que se recalcula en tick (las esferas giran despacio en el cuenco)
      const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(ARC_N * 3), 3));
      const mesh = new THREE.Line(geo, mat); mesh.frustumCulled = false; root.add(mesh);
      const shared = pair.compartidas || 0, radius = shared ? 0.0022 + 0.005 * Math.sqrt(Math.min(1, shared / 80)) : 0.001;
      let sprite = null;
      sprite = labelSprite([String(shared || '—'), pair.clasico ? 'clásico' : 'en común'], { width: 0.075, px: 256, ratio: 0.5 });
      sprite.renderOrder = 6; sprite.material.depthTest = false; sprite.visible = false; root.add(sprite);
      st.threads.push({ mesh, sprite, pair, idx, radius, top: top3.has(idx) });   // cifra visible en las 3 parejas más fuertes y en la elegida
      const n = shared ? clamp(Math.round(Math.sqrt(shared) * 1.5), 2, 14) : 0, words = pair.notas_comunes && pair.notas_comunes.length ? pair.notas_comunes : ['dulce'];
      for (let k = 0; k < n; k++) st.partMeta.push({ idx, t: Math.random(), speed: 0.12 + Math.random() * 0.2, dir: k % 2 ? 1 : -1, wob: Math.random() * 6.28, color: new THREE.Color(noteColor(words[k % words.length])) });
    });
    const n = st.partMeta.length;
    if (n) {
      const geo = new THREE.BufferGeometry(), pos = new Float32Array(n * 3), col = new Float32Array(n * 3);
      st.partMeta.forEach((m, i) => { col[i * 3] = m.color.r; col[i * 3 + 1] = m.color.g; col[i * 3 + 2] = m.color.b; });
      geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
      st.parts = new THREE.Points(geo, new THREE.PointsMaterial({ size: 0.022, map: dotTex(), alphaTest: 0.02, vertexColors: true, transparent: true, opacity: 0.95, depthWrite: false, blending: THREE.AdditiveBlending }));
      st.parts.frustumCulled = false; root.add(st.parts);
    }
    if (res.puentes_total) {
      bridge.visible = true; const s = 0.03 + 0.05 * Math.min(1, res.puentes_total / 40); bridge.scale.setScalar(s / 0.05);
    }
  }

  // ---------- resultados ----------
  function refresh(rebuild) {
    const idx = st.bowl.slice();
    st.result = idx.length >= 2 ? combine(P, idx) : null;
    st.prof = idx.length ? profile(P, idx) : null;
    st.sorted = st.result ? st.result.parejas.slice().sort((a, b) => ((SCORE[b.veredicto] ?? -1) - (SCORE[a.veredicto] ?? -1)) || ((b.compartidas || 0) - (a.compartidas || 0))) : [];
    st.pair = 0; st.error = rebuild ? '' : st.error; st.sug = null;
    rebuildThreads();
    const [, color] = st.result && st.result.conjunto ? VERDICT[st.result.conjunto] : [0, '#3A332C'];
    if (bowlGlow) bowlGlow.material.color.set(color);
    if (st.focus == null && st.bowl.length) st.focus = st.bowl[0];
    st.dirty.right = st.dirty.top = st.dirty.left = st.dirty.arbol = true;
  }
  function suggest() {
    if (!st.bowl.length) return;
    const have = new Set(st.bowl), out = [];
    for (const it of P.items) {
      if (it.c !== 'pasteleria' || have.has(it.i) || !it.m.length) continue;
      let sum = 0, ok = 0, mols = 0;
      for (const b of st.bowl) { const sb = P.sets[b]; if (!sb) continue; let c = 0; for (const k of it.m) if (sb.has(k)) c++; sum += c / Math.min(it.m.length, sb.size); mols += c; ok++; }
      if (ok) out.push({ i: it.i, score: sum / ok, mols: Math.round(mols / ok) });
    }
    st.sug = out.sort((a, b) => b.score - a.score).slice(0, 3); st.dirty.right = true;
  }


  // ---------- árbol de maridaje (estilo Foodpairing): el foco en el centro y sus mejores socios aromáticos ----------
  function socios(center) {
    if (st.socios.has(center)) return st.socios.get(center);
    const sc = P.sets[center], out = [];
    if (sc) P.items.forEach((it, j) => {
      if (j === center || !it.m.length) return;
      let n = 0; for (const k of it.m) if (sc.has(k)) n++;
      if (n) out.push({ j, n, c: it.c });
    });
    out.sort((x, y) => y.n - x.n);
    const per = new Map(), pick = [];
    for (const o of out) { const k = per.get(o.c) || 0; if (k >= 3) continue; per.set(o.c, k + 1); pick.push(o); if (pick.length >= 16) break; }
    st.socios.set(center, pick); return pick;
  }
  function sphere(c, x, y, r, color) {
    const g = c.createRadialGradient(x - r * 0.35, y - r * 0.4, r * 0.1, x, y, r);
    g.addColorStop(0, '#ffffffd0'); g.addColorStop(0.25, color); g.addColorStop(1, color + '99');
    c.fillStyle = g; c.beginPath(); c.arc(x, y, r, 0, 6.3); c.fill();
  }
  function drawArbol(c, pn) {
    pn.background();
    const W = pn.W, H = pn.H, f = st.focus;
    c.fillStyle = GOLD; c.font = `700 24px ${SANS}`; c.fillText('ÁRBOL DE MARIDAJE', 50, 64);
    if (f == null || !P.sets[f]) {
      c.fillStyle = TEXT; c.font = `400 52px ${SERIF}`; c.fillText('Suelta un ingrediente en el cuenco', 50, 140);
      c.fillStyle = MUTED; c.font = `400 28px ${SANS}`;
      wrap(c, f == null ? 'Aquí aparecerán sus mejores socios aromáticos: cuanto más cerca del centro, más moléculas de aroma comparten (FlavorDB2).' : 'Este ingrediente solo está en la base propia: no tiene moléculas de FlavorDB2 para buscarle socios.', 50, 200, W - 100, 38, 3);
      return;
    }
    const it = P.items[f], list = socios(f);
    c.fillStyle = TEXT; c.font = `400 50px ${SERIF}`; c.fillText(cut(it.n, 30) + ' y sus mejores socios aromáticos', 50, 126);
    c.fillStyle = MUTED; c.font = `400 25px ${SANS}`; c.fillText('Más cerca del centro = más moléculas de aroma en común · color = familia · toca un socio para echarlo al cuenco', 50, 166);
    const cx = W / 2, cy = 545, RX = 1.55, RY = 0.95, max = list.length ? list[0].n : 1, min = list.length ? list[list.length - 1].n : 0;
    c.setLineDash([6, 12]); c.strokeStyle = 'rgba(217,163,108,0.18)'; c.lineWidth = 2;
    [120, 205, 290].forEach((r) => { c.beginPath(); c.ellipse(cx, cy, r * RX, r * RY, 0, 0, 6.3); c.stroke(); });
    c.setLineDash([]);
    const order = P.data.grupos.map((g) => g.id), items = list.slice().sort((a, b) => order.indexOf(a.c) - order.indexOf(b.c) || b.n - a.n);
    const nodes = items.map((o, i) => {
      const ang = -Math.PI / 2 + (i + 0.5) * (2 * Math.PI / Math.max(1, items.length));
      const r = 125 + (max === min ? 0 : (1 - (o.n - min) / (max - min))) * 165;
      return { ...o, ang, x: cx + Math.cos(ang) * r * RX, y: cy + Math.sin(ang) * r * RY, color: GROUP_COLORS[o.c] || '#9A9A9A' };
    });
    nodes.forEach((nd) => { c.strokeStyle = nd.color; c.globalAlpha = 0.7; c.lineWidth = 2 + 8 * (nd.n / max); c.beginPath(); c.moveTo(cx, cy); c.lineTo(nd.x, nd.y); c.stroke(); c.globalAlpha = 1; });
    nodes.forEach((nd) => {
      const key = 'soc-' + nd.j, hov = pn.hoverKey === key, inBowl = st.bowl.includes(nd.j), r = 14 + 14 * (nd.n / max);
      if (hov || inBowl) { c.strokeStyle = inBowl ? '#8FD0A2' : '#F7C98B'; c.lineWidth = 4; c.beginPath(); c.arc(nd.x, nd.y, r + 8, 0, 6.3); c.stroke(); }
      sphere(c, nd.x, nd.y, r, nd.color);
      const lx = cx + Math.cos(nd.ang) * (Math.hypot((nd.x - cx) / RX, (nd.y - cy) / RY) + 46) * RX, ly = cy + Math.sin(nd.ang) * (Math.hypot((nd.x - cx) / RX, (nd.y - cy) / RY) + 46) * RY;
      c.textAlign = Math.cos(nd.ang) > 0.2 ? 'left' : Math.cos(nd.ang) < -0.2 ? 'right' : 'center';
      c.fillStyle = hov ? GOLD : TEXT; c.font = `600 25px ${SANS}`; c.fillText(cut(P.items[nd.j].n, 22), lx, ly);
      c.fillStyle = MUTED; c.font = `400 21px ${SANS}`; c.fillText(nd.n + ' en común' + (inBowl ? ' · en el cuenco' : ''), lx, ly + 26);
      c.textAlign = 'left';
      pn.buttons.push({ key, x: nd.x - r - 10, y: nd.y - r - 10, w: 2 * r + 20, h: 2 * r + 20, onClick: () => addToBowl(nd.j) });
    });
    const col = itemColor(it);
    c.globalAlpha = 0.35; sphere(c, cx, cy, 70, col); c.globalAlpha = 1; sphere(c, cx, cy, 56, col);
    c.fillStyle = INK; c.font = `700 26px ${SANS}`; c.textAlign = 'center'; c.fillText(cut(it.n, 14), cx, cy + 9);
    c.fillStyle = MUTED; c.font = `400 20px ${SANS}`; c.fillText(it.m.length + ' moléculas', cx, cy + 92); c.textAlign = 'left';
    // leyenda de familias presentes
    let lx = 50; const ly = H - 44, seen = [...new Set(nodes.map((n) => n.c))];
    seen.forEach((g) => { const name = (P.data.grupos.find((x) => x.id === g) || {}).nombre || g; c.fillStyle = GROUP_COLORS[g] || '#9A9A9A'; c.beginPath(); c.arc(lx + 9, ly - 8, 9, 0, 6.3); c.fill();
      c.fillStyle = MUTED; c.font = `400 22px ${SANS}`; c.fillText(name, lx + 26, ly); lx += 60 + c.measureText(name).width; });
    c.textAlign = 'right'; c.fillText('Fuente: FlavorDB2', W - 50, ly); c.textAlign = 'left';
  }

  // ---------- paneles ----------
  function bar(c, x, y, w, h, frac, color, track = '#2a241f') {
    c.fillStyle = track; c.fillRect(x, y, w, h); c.fillStyle = color; c.fillRect(x, y, Math.max(0, w * clamp(frac, 0, 1)), h);
  }
  function drawLeft(c, pn) {
    pn.background();
    c.fillStyle = GOLD; c.font = `600 24px ${SANS}`; c.fillText('NEUROGASTRONOMÍA · DESPENSA', 36, 56);
    c.fillStyle = MUTED; c.font = `400 25px ${SANS}`; wrap(c, 'Coge una esfera con la mano (o arrástrala con el ratón) y suéltala en el cuenco.', 36, 98, pn.W - 72, 32, 3);
    const groups = P.data.grupos;
    groups.forEach((g, i) => {
      const col = i % 2, row = Math.floor(i / 2), n = P.items.filter((it) => it.c === g.id).length;
      pn.button('g-' + g.id, 36 + col * ((pn.W - 84) / 2 + 12), 210 + row * 66, (pn.W - 84) / 2, 58, cut(g.nombre, 17) + ' · ' + n,
        () => { st.group = g.id; st.page = 0; buildShelf(); }, { size: 22, active: st.group === g.id, radius: 16 });
    });
    const y = 210 + 6 * 66 + 12;
    pn.button('prev', 36, y, 150, 56, '← Antes', () => { st.page = (st.page + pages() - 1) % pages(); buildShelf(); }, { size: 24 });
    pn.button('next', pn.W - 186, y, 150, 56, 'Más →', () => { st.page = (st.page + 1) % pages(); buildShelf(); }, { size: 24 });
    c.fillStyle = MUTED; c.font = `400 24px ${SANS}`; c.textAlign = 'center'; c.fillText((st.page + 1) + ' / ' + pages(), pn.W / 2, y + 36); c.textAlign = 'left';
    // ficha del ingrediente señalado (o del último tocado)
    const idx = st.hover != null ? st.hover : (st.bowl.length ? st.bowl[st.bowl.length - 1] : null), top = y + 92;
    c.strokeStyle = '#3A332C'; c.lineWidth = 2; c.beginPath(); c.moveTo(36, top - 16); c.lineTo(pn.W - 36, top - 16); c.stroke();
    if (idx == null) { c.fillStyle = MUTED; c.font = `400 25px ${SANS}`; wrap(c, 'Señala una esfera para ver qué huele en ella.', 36, top + 16, pn.W - 72, 32, 3); return; }
    const it = P.items[idx], gname = (groups.find((g) => g.id === it.c) || {}).nombre || '';
    c.fillStyle = TEXT; c.font = `400 44px ${SERIF}`; let yy = wrap(c, it.n, 36, top + 30, pn.W - 72, 48, 2);
    c.fillStyle = GOLD; c.font = `600 22px ${SANS}`; c.fillText(String(gname).toUpperCase() + (it.en && it.en !== it.n ? ' · ' + it.en : ''), 36, yy + 2); yy += 44;
    c.fillStyle = TEXT; c.font = `400 26px ${SANS}`;
    if (it.m.length) { c.fillText(it.m.length + ' moléculas de aroma (FlavorDB2)', 36, yy); yy += 38; c.fillStyle = MUTED; yy = wrap(c, 'Huella aromática: ' + aromaNotes(P, idx, 5).join(', '), 36, yy, pn.W - 72, 32, 3) + 8; }
    else { c.fillStyle = MUTED; yy = wrap(c, 'Solo está en la base propia de maridaje: no tiene moléculas de FlavorDB2. Se compara por compuestos orientativos.', 36, yy, pn.W - 72, 32, 4) + 8; }
    if (it.g && it.g.length) { c.fillStyle = TEXT; c.font = `400 25px ${SANS}`; wrap(c, 'Gustos: ' + it.g.join(', '), 36, yy, pn.W - 72, 32, 2); }
  }

  function roundPill(c, x, y, w, h, color) { c.beginPath(); c.roundRect(x, y, w, h, h / 2); c.globalAlpha = 0.22; c.fillStyle = color; c.fill(); c.globalAlpha = 0.8; c.strokeStyle = color; c.lineWidth = 2; c.stroke(); c.globalAlpha = 1; }
  function roundPillFill(c, x, y, w, h) { c.beginPath(); c.roundRect(x, y, w, h, h / 2); c.fill(); }
  // diagrama de Venn proporcional: tamaño de cada círculo = sus moléculas; el solape = las que comparten
  function venn(c, y, sel, na, nb) {
    const R = 92, ra = R * Math.sqrt(na / Math.max(na, nb)), rb = R * Math.sqrt(nb / Math.max(na, nb));
    const share = sel.compartidas / Math.max(1, Math.min(na, nb)), dist = (ra + rb) * (1 - 0.55 * clamp(share, 0, 1)) + 6;
    const cx = 450, cy = y + R + 10, xa = cx - dist / 2, xb = cx + dist / 2;
    const ca = itemColor(P.items[sel.ia]), cb = itemColor(P.items[sel.ib]);
    [[xa, ra, ca], [xb, rb, cb]].forEach(([x, r, col]) => { c.globalAlpha = 0.42; c.fillStyle = col; c.beginPath(); c.arc(x, cy, r, 0, 6.3); c.fill(); c.globalAlpha = 0.9; c.strokeStyle = col; c.lineWidth = 3; c.stroke(); c.globalAlpha = 1; });
    c.textAlign = 'center';
    c.fillStyle = TEXT; c.font = `600 26px ${SANS}`; c.fillText(String(na - sel.compartidas), xa - ra * 0.45, cy + 9); c.fillText(String(nb - sel.compartidas), xb + rb * 0.45, cy + 9);
    c.font = `400 52px ${SERIF}`; c.fillText(String(sel.compartidas), cx, cy + 8); c.font = `400 19px ${SANS}`; c.fillText('en común', cx, cy + 34);
    c.fillStyle = MUTED; c.font = `400 20px ${SANS}`; c.fillText(cut(sel.a, 16) + ' · ' + na, xa - ra * 0.3, cy + R + 36); c.fillText(cut(sel.b, 16) + ' · ' + nb, xb + rb * 0.3, cy + R + 36);
    c.textAlign = 'left';
    return cy + R + 76;
  }
  function drawRight(c, pn) {
    pn.background();
    c.fillStyle = GOLD; c.font = `600 24px ${SANS}`; c.fillText('¿CÓMO COMBINAN?', 40, 56);
    const names = st.bowl.map((i) => P.items[i].n);
    if (!names.length) { c.fillStyle = MUTED; c.font = `400 28px ${SANS}`; wrap(c, 'El cuenco está vacío. Suelta aquí dos o más ingredientes y verás cómo se relacionan sus moléculas de aroma.', 40, 110, pn.W - 80, 38, 5); return; }
    c.fillStyle = TEXT; c.font = `400 30px ${SERIF}`; let y = wrap(c, names.join('  +  '), 40, 104, pn.W - 80, 38, 3) + 4;
    const res = st.result;
    if (!res) { c.fillStyle = MUTED; c.font = `400 26px ${SANS}`; y = wrap(c, 'Añade otro ingrediente para compararlos.', 40, y + 10, pn.W - 80, 34, 2); }
    else {
      const [label, color] = VERDICT[res.conjunto || 'desconocido'];
      c.fillStyle = color; c.font = `400 64px ${SERIF}`; c.fillText(label, 40, y + 62); y += 86;
      if (res.eslabon_debil) { c.fillStyle = '#E08A78'; c.font = `400 24px ${SANS}`; y = wrap(c, 'Eslabón débil: ' + res.eslabon_debil.a + ' + ' + res.eslabon_debil.b + '.', 40, y, pn.W - 80, 30, 2) + 4; }
      const rows = st.sorted.slice(0, 4);
      rows.forEach((p, k) => {
        const [vl, vc] = VERDICT[p.veredicto] || VERDICT.desconocido, rowY = y + k * 64;
        pn.button('pair-' + k, 40, rowY, pn.W - 80, 58, '', () => { st.pair = k; highlight(); st.dirty.right = true; }, { radius: 14, active: false });
        c.fillStyle = vc; c.beginPath(); c.arc(70, rowY + 29, 9, 0, 6.3); c.fill();
        c.fillStyle = st.pair === k ? GOLD : TEXT; c.font = `${st.pair === k ? 600 : 400} 25px ${SANS}`; c.fillText(cut(p.a + ' + ' + p.b, 27), 94, rowY + 37);
        c.fillStyle = MUTED; c.font = `400 22px ${SANS}`; c.textAlign = 'right'; c.fillText((p.compartidas != null ? p.compartidas + ' mol. · ' : '') + vl, pn.W - 56, rowY + 37); c.textAlign = 'left';
      });
      y += rows.length * 64 + 8;
      if (st.sorted.length > rows.length) { c.fillStyle = MUTED; c.font = `400 22px ${SANS}`; c.fillText('…y ' + (st.sorted.length - rows.length) + ' parejas más (los hilos del cuenco las muestran todas)', 40, y + 14); y += 30; }
      const sel = st.sorted[st.pair];
      if (sel) {
        c.strokeStyle = '#3A332C'; c.lineWidth = 2; c.beginPath(); c.moveTo(40, y); c.lineTo(pn.W - 40, y); c.stroke(); y += 34;
        c.fillStyle = TEXT; c.font = `400 25px ${SANS}`; y = wrap(c, sel.veredicto_texto, 40, y, pn.W - 80, 32, 4) + 6;
        const sa = P.sets[sel.ia], sb = P.sets[sel.ib];
        if (sa && sb && sel.compartidas != null) y = venn(c, y + 6, sel, sa.size, sb.size);
        if (sel.ejemplos && sel.ejemplos.length) {
          c.fillStyle = GOLD; c.font = `600 21px ${SANS}`; c.fillText('MOLÉCULAS QUE LOS UNEN', 40, y + 4); y += 40;
          sel.ejemplos.slice(0, 4).forEach((e) => {
            c.fillStyle = noteColor(e.notas[0]); c.beginPath(); c.arc(52, y - 8, 9, 0, 6.3); c.fill();
            c.fillStyle = TEXT; c.font = `500 23px ${SANS}`; c.fillText(cut(e.nombre, 34), 72, y);
            let x = 72; e.notas.slice(0, 3).forEach((w) => { c.font = `500 19px ${SANS}`; const tw = c.measureText(w).width + 26;
              roundPill(c, x, y + 12, tw, 30, noteColor(w)); c.fillStyle = TEXT; c.fillText(w, x + 13, y + 34); x += tw + 8; });
            y += 82;
          });
        }
        if (sel.notas_comunes && sel.notas_comunes.length) {
          c.fillStyle = GOLD; c.font = `600 21px ${SANS}`; c.fillText('NOTAS QUE COMPARTEN', 40, y); y += 16;
          let x = 40; sel.notas_comunes.slice(0, 5).forEach((w) => { c.font = `600 21px ${SANS}`; const tw = c.measureText(w).width + 30;
            if (x + tw > pn.W - 40) { x = 40; y += 44; } c.fillStyle = noteColor(w); roundPillFill(c, x, y, tw, 36); c.fillStyle = INK; c.fillText(w, x + 15, y + 25); x += tw + 10; });
          y += 52;
        }
      }
      if (res.puentes_total) { c.fillStyle = '#F7C98B'; c.font = `400 24px ${SANS}`; y = wrap(c, 'Puente común a todos: ' + res.puentes_total + ' moléculas (' + res.puentes.slice(0, 3).map((x) => x.nombre).join(', ') + ').', 40, y + 8, pn.W - 80, 30, 3) + 4; }
    }
    if (st.error) { c.fillStyle = '#E08A78'; c.font = `400 24px ${SANS}`; y = wrap(c, st.error, 40, y + 8, pn.W - 80, 30, 2); }
    if (st.sug) {
      c.fillStyle = GOLD; c.font = `600 21px ${SANS}`; c.fillText('SUGERENCIAS POR MOLÉCULAS COMPARTIDAS', 40, y + 30); y += 44;
      st.sug.forEach((s, k) => pn.button('sug-' + k, 40, y + k * 60, pn.W - 80, 54, '+ ' + cut(P.items[s.i].n, 20) + ' · ~' + s.mols + ' mol.', () => addToBowl(s.i), { size: 24, align: 'left', radius: 14 }));
    }
    const by = pn.H - 150;
    if (!st.sug) pn.button('sug', 40, by, 300, 64, 'Sugerir pareja', () => { suggest(); }, { size: 26, primary: true });
    else pn.button('sug-off', 40, by, 300, 64, 'Ocultar sugerencias', () => { st.sug = null; st.dirty.right = true; }, { size: 24 });
    pn.button('clear', pn.W - 340, by, 300, 64, 'Vaciar cuenco', () => clearBowl(), { size: 26 });
    c.fillStyle = MUTED; c.font = `400 19px ${SANS}`; wrap(c, 'Hipótesis del food pairing (Ahn y otros, 2011): compartir moléculas ayuda a encontrar parejas, no garantiza que gusten. Cata siempre en pequeño.', 40, pn.H - 58, pn.W - 80, 24, 2);
  }
  function drawTop(c, pn) {
    pn.background();
    pn.button('recolocar', pn.W - 300, 18, 260, 50, 'Recolocar ventanas', () => placePanels(), { size: 20 });
    pn.button('receta', pn.W - 545, 14, 230, 44, 'Receta importada', () => loadRecipe(), { size: 19 });
    c.fillStyle = st.recipe ? GOLD : MUTED; c.font = `400 16px ${SANS}`; c.textAlign = 'right';
    c.fillText(st.recipe ? cut('Receta: ' + st.recipe, 52) : 'Mover: agarra o pellizca la ventana', pn.W - 40, 92); c.textAlign = 'left';
    c.fillStyle = GOLD; c.font = `600 22px ${SANS}`; c.fillText('MAPA SENSORIAL DEL CUENCO · MODELO SENCILLO', 40, 46);
    c.fillStyle = MUTED; c.font = `400 21px ${SANS}`; c.fillText('El cerebro construye el sabor sumando gusto, aroma por vía retronasal, trigémino y textura.', 40, 78);
    const prof = st.prof;
    if (!prof) { c.fillStyle = MUTED; c.font = `400 26px ${SANS}`; c.fillText('Suelta ingredientes en el cuenco para ver su mapa.', 40, 140); return; }
    // columna izquierda: gustos por vía
    let y = 112; const bx = 300, bw = 230;
    prof.senses.forEach(([name, items]) => {
      c.fillStyle = GOLD; c.font = `600 19px ${SANS}`; c.fillText(T(name).toUpperCase(), 40, y); y += 10;
      items.forEach(([key, frac]) => {
        const label = (TASTES.find((t) => t[0] === key) || [key, key])[1];
        c.fillStyle = TEXT; c.font = `400 23px ${SANS}`; c.fillText(label, 40, y + 24);
        bar(c, bx, y + 8, bw, 16, frac, key === 'dulce' ? '#F0B56A' : key === 'acido' ? '#D6D86A' : key === 'amargo' ? '#8DB06A' : key === 'salado' ? '#93B9D0' : key === 'graso' ? '#EADFC0' : key === 'picante' ? '#E0603A' : '#8FD0C8');
        y += 30;
      });
      y += 22;
    });
    c.fillStyle = MUTED; c.font = `400 19px ${SANS}`; c.fillText(prof.conocidos + ' de ' + prof.total + ' con gustos en la base propia', 40, y - 6);
    // columna central: familias de aroma
    const fx = 610; c.fillStyle = GOLD; c.font = `600 19px ${SANS}`; c.fillText('FAMILIAS DE AROMA', fx, 116);
    const fams = Object.entries(prof.familias).sort((a, b) => b[1] - a[1]).slice(0, 6); let fy = 124;
    if (!fams.length) { c.fillStyle = MUTED; c.font = `400 22px ${SANS}`; c.fillText('Sin datos en la base propia.', fx, fy + 30); }
    fams.forEach(([id, n]) => {
      const f = P.families.get(id) || { nombre: id, color: GOLD };
      c.fillStyle = TEXT; c.font = `400 22px ${SANS}`; c.fillText(cut(f.nombre, 16), fx, fy + 26); bar(c, fx + 200, fy + 8, 170, 18, n / Math.max(1, prof.conocidos), f.color); fy += 36;
    });
    // columna derecha: notas dominantes y avisos
    const nx = 1030; c.fillStyle = GOLD; c.font = `600 19px ${SANS}`; c.fillText('RUEDA DE AROMAS DEL CUENCO', nx, 116);
    // todas las moléculas del cuenco (sin repetir) y sus cuatro primeras notas
    const mols = new Set(); st.bowl.forEach((i) => P.items[i].m.forEach((k) => mols.add(k)));
    const counts = new Map(); mols.forEach((k) => P.mols[k].w.slice(0, 4).forEach((w) => counts.set(w, (counts.get(w) || 0) + 1)));
    const notes = [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 14);
    if (!notes.length) { c.fillStyle = MUTED; c.font = `400 22px ${SANS}`; c.fillText('Sin moléculas de FlavorDB2.', nx, 156); }
    else {
      const wx = nx + 130, wy = 330, top = notes[0][1], n = notes.length;
      notes.forEach(([w, v], i) => { const a0 = -Math.PI / 2 + i * 2 * Math.PI / n, a1 = a0 + 2 * Math.PI / n - 0.05, r1 = 38 + 140 * Math.sqrt(v / top);
        c.fillStyle = noteColor(w); c.beginPath(); c.arc(wx, wy, r1, a0, a1); c.arc(wx, wy, 38, a1, a0, true); c.closePath(); c.fill(); });
      notes.slice(0, 8).forEach(([w, v], i) => { const yy = 170 + i * 34; c.fillStyle = noteColor(w); c.beginPath(); c.arc(nx + 300, yy - 7, 8, 0, 6.3); c.fill();
        c.fillStyle = TEXT; c.font = `400 22px ${SANS}`; c.fillText(cut(w, 13), nx + 316, yy); });
      c.fillStyle = MUTED; c.font = `400 19px ${SANS}`; c.fillText(mols.size + ' moléculas distintas en el cuenco', nx, 540);
    }
    if (prof.avisos.length) { c.fillStyle = '#E3B65E'; c.font = `400 20px ${SANS}`; wrap(c, prof.avisos[0], 40, 548, 940, 26, 1); }
  }
  function drawLoading(c, pn) {
    pn.background(); c.fillStyle = GOLD; c.font = `600 26px ${SANS}`; c.fillText('NEUROGASTRONOMÍA', 40, 70);
    c.fillStyle = st.error ? '#E08A78' : TEXT; c.font = `400 34px ${SERIF}`;
    wrap(c, st.error || 'Cargando la enciclopedia de sabores…', 40, 140, pn.W - 80, 44, 3);
  }

  // ---------- escena ----------
  function highlight() {
    st.threads.forEach((t) => { const on = st.sorted[st.pair] && t.pair === st.sorted[st.pair]; t.mesh.material.opacity = on ? 1 : (t.pair.nivel === 'alta' ? 0.85 : t.pair.nivel === 'media' ? 0.6 : 0.3); t.sel = !!on; });
  }
  // ---------- ventanas: sitio por defecto, soltar y mirar hacia ti ----------
  const SITIO = { left: [[-0.9, 1.3, -1.1], 0.42], right: [[0.97, 1.32, -1.1], -0.42], arbol: [[0, 2.08, -1.6], 0], top: [[-1.62, 1.28, -0.42], 1.0] };
  function placePanels() {
    Object.entries(SITIO).forEach(([k, [p, ry]]) => {
      const pn = panels[k]; if (!pn) return;
      root.attach(pn.mesh); pn.mesh.position.set(p[0], p[1], p[2]); pn.mesh.rotation.set(0, ry, 0);
    });
  }
  function dropPanel(m) {
    const w = new THREE.Vector3(); m.getWorldPosition(w);
    root.attach(m);                                   // se queda donde la sueltas
    const cam = new THREE.Vector3(); camera.getWorldPosition(cam);
    m.lookAt(cam.x, w.y, cam.z);                      // vertical y de cara a quien la ha movido
    haptic(0.25, 30);
  }
  function buildScene() {
    sphereGeo = new THREE.SphereGeometry(0.04, 28, 20); haloGeo = new THREE.SphereGeometry(0.052, 20, 14);
    const wood = new THREE.MeshStandardMaterial({ color: 0x4a3426, roughness: 0.7 });
    const table = new THREE.Mesh(new THREE.BoxGeometry(1.5, 0.05, 0.8), wood); table.position.set(0, 0.86, -0.78); root.add(table);
    const legs = new THREE.Mesh(new THREE.BoxGeometry(1.4, 0.84, 0.66), new THREE.MeshStandardMaterial({ color: 0x2a201a })); legs.position.set(0, 0.42, -0.78); root.add(legs);
    const profile = [[0.001, 0], [0.07, 0.005], [0.15, 0.03], [0.2, 0.09], [0.225, 0.17], [0.23, 0.2]];
    const bowl = new THREE.Mesh(new THREE.LatheGeometry(profile.map(([x, y]) => new THREE.Vector2(x, y)), 56),
      new THREE.MeshPhysicalMaterial({ color: 0xdfe9ef, transparent: true, opacity: 0.28, roughness: 0.08, side: THREE.DoubleSide, depthWrite: false }));
    bowl.position.set(BOWL.x, BOWL.y, BOWL.z); root.add(bowl);
    bowlGlow = new THREE.Mesh(new THREE.TorusGeometry(0.23, 0.006, 8, 72), new THREE.MeshBasicMaterial({ color: '#3A332C' }));
    bowlGlow.rotation.x = Math.PI / 2; bowlGlow.position.set(BOWL.x, BOWL.y + 0.2, BOWL.z); root.add(bowlGlow);
    bridge = new THREE.Mesh(new THREE.SphereGeometry(0.05, 20, 14), new THREE.MeshBasicMaterial({ color: '#F7C98B', transparent: true, opacity: 0.35, depthWrite: false, blending: THREE.AdditiveBlending }));
    bridge.position.set(BOWL.x, SLOT_Y, BOWL.z); bridge.visible = false; root.add(bridge);
    panels.left = new Panel(0.66, 1.0, 700); panels.left.draw(drawLeft);
    panels.right = new Panel(0.86, 1.6, 900); panels.right.draw(drawRight);
    panels.top = new Panel(1.5, 0.58, 1500); panels.top.draw(drawTop);
    panels.arbol = new Panel(1.7, 1.0, 1700); panels.arbol.draw(drawArbol);
    Object.values(panels).forEach((pn) => {
      root.add(pn.mesh);
      // ventanas movibles: botón lateral (agarrar) en las gafas, o arrastrar con el ratón fuera de los botones
      addInteractive(pn.mesh, { grabbable: true, home: root, onDrop: (m) => dropPanel(m) });
    });
    placePanels();
    buildShelf(); refresh(true);
  }

  return {
    build(group) {
      root = group; panels = {};
      const wait = new Panel(1.0, 0.3, 900); wait.draw(drawLoading); wait.mesh.position.set(0, 1.5, -1.0); root.add(wait.mesh); panels.wait = wait;
      loadNeuro().then(() => {
        if (!root || root !== group || panels.wait !== wait) return;
        root.remove(wait.mesh); delete panels.wait; st.loading = false; buildScene();
      }).catch((e) => {
        st.error = e.status === 403 ? 'Entra primero en una sala con su código para cargar la enciclopedia.' : 'No se pudo cargar la enciclopedia de sabores: ' + e.message; wait.redraw();
      });
    },
    tick(dt) {
      if (st.loading || !root) return;
      st.time += dt;
      const n = st.bowl.length;
      st.bowl.forEach((ing, k) => {
        const orb = st.orbs.get(ing); if (!orb || !orb.userData.inBowl || orb.parent !== root) return;
        // constelación: las esferas flotan sobre el borde del cuenco, separadas para que se lean los puentes
        const a = (k / Math.max(1, n)) * Math.PI * 2 + st.time * 0.08, r = n === 1 ? 0 : 0.2 + 0.015 * Math.max(0, n - 3);
        const target = { x: BOWL.x + Math.cos(a) * r, y: SLOT_Y + 0.05 + Math.sin(st.time * 1.3 + k) * 0.008, z: BOWL.z + Math.sin(a) * r };
        const f = Math.min(1, dt * 7); orb.position.x += (target.x - orb.position.x) * f; orb.position.y += (target.y - orb.position.y) * f; orb.position.z += (target.z - orb.position.z) * f;
      });
      for (let i = st.dying.length - 1; i >= 0; i--) {
        const o = st.dying[i]; o.userData.dying -= dt * 5; o.scale.setScalar(Math.max(0.001, o.userData.dying));
        if (o.userData.dying <= 0) { if (o.parent) o.parent.remove(o); st.dying.splice(i, 1); }
      }
      // hilos y partículas entre las esferas del cuenco
      const up = new THREE.Vector3(0, 1, 0), a = new THREE.Vector3(), b = new THREE.Vector3(), d = new THREE.Vector3();
      st.threads.forEach((t) => {
        const oa = st.orbs.get(t.pair.ia), ob = st.orbs.get(t.pair.ib); t.live = !!(oa && ob && oa.parent === root && ob.parent === root);
        t.mesh.visible = t.live; if (t.sprite) t.sprite.visible = t.live && (t.top || !!t.sel); if (!t.live) return;
        a.copy(oa.position); b.copy(ob.position); d.subVectors(b, a); const len = Math.max(0.001, d.length());
        // punto de control por encima del centro: arco más alto cuanto más separadas y algo más si es la pareja elegida
        if (!t.c) t.c = new THREE.Vector3();
        t.c.copy(a).addScaledVector(d, 0.5); t.c.y += 0.05 + len * 0.55 + (t.sel ? 0.03 : 0) + (t.idx % 3) * 0.012;
        const arr = t.mesh.geometry.attributes.position, q = new THREE.Vector3();
        for (let i = 0; i < ARC_N; i++) { bez(a, t.c, b, i / (ARC_N - 1), q); arr.setXYZ(i, q.x, q.y, q.z); }
        arr.needsUpdate = true;
        if (t.sprite) { bez(a, t.c, b, 0.5, t.sprite.position); t.sprite.position.y += 0.03; const k = t.sel ? 1.35 : 1; t.sprite.scale.set(0.075 * k, 0.0375 * k, 1); }
        t.a = oa.position; t.b = ob.position;
      });
      if (st.parts) {
        const pos = st.parts.geometry.attributes.position;
        st.partMeta.forEach((m, i) => {
          const t = st.threads[m.idx]; if (!t || !t.live) { pos.setXYZ(i, 0, -5, 0); return; }
          m.t = (m.t + dt * m.speed * m.dir + 1) % 1; const w = Math.sin(st.time * 4 + m.wob) * 0.004;
          bez(t.a, t.c, t.b, m.t, tmpV); pos.setXYZ(i, tmpV.x + w, tmpV.y + w * 0.7, tmpV.z);
        });
        pos.needsUpdate = true;
      }
      if (bridge && bridge.visible) { bridge.material.opacity = 0.28 + 0.1 * Math.sin(st.time * 2.2); bridge.rotation.y += dt; }
      // redibujo de paneles solo si algo cambió (y sin pasarse de frecuencia)
      const now = performance.now();
      if (now - st.lastDraw > 90) {
        for (const key of ['left', 'right', 'top', 'arbol']) if (st.dirty[key] && panels[key]) { st.dirty[key] = false; st.lastDraw = now; panels[key].redraw(); if (key === 'right') highlight(); }
      }
    },
    // para las pruebas automáticas
    debug: { panels: () => panels, state: st, addToBowl, suggest, clearBowl, loadRecipe, data: () => P, makeOrb, drop, pairOf: (a, b) => pairOf(P, a, b), setGroup: (g) => { st.group = g; st.page = 0; buildShelf(); } },
  };
}
