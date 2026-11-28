// Disco de piedra con relieve: geometría pura (sin DOM), utilizable en el navegador y en node.
// Imagen → máscara del motivo → campo de alturas 0..1 → malla estanca del disco → STL binario.

export function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
export function smoothstep(a, b, x) { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); }

// ---------- utilidades de imagen ----------
export function aGris(rgba, w, h) {
  const g = new Float32Array(w * h);
  for (let i = 0; i < w * h; i++) g[i] = (0.299 * rgba[4 * i] + 0.587 * rgba[4 * i + 1] + 0.114 * rgba[4 * i + 2]) / 255;
  return g;
}

// desenfoque gaussiano aproximado (3 cajas) con radio sigma en píxeles
export function desenfoca(src, w, h, sigma) {
  if (sigma <= 0.3) return Float32Array.from(src);
  const n = 3, wIdeal = Math.sqrt((12 * sigma * sigma / n) + 1);
  let wl = Math.floor(wIdeal); if (wl % 2 === 0) wl--;
  const m = Math.round((12 * sigma * sigma - n * wl * wl - 4 * n * wl - 3 * n) / (-4 * wl - 4));
  let a = Float32Array.from(src), b = new Float32Array(w * h);
  for (let k = 0; k < n; k++) {
    const r = ((k < m ? wl : wl + 2) - 1) / 2;
    caja(a, b, w, h, r, true); caja(b, a, w, h, r, false);
  }
  return a;
}
function caja(s, d, w, h, r, horiz) {
  const L = horiz ? w : h, N = horiz ? h : w, paso = horiz ? 1 : w, salto = horiz ? w : 1, inv = 1 / (2 * r + 1);
  for (let j = 0; j < N; j++) {
    const o = j * salto; let acc = 0;
    for (let i = -r - 1; i < r; i++) acc += s[o + clamp(i, 0, L - 1) * paso];
    for (let i = 0; i < L; i++) {
      acc += s[o + Math.min(i + r, L - 1) * paso] - s[o + Math.max(i - r - 1, 0) * paso];
      d[o + i * paso] = acc * inv;
    }
  }
}

// transformada de distancia euclídea (Felzenszwalb) a los píxeles fuera de la máscara
export function distancia(mask, w, h) {
  const INF = 1e12, f = new Float64Array(Math.max(w, h)), d = new Float64Array(w * h);
  for (let i = 0; i < w * h; i++) d[i] = mask[i] > 0.5 ? INF : 0;
  const v = new Int32Array(Math.max(w, h)), z = new Float64Array(Math.max(w, h) + 1), out = new Float64Array(Math.max(w, h));
  const pasada = (n) => {
    let k = 0; v[0] = 0; z[0] = -INF; z[1] = INF;
    for (let q = 1; q < n; q++) {
      let s;
      while (true) { const p = v[k]; s = ((f[q] + q * q) - (f[p] + p * p)) / (2 * q - 2 * p); if (s <= z[k]) { k--; if (k < 0) { k = 0; break; } } else break; }
      k++; v[k] = q; z[k] = s; z[k + 1] = INF;
    }
    k = 0;
    for (let q = 0; q < n; q++) { while (z[k + 1] < q) k++; const p = v[k]; out[q] = (q - p) * (q - p) + f[p]; }
  };
  for (let x = 0; x < w; x++) { for (let y = 0; y < h; y++) f[y] = d[y * w + x]; pasada(h); for (let y = 0; y < h; y++) d[y * w + x] = out[y]; }
  for (let y = 0; y < h; y++) { for (let x = 0; x < w; x++) f[x] = d[y * w + x]; pasada(w); for (let x = 0; x < w; x++) d[y * w + x] = out[x]; }
  const r = new Float32Array(w * h); for (let i = 0; i < w * h; i++) r[i] = Math.sqrt(d[i]); return r;
}

// componentes conexas (4-vecindad) de una máscara binaria
function componentes(m, w, h) {
  const et = new Int32Array(w * h).fill(-1), tam = [], pila = new Int32Array(w * h);
  let n = 0;
  for (let i = 0; i < w * h; i++) {
    if (!m[i] || et[i] >= 0) continue;
    let sp = 0, c = 0; pila[sp++] = i; et[i] = n;
    while (sp) {
      const p = pila[--sp]; c++; const x = p % w, y = (p - x) / w;
      if (x > 0 && m[p - 1] && et[p - 1] < 0) { et[p - 1] = n; pila[sp++] = p - 1; }
      if (x < w - 1 && m[p + 1] && et[p + 1] < 0) { et[p + 1] = n; pila[sp++] = p + 1; }
      if (y > 0 && m[p - w] && et[p - w] < 0) { et[p - w] = n; pila[sp++] = p - w; }
      if (y < h - 1 && m[p + w] && et[p + w] < 0) { et[p + w] = n; pila[sp++] = p + w; }
    }
    tam.push(c); n++;
  }
  return { et, tam };
}

// ---------- máscara del motivo ----------
// modo 'auto': modelo del fondo a partir de los colores del borde de la foto.
// modo 'completa': toda la foto (óvalo inscrito) es relieve.
export function mascara(rgba, w, h, { modo = 'auto', umbral = 0.5, suavizado = 2, piezas = 1 } = {}) {
  const m = new Uint8Array(w * h);
  if (modo === 'sin') return new Float32Array(w * h).fill(1); // foto entera, sin recorte
  if (modo === 'completa') {
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const u = (x + 0.5) / w * 2 - 1, v = (y + 0.5) / h * 2 - 1; m[y * w + x] = u * u + v * v <= 0.94 ? 1 : 0;
    }
    return Float32Array.from(m);
  }
  // muestras del borde (franja de 3 px) en Lab aproximado
  const lab = new Float32Array(w * h * 3);
  for (let i = 0; i < w * h; i++) {
    const r = rgba[4 * i] / 255, g = rgba[4 * i + 1] / 255, b = rgba[4 * i + 2] / 255;
    const L = 0.299 * r + 0.587 * g + 0.114 * b;
    lab[3 * i] = L; lab[3 * i + 1] = (r - g) * 0.7; lab[3 * i + 2] = (0.5 * (r + g) - b) * 0.7;
  }
  const muestras = [];
  const franja = Math.max(2, Math.round(Math.min(w, h) * 0.01));
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    if (x < franja || y < franja || x >= w - franja || y >= h - franja) if (((x * 7 + y * 13) % 3) === 0) muestras.push(y * w + x);
  }
  // k-medias (k=4) de los colores del borde
  const K = 4, cen = [];
  for (let k = 0; k < K; k++) { const p = muestras[Math.floor((k + 0.5) / K * muestras.length)]; cen.push([lab[3 * p], lab[3 * p + 1], lab[3 * p + 2], 0]); }
  for (let it = 0; it < 8; it++) {
    const acc = cen.map(() => [0, 0, 0, 0]);
    for (const p of muestras) {
      let best = 0, bd = 1e9;
      for (let k = 0; k < K; k++) { const d = (lab[3 * p] - cen[k][0]) ** 2 + (lab[3 * p + 1] - cen[k][1]) ** 2 + (lab[3 * p + 2] - cen[k][2]) ** 2; if (d < bd) { bd = d; best = k; } }
      acc[best][0] += lab[3 * p]; acc[best][1] += lab[3 * p + 1]; acc[best][2] += lab[3 * p + 2]; acc[best][3]++;
    }
    for (let k = 0; k < K; k++) if (acc[k][3]) cen[k] = [acc[k][0] / acc[k][3], acc[k][1] / acc[k][3], acc[k][2] / acc[k][3], acc[k][3]];
  }
  const fondo = cen.filter(c => c[3] > muestras.length * 0.04);
  // dispersión del fondo para escalar el umbral
  let disp = 0, nd = 0;
  for (const p of muestras) { let bd = 1e9; for (const c of fondo) bd = Math.min(bd, (lab[3 * p] - c[0]) ** 2 + (lab[3 * p + 1] - c[1]) ** 2 + (lab[3 * p + 2] - c[2]) ** 2); disp += bd; nd++; }
  disp = Math.sqrt(disp / Math.max(1, nd));
  const dist = new Float32Array(w * h);
  for (let i = 0; i < w * h; i++) {
    let bd = 1e9; for (const c of fondo) bd = Math.min(bd, (lab[3 * i] - c[0]) ** 2 + (lab[3 * i + 1] - c[1]) ** 2 + (lab[3 * i + 2] - c[2]) ** 2);
    dist[i] = Math.sqrt(bd);
  }
  const dd = desenfoca(dist, w, h, 1.2);
  const corte = Math.max(0.02, disp * 1.5) + umbral * 0.35;
  for (let i = 0; i < w * h; i++) m[i] = dd[i] > corte ? 1 : 0;
  return limpiaMascara(m, w, h, suavizado, piezas);
}

export function limpiaMascara(m, w, h, suavizado = 2, piezas = 1) {
  // cierre + apertura morfológicos por desenfoque y umbral
  let f = Float32Array.from(m);
  if (suavizado > 0) {
    let b = desenfoca(f, w, h, suavizado); for (let i = 0; i < w * h; i++) f[i] = b[i] > 0.25 ? 1 : 0; // cierre
    b = desenfoca(f, w, h, suavizado); for (let i = 0; i < w * h; i++) f[i] = b[i] > 0.75 ? 1 : 0;     // apertura
    b = desenfoca(f, w, h, suavizado * 0.6); for (let i = 0; i < w * h; i++) f[i] = b[i] > 0.5 ? 1 : 0; // contorno suave
  }
  const u = new Uint8Array(w * h); for (let i = 0; i < w * h; i++) u[i] = f[i] > 0.5 ? 1 : 0;
  // conservar las piezas mayores (y las de al menos el 15 % de la mayor)
  const { et, tam } = componentes(u, w, h);
  const orden = tam.map((t, i) => [t, i]).sort((a, b) => b[0] - a[0]);
  const guarda = new Set(orden.filter((o, j) => j < piezas || o[0] > 0.03 * (orden[0] ? orden[0][0] : 0)).slice(0, Math.max(piezas, 12)).map(o => o[1]));
  for (let i = 0; i < w * h; i++) u[i] = u[i] && guarda.has(et[i]) ? 1 : 0;
  // rellenar agujeros: el fondo conectado al borde es fondo; lo demás, motivo
  const inv = new Uint8Array(w * h); for (let i = 0; i < w * h; i++) inv[i] = u[i] ? 0 : 1;
  const c2 = componentes(inv, w, h), borde = new Set();
  for (let x = 0; x < w; x++) { borde.add(c2.et[x]); borde.add(c2.et[(h - 1) * w + x]); }
  for (let y = 0; y < h; y++) { borde.add(c2.et[y * w]); borde.add(c2.et[y * w + w - 1]); }
  const out = new Float32Array(w * h);
  for (let i = 0; i < w * h; i++) out[i] = u[i] || !borde.has(c2.et[i]) ? 1 : 0;
  return out;
}

// ---------- campo de relieve 0..1 ----------
// volumen: abombado desde la silueta (como la sabina); detalle: luminosidad de la foto (paso alto + tono).
export function campoRelieve(rgba, w, h, mask, { volumen = 0.7, detalle = 0.35, invertir = false, finura = 0.5, suave = 1.0 } = {}) {
  const gris = aGris(rgba, w, h);
  // el borde de la foto cuenta como contorno (si el motivo la llena entera)
  const mb = Float32Array.from(mask);
  for (let x = 0; x < w; x++) { mb[x] = 0; mb[(h - 1) * w + x] = 0; }
  for (let y = 0; y < h; y++) { mb[y * w] = 0; mb[y * w + w - 1] = 0; }
  const d = distancia(mb, w, h);
  let dmax = 0; for (let i = 0; i < w * h; i++) if (d[i] > dmax) dmax = d[i];
  const escala = Math.max(1, Math.min(w, h) / 60);           // ~ radio para el abombado
  const sigmaAlto = 2 + (1 - finura) * 10;                    // paso alto de la foto
  const fondoG = desenfoca(gris, w, h, sigmaAlto * escala * 0.5);
  const tono = desenfoca(gris, w, h, 1.0);
  const H = new Float32Array(w * h);
  // estadísticas del motivo para normalizar el detalle
  let s = 0, s2 = 0, n = 0;
  for (let i = 0; i < w * h; i++) if (mask[i] > 0.5) { const v = tono[i] - fondoG[i]; s += v; s2 += v * v; n++; }
  const media = n ? s / n : 0, desv = n ? Math.sqrt(Math.max(1e-6, s2 / n - media * media)) : 1;
  let st = 0, st2 = 0; for (let i = 0; i < w * h; i++) if (mask[i] > 0.5) { st += tono[i]; st2 += tono[i] * tono[i]; }
  const mt = n ? st / n : 0.5, dt = n ? Math.sqrt(Math.max(1e-6, st2 / n - mt * mt)) : 1;
  const dRef = Math.max(2, dmax * 0.55);
  for (let i = 0; i < w * h; i++) {
    if (mask[i] < 0.5) { H[i] = 0; continue; }
    const domo = Math.sqrt(clamp(d[i] / dRef, 0, 1));
    let alto = (tono[i] - fondoG[i] - media) / desv;           // detalle local
    let t = (tono[i] - mt) / dt;                               // tono general
    if (invertir) { alto = -alto; t = -t; }
    const det = clamp(0.5 + 0.18 * alto + 0.12 * t, 0, 1);
    H[i] = volumen * (0.25 + 0.75 * domo) + detalle * det * (0.35 + 0.65 * domo);
  }
  let Hs = desenfoca(H, w, h, suave * escala * 0.6);
  // borde del motivo: el relieve muere a 0 junto al contorno
  const bordePx = Math.max(1.5, escala * 1.2);
  let mx = 0;
  for (let i = 0; i < w * h; i++) { const v = mask[i] > 0.5 ? Hs[i] * smoothstep(0, bordePx, d[i]) : 0; Hs[i] = v; if (v > mx) mx = v; }
  if (mx > 0) for (let i = 0; i < w * h; i++) Hs[i] /= mx;
  return Hs;
}

// ---------- ruido de piedra ----------
function hash(ix, iy, s) { let h = (ix * 374761393 + iy * 668265263 + s * 2147483647) | 0; h = (h ^ (h >>> 13)) * 1274126177 | 0; return ((h ^ (h >>> 16)) >>> 0) / 4294967295 * 2 - 1; }
function ruidoValor(x, y, s) {
  const ix = Math.floor(x), iy = Math.floor(y), fx = x - ix, fy = y - iy;
  const ux = fx * fx * (3 - 2 * fx), uy = fy * fy * (3 - 2 * fy);
  const a = hash(ix, iy, s), b = hash(ix + 1, iy, s), c = hash(ix, iy + 1, s), d = hash(ix + 1, iy + 1, s);
  return (a + (b - a) * ux + (c - a) * uy + (a - b - c + d) * ux * uy) * 2.6; // ≈ desviación 1
}
// misma receta que los discos del jameíto y la sabina (mm)
export function roca(x, y, semilla = 7) {
  const n = (esc, k) => ruidoValor(x / esc, y / esc, semilla * 31 + k);
  let r = 0.22 * n(4.0, 1) + 0.12 * n(1.6, 2) + 0.06 * n(0.6, 3);
  const poro = n(0.35, 4); if (poro > 1.5) r -= 0.18 * smoothstep(1.5, 2.1, poro);
  return r;
}

// ---------- malla del bombón ----------
// Forma: 'disco' (óvalo), 'foto' (rectángulo de la foto con esquinas redondeadas) o 'silueta' (contorno del motivo + margen).
// p: { forma, diametro (lado mayor), ovalo, esquina, margen, base, relieve, proporcion, dy, textura, radioBorde, paso, semilla }
// Malla: rejilla con recorte por cuadrados (marching squares) → superficie superior, pared vertical y fondo plano, estanca.
export function construyeDisco(campo, cw, ch, mask, p) {
  const forma = p.forma || 'disco', paso = p.paso || 0.25, D = p.diametro;
  let x0 = cw, y0 = ch, x1 = 0, y1 = 0;
  for (let y = 0; y < ch; y++) for (let x = 0; x < cw; x++) if (mask[y * cw + x] > 0.5) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
  if (x1 < x0) { x0 = 0; y0 = 0; x1 = cw - 1; y1 = ch - 1; }
  const bw = x1 - x0 + 1, bh = y1 - y0 + 1;
  // con el contorno de la foto, la foto entera se centra (el motivo queda donde está en la foto)
  const cx = forma === 'foto' ? (cw - 1) / 2 : (x0 + x1) / 2, cy = forma === 'foto' ? (ch - 1) / 2 : (y0 + y1) / 2;
  const prop = clamp(p.proporcion ?? 0.8, 0.05, 1);
  let mmPorPx, contorno, HX, HY;
  if (forma === 'foto') {
    // el contorno es el rectángulo de la foto (o del recorte); el lado mayor mide D
    const k = D / Math.max(cw, ch); HX = cw * k / 2; HY = ch * k / 2;
    const r = clamp(p.esquina ?? 2, 0, Math.min(HX, HY) - 0.01);
    mmPorPx = prop * k;
    contorno = (x, y) => { const qx = Math.abs(x) - (HX - r), qy = Math.abs(y) - (HY - r); return -(Math.hypot(Math.max(qx, 0), Math.max(qy, 0)) + Math.min(Math.max(qx, qy), 0) - r); };
  } else if (forma === 'silueta') {
    const mg = Math.max(0, p.margen ?? 1.5);
    mmPorPx = Math.max(0.01, D - 2 * mg) / Math.max(bw, bh);
    HX = bw * mmPorPx / 2 + mg; HY = bh * mmPorPx / 2 + mg;
    // distancia con signo al contorno del motivo (px → mm), en una imagen ampliada con el margen
    const pad = Math.ceil(mg / mmPorPx) + 4, W = cw + 2 * pad, H = ch + 2 * pad;
    const mPad = new Float32Array(W * H), nPad = new Float32Array(W * H);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const sx = x - pad, sy = y - pad, dentro = sx >= 0 && sy >= 0 && sx < cw && sy < ch && mask[sy * cw + sx] > 0.5;
      mPad[y * W + x] = dentro ? 0 : 1; nPad[y * W + x] = dentro ? 1 : 0;
    }
    const dFuera = distancia(mPad, W, H), dDentro = distancia(nPad, W, H);
    const sd = new Float32Array(W * H);
    for (let i = 0; i < W * H; i++) sd[i] = (dDentro[i] > 0 ? dDentro[i] - 0.5 : -(dFuera[i] - 0.5)) * mmPorPx + mg;
    const sds = desenfoca(sd, W, H, Math.max(0.8, 0.35 / mmPorPx));
    contorno = (x, y) => {
      const u = cx + pad + x / mmPorPx, v = cy + pad - (y - (p.dy || 0)) / mmPorPx;
      if (u < 0 || v < 0 || u > W - 1 || v > H - 1) return -1;
      const i = Math.floor(u), j = Math.floor(v), fu = u - i, fv = v - j, i1 = Math.min(i + 1, W - 1), j1 = Math.min(j + 1, H - 1);
      return (sds[j * W + i] * (1 - fu) + sds[j * W + i1] * fu) * (1 - fv) + (sds[j1 * W + i] * (1 - fu) + sds[j1 * W + i1] * fu) * fv;
    };
  } else {
    HX = D / 2; HY = HX * (p.ovalo || 1);
    mmPorPx = Math.min((2 * HX * prop) / bw, (2 * HY * prop) / bh);
    contorno = (x, y) => { // distancia aproximada al borde de la elipse (positiva dentro)
      const f = Math.hypot(x / HX, y / HY); if (f < 1e-9) return Math.min(HX, HY);
      const g = Math.hypot(x / (HX * HX), y / (HY * HY)) / f; return (1 - f) / g;
    };
  }
  const Rb = clamp(p.radioBorde ?? 0.8, 0, p.base * 0.6);
  const mezcla = desenfoca(mask, cw, ch, Math.max(1, 0.8 / mmPorPx));
  const muestra = (xm, ym) => {
    const u = cx + xm / mmPorPx, v = cy - (ym - (p.dy || 0)) / mmPorPx;
    if (u < 0 || v < 0 || u > cw - 1 || v > ch - 1) return [0, 0];
    const i = Math.floor(u), j = Math.floor(v), fu = u - i, fv = v - j, i1 = Math.min(i + 1, cw - 1), j1 = Math.min(j + 1, ch - 1);
    const bil = (a) => (a[j * cw + i] * (1 - fu) + a[j * cw + i1] * fu) * (1 - fv) + (a[j1 * cw + i] * (1 - fu) + a[j1 * cw + i1] * fu) * fv;
    return [bil(campo), bil(mezcla)];
  };
  const tex = p.textura ?? 1;
  const arriba = (x, y, e) => {
    const [hRel, mz] = muestra(x, y);
    const piedra = tex * roca(x, y, p.semilla || 7) * (1 - 0.85 * clamp(mz * 1.4, 0, 1));
    return p.base + piedra * smoothstep(0, Rb + 0.6, e) + p.relieve * hRel * smoothstep(Rb + 0.2, Rb + 1.2, e);
  };
  const altura = (x, y, e) => {
    if (e >= Rb) return arriba(x, y, e);
    const s = (Rb - e) / Rb; return arriba(x, y, Rb) - Rb + Rb * Math.sqrt(Math.max(0, 1 - s * s));
  };
  // rejilla
  const mx = HX + 2 * paso, my = HY + 2 * paso + Math.abs(forma === 'silueta' ? (p.dy || 0) : 0);
  const nx = Math.ceil(2 * mx / paso) + 1, ny = Math.ceil(2 * my / paso) + 1, ox = -(nx - 1) * paso / 2, oy = -(ny - 1) * paso / 2;
  const E = new Float32Array(nx * ny);
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
    let e = contorno(ox + i * paso, oy + j * paso); if (Math.abs(e) < 1e-5) e = e < 0 ? -1e-5 : 1e-5; E[j * nx + i] = e;
  }
  const xs = [], ys = [], es = [];
  const nodo = new Int32Array(nx * ny).fill(-1), hE = new Int32Array(nx * ny).fill(-1), vE = new Int32Array(nx * ny).fill(-1);
  const nuevo = (x, y, e) => { xs.push(x); ys.push(y); es.push(e); return xs.length - 1; };
  const vNodo = (i, j) => { const k = j * nx + i; if (nodo[k] < 0) nodo[k] = nuevo(ox + i * paso, oy + j * paso, E[k]); return nodo[k]; };
  const corte = (i, j, i2, j2) => { const a = E[j * nx + i], b = E[j2 * nx + i2], t = a / (a - b); return [ox + (i + (i2 - i) * t) * paso, oy + (j + (j2 - j) * t) * paso]; };
  const vH = (i, j) => { const k = j * nx + i; if (hE[k] < 0) { const [x, y] = corte(i, j, i + 1, j); hE[k] = nuevo(x, y, 0); } return hE[k]; };
  const vV = (i, j) => { const k = j * nx + i; if (vE[k] < 0) { const [x, y] = corte(i, j, i, j + 1); vE[k] = nuevo(x, y, 0); } return vE[k]; };
  const sup = [], pared = [];
  for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
    const c = [[i, j], [i + 1, j], [i + 1, j + 1], [i, j + 1]], d = c.map(([a, b]) => E[b * nx + a] > 0);
    if (!d[0] && !d[1] && !d[2] && !d[3]) continue;
    const poli = [], esCorte = [];
    for (let k = 0; k < 4; k++) {
      if (d[k]) { poli.push(vNodo(c[k][0], c[k][1])); esCorte.push(false); }
      const k2 = (k + 1) % 4;
      if (d[k] !== d[k2]) {
        poli.push(k === 0 ? vH(i, j) : k === 1 ? vV(i + 1, j) : k === 2 ? vH(i, j + 1) : vV(i, j)); esCorte.push(true);
      }
    }
    for (let k = 1; k < poli.length - 1; k++) sup.push(poli[0], poli[k], poli[k + 1]);
    for (let k = 0; k < poli.length; k++) { const k2 = (k + 1) % poli.length; if (esCorte[k] && esCorte[k2]) pared.push(poli[k], poli[k2]); }
  }
  // en un cuadrado, dos cortes seguidos siempre son un tramo del contorno (cada lado se corta como mucho una vez)
  const nv = xs.length, V = new Float32Array(nv * 2 * 3);
  for (let v = 0; v < nv; v++) {
    V[3 * v] = xs[v]; V[3 * v + 1] = ys[v]; V[3 * v + 2] = altura(xs[v], ys[v], es[v]);
    V[3 * (v + nv)] = xs[v]; V[3 * (v + nv) + 1] = ys[v]; V[3 * (v + nv) + 2] = 0;
  }
  const T = new Uint32Array(sup.length * 2 + pared.length * 3); let t = 0;
  for (let k = 0; k < sup.length; k += 3) { T[t++] = sup[k]; T[t++] = sup[k + 1]; T[t++] = sup[k + 2]; }
  for (let k = 0; k < sup.length; k += 3) { T[t++] = sup[k] + nv; T[t++] = sup[k + 2] + nv; T[t++] = sup[k + 1] + nv; }
  for (let k = 0; k < pared.length; k += 2) {
    const a = pared[k], b = pared[k + 1];
    T[t++] = a; T[t++] = a + nv; T[t++] = b + nv; T[t++] = a; T[t++] = b + nv; T[t++] = b;
  }
  let ax0 = 1e9, ax1 = -1e9, ay0 = 1e9, ay1 = -1e9;
  for (let v = 0; v < nv; v++) if (es[v] >= 0) { ax0 = Math.min(ax0, xs[v]); ax1 = Math.max(ax1, xs[v]); ay0 = Math.min(ay0, ys[v]); ay1 = Math.max(ay1, ys[v]); }
  return { V, T, info: { forma, ancho_total: ax1 - ax0, alto_total: ay1 - ay0, mmPorPx, ancho: bw * mmPorPx, alto: bh * mmPorPx, margenMotivo: forma === 'silueta' ? (p.margen ?? 1.5) : Math.min((ax1 - ax0) - bw * mmPorPx, (ay1 - ay0) - bh * mmPorPx) / 2 } };
}

export function medidas(m) {
  const { V, T } = m; let vol = 0, zmax = -1e9, zmin = 1e9;
  for (let i = 0; i < V.length; i += 3) { if (V[i + 2] > zmax) zmax = V[i + 2]; if (V[i + 2] < zmin) zmin = V[i + 2]; }
  for (let i = 0; i < T.length; i += 3) {
    const a = 3 * T[i], b = 3 * T[i + 1], c = 3 * T[i + 2];
    vol += (V[a] * (V[b + 1] * V[c + 2] - V[b + 2] * V[c + 1]) - V[a + 1] * (V[b] * V[c + 2] - V[b + 2] * V[c]) + V[a + 2] * (V[b] * V[c + 1] - V[b + 1] * V[c])) / 6;
  }
  return { volumen_mm3: vol, altura_mm: zmax - zmin, triangulos: T.length / 3 };
}

export function aSTL(m, nombre = 'disco_relieve') {
  const { V, T } = m, n = T.length / 3, buf = new ArrayBuffer(84 + 50 * n), dv = new DataView(buf);
  const cab = ('Pasteleria 2.0 · ' + nombre).slice(0, 79);
  for (let i = 0; i < cab.length; i++) dv.setUint8(i, cab.charCodeAt(i) & 127);
  dv.setUint32(80, n, true);
  let o = 84;
  for (let t = 0; t < n; t++) {
    const a = 3 * T[3 * t], b = 3 * T[3 * t + 1], c = 3 * T[3 * t + 2];
    const ux = V[b] - V[a], uy = V[b + 1] - V[a + 1], uz = V[b + 2] - V[a + 2], wx = V[c] - V[a], wy = V[c + 1] - V[a + 1], wz = V[c + 2] - V[a + 2];
    let nx = uy * wz - uz * wy, ny = uz * wx - ux * wz, nz = ux * wy - uy * wx; const l = Math.hypot(nx, ny, nz) || 1;
    dv.setFloat32(o, nx / l, true); dv.setFloat32(o + 4, ny / l, true); dv.setFloat32(o + 8, nz / l, true); o += 12;
    for (const k of [a, b, c]) { dv.setFloat32(o, V[k], true); dv.setFloat32(o + 4, V[k + 1], true); dv.setFloat32(o + 8, V[k + 2], true); o += 12; }
    o += 2;
  }
  return buf;
}

// comprobación de estanqueidad: cada arista aparece exactamente dos veces con sentidos opuestos
export function esEstanca(m) {
  const { T } = m, mapa = new Map();
  for (let i = 0; i < T.length; i += 3) for (let k = 0; k < 3; k++) {
    const a = T[i + k], b = T[i + (k + 1) % 3], key = a < b ? a * 4294967296 + b : b * 4294967296 + a, s = a < b ? 1 : -1;
    mapa.set(key, (mapa.get(key) || 0) + s * 1000 + 1);
  }
  for (const v of mapa.values()) if (v !== 2) return false;
  return true;
}
