"""Tableta de chocolate con la foto del patio canario en relieve y bajorrelieve.
Uso: python tableta_patio.py foto.jpg salida.stl render.png"""
import sys, struct, numpy as np, cv2
from PIL import Image
src, out_stl, out_png = sys.argv[1:4]
I = np.asarray(Image.open(src).convert('RGB')).astype(np.float32) / 255
H, W = I.shape[:2]
L = cv2.cvtColor(I, cv2.COLOR_RGB2LAB)[..., 0] / 100.0
g = lambda x, s: cv2.GaussianBlur(x, (0, 0), s)
def poly(pts):
    m = np.zeros((H, W), np.uint8); cv2.fillPoly(m, [np.array(pts, np.int32)], 1); return m.astype(bool)
def rect(x0, y0, x1, y1): return poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
def ell(cx, cy, rx, ry):
    m = np.zeros((H, W), np.uint8); cv2.ellipse(m, (cx, cy), (rx, ry), 0, 0, 360, 1, -1); return m.astype(bool)
lab = cv2.cvtColor((I * 255).astype(np.uint8), cv2.COLOR_RGB2LAB).astype(np.float32)
bch = lab[..., 2] - 128; ach = lab[..., 1] - 128
tex = g(np.abs(cv2.Laplacian(g(L, 1.0), cv2.CV_32F)), 5); tex = tex / np.percentile(tex, 97)
# ---------- profundidad por planos (0 = fondo hundido, 1 = lo más cercano)
D = np.full((H, W), 0.0, np.float32)
D[:] = 0.0                                                        # pared y techo del fondo (bajorrelieve)
ceil = rect(0, 0, W, 140); D[ceil] = 0.15                         # techo de vigas de arriba
for x in range(60, W, 62):                                        # viguetas del techo alto
    D[rect(x, 20, x + 14, 140) & ceil] = 0.32
D[rect(60, 95, W, 150)] = 0.45                                    # viga madre superior
D[rect(60, 190, W, 245) & (L < 0.35)] = 0.2                       # viguetas bajo la galería (sombra)
D[rect(55, 375, W, 505)] = 0.48                                   # antepecho de la galería
for x0 in range(440, W, 26): D[rect(x0, 383, x0 + 9, 430)] = 0.56  # balaustres
D[rect(55, 375, W, 392)] = 0.6                                    # pasamanos
D[rect(55, 495, W, 575)] = 0.52                                   # viga de la galería y zapatas
for x in range(150, W, 62): D[rect(x, 505, x + 14, 575)] = 0.58
cols = [(232, 255), (478, 503), (725, 752)]
for xa, xb in cols:                                               # pies derechos con zapatas
    D[rect(xa, 140, xb, 380)] = 0.62; D[rect(xa - 30, 128, xb + 30, 160)] = 0.6
    D[rect(xa, 575, xb, 960 if xa == 478 else (880 if xa == 725 else 760))] = 0.66
    D[rect(xa - 30, 560, xb + 30, 600)] = 0.62
stairs = poly([(70, 585), (250, 585), (640, 870), (640, 935), (470, 935), (200, 760), (60, 700)])
D[stairs] = np.maximum(D[stairs], 0.36)
for k in range(14):                                               # peldaños
    x0 = 230 + k * 30; y0 = 700 + k * 17
    D[rect(x0, y0, x0 + 40, y0 + 8) & stairs] = 0.44
rail = poly([(255, 630), (395, 630), (640, 820), (640, 845), (395, 655), (255, 655)])
D[rail] = 0.5
for k in range(13): D[rect(270 + k * 28, 640 + max(0, k - 5) * 18, 276 + k * 28, 760 + max(0, k - 5) * 22) & stairs] = 0.5
door = rect(705, 645, 830, 930); D[door] = 0.12                   # puerta del fondo (más honda)
D[rect(720, 665, 815, 920)] = 0.05
# suelo: se acerca hacia abajo
floor = rect(0, 930, W, H)
yy, xx = np.mgrid[0:H, 0:W]
D[floor] = (0.22 + 0.35 * (yy[floor] - 930) / (H - 930))
rug = ell(655, 1135, 290, 150); D[rug] = D[rug] + 0.06
# objetos cercanos
lamp = ell(355, 410, 88, 95) | poly([(268, 400), (442, 400), (445, 540), (268, 540)])
D[lamp] = 0.78
wick = (bch > 14) & (ach > -6) & (L > 0.42) & rect(530, 760, W, 1100)
wick = cv2.morphologyEx(wick.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7))).astype(bool)
D[wick] = 0.8
stools = ell(574, 1035, 36, 50) | ell(632, 1063, 37, 55)
D[stools] = 0.74
foliage = (tex > 0.45) & (rect(0, 0, 400, 1000) | rect(600, 690, W, 1150) | rect(0, 330, 360, 960))
foliage = cv2.morphologyEx(foliage.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9)))
nlab, lab_, st, _ = cv2.connectedComponentsWithStats(foliage, 8)
foliage = np.isin(lab_, [i for i in range(1, nlab) if st[i, cv2.CC_STAT_AREA] > 600]) & ~lamp   # sin manchas sueltas
D[foliage] = np.maximum(D[foliage], 0.82)
trunk = poly([(10, 540), (40, 540), (48, 1100), (18, 1100)]); D[trunk] = 0.9
sofa = poly([(0, 965), (120, 960), (250, 985), (330, 1010), (420, 1050), (450, 1120), (452, 1358), (0, 1358)])
dsofa = cv2.distanceTransform(sofa.astype(np.uint8), cv2.DIST_L2, 5)
D[sofa] = 0.78 + 0.22 * np.clip(dsofa[sofa] / 60, 0, 1) ** 0.5   # sofá abombado
seat = poly([(0, 1080), (200, 1060), (380, 1120), (420, 1200), (420, 1358), (0, 1358)])
D[seat & sofa] -= 0.08
D = g(D, 1.6)
# ---------- modelado fino a partir de la luz de la foto (como foto_a_relieve.py)
Ih = L - g(L, 30); lx, ly = -0.35, -1.0; n_ = np.hypot(lx, ly); lx, ly = lx / n_, ly / n_
p = -Ih * lx; q = -Ih * ly
fy = np.fft.fftfreq(H)[:, None] * 2 * np.pi; fx = np.fft.fftfreq(W)[None, :] * 2 * np.pi
den = fx ** 2 + fy ** 2; den[0, 0] = 1
Z = (-1j * fx * np.fft.fft2(p) - 1j * fy * np.fft.fft2(q)) / den; Z[0, 0] = 0
sfs = np.real(np.fft.ifft2(Z)); sfs = sfs - g(sfs, 25)
det = L - g(L, 3)
def nz(a):
    lo, hi = np.percentile(a, 1), np.percentile(a, 99.5); return np.clip((a - lo) / (hi - lo), 0, 1) - 0.5
h = 0.78 * D + 0.22 * nz(sfs) * (0.6 + 0.6 * D) + 0.14 * nz(det) * (0.5 + D)
h = g(h, 0.7)
# ---------- tableta: 40,4 x 60 mm, 12 mm de grosor, marco a cota 0
TH = 60.0; TW = round(70.0 * TH / 104.0, 1); FR = round(3.0 * TH / 104.0, 2)   # misma proporción que la de 70 x 104
TOTAL = 12.0
LOW, HIGH = -0.9, 2.3                                   # bajorrelieve hasta -0,9 mm y relieve hasta +2,3 mm
RES = 0.08
BASE = TOTAL - HIGH                                   # grosor total 12 mm en lo más alto
nx, ny = int(TW / RES) + 1, int(TH / RES) + 1
pw, ph = TW - 2 * FR, TH - 2 * FR
img = cv2.resize(h, (int(pw / RES), int(ph / RES)), interpolation=cv2.INTER_AREA)
lo, hi = np.percentile(img, 0.5), np.percentile(img, 99.7)
img = np.clip((img - lo) / (hi - lo), 0, 1)
rel = LOW + (HIGH - LOW) * img
Hm = np.zeros((ny, nx), np.float32)
i0 = int(FR / RES); Hm[i0:i0 + rel.shape[0], i0:i0 + rel.shape[1]] = rel[::-1]   # fila 0 = abajo
# marco: moldura con chaflán interior y borde exterior redondeado
fr = np.zeros_like(Hm, bool); fr[:i0, :] = fr[-i0 - 1:, :] = True; fr[:, :i0] = fr[:, -i0 - 1:] = True
dist = cv2.distanceTransform((~fr).astype(np.uint8), cv2.DIST_L2, 5) * RES
Hm[fr] = 0.9
inner = (~fr) & (dist < 0.6); Hm[inner] = np.maximum(Hm[inner], 0.9 - dist[inner] * 1.5)
Z = BASE + Hm
Z[0, :] = Z[-1, :] = Z[:, 0] = Z[:, -1] = BASE
X, Y = np.meshgrid(np.arange(nx) * RES, np.arange(ny) * RES)
idx = np.arange(nx * ny).reshape(ny, nx); off = nx * ny
P = np.vstack([np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1), np.stack([X.ravel(), Y.ravel(), np.zeros(nx * ny)], 1)])
a_ = idx[:-1, :-1].ravel(); b_ = idx[:-1, 1:].ravel(); c_ = idx[1:, 1:].ravel(); d_ = idx[1:, :-1].ravel()
F = [np.stack([a_, b_, c_], 1), np.stack([a_, c_, d_], 1), np.stack([a_ + off, c_ + off, b_ + off], 1), np.stack([a_ + off, d_ + off, c_ + off], 1)]
def side(e): e0, e1 = e[:-1], e[1:]; return [np.stack([e0, e0 + off, e1 + off], 1), np.stack([e0, e1 + off, e1], 1)]
F += side(idx[0, :]) + side(idx[:, -1]) + side(idx[-1, ::-1]) + side(idx[::-1, 0]); F = np.vstack(F)
t = P[F].astype(np.float32); nn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
rec = np.zeros(len(F), dtype=[('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]); rec['n'] = nn; rec['v'] = t
with open(out_stl, 'wb') as f:
    f.write(b'Tableta patio canario - relieve y bajorrelieve'.ljust(80, b' ')); f.write(struct.pack('<I', len(F))); f.write(rec.tobytes())
gy, gx = np.gradient(Z, RES); l = np.array([-0.35, 0.9, 0.9]); l /= np.linalg.norm(l)
nr = np.dstack([-gx, -gy, np.ones_like(Z)]); nr /= np.linalg.norm(nr, axis=2, keepdims=True)
s = np.clip(nr @ l, 0, 1); ao = np.clip(1 - (g(Z, 8) - Z) * 0.35, 0.5, 1)
rgb = np.clip(np.array([0.42, 0.24, 0.14]) * (0.25 + 1.05 * s * ao)[..., None] * 1.35, 0, 1)
Image.fromarray((rgb[::-1] * 255).astype(np.uint8)).save(out_png)
cv2.imwrite('profundidad.png', (np.clip(D, 0, 1) * 255).astype(np.uint8))
vol = (Z.sum() * RES * RES) / 1000
print(f'{TW} x {TH} x {Z.max():.2f} mm · {len(F)} triángulos · ~{vol * 1.3:.0f} g')
