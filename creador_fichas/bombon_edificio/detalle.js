// Bombón arquitectónico · Detalle automático
// Generadores que salieron de los bombones de la Torre Woermann y del hotel Santa Catalina, ahora para cualquier edificio:
// esquinas redondeadas, molduras (zócalo, imposta, cornisa), lamas por planta, ventanas con recercado y pilastras,
// cuerpo bajo delantero, entrada central en arco, torreones con cúpula y «cabeceo» del remate de una torre.
// Todo lo que generan lleva la marca `auto` para poder rehacerlo o quitarlo sin tocar lo que haya hecho el usuario.
// Las medidas van en metros del edificio (como P.planta); la escala a mm la aplica geometria.js.

const r2 = (v) => Math.round(v * 100) / 100;
const pt = ([x, y]) => [r2(x), r2(y)];
const area = (p) => p.reduce((s, [x, y], i) => { const [u, v] = p[(i + 1) % p.length]; return s + x * v - u * y; }, 0) / 2;
const ccw = (p) => (area(p) >= 0 ? p.slice() : p.slice().reverse());

// ---------------------------------------------------------------- polígonos con el motor (CrossSection de manifold)
function polys(cs) {
  const out = cs.toPolygons().map((p) => p.map(([x, y]) => [x, y])).filter((p) => p.length >= 3 && Math.abs(area(p)) > 0.05);
  return out.sort((a, b) => Math.abs(area(b)) - Math.abs(area(a)));
}
function conCS(wasm, pts, fn) {
  const { CrossSection: CS } = wasm;
  const base = new CS([ccw(pts)]);
  try { return fn(base); } finally { base.delete?.(); }
}
/** Contorno desplazado d metros hacia fuera (d < 0: hacia dentro). Esquinas en inglete o redondeadas. */
export function desplazar(wasm, pts, d, redondo = false) {
  return conCS(wasm, pts, (cs) => {
    const o = cs.offset(d, redondo ? 'Round' : 'Miter', 2, 24);
    try { return (polys(o)[0] || []).map(pt); } finally { o.delete?.(); }
  });
}
/** Redondea todas las esquinas convexas con radio r (m). */
export function redondear(wasm, pts, r) {
  if (!(r > 0)) return pts;
  return conCS(wasm, pts, (cs) => {
    const a = cs.offset(-r, 'Miter', 2), b = a.offset(r, 'Round', 2, 24);
    try { const p = polys(b)[0]; return p && p.length >= 3 ? p.map(pt) : pts; } finally { a.delete?.(); b.delete?.(); }
  });
}
/** Unión de varios polígonos: devuelve los contornos resultantes (sin agujeros). */
function unir(wasm, lista) {
  const { CrossSection: CS } = wasm;
  let acc = null;
  for (const p of lista) {
    const c = new CS([ccw(p)]);
    if (!acc) { acc = c; continue; }
    const n = acc.add(c); acc.delete?.(); c.delete?.(); acc = n;
  }
  if (!acc) return [];
  try { return polys(acc).map((p) => p.map(pt)); } finally { acc.delete?.(); }
}
function dentro(pol, x, y) {
  let d = false;
  for (let i = 0, j = pol.length - 1; i < pol.length; j = i++) {
    const [xi, yi] = pol[i], [xj, yj] = pol[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) d = !d;
  }
  return d;
}
const quitar = (P, marca) => {
  P.volumenes = (P.volumenes || []).filter((v) => !(v.auto || '').startsWith(marca));
  P.elementos = (P.elementos || []).filter((e) => !(e.auto || '').startsWith(marca));
};
export function quitarAuto(P, marca = '') {
  if (marca) return quitar(P, marca);
  P.volumenes = (P.volumenes || []).filter((v) => !v.auto);
  P.elementos = (P.elementos || []).filter((e) => !e.auto);
  // si un cabeceo había sustituido una torre, se recupera la torre original
  for (const v of P.volumenes) if (v.oculto) delete v.oculto;
}
/** Huellas que arrancan del suelo: la planta (con su altura mínima de tejado) y los volúmenes del usuario. */
function huellas(P) {
  const hT = Math.min(...(P.tejado || [{ h: 0 }]).map((t) => t.h));
  const out = [{ planta: P.planta, z0: 0, h: hT, nombre: 'Planta' }];
  for (const v of P.volumenes || []) if (!v.auto && !v.oculto && v.planta?.length >= 3) out.push({ planta: v.planta, z0: +(v.z0 || 0), h: v.h, nombre: v.nombre });
  return out;
}

// ---------------------------------------------------------------- 1 · Esquinas redondeadas
export function esquinasRedondeadas(wasm, P, { radio = 2.5, planta = true, volumenes = true } = {}) {
  if (planta) P.planta = redondear(wasm, P.planta, radio);
  if (volumenes) for (const v of P.volumenes || []) if (!v.auto && v.planta?.length >= 3) v.planta = redondear(wasm, v.planta, radio);
}

// ---------------------------------------------------------------- 2 · Molduras
export function molduras(wasm, P, { zocalo = 1.0, vueloZocalo = 0.35, imposta = 3.6, vueloImposta = 0.25, cornisa = 0.9, vueloCornisa = 0.5 } = {}) {
  quitar(P, 'molduras');
  const add = (planta, z0, h, nombre) => {
    if (planta.length >= 3 && h - z0 > 0.05) P.volumenes.push({ nombre, planta, ...(z0 > 0 ? { z0: r2(z0) } : {}), h: r2(h), auto: 'molduras' });
  };
  for (const f of huellas(P)) {
    if (f.z0 > 0) continue;                       // solo cuerpos que bajan hasta el suelo
    if (zocalo > 0) add(desplazar(wasm, f.planta, vueloZocalo), 0, zocalo, `Zócalo · ${f.nombre || ''}`);
    if (imposta > 0 && f.h > imposta + 1.5) add(desplazar(wasm, f.planta, vueloImposta), imposta, imposta + 0.4, `Imposta · ${f.nombre || ''}`);
    if (cornisa > 0 && f.h > cornisa + 1) add(desplazar(wasm, f.planta, vueloCornisa), f.h - cornisa, f.h, `Cornisa · ${f.nombre || ''}`);
  }
}

// ---------------------------------------------------------------- 3 · Lamas (bandas horizontales en cada forjado)
export function lamas(wasm, P, { paso = 3.6, desde = 7.2, vuelo = 0.5, grosor = 1.0, soloVolumenes = true } = {}) {
  quitar(P, 'lamas');
  // fuentes: los volúmenes del usuario y, si una torre tiene cabeceo, sus rodajas (las lamas siguen la curva)
  const cands = (P.volumenes || []).filter((v) => !v.oculto && v.planta?.length >= 3 && (!v.auto || v.auto === 'cabeceo'));
  if (!soloVolumenes) cands.push({ planta: P.planta, z0: 0, h: Math.min(...(P.tejado || [{ h: 0 }]).map((t) => t.h)) });
  const topCab = Math.max(0, ...cands.filter((v) => v.auto === 'cabeceo').map((v) => v.h));
  const hechos = new Set();
  for (const v of cands) {
    const z0 = +(v.z0 || 0), techo = (v.auto === 'cabeceo' ? topCab : v.h) - 0.4;
    for (let z = desde + paso; z < techo; z += paso) {
      if (z < z0 - 0.07 || z > v.h + 0.01) continue;
      const clave = `${r2(z)}|${v.auto === 'cabeceo' ? 'cab' : JSON.stringify(v.planta)}`;
      if (hechos.has(clave)) continue;
      hechos.add(clave);
      const anillo = desplazar(wasm, v.planta, vuelo, true);
      if (anillo.length < 3) continue;
      P.volumenes.push({ nombre: `Lama ${r2(z)} m · ${v.nombre || ''}`, planta: anillo, z0: r2(z - grosor / 2), h: r2(z + grosor / 2), auto: 'lamas' });
    }
  }
}

// ---------------------------------------------------------------- 4 · Ventanas con recercado y pilastras
export function ventanas(P, {
  paso = 4.2, ancho = 1.5, pisos = '1.3:2.3, 5.6:2.1, 9.6:2.1, 13.6:1.5', margen = 2.5, marco = 0.22, rebaje = 0.35,
  pilastras = true, pilastraDesde = 3.9, pilastraHasta = 15.25, relieve = 0.22, minPared = 7,
} = {}) {
  quitar(P, 'ventanas');
  const plantas = String(pisos).split(',').map((s) => s.split(':').map(Number)).filter(([z, h]) => z >= 0 && h > 0);
  // obstáculos: volúmenes delante de la pared (cuerpos bajos, torreones, entradas): si tapan la ventana, no se pone
  const obst = (P.volumenes || []).filter((v) => !v.oculto && v.planta?.length >= 3 && !(+(v.z0 || 0) > 0) && !['molduras', 'lamas'].includes(v.auto));
  const tapado = (x, y, z) => obst.some((v) => v.h >= z && dentro(v.planta, x, y));
  const cw = area(P.planta) >= 0;
  const n = P.planta.length;
  for (let i = 0; i < n; i++) {
    const a = P.planta[i], b = P.planta[(i + 1) % n], L = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (L < minPared) continue;
    const ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L;
    const nx = cw ? uy : -uy, ny = cw ? -ux : ux;   // normal hacia fuera
    const k = Math.floor((L - 2 * margen) / paso) + 1;
    if (k < 1) continue;
    const off = (L - (k - 1) * paso) / 2;
    const libres = [];
    for (let j = 0; j < k; j++) {
      const t = (off + j * paso) / L, x = a[0] + (b[0] - a[0]) * t, y = a[1] + (b[1] - a[1]) * t;
      const fx = x + nx * 1.2, fy = y + ny * 1.2;
      let alguna = false;
      for (const [z, h] of plantas) {
        if (tapado(fx, fy, z) || tapado(x + nx * 0.4 + ux * ancho / 2, y + ny * 0.4 + uy * ancho / 2, z) || tapado(x + nx * 0.4 - ux * ancho / 2, y + ny * 0.4 - uy * ancho / 2, z)) continue;
        P.elementos.push({ tipo: 'hueco', pared: i, pos: +t.toFixed(4), z, ancho, alto: h, marco, rebaje, auto: 'ventanas' });
        alguna = true;
      }
      libres.push({ t, x, y, alguna });
    }
    if (!pilastras) continue;
    for (let j = 0; j + 1 < libres.length; j++) {
      const p0 = libres[j], p1 = libres[j + 1];
      if (!p0.alguna || !p1.alguna) continue;
      const t = (p0.t + p1.t) / 2, x = a[0] + (b[0] - a[0]) * t, y = a[1] + (b[1] - a[1]) * t;
      // la pilastra no puede cruzar ni rozar un cuerpo delante de la pared (dejaría túneles en el sólido)
      if (obst.some((v) => dentro(v.planta, x + nx * 1.2, y + ny * 1.2) && v.h > pilastraDesde - 0.5)) continue;
      P.elementos.push({ tipo: 'relieve', pared: i, pos: +t.toFixed(4), z: pilastraDesde, ancho: 0.6, alto: r2(pilastraHasta - pilastraDesde), relieve, auto: 'ventanas' });
    }
  }
}

// ---------------------------------------------------------------- 5 · Cuerpo bajo delantero (porche) a lo largo de varias paredes
export function cuerpoBajo(wasm, P, { paredes: lista = [], fondo = 6, alto = 3.2, prolongar = 0.45 } = {}) {
  quitar(P, 'cuerpoBajo');
  const n = P.planta.length, cw = area(P.planta) >= 0;
  const idx = lista.map(Number).filter((i) => i >= 0 && i < n);
  if (!idx.length) return;
  const piezas = [];
  idx.forEach((i, k) => {
    let a = P.planta[i], b = P.planta[(i + 1) % n];
    const L = Math.hypot(b[0] - a[0], b[1] - a[1]), ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L;
    const nx = cw ? uy : -uy, ny = cw ? -ux : ux;
    // los extremos libres (sin pared vecina seleccionada) se prolongan un poco para enrasar con el testero y su zócalo
    const prev = idx.includes((i - 1 + n) % n), next = idx.includes((i + 1) % n);
    if (!prev) a = [a[0] - ux * prolongar, a[1] - uy * prolongar];
    if (!next) b = [b[0] + ux * prolongar, b[1] + uy * prolongar];
    const dentroM = 0.4;   // se mete en el muro: sin rendijas entre el cuerpo bajo y la fachada
    piezas.push([[a[0] - nx * dentroM, a[1] - ny * dentroM], [b[0] - nx * dentroM, b[1] - ny * dentroM],
      [b[0] + nx * fondo, b[1] + ny * fondo], [a[0] + nx * fondo, a[1] + ny * fondo]]);
    if (next) {   // cuña en la junta con la pared siguiente
      const c = P.planta[(i + 2) % n], L2 = Math.hypot(c[0] - b[0], c[1] - b[1]);
      const u2 = [(c[0] - b[0]) / L2, (c[1] - b[1]) / L2], n2 = cw ? [u2[1], -u2[0]] : [-u2[1], u2[0]];
      piezas.push([b, [b[0] + nx * fondo, b[1] + ny * fondo], [b[0] + (nx + n2[0]) * fondo * 0.5, b[1] + (ny + n2[1]) * fondo * 0.5], [b[0] + n2[0] * fondo, b[1] + n2[1] * fondo]]);
    }
  });
  unir(wasm, piezas).forEach((p, k) => P.volumenes.push({ nombre: `Cuerpo bajo ${k + 1}`, planta: p, h: alto, auto: 'cuerpoBajo' }));
}

// ---------------------------------------------------------------- 6 · Entrada central en arco (escalonada para desmoldar)
export function entradaArco(P, { pared = 0, pos = 0.5, ancho = 13, fondo = 8.5, alto = 7, flecha = 2.6, pasos = 7 } = {}) {
  quitar(P, 'entrada');
  const n = P.planta.length, cw = area(P.planta) >= 0;
  const a = P.planta[pared % n], b = P.planta[(pared + 1) % n], L = Math.hypot(b[0] - a[0], b[1] - a[1]);
  const ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L, nx = cw ? uy : -uy, ny = cw ? -ux : ux;
  const c = [a[0] + (b[0] - a[0]) * pos, a[1] + (b[1] - a[1]) * pos];
  for (let k = 0; k <= pasos; k++) {
    const hw = Math.max(1.2, (ancho / 2) * Math.cos((Math.PI / 2) * k / (pasos + 1)));
    const h = alto + flecha * Math.sin((Math.PI / 2) * k / pasos);
    const q = (s, d) => pt([c[0] + ux * s + nx * d, c[1] + uy * s + ny * d]);
    P.volumenes.push({ nombre: `Entrada ${k}`, planta: [q(-hw, -0.5), q(hw, -0.5), q(hw, fondo), q(-hw, fondo)], h: r2(h), auto: 'entrada' });
  }
}

// ---------------------------------------------------------------- 7 · Torreón octogonal con cúpula
export function torreon(P, { x = 0, y = 0, apotema = 5, alto = 21, cupula = 4.5, cornisa = true, balconada = 16 } = {}) {
  const oct = (ap) => Array.from({ length: 8 }, (_, i) => { const R = ap / Math.cos(Math.PI / 8), a = (22.5 + 45 * i) * Math.PI / 180; return pt([x + R * Math.cos(a), y + R * Math.sin(a)]); });
  const id = `torreon:${r2(x)}:${r2(y)}`;
  P.volumenes = (P.volumenes || []).filter((v) => v.auto !== id);
  P.volumenes.push({ nombre: 'Torreón octogonal', planta: oct(apotema), h: alto, ...(cupula > 0 ? { cupula: { alto: cupula } } : {}), auto: id });
  if (cornisa) P.volumenes.push({ nombre: 'Cornisa torreón', planta: oct(apotema + 0.5), z0: r2(alto - 0.8), h: alto, auto: id });
  if (balconada > 0 && balconada < alto - 1.5) P.volumenes.push({ nombre: 'Balconada torreón', planta: oct(apotema + 0.8), z0: balconada, h: r2(balconada + 1.1), auto: id });
}
/** Vértices cóncavos de la planta (donde una torre en el codo queda natural). */
export function codosInteriores(P) {
  const p = P.planta, n = p.length, s = area(p) >= 0 ? 1 : -1, out = [];
  for (let i = 0; i < n; i++) {
    const a = p[(i - 1 + n) % n], b = p[i], c = p[(i + 1) % n];
    const cr = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]);
    if (cr * s < 0) out.push({ i, x: b[0], y: b[1] });
  }
  return out;
}

// ---------------------------------------------------------------- 8 · Cabeceo del remate de una torre (Woermann)
// Desde la cota `desde`, la cara hacia `lado` se abre en curva hasta `vuelo` m arriba; la cara opuesta puede recogerse
// `recoge` m en los últimos `tramoRecoge` m. Se hace por rodajas de 0,9 m que se solapan 6 cm (sin caras coincidentes).
export function cabeceo(P, { volumen = 0, lado = '-y', desde = 50, vuelo = 3, recoge = 1.6, tramoRecoge = 7.2, paso = 0.9 } = {}) {
  quitar(P, 'cabeceo');
  for (const v of P.volumenes || []) if (v.oculto === 'cabeceo') delete v.oculto;
  const v = (P.volumenes || []).filter((w) => !w.auto)[volumen];
  if (!v) return;
  const z0 = +(v.z0 || 0), top = v.h;
  if (!(desde > z0 && desde < top)) return;
  const eje = lado.endsWith('x') ? 0 : 1, sg = lado.startsWith('-') ? -1 : 1;
  const cs = v.planta.map((p) => p[eje]), cmin = Math.min(...cs), cmax = Math.max(...cs), mid = (cmin + cmax) / 2;
  const f = (z) => (z <= desde ? 0 : vuelo * Math.pow(Math.min(1, (z - desde) / (top - desde)), 2));
  const g = (z) => (z <= top - tramoRecoge ? 0 : recoge * (z - (top - tramoRecoge)) / tramoRecoge);
  const forma = (z) => v.planta.map((p) => {
    const q = p.slice(), lado1 = (p[eje] - mid) * sg > 0;
    const w = Math.abs(p[eje] - mid) / ((cmax - cmin) / 2 || 1);   // 0 en el centro, 1 en la cara
    q[eje] = p[eje] + sg * (lado1 ? f(z) : -g(z)) * w;
    return pt(q);
  });
  v.oculto = 'cabeceo';
  P.volumenes.push({ nombre: `${v.nombre || 'Torre'} · tramo recto`, planta: v.planta, ...(z0 > 0 ? { z0 } : {}), h: desde, auto: 'cabeceo' });
  for (let z = desde; z < top - 0.01; z += paso) {
    P.volumenes.push({ nombre: `${v.nombre || 'Torre'} · cabeceo ${r2(z)} m`, planta: forma(z + paso / 2), z0: r2(z - 0.06), h: r2(Math.min(z + paso, top)), auto: 'cabeceo' });
  }
}

// ---------------------------------------------------------------- 9 · Diagnóstico: qué pieza rompe el sólido
// Prueba el edificio quitando cada volumen y cada grupo de elementos (por pared); devuelve lo que, al quitarlo, cierra el sólido.
export function diagnosticar(wasm, P, construir, resumen) {
  const genus = (Q) => { try { const m = construir(wasm, Q), g = resumen(m).genus; m.delete?.(); return g; } catch { return NaN; } };
  const base = genus(P);
  if (base === 0) return { ok: true, culpables: [] };
  const culpables = [];
  (P.volumenes || []).forEach((v, i) => {
    if (genus({ ...P, volumenes: P.volumenes.filter((_, j) => j !== i) }) === 0) culpables.push({ tipo: 'volumen', i, nombre: v.nombre || `Volumen ${i + 1}` });
  });
  const muros = [...new Set((P.elementos || []).map((e) => e.pared))];
  for (const m of muros) {
    for (const t of ['hueco', 'relieve']) {
      const sin = P.elementos.filter((e) => !(e.pared === m && e.tipo === t));
      if (sin.length !== P.elementos.length && genus({ ...P, elementos: sin }) === 0) culpables.push({ tipo: 'elementos', pared: m, clase: t, nombre: `${t === 'hueco' ? 'Huecos' : 'Relieves'} de la pared P${m}` });
    }
  }
  return { ok: false, genus: base, culpables };
}
