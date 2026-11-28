// Formación · Mise en place: una cocina en 3D (pantalla y gafas) donde cada puesto deja su material y sus productos en su sitio
// y completa sus tareas (picar, preelaborar, controlar) antes del servicio. Los datos vienen de /api/mise (editables en la web).

const DEG = Math.PI / 180;
const RADIUS = 2.6;
// zona → [ángulo desde el frente (grados, + a la derecha), tipo de mueble, color del rótulo]
const LAYOUT = {
  fria: [-38, 'mesa', '#8fd0a2'], refri_fria: [-60, 'bajo', '#8fd0a2'], economato: [-84, 'estante_secos', '#d9a36c'],
  camara: [-112, 'camara', '#93b9d0'], estante: [-145, 'estante', '#b3a595'], pase: [0, 'pase', '#f3ece4'],
  fogones: [38, 'fogones', '#e2725f'], refri_caliente: [60, 'bajo', '#e2725f'], horno: [84, 'horno', '#e2725f'],
  postres: [112, 'mesa_postres', '#d9a36c'], abatidor: [145, 'abatidor', '#93b9d0'],
};
const PUESTO_COLOR = { fria: '#8fd0a2', caliente: '#e2725f', postres: '#d9a36c' };
const TIPO_COLOR = { higiene: '#93b9d0', control: '#b3a595', picar: '#8fd0a2', preelaboracion: '#d9a36c' };
const TIPO_NOMBRE = { higiene: 'Higiene', control: 'Control', picar: 'Picar y cortar', preelaboracion: 'Preelaborar' };
const PER_TRAY = 12, PER_TASKS = 7;

export function createMise(env) {
  const { THREE, camera, Panel, addInteractive, removeInteractives, labelSprite, haptic, tone, wrap, cut, colors, token, kit, renderer, scene } = env;
  const { GOLD, INK, TEXT, MUTED, SANS, SERIF } = colors;
  const params = new URLSearchParams(location.search);
  const st = {
    data: null, puesto: ['fria', 'caliente', 'postres'].includes(params.get('puesto')) ? params.get('puesto') : null,
    persona: (params.get('persona') || '').slice(0, 60), done: new Set(), selected: null, page: 0, taskPage: 0, errors: 0, wrong: new Map(),
    msg: '', msgColor: MUTED, start: 0, finished: false, registered: false, flying: [], time: 0, loadErr: '',
  };
  let root = null, panels = {}, zones = {}, trayObjs = [], stationSlots = {};
  const zonePos = (z) => { const a = LAYOUT[z][0] * DEG, r = z === 'pase' ? RADIUS + 0.45 : RADIUS; return new THREE.Vector3(Math.sin(a) * r, 0, -Math.cos(a) * r); };
  const items = () => st.data && st.puesto ? ['material', 'productos'].flatMap((k) => st.data.puestos[st.puesto][k].map((x) => ({ ...x, kind: k }))) : [];
  const tasks = () => (st.data && st.puesto ? st.data.puestos[st.puesto].tareas : []);
  const pending = () => items().filter((x) => !st.done.has(x.id));

  // ---------- cocina: muebles hechos con primitivas y las texturas del obrador ----------
  function materials() {
    const T = kit.kitTextures();
    return {
      steel: new THREE.MeshStandardMaterial({ color: 0xc8cacd, metalness: 1, roughness: 0.32, roughnessMap: T.brushed }),
      dark: new THREE.MeshStandardMaterial({ color: 0x3a3c40, metalness: 0.7, roughness: 0.45 }),
      white: new THREE.MeshStandardMaterial({ color: 0xeeeeea, roughness: 0.5 }),
      wood: new THREE.MeshStandardMaterial({ map: T.wood, roughness: 0.7 }),
      marble: new THREE.MeshPhysicalMaterial({ map: T.marble, roughness: 0.2, clearcoat: 0.5 }),
      glass: new THREE.MeshPhysicalMaterial({ color: 0x9fb7c4, roughness: 0.05, transmission: 0.6, transparent: true, opacity: 0.35 }),
      black: new THREE.MeshStandardMaterial({ color: 0x101012, roughness: 0.3, metalness: 0.4 }),
      ember: new THREE.MeshBasicMaterial({ color: 0xff6a2b }),
    };
  }
  const box = (w, h, d, m, x, y, z, g) => { const o = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; g.add(o); return o; };
  function furniture(type, M, width = 1.0) {
    const g = new THREE.Group(), W = width;
    const counter = (top) => { box(W, 0.84, 0.6, M.steel, 0, 0.42, 0, g); box(W + 0.04, 0.04, 0.64, top || M.steel, 0, 0.86, 0, g); };
    if (type === 'mesa') { counter(); box(0.34, 0.02, 0.24, new THREE.MeshStandardMaterial({ color: 0x3f9b5a, roughness: 0.6 }), -0.2, 0.89, 0.05, g); }
    else if (type === 'mesa_postres') counter(M.marble);
    else if (type === 'bajo') { counter(); [-0.25, 0.25].forEach((x) => { box(0.46, 0.7, 0.01, M.steel, x, 0.44, 0.305, g); box(0.3, 0.02, 0.02, M.dark, x, 0.74, 0.32, g); }); box(0.12, 0.05, 0.01, M.black, 0.38, 0.8, 0.312, g); }
    else if (type === 'fogones') { counter(M.dark); [[-0.25, -0.12], [0.25, -0.12], [-0.25, 0.15], [0.25, 0.15]].forEach(([x, z]) => { const r = new THREE.Mesh(new THREE.TorusGeometry(0.08, 0.012, 8, 24), M.black); r.rotation.x = Math.PI / 2; r.position.set(x, 0.895, z); g.add(r); const f = new THREE.Mesh(new THREE.CircleGeometry(0.05, 20), M.ember); f.rotation.x = -Math.PI / 2; f.position.set(x, 0.89, z); g.add(f); }); }
    else if (type === 'horno') { box(0.9, 1.5, 0.7, M.steel, 0, 0.75, 0, g); box(0.7, 0.55, 0.01, M.glass, 0, 0.95, 0.355, g); box(0.5, 0.03, 0.03, M.dark, 0, 1.28, 0.37, g); box(0.3, 0.12, 0.01, M.black, 0, 1.4, 0.356, g); }
    else if (type === 'camara') { box(1.1, 2.1, 0.5, M.white, 0, 1.05, 0, g); box(0.03, 0.6, 0.05, M.steel, 0.45, 1.1, 0.27, g); box(0.25, 0.08, 0.01, M.black, -0.3, 1.8, 0.255, g); }
    else if (type === 'abatidor') { box(0.8, 1.6, 0.7, M.steel, 0, 0.8, 0, g); box(0.6, 0.02, 0.02, M.dark, 0, 1.3, 0.36, g); box(0.3, 0.12, 0.01, M.black, 0, 1.48, 0.356, g); }
    else if (type === 'estante' || type === 'estante_secos') {
      [-0.48, 0.48].forEach((x) => box(0.03, 1.8, 0.4, M.steel, x, 0.9, 0, g));
      [0.35, 0.8, 1.25, 1.7].forEach((y) => box(1.0, 0.025, 0.4, type === 'estante_secos' ? M.wood : M.steel, 0, y, 0, g));
      if (type === 'estante_secos') for (let i = 0; i < 9; i++) box(0.12, 0.22, 0.12, new THREE.MeshStandardMaterial({ color: [0xe9d6b0, 0xc89f6a, 0xf2efe6][i % 3], roughness: 0.9 }), -0.36 + (i % 5) * 0.18, 0.47 + Math.floor(i / 5) * 0.45, 0, g);
    } else if (type === 'pase') { box(1.6, 0.04, 0.5, M.steel, 0, 1.12, 0, g); box(1.6, 0.04, 0.5, M.steel, 0, 0.9, 0, g); [-0.78, 0.78].forEach((x) => box(0.03, 1.2, 0.5, M.steel, x, 0.6, 0, g)); const lamp = box(1.4, 0.05, 0.1, new THREE.MeshBasicMaterial({ color: 0xffb36b }), 0, 1.6, 0, g); lamp.castShadow = false; }
    return g;
  }
  // superficie donde se dejan las cosas en cada zona (altura del tablero o de la balda)
  const SURFACE = { mesa: 0.9, mesa_postres: 0.9, bajo: 0.9, fogones: 0.9, horno: 1.52, camara: 2.12, abatidor: 1.62, estante: 0.83, estante_secos: 1.28, pase: 1.15 };

  const ZONE_COLOR = Object.fromEntries(Object.entries(LAYOUT).map(([z, v]) => [z, v[2]]));
  let stations = [];
  // Muebles de la cocina: la cocina tipo (en círculo) o la distribución propia creada con fotos (sala rectangular)
  function stationList() {
    const plano = st.data.plano;
    if (plano && plano.elementos && plano.elementos.length) {
      return plano.elementos.map((e) => ({ zona: e.zona || null, type: SURFACE[e.tipo] !== undefined ? e.tipo : 'mesa', tipo: e.tipo, name: e.nombre,
        pos: new THREE.Vector3(e.x, 0, e.z), rotY: e.rot * DEG, w: Math.max(0.6, Math.min(2.2, e.ancho_real || 1)), extra: !!e.anadido }));
    }
    return Object.entries(LAYOUT).map(([z, [ang, type]]) => ({ zona: z, type, tipo: type, name: st.data.zonas[z] || z, pos: zonePos(z), rotY: -ang * DEG, w: type === 'pase' ? 1.6 : 1.0 }));
  }
  function buildRoom(M) {
    const T = kit.kitTextures();
    scene.environment = kit.kitEnvironment();
    renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    const plano = st.data.plano && st.data.plano.elementos && st.data.plano.elementos.length ? st.data.plano : null;
    if (plano) {   // sala rectangular con las medidas de la cocina real
      const W = plano.ancho, D = plano.fondo;
      const fl = T.floor.clone(); fl.needsUpdate = true; fl.repeat.set(W * 1.6, D * 1.6);
      const floor = new THREE.Mesh(new THREE.PlaneGeometry(W + 0.2, D + 0.2), new THREE.MeshStandardMaterial({ map: fl, roughness: 0.85 })); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; root.add(floor);
      [[0, -D / 2, 0, W], [0, D / 2, Math.PI, W], [W / 2, 0, -Math.PI / 2, D], [-W / 2, 0, Math.PI / 2, D]].forEach(([x, z, r, len]) => {
        const tx = T.tiles.clone(); tx.needsUpdate = true; tx.repeat.set(len * 1.4, 3);
        const wall = new THREE.Mesh(new THREE.PlaneGeometry(len, 3), new THREE.MeshStandardMaterial({ map: tx, roughness: 0.3 })); wall.position.set(x, 1.5, z); wall.rotation.y = r; root.add(wall);
      });
      const ceil = new THREE.Mesh(new THREE.PlaneGeometry(W, D), new THREE.MeshStandardMaterial({ color: 0xe9e6e0, roughness: 0.9 })); ceil.rotation.x = Math.PI / 2; ceil.position.y = 3; root.add(ceil);
    } else {
      const floor = new THREE.Mesh(new THREE.CircleGeometry(4.6, 48), new THREE.MeshStandardMaterial({ map: T.floor, roughness: 0.85 })); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; root.add(floor);
      const wall = new THREE.Mesh(new THREE.CylinderGeometry(3.6, 3.6, 3, 48, 1, true), new THREE.MeshStandardMaterial({ map: T.tiles, roughness: 0.3, side: THREE.BackSide })); wall.position.y = 1.5; root.add(wall);
      const ceil = new THREE.Mesh(new THREE.CircleGeometry(3.6, 48), new THREE.MeshStandardMaterial({ color: 0xe9e6e0, roughness: 0.9, side: THREE.DoubleSide })); ceil.rotation.x = Math.PI / 2; ceil.position.y = 3; root.add(ceil);
    }
    root.add(new THREE.HemisphereLight(0xfffaf2, 0x5a5048, 0.7));
    const key = new THREE.DirectionalLight(0xfff4e6, 1.4); key.position.set(0.5, 2.9, 0.3); key.castShadow = true; key.shadow.mapSize.set(1024, 1024);
    Object.assign(key.shadow.camera, { left: -5, right: 5, top: 5, bottom: -5, near: 0.5, far: 7 }); key.shadow.normalBias = 0.02; root.add(key);
    stations = stationList();
    stations.forEach((sx) => {
      const g = furniture(sx.tipo, M, sx.w); g.position.copy(sx.pos); g.rotation.y = sx.rotY; root.add(g);
      sx.group = g;
      const top = SURFACE[sx.type] !== undefined ? SURFACE[sx.type] : 0.9;
      sx.label = labelSprite([sx.name, sx.zona && sx.name !== st.data.zonas[sx.zona] ? st.data.zonas[sx.zona] : ''], { width: 0.75, px: 512 });
      sx.label.position.set(0, Math.max(top + 0.42, 1.25), 0); g.add(sx.label);
      if (!sx.zona) return;   // fregadero, lavavajillas…: parte de la cocina, sin mise en place
      // placa de destino: se ilumina cuando hay algo seleccionado; al tocarla se deja ahí lo elegido
      const w = Math.min(sx.w, 1.5) - 0.05;
      sx.plate = new THREE.Mesh(new THREE.BoxGeometry(w, 0.012, 0.5), new THREE.MeshBasicMaterial({ color: ZONE_COLOR[sx.zona] || GOLD, transparent: true, opacity: 0.0, depthWrite: false }));
      sx.plate.position.set(0, top + 0.008, 0); g.add(sx.plate);
      const hit = new THREE.Mesh(new THREE.BoxGeometry(w + 0.1, Math.max(0.5, top + 0.3), 0.7), new THREE.MeshBasicMaterial({ visible: false }));
      hit.position.y = (top + 0.3) / 2; g.add(hit);
      sx.top = top;
      if (!zones[sx.zona]) zones[sx.zona] = { group: g, plate: sx.plate, label: sx.label, type: sx.type, top };
      addInteractive(hit, { onSelect: () => placeSelected(sx.zona), onHover: (on) => { sx.hover = on; } });
    });
  }
  function refreshZoneLabels() {
    const counts = {}; items().forEach((x) => { counts[x.zona] = counts[x.zona] || [0, 0]; counts[x.zona][1]++; if (st.done.has(x.id)) counts[x.zona][0]++; });
    stations.forEach((sx) => {
      if (!sx.zona) return;
      const c = counts[sx.zona], sub = c ? c[0] + ' / ' + c[1] + ' en su sitio' : (sx.name !== st.data.zonas[sx.zona] ? st.data.zonas[sx.zona] : '');
      if (sx.labelKey === sub) return; sx.labelKey = sub;
      const next = labelSprite([sx.name, sub], { width: 0.75, px: 512 }); next.position.copy(sx.label.position);
      sx.group.remove(sx.label); sx.label.material.map.dispose(); sx.label.material.dispose(); sx.group.add(next); sx.label = next;
    });
  }

  // ---------- objetos: material y productos (formas sencillas según lo que son) ----------
  function itemMesh(it) {
    const g = new THREE.Group(), n = it.nombre.toLowerCase();
    const mat = (c, r = 0.5, m = 0) => new THREE.MeshStandardMaterial({ color: c, roughness: r, metalness: m });
    if (it.kind === 'productos') {
      const tray = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.05, 0.1), mat(0xd9dde0, 0.3, 0.9)); tray.position.y = 0.025; g.add(tray);
      const colorOf = /tomate|frambuesa|fresa|pimiento rojo|coulis/.test(n) ? 0xc8402e : /lim[oó]n|lima|mantequilla|yema/.test(n) ? 0xe8cf5a : /hierba|perejil|albahaca|lechuga|hoja|verde|brote|cebollino/.test(n) ? 0x5d9a4a : /chocolate|cacao|caf[eé]/.test(n) ? 0x5b3424 : /nata|leche|crema|mousse|merengue|az[uú]car|harina|sal\b/.test(n) ? 0xf3eee2 : /aceite|vinagre|fondo|caldo|salsa/.test(n) ? 0xb48a3a : 0xd8b48a;
      const fill = new THREE.Mesh(new THREE.BoxGeometry(0.15, 0.015, 0.09), mat(colorOf, 0.8)); fill.position.y = 0.052; g.add(fill);
    } else if (/sart[eé]n|wok/.test(n)) { const p = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.07, 0.035, 24), mat(0x2b2b2e, 0.4, 0.6)); p.position.y = 0.02; g.add(p); const h = new THREE.Mesh(new THREE.BoxGeometry(0.15, 0.015, 0.02), mat(0x1a1a1a)); h.position.set(0.15, 0.03, 0); g.add(h); }
    else if (/olla|cazo|rond[oó]n|ba[nñ]o mar/.test(n)) { const p = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.065, 0.1, 24), mat(0xc8cacd, 0.3, 1)); p.position.y = 0.05; g.add(p); }
    else if (/cuchillo|puntilla/.test(n)) { const b = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.004, 0.03), mat(0xdadde0, 0.2, 1)); b.position.set(0.04, 0.01, 0); g.add(b); const h = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.02, 0.025), mat(0x1c1c1c)); h.position.set(-0.08, 0.012, 0); g.add(h); }
    else if (/tabla/.test(n)) { const b = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.015, 0.14), mat(0x3f9b5a, 0.6)); b.position.y = 0.008; g.add(b); }
    else if (/bol|boles|cuenco/.test(n)) { const b = new THREE.Mesh(new THREE.SphereGeometry(0.06, 20, 10, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2), mat(0xc8cacd, 0.25, 1)); b.rotation.x = Math.PI; b.position.y = 0.06; g.add(b); }
    else if (/manga|boquilla/.test(n)) { const c = new THREE.Mesh(new THREE.ConeGeometry(0.035, 0.16, 16), mat(0xe8ecef, 0.6)); c.rotation.z = Math.PI / 2; c.position.y = 0.035; g.add(c); }
    else if (/term[oó]metro|sonda/.test(n)) { const c = new THREE.Mesh(new THREE.CylinderGeometry(0.004, 0.004, 0.16, 8), mat(0xdadde0, 0.2, 1)); c.rotation.z = Math.PI / 2; c.position.y = 0.01; g.add(c); const d = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.02, 0.035), mat(0xe2725f)); d.position.set(-0.09, 0.012, 0); g.add(d); }
    else if (/gastronorm|gn /.test(n)) { const t = new THREE.Mesh(new THREE.BoxGeometry(0.15, 0.06, 0.1), mat(0xd9dde0, 0.3, 0.9)); t.position.y = 0.03; g.add(t); }
    else if (/biber[oó]n/.test(n)) { const t = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.12, 12), mat(0xf2f2f0, 0.4)); t.position.y = 0.06; g.add(t); const tip = new THREE.Mesh(new THREE.ConeGeometry(0.012, 0.04, 10), mat(0xe2725f)); tip.position.y = 0.14; g.add(tip); }
    else if (/pa[nñ]o|papel|film|etiqueta/.test(n)) { const t = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.025, 0.1), mat(0xf4f1ea, 0.9)); t.position.y = 0.013; g.add(t); }
    else if (/plato/.test(n)) { for (let i = 0; i < 4; i++) { const t = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.06, 0.012, 24), mat(0xf6f4ef, 0.3)); t.position.y = 0.008 + i * 0.014; g.add(t); } }
    else { const t = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.07, 0.08), mat(0x8a8f96, 0.4, 0.6)); t.position.y = 0.035; g.add(t); }
    g.traverse((o) => { if (o.isMesh) { o.castShadow = true; } });
    const halo = new THREE.Mesh(new THREE.RingGeometry(0.1, 0.115, 32), new THREE.MeshBasicMaterial({ color: GOLD, transparent: true, opacity: 0, side: THREE.DoubleSide, depthWrite: false }));
    halo.rotation.x = -Math.PI / 2; halo.position.y = 0.004; g.add(halo); g.userData.halo = halo;
    const label = labelSprite([cut(it.nombre, 22), it.cantidad ? it.cantidad : it.kind === 'productos' ? 'producto' : 'material'], { width: 0.23, px: 384 });
    label.position.y = 0.17; label.material.depthTest = false; label.renderOrder = 7; g.add(label); g.userData.label = label;
    g.userData.item = it; return g;
  }

  // ---------- carro de mise en place (delante): lo que falta por colocar ----------
  let trolley = null;
  function buildTrolley(M) {
    trolley = new THREE.Group(); trolley.position.set(0, 0, -0.9); root.add(trolley);
    box(1.5, 0.03, 0.6, M.steel, 0, 0.78, 0, trolley); box(1.5, 0.03, 0.6, M.steel, 0, 0.3, 0, trolley);
    [[-0.73, -0.28], [0.73, -0.28], [-0.73, 0.28], [0.73, 0.28]].forEach(([x, z]) => box(0.025, 0.78, 0.025, M.steel, x, 0.39, z, trolley));
  }
  function layoutTray() {
    trayObjs.forEach((o) => { removeInteractives(o); o.parent && o.parent.remove(o); }); trayObjs = [];
    const list = pending(), pages = Math.max(1, Math.ceil(list.length / PER_TRAY)); st.page = Math.min(st.page, pages - 1);
    list.slice(st.page * PER_TRAY, (st.page + 1) * PER_TRAY).forEach((it, k) => {
      const o = itemMesh(it), row = Math.floor(k / 6), col = k % 6;
      o.position.set(-0.6 + col * 0.24, 0.795, -0.16 + row * 0.3); trolley.add(o); trayObjs.push(o);
      addInteractive(o, { onSelect: () => select(it, o), onHover: (on) => { o.scale.setScalar(on || (st.selected && st.selected.it.id === it.id) ? 1.18 : 1); } });
    });
    if (st.selected && !trayObjs.some((o) => o.userData.item.id === st.selected.it.id)) st.selected = null;
    highlight();
  }
  function select(it, obj) {
    st.selected = st.selected && st.selected.it.id === it.id ? null : { it, obj };
    st.msg = st.selected ? '¿Dónde va «' + it.nombre + '»? Toca su zona en la cocina.' : ''; st.msgColor = TEXT;
    tone(640, 1, 0.08); haptic(0.3, 40); highlight(); redraw();
  }
  function highlight() {
    trayObjs.forEach((o) => { const on = st.selected && st.selected.it.id === o.userData.item.id; o.userData.halo.material.opacity = on ? 0.95 : 0; o.position.y = on ? 0.83 : 0.795; o.scale.setScalar(on ? 1.18 : 1); });
  }
  function placeSelected(z) {
    if (!st.selected) { st.msg = 'Primero coge algo del carro (tócalo) y luego toca la zona donde va.'; st.msgColor = MUTED; redraw(); return; }
    const { it, obj } = st.selected;
    if (it.zona === z) {
      st.done.add(it.id); st.selected = null; tone(880, 1, 0.12); haptic(0.6, 70);
      st.msg = '✓ ' + it.nombre + ' · en ' + (st.data.zonas[z] || z); st.msgColor = '#8FD0A2';
      // vuela desde el carro hasta su sitio y se queda allí
      const from = new THREE.Vector3(); obj.getWorldPosition(from); root.attach(obj); removeInteractives(obj); trayObjs = trayObjs.filter((x) => x !== obj);
      obj.userData.halo.material.opacity = 0;
      const slot = (stationSlots[z] = (stationSlots[z] || 0) + 1) - 1, info = zones[z];
      const local = new THREE.Vector3(-0.36 + (slot % 5) * 0.18, (info.top !== undefined ? info.top : SURFACE[info.type]) + 0.01, -0.12 + Math.floor(slot / 5) % 2 * 0.22);
      const to = info.group.localToWorld(local.clone()); root.worldToLocal(to);
      st.flying.push({ obj, from: obj.position.clone(), to, t: 0, rotY: info.group.rotation.y });
      setTimeout(() => { layoutTray(); refreshZoneLabels(); checkFinished(); }, 30);
    } else {
      st.errors++; const n = (st.wrong.get(it.id) || 0) + 1; st.wrong.set(it.id, n); tone(220, 1, 0.18); haptic(0.9, 120);
      st.msg = n >= 2 ? '✗ No va ahí. Su sitio es: ' + (st.data.zonas[it.zona] || it.zona) + '.' : '✗ «' + it.nombre + '» no va en ' + (st.data.zonas[z] || z) + '. Piensa dónde lo necesitarás en el servicio.';
      st.msgColor = '#F0A07A';
    }
    redraw();
  }
  function toggleTask(t) {
    if (st.done.has(t.id)) st.done.delete(t.id); else { st.done.add(t.id); tone(760, 1, 0.08); haptic(0.4, 50); }
    checkFinished(); redraw();
  }
  function progress() {
    const it = items(), tk = tasks(), m = it.filter((x) => x.kind === 'material'), p = it.filter((x) => x.kind === 'productos');
    const c = (l) => l.filter((x) => st.done.has(x.id)).length;
    return { material: [c(m), m.length], productos: [c(p), p.length], tareas: [c(tk), tk.length], total: [c(it) + c(tk), it.length + tk.length] };
  }
  function checkFinished() {
    const pr = progress();
    if (pr.total[1] && pr.total[0] >= pr.total[1] && !st.finished) { st.finished = true; tone(1046, 3, 0.15); haptic(1, 300); register(); }
  }
  function register() {
    if (st.registered && !st.finished) return;
    const body = { accion: 'registrar', puesto: st.puesto, persona: st.persona, hechos: [...st.done], errores: st.errors, segundos: Math.round((performance.now() - st.start) / 1000) };
    fetch('/api/mise/registro', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Bobmoulds-Token': token }, body: JSON.stringify(body) })
      .then((r) => { st.registered = r.ok; st.msg = r.ok ? (st.finished ? 'Mise en place completa y registrada. ¡Listos para el servicio!' : 'Progreso registrado.') : 'No se pudo registrar (' + r.status + ').'; st.msgColor = r.ok ? '#8FD0A2' : '#F0A07A'; redraw(); })
      .catch(() => { st.msg = 'No se pudo registrar: el servidor no responde.'; st.msgColor = '#F0A07A'; redraw(); });
  }
  function startPuesto(p) {
    st.puesto = p; st.done = new Set(); st.selected = null; st.page = 0; st.taskPage = 0; st.errors = 0; st.wrong = new Map(); st.finished = false; st.registered = false;
    st.start = performance.now(); stationSlots = {}; st.msg = 'Toca algo del carro y después la zona de la cocina donde va.'; st.msgColor = TEXT;
    // lo ya colocado de otro puesto vuelve al carro: se reconstruye la escena de objetos
    root.children.filter((o) => o.userData.item).forEach((o) => root.remove(o)); st.flying = [];
    layoutTray(); refreshZoneLabels(); redraw();
  }

  // ---------- paneles ----------
  function bar(c, x, y, w, h, v, max, col) { c.fillStyle = '#2a2520'; c.fillRect(x, y, w, h); c.fillStyle = col; c.fillRect(x, y, max ? w * v / max : 0, h); }
  function drawStatus(c, pn) {
    pn.background();
    c.fillStyle = GOLD; c.font = `600 26px ${SANS}`; c.fillText('FORMACIÓN · MISE EN PLACE', 40, 52);
    if (!st.data) { c.fillStyle = MUTED; c.font = `400 30px ${SANS}`; c.fillText(st.loadErr || 'Cargando la cocina…', 40, 120); return; }
    if (!st.puesto) {
      c.fillStyle = TEXT; c.font = `500 46px ${SERIF}`; c.fillText('¿En qué puesto trabajas hoy?', 40, 118);
      ['fria', 'caliente', 'postres'].forEach((p, i) => pn.button('p-' + p, 40 + i * 400, 160, 370, 96, st.data.puestos[p].nombre, () => startPuesto(p), { size: 32 }));
      c.fillStyle = MUTED; c.font = `400 24px ${SANS}`; wrap(c, 'Cada puesto deja en su sitio su material y sus productos y completa sus tareas antes del servicio.', 40, 300, pn.W - 80, 30, 2);
      return;
    }
    const pr = progress(), col = PUESTO_COLOR[st.puesto];
    c.fillStyle = TEXT; c.font = `500 44px ${SERIF}`; c.fillText(st.data.puestos[st.puesto].nombre + (st.persona ? ' · ' + cut(st.persona, 22) : ''), 40, 108);
    const secs = Math.round((performance.now() - st.start) / 1000);
    c.fillStyle = MUTED; c.font = `400 22px ${SANS}`; c.textAlign = 'right'; c.fillText(Math.floor(secs / 60) + ' min ' + String(secs % 60).padStart(2, '0') + ' s · ' + st.errors + ' errores', pn.W - 40, 52); c.textAlign = 'left';
    [['Material', pr.material], ['Productos', pr.productos], ['Tareas', pr.tareas]].forEach(([n, [a, b]], i) => {
      const x = 40 + i * 400; c.fillStyle = TEXT; c.font = `600 24px ${SANS}`; c.fillText(n + '  ' + a + ' / ' + b, x, 152); bar(c, x, 166, 360, 14, a, b, col);
    });
    c.fillStyle = st.msgColor; c.font = `500 25px ${SANS}`; wrap(c, st.msg || '', 40, 222, pn.W - 80, 30, 2);
    pn.button('cambiar', 40, 270, 250, 62, 'Cambiar de puesto', () => { st.puesto = null; root.children.filter((o) => o.userData.item).forEach((o) => root.remove(o)); trayObjs.forEach((o) => { removeInteractives(o); o.parent && o.parent.remove(o); }); trayObjs = []; refreshZoneLabels(); redraw(); }, { size: 22 });
    pn.button('reiniciar', 310, 270, 200, 62, 'Empezar de nuevo', () => startPuesto(st.puesto), { size: 22 });
    const n = pending().length, pages = Math.max(1, Math.ceil(n / PER_TRAY));
    if (pages > 1) { pn.button('ant', 530, 270, 140, 62, '← Carro', () => { st.page = (st.page + pages - 1) % pages; layoutTray(); redraw(); }, { size: 22 }); pn.button('sig', 690, 270, 140, 62, 'Carro →', () => { st.page = (st.page + 1) % pages; layoutTray(); redraw(); }, { size: 22 }); }
    pn.button('registrar', pn.W - 330, 270, 290, 62, st.finished ? 'Registrado ✓' : 'Terminar y registrar', () => register(), { size: 22, primary: !st.finished });
  }
  function drawTasks(c, pn) {
    pn.background();
    c.fillStyle = GOLD; c.font = `600 24px ${SANS}`; c.fillText('TAREAS DEL PUESTO', 34, 50);
    if (!st.puesto) { c.fillStyle = MUTED; c.font = `400 24px ${SANS}`; wrap(c, 'Elige tu puesto para ver lo que tienes que preparar: picar, preelaborar y controles.', 34, 100, pn.W - 68, 30, 4); return; }
    const list = tasks(), pages = Math.max(1, Math.ceil(list.length / PER_TASKS)); st.taskPage = Math.min(st.taskPage, pages - 1);
    list.slice(st.taskPage * PER_TASKS, (st.taskPage + 1) * PER_TASKS).forEach((t, k) => {
      const y = 78 + k * 96, on = st.done.has(t.id);
      pn.button('t-' + t.id, 34, y, pn.W - 68, 84, '', () => toggleTask(t), { radius: 18, active: false });
      c.fillStyle = on ? '#8FD0A2' : '#3A332C'; c.beginPath(); c.arc(74, y + 42, 18, 0, 7); c.fill();
      if (on) { c.strokeStyle = INK; c.lineWidth = 5; c.beginPath(); c.moveTo(65, y + 42); c.lineTo(72, y + 50); c.lineTo(85, y + 34); c.stroke(); }
      c.fillStyle = TIPO_COLOR[t.tipo] || MUTED; c.font = `700 15px ${SANS}`; c.fillText((TIPO_NOMBRE[t.tipo] || t.tipo).toUpperCase(), 108, y + 26);
      c.fillStyle = on ? MUTED : TEXT; c.font = `500 21px ${SANS}`; wrap(c, cut(t.texto, 110), 108, y + 52, pn.W - 160, 24, 2);
    });
    if (pages > 1) {
      c.fillStyle = MUTED; c.font = `400 20px ${SANS}`; c.textAlign = 'center'; c.fillText((st.taskPage + 1) + ' / ' + pages, pn.W / 2, pn.H - 34); c.textAlign = 'left';
      pn.button('tp', 34, pn.H - 74, 180, 56, '← Antes', () => { st.taskPage = (st.taskPage + pages - 1) % pages; redraw(); }, { size: 22 });
      pn.button('tn', pn.W - 214, pn.H - 74, 180, 56, 'Más →', () => { st.taskPage = (st.taskPage + 1) % pages; redraw(); }, { size: 22 });
    }
  }
  function redraw() { Object.values(panels).forEach((p) => p.redraw()); }

  return {
    build(group) {
      root = group; panels = {}; zones = {}; trayObjs = []; stationSlots = {}; stations = [];
      const status = new Panel(1.3, 0.36, 1300); status.draw(drawStatus); status.mesh.position.set(0, 1.78, -1.3); status.mesh.rotation.x = -0.08; root.add(status.mesh); addInteractive(status.mesh, {}); panels.status = status;
      fetch('/api/mise').then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }).then((d) => {
        if (root !== group) return;
        st.data = d; const M = materials(); buildRoom(M); buildTrolley(M);
        const tp = new Panel(0.56, 0.78, 760); tp.draw(drawTasks);
        tp.mesh.position.set(-1.3, 1.42, -1.2); tp.mesh.rotation.y = 0.68; root.add(tp.mesh); addInteractive(tp.mesh, {}); panels.tasks = tp;
        if (st.puesto) startPuesto(st.puesto); else redraw();
      }).catch((e) => { st.loadErr = 'No se pudo cargar la mise en place: ' + e.message; redraw(); });
    },
    tick(dt) {
      if (!root) return; st.time += dt;
      for (let i = st.flying.length - 1; i >= 0; i--) {
        const f = st.flying[i]; f.t = Math.min(1, f.t + dt * 1.4); const k = f.t * f.t * (3 - 2 * f.t);
        f.obj.position.lerpVectors(f.from, f.to, k); f.obj.position.y += Math.sin(Math.PI * k) * 0.35; f.obj.rotation.y = f.rotY * k;
        if (f.t >= 1) st.flying.splice(i, 1);
      }
      const sel = !!st.selected;
      stations.forEach((z) => { if (!z.plate) return; const target = sel ? (z.hover ? 0.65 : 0.28 + 0.12 * Math.sin(st.time * 4)) : 0; z.plate.material.opacity += (target - z.plate.material.opacity) * Math.min(1, dt * 8); });
      if (st.puesto && !st.finished && Math.floor(st.time) !== Math.floor(st.time - dt)) panels.status && panels.status.redraw();   // reloj
    },
    debug: { state: st, select: (id) => { const o = trayObjs.find((x) => x.userData.item.id === id); if (o) select(o.userData.item, o); return !!o; }, place: placeSelected, toggleTask, startPuesto, progress, panels: () => panels },
  };
}
