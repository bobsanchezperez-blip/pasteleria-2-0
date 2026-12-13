"""Bombón en relieve de la fachada de la Catedral de Santa Ana (Las Palmas de Gran Canaria).
Se genera a partir de la ilustración vectorial (PNG con fondo transparente).
Puertas y ventanas en BAJO RELIEVE (hundidas respecto al muro).
Uso: python catedral_generador.py ilustracion.png salida.stl render.png
"""
import sys, struct
import numpy as np
from PIL import Image
from scipy import ndimage as nd

src, out_stl, out_png = sys.argv[1], sys.argv[2], sys.argv[3]
im = np.array(Image.open(src).convert('RGBA')).astype(float)
r, g, b, a = [im[..., i] for i in range(4)]
L = (r * 3 + g * 6 + b) / 10
alpha = a > 128

# --- recorte con margen (px de la ilustración)
x0, x1, y0, y1 = 9 - 26, 687 + 26, 146 - 26, 832 + 26
MMPX = 46.0 / (687 - 9)            # fachada de 46 mm de ancho
SUB = 1                            # 1 muestra por píxel -> rejilla de ~0,068 mm
BASE = 3.0                         # placa de chocolate (mm)
FACADE = 1.5                       # altura del muro sobre el fondo
REC = 0.8                          # profundidad del bajo relieve de puertas y ventanas

def box(m, xa, ya, xb, yb):
    m[ya:yb, xa:xb] = True

# ---------- altura del muro a partir del tono (claro = adelantado, oscuro = metido)
Ls = nd.median_filter(L, 3)
h = FACADE + np.clip((Ls - 165) * 0.012, -0.75, 0.35)
# líneas de contorno: surco fino
line = (L < Ls - 25) | (L < 70)
h[line] -= 0.18
# caras laterales en sombra de las torres (marrón oscuro): planos retranqueados
side = (r - b > 45) & (L < 100) & alpha
side = nd.binary_opening(side, iterations=1)
h[side] = FACADE - 0.9

# ---------- huecos: puertas y ventanas en bajo relieve
openings = np.zeros_like(alpha)
doors = [(200, 747, 242, 826), (320, 736, 378, 826), (458, 747, 499, 826)]
wins = [(71, 724, 91, 765), (606, 724, 627, 765),      # planta baja laterales
        (76, 539, 97, 580), (601, 539, 622, 580),      # primer cuerpo laterales
        (77, 445, 100, 458), (599, 415, 620, 457),     # torres
        (78, 376, 103, 389), (86, 259, 106, 298), (592, 258, 613, 310),
        (88, 177, 111, 200), (587, 177, 609, 200)]     # linternas
for xa, ya, xb, yb in doors + wins:
    box(openings, xa, ya, xb, yb)
# ventanas de celosía (arco de medio punto) y óculo de la torre derecha
lat = np.zeros_like(alpha)
for xa, ya, xb, yb in [(203, 538, 236, 614), (461, 538, 496, 614)]:
    sub = np.zeros_like(alpha); box(sub, xa, ya, xb, yb)
    lat |= sub & (L > 150)
lat = nd.binary_closing(lat, iterations=2) & alpha
openings |= lat
yy, xx = np.mgrid[0:L.shape[0], 0:L.shape[1]]
ocu = ((xx - 609.5) ** 2 + (yy - 384.5) ** 2) < 9.5 ** 2
openings |= ocu
# rosetón: se hunden los vidrios (gris azulado), la tracería queda en piedra
rose = ((xx - 349) ** 2 + (yy - 548) ** 2) < 41 ** 2
glass = rose & (b > r + 3) & (L < 150)
glass = nd.binary_closing(glass, iterations=1)

# dentro del hueco: fondo hundido + carpintería / rejería en relieve suave
hole = openings & alpha
loc = nd.uniform_filter(L, 9)
detail = np.clip((L - loc) * 0.01, -0.12, 0.18)   # cuarterones, peinazos, rejas
h[hole] = FACADE - REC + detail[hole] + 0.12
# puertas: más hondas que el fondo del arco que las rodea
dm = np.zeros_like(alpha)
for xa, ya, xb, yb in doors: box(dm, xa, ya, xb, yb)
h[dm] = 0.35 + detail[dm] * 1.3
dedge = dm & ~nd.binary_erosion(dm, iterations=2)
h[dedge] = 0.7
# marco hundido un escalón: borde del hueco algo más alto que el fondo
edge = hole & ~nd.binary_erosion(hole, iterations=2)
h[edge] = FACADE - REC * 0.45
h[glass] = FACADE - REC
h[lat & (L < 181)] = FACADE - REC + 0.35       # celosía (dibujo) sobre el fondo hundido

# arco abierto del campanario central: se ve el cielo -> fondo de la placa
h[~alpha] = 0.0
h = np.where(alpha, np.maximum(h, 0.25), 0.0)

# recorte con margen (padding si se sale de la imagen)
pad = 30
H = np.pad(h, pad)
H = H[y0 + pad:y1 + pad, x0 + pad:x1 + pad]
H = nd.zoom(H, SUB, order=1)
H = nd.gaussian_filter(H, 0.5)
ny, nx = H.shape
R = MMPX / SUB
W, Hh = (nx - 1) * R, (ny - 1) * R
Z = BASE + np.flipud(H)
Z[:, 0] = Z[:, -1] = Z[0, :] = Z[-1, :] = BASE
X, Y = np.meshgrid(np.arange(nx) * R, np.arange(ny) * R)

idx = np.arange(nx * ny).reshape(ny, nx); off = nx * ny
P = np.vstack([np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1),
               np.stack([X.ravel(), Y.ravel(), np.zeros(nx * ny)], 1)])
a_ = idx[:-1, :-1].ravel(); b_ = idx[:-1, 1:].ravel(); c_ = idx[1:, 1:].ravel(); d_ = idx[1:, :-1].ravel()
F = [np.stack([a_, b_, c_], 1), np.stack([a_, c_, d_], 1),
     np.stack([a_ + off, c_ + off, b_ + off], 1), np.stack([a_ + off, d_ + off, c_ + off], 1)]
def side_(e):
    e0, e1 = e[:-1], e[1:]
    return [np.stack([e0, e0 + off, e1 + off], 1), np.stack([e0, e1 + off, e1], 1)]
F += side_(idx[0, :]) + side_(idx[:, -1]) + side_(idx[-1, ::-1]) + side_(idx[::-1, 0])
F = np.vstack(F)
t = P[F].astype(np.float32); n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
rec = np.zeros(len(F), dtype=[('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])
rec['n'] = n; rec['v'] = t
with open(out_stl, 'wb') as f:
    f.write(b'Catedral de Santa Ana (Las Palmas) - fachada en relieve'.ljust(80, b' '))
    f.write(struct.pack('<I', len(F))); f.write(rec.tobytes())

# ---------- render de comprobación
gy, gx = np.gradient(Z, R)
Lg = np.array([-0.5, 0.6, 0.62]); Lg /= np.linalg.norm(Lg)
nn = np.dstack([-gx, -gy, np.ones_like(Z)]); nn /= np.linalg.norm(nn, axis=2, keepdims=True)
s = np.clip(nn @ Lg, 0, 1) * 0.7 + 0.3
ao = np.clip(1 - (nd.gaussian_filter(Z, 6) - Z) * 0.6, 0.55, 1)
rgb = np.clip(np.array([0x6a, 0x3e, 0x24]) / 255 * (s * ao)[..., None] * 1.6, 0, 1)
Image.fromarray((rgb * 255).astype(np.uint8)).transpose(Image.FLIP_TOP_BOTTOM).save(out_png)
vol = ((Z.sum() - BASE * 0) * R * R) / 1000.0
print(f'{W:.1f} x {Hh:.1f} x {Z.max():.2f} mm, {len(F)} triángulos, ~{vol*1.3:.0f} g de chocolate')
