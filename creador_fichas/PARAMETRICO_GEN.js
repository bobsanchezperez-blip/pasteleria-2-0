/* Generador paramétrico de tartas y moldes (estilo relieve matemático).
 * Sin dependencias: sirve en el navegador (window.Parametrico) y en Node (pruebas).
 * Todo en milímetros. El molde se imprime con la cavidad hacia arriba; la cara con relieve de la tarta
 * es el fondo de la cavidad. */
(function (root) {
  'use strict';
  const TAU = Math.PI * 2;
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
  const FORMAS = ['redonda', 'cuadrada', 'rosco', 'cupula', 'contorno'];
  const PATRONES = ['ninguno', 'espiral', 'nautilus'];
  const PERFILES = ['suave', 'afilado', 'sierra'];
  const DEFAULTS = { forma: 'redonda', diametro: 160, hueco: 30, altura: 40, patron: 'espiral', brazos: 5, torsion: 4,
    profundidad: 12, perfil: 'suave', crecimiento: 0.6, desmoldeo: 3, margen: 8, base: 3, labio: 3, paso: 1.5,
    logo_modo: 'relieve', logo_escala: 60, logo_x: 0, logo_y: 0, logo_rot: 0, logo_altura: 2, logo_invertir: false, contorno_umbral: 0.5, contorno_invertir: false, base_lisa: 0,
    relieve_img_alto: 2, relieve_img_invertir: false };
  const LIMITS = { diametro: [25, 320], hueco: [10, 70], altura: [5, 90], brazos: [1, 16], torsion: [0, 14], profundidad: [0, 40],
    crecimiento: [0, 1], desmoldeo: [0, 20], margen: [4, 20], base: [2, 12], labio: [0, 10], paso: [0.3, 3],
    logo_escala: [5, 150], logo_x: [-200, 200], logo_y: [-200, 200], logo_rot: [-180, 180], logo_altura: [0.2, 12], contorno_umbral: [0.05, 0.95], base_lisa: [0, 80], relieve_img_alto: [0, 20] };
  const LOGO_MODOS = ['relieve', 'bajorrelieve'];

  function norm(input) {
    const p = Object.assign({}, DEFAULTS, input || {});
    if (!FORMAS.includes(p.forma)) p.forma = DEFAULTS.forma;
    if (!PATRONES.includes(p.patron)) p.patron = DEFAULTS.patron;
    if (!PERFILES.includes(p.perfil)) p.perfil = DEFAULTS.perfil;
    Object.keys(LIMITS).forEach((k) => { const v = Number(p[k]); p[k] = clamp(Number.isFinite(v) ? v : DEFAULTS[k], LIMITS[k][0], LIMITS[k][1]); });
    if (!LOGO_MODOS.includes(p.logo_modo)) p.logo_modo = 'relieve';
    p.logo_invertir = !!p.logo_invertir;
    p.contorno_invertir = !!p.contorno_invertir;
    p.relieve_img_invertir = !!p.relieve_img_invertir;
    if (!(p.contornoGray && p.contornoGray.data && p.contornoGray.w > 1 && p.contornoGray.h > 1 && p.contornoGray.data.length >= p.contornoGray.w * p.contornoGray.h)) p.contornoGray = null;
    if (!(p.contornoMask && p.contornoMask.data && p.contornoMask.w > 1 && p.contornoMask.h > 1 && p.contornoMask.data.length >= p.contornoMask.w * p.contornoMask.h)) p.contornoMask = null;
    if (!(p.logoMask && p.logoMask.data && p.logoMask.w > 1 && p.logoMask.h > 1 && p.logoMask.data.length >= p.logoMask.w * p.logoMask.h)) p.logoMask = null;
    p.brazos = Math.round(p.brazos);
    // el relieve nunca puede dejar la tarta sin cuerpo
    // base lisa: franja recta inferior de la misma silueta; el relieve empieza encima y nunca baja de ella
    p.base_lisa = Math.min(p.base_lisa, Math.max(0, p.altura - 1));
    p.profundidad = Math.min(p.profundidad, p.altura * 0.8, p.altura - p.base_lisa);
    // Piezas pequeñas (bombones): el paso de malla se acota para que haya al menos ~110 celdas a lo ancho
    // Con la imagen en relieve hace falta más detalle: al menos ~250 celdas a lo ancho
    const conImagen = p.forma === 'contorno' && p.contornoMask && p.contornoGray && p.relieve_img_alto > 0;
    p.paso_efectivo = Math.max(0.15, Math.min(p.paso, p.diametro / (conImagen ? 250 : 110)));
    return p;
  }

  // relieve 0..1 a partir de la fase (0 = fondo del surco, 1 = cresta)
  function perfil(kind, phase) {
    const s = ((phase / TAU) % 1 + 1) % 1;
    if (kind === 'afilado') return 1 - Math.abs(s * 2 - 1);
    if (kind === 'sierra') return s < 0.9 ? Math.pow(s / 0.9, 1.35) : (1 - s) / 0.1; // sube despacio y cae en seco
    return 0.5 + 0.5 * Math.cos(phase);
  }

  // Imagen importada (máscara 0..1, y hacia abajo) colocada sobre la cara superior:
  // escala = % del ancho de la pieza; posición en mm desde el centro; rotación en grados.
  function logoSampler(p) {
    const L = p.logoMask; if (!L) return null;
    const W = L.w, H = L.h, wm = p.diametro * p.logo_escala / 100, hm = wm * H / W, rot = p.logo_rot * Math.PI / 180, c = Math.cos(rot), sn = Math.sin(rot);
    return function (x, y) {
      const dx = x - p.logo_x, dy = y - p.logo_y, rx = dx * c + dy * sn, ry = -dx * sn + dy * c, u = rx / wm + 0.5, v = 0.5 - ry / hm;
      if (u < 0 || u > 1 || v < 0 || v > 1) return 0;
      const fx = u * (W - 1), fy = v * (H - 1), x0 = Math.floor(fx), y0 = Math.floor(fy), x1 = Math.min(W - 1, x0 + 1), y1 = Math.min(H - 1, y0 + 1), tx = fx - x0, ty = fy - y0, D = L.data;
      let m = (D[y0 * W + x0] * (1 - tx) + D[y0 * W + x1] * tx) * (1 - ty) + (D[y1 * W + x0] * (1 - tx) + D[y1 * W + x1] * tx) * ty;
      if (p.logo_invertir) m = 1 - m;
      return smooth(0.3, 0.7, m);
    };
  }

  // Distancia euclídea exacta (Felzenszwalb y Huttenlocher) en 1D sobre f, resultado al cuadrado en d.
  function edt1d(f, n, d, v, z) {
    let k = 0; v[0] = 0; z[0] = -Infinity; z[1] = Infinity;
    for (let q = 1; q < n; q++) {
      let s = ((f[q] + q * q) - (f[v[k]] + v[k] * v[k])) / (2 * q - 2 * v[k]);
      while (s <= z[k]) { k--; s = ((f[q] + q * q) - (f[v[k]] + v[k] * v[k])) / (2 * q - 2 * v[k]); }
      k++; v[k] = q; z[k] = s; z[k + 1] = Infinity;
    }
    k = 0;
    for (let q = 0; q < n; q++) { while (z[k + 1] < q) k++; d[q] = (q - v[k]) * (q - v[k]) + f[v[k]]; }
  }
  function edt2d(grid, W, H) { // grid: 0 donde está el objetivo, Infinity en el resto → distancia² al objetivo
    const n = Math.max(W, H), f = new Float64Array(n), d = new Float64Array(n), v = new Int32Array(n), z = new Float64Array(n + 1);
    for (let x = 0; x < W; x++) { for (let y = 0; y < H; y++) f[y] = grid[y * W + x]; edt1d(f, H, d, v, z); for (let y = 0; y < H; y++) grid[y * W + x] = d[y]; }
    for (let y = 0; y < H; y++) { for (let x = 0; x < W; x++) f[x] = grid[y * W + x]; edt1d(f, W, d, v, z); for (let x = 0; x < W; x++) grid[y * W + x] = d[x]; }
    return grid;
  }
  // Contorno de una imagen: campo de distancia con signo (en píxeles, positivo dentro) con un margen vacío de 2 px.
  const SDF_CACHE = typeof WeakMap !== 'undefined' ? new WeakMap() : null;
  function contourSdf(p) {
    const L = p.contornoMask, key = p.contorno_umbral + '|' + p.contorno_invertir;
    const hit = SDF_CACHE && SDF_CACHE.get(L); if (hit && hit.key === key) return hit;
    const pad = 2, W = L.w + 2 * pad, H = L.h + 2 * pad, inside = new Uint8Array(W * H);
    let n = 0;
    for (let y = 0; y < L.h; y++) for (let x = 0; x < L.w; x++) {
      let m = L.data[y * L.w + x]; if (p.contorno_invertir) m = 1 - m;
      if (m >= p.contorno_umbral) { inside[(y + pad) * W + x + pad] = 1; n++; }
    }
    const dOut = new Float64Array(W * H), dIn = new Float64Array(W * H);
    for (let k = 0; k < W * H; k++) { dOut[k] = inside[k] ? 0 : Infinity; dIn[k] = inside[k] ? Infinity : 0; }
    edt2d(dOut, W, H); edt2d(dIn, W, H);
    const sdf = new Float32Array(W * H);
    for (let k = 0; k < W * H; k++) sdf[k] = inside[k] ? Math.sqrt(dIn[k]) - 0.5 : 0.5 - Math.sqrt(dOut[k]);
    const out = { key, sdf, W, H, pad, area: n };
    if (SDF_CACHE) SDF_CACHE.set(L, out);
    return out;
  }
  // La imagen se centra y su lado mayor mide «diámetro / lado»; devuelve la distancia en mm al contorno (positiva dentro).
  function contourSampler(p) {
    const L = p.contornoMask; if (!L) return null;
    const S = contourSdf(p); if (!S.area) return null;
    const mm = p.diametro / Math.max(L.w, L.h), cx = (L.w - 1) / 2 + S.pad, cy = (L.h - 1) / 2 + S.pad;
    return function (x, y) {
      const fx = x / mm + cx, fy = cy - y / mm;
      const gx = clamp(fx, 0, S.W - 1), gy = clamp(fy, 0, S.H - 1), out = Math.hypot(fx - gx, fy - gy);
      const x0 = Math.min(S.W - 2, Math.floor(gx)), y0 = Math.min(S.H - 2, Math.floor(gy)), tx = gx - x0, ty = gy - y0, D = S.sdf, W = S.W;
      const v = (D[y0 * W + x0] * (1 - tx) + D[y0 * W + x0 + 1] * tx) * (1 - ty) + (D[(y0 + 1) * W + x0] * (1 - tx) + D[(y0 + 1) * W + x0 + 1] * tx) * ty;
      return (v - out) * mm;
    };
  }

  // Relieve de la propia imagen (gris 0..1, claro = alto) con la misma colocación que el contorno.
  function graySampler(p) {
    const G = p.contornoGray, L = p.contornoMask; if (!G || !L || p.relieve_img_alto <= 0) return null;
    const mm = p.diametro / Math.max(L.w, L.h), sx = G.w / L.w, sy = G.h / L.h, cx = (L.w - 1) / 2, cy = (L.h - 1) / 2;
    return function (x, y) {
      const fx = clamp((x / mm + cx) * sx, 0, G.w - 1), fy = clamp((cy - y / mm) * sy, 0, G.h - 1);
      const x0 = Math.min(G.w - 2, Math.floor(fx)), y0 = Math.min(G.h - 2, Math.floor(fy)), tx = fx - x0, ty = fy - y0, D = G.data, W = G.w;
      const g = (D[y0 * W + x0] * (1 - tx) + D[y0 * W + x0 + 1] * tx) * (1 - ty) + (D[(y0 + 1) * W + x0] * (1 - tx) + D[(y0 + 1) * W + x0 + 1] * tx) * ty;
      return p.relieve_img_invertir ? 1 - g : g;
    };
  }

  function field(input) {
    const p = norm(input), R = p.diametro / 2;
    const Rin = R * p.hueco / 100, Rm = (R + Rin) / 2, rt = (R - Rin) / 2;
    const kind = p.patron === 'nautilus' ? 'sierra' : p.perfil;
    // «Contorno de imagen» sin imagen cargada (o vacía) se comporta como redonda
    const contour = p.forma === 'contorno' ? contourSampler(p) : null, gray = contour ? graySampler(p) : null, forma = p.forma === 'contorno' && !contour ? 'redonda' : p.forma;
    const shape = function (x, y, ext) {
      const r = Math.hypot(x, y), th = Math.atan2(y, x);
      let base, phase = 0, rn = r / R, fade = 1, growth = 1;
      const bl = p.base_lisa, curva = p.altura - bl; // en cúpula y rosco la curva arranca encima de la base lisa
      if (forma === 'redonda') { if (!ext && r >= R) return 0; base = p.altura; }
      else if (forma === 'contorno') {
        if (!ext && contour(x, y) <= 0) return 0;
        // la imagen se graba desde arriba: lo claro queda a la altura total y lo oscuro baja «relieve de la imagen» mm
        base = gray ? Math.max(p.altura - p.relieve_img_alto * (1 - gray(x, y)), Math.max(bl, 0.8)) : p.altura;
      }
      else if (forma === 'cuadrada') { if (!ext && (Math.abs(x) >= R || Math.abs(y) >= R)) return 0; base = p.altura; rn = r / (R * 1.25); }
      else if (forma === 'cupula') { if (!ext && r >= R * 0.998) return 0; base = bl + curva * Math.sqrt(Math.max(0, 1 - rn * rn)); }
      else { const q = (r - Rm) / rt; if (!ext && Math.abs(q) >= 1) return 0; base = bl + curva * Math.sqrt(Math.max(0, 1 - q * q)); }
      if (p.patron === 'ninguno' || p.profundidad <= 0) return Math.max(base, 0.8);
      if (forma === 'rosco') {
        const q = clamp((r - Rm) / rt, -1, 1);
        phase = p.brazos * th + p.torsion * Math.asin(clamp(q, -1, 1));
      } else {
        const rl = Math.max(r, R * 0.02);
        phase = p.brazos * th - p.torsion * Math.log(rl / R);
        fade = smooth(0.0, 0.12, rn);
        growth = (1 - p.crecimiento) + p.crecimiento * clamp(rn, 0, 1);
      }
      const rel = perfil(kind, phase);
      const d = p.profundidad * fade * growth;
      return Math.max(base - d * (1 - rel), Math.min(base, Math.max(1.2, bl)));
    };
    const logo = logoSampler(p);
    const cake = function (x, y, ext) {
      const v = shape(x, y, ext);
      if (!logo || v <= 0) return v;
      const m = logo(x, y); if (m <= 0) return v;
      return p.logo_modo === 'relieve' ? v + p.logo_altura * m : Math.max(v - p.logo_altura * m, Math.min(v, Math.max(0.8, p.base_lisa)));
    };
    // distancia (mm) al borde de la tarta, positiva por dentro: sirve para suavizar la pared de la cavidad
    cake.edge = function (x, y) {
      const r = Math.hypot(x, y);
      if (forma === 'redonda') return R - r;
      if (forma === 'contorno') return contour(x, y);
      if (forma === 'cuadrada') return R - Math.max(Math.abs(x), Math.abs(y));
      if (forma === 'cupula') return R * 0.998 - r;
      return rt - Math.abs(r - Rm);
    };
    return cake;
  }

  // Sólido de la tarta: base plana en z = 0, relieve hacia +z, paredes casi verticales y malla estanca.
  function solid(input) {
    const p = norm(input), cake = field(p), R = p.diametro / 2, half = R + 4;
    const N = Math.max(8, Math.ceil((2 * half) / p.paso_efectivo) + 1), step = (2 * half) / (N - 1), ramp = step * 0.8, tanA = Math.tan(p.desmoldeo * Math.PI / 180);
    const z = new Float32Array(N * N); let vol = 0, maxZ = 0, bx0 = Infinity, bx1 = -Infinity, by0 = Infinity, by1 = -Infinity;
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
      const x = -half + i * step, y = -half + j * step;
      const e = cake.edge(x, y);
      // Ángulo de desmoldeo: la pared se estrecha hacia arriba (la base es la parte más ancha).
      // Con 0° la pared es vertical; con ángulo, la altura queda limitada por la distancia al borde / tan(ángulo).
      const v = tanA > 0.001 ? (e > 0 ? Math.min(cake(x, y, true), e / tanA) : 0)
        : (() => { const t = clamp(e / ramp + 0.5, 0, 1); return t > 0 ? cake(x, y, true) * t : 0; })();
      z[j * N + i] = v > 1e-4 ? v : 0; vol += z[j * N + i] * step * step; if (v > maxZ) maxZ = v;
      if (z[j * N + i] > 0) { if (x < bx0) bx0 = x; if (x > bx1) bx1 = x; if (y < by0) by0 = y; if (y > by1) by1 = y; }
    }
    const pos = [], map = new Int32Array(N * N * 2).fill(-1);
    const top = (k) => { if (map[k] < 0) { map[k] = pos.length / 3; pos.push(-half + (k % N) * step, -half + Math.floor(k / N) * step, z[k]); } return map[k]; };
    const bot = (k) => { if (z[k] === 0) return top(k); const m = N * N + k; if (map[m] < 0) { map[m] = pos.length / 3; pos.push(-half + (k % N) * step, -half + Math.floor(k / N) * step, 0); } return map[m]; };
    const idx = [];
    const tri = (a, b, c) => { if (z[a] === 0 && z[b] === 0 && z[c] === 0) return; idx.push(top(a), top(b), top(c)); idx.push(bot(a), bot(c), bot(b)); };
    for (let j = 0; j < N - 1; j++) for (let i = 0; i < N - 1; i++) {
      const a = j * N + i, b = a + 1, c = a + N + 1, d = a + N;
      tri(a, b, c); tri(a, c, d);
    }
    return { N, positions: Float32Array.from(pos), indices: Uint32Array.from(idx),
      stats: { volumen_ml: Math.round(vol / 10) / 100, ancho: Math.round(2 * R * 10) / 10,
      medidas: bx1 >= bx0 ? [Math.round((bx1 - bx0 + step) * 10) / 10, Math.round((by1 - by0 + step) * 10) / 10] : [0, 0], alto: Math.round(maxZ * 10) / 10, triangulos: idx.length / 3, paso: Math.round(step * 100) / 100, desmoldeo: p.desmoldeo, params: p } };
  }

  function build(input, which) {
    if (which === 'tarta') return solid(input);
    const p = norm(input), cake = field(p), R = p.diametro / 2;
    const half = R + p.margen, N = Math.max(8, Math.ceil((2 * half) / p.paso_efectivo) + 1), step = (2 * half) / (N - 1);
    const fill = p.base + p.altura, wallTop = fill + p.labio, molde = which !== 'tarta';
    const ramp = 2.5 * step, z = new Float32Array(N * N); let vol = 0, cells = 0, min = Infinity, max = -Infinity;
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
      const x = -half + i * step, y = -half + j * step, c = cake(x, y);
      const t = c > 0 ? smooth(0, ramp, cake.edge(x, y)) : 0;
      const v = molde ? (c > 0 ? wallTop - t * (wallTop - (fill - c)) : wallTop) : c;
      if (c > 0) cells++;
      vol += (molde ? Math.max(0, fill - v) : c) * step * step; // volumen real de la cavidad (con la pared ligeramente inclinada)
      z[j * N + i] = v; if (v < min) min = v; if (v > max) max = v;
    }
    const pos = new Float32Array(N * N * 2 * 3), nv = N * N;
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
      const k = j * N + i, x = -half + i * step, y = -half + j * step;
      pos.set([x, y, z[k]], k * 3); pos.set([x, y, 0], (nv + k) * 3);
    }
    const idx = [], T = (j, i) => j * N + i, Bt = (j, i) => nv + j * N + i;
    for (let j = 0; j < N - 1; j++) for (let i = 0; i < N - 1; i++) {
      const a = T(j, i), b = T(j, i + 1), c = T(j + 1, i + 1), d = T(j + 1, i);
      idx.push(a, b, c, a, c, d);
      const A = Bt(j, i), B = Bt(j, i + 1), C = Bt(j + 1, i + 1), D = Bt(j + 1, i);
      idx.push(A, C, B, A, D, C);
    }
    const ring = [];
    for (let i = 0; i < N - 1; i++) ring.push([0, i, 0, i + 1]);
    for (let j = 0; j < N - 1; j++) ring.push([j, N - 1, j + 1, N - 1]);
    for (let i = N - 1; i > 0; i--) ring.push([N - 1, i, N - 1, i - 1]);
    for (let j = N - 1; j > 0; j--) ring.push([j, 0, j - 1, 0]);
    ring.forEach(([j0, i0, j1, i1]) => { // recorrido antihorario: la normal exterior queda a la derecha
      const b0 = Bt(j0, i0), b1 = Bt(j1, i1), t0 = T(j0, i0), t1 = T(j1, i1);
      idx.push(b0, b1, t1, b0, t1, t0);
    });
    const stats = { volumen_ml: Math.round(vol / 10) / 100, celdas: cells, paso: Math.round(step * 100) / 100,
      ancho: Math.round(2 * half * 10) / 10, alto: Math.round(max * 10) / 10, triangulos: idx.length / 3,
      profundidad_cavidad: molde ? Math.round((wallTop - min) * 10) / 10 : null, params: p };
    return { N, positions: pos, indices: Uint32Array.from(idx), stats };
  }

  function stl(mesh, name) {
    const { positions: P, indices: I } = mesh, n = I.length / 3, buf = new ArrayBuffer(84 + n * 50), dv = new DataView(buf);
    const head = (name || 'tarta parametrica').slice(0, 79); for (let i = 0; i < head.length; i++) dv.setUint8(i, head.charCodeAt(i) & 127);
    dv.setUint32(80, n, true);
    for (let t = 0; t < n; t++) {
      const a = I[t * 3] * 3, b = I[t * 3 + 1] * 3, c = I[t * 3 + 2] * 3;
      const ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2], vx = P[c] - P[a], vy = P[c + 1] - P[a + 1], vz = P[c + 2] - P[a + 2];
      let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx; const l = Math.hypot(nx, ny, nz) || 1; nx /= l; ny /= l; nz /= l;
      const o = 84 + t * 50; [nx, ny, nz, P[a], P[a + 1], P[a + 2], P[b], P[b + 1], P[b + 2], P[c], P[c + 1], P[c + 2]].forEach((v, k) => dv.setFloat32(o + k * 4, v, true));
    }
    return new Uint8Array(buf);
  }

  const API = { solid, defaults: DEFAULTS, limits: LIMITS, formas: FORMAS, patrones: PATRONES, perfiles: PERFILES, norm, field, build, stl };
  if (typeof module !== 'undefined' && module.exports) module.exports = API; else root.Parametrico = API;
})(typeof window !== 'undefined' ? window : globalThis);
