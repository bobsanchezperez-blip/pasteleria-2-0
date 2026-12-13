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

# ---------- correcciones de la ilustración
# (a) quitar las caras laterales oscuras junto a las torres (franjas en perspectiva)
for xa, xb in ((134, 166), (531, 563)):
    reg = np.zeros_like(alpha); reg[290:462, xa:xb] = True
    strip = reg & alpha & (L < 120)
    strip = nd.binary_dilation(strip, iterations=1) & reg
    a[strip] = 0
alpha = a > 128
# (b) centrar cúpula y cuerpo de campanas sobre la base de cada torre
#     base izq. 24-143 (centro 83,5) · base der. 555-672 (centro 613,5)
img = np.dstack([r, g, b, a])
def shift_rows(y0_, y1_, x0_, x1_, d, taper=None):
    xs = np.arange(img.shape[1]).astype(float)
    disp = np.zeros_like(xs)
    m = (xs >= x0_) & (xs < x1_); disp[m] = d
    if taper:
        t0, t1 = taper
        lo, hi = min(t0, t1), max(t0, t1)
        mm = (xs >= lo) & (xs < hi)
        disp[mm] = d * (t1 - xs[mm]) / (t1 - t0)
    srcx = np.clip(xs - disp, 0, img.shape[1] - 1)
    for y in range(y0_, y1_):
        for c in range(4):
            img[y, :, c] = np.interp(srcx, np.arange(img.shape[1]), img[y, :, c])
shift_rows(140, 312, 0, 200, -15)                  # cúpula torre izquierda
shift_rows(312, 470, 0, 120, -4, taper=(120, 165)) # cuerpo alto torre izquierda
shift_rows(140, 312, 500, 700, +16)                # cúpula torre derecha
shift_rows(312, 470, 580, 700, +4, taper=(580, 535))
r, g, b, a = [img[..., i] for i in range(4)]
L = (r * 3 + g * 6 + b) / 10
alpha = a > 128
alpha = nd.binary_fill_holes(nd.binary_closing(alpha, iterations=1))  # el arco abierto queda como panel rehundido

# --- recorte con margen (px de la ilustración)
x0, x1, y0, y1 = 9 - 26, 687 + 26, 146 - 26, 832 + 26
MMPX = 46.0 / (687 - 9)            # fachada de 46 mm de ancho
SUB = 1                            # 1 muestra por píxel -> rejilla de ~0,068 mm
BASE = 3.0                         # grosor del bombón bajo el relieve (mm)
FACADE = 1.5                       # altura del muro sobre la base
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

# arco abierto del campanario central: panel rehundido (se ve el cielo)
sky = alpha & (a <= 128)
h[sky] = FACADE - REC - 0.2
h = np.maximum(h, 0.25)
# fuera del contorno: copiar el valor del borde para que el suavizado no baje los cantos
_, (iy, ix) = nd.distance_transform_edt(~alpha, return_indices=True)
h = h[iy, ix]

# recorte con margen (padding si se sale de la imagen)
pad = 30
H = np.pad(h, pad, mode='edge'); M = np.pad(alpha, pad)
H = H[y0 + pad:y1 + pad, x0 + pad:x1 + pad]; M = M[y0 + pad:y1 + pad, x0 + pad:x1 + pad]
H = nd.gaussian_filter(H, 0.5)
H = np.flipud(H); M = np.flipud(nd.binary_dilation(M, iterations=1))  # engrosa cruces y remates finos
ny, nx = H.shape
R = MMPX
W, Hh = (nx - 1) * R, (ny - 1) * R
Z = BASE + H
X, Y = np.meshgrid(np.arange(nx) * R, np.arange(ny) * R)
# celdas dentro del contorno (las 4 esquinas dentro) y sin contactos solo por vértice
C = M[:-1, :-1] & M[:-1, 1:] & M[1:, :-1] & M[1:, 1:]
lab, nlab = nd.label(C); sizes = nd.sum(C, lab, range(1, nlab + 1)); C = lab == (1 + int(np.argmax(sizes)))
for _ in range(50):
    a1 = C[:-1, :-1] & C[1:, 1:] & ~C[:-1, 1:] & ~C[1:, :-1]
    a2 = C[:-1, 1:] & C[1:, :-1] & ~C[:-1, :-1] & ~C[1:, 1:]
    if not (a1.any() or a2.any()): break
    yy_, xx_ = np.where(a1); C[yy_, xx_ + 1] = True
    yy_, xx_ = np.where(a2); C[yy_, xx_] = True
idx = np.arange(nx * ny).reshape(ny, nx); off = nx * ny
P = np.vstack([np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1),
               np.stack([X.ravel(), Y.ravel(), np.zeros(nx * ny)], 1)])
cy, cx = np.where(C)
a_ = idx[cy, cx]; b_ = idx[cy, cx + 1]; c_ = idx[cy + 1, cx + 1]; d_ = idx[cy + 1, cx]
F = [np.stack([a_, b_, c_], 1), np.stack([a_, c_, d_], 1),
     np.stack([a_ + off, c_ + off, b_ + off], 1), np.stack([a_ + off, d_ + off, c_ + off], 1)]
Cp = np.pad(C, 1)
def wall(e0, e1):  # arista e0->e1 con el interior a la izquierda (vista desde arriba)
    return [np.stack([e1, e1 + off, e0 + off], 1), np.stack([e1, e0 + off, e0], 1)]
inside = Cp[1:-1, 1:-1]
m = inside & ~Cp[:-2, 1:-1]; yy_, xx_ = np.where(m); F += wall(idx[yy_, xx_ + 1], idx[yy_, xx_])          # borde inferior
m = inside & ~Cp[2:, 1:-1];  yy_, xx_ = np.where(m); F += wall(idx[yy_ + 1, xx_], idx[yy_ + 1, xx_ + 1])  # borde superior
m = inside & ~Cp[1:-1, :-2]; yy_, xx_ = np.where(m); F += wall(idx[yy_, xx_], idx[yy_ + 1, xx_])          # borde izquierdo
m = inside & ~Cp[1:-1, 2:];  yy_, xx_ = np.where(m); F += wall(idx[yy_ + 1, xx_ + 1], idx[yy_, xx_ + 1])  # borde derecho
F = np.vstack(F)
used = np.unique(F); remap = -np.ones(len(P), int); remap[used] = np.arange(len(used))
P = P[used]; F = remap[F]
P[:, 0] -= P[:, 0].min(); P[:, 1] -= P[:, 1].min()
t = P[F].astype(np.float32); n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
rec = np.zeros(len(F), dtype=[('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])
rec['n'] = n; rec['v'] = t
with open(out_stl, 'wb') as f:
    f.write(b'Catedral de Santa Ana (Las Palmas) - bombon con contorno'.ljust(80, b' '))
    f.write(struct.pack('<I', len(F))); f.write(rec.tobytes())
W, Hh = P[:, 0].max(), P[:, 1].max()
Cv = np.zeros_like(M); Cv[:-1, :-1] |= C; Cv[1:, 1:] |= C; Cv[:-1, 1:] |= C; Cv[1:, :-1] |= C
Z = np.where(Cv, Z, np.nan)

# ---------- render de comprobación
Zf = np.nan_to_num(Z, nan=0.0)
gy, gx = np.gradient(Zf, R)
Lg = np.array([-0.5, 0.6, 0.62]); Lg /= np.linalg.norm(Lg)
nn = np.dstack([-gx, -gy, np.ones_like(Z)]); nn /= np.linalg.norm(nn, axis=2, keepdims=True)
s = np.clip(nn @ Lg, 0, 1) * 0.7 + 0.3
ao = np.clip(1 - (nd.gaussian_filter(Zf, 6) - Zf) * 0.6, 0.55, 1)
rgb = np.clip(np.array([0x6a, 0x3e, 0x24]) / 255 * (s * ao)[..., None] * 1.6, 0, 1)
rgb[np.isnan(Z)] = [0.93, 0.91, 0.88]
Image.fromarray((rgb * 255).astype(np.uint8)).transpose(Image.FLIP_TOP_BOTTOM).save(out_png)
vol = (np.nansum(Z) * R * R) / 1000.0
print(f"{W:.1f} x {Hh:.1f} x {np.nanmax(Z):.2f} mm, {len(F)} triángulos, ~{vol*1.3:.0f} g de chocolate")
