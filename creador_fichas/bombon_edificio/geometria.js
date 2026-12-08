// =====================================================================
//  Bombón Arquitectónico · Pastelería 2.0
//  Núcleo paramétrico: convierte la descripción de un edificio en un sólido
//  estanco listo para MoldBoxer. Usa manifold-3d (WASM).
//
//  Unidades de entrada: METROS reales (planta, alturas, huecos).
//  Unidades de salida: MILÍMETROS (escala = mm por metro).
//  La cara plana del bombón queda en z = 0.
// =====================================================================

export const DENSIDAD_CHOCOLATE = 1.3; // g/cm³ (aprox. chocolate negro templado)

// ---------- Utilidades de número aleatorio reproducible ----------
function rng(seed) {
  let s = (seed >>> 0) || 1;
  return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
}
function normal(r) { // Box-Muller
  const u = Math.max(r(), 1e-9), v = r();
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
}

// ---------- Geometría 2D ----------
export function areaPoligono(p) {
  let a = 0;
  for (let i = 0; i < p.length; i++) {
    const [x1, y1] = p[i], [x2, y2] = p[(i + 1) % p.length];
    a += x1 * y2 - x2 * y1;
  }
  return a / 2;
}
const antihorario = (p) => (areaPoligono(p) >= 0 ? p : [...p].reverse());

/** Devuelve las paredes en el orden en que el usuario dibujó la planta. */
export function paredes(planta) {
  return planta.map((p, i) => [p, planta[(i + 1) % planta.length]]);
}

/** Tras grabar juntas, en esquinas muy agudas pueden quedar astillas sueltas: se queda la pieza principal. */
function piezaPrincipal(M, m, k) {
  const partes = m.decompose();
  if (partes.length <= 1) { partes.forEach((p) => p !== m && k(p)); return m; }
  partes.forEach(k);
  return partes.reduce((a, b) => (b.volume() > a.volume() ? b : a));
}

// ---------- Textura de muro: juntas de piedra o ladrillo ----------
// Devuelve una lista de franjas (en coordenadas de una cara: u a lo ancho, v a lo alto, en mm)
// que se graban como juntas. 'piedra': hiladas de altura variable y juntas al azar; 'ladrillo': aparejo regular.
export const TEXTURA_POR_DEFECTO = { tipo: 'ninguna', paso: 1.6, junta: 0.35, profundidad: 0.25, semilla: 3 };
export function juntas(T, ancho, alto) {
  const t = { ...TEXTURA_POR_DEFECTO, ...(T || {}) };
  if (t.tipo !== 'piedra' && t.tipo !== 'ladrillo') return { horizontales: [], verticales: [] };
  const r = rng(t.semilla), hs = [], vs = [];
  let v = t.paso * (t.tipo === 'piedra' ? 0.6 + 0.6 * r() : 1), fila = 0;
  while (v < alto - t.junta) {
    const h = t.tipo === 'piedra' ? t.paso * (0.75 + 0.5 * r()) : t.paso;
    hs.push(v);
    // juntas verticales de la hilada que hay ENCIMA de esta línea
    const largo = t.tipo === 'piedra' ? () => t.paso * (1.4 + 1.8 * r()) : () => t.paso * 2.2;
    let u = t.tipo === 'ladrillo' ? (fila % 2 ? t.paso * 1.1 : 0) : -r() * t.paso * 2;
    while ((u += largo()) < ancho) vs.push([u, v, Math.min(h, alto - v)]);
    v += h; fila++;
  }
  // juntas verticales de la primera hilada (de 0 a la primera línea)
  let u = 0; while ((u += t.paso * (t.tipo === 'piedra' ? 1.4 + 1.8 * r() : 2.2)) < ancho) vs.push([u, 0, hs[0] ?? alto]);
  return { horizontales: hs, verticales: vs, t };
}

// =====================================================================
//  Parámetros por defecto (= Hotel Puntagrande, El Hierro)
// =====================================================================
export const PRESET_PUNTAGRANDE = {
  nombre: 'Hotel Puntagrande · El Hierro',
  escala: 2.0,                         // mm por metro
  // Planta en metros. Eje X = eje largo del edificio (para el perfil del tejado).
  // Pared 0: fachada principal (lado mar). Orden: el que tú dibujes.
  planta: [[-11.55, 0], [5.25, 0], [10.75, 5.3], [-10.75, 5.3]],
  muro: { grosorPretil: 0.65, alturaPretil: 0.4, hundidoCubierta: 0.25 },
  // Perfil del tejado a lo largo del eje X: puntos {x (m), h (m), curva}
  // curva describe el tramo que LLEGA a ese punto: recta | suave | concava | convexa
  tejado: [
    { x: -12, h: 6.5, curva: 'recta' },
    { x: -7.95, h: 6.5, curva: 'recta' },
    { x: -6.45, h: 8.3, curva: 'suave' },
    { x: -0.86, h: 8.3, curva: 'recta' },
    { x: 2.58, h: 6.5, curva: 'concava' },
    { x: 12, h: 6.5, curva: 'recta' },
  ],
  // Huecos (rebajados) y relieves (en positivo) sobre las paredes.
  // pared = índice; pos = 0..1 a lo largo de la pared; z, ancho, alto en metros
  elementos: [
    ...[0.105, 0.33, 0.435, 0.58].map((pos) => ({ tipo: 'hueco', pared: 0, pos, z: 3.7, ancho: 1.0, alto: 1.8 })),
    ...[0.165, 0.495, 0.71, 0.83, 0.92].map((pos) => ({ tipo: 'hueco', pared: 0, pos, z: 4.3, ancho: 1.0, alto: 0.8 })),
    { tipo: 'hueco', pared: 0, pos: 0.14, z: 0.7, ancho: 1.9, alto: 1.6 },
    { tipo: 'hueco', pared: 0, pos: 0.56, z: 0, ancho: 0.9, alto: 2.3 },
    ...[0.35, 0.7].map((pos) => ({ tipo: 'hueco', pared: 1, pos, z: 4.3, ancho: 1.0, alto: 0.8 })),
    ...[0.2, 0.45, 0.7].map((pos) => ({ tipo: 'hueco', pared: 2, pos, z: 4.3, ancho: 1.0, alto: 0.8 })),
    { tipo: 'hueco', pared: 3, pos: 0.5, z: 3.7, ancho: 1.0, alto: 1.5 },
    { tipo: 'hueco', pared: 3, pos: 0.5, z: 0.9, ancho: 1.0, alto: 1.5 },
  ],
  // Salientes en planta baja (u otras alturas)
  salientes: [
    {
      pared: 0, desde: 0.27, hasta: 0.50, forma: 'triangulo', angulo: 30, fondo: 1.6,
      alto: 3.2, antepecho: true, zocalo: 1.8,  // zócalo en mm (para desmoldar)
      huecos: [
        { cara: 'derecha', pos: 0.5, z: 0, ancho: 0.9, alto: 2.3 },
        { cara: 'izquierda', pos: 0.5, z: 0.8, ancho: 0.9, alto: 1.4 },
      ],
    },
  ],
  base: { tipo: 'roca', alto: 4.5, margen: 0.6, semilla: 7, bultos: 7, rugosidad: 0.15 },
  rebajeHuecos: 0.7, // mm
  relieveElementos: 0.4, // mm
};

// =====================================================================
//  Perfil del tejado
// =====================================================================
export function alturaTejado(perfil, x) {
  const p = [...perfil].sort((a, b) => a.x - b.x);
  if (x <= p[0].x) return p[0].h;
  if (x >= p[p.length - 1].x) return p[p.length - 1].h;
  for (let i = 1; i < p.length; i++) {
    const a = p[i - 1], b = p[i];
    if (x <= b.x) {
      const s = (x - a.x) / Math.max(b.x - a.x, 1e-9);
      let f;
      switch (b.curva) {
        case 'suave': f = (1 - Math.cos(Math.PI * s)) / 2; break;
        // cóncava: si baja, cae rápido y se tiende; si sube, arranca plana y se empina
        case 'concava': f = b.h < a.h ? 1 - Math.pow(1 - s, 2.2) : Math.pow(s, 2.2); break;
        case 'convexa': f = b.h < a.h ? Math.pow(s, 2.2) : 1 - Math.pow(1 - s, 2.2); break;
        default: f = s;
      }
      return a.h + (b.h - a.h) * f;
    }
  }
  return p[p.length - 1].h;
}

// =====================================================================
//  Constructor principal
// =====================================================================
export function construir(wasm, P) {
  if (P.modo === 'fachada') return construirFachada(wasm, P);
  const { Manifold: M, CrossSection: CS } = wasm;
  const S = P.escala;
  const Z0 = P.base.tipo === 'ninguna' ? 0 : P.base.alto;
  const REC = P.rebajeHuecos, REL = P.relieveElementos;
  const basura = []; // para liberar memoria WASM al final
  const k = (m) => (basura.push(m), m);

  const caja = (x0, y0, z0, x1, y1, z1) => k(M.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0]));
  const cs = (pts) => k(new CS([antihorario(pts)]));

  // Planta en mm (se conserva el orden de paredes del usuario)
  const plantaUsuario = P.planta.map(([x, y]) => [x * S, y * S]);
  const ccw = areaPoligono(plantaUsuario) >= 0;
  const plantaCS = cs(plantaUsuario);
  const xs = plantaUsuario.map((p) => p[0]), ys = plantaUsuario.map((p) => p[1]);
  const bb = { x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys) };

  // Pared i -> extremos ordenados en sentido antihorario (exterior a la derecha)
  const paredCCW = (i) => {
    const a = plantaUsuario[i], b = plantaUsuario[(i + 1) % plantaUsuario.length];
    return ccw ? [a, b] : [b, a];
  };
  const posCCW = (pos) => (ccw ? pos : 1 - pos);

  // ---------------- Volumen extruido del perfil del tejado ----------------
  const volumenPerfil = (dz) => {
    const n = 240, pts = [[bb.x0 - 2, -5]];
    for (let i = 0; i <= n; i++) {
      const x = bb.x0 - 1 + (bb.x1 - bb.x0 + 2) * (i / n);
      pts.push([x, Z0 + alturaTejado(P.tejado, x / S) * S + dz]);
    }
    pts.push([bb.x1 + 2, -5]);
    const ancho = bb.y1 - bb.y0 + 40;
    return k(k(M.extrude([antihorario(pts)], ancho)).rotate([90, 0, 0]).translate([0, bb.y1 + 20, 0]));
  };

  const WALL = P.muro.grosorPretil * S;
  const PAR = P.muro.alturaPretil * S;
  const HUND = P.muro.hundidoCubierta * S;

  // ---------------- Edificio ----------------
  let edif = k(k(M.extrude(plantaCS, 200)).translate([0, 0, Z0]).intersect(volumenPerfil(PAR)));
  if (WALL > 0 && HUND > 0) {
    const interior = k(plantaCS.offset(-WALL, 'Miter'));
    if (!interior.isEmpty()) {
      const hueco = k(k(M.extrude(interior, 200)).translate([0, 0, Z0 + 0.5]).subtract(volumenPerfil(-HUND)));
      edif = k(edif.subtract(hueco));
    }
  }

  // ---------------- Elementos sobre paredes ----------------
  // Caja orientada en una pared (p0->p1 antihorario): y local + hacia dentro
  const enPared = (p0, p1, pos, z, ancho, alto, dentro, fuera) => {
    const dx = p1[0] - p0[0], dy = p1[1] - p0[1], L = Math.hypot(dx, dy);
    const c = [p0[0] + dx * pos, p0[1] + dy * pos];
    const ang = (Math.atan2(dy, dx) * 180) / Math.PI;
    return k(caja(-ancho / 2, -fuera, 0, ancho / 2, dentro, alto).rotate([0, 0, ang]).translate([c[0], c[1], Z0 + z]));
  };

  // ---------------- Volúmenes: cuerpos y torres a su propia altura (partes del edificio en OpenStreetMap) ----------------
  for (const v of P.volumenes || []) {
    if (!(v.planta?.length >= 3) || !(v.h > 0) || v.oculto) continue;   // oculto: sustituido por un generador (p. ej. el cabeceo)
    // z0 (m): el volumen empieza a esa altura (vuelos, coronaciones, bandas de lamas); por defecto, desde el suelo
    // los volúmenes en altura bajan 3 cm: así nunca se tocan cara con cara con lo que tienen debajo (sólido siempre cerrado)
    const z0v = Math.max(0, Math.min(+(v.z0 || 0), v.h - 0.05) - (+(v.z0 || 0) > 0 ? 0.03 : 0));
    edif = k(edif.add(k(k(M.extrude(cs(v.planta.map(([x, y]) => [x * S, y * S])), (v.h - z0v) * S)).translate([0, 0, Z0 + z0v * S]))));
    // Cúpula redondeada encima del volumen: casquete elipsoidal inscrito en su planta, de altura v.cupula.alto (m)
    const altoC = +(v.cupula?.alto || 0);
    if (altoC > 0) {
      const n = v.planta.length, cx = v.planta.reduce((s, p) => s + p[0], 0) / n, cy = v.planta.reduce((s, p) => s + p[1], 0) / n;
      let r = Infinity;
      for (let i = 0; i < n; i++) {
        const [x0, y0] = v.planta[i], [x1, y1] = v.planta[(i + 1) % n], L = Math.hypot(x1 - x0, y1 - y0) || 1;
        r = Math.min(r, Math.abs((x1 - x0) * (y0 - cy) - (y1 - y0) * (x0 - cx)) / L);
      }
      if (r > 0.05 && r < Infinity) {
        const R = r * S, z = Z0 + v.h * S;
        const esfera = k(k(M.sphere(R, 64)).scale([1, 1, (altoC * S) / R]).translate([cx * S, cy * S, z]));
        const tapa = k(esfera.intersect(k(caja(cx * S - R - 1, cy * S - R - 1, z - 0.02, cx * S + R + 1, cy * S + R + 1, z + altoC * S + 1))));
        edif = k(edif.add(tapa));
      }
    }
  }

  // ---------------- Textura de los muros (juntas) ----------------
  // Se calcula aquí y se graba después de añadir salientes y marcos, quitando las juntas que quedarían tapadas
  // (si no, dejarían túneles ocultos por debajo).
  let cortesTextura = null;
  if (P.textura && (P.textura.tipo === 'piedra' || P.textura.tipo === 'ladrillo')) {
    const hMin = Math.min(...P.tejado.map((p) => p.h)) * S;
    const altoMuro = Math.max(0, hMin - 0.6);
    const L0 = paredes(plantaUsuario).map(([a, b]) => Math.hypot(b[0] - a[0], b[1] - a[1]));
    const { horizontales, verticales, t } = juntas(P.textura, Math.max(...L0), altoMuro);
    // Cada muro lleva su propio aparejo y deja una esquinera lisa en cada extremo. La esquinera es más ancha cuanto
    // más agudo es el ángulo, para que las juntas de dos muros nunca se alcancen por dentro.
    const cortes = [];
    const n = plantaUsuario.length;
    const esquina = (i) => {   // ángulo interior en el vértice inicial de la pared i (en sentido antihorario)
      const [a0] = paredCCW((i - 1 + n) % n), [b0, b1] = paredCCW(i);
      const d1 = [b0[0] - a0[0], b0[1] - a0[1]], d2 = [b1[0] - b0[0], b1[1] - b0[1]];
      const giro = Math.atan2(d1[0] * d2[1] - d1[1] * d2[0], d1[0] * d2[0] + d1[1] * d2[1]);
      return Math.PI - giro;
    };
    const margen = (ang) => (ang < Math.PI / 2 ? Math.max(0.6, (2 * t.profundidad + 0.2) / Math.sin(Math.max(ang, 0.05))) : 0.6);
    for (let i = 0; i < n; i++) {
      // con planta horaria, paredCCW invierte el orden: el vértice inicial de la pared i es el final de la i+1
      const [p0, p1] = paredCCW(i), L = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]);
      const ini = ccw ? esquina(i) : esquina((i + 1) % n), fin = ccw ? esquina((i + 1) % n) : esquina(i);
      const m0 = margen(ini), m1 = margen(fin);
      if (L - m0 - m1 < 1.5) continue;
      for (const v of horizontales) {
        cortes.push(enPared(p0, p1, (m0 + (L - m1)) / 2 / L, v - t.junta / 2, L - m0 - m1, t.junta, t.profundidad, 1));
      }
      for (const [u, v, h] of verticales) {
        if (u <= m0 || u >= L - m1) continue;
        const v0 = Math.max(v, 0.3);   // sin tocar la cara superior de la base
        if (v + h - v0 > 0.2) cortes.push(enPared(p0, p1, u / L, v0, t.junta, v + h - v0, t.profundidad, 1));
      }
    }
    if (cortes.length) cortesTextura = k(M.union(cortes));
  }

  let restar = [], sumar = [];
  for (const e of P.elementos || []) {
    if (e.pared < 0 || e.pared >= plantaUsuario.length) continue;
    const [p0, p1] = paredCCW(e.pared);
    const args = [p0, p1, posCCW(e.pos), e.z * S, e.ancho * S, e.alto * S];
    if (e.tipo === 'relieve') sumar.push(enPared(...args, 0.3, (e.relieve ?? REL)));
    else {
      restar.push(enPared(...args, (e.rebaje ?? REC), 1.0));
      if (e.marco > 0) {   // marco y alféizar en relieve alrededor del hueco
        const m = e.marco * S;
        sumar.push(enPared(p0, p1, posCCW(e.pos), e.z * S - m * 1.3, e.ancho * S + 2 * m, e.alto * S + m * 2.3, 0.3, 0.3));
      }
    }
  }

  // ---------------- Salientes ----------------
  let zocalos = [];
  for (const s of P.salientes || []) {
    if (s.pared < 0 || s.pared >= plantaUsuario.length) continue;
    const [p0, p1] = paredCCW(s.pared);
    let t0 = posCCW(s.desde), t1 = posCCW(s.hasta);
    if (t0 > t1) [t0, t1] = [t1, t0];
    const d = [p1[0] - p0[0], p1[1] - p0[1]], L = Math.hypot(...d);
    const u = [d[0] / L, d[1] / L];
    const nOut = [u[1], -u[0]]; // derecha del sentido antihorario = exterior
    const at = (t, off) => [p0[0] + d[0] * t + nOut[0] * off, p0[1] + d[1] * t + nOut[1] * off];
    const w = (t1 - t0) * L;
    const tan = Math.tan(((s.angulo ?? 30) * Math.PI) / 180);
    let exterior; // contorno exterior (de A a B)
    if (s.forma === 'triangulo') {
      exterior = [at((t0 + t1) / 2, (w / 2) * tan)];
    } else if (s.forma === 'trapecio') {
      const f = Math.min(s.fondo * S, (w / 2) * tan * 0.98);
      const dt = f / tan / L;
      exterior = [at(t0 + dt, f), at(t1 - dt, f)];
    } else { // rectangulo
      const f = s.fondo * S;
      exterior = [at(t0, f), at(t1, f)];
    }
    const A = at(t0, 0), B = at(t1, 0);
    const solape = 0.6;
    const contorno = [at(t0, -solape), A, ...exterior, B, at(t1, -solape)];
    const salCS = cs(contorno);
    const SH = s.alto * S;
    let sal = k(k(M.extrude(salCS, SH + 0.5)).translate([0, 0, Z0 - 0.5]));
    if (s.antepecho) {
      const anillo = k(salCS.subtract(k(salCS.offset(-0.6, 'Miter'))));
      // recorte para que el antepecho no invada la pared del edificio
      const e = 1 / L;
      const recorte = k(M.extrude(cs([at(t0 - e, -0.3), at(t1 + e, -0.3), at(t1 + e, 50), at(t0 - e, 50)]), 400));
      sal = k(sal.add(k(k(M.extrude(anillo, 0.9)).translate([0, 0, Z0 + SH]).intersect(recorte))));
    }
    // huecos en las caras del saliente
    const caras = [A, ...exterior, B];
    for (const h of s.huecos || []) {
      let i = h.cara === 'derecha' ? caras.length - 2 : h.cara === 'frente' && caras.length === 4 ? 1 : 0;
      // en sentido antihorario la cara "izquierda" (vista desde fuera) es la primera
      restar.push(enPared(caras[i], caras[i + 1], h.pos, h.z * S, h.ancho * S, h.alto * S, REC, 1.0));
    }
    sumar.push(sal);
    if ((s.zocalo ?? 0) > 0 && Z0 > 0) {
      zocalos.push(k(M.extrude(k(salCS.offset(s.zocalo, 'Round')), Z0)));
    }
  }

  if (sumar.length) {
    // marcos y relieves nunca por encima del perfil del edificio (si no, quedarían flotando sobre el tejado)
    const nSal = (P.salientes || []).filter((x) => x.pared >= 0 && x.pared < plantaUsuario.length).length;
    const deElementos = sumar.slice(0, sumar.length - nSal).map((m) => k(m.intersect(volumenPerfil(0))));
    sumar = [...deElementos, ...sumar.slice(sumar.length - nSal)];
    edif = k(M.union([edif, ...sumar]));
  }
  if (cortesTextura) {
    const visibles = sumar.length ? k(cortesTextura.subtract(k(M.union(sumar)))) : cortesTextura;
    edif = piezaPrincipal(M, k(edif.subtract(visibles)), k);
  }
  // los huecos nunca suben hasta el pretil: si una foto los coloca demasiado altos, se recortan bajo la cubierta
  if (restar.length) edif = k(edif.subtract(k(k(M.union(restar)).intersect(volumenPerfil(-HUND - 0.35)))));

  // ---------------- Base ----------------
  let piezas = [edif, ...zocalos];
  const b = P.base;
  if (b.tipo !== 'ninguna' && Z0 > 0) {
    // la base asienta la planta y también los volúmenes que arrancan del suelo (cuerpos bajos, porches, alas):
    // así ningún cuerpo queda volando por encima de la cota 0
    const huellas = [plantaCS, ...(P.volumenes || []).filter((v) => v.planta?.length >= 3 && v.h > 0 && !v.oculto && !(+(v.z0 || 0) > 0))
      .map((v) => cs(v.planta.map(([x, y]) => [x * S, y * S])))];
    const asiento = k(M.union(huellas.map((c) => k(M.extrude(k(c.offset(b.margen * S, 'Round')), Z0)))));
    piezas.push(asiento);
    if (b.tipo === 'roca') {
      const r = rng(b.semilla);
      const n = Math.max(2, b.bultos | 0);
      const bultos = [];
      const cx0 = bb.x0 + 1, cx1 = bb.x1 - 3;
      const cy = (bb.y0 + bb.y1) / 2, hy = (bb.y1 - bb.y0) / 2;
      for (let i = 0; i < n; i++) {
        const cx = cx0 + (cx1 - cx0) * (i / (n - 1));
        const rx = 4 + 1.5 * r(), ry = hy + 1.5 + 1.5 * r(), rz = 3.5 + 1.5 * r();
        const cyy = cy + (r() * 2.5 - 1.5);
        const pts = [];
        for (let j = 0; j < 70; j++) {
          let v = [normal(r), normal(r), normal(r)];
          const nv = Math.hypot(...v); v = v.map((c) => c / nv);
          const rr = 1 + (r() * 2 - 1) * b.rugosidad;
          pts.push([cx + v[0] * rx * rr, cyy + v[1] * ry * rr, 2 + v[2] * rz * rr]);
        }
        bultos.push(k(M.hull(pts)));
      }
      piezas.push(k(k(M.union(bultos)).intersect(caja(bb.x0 - 60, bb.y0 - 60, 0, bb.x1 + 60, bb.y1 + 60, Z0))));
    }
  }
  const modelo = M.union(piezas);
  for (const m of basura) { try { m.delete(); } catch { /* ya liberado */ } }
  return modelo;
}

// =====================================================================
//  Modo fachada: cuando solo se conoce la fachada, su silueta es el contorno
//  del bombón y la propia fachada (huecos y relieves) es la cara superior.
//  P.planta = silueta en metros (x = ancho, y = altura sobre el suelo).
//  P.elementos = [{ tipo: 'hueco'|'relieve', x (centro), z (abajo), ancho, alto }] en metros.
//  P.fachada = { grosor (mm), bisel (mm) }.
// =====================================================================
export const FACHADA_POR_DEFECTO = { grosor: 7, bisel: 0.6 };

export function construirFachada(wasm, P) {
  const { Manifold: M, CrossSection: CS } = wasm;
  const S = P.escala, F = { ...FACHADA_POR_DEFECTO, ...(P.fachada || {}) };
  const T = Math.max(2, F.grosor), REC = P.rebajeHuecos, REL = P.relieveElementos;
  const basura = []; const k = (m) => (basura.push(m), m);
  const silueta = k(new CS([antihorario(P.planta.map(([x, y]) => [x * S, y * S]))]));
  // cuerpo con un pequeño bisel arriba (desmoldeo y canto menos frágil)
  const b = Math.min(Math.max(0, F.bisel), T / 3);
  let cuerpo = k(M.extrude(silueta, T - b));
  if (b > 0) {
    const arriba = k(silueta.offset(-b, 'Round'));
    if (!arriba.isEmpty()) cuerpo = k(cuerpo.add(k(M.hull([k(k(M.extrude(silueta, 0.01)).translate([0, 0, T - b - 0.01])), k(k(M.extrude(arriba, 0.01)).translate([0, 0, T - 0.01]))]))));
  }
  // textura de la pared en la cara superior (juntas grabadas), recortada para dejar limpio el canto
  const xs = P.planta.map((p) => p[0] * S), ys = P.planta.map((p) => p[1] * S);
  const bx0 = Math.min(...xs), by0 = Math.min(...ys), bx1 = Math.max(...xs), by1 = Math.max(...ys);
  const { horizontales, verticales, t: tx } = juntas(P.textura, bx1 - bx0, by1 - by0);
  if (horizontales.length) {
    const cortes = [];
    for (const v of horizontales) cortes.push(k(M.cube([bx1 - bx0, tx.junta, tx.profundidad + 1]).translate([bx0, by0 + v - tx.junta / 2, T - tx.profundidad])));
    for (const [u, v, h] of verticales) cortes.push(k(M.cube([tx.junta, h, tx.profundidad + 1]).translate([bx0 + u - tx.junta / 2, by0 + v, T - tx.profundidad])));
    const zona = k(M.extrude(k(silueta.offset(-Math.max(0.6, b + 0.2), 'Round')), T + 5));
    cuerpo = piezaPrincipal(M, k(cuerpo.subtract(k(k(M.union(cortes)).intersect(zona)))), k);
  }
  const restar = [], sumar = [];
  const fondo = tx?.profundidad ?? 0.25;
  // planos de la fachada a otro nivel: balcones, cornisas, zócalos (+) o retranqueos (−); nivel en mm
  for (const pl of P.planos || []) {
    if (!(pl.contorno?.length >= 3) || !pl.nivel) continue;
    const cs = k(new CS([antihorario(pl.contorno.map(([x, y]) => [x * S, y * S]))]));
    if (pl.nivel > 0) sumar.push(k(k(M.extrude(cs, pl.nivel + fondo + 0.05)).translate([0, 0, T - fondo - 0.05])));
    else restar.push(k(k(M.extrude(cs, -pl.nivel + 1)).translate([0, 0, T + pl.nivel])));
  }
  for (const e of P.elementos || []) {
    if (!(e.x != null && e.ancho > 0 && e.alto > 0)) continue;
    const x0 = (e.x - e.ancho / 2) * S, x1 = (e.x + e.ancho / 2) * S, y0 = e.z * S, y1 = (e.z + e.alto) * S;
    if (e.tipo === 'relieve') sumar.push(k(M.cube([x1 - x0, y1 - y0, (e.relieve ?? REL) + fondo + 0.05]).translate([x0, y0, T - fondo - 0.05])));
    else {
      const r = e.rebaje ?? REC; restar.push(k(M.cube([x1 - x0, y1 - y0, r + 1]).translate([x0, y0, T - r])));
      if (e.marco > 0) {   // marco y alféizar en relieve
        const m = e.marco * S;
        sumar.push(k(M.cube([x1 - x0 + 2 * m, y1 - y0 + m * 2.3, 0.3 + fondo + 0.05]).translate([x0 - m, y0 - m * 1.3, T - fondo - 0.05])));
      }
    }
  }
  if (sumar.length) cuerpo = k(M.union([cuerpo, ...sumar]).intersect(k(M.extrude(silueta, T + 10))));
  if (restar.length) cuerpo = k(cuerpo.subtract(k(M.union(restar))));
  const modelo = M.union([cuerpo]);
  for (const m of basura) { try { m.delete(); } catch { /* ya liberado */ } }
  return modelo;
}

/** Pasa una fachada detectada en una foto (coordenadas 0–1 de la imagen, v hacia abajo) a metros reales. */
export function fachadaDesdeFoto(det, anchoPx, altoPx, medidas = {}) {
  const us = det.contorno.map((p) => p[0]), vs = det.contorno.map((p) => p[1]);
  const u0 = Math.min(...us), u1 = Math.max(...us), v0 = Math.min(...vs), v1 = Math.max(...vs);
  const anchoFotoPx = (u1 - u0) * anchoPx, altoFotoPx = (v1 - v0) * altoPx;
  let k; // metros por píxel
  if (medidas.ancho_m) k = medidas.ancho_m / anchoFotoPx;
  else if (medidas.alto_m) k = medidas.alto_m / altoFotoPx;
  else k = 12 / anchoFotoPx; // sin medidas: 12 m de ancho, editable
  const aM = (u, v) => [+((u - u0) * anchoPx * k).toFixed(2), +((v1 - v) * altoPx * k).toFixed(2)];
  const planta = det.contorno.map(([u, v]) => aM(u, v));
  const elementos = (det.huecos || []).map((h) => {
    const [x, z] = aM(h.u + h.w / 2, h.v + h.h);
    const e = { tipo: h.tipo === 'cartel' ? 'relieve' : 'hueco', x, z, ancho: +(h.w * anchoPx * k).toFixed(2), alto: +(h.h * altoPx * k).toFixed(2) };
    if (h.marco && e.tipo === 'hueco') e.marco = +Math.max(0.08, Math.min(0.25, e.ancho * 0.12)).toFixed(2);
    return e;
  });
  // detalles de la fachada → planos a otro nivel (mm sobre la cara)
  const planos = (det.detalles || []).filter((d) => d.contorno?.length >= 3).map((d) => ({
    tipo: d.tipo, nivel: +(NIVEL_DETALLE[d.tipo] ?? 0.5) * Math.max(1, Math.min(3, d.nivel || 1)) / (d.tipo === 'rehundido' ? 1 : 1),
    contorno: d.contorno.map(([u, v]) => aM(u, v)),
  }));
  const textura = MATERIAL_TEXTURA[det.material] ? { ...TEXTURA_POR_DEFECTO, ...MATERIAL_TEXTURA[det.material] } : null;
  // calibración de la foto en el mismo sistema (para dibujar la silueta encima)
  const calib = { mPorPx: k, rot: 0, tx: -u0 * anchoPx * k, ty: v1 * altoPx * k };
  return { planta, elementos, planos, textura, calib, ancho: (u1 - u0) * anchoPx * k, alto: (v1 - v0) * altoPx * k };
}
// Relieve de cada detalle (mm por nivel) y textura por material
export const NIVEL_DETALLE = { saliente: 1.0, balcon: 0.8, cornisa: 0.5, banda: 0.4, zocalo: 0.4, escalera: 0.6, barandilla: 0.45, rehundido: -0.5 };
export const MATERIAL_TEXTURA = { piedra: { tipo: 'piedra', paso: 1.6 }, ladrillo: { tipo: 'ladrillo', paso: 0.9 }, mixto: { tipo: 'piedra', paso: 2.2 } };

/**
 * Perfil del tejado a partir de la silueta de una fachada fotografiada de frente, para la pared (izq → dcha vista
 * desde fuera) que va de `izq` a `dcha` (en metros). Solo tiene sentido si esa pared va a lo largo del eje X.
 * Devuelve puntos {x, h, curva} o null.
 */
export function perfilDesdeSilueta(det, anchoPx, altoPx, izq, dcha, muestras = 28) {
  const pol = det.contorno, us = pol.map((p) => p[0]), vs = pol.map((p) => p[1]);
  const u0 = Math.min(...us), u1 = Math.max(...us), v1 = Math.max(...vs);
  const L = Math.hypot(dcha[0] - izq[0], dcha[1] - izq[1]);
  if (Math.abs(dcha[1] - izq[1]) > 0.25 * L || L <= 0) return null;   // la pared no va a lo largo de X
  const k = L / ((u1 - u0) * anchoPx);
  const arriba = (u) => {   // v más alto (menor) del contorno en la vertical u
    let mejor = Infinity;
    pol.forEach((a, i) => {
      const b = pol[(i + 1) % pol.length];
      if ((a[0] - u) * (b[0] - u) > 0 || a[0] === b[0]) return;
      mejor = Math.min(mejor, a[1] + (b[1] - a[1]) * (u - a[0]) / (b[0] - a[0]));
    });
    return mejor;
  };
  const puntos = [];
  for (let i = 0; i <= muestras; i++) {
    const t = i / muestras, u = u0 + (u1 - u0) * (0.01 + 0.98 * t), v = arriba(u);
    if (!isFinite(v)) continue;
    puntos.push({ x: +(izq[0] + (dcha[0] - izq[0]) * t).toFixed(2), h: +Math.max(1, (v1 - v) * altoPx * k).toFixed(2), curva: 'recta' });
  }
  if (puntos.length < 3) return null;
  // en fotos con algo de perspectiva los extremos de la silueta caen hacia el suelo: se descartan esos tramos
  const maximo = Math.max(...puntos.map((p) => p.h));
  while (puntos.length > 3 && puntos[0].h < 0.35 * maximo) puntos.shift();
  while (puntos.length > 3 && puntos[puntos.length - 1].h < 0.35 * maximo) puntos.pop();
  puntos.sort((a, b) => a.x - b.x);
  // alarga los extremos para cubrir toda la planta
  return [{ ...puntos[0], x: +(puntos[0].x - 40).toFixed(2) }, ...puntos, { ...puntos[puntos.length - 1], x: +(puntos[puntos.length - 1].x + 40).toFixed(2) }];
}

/** Coloca los huecos detectados en una foto frontal sobre una pared del edificio 3D (la foto cubre toda la pared). */
export function huecosEnPared(det, anchoPx, altoPx, pared, largoPared) {
  const us = det.contorno.map((p) => p[0]), vs = det.contorno.map((p) => p[1]);
  const u0 = Math.min(...us), u1 = Math.max(...us), v1 = Math.max(...vs);
  const k = largoPared / ((u1 - u0) * anchoPx);   // metros por píxel (foto de frente: misma escala en vertical)
  return (det.huecos || []).map((h) => {
    const e = { tipo: h.tipo === 'cartel' ? 'relieve' : 'hueco', pared, pos: +((h.u + h.w / 2 - u0) / (u1 - u0)).toFixed(3),
      z: +((v1 - h.v - h.h) * altoPx * k).toFixed(2), ancho: +(h.w * anchoPx * k).toFixed(2), alto: +(h.h * altoPx * k).toFixed(2) };
    if (h.marco && e.tipo === 'hueco') e.marco = +Math.max(0.08, Math.min(0.25, e.ancho * 0.12)).toFixed(2);
    return e;
  }).filter((e) => e.pos > 0 && e.pos < 1 && e.ancho > 0.2);
}

// =====================================================================
//  Exportación
// =====================================================================
export function malla(modelo) {
  const m = modelo.getMesh();
  const np = m.numProp;
  const pos = new Float32Array((m.vertProperties.length / np) * 3);
  for (let i = 0, j = 0; i < m.vertProperties.length; i += np, j += 3) {
    pos[j] = m.vertProperties[i]; pos[j + 1] = m.vertProperties[i + 1]; pos[j + 2] = m.vertProperties[i + 2];
  }
  return { posiciones: pos, indices: Uint32Array.from(m.triVerts) };
}

export function stlBinario({ posiciones: v, indices: t }, cabecera = 'Bombon arquitectonico - Pasteleria 2.0') {
  const n = t.length / 3, buf = new ArrayBuffer(84 + n * 50), dv = new DataView(buf);
  for (let i = 0; i < Math.min(80, cabecera.length); i++) dv.setUint8(i, cabecera.charCodeAt(i) & 0x7f);
  dv.setUint32(80, n, true);
  let o = 84;
  for (let f = 0; f < n; f++) {
    const a = t[f * 3] * 3, b = t[f * 3 + 1] * 3, c = t[f * 3 + 2] * 3;
    const ux = v[b] - v[a], uy = v[b + 1] - v[a + 1], uz = v[b + 2] - v[a + 2];
    const wx = v[c] - v[a], wy = v[c + 1] - v[a + 1], wz = v[c + 2] - v[a + 2];
    let nx = uy * wz - uz * wy, ny = uz * wx - ux * wz, nz = ux * wy - uy * wx;
    const l = Math.hypot(nx, ny, nz) || 1;
    for (const x of [nx / l, ny / l, nz / l]) { dv.setFloat32(o, x, true); o += 4; }
    for (const idx of [a, b, c]) for (let q = 0; q < 3; q++) { dv.setFloat32(o, v[idx + q], true); o += 4; }
    dv.setUint16(o, 0, true); o += 2;
  }
  return buf;
}

export function resumen(modelo) {
  const bbx = modelo.boundingBox();
  const tam = [0, 1, 2].map((i) => bbx.max[i] - bbx.min[i]);
  const vol = modelo.volume() / 1000; // cm³
  return { tam, volumen: vol, gramos: vol * DENSIDAD_CHOCOLATE, triangulos: modelo.numTri(), genus: modelo.genus() };
}
