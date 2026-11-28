const P = require('./PARAMETRICO_GEN.js');
const fail = (m) => { console.error('FALLO: ' + m); process.exit(1); };
function watertight(mesh, label) {
  const E = new Map();
  const I = mesh.indices;
  for (let t = 0; t < I.length; t += 3) for (let k = 0; k < 3; k++) {
    const a = I[t + k], b = I[t + (k + 1) % 3], key = a < b ? a + '_' + b : b + '_' + a, dir = a < b ? 1 : -1;
    const e = E.get(key) || { n: 0, s: 0 }; e.n++; e.s += dir; E.set(key, e);
  }
  for (const [k, e] of E) if (e.n !== 2 || e.s !== 0) fail(label + ': arista ' + k + ' con ' + e.n + ' caras, suma ' + e.s);
}
function signedVolume(mesh) {
  const P3 = mesh.positions, I = mesh.indices; let v = 0;
  for (let t = 0; t < I.length; t += 3) {
    const a = I[t] * 3, b = I[t + 1] * 3, c = I[t + 2] * 3;
    v += (P3[a] * (P3[b + 1] * P3[c + 2] - P3[b + 2] * P3[c + 1]) - P3[a + 1] * (P3[b] * P3[c + 2] - P3[b + 2] * P3[c]) + P3[a + 2] * (P3[b] * P3[c + 1] - P3[b + 1] * P3[c])) / 6;
  }
  return v;
}
// El entregable es el sólido de la tarta (para MoldBoxer): estanco, orientado hacia fuera y con la base plana en z = 0
for (const forma of P.formas) for (const patron of P.patrones) for (const perfil of P.perfiles) {
  const m = P.build({ forma, patron, perfil, paso: 3 }, 'tarta'), L = [forma, patron, perfil].join('/') + ' (tarta)';
  watertight(m, L);
  if (signedVolume(m) <= 0) fail('tarta con normales hacia dentro: ' + L);
  const rel = Math.abs(signedVolume(m) / 1000 - m.stats.volumen_ml) / m.stats.volumen_ml;
  if (rel > 0.05) fail('volumen del sólido distinto del calculado: ' + L + ' ' + rel);
  for (let k = 2; k < m.positions.length; k += 3) if (m.positions[k] < 0) fail('z negativa en ' + L);
  if (m.stats.alto <= 5) fail('tarta sin altura: ' + L);
}
for (const forma of P.formas) for (const patron of P.patrones) for (const perfil of P.perfiles) {
  const m = P.build({ forma, patron, perfil, paso: 3 }, 'molde');
  watertight(m, [forma, patron, perfil].join('/'));
  if (signedVolume(m) <= 0) fail('volumen con signo negativo (normales hacia dentro): ' + forma);
  if (m.stats.volumen_ml <= 0) fail('sin cavidad: ' + forma);
}
// volumen de una tarta cuadrada lisa: 160 x 160 x 40 mm = 1024 ml 
const sq = P.build({ forma: 'cuadrada', patron: 'ninguno', paso: 1, desmoldeo: 0 }, 'tarta').stats.volumen_ml;
if (Math.abs(sq - 1024) / 1024 > 0.02) fail('volumen cuadrada ' + sq);
// más profundidad de relieve => menos volumen
const a = P.build({ profundidad: 4, paso: 2 }, 'tarta').stats.volumen_ml, b = P.build({ profundidad: 20, paso: 2 }, 'tarta').stats.volumen_ml;
if (!(b < a)) fail('la profundidad no reduce el volumen');
// desmoldeo: con ángulo la tarta pierde volumen arriba, sigue estanca y la sección superior es menor que la base
const v0 = P.build({ forma: 'cuadrada', patron: 'ninguno', paso: 1, desmoldeo: 0 }, 'tarta').stats.volumen_ml;
const v10 = P.build({ forma: 'cuadrada', patron: 'ninguno', paso: 1, desmoldeo: 10 }, 'tarta');
watertight(v10, 'desmoldeo 10°');
if (!(v10.stats.volumen_ml < v0 * 0.97)) fail('el desmoldeo no reduce el volumen: ' + v10.stats.volumen_ml + ' vs ' + v0);
// volumen esperado de un tronco de pirámide: h/3 (A1 + A2 + sqrt(A1 A2)), con lado superior 160 - 2 h tan(10°)
const h = 40, lado2 = 160 - 2 * h * Math.tan(10 * Math.PI / 180), esp = h / 3 * (160 * 160 + lado2 * lado2 + 160 * lado2) / 1000;
if (Math.abs(v10.stats.volumen_ml - esp) / esp > 0.03) fail('volumen del tronco ' + v10.stats.volumen_ml + ' esperado ' + esp.toFixed(1));
const ang = P.norm({ desmoldeo: 99 }).desmoldeo; if (ang !== 20) fail('límite de desmoldeo');
for (const forma of P.formas) for (const patron of P.patrones) { const m = P.build({ forma, patron, desmoldeo: 8, paso: 3 }, 'tarta'); watertight(m, 'desmoldeo ' + forma + '/' + patron); if (signedVolume(m) <= 0) fail('normales ' + forma); }
// bombón: 25 mm es el mínimo; la pieza sale estanca, con el volumen de un cilindro y con detalle suficiente
const bb = P.build({ forma: 'redonda', diametro: 25, altura: 15, patron: 'ninguno', desmoldeo: 0 }, 'tarta');
watertight(bb, 'bombon 25 mm');
const cil = Math.PI * 12.5 * 12.5 * 15 / 1000;
if (Math.abs(bb.stats.volumen_ml - cil) / cil > 0.04) fail('volumen del bombón ' + bb.stats.volumen_ml + ' vs ' + cil.toFixed(2));
const bp = P.build({ forma: 'redonda', diametro: 25, altura: 15, patron: 'espiral', brazos: 3, torsion: 3, profundidad: 3, desmoldeo: 5 }, 'tarta');
watertight(bp, 'bombon con relieve');
if (bp.stats.triangulos < 8000) fail('bombón sin detalle: ' + bp.stats.triangulos + ' triángulos');
if (P.norm({ diametro: 3 }).diametro !== 25) fail('mínimo 25 mm');
for (const forma of P.formas) { const m = P.build({ forma, diametro: 25, altura: 12, patron: 'nautilus', brazos: 1, torsion: 4, profundidad: 3 }, 'tarta'); watertight(m, 'bombon ' + forma); if (signedVolume(m) <= 0) fail('normales bombón ' + forma); }
// imagen importada: disco blanco centrado en una máscara 64 x 64
const mk = (w, h, f) => { const d = new Float32Array(w * h); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) d[y * w + x] = f(x / (w - 1) - 0.5, y / (h - 1) - 0.5); return { w, h, data: d }; };
const disco = mk(64, 64, (x, y) => (Math.hypot(x, y) < 0.4 ? 1 : 0));
const lis = P.build({ forma: 'redonda', diametro: 100, altura: 30, patron: 'ninguno', desmoldeo: 0, paso: 1 }, 'tarta');
const rel = P.build({ forma: 'redonda', diametro: 100, altura: 30, patron: 'ninguno', desmoldeo: 0, paso: 1, logoMask: disco, logo_escala: 50, logo_altura: 3 }, 'tarta');
const baj = P.build({ forma: 'redonda', diametro: 100, altura: 30, patron: 'ninguno', desmoldeo: 0, paso: 1, logoMask: disco, logo_modo: 'bajorrelieve', logo_escala: 50, logo_altura: 3 }, 'tarta');
watertight(rel, 'logo relieve'); watertight(baj, 'logo bajorrelieve');
// disco de diámetro 0,8 * 50 mm = 40 mm: área 1257 mm2 x 3 mm = 3,77 ml
const espL = Math.PI * 20 * 20 * 3 / 1000;
if (Math.abs((rel.stats.volumen_ml - lis.stats.volumen_ml) - espL) / espL > 0.08) fail('volumen del relieve ' + (rel.stats.volumen_ml - lis.stats.volumen_ml) + ' vs ' + espL.toFixed(2));
if (Math.abs((lis.stats.volumen_ml - baj.stats.volumen_ml) - espL) / espL > 0.08) fail('volumen del bajorrelieve');
if (!(rel.stats.alto > lis.stats.alto + 2.5)) fail('el relieve no sube la altura');
// fuera de la pieza no cambia nada; con posición fuera del borde el volumen es el del liso
const fuera = P.build({ forma: 'redonda', diametro: 100, altura: 30, patron: 'ninguno', desmoldeo: 0, paso: 1, logoMask: disco, logo_x: 130, logo_escala: 20 }, 'tarta');
if (Math.abs(fuera.stats.volumen_ml - lis.stats.volumen_ml) > 0.01) fail('imagen fuera de la pieza');
// posición: mover la imagen 25 mm a la derecha mantiene el volumen (sigue dentro) y la altura máxima
const mov = P.build({ forma: 'redonda', diametro: 100, altura: 30, patron: 'ninguno', desmoldeo: 0, paso: 1, logoMask: disco, logo_x: 25, logo_escala: 30, logo_altura: 3 }, 'tarta');
const cen = P.build({ forma: 'redonda', diametro: 100, altura: 30, patron: 'ninguno', desmoldeo: 0, paso: 1, logoMask: disco, logo_x: 0, logo_escala: 30, logo_altura: 3 }, 'tarta');
if (Math.abs(mov.stats.volumen_ml - cen.stats.volumen_ml) / cen.stats.volumen_ml > 0.01) fail('mover la imagen cambia el volumen');
// invertir: el relieve pasa a ser el cuadrado menos el disco
const inv = P.build({ forma: 'redonda', diametro: 100, altura: 30, patron: 'ninguno', desmoldeo: 0, paso: 1, logoMask: disco, logo_invertir: true, logo_escala: 50, logo_altura: 3 }, 'tarta');
const esp2 = (50 * 50 - Math.PI * 20 * 20) * 3 / 1000;
if (Math.abs((inv.stats.volumen_ml - lis.stats.volumen_ml) - esp2) / esp2 > 0.1) fail('invertir ' + (inv.stats.volumen_ml - lis.stats.volumen_ml) + ' vs ' + esp2.toFixed(2));
// valores 0 se respetan (posición y rotación) y las máscaras inválidas se descartan
const n0 = P.norm({ logo_x: 0, logo_y: 0, logo_rot: 0 }); if (n0.logo_x !== 0 || n0.logo_y !== 0 || n0.logo_rot !== 0) fail('norm respeta 0');
if (P.norm({ logoMask: { w: 4, h: 4, data: [1] } }).logoMask !== null) fail('máscara inválida');
// logo con ángulo de desmoldeo y en todas las formas: estanco
for (const forma of P.formas) { const m = P.build({ forma, diametro: 80, altura: 25, patron: 'espiral', desmoldeo: 5, paso: 2, logoMask: disco, logo_escala: 40, logo_altura: 2 }, 'tarta'); watertight(m, 'logo ' + forma); if (signedVolume(m) <= 0) fail('logo normales ' + forma); }
// STL binario: cabecera + 50 bytes por triángulo
const m = P.build({ paso: 3 }, 'tarta'); const s = P.stl(m);
if (s.length !== 84 + m.stats.triangulos * 50) fail('tamaño STL');
// límites: valores absurdos se acotan
const n = P.norm({ diametro: 9999, brazos: -3, profundidad: 999, forma: 'xx' });
if (n.diametro !== 320 || n.brazos < 1 || n.forma !== 'redonda' || n.profundidad > n.altura) fail('norm');
console.log('ok');
// contorno de imagen: la silueta de la imagen da la forma; el lado mayor de la imagen mide «diámetro / lado»
{
  const mk = (w, h, f) => { const d = new Float32Array(w * h); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) d[y * w + x] = f(x, y) ? 1 : 0; return { w, h, data: d }; };
  const cuadro = mk(100, 100, (x, y) => x >= 25 && x < 75 && y >= 25 && y < 75); // cuadrado de 50 px en una imagen de 100 px
  const c1 = P.build({ forma: 'contorno', contornoMask: cuadro, diametro: 160, altura: 40, patron: 'ninguno', desmoldeo: 0, paso: 1 }, 'tarta');
  watertight(c1, 'contorno cuadrado');
  const esp1 = 80 * 80 * 40 / 1000; // 50 px × 1,6 mm/px = 80 mm de lado
  if (Math.abs(c1.stats.volumen_ml - esp1) / esp1 > 0.04) fail('volumen del contorno ' + c1.stats.volumen_ml + ' vs ' + esp1);
  if (Math.abs(c1.stats.medidas[0] - 80) > 2.5 || Math.abs(c1.stats.medidas[1] - 80) > 2.5) fail('medidas del contorno ' + c1.stats.medidas);
  // invertir: lo que era fondo pasa a ser la pieza (marco con agujero), también estanco
  const inv = P.build({ forma: 'contorno', contornoMask: cuadro, contorno_invertir: true, diametro: 60, altura: 10, patron: 'ninguno', paso: 1 }, 'tarta');
  watertight(inv, 'contorno invertido'); if (signedVolume(inv) <= 0) fail('normales contorno invertido');
  // corazón con relieve y desmoldeo, en tamaño bombón
  const corazon = mk(120, 110, (x, y) => { const u = (x - 60) / 50, v = (55 - y) / 50 + 0.25; return Math.pow(u * u + v * v - 1, 3) - u * u * v * v * v <= 0; });
  for (const patron of P.patrones) { const m = P.build({ forma: 'contorno', contornoMask: corazon, diametro: 30, altura: 14, patron, profundidad: 3, desmoldeo: 5 }, 'tarta'); watertight(m, 'corazón ' + patron); if (signedVolume(m) <= 0) fail('normales corazón'); if (m.stats.alto < 5) fail('corazón sin altura'); }
  const mo = P.build({ forma: 'contorno', contornoMask: corazon, diametro: 30, altura: 14, paso: 1 }, 'molde'); watertight(mo, 'molde corazón'); if (mo.stats.volumen_ml <= 0) fail('molde corazón sin cavidad');
  // imagen vacía o sin imagen: se comporta como redonda
  const r0 = P.build({ forma: 'redonda', patron: 'ninguno', paso: 2 }, 'tarta').stats.volumen_ml;
  const r1 = P.build({ forma: 'contorno', patron: 'ninguno', paso: 2 }, 'tarta').stats.volumen_ml;
  const r2 = P.build({ forma: 'contorno', contornoMask: mk(10, 10, () => false), patron: 'ninguno', paso: 2 }, 'tarta').stats.volumen_ml;
  if (r0 !== r1 || r0 !== r2) fail('contorno sin imagen debería ser redonda ' + r0 + ' ' + r1 + ' ' + r2);
}
// base lisa: el relieve (y el grabado de la imagen) nunca baja de la franja recta inferior
{
  for (const forma of ['redonda', 'cuadrada', 'cupula', 'rosco']) for (const patron of ['espiral', 'nautilus']) {
    const q = { forma, patron, altura: 40, profundidad: 35, base_lisa: 15, paso: 2 }, f = P.field(q), n = P.norm(q);
    if (n.profundidad > 25 + 1e-9) fail('profundidad no limitada por la base lisa: ' + n.profundidad);
    for (let x = -70; x <= 70; x += 3.5) for (let y = -70; y <= 70; y += 3.5) { const v = f(x, y); if (v > 0 && v < 15 - 1e-6) fail('relieve por debajo de la base lisa ' + forma + '/' + patron + ' ' + v); }
    const m = P.build(q, 'tarta'); watertight(m, 'base lisa ' + forma + '/' + patron); if (signedVolume(m) <= 0) fail('normales base lisa ' + forma);
  }
  const sin = P.build({ patron: 'espiral', profundidad: 30, altura: 40, paso: 2 }, 'tarta').stats.volumen_ml, con = P.build({ patron: 'espiral', profundidad: 30, altura: 40, base_lisa: 20, paso: 2 }, 'tarta').stats.volumen_ml;
  if (!(con > sin)) fail('la base lisa debería dejar más masa');
  if (P.norm({ altura: 10, base_lisa: 50 }).base_lisa !== 9) fail('base lisa limitada a la altura');
  // la cúpula se apoya sobre un cilindro recto de la altura de la base lisa
  const cu = P.field({ forma: 'cupula', patron: 'ninguno', diametro: 100, altura: 40, base_lisa: 10 }); if (Math.abs(cu(49.8, 0) - 10) > 3) fail("cúpula sin base recta " + cu(49.8, 0));
}
console.log('ok base lisa');
// contorno + relieve de la propia imagen: lo claro queda arriba y lo oscuro baja «relieve de la imagen» mm
{
  const w = 100, h = 100, mask = new Float32Array(w * h), gray = new Float32Array(w * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { mask[y * w + x] = (x - 50) ** 2 + (y - 50) ** 2 < 45 * 45 ? 1 : 0; gray[y * w + x] = x < 50 ? 1 : 0; }
  const q = { forma: 'contorno', contornoMask: { w, h, data: mask }, contornoGray: { w, h, data: gray }, diametro: 40, altura: 12, relieve_img_alto: 3, patron: 'ninguno', desmoldeo: 0 };
  const f = P.field(q);
  if (Math.abs(f(-10, 0) - 12) > 0.05) fail('lo claro debería estar a la altura total: ' + f(-10, 0));
  if (Math.abs(f(10, 0) - 9) > 0.05) fail('lo oscuro debería bajar 3 mm: ' + f(10, 0));
  const fi = P.field(Object.assign({}, q, { relieve_img_invertir: true })); if (Math.abs(fi(10, 0) - 12) > 0.05) fail('invertir relieve');
  const m = P.build(q, 'tarta'); watertight(m, 'contorno con imagen'); if (signedVolume(m) <= 0) fail('normales contorno con imagen');
  if (m.stats.paso > 40 / 240) fail('poco detalle para la imagen: paso ' + m.stats.paso);
  const fb = P.field(Object.assign({}, q, { relieve_img_alto: 20, base_lisa: 5 })); if (fb(10, 0) < 5 - 1e-6) fail('la imagen no respeta la base lisa');
}
console.log('ok relieve de imagen');
