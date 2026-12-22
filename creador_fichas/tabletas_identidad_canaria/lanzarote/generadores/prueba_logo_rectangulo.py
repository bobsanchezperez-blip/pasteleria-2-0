"""Pieza de PRUEBA de termoformado: solo el rectángulo del logo (las 2 onzas, 51 x 25,5 mm) sobre una placa pequeña.
Sirve para probar cómo copia la lámina el logo sin imprimir la tableta entera.
- Bloque de 51 x 25,5 mm con desmoldeo de 6°, a la altura de la tableta, con el logo en relieve encima.
- Respiraderos de 0,6 mm en los huecos cerrados de las letras (a, b, o, e…) para que el vacío meta la lámina dentro.
Uso: python prueba_logo_rectangulo.py logo.png salida.stl [solo_arriba] [relieve_mm]
  solo_arriba = 1 → usa solo la línea grande del logo (p. ej. «saborea» sin «TASTINGLANZAROTE»)"""
import sys, numpy as np, cv2, trimesh, manifold3d as m3
from scipy import ndimage as nd
logo, out = sys.argv[1], sys.argv[2]
solo = len(sys.argv) > 3 and sys.argv[3] == '1'
REL = float(sys.argv[4]) if len(sys.argv) > 4 else 1.2
sys.argv = ['x', '/tmp/_x']
exec(open('master_doble_modular.py').read().split('# ------------------------------------------------------------------ máster (base)')[0])

RES2 = 0.05
BW, BD = 2 * CELL, CELL            # rectángulo del logo (2 onzas)
MARGEN, BLOQUE, PLACA = 10.0, 4.0, 3.0
TOP = PLACA + BLOQUE               # cara superior del bloque (sin relieve)
INSET = 2.0                        # margen del logo dentro del rectángulo

im = cv2.imread(logo); g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY); hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
ink = ((g < 110) | ((hsv[..., 1] > 80) & (hsv[..., 2] < 230))).astype(np.uint8)
rows = np.where(ink.sum(1) > 0)[0]
if solo:                                                # corta por el primer hueco horizontal
    gaps = [(a, b) for a, b in zip(rows[:-1], rows[1:]) if b - a > 5]
    ink[gaps[0][0] + 1:] = 0
ys, xs = np.where(ink); ink = ink[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
h, w = ink.shape
s = min((BW - 2 * INSET) / w, (BD - 2 * INSET) / h)    # mm por píxel del logo
lw, lh = w * s, h * s
print(f'logo {lw:.1f} x {lh:.1f} mm')

Wp, Dp = BW + 2 * MARGEN, BD + 2 * MARGEN
nx, ny = int(round(Wp / RES2)) + 1, int(round(Dp / RES2)) + 1
X, Y = np.meshgrid(np.arange(nx) * RES2, np.arange(ny) * RES2)
bx0, by0 = MARGEN, MARGEN
slope = 1 / np.tan(np.radians(DRAFT))
dx = np.maximum(np.maximum(bx0 - X, X - (bx0 + BW)), 0); dy = np.maximum(np.maximum(by0 - Y, Y - (by0 + BD)), 0)
d = np.hypot(dx, dy)
Z = np.where(d <= 0, TOP, np.clip(TOP - slope * d, PLACA, None))
edge = np.minimum.reduce([X, Wp - X, Y, Dp - Y]); Z = np.minimum(Z, np.where(d > 0, np.minimum(PLACA, 2 + edge), Z))
# logo en la cara superior (imagen con Y hacia abajo → invertir)
lx0, ly0 = bx0 + (BW - lw) / 2, by0 + (BD - lh) / 2
u = ((X - lx0) / s); v = (h - 1) - ((Y - ly0) / s)
inside = (u >= 0) & (u < w - 1) & (v >= 0) & (v < h - 1)
L = np.zeros_like(Z)
L[inside] = nd.map_coordinates(ink.astype(np.float32), [v[inside], u[inside]], order=1)
L = cv2.GaussianBlur(L.astype(np.float32), (0, 0), 0.06 / RES2)   # canto suavemente redondeado
L = np.clip((L - 0.5) * 3 + 0.5, 0, 1)
Z = Z + REL * L * (d <= 0)
pieza = mesh_from_grid(X, Y, Z.astype(np.float32), 400000, '/tmp/_prueba_logo')
M = to_man(pieza)
# respiraderos: huecos cerrados de las letras + pie del bloque
lab, n = nd.label(L < 0.5)
outside = set(np.unique(lab[~inside | (d > 0)])) | {0}
holes = []
for k in range(1, n + 1):
    if k in outside: continue
    m = lab == k
    if m.sum() * RES2 * RES2 < 0.4: continue             # hueco demasiado pequeño para un agujero
    dist = nd.distance_transform_edt(m)
    iy, ix = np.unravel_index(np.argmax(dist), dist.shape)
    # solo huecos holgados: en letras finas el agujero dejaría paredes de décimas de mm
    if dist[iy, ix] * RES2 >= 0.9: holes.append(cyl(X[iy, ix], Y[iy, ix], 0.3, -1, 30, 20))
for x, y in [(bx0 - 1.1, by0 + BD / 2), (bx0 + BW + 1.1, by0 + BD / 2), (bx0 + BW / 2, by0 - 1.1), (bx0 + BW / 2, by0 + BD + 1.1),
             (bx0 + BW / 4, by0 - 1.1), (bx0 + 3 * BW / 4, by0 + BD + 1.1)]:
    holes.append(cyl(x, y, VENT / 2, -1, 30, 20))
print('respiraderos en letras', len(holes) - 6)
M = M - m3.Manifold.batch_boolean(holes, m3.OpType.Add)
r = from_man(M); r.export(out)
print(f'{r.extents[0]:.1f} x {r.extents[1]:.1f} x {r.extents[2]:.2f} mm · {len(r.faces)} tri · cerrado={r.is_watertight}')
gy, gx = np.gradient(Z, RES2); n_ = np.dstack([-gx, -gy, np.ones_like(Z)]); n_ /= np.linalg.norm(n_, axis=2, keepdims=True)
lz = np.array([-0.5, 0.5, 0.7]); lz /= np.linalg.norm(lz); sh = np.clip(n_ @ lz, 0, 1)
img = (np.array([0.42, 0.27, 0.19]) * (0.35 + 0.9 * sh)[..., None]).clip(0, 1)[::-1]
for hc in holes[:-6]:
    pass
cv2.imwrite(out.replace('.stl', '_vista.png'), (img[..., ::-1] * 255).astype(np.uint8))
