"""Bombón «La Geria» (Lanzarote): picón negro con hoyos en embudo, zocos de piedra seca en semicírculo
abiertos a sotavento, una cepa en cada hoyo, cono volcánico al fondo y una bodega blanca.
Mapa de alturas sobre placa de esquinas redondeadas (sin contrasalidas: desmolda bien).
Uso: python la_geria_gen.py salida.stl render.png"""
import sys, struct, numpy as np, cv2
from scipy import ndimage as nd
from PIL import Image
rng = np.random.default_rng(11)
W, D, RES, BASE = 44.0, 32.0, 0.05, 3.2                 # ancho, fondo (mm), rejilla, placa
nx, ny = int(W / RES) + 1, int(D / RES) + 1
X, Y = np.meshgrid(np.arange(nx) * RES, np.arange(ny) * RES)   # Y = 0 delante, Y = D al fondo
H = np.zeros((ny, nx), np.float32)
G = 1.3                                                # cota del picón sobre la placa
# --- terreno de picón con suaves ondulaciones que suben hacia el volcán
H += G + 0.35 * np.sin(X * 0.21 + 0.8) * np.sin(Y * 0.17) + 0.04 * Y
# --- volcán al fondo (cono de flancos cóncavos, cráter somero, cárcavas radiales)
def cone(cx, cy, r, h, crater=0.0):
    d = np.hypot(X - cx, (Y - cy) * 1.15); t = np.clip(1 - d / r, 0, 1)
    z = h * t ** 1.55
    a = np.arctan2(Y - cy, X - cx)
    z *= 1 + 0.035 * np.sin(a * 23 + 2.5 * np.sin(a * 5) + 1.5 * np.sin(d * 0.9)) * t * (1 - t) * 4   # cárcavas
    if crater: z -= crater * np.clip(1 - d / (r * 0.16), 0, 1) ** 2
    return z
H = np.maximum(H, H + cone(28.5, 35.5, 17.0, 10.5, crater=1.0))
H = np.maximum(H, H + cone(6.0, 36.0, 11.0, 5.2))            # loma secundaria a la izquierda
# --- hoyos con zoco y cepa: filas al tresbolillo, más pequeños hacia el fondo (perspectiva)
hoy = []
y = 3.8; row = 0
while y < 24:
    s = 1.0 - 0.32 * (y / 24)                                 # escala por profundidad
    R = 2.35 * s; step = 2 * R + 2.3 * s
    x = 3.6 + (step / 2 if row % 2 else 0) + rng.uniform(-0.3, 0.3)
    while x < W - 3.2:
        vz = cone(28.5, 35.5, 17.0, 10.5)[int(y / RES), int(x / RES)]
        if vz < 1.2: hoy.append((x + rng.uniform(-0.25, 0.25), y + rng.uniform(-0.2, 0.2), R * rng.uniform(0.92, 1.06)))
        x += step
    y += step * 0.82; row += 1
stones = np.zeros_like(H)
for cx, cy, R in hoy:
    d = np.hypot(X - cx, Y - cy)
    pit = 1.2 * (R / 2.35) * np.clip(1 - (d / R) ** 2, 0, 1) ** 1.2      # embudo
    H -= pit
    # zoco: arco de ~210° hacia el fondo (barlovento), abierto hacia delante
    a = np.arctan2(Y - cy, X - cx); open_ = np.abs(np.angle(np.exp(1j * (a + np.pi / 2)))) < np.radians(70)
    sc = R / 2.35; rw = R + 0.55 * sc; half = 0.42 * sc            # muro fuera del embudo, de sección redondeada
    ring = np.abs(d - rw) < half
    wall = ring & ~open_
    hw = 1.25 * sc * np.sqrt(np.clip(1 - ((d - rw) / half) ** 2, 0, 1))
    ends = np.clip((np.abs(np.angle(np.exp(1j * (a + np.pi / 2)))) - np.radians(70)) / np.radians(25), 0, 1) ** 0.6
    H = np.where(wall, np.maximum(H, H + hw * ends), H)
    stones = np.where(wall, 1, stones)
    # cepa: mata baja de hojas en el fondo del hoyo
    floor = G - 1.2 * sc
    for k in range(13):                                       # hojas de la parra extendidas por el hoyo
        ang = rng.uniform(0, 2 * np.pi); rr = rng.uniform(0, 1.0) * sc
        bx, by = cx + rr * np.cos(ang), cy + rr * np.sin(ang)
        br = rng.uniform(0.38, 0.62) * sc
        q = 1 - ((X - bx) ** 2 + (Y - by) ** 2) / br ** 2
        top = floor + (0.95 - 0.35 * rr / sc) * sc + br * 0.8 * np.sqrt(np.clip(q, 0, 1))
        H = np.where(q > 0, np.maximum(H, top), H)
# --- piedras del zoco: bloques de basalto (celdas de Voronoi en relieve)
pts = rng.uniform([0, 0], [W, D], (9000, 2))  # ~0,4 mm por piedra
from scipy.spatial import cKDTree
tr = cKDTree(pts); dd, ii = tr.query(np.c_[X.ravel(), Y.ravel()], k=2)
edge = (dd[:, 1] - dd[:, 0]).reshape(H.shape)
blk = np.clip(edge / 0.10, 0, 1) ** 0.6 * (0.18 + 0.12 * rng.random(9000)[ii[:, 0]].reshape(H.shape))
H += stones * (blk - 0.12)
# --- grano del picón (lapilli)
gr = rng.random(H.shape).astype(np.float32); gr = cv2.GaussianBlur(gr, (0, 0), 1.0); gr = (gr - gr.mean()) / gr.std()
H += 0.022 * gr * (1 - stones)
# --- bodega blanca con muros encalados al pie del volcán
bx0, by0, bw, bd, bh = 12.0, 26.2, 4.2, 2.4, 1.6
house = (X > bx0) & (X < bx0 + bw) & (Y > by0) & (Y < by0 + bd)
base_h = H[house].max()
H[house] = base_h + bh
H[(X > bx0 + 0.25) & (X < bx0 + bw - 0.25) & (Y > by0 + 0.25) & (Y < by0 + bd - 0.25)] = base_h + bh - 0.25   # azotea con pretil
door = (X > bx0 + 1.7) & (X < bx0 + 2.4) & (Y > by0) & (Y < by0 + 0.18)
H[door & house] = base_h + 0.6
H = cv2.GaussianBlur(H, (0, 0), 0.6)
# --- contorno: rectángulo de esquinas redondeadas con canto biselado
r = 4.0
qx = np.clip(np.abs(X - W / 2) - (W / 2 - r), 0, None); qy = np.clip(np.abs(Y - D / 2) - (D / 2 - r), 0, None)
sd = np.hypot(qx, qy) - r + np.minimum(np.maximum(np.abs(X - W / 2) - W / 2, np.abs(Y - D / 2) - D / 2), 0)
M = sd < -0.02
bev = np.clip(-sd / 0.8, 0, 1)
Z = BASE + H * bev
# ---- malla: celdas dentro del contorno, paredes en el borde (mismo método que la catedral)
C = M[:-1, :-1] & M[:-1, 1:] & M[1:, :-1] & M[1:, 1:]
idx = np.arange(nx * ny).reshape(ny, nx); off = nx * ny
P = np.vstack([np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1), np.stack([X.ravel(), Y.ravel(), np.zeros(nx * ny)], 1)])
cy_, cx_ = np.where(C)
a_ = idx[cy_, cx_]; b_ = idx[cy_, cx_ + 1]; c_ = idx[cy_ + 1, cx_ + 1]; d_ = idx[cy_ + 1, cx_]
F = [np.stack([a_, b_, c_], 1), np.stack([a_, c_, d_], 1), np.stack([a_ + off, c_ + off, b_ + off], 1), np.stack([a_ + off, d_ + off, c_ + off], 1)]
def wall(e0, e1): return [np.stack([e1, e1 + off, e0 + off], 1), np.stack([e1, e0 + off, e0], 1)]
Cp = np.pad(C, 1); ins = Cp[1:-1, 1:-1]
m = ins & ~Cp[:-2, 1:-1]; yy, xx = np.where(m); F += wall(idx[yy, xx + 1], idx[yy, xx])
m = ins & ~Cp[2:, 1:-1];  yy, xx = np.where(m); F += wall(idx[yy + 1, xx], idx[yy + 1, xx + 1])
m = ins & ~Cp[1:-1, :-2]; yy, xx = np.where(m); F += wall(idx[yy, xx], idx[yy + 1, xx])
m = ins & ~Cp[1:-1, 2:];  yy, xx = np.where(m); F += wall(idx[yy + 1, xx + 1], idx[yy, xx + 1])
F = np.vstack(F); used = np.unique(F); rm = -np.ones(len(P), int); rm[used] = np.arange(len(used)); P = P[used]; F = rm[F]
t = P[F].astype(np.float32); nn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
rec = np.zeros(len(F), dtype=[('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]); rec['n'] = nn; rec['v'] = t
with open(sys.argv[1], 'wb') as f:
    f.write(b'Bombon La Geria (Lanzarote)'.ljust(80, b' ')); f.write(struct.pack('<I', len(F))); f.write(rec.tobytes())
# render de comprobación (vista cenital con luz rasante)
Zr = np.where(M, Z, np.nan); Zf = np.nan_to_num(Zr, nan=0.0)
gy, gx = np.gradient(Zf, RES); l = np.array([-0.5, 0.75, 0.55]); l /= np.linalg.norm(l)
nr = np.dstack([-gx, -gy, np.ones_like(Zf)]); nr /= np.linalg.norm(nr, axis=2, keepdims=True)
sh = np.clip(nr @ l, 0, 1); ao = np.clip(1 - (cv2.GaussianBlur(Zf, (0, 0), 10) - Zf) * 0.5, 0.45, 1)
rgb = np.clip(np.array([0.40, 0.23, 0.13]) * (0.2 + 1.1 * sh * ao)[..., None] * 1.35, 0, 1); rgb[~M] = [0.95, 0.93, 0.9]
Image.fromarray((rgb[::-1] * 255).astype(np.uint8)).save(sys.argv[2])
vol = np.nansum(Zr) * RES * RES / 1000
print(f"{W} x {D} x {np.nanmax(Zr):.1f} mm · {len(hoy)} hoyos · {len(F)} triángulos · ~{vol * 1.3:.1f} g")
