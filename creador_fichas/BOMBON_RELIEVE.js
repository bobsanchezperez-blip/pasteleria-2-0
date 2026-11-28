/* Moldes · «Diseña tu bombón» (traído de la web de Bobmoulds, /bombon-personalizado).
   Todo se calcula en el navegador: imagen → escala de grises → relieve sobre la cara del bombón → cuerpo con desmoldeo
   → vista 3D → STL (malla cerrada, sin contrasalidas). Los diseños se guardan en fichas/bombones/ con su imagen
   y sus ajustes, para reabrirlos y seguir editándolos. */
import * as THREE from "/vr/three.module.js";

const RES = 0.1;                                    // mm por píxel
const SHAPES = {
  rect: { w: 34, h: 22, label: "Rectangular 34 × 22 mm" },
  redondo: { w: 30, h: 30, label: "Redondo Ø 30 mm" },
  ovalado: { w: 34, h: 26, label: "Ovalado 34 × 26 mm" },
  barrita: { w: 50, h: 16, label: "Barrita 50 × 16 mm" },
  contorno: { w: 0, h: 0, label: "Contorno de la imagen" },
  imagen: { w: 0, h: 0, label: "Imagen completa" },
};
const CONTOUR_MARGIN = 1.2;
const STEP_MM = 0.9;                                // huella de cada piso en las paredes escalonadas
const BODY_MM = 6.0, DRAFT = Math.tan(8 * Math.PI / 180), MARGIN_MM = 1.6;

// ---------------------------------------------------------------- geometría base
export const shapeDims = (shape, scale = 1) => ({ w: +(SHAPES[shape].w * scale).toFixed(1), h: +(SHAPES[shape].h * scale).toFixed(1) });
/* Rectángulo redondeado de medidas libres (mm): la forma «imagen completa» toma la proporción de la imagen. */
function rectFP(wmm, hmm, rmm) {
  const W = Math.round(wmm / RES) + 6, H = Math.round(hmm / RES) + 6, m = new Uint8Array(W * H);
  const cx = W / 2, cy = H / 2, a = wmm / RES / 2, b = hmm / RES / 2, r = rmm / RES;
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const dx = Math.abs(x + 0.5 - cx), dy = Math.abs(y + 0.5 - cy), qx = Math.max(dx - (a - r), 0), qy = Math.max(dy - (b - r), 0);
    m[y * W + x] = dx <= a && dy <= b && qx * qx + qy * qy <= r * r ? 1 : 0;
  }
  return { W, H, m };
}
function footprint(shape, scale = 1) {
  const s = shapeDims(shape, scale), W = Math.round(s.w / RES) + 6, H = Math.round(s.h / RES) + 6, m = new Uint8Array(W * H);
  const cx = W / 2, cy = H / 2, a = s.w / RES / 2, b = s.h / RES / 2, r = 4.5 * scale / RES;
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const dx = Math.abs(x + 0.5 - cx), dy = Math.abs(y + 0.5 - cy);
    let ins;
    if (shape === "rect") { const qx = Math.max(dx - (a - r), 0), qy = Math.max(dy - (b - r), 0); ins = dx <= a && dy <= b && qx * qx + qy * qy <= r * r; }
    else if (shape === "barrita") { const qx = Math.max(dx - (a - b), 0); ins = qx * qx + dy * dy <= b * b; }   // cápsula: extremos semicirculares, como un palito de turrón
    else ins = (dx / a) ** 2 + (dy / b) ** 2 <= 1;
    m[y * W + x] = ins ? 1 : 0;
  }
  return { W, H, m };
}
function distance(fp, edgeFar = false) {             // distancia al borde (chaflán 3-4, en mm)
  const { W, H, m } = fp, d = new Float32Array(W * H), INF = 1e9;
  for (let i = 0; i < W * H; i++) d[i] = m[i] ? INF : 0;
  const at = (x, y) => (x < 0 || y < 0 || x >= W || y >= H) ? (edgeFar ? INF : 0) : d[y * W + x];
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const i = y * W + x; if (!d[i]) continue;
    d[i] = Math.min(d[i], at(x - 1, y) + 3, at(x, y - 1) + 3, at(x - 1, y - 1) + 4, at(x + 1, y - 1) + 4); }
  for (let y = H - 1; y >= 0; y--) for (let x = W - 1; x >= 0; x--) { const i = y * W + x; if (!d[i]) continue;
    d[i] = Math.min(d[i], at(x + 1, y) + 3, at(x, y + 1) + 3, at(x + 1, y + 1) + 4, at(x - 1, y + 1) + 4); }
  for (let i = 0; i < W * H; i++) d[i] = d[i] / 3 * RES;
  return d;
}
function blur(src, W, H, sigma) {                     // gaussiano separable
  if (sigma <= 0.05) return src.slice();
  const r = Math.ceil(sigma * 3), k = [], out = new Float32Array(W * H), tmp = new Float32Array(W * H);
  let s = 0; for (let i = -r; i <= r; i++) { const v = Math.exp(-(i * i) / (2 * sigma * sigma)); k.push(v); s += v; }
  for (let i = 0; i < k.length; i++) k[i] /= s;
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { let a = 0;
    for (let i = -r; i <= r; i++) a += src[y * W + Math.min(W - 1, Math.max(0, x + i))] * k[i + r]; tmp[y * W + x] = a; }
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { let a = 0;
    for (let i = -r; i <= r; i++) a += tmp[Math.min(H - 1, Math.max(0, y + i)) * W + x] * k[i + r]; out[y * W + x] = a; }
  return out;
}

// ---------------------------------------------------------------- ruido (formas complejas y generativas)
/* Ruido de valor con semilla, fBm y deformación de dominio: da las curvas de nivel «topográficas»
   y los bordes de roca. Con la misma semilla sale siempre la misma forma (se guarda con el diseño). */
function hash2(x, y, s) { let h = (x * 374761393 + y * 668265263 + s * 2147483647) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; }
function vnoise(x, y, s) {
  const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi, u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf);
  const a = hash2(xi, yi, s), b = hash2(xi + 1, yi, s), c = hash2(xi, yi + 1, s), d = hash2(xi + 1, yi + 1, s);
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}
function fbm(x, y, s, oct = 5) { let f = 0, amp = 0.5, n = 0; for (let k = 0; k < oct; k++) { f += amp * vnoise(x, y, s + k * 17); n += amp; x *= 2.03; y *= 2.03; amp *= 0.5; } return f / n; }
function warped(x, y, s) { const qx = fbm(x, y, s, 4), qy = fbm(x + 5.2, y + 1.3, s, 4); return fbm(x + 3.5 * qx, y + 3.5 * qy, s + 99, 4); }
function largest(m, W, H) {                         // se queda la mayor zona conectada
  const lab = new Int32Array(W * H); let bestL = 0, bestN = 0, L = 0;
  for (let i0 = 0; i0 < W * H; i0++) { if (!m[i0] || lab[i0]) continue; L++; let n = 0; const st = [i0]; lab[i0] = L;
    while (st.length) { const i = st.pop(); n++; const x = i % W;
      for (const j of [x > 0 ? i - 1 : -1, x < W - 1 ? i + 1 : -1, i - W, i + W]) if (j >= 0 && j < W * H && m[j] && !lab[j]) { lab[j] = L; st.push(j); } }
    if (n > bestN) { bestN = n; bestL = L; } }
  for (let i = 0; i < W * H; i++) m[i] = lab[i] === bestL ? 1 : 0;
}
const smoothstep = t => t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t);
/* Terrazas: cuantiza t∈[0,1] en n niveles con un escalón suave (ancho w de cada nivel), como curvas de nivel. */
const terrace = (t, n, w = 0.3) => { if (n < 1) return t; const k = t * n, f = Math.floor(k); return Math.min(1, (f + smoothstep((k - f - (1 - w)) / w)) / n); };

// ---------------------------------------------------------------- imagen → alturas
/* Forma «contorno»: la silueta de la figura (fondo detectado por el color del borde o por la transparencia),
   sin huecos interiores, con un margen de chocolate alrededor y cantos suavizados para que no queden zonas finas. */
export function contourFootprint(img, sizeMM) {
  const inner = Math.max(8, sizeMM - 2 * CONTOUR_MARGIN) / RES, sc = inner / Math.max(img.width, img.height);
  const iw = Math.max(1, Math.round(img.width * sc)), ih = Math.max(1, Math.round(img.height * sc)), pad = Math.ceil((CONTOUR_MARGIN + 0.8) / RES);
  const W = iw + 2 * pad, H = ih + 2 * pad;
  // fondo: los colores que aparecen en el borde de la imagen (vale para fondos lisos, degradados suaves y
  // el «cuadriculado» gris y blanco de las imágenes que imitan transparencia)
  const t = document.createElement("canvas"); t.width = iw; t.height = ih; const tx = t.getContext("2d");
  tx.drawImage(img, 0, 0, iw, ih); const src = tx.getImageData(0, 0, iw, ih).data;
  const bins = new Map(); let k = 0;
  const ring = (x, y) => (y >= 2 && y < 6) || (y >= ih - 6 && y < ih - 2) || (x >= 2 && x < 6) || (x >= iw - 6 && x < iw - 2);
  for (let y = 2; y < ih - 2; y++) for (let x = 2; x < iw - 2; x++) if (ring(x, y)) {
    const o = 4 * (y * iw + x); if (src[o + 3] < 128) continue; k++;
    const key = (src[o] >> 4) * 256 + (src[o + 1] >> 4) * 16 + (src[o + 2] >> 4), e = bins.get(key) || [0, 0, 0, 0];
    e[0] += src[o]; e[1] += src[o + 1]; e[2] += src[o + 2]; e[3]++; bins.set(key, e);
  }
  const pal = [...bins.values()].filter(e => e[3] >= Math.max(3, k * 0.03)).sort((a, b) => b[3] - a[3]).slice(0, 8).map(e => [e[0] / e[3], e[1] / e[3], e[2] / e[3]]);
  if (!pal.length) pal.push([255, 255, 255]);
  const bg = pal[0];
  const isBg = o => src[o + 3] < 128 || pal.some(c => Math.hypot(src[o] - c[0], src[o + 1] - c[1], src[o + 2] - c[2]) < 48);
  const obj = new Uint8Array(W * H);
  for (let y = 3; y < ih - 3; y++) for (let x = 3; x < iw - 3; x++) {   // el filo de la imagen (antialias) nunca es figura
    const o = 4 * (y * iw + x); obj[(y + pad) * W + x + pad] = isBg(o) ? 0 : 1;
  }
  // rellenar huecos interiores: lo que no se alcanza desde el borde es figura
  const out = new Uint8Array(W * H), stack = [];
  for (let x = 0; x < W; x++) stack.push(x, (H - 1) * W + x);
  for (let y = 0; y < H; y++) stack.push(y * W, y * W + W - 1);
  while (stack.length) { const i = stack.pop(); if (out[i] || obj[i]) continue; out[i] = 1;
    const x = i % W, y = (i - x) / W; if (x > 0) stack.push(i - 1); if (x < W - 1) stack.push(i + 1); if (y > 0) stack.push(i - W); if (y < H - 1) stack.push(i + W); }
  let area = 0; for (let i = 0; i < W * H; i++) if (!out[i]) area++;
  const fill = area / (iw * ih);
  const m = new Uint8Array(W * H);
  if (fill < 0.03 || fill > 0.97) {                  // sin figura clara: rectángulo redondeado de la imagen entera
    for (let y = pad; y < H - pad; y++) for (let x = pad; x < W - pad; x++) m[y * W + x] = 1;
  } else {
    const dOut = distance({ W, H, m: out }, true);  // distancia de cada punto exterior a la figura (el filo del lienzo no cuenta)
    for (let i = 0; i < W * H; i++) m[i] = !out[i] || dOut[i] <= CONTOUR_MARGIN ? 1 : 0;
  }
  const soft = blur(Float32Array.from(m), W, H, 0.4 / RES);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const i = y * W + x;
    m[i] = x > 0 && y > 0 && x < W - 1 && y < H - 1 && soft[i] > 0.5 ? 1 : 0; }
  // una sola pieza: se queda la mayor zona conectada (las motas sueltas se descartan)
  const lab = new Int32Array(W * H); let bestL = 0, bestN = 0, L = 0;
  for (let i0 = 0; i0 < W * H; i0++) { if (!m[i0] || lab[i0]) continue; L++; let n = 0; const st = [i0]; lab[i0] = L;
    while (st.length) { const i = st.pop(); n++; const x = i % W;
      for (const j of [x > 0 ? i - 1 : -1, x < W - 1 ? i + 1 : -1, i - W, i + W]) if (j >= 0 && j < W * H && m[j] && !lab[j]) { lab[j] = L; st.push(j); } }
    if (n > bestN) { bestN = n; bestL = L; } }
  for (let i = 0; i < W * H; i++) m[i] = lab[i] === bestL ? 1 : 0;
  return { W, H, m, place: { x: pad, y: pad, w: iw, h: ih }, bg, plain: fill < 0.03 || fill > 0.97 };
}
function bbox(m, W, H) {
  let x0 = W, y0 = H, x1 = -1, y1 = -1;
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (m[y * W + x]) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
  return x1 < 0 ? { w: 0, h: 0 } : { w: (x1 - x0 + 1) * RES, h: (y1 - y0 + 1) * RES };
}
/* Imagen girada (0, 90, 180 o 270°) y, si se pide, en espejo: así se coloca el motivo sin editarlo fuera. */
function orient(img, rot = 0, mirror = false) {
  rot = ((rot % 4) + 4) % 4; if (!rot && !mirror) return img;
  const c = document.createElement("canvas"), sw = rot % 2 ? img.height : img.width, sh = rot % 2 ? img.width : img.height;
  c.width = sw; c.height = sh; const x = c.getContext("2d");
  x.translate(sw / 2, sh / 2); x.rotate(rot * Math.PI / 2); if (mirror) x.scale(-1, 1);
  x.drawImage(img, -img.width / 2, -img.height / 2); return c;
}
/* Opciones de geometría (todas con valores por defecto, así el panel de administración y los envíos antiguos siguen igual):
   scale  escala de las formas fijas · body  altura del cuerpo (mm) · draft  ángulo de desmoldeo (°)
   dome   abombado de la cara superior (mm) · mode  "alto" (relieve) o "grabado" (hundido)
   rot/mirror  orientación de la imagen · offx/offy  desplazamiento del motivo en % de la cara */
export function buildHeights(img0, o) {
  const gen = o.src && o.src !== "imagen", img = gen ? null : orient(img0, o.rot, o.mirror), seed = (o.seed | 0) || 1;
  const DR = Math.tan(Math.min(20, Math.max(3, o.draft || 8)) * Math.PI / 180), BODY = Math.min(16, Math.max(3, o.body || BODY_MM));
  let fp;
  let full = null;                                  // «imagen completa»: zona de la cara donde cabe la imagen entera
  if (gen && o.shape === "contorno") fp = footprint("redondo", (o.size || 34) / 30);   // sin imagen no hay contorno: redondo del tamaño elegido
  else if (o.shape === "imagen") {
    const L = o.size || 34, inset = Math.max(MARGIN_MM, BODY * DR) + 0.6 + Math.min(4, Math.max(0, o.rock || 0));
    const ar = gen ? 1 : img.width / img.height, innerL = Math.max(4, L - 2 * inset);
    let iw = ar >= 1 ? innerL : innerL * ar, ih = ar >= 1 ? innerL / ar : innerL;
    const w = Math.max(10, iw + 2 * inset), h = Math.max(10, ih + 2 * inset);   // un lado nunca baja de 10 mm
    fp = rectFP(w, h, Math.min(3, Math.min(w, h) * 0.15));
    full = { x: 3 + (w - iw) / 2 / RES, y: 3 + (h - ih) / 2 / RES, w: iw / RES, h: ih / RES };
  }
  else if (o.shape === "contorno") {                   // 2 pasadas: la FIGURA (no la imagen) mide el tamaño elegido
    const want = o.size || 34; fp = contourFootprint(img, want);
    const bb = bbox(fp.m, fp.W, fp.H), got = Math.max(bb.w, bb.h);
    if (got > 0 && !fp.plain) fp = contourFootprint(img, Math.min(want * 4, want * want / got));
  } else fp = footprint(o.shape, o.scale || 1);
  // borde de roca: la silueta se «muerde» con ruido (cantos irregulares, como piedra partida)
  const rock = Math.min(4, Math.max(0, o.rock || 0));
  if (rock > 0) {
    const d0 = distance(fp), f = 1 / (2.2 / RES);
    for (let y = 0; y < fp.H; y++) for (let x = 0; x < fp.W; x++) { const i = y * fp.W + x;
      if (fp.m[i] && d0[i] < rock * fbm(x * f, y * f, seed + 7, 4) * 1.6) fp.m[i] = 0; }
    // cantos limpios: suavizar, una sola pieza y sin agujeros (la malla del STL debe quedar cerrada)
    const soft = blur(Float32Array.from(fp.m), fp.W, fp.H, 0.3 / RES);
    for (let i = 0; i < fp.W * fp.H; i++) fp.m[i] = soft[i] > 0.5 ? 1 : 0;
    largest(fp.m, fp.W, fp.H);
    const out = new Uint8Array(fp.W * fp.H), st = [];
    for (let x = 0; x < fp.W; x++) st.push(x, (fp.H - 1) * fp.W + x);
    for (let y = 0; y < fp.H; y++) st.push(y * fp.W, y * fp.W + fp.W - 1);
    while (st.length) { const i = st.pop(); if (out[i] || fp.m[i]) continue; out[i] = 1; const x = i % fp.W;
      if (x > 0) st.push(i - 1); if (x < fp.W - 1) st.push(i + 1); if (i >= fp.W) st.push(i - fp.W); if (i < fp.W * (fp.H - 1)) st.push(i + fp.W); }
    for (let i = 0; i < fp.W * fp.H; i++) fp.m[i] = out[i] ? 0 : 1;
  }
  const { W, H, m } = fp, d = distance(fp);
  let lum = new Float32Array(W * H);
  if (gen) {                                        // relieve generativo, sin imagen
    const f = 1 / (9 / RES); let dm = 0; for (let i = 0; i < W * H; i++) if (m[i] && d[i] > dm) dm = d[i];
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const i = y * W + x, n = warped(x * f, y * f, seed);
      if (o.src === "geoda") { const u = dm > 0 ? Math.min(1, d[i] / dm) : 0; lum[i] = Math.min(1, Math.max(0, 1.05 - 0.95 * smoothstep((u - 0.15) / 0.85) + 0.35 * (n - 0.5))); }
      else lum[i] = n; }                            // «estratos»: curvas de nivel arremolinadas
  } else {
  // imagen ajustada (cover) dentro de la cara superior
  const c = document.createElement("canvas"); c.width = W; c.height = H; const x = c.getContext("2d");
  if (fp.place) {                                 // contorno: la imagen entera, en su sitio respecto a la silueta
    x.fillStyle = `rgb(${fp.bg.map(Math.round).join(",")})`; x.fillRect(0, 0, W, H);
    x.drawImage(img, fp.place.x, fp.place.y, fp.place.w, fp.place.h);
  } else if (full) {                              // imagen completa: entera, sin recortes, dentro de la cara plana
    x.fillStyle = o.invert ? "#000" : "#fff"; x.fillRect(0, 0, W, H);
    x.drawImage(img, full.x, full.y, full.w, full.h);
  } else if (o.pattern) {                         // mosaico: el logo repetido en trama sobre toda la cara (empresas)
    x.fillStyle = o.invert ? "#000" : "#fff"; x.fillRect(0, 0, W, H);
    const tileMM = Math.min(24, Math.max(4, o.patSize || 10)), gapMM = Math.min(10, Math.max(0, o.patGap ?? 2));
    const tile = tileMM / RES, step = (tileMM + gapMM) / RES, type = o.patType || "grid";
    const iar = img.width / img.height; let tw = tile, th = tile / iar; if (th > tile) { th = tile; tw = tile * iar; }
    const ox = (o.offx || 0) / 100 * W, oy = (o.offy || 0) / 100 * H, cx0 = W / 2 + ox, cy0 = H / 2 + oy;
    const n = Math.ceil(Math.max(W, H) / step) + 2;
    for (let r = -n; r <= n; r++) for (let c = -n; c <= n; c++) {
      let px = cx0 + c * step, py = cy0 + r * step;
      if (type === "brick" && ((((r % 2) + 2) % 2))) px += step / 2;         // filas pares desplazadas media columna
      if (type === "diagonal") px += r * step * 0.5;                        // cada fila corrida, trama diagonal
      if (px + tw / 2 < 0 || px - tw / 2 > W || py + th / 2 < 0 || py - th / 2 > H) continue;
      x.drawImage(img, px - tw / 2, py - th / 2, tw, th);
    }
  } else if (o.contain) {                         // logo completo: sin recortar, centrado dentro de la forma fija (empresas)
    x.fillStyle = o.invert ? "#000" : "#fff"; x.fillRect(0, 0, W, H);
    const inset = Math.max(MARGIN_MM, BODY * DR) + 0.6, innerW = Math.max(4, W * RES - 2 * inset), innerH = Math.max(4, H * RES - 2 * inset);
    const ar = img.width / img.height; let iw = innerW, ih = innerW / ar;
    if (ih > innerH) { ih = innerH; iw = innerH * ar; }
    const z = Math.min(1, o.zoom || 1); iw *= z; ih *= z;          // el zoom solo puede achicar: nunca recorta el logo
    const ox = (o.offx || 0) / 100 * W, oy = (o.offy || 0) / 100 * H;
    x.drawImage(img, (W - iw / RES) / 2 + ox, (H - ih / RES) / 2 + oy, iw / RES, ih / RES);
  } else {
    x.fillStyle = o.invert ? "#000" : "#fff"; x.fillRect(0, 0, W, H);
    const sc = Math.max(W / img.width, H / img.height) * (o.zoom || 1), ox = (o.offx || 0) / 100 * W, oy = (o.offy || 0) / 100 * H;
    x.drawImage(img, (W - img.width * sc) / 2 + ox, (H - img.height * sc) / 2 + oy, img.width * sc, img.height * sc);
  }
  const px = x.getImageData(0, 0, W, H).data;
  for (let i = 0; i < W * H; i++) { let v = (0.299 * px[4 * i] + 0.587 * px[4 * i + 1] + 0.114 * px[4 * i + 2]) / 255;
    if (!o.invert) v = 1 - v;                        // lo oscuro de la imagen queda en relieve
    lum[i] = v; }
  }
  if (gen && o.invert) for (let i = 0; i < W * H; i++) lum[i] = 1 - lum[i];
  // engrosar trazos: las líneas finas de un logo (menos de ~0,3 mm) no se marcan en el chocolate; se ensanchan
  const thick = Math.min(0.6, Math.max(0, o.thick || 0)), rad = Math.round(thick / 2 / RES);
  if (!gen && rad > 0) {
    const tmp = new Float32Array(W * H), out = new Float32Array(W * H);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { let mx = 0; for (let k = -rad; k <= rad; k++) { const v = lum[y * W + Math.min(W - 1, Math.max(0, x + k))]; if (v > mx) mx = v; } tmp[y * W + x] = mx; }
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { let mx = 0; for (let k = -rad; k <= rad; k++) { const v = tmp[Math.min(H - 1, Math.max(0, y + k)) * W + x]; if (v > mx) mx = v; } out[y * W + x] = mx; }
    lum = out;
  }
  lum = blur(lum, W, H, o.smooth);
  let lo = 1, hi = 0; for (let i = 0; i < W * H; i++) if (m[i]) { lo = Math.min(lo, lum[i]); hi = Math.max(hi, lum[i]); }
  const g = Math.max(0.2, o.contrast || 1), engrave = o.mode === "grabado", dome = Math.min(4, Math.max(0, o.dome || 0));
  let dmax = 0; for (let i = 0; i < W * H; i++) if (m[i] && d[i] > dmax) dmax = d[i];
  const edge = Math.max(fp.place ? 0.9 : MARGIN_MM, BODY * DR);          // el motivo empieza donde termina la pared
  const levels = Math.round(Math.min(20, Math.max(0, o.terraces || 0))), steps = Math.round(Math.min(8, Math.max(0, o.steps || 0)));
  const tex = Math.min(1, Math.max(0, o.texture || 0)), tf = 1 / (0.8 / RES);
  const hgt = new Float32Array(W * H);
  for (let i = 0; i < W * H; i++) {
    if (!m[i]) { hgt[i] = -1; continue; }
    let body = Math.min(d[i] / DR, BODY);
    // paredes escalonadas (zigurat): cada piso entra hacia dentro, así nunca hay contrasalidas
    if (steps > 0) { const sh = BODY / steps, span = STEP_MM + sh * DR, k = Math.floor(d[i] / span), r = d[i] - k * span;
      body = Math.min(BODY, k * sh + Math.min(sh, r / DR)); }
    const u = dmax > 0 ? Math.min(1, d[i] / dmax) : 0, cap = dome * (1 - (1 - u) * (1 - u));   // cúpula suave, 0 en el canto
    let t = hi > lo ? (lum[i] - lo) / (hi - lo) : 0;
    t = terrace(Math.pow(t, 1 / g), levels);
    const v = t, plateau = Math.min(1, Math.max(0, (d[i] - edge) / 0.6));
    const x = i % W, y = (i - x) / W, rough = tex ? tex * 0.45 * (fbm(x * tf, y * tf, seed + 31, 2) - 0.5) * plateau : 0;
    hgt[i] = Math.max(0.05, body + cap + (engrave ? (1 - v) : v) * o.relief * plateau + rough);
  }
  const sm = blur(hgt.map(v => Math.max(v, 0)), W, H, levels || tex ? 1.8 : 1.0);   // cantos suaves (0,1–0,2 mm)
  for (let i = 0; i < W * H; i++) hgt[i] = m[i] ? Math.max(0.05, sm[i]) : -1;
  const bb = bbox(m, W, H);
  return { W, H, h: hgt, mask: m, wmm: bb.w, hmm: bb.h, plain: !!fp.plain };
}
// ---------------------------------------------------------------- bombón paramétrico «Caracola áurea»
/* Cúpula alargada (media elipse) con falda de desmoldeo y una caracola en sobrerrelieve envuelta sobre ella:
   cada vuelta mide 1/φ de la anterior. El relieve se aplica a lo largo de la normal de la cúpula y se mide sobre
   la superficie desde el polo. Para que se desmolde, se toma la envolvente vista desde arriba (sin contrasalidas)
   y se limita su pendiente a 90° − desmoldeo del relieve. El resultado es un mapa de alturas como el de las imágenes,
   así que la vista 3D, las cavidades, el molde, el STL y el guardado son los mismos.
   o = {radio, alto, largo, relieve, giro, draft, draftRel} en mm y grados. */
const PHI = (1 + Math.sqrt(5)) / 2;
const clamp = (v, a, b) => Math.min(b, Math.max(a, +v || 0));
export function buildCaracola(o) {
  const R0 = clamp(o.radio ?? 20, 8, 35), REL = clamp(o.relieve ?? 2, 0.3, 4), H = Math.max(REL + 4, clamp(o.alto ?? 30, 6, 50));
  const L = clamp(o.largo ?? 30, 6, 80), gir = (o.giro || 0) * Math.PI / 180;
  const K = 1 / Math.tan(clamp(o.draft ?? 10, 3, 20) * Math.PI / 180), C = H - REL;
  // media elipse de semieje a hasta que la pared llega a la pendiente de desmoldeo; luego falda recta. Se busca a para que la base mida R0.
  const prof = a => { const q = K * a / C, t = q / Math.sqrt(1 + q * q), r1 = a * t, z1 = C * Math.sqrt(1 - t * t); return { a, r1, z1, RB: r1 + z1 / K }; };
  let lo = R0 * 0.3, hi = R0; for (let i = 0; i < 50; i++) { const m = (lo + hi) / 2; if (prof(m).RB > R0) hi = m; else lo = m; }
  const { a, r1, z1, RB } = prof((lo + hi) / 2);
  const zr = r => r <= r1 ? C * Math.sqrt(Math.max(0, 1 - (r / a) ** 2)) : Math.max(0, z1 - (r - r1) * K);
  const dzr = r => r < r1 ? -C * r / (a * a * Math.sqrt(Math.max(1e-12, 1 - (r / a) ** 2))) : -K;
  // longitud de arco desde el polo (tabla)
  const dS = 0.005, nS = Math.ceil(RB / dS) + 2, arcT = new Float64Array(nS);
  for (let i = 1; i < nS; i++) { const r = (i - 0.5) * dS; arcT[i] = arcT[i - 1] + dS * Math.sqrt(1 + dzr(Math.min(r, RB)) ** 2); }
  const arc = r => { const f = r / dS, i = Math.min(nS - 2, Math.floor(f)); return arcT[i] + (arcT[i + 1] - arcT[i]) * (f - i); };
  // la caracola en planta (vista lateral), raster de 0,05 mm
  const px = 0.05, W2 = Math.ceil(L * 1.15 / px), H2 = Math.ceil(L * 0.85 / px), k = L / 30;
  const sh = []; let rx = 7.6 * k, ry = 7.4 * k, cx = 3.2 * k, cy = 0.9 * k;
  sh.push([cx, cy, rx, ry, 1]);
  for (let n = 1; n <= 6; n++) { const nrx = rx / PHI, nry = ry / PHI; cx -= rx * 0.8 + nrx * 0.35; cy -= 0.15 * k / n; rx = nrx; ry = nry; sh.push([cx, cy, rx * 1.05, ry, Math.max(0.42, PHI ** (-0.55 * n))]); }
  sh.push([7.9 * k, -3.3 * k, 5.6 * k, 4.4 * k, 0.92]);                    // lóbulo de la abertura
  let rel = new Float32Array(W2 * H2); const ins = new Uint8Array(W2 * H2);
  for (let y = 0; y < H2; y++) for (let x = 0; x < W2; x++) {
    const u = (x - W2 / 2) * px, v = (y - H2 / 2) * px; let h1 = 0, h2 = 0;
    for (const [sx, sy, ra, rb, hh] of sh) { const d2 = ((u - sx) / ra) ** 2 + ((v - sy) / rb) ** 2; if (d2 >= 1) continue;
      const h = hh * Math.pow(1 - d2, 0.4); if (h > h1) { h2 = h1; h1 = h; } else if (h > h2) h2 = h; }
    const i = y * W2 + x; ins[i] = h1 > 0 ? 1 : 0;
    rel[i] = h1 - (h2 > 0.05 ? 0.22 * Math.exp(-(((h1 - h2) / 0.06) ** 2)) : 0);   // suturas donde se tocan dos vueltas
  }
  // bordes con pendiente limitada (distancia al borde, chaflán 3-4)
  const dd = new Float32Array(W2 * H2), INF = 1e9;
  for (let i = 0; i < W2 * H2; i++) dd[i] = ins[i] ? INF : 0;
  const at = (x, y) => (x < 0 || y < 0 || x >= W2 || y >= H2) ? 0 : dd[y * W2 + x];
  for (let y = 0; y < H2; y++) for (let x = 0; x < W2; x++) { const i = y * W2 + x; if (dd[i]) dd[i] = Math.min(dd[i], at(x - 1, y) + 3, at(x, y - 1) + 3, at(x - 1, y - 1) + 4, at(x + 1, y - 1) + 4); }
  for (let y = H2 - 1; y >= 0; y--) for (let x = W2 - 1; x >= 0; x--) { const i = y * W2 + x; if (dd[i]) dd[i] = Math.min(dd[i], at(x + 1, y) + 3, at(x, y + 1) + 3, at(x + 1, y + 1) + 4, at(x - 1, y + 1) + 4); }
  for (let i = 0; i < W2 * H2; i++) rel[i] = Math.max(0, Math.min(rel[i] * REL, dd[i] / 3 * px * 1.2));
  rel = blur(rel, W2, H2, 1.6);
  let rmax = 0; for (let i = 0; i < W2 * H2; i++) if (rel[i] > rmax) rmax = rel[i];
  if (rmax > 0) for (let i = 0; i < W2 * H2; i++) rel[i] *= REL / rmax;
  const cg = Math.cos(gir), sg = Math.sin(gir);
  const relAt = (x0, y0) => { const x = x0 * cg + y0 * sg, y = -x0 * sg + y0 * cg, fx = x / px + W2 / 2, fy = y / px + H2 / 2;
    if (fx < 0 || fy < 0 || fx >= W2 - 1 || fy >= H2 - 1) return 0; const ix = fx | 0, iy = fy | 0, tx = fx - ix, ty = fy - iy, j = iy * W2 + ix;
    return (rel[j] * (1 - tx) + rel[j + 1] * tx) * (1 - ty) + (rel[j + W2] * (1 - tx) + rel[j + W2 + 1] * tx) * ty; };
  // rejilla final (0,1 mm): cúpula + lo que sube el relieve, medido en la posición exacta de cada punto desplazado
  const G = 2 * Math.ceil((RB + 0.4) / RES) + 1, half = (G - 1) / 2 * RES, base = new Float32Array(G * G), dl = new Float32Array(G * G);
  for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) base[y * G + x] = zr(Math.hypot(x * RES - half, y * RES - half));
  const sMax = Math.hypot(L * 0.575, L * 0.425) + 0.5, step = 0.03;
  for (let r = 0; r < Math.min(RB, r1); r += step) {
    const s = arc(r); if (s > sMax) break;
    const na = Math.max(24, Math.ceil(2 * Math.PI * r / step)), d = dzr(r), nn = Math.sqrt(1 + d * d), nrad = -d / nn, nz = 1 / nn, z = zr(r);
    for (let j = 0; j < na; j++) { const p = 2 * Math.PI * j / na, c = Math.cos(p), sn = Math.sin(p), h = relAt(s * c, s * sn); if (h <= 1e-4) continue;
      const X = (r + h * nrad) * c, Y = (r + h * nrad) * sn, D = z + h * nz - zr(Math.hypot(X, Y));
      const ix = Math.round((X + half) / RES), iy = Math.round((Y + half) / RES); if (ix < 0 || iy < 0 || ix >= G || iy >= G) continue;
      const q = iy * G + ix; if (D > dl[q]) dl[q] = D; }
  }
  // pendiente máxima 90° − desmoldeo del relieve: dilatación con un cono (propagación en dos pasadas)
  const F = new Float32Array(G * G); for (let i = 0; i < G * G; i++) F[i] = base[i] + dl[i];
  // +1,5°: la rejilla y el cono octogonal restan algo de ángulo; así el STL queda en el valor pedido o por encima
  const kk = Math.tan((90 - clamp(o.draftRel ?? 5, 2, 15) - 1.5) * Math.PI / 180) * RES, kd = kk * Math.SQRT2;
  for (let pass = 0; pass < 2; pass++) {
    for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) { const i = y * G + x; let v = F[i];
      if (x > 0) v = Math.max(v, F[i - 1] - kk); if (y > 0) { v = Math.max(v, F[i - G] - kk); if (x > 0) v = Math.max(v, F[i - G - 1] - kd); if (x < G - 1) v = Math.max(v, F[i - G + 1] - kd); } F[i] = v; }
    for (let y = G - 1; y >= 0; y--) for (let x = G - 1; x >= 0; x--) { const i = y * G + x; let v = F[i];
      if (x < G - 1) v = Math.max(v, F[i + 1] - kk); if (y < G - 1) { v = Math.max(v, F[i + G] - kk); if (x < G - 1) v = Math.max(v, F[i + G + 1] - kd); if (x > 0) v = Math.max(v, F[i + G - 1] - kd); } F[i] = v; }
  }
  const h = new Float32Array(G * G), mask = new Uint8Array(G * G);
  for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) { const i = y * G + x, r = Math.hypot(x * RES - half, y * RES - half);
    if (r >= RB) { h[i] = -1; continue; } mask[i] = 1; const d = F[i] - base[i]; h[i] = Math.max(0.05, base[i] + (r < r1 - 0.5 && d > 1e-4 ? d : 0)); }
  return { W: G, H: G, h, mask, wmm: 2 * RB, hmm: 2 * RB, plain: false };
}
export function stats(hm) {
  let vol = 0, max = 0; for (let i = 0; i < hm.W * hm.H; i++) if (hm.mask[i]) { vol += hm.h[i] * RES * RES; max = Math.max(max, hm.h[i]); }
  return { ml: vol / 1000, alto: max };
}

// ---------------------------------------------------------------- PNG de alturas (16 bits en R+G, máscara en B)
export function encodePNG(hm, hmax) {
  const c = document.createElement("canvas"); c.width = hm.W; c.height = hm.H; const x = c.getContext("2d");
  const im = x.createImageData(hm.W, hm.H);
  for (let i = 0; i < hm.W * hm.H; i++) {
    const v = hm.mask[i] ? Math.round(Math.max(0, hm.h[i]) / hmax * 65535) : 0;
    im.data[4 * i] = v >> 8; im.data[4 * i + 1] = v & 255; im.data[4 * i + 2] = hm.mask[i] ? 255 : 0; im.data[4 * i + 3] = 255;
  }
  x.putImageData(im, 0, 0); return c.toDataURL("image/png");
}
export async function decodePNG(url, hmax) {
  const img = await new Promise((ok, ko) => { const i = new Image(); i.onload = () => ok(i); i.onerror = ko; i.src = url; });
  const c = document.createElement("canvas"); c.width = img.width; c.height = img.height; const x = c.getContext("2d");
  x.drawImage(img, 0, 0); const d = x.getImageData(0, 0, img.width, img.height).data, n = img.width * img.height;
  const h = new Float32Array(n), mask = new Uint8Array(n);
  for (let i = 0; i < n; i++) { mask[i] = d[4 * i + 2] > 127 ? 1 : 0; h[i] = mask[i] ? ((d[4 * i] << 8) + d[4 * i + 1]) / 65535 * hmax : -1; }
  return { W: img.width, H: img.height, h, mask };
}

// ---------------------------------------------------------------- STL binario (malla cerrada, sin contrasalidas)
function downsample(hm, step) {                   // para moldes con muchas cavidades (MoldBoxer remalla de todos modos)
  if (step <= 1) return hm;
  const W = Math.floor((hm.W - 1) / step) + 1, H = Math.floor((hm.H - 1) / step) + 1, h = new Float32Array(W * H), mask = new Uint8Array(W * H);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const i = (y * step) * hm.W + x * step; h[y * W + x] = hm.h[i]; mask[y * W + x] = hm.mask[i]; }
  return { W, H, h, mask };
}
/* lay = {cols, rows, px, py}: copias de la cavidad separadas px/py mm (de centro a centro). Cada cavidad es un sólido cerrado. */
export function toSTL(hm0, lay = { cols: 1, rows: 1, px: 0, py: 0 }) {
  const n0 = lay.cols * lay.rows, step = n0 > 4 ? 2 : 1, R = RES * step, hm = downsample(hm0, step);
  const { W, H, h, mask } = hm, inside = new Uint8Array(W * H), V = new Uint8Array(W * H), ring = new Uint8Array(W * H);
  for (let i = 0; i < W * H; i++) inside[i] = mask[i] && h[i] > 0 ? 1 : 0;
  // puntos de contacto solo en diagonal (darían una malla no cerrada): se rellenan
  const hh = Float32Array.from(h);
  for (let it = 0, fixed = 1; it < 30 && fixed; it++) { fixed = 0; for (let y = 0; y < H - 1; y++) for (let x = 0; x < W - 1; x++) {
    const a = y * W + x, b = a + 1, c = a + W, d = c + 1;
    if (inside[a] && inside[d] && !inside[b] && !inside[c]) { inside[b] = inside[c] = 1; hh[b] = hh[c] = (hh[a] + hh[d]) / 2; fixed++; }
    else if (inside[b] && inside[c] && !inside[a] && !inside[d]) { inside[a] = inside[d] = 1; hh[a] = hh[d] = (hh[b] + hh[c]) / 2; fixed++; }
  } }
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const i = y * W + x; if (inside[i]) { V[i] = 1; continue; }
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) { const xx = x + dx, yy = y + dy;
      if (xx >= 0 && yy >= 0 && xx < W && yy < H && inside[yy * W + xx]) { V[i] = 1; ring[i] = 1; } } }
  const top = new Int32Array(W * H).fill(-1), bot = new Int32Array(W * H).fill(-1), P = [];
  for (let i = 0; i < W * H; i++) if (V[i]) { top[i] = P.length / 3; P.push((i % W) * R, (H - 1 - Math.floor(i / W)) * R, inside[i] ? Math.max(0.05, hh[i]) : 0); }
  for (let i = 0; i < W * H; i++) if (V[i]) { if (inside[i]) { bot[i] = P.length / 3; P.push((i % W) * R, (H - 1 - Math.floor(i / W)) * R, 0); } else bot[i] = top[i]; }
  const tris = [], isRing = i => ring[i];
  const add = (a, b, c, ia, ib, ic) => { if (isRing(ia) && isRing(ib) && isRing(ic)) return; tris.push(a, b, c); };
  for (let y = 0; y < H - 1; y++) for (let x = 0; x < W - 1; x++) {
    const a = y * W + x, b = a + 1, c = a + W, d = c + 1;
    if (!(V[a] && V[b] && V[c] && V[d])) continue;
    add(top[a], top[c], top[b], a, c, b); add(top[b], top[c], top[d], b, c, d);
    add(bot[a], bot[b], bot[c], a, b, c); add(bot[b], bot[d], bot[c], b, d, c);
  }
  const n1 = tris.length / 3, n = n1 * n0, buf = new ArrayBuffer(84 + 50 * n), dv = new DataView(buf);
  const head = "Bobmoulds - bombon personalizado (mm)"; for (let i = 0; i < head.length; i++) dv.setUint8(i, head.charCodeAt(i));
  dv.setUint32(80, n, true);
  let o = 84;
  for (let ry = 0; ry < lay.rows; ry++) for (let cx = 0; cx < lay.cols; cx++) {
    const ox = cx * lay.px, oy = (lay.rows - 1 - ry) * lay.py;
    for (let t = 0; t < n1; t++) {
      const A = tris[3 * t] * 3, B = tris[3 * t + 1] * 3, C = tris[3 * t + 2] * 3;
      const ux = P[B] - P[A], uy = P[B + 1] - P[A + 1], uz = P[B + 2] - P[A + 2], vx = P[C] - P[A], vy = P[C + 1] - P[A + 1], vz = P[C + 2] - P[A + 2];
      let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx; const l = Math.hypot(nx, ny, nz) || 1;
      for (const v of [nx / l, ny / l, nz / l, P[A] + ox, P[A + 1] + oy, P[A + 2], P[B] + ox, P[B + 1] + oy, P[B + 2], P[C] + ox, P[C + 1] + oy, P[C + 2]]) { dv.setFloat32(o, v, true); o += 4; }
      dv.setUint16(o, 0, true); o += 2;
    }
  }
  return new Blob([buf], { type: "model/stl" });
}

// ---------------------------------------------------------------- vista 3D
/* Acabados de la vista previa. Los «manteca de cacao» simulan bombones pintados con manteca de cacao de colores:
   solo cambian la vista, no la geometría ni el molde. */
export const FINISHES = {
  negro: { color: 0x3a1d10 }, leche: { color: 0x6e3c1f }, blanco: { color: 0xe6d6b4 },
  lava: { ramp: [0x2a0c2e, 0x6d2a6b, 0xb3305a, 0xe8502a, 0xf59a3b, 0xffe2a8] },
  oceano: { ramp: [0x081a2e, 0x0f4a6e, 0x1f8a9c, 0x6cc7c2, 0xe8f4ea] },
  oro: { ramp: [0x2b1606, 0x6b3d12, 0xb07a2a, 0xe0b25a, 0xfff1c4] },
};
export function viewer(el) {
  const W = el.clientWidth || 640, H = Math.round(W * 0.66);
  const r = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  r.setSize(W, H); r.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
  r.shadowMap.enabled = true; r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.25; r.outputColorSpace = THREE.SRGBColorSpace;
  el.innerHTML = ""; el.appendChild(r.domElement);
  const scene = new THREE.Scene(); scene.background = new THREE.Color(0x14100e);
  scene.add(new THREE.HemisphereLight(0xfff0dd, 0x20140c, 0.9));
  const k = new THREE.DirectionalLight(0xfff0dd, 3.2); k.position.set(-40, 50, 35); k.castShadow = true; k.shadow.mapSize.set(1024, 1024);
  Object.assign(k.shadow.camera, { left: -130, right: 130, top: 130, bottom: -130 }); scene.add(k);
  const rim = new THREE.DirectionalLight(0xffc690, 1.8); rim.position.set(40, 20, -40); scene.add(rim);
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(300, 300), new THREE.MeshStandardMaterial({ color: 0x1d1714, roughness: 0.9 }));
  ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);
  const cam = new THREE.PerspectiveCamera(30, W / H, 1, 1000);
  let az = 0.55, el_ = 0.75, dist = 70, minD = 35, maxD = 140, group = null, tgt = 3;
  const place = () => { cam.position.set(dist * Math.cos(el_) * Math.sin(az), dist * Math.sin(el_), dist * Math.cos(el_) * Math.cos(az)); cam.lookAt(0, tgt, 0); r.render(scene, cam); };
  let drag = null;
  r.domElement.addEventListener("pointerdown", e => { drag = [e.clientX, e.clientY]; r.domElement.setPointerCapture(e.pointerId); });
  r.domElement.addEventListener("pointermove", e => { if (!drag) return; az -= (e.clientX - drag[0]) * 0.01; el_ = Math.min(1.45, Math.max(0.15, el_ + (e.clientY - drag[1]) * 0.01)); drag = [e.clientX, e.clientY]; place(); });
  r.domElement.addEventListener("pointerup", () => { drag = null; });
  r.domElement.addEventListener("wheel", e => { e.preventDefault(); dist = Math.min(maxD, Math.max(minD, dist + e.deltaY * 0.05)); place(); }, { passive: false });
  return {
    show(hm, lay = { cols: 1, rows: 1, px: 0, py: 0 }, finish = "negro") {
      if (group) { scene.remove(group); group.children[0].geometry.dispose(); }
      const { W: w, H: h } = hm, pos = [], idx = [];
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) pos.push((x - w / 2) * RES, Math.max(0, hm.h[y * w + x]), (y - h / 2) * RES);
      for (let y = 0; y < h - 1; y++) for (let x = 0; x < w - 1; x++) { const a = y * w + x, b = a + 1, c = a + w, d = c + 1;
        if (hm.mask[a] || hm.mask[b] || hm.mask[c] || hm.mask[d]) idx.push(a, c, b, b, c, d); }
      const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
      const FIN = FINISHES[finish] || FINISHES.negro, mat = new THREE.MeshPhysicalMaterial({ color: FIN.ramp ? 0xffffff : FIN.color, roughness: 0.3, clearcoat: 0.5, clearcoatRoughness: 0.25, vertexColors: !!FIN.ramp });
      if (FIN.ramp) {                               // degradado por altura: lo hondo oscuro, lo alto claro
        let top = 0; for (let i = 0; i < w * h; i++) if (hm.mask[i] && hm.h[i] > top) top = hm.h[i];
        const cols = new Float32Array(w * h * 3), cc = FIN.ramp.map(c => new THREE.Color(c).convertSRGBToLinear()), tmp = new THREE.Color();
        for (let i = 0; i < w * h; i++) { const t = Math.min(0.999, Math.max(0, hm.h[i] / (top || 1))) * (cc.length - 1), k = Math.floor(t);
          tmp.copy(cc[k]).lerp(cc[k + 1], t - k); cols[3 * i] = tmp.r; cols[3 * i + 1] = tmp.g; cols[3 * i + 2] = tmp.b; }
        g.setAttribute("color", new THREE.BufferAttribute(cols, 3));
      }
      group = new THREE.Group();
      for (let ry = 0; ry < lay.rows; ry++) for (let cx = 0; cx < lay.cols; cx++) {
        const m = new THREE.Mesh(g, mat); m.castShadow = m.receiveShadow = true;
        m.position.set((cx - (lay.cols - 1) / 2) * lay.px, 0, (ry - (lay.rows - 1) / 2) * lay.py); group.add(m);
      }
      scene.add(group);
      let tall = 0; for (let i = 0; i < w * h; i++) if (hm.mask[i] && hm.h[i] > tall) tall = hm.h[i];
      tgt = Math.max(3, tall * 0.45);                // los bombones altos (caracola) se encuadran enteros
      const span = Math.max(w * RES + (lay.cols - 1) * lay.px, h * RES + (lay.rows - 1) * lay.py, tall * 1.7);
      minD = Math.max(35, span * 1.2); maxD = Math.max(140, span * 4); dist = Math.max(70, span * 2.1); place();
    },
    snapshot() { r.render(scene, cam); return r.domElement.toDataURL("image/jpeg", 0.82); },
    clear() { if (group) { scene.remove(group); group.children[0].geometry.dispose(); group = null; } dist = 70; tgt = 3; place(); },
  };
}


// ---------------------------------------------------------------- página de Pastelería 2.0
const TOKEN = (document.querySelector('meta[name="bobmoulds-token"]') || {}).content || "";
function darkBorder(img) {                       // fondo oscuro (logo claro sobre negro): lo claro va en relieve
  const c = document.createElement("canvas"), n = 64; c.width = c.height = n; const x = c.getContext("2d");
  x.fillStyle = "#fff"; x.fillRect(0, 0, n, n);       // lo transparente cuenta como fondo claro
  x.drawImage(img, 0, 0, n, n); const d = x.getImageData(0, 0, n, n).data; let s = 0, k = 0;
  for (let y = 0; y < n; y++) for (let xx = 0; xx < n; xx++) if (y < 3 || y >= n - 3 || xx < 3 || xx >= n - 3) {
    const o = 4 * (y * n + xx); s += (0.299 * d[o] + 0.587 * d[o + 1] + 0.114 * d[o + 2]) / 255; k++; }
  return s / k < 0.45;
}
/* La imagen de partida se guarda con el diseño: PNG o JPEG tal cual si no es enorme; si no, reducida a 2400 px. */
function keepImage(img, dataUrl) {
  if (/^data:image\/(png|jpeg);base64,/.test(dataUrl) && dataUrl.length < 12e6) return dataUrl;
  const k = Math.min(1, 2400 / Math.max(img.width, img.height)), c = document.createElement("canvas");
  c.width = Math.round(img.width * k); c.height = Math.round(img.height * k); c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
  return c.toDataURL(/png/.test(dataUrl) ? "image/png" : "image/jpeg", 0.92);
}
const loadImage = src => new Promise((ok, ko) => { const i = new Image(); i.onload = () => ok(i); i.onerror = ko; i.src = src; });
const fileName = s => (s || "bombon").normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^A-Za-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 50) || "bombon";
function download(blob, name) {
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name;
  document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 4000);
}
async function api(body) {
  const res = await fetch("/api/bombon", { method: "POST", headers: { "Content-Type": "application/json", "X-Bobmoulds-Token": TOKEN }, body: JSON.stringify(body) });
  const out = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(out.error || "No se pudo guardar.");
  return out;
}

async function page(root) {
  const $ = s => root.querySelector(s);
  const view = viewer($("#rl-3d")), st = $("#rl-stats"), msg = $("#rl-msg");
  let img = null, imgData = "", hm = null, hmax = 0, t = null, ml = 0, curId = null, seed = 1984, rot = 0, designs = [], dirty = false;
  const cfg = JSON.parse(root.dataset.molde || "{}");
  const say = (text, kind = "") => { msg.className = "msg" + (kind ? " " + kind : ""); msg.textContent = text; };
  const car = () => ({ radio: +$("#rl-car-radio").value, alto: +$("#rl-car-alto").value, largo: +$("#rl-car-largo").value,
    relieve: +$("#rl-car-relieve").value, giro: +$("#rl-car-giro").value, draft: +$("#rl-car-draft").value, draftRel: +$("#rl-car-draftrel").value });
  const dims = () => { const o = opts();
    if (o.src === "caracola") return hm && hm.wmm ? { w: hm.wmm, h: hm.hmm } : { w: 2 * car().radio, h: 2 * car().radio };
    if (o.shape !== "contorno" && o.shape !== "imagen") return shapeDims(o.shape, o.scale);
    return hm && hm.wmm ? { w: hm.wmm, h: hm.hmm } : { w: o.size, h: o.size }; };
  const plate = (w, h, c, r) => [c * w + (c - 1) * (cfg.sep || 6) + 2 * (cfg.pared || 6) + 2 * (cfg.borde ?? 5), r * h + (r - 1) * (cfg.sep || 6) + 2 * (cfg.pared || 6) + 2 * (cfg.borde ?? 5)];
  const best = n => { const { w, h } = dims(), bed = cfg.cama || 260; let bst = null;
    for (let c = 1; c <= n; c++) { if (n % c) continue; const r = n / c, [px, py] = plate(w, h, c, r);
      if (px <= bed && py <= bed) { const key = [Math.max(px, py), px * py]; if (!bst || key[0] < bst[0][0] || (key[0] === bst[0][0] && key[1] < bst[0][1])) bst = [key, [c, r]]; } }
    return bst ? bst[1] : null; };
  const syncCav = () => {                         // solo se pueden elegir los moldes que caben en la impresora
    const sel = $("#rl-cav");
    for (const o of sel.options) { const ok = !!best(+o.value); o.disabled = !ok; o.textContent = o.textContent.replace(/ · no cabe.*$/, "") + (ok ? "" : " · no cabe en la impresora"); }
    if (sel.selectedOptions[0] && sel.selectedOptions[0].disabled) { const ok = [...sel.options].filter(o => !o.disabled); sel.value = ok[ok.length - 1].value; }
  };
  const lay = () => { const n = +$("#rl-cav").value, [cols, rows] = best(n) || [1, 1], sh = dims();
    return { n, cols, rows, px: sh.w + (cfg.sep || 6), py: sh.h + (cfg.sep || 6) }; };
  const opts = () => ({ shape: $("#rl-forma").value, relief: +$("#rl-relieve").value, smooth: +$("#rl-suave").value,
    contrast: +$("#rl-contraste").value, zoom: +$("#rl-zoom").value, invert: $("#rl-invertir").checked, size: +$("#rl-tam").value,
    scale: +$("#rl-escala").value / 100, body: +$("#rl-cuerpo").value, draft: +$("#rl-desmoldeo").value, dome: +$("#rl-cupula").value,
    mode: $("#rl-modo").value, mirror: $("#rl-espejo").checked, rot, offx: +$("#rl-mx").value, offy: +$("#rl-my").value,
    src: $("#rl-origen").value, seed, thick: +$("#rl-grosor").value, terraces: +$("#rl-terrazas").value, steps: +$("#rl-escalones").value,
    rock: +$("#rl-roca").value, texture: +$("#rl-textura").value, finish: $("#rl-acabado").value, contain: $("#rl-completo").checked,
    pattern: $("#rl-mosaico").checked, patSize: +$("#rl-pat-tam").value, patGap: +$("#rl-pat-sep").value, patType: $("#rl-pat-trama").value });
  // los ajustes del panel, por nombre (lo que se guarda con el diseño y se restaura al abrirlo)
  const FIELDS = { origen: "rl-origen", forma: "rl-forma", relieve: "rl-relieve", suave: "rl-suave", grosor: "rl-grosor", contraste: "rl-contraste",
    zoom: "rl-zoom", tam: "rl-tam", escala: "rl-escala", cav: "rl-cav", cuerpo: "rl-cuerpo", cupula: "rl-cupula", desmoldeo: "rl-desmoldeo",
    mx: "rl-mx", my: "rl-my", terrazas: "rl-terrazas", escalones: "rl-escalones", roca: "rl-roca", textura: "rl-textura", acabado: "rl-acabado",
    modo: "rl-modo", pat_tam: "rl-pat-tam", pat_sep: "rl-pat-sep", pat_trama: "rl-pat-trama",
    invertir: "rl-invertir", espejo: "rl-espejo", completo: "rl-completo", mosaico: "rl-mosaico",
    car_radio: "rl-car-radio", car_alto: "rl-car-alto", car_largo: "rl-car-largo", car_relieve: "rl-car-relieve", car_giro: "rl-car-giro",
    car_draft: "rl-car-draft", car_draftrel: "rl-car-draftrel" };
  const settings = () => { const a = { giro: rot, semilla: seed };
    for (const [k, id] of Object.entries(FIELDS)) { const el = $("#" + id); a[k] = el.type === "checkbox" ? el.checked : (el.tagName === "SELECT" && !/^\d/.test(el.value) ? el.value : +el.value); }
    return a; };
  const apply = a => { for (const [k, id] of Object.entries(FIELDS)) { if (!(k in a)) continue; const el = $("#" + id);
      if (el.type === "checkbox") el.checked = !!a[k]; else el.value = String(a[k]); }
    rot = (a.giro | 0) % 4; seed = (a.semilla | 0) || 1984; $("#rl-girar").textContent = `Girar 90° (${rot * 90}°)`; };
  const outs = () => root.querySelectorAll("output[data-for]").forEach(o => { const i = $("#" + o.dataset.for); if (i) o.textContent = i.value + (o.dataset.u || ""); });
  const ready = on => { for (const b of ["#rl-stl", "#rl-guardar", "#rl-nuevo"]) $(b).disabled = !on; if (!curId) $("#rl-nuevo").disabled = true; };
  const run = () => {
    const caracola = opts().src === "caracola";
    $("#rl-img-opts").hidden = caracola; $("#rl-car-opts").hidden = !caracola;
    const contorno = !caracola && opts().shape === "contorno", entera = !caracola && opts().shape === "imagen", libre = contorno || entera;
    $("#rl-tam-box").hidden = !libre; $("#rl-zoom-box").hidden = libre; $("#rl-escala-box").hidden = libre; $("#rl-mover-box").hidden = libre;
    $("#rl-completo-box").hidden = libre; $("#rl-mosaico-box").hidden = libre; $("#rl-empresas-nota").hidden = libre;
    $("#rl-mosaico-opts").hidden = !$("#rl-mosaico").checked || libre;
    outs();
    const gen = opts().src !== "imagen";
    $("#rl-variacion").hidden = !gen || caracola; $("#rl-file-box").hidden = gen;
    if (!img && !gen) { syncCav(); ready(false); return; }
    if (caracola && !$("#rl-nombre").value) $("#rl-nombre").value = "Caracola áurea";
    hm = caracola ? buildCaracola(car()) : buildHeights(img, opts()); const s = stats(hm); hmax = Math.ceil(s.alto * 10 + 1) / 10; ml = s.ml;
    syncCav();
    const L = lay(); view.show(hm, L, opts().finish); dirty = true;
    const sh = dims();
    const label = caracola ? `Caracola áurea Ø ${sh.w.toFixed(1)} mm, alto ${car().alto.toFixed(1)} mm, caracola de ${car().largo} mm con ${car().relieve} mm de sobrerrelieve` : entera ? `Imagen completa ${sh.w.toFixed(1)} × ${sh.h.toFixed(1)} mm` : contorno && gen ? `Redondo ${sh.w.toFixed(1)} mm (sin imagen no hay contorno)` : contorno ? `Contorno de la imagen ${sh.w.toFixed(1)} × ${sh.h.toFixed(1)} mm`
      : opts().scale === 1 ? SHAPES[opts().shape].label : SHAPES[opts().shape].label.replace(/[\d.]+( × [\d.]+)? mm/, opts().shape === "redondo" ? `${sh.w} mm` : `${sh.w} × ${sh.h} mm`);
    if (contorno && !gen && hm.plain) say("No distinguimos la figura del fondo: usa una imagen con fondo liso o transparente.", "err");
    else if (contorno) say("");
    st.textContent = `${label} · alto ${s.alto.toFixed(1)} mm · volumen ${s.ml.toFixed(2)} ml · paredes con ${caracola ? car().draft : opts().draft}° de desmoldeo${caracola ? ` · relieve con ${car().draftRel}° como mínimo` : ""}`;
    // molde: caja recta alrededor de las cavidades (estimación; MoldBoxer da el peso real)
    const pared = cfg.pared || 6, lx = L.cols * sh.w + (L.cols - 1) * (cfg.sep || 6) + 2 * pared, ly = L.rows * sh.h + (L.rows - 1) * (cfg.sep || 6) + 2 * pared;
    const vol = Math.max(0, lx * ly * (hmax + pared) / 1000 - L.n * s.ml), b = cfg.borde ?? 5;
    $("#rl-molde").textContent = `Molde de ${L.n} ${L.n === 1 ? "cavidad" : "cavidades"} (${L.cols} × ${L.rows}) · unos ${lx.toFixed(0)} × ${ly.toFixed(0)} mm ` +
      `(placa base ${(lx + 2 * b).toFixed(0)} × ${(ly + 2 * b).toFixed(0)} mm, máximo ${cfg.cama || 260} × ${cfg.cama || 260}) · ` +
      `${(L.n * s.ml).toFixed(1)} ml de chocolate por llenado · silicona estimada ${vol.toFixed(0)} cm³`;
    ready(true);
  };
  const later = () => { clearTimeout(t); t = setTimeout(run, 120); };
  root.querySelectorAll("[data-rl]").forEach(i => i.addEventListener("input", () => { outs(); later(); }));
  const resetFields = () => root.querySelectorAll("[data-rl]").forEach(i => { if (i.type === "checkbox") i.checked = i.defaultChecked;
    else if (i.tagName === "SELECT") { const d = [...i.options].find(op => op.defaultSelected) || i.options[0]; i.value = d.value; } else i.value = i.defaultValue; });
  const clearModel = () => {
    img = null; imgData = ""; hm = null; ml = 0; hmax = 0; rot = 0; curId = null; dirty = false; $("#rl-file").value = ""; view.clear(); $("#rl-girar").textContent = "Girar 90° (0°)";
    st.textContent = "Sin modelo: elige otra imagen."; $("#rl-molde").textContent = ""; say(""); $("#rl-nombre").value = ""; $("#rl-editando").hidden = true;
    ready(false); syncCav(); markList();
  };
  $("#rl-limpiar").addEventListener("click", clearModel);
  $("#rl-reset").addEventListener("click", () => {
    resetFields(); rot = 0; $("#rl-girar").textContent = "Girar 90° (0°)"; if (img) $("#rl-invertir").checked = darkBorder(img); outs(); run();
  });
  $("#rl-variacion").addEventListener("click", () => { seed = 1 + Math.floor(Math.random() * 999999); later(); });
  $("#rl-girar").addEventListener("click", () => { rot = (rot + 1) % 4; $("#rl-girar").textContent = `Girar 90° (${rot * 90}°)`; later(); });
  $("#rl-completo").addEventListener("change", () => { if ($("#rl-completo").checked) $("#rl-mosaico").checked = false; });
  $("#rl-mosaico").addEventListener("change", () => { if ($("#rl-mosaico").checked) $("#rl-completo").checked = false; });
  outs(); syncCav(); ready(false);
  $("#rl-file").addEventListener("change", e => {
    const f = e.target.files[0]; if (!f) return;
    if (f.size > 15e6) { say("La imagen es demasiado grande (máximo 15 MB).", "err"); return; }
    const rd = new FileReader();
    rd.onload = async () => { try { const i = await loadImage(rd.result); if (hm) view.clear(); img = i; imgData = keepImage(i, rd.result); say("");
        if (!$("#rl-nombre").value) $("#rl-nombre").value = f.name.replace(/\.[a-z0-9]+$/i, "").slice(0, 80);
        $("#rl-invertir").checked = darkBorder(i); run(); } catch { say("No se pudo leer la imagen.", "err"); } };
    rd.readAsDataURL(f);
  });
  // STL del diseño abierto (con las cavidades elegidas), listo para abrirlo tú en MoldBoxer
  const stlName = (name, n, mlTot) => `${fileName(name)}__${n}cav_${Math.max(1, Math.round(mlTot))}ml.stl`;
  $("#rl-stl").addEventListener("click", () => {
    if (!hm) return; const btn = $("#rl-stl"), old = btn.textContent; btn.disabled = true; btn.textContent = "Generando…";
    setTimeout(() => {
      try { const L = lay(), name = stlName($("#rl-nombre").value, L.n, L.n * ml); download(toSTL(hm, L), name); say(`STL descargado: ${name}.`, "ok"); }
      catch { say("No se pudo generar el STL.", "err"); }
      btn.textContent = old; btn.disabled = false;
    }, 30);
  });
  // guardar en fichas/bombones (el mismo diseño, o una copia nueva)
  const save = async asNew => {
    if (!hm) return; const L = lay(), sh = dims();
    say("Guardando…");
    try {
      const out = await api({ accion: "guardar", id: asNew ? null : curId, nombre: $("#rl-nombre").value, forma: opts().shape, hmax,
        ancho_mm: +sh.w.toFixed(1), alto_mm: +sh.h.toFixed(1), ml_bombon: +ml.toFixed(3), cavidades: L.n,
        disposicion: { cols: L.cols, rows: L.rows, px: L.px, py: L.py }, molde: $("#rl-molde").textContent, ajustes: settings(),
        hm: encodePNG(hm, hmax), preview: view.snapshot(), imagen: opts().src === "imagen" ? imgData : null });
      curId = out.id; designs = out.disenos || []; render(); $("#rl-editando").hidden = false; $("#rl-editando b").textContent = $("#rl-nombre").value || "Bombón sin nombre";
      ready(true); dirty = false; say(out.nuevo ? "Diseño guardado en fichas/bombones." : "Cambios guardados.", "ok");
    } catch (err) { say(err.message, "err"); }
  };
  $("#rl-guardar").addEventListener("click", () => save(false));
  $("#rl-nuevo").addEventListener("click", () => save(true));
  // mis diseños
  const list = $("#rl-lista");
  const markList = () => list.querySelectorAll("[data-id]").forEach(c => c.classList.toggle("on", c.dataset.id === curId));
  const e = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  function render() {
    $("#rl-vacio").hidden = designs.length > 0;
    list.innerHTML = designs.map(d => `<article class="card dz" data-id="${e(d.id)}">
      <img src="/bombon/archivo/${e(d.id)}/vista.jpg?v=${encodeURIComponent(d.modificado || "")}" alt="" loading="lazy">
      <div><b>${e(d.nombre)}</b><small>${e(d.ancho_mm)} × ${e(d.alto_mm)} mm · ${e(d.cavidades)} ${d.cavidades === 1 ? "cavidad" : "cavidades"} · ${e((d.modificado || d.creado || "").slice(0, 10))}</small>
      <p class="row"><button type="button" class="btn" data-abrir>Abrir</button><button type="button" class="btn" data-stl>STL</button><button type="button" class="btn ghost" data-borrar>Borrar</button></p></div></article>`).join("");
    markList();
  }
  list.addEventListener("click", async ev => {
    const card = ev.target.closest("[data-id]"), d = card && designs.find(x => x.id === card.dataset.id); if (!d) return;
    if (ev.target.matches("[data-abrir]")) {
      resetFields(); apply(d.ajustes || {}); curId = d.id; $("#rl-nombre").value = d.nombre; img = null; imgData = "";
      try { if (d.imagen) { const src = `/bombon/archivo/${d.id}/${d.imagen}`, i = await loadImage(src); img = i;
          const c = document.createElement("canvas"); c.width = i.width; c.height = i.height; c.getContext("2d").drawImage(i, 0, 0);
          imgData = c.toDataURL(d.imagen.endsWith(".png") ? "image/png" : "image/jpeg", 0.95); } }
      catch { say("No se pudo cargar la imagen guardada.", "err"); }
      $("#rl-file").value = ""; $("#rl-editando").hidden = false; $("#rl-editando b").textContent = d.nombre; run(); dirty = false; markList();
      say(`Abierto «${d.nombre}». Los cambios se guardan sobre este diseño; «Guardar como nuevo» crea una copia.`);
      $("#rl-3d").scrollIntoView({ behavior: "smooth", block: "start" });
    } else if (ev.target.matches("[data-stl]")) {
      const b = ev.target; b.disabled = true;
      try { const h = await decodePNG(`/bombon/archivo/${d.id}/relieve.png`, d.hmax), L = d.disposicion || { cols: 1, rows: 1, px: 0, py: 0 };
        download(toSTL(h, L), stlName(d.nombre, d.cavidades, d.cavidades * d.ml_bombon)); }
      catch { say("No se pudo generar el STL.", "err"); }
      b.disabled = false;
    } else if (ev.target.matches("[data-borrar]")) {
      const b = ev.target;
      if (b.dataset.seguro !== "1") { b.dataset.seguro = "1"; b.textContent = "¿Borrar? Pulsa otra vez"; setTimeout(() => { b.dataset.seguro = ""; b.textContent = "Borrar"; }, 4000); return; }
      try { const out = await api({ accion: "borrar", id: d.id }); designs = out.disenos || []; if (curId === d.id) { curId = null; $("#rl-editando").hidden = true; ready(!!hm); } render(); say("Diseño borrado.", "ok"); }
      catch (err) { say(err.message, "err"); }
    }
  });
  try { const r = await fetch("/api/bombon"); designs = (await r.json()).disenos || []; } catch { designs = []; }
  render();
  window.bombon = { run, opts, lay, get hm() { return hm; }, get pendiente() { return dirty && !!hm; }, settings, apply };    // pruebas y aviso de BrainSpark
}

const root = document.getElementById("relieve");
if (root) page(root);
