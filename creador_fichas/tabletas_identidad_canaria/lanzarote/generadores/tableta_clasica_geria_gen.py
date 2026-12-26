"""Tableta de chocolate clásica «La Geria» (Lanzarote): 157 x 80,5 mm, unos 8,5 mm de grueso, 6 x 3 onzas.
Mantiene la disposición natural de los hoyos (hoyos_disposicion.json, a escala uniforme) pero todos iguales.
Solo el campo de hoyos con sus zocos, repartidos como en el paisaje real (sin filas): tamaños distintos,
apiñados en unas zonas y dispersos en otras, todos abiertos a sotavento. Mucha textura volcánica:
picón granulado, escorias sueltas y muros de piedra seca irregulares. Mapa de alturas sin contrasalidas.
Uso: python tableta_geria_gen.py salida.stl render.png"""
import sys, os, struct, numpy as np, cv2
from scipy.spatial import cKDTree
from scipy import ndimage as nd
from PIL import Image
rng = np.random.default_rng(21)
NCX, NCY, CELL, RES = 6, 3, 25.5, 0.07
BASE, RIM = 3.9, 2.0
GROOVE_W = float(os.environ.get('GERIA_RANURA_ANCHO', '1.6'))     # ancho de la ranura en V entre onzas
GROOVE_D = float(os.environ.get('GERIA_RANURA_PROF', '1.4'))      # profundidad de la V
GROOVE_E = float(os.environ.get('GERIA_RANURA_TALUD', '1.0'))     # franja donde el paisaje baja hasta la ranura
W, D = NCX * CELL + 2 * RIM, NCY * CELL + 2 * RIM
nx, ny = int(W / RES) + 1, int(D / RES) + 1
X, Y = np.meshgrid(np.arange(nx) * RES, np.arange(ny) * RES)
def fnoise(sig_mm, seed):
    r = np.random.default_rng(seed).standard_normal((ny // 8 + 2, nx // 8 + 2)).astype(np.float32)
    r = cv2.GaussianBlur(r, (0, 0), sig_mm / (RES * 8)); r = cv2.resize(r, (nx, ny), interpolation=cv2.INTER_CUBIC)
    return (r - r.mean()) / (r.std() + 1e-6)
G = 2.9
# --- terreno: lomas suaves de picón (el campo no es plano)
H = G + 0.3 * fnoise(16, 1) + 0.15 * fnoise(5, 2)
# --- reparto de hoyos tipo paisaje: muestreo de Poisson con radio variable (zonas apiñadas y claros)
import json
lay = json.load(open(sys.argv[4] if len(sys.argv) > 4 else 'hoyos_disposicion.json'))
# misma disposición a escala uniforme (no se deforma); el ancho que falta se completa con la
# continuación en espejo del mismo campo, sin hoyos duplicados en la costura
sc_u = (D - 2 * RIM) / (lay['D'] - 2 * 1.6)
Q = (np.array(lay['pts'])[:, :2] - 1.6) * sc_u
w0 = (lay['W'] - 2 * 1.6) * sc_u; wt = W - 2 * RIM
Q2 = Q[Q[:, 0] > w0 - (wt - w0)].copy(); Q2[:, 0] = 2 * w0 - Q2[:, 0]
from scipy.spatial import cKDTree as _T, cKDTree
Q2 = Q2[(_T(Q).query(Q2)[0] > 5.6) & (Q2[:, 0] <= wt - 1.0)]
Q = np.vstack([Q, Q2])
R0 = 12.6                                                   # pocos hoyos grandes e iguales: Ø 25,2 mm (con zoco ~30 mm)
# campo lleno: se parte de la disposición original y se rellena hasta cubrir toda la tableta (también
# los bordes, donde los hoyos quedan cortados por el canto), luego una relajación suave los reparte sin filas
DT_ = D - 2 * RIM; MARG = 7.0; DMIN = 25.9
crng = np.random.default_rng(31)
sel = [p for p in Q]
cand = np.vstack([Q, crng.uniform([-MARG, -MARG], [wt + MARG, DT_ + MARG], (20000, 2))])
acc = []
for p in cand:
    if all(np.hypot(p[0] - q[0], p[1] - q[1]) >= DMIN for q in acc): acc.append(p)
S_ = np.array(acc, float)
for it in range(120):                                      # repulsión: llena huecos sin alinear
    tr_ = cKDTree(S_); pairs = tr_.query_pairs(27.2, output_type='ndarray')
    F_ = np.zeros_like(S_)
    if len(pairs):
        dv = S_[pairs[:, 0]] - S_[pairs[:, 1]]; dl = np.linalg.norm(dv, axis=1, keepdims=True) + 1e-9
        f = dv / dl * (27.2 - dl) * 0.5
        np.add.at(F_, pairs[:, 0], f); np.add.at(F_, pairs[:, 1], -f)
    S_ += F_ * 0.5 + crng.normal(0, 0.05, S_.shape)
    S_[:, 0] = np.clip(S_[:, 0], -MARG, wt + MARG); S_[:, 1] = np.clip(S_[:, 1], -MARG, DT_ + MARG)
    # si queda un hueco grande se siembra un hoyo nuevo en él
    if it % 20 == 10:
        gx_, gy_ = np.meshgrid(np.linspace(0, wt, 80), np.linspace(0, DT_, 40))
        g_ = np.c_[gx_.ravel(), gy_.ravel()]; dd_, _ = cKDTree(S_).query(g_)
        if dd_.max() > 17.5: S_ = np.vstack([S_, g_[np.argmax(dd_)]])
sel = [p for p in S_]
pts = [(RIM + x, RIM + y, R0) for x, y in sel]
WIND = np.radians(-60)                                       # alisio del NE: zoco hacia el NE, abierto al SO
stones = np.zeros_like(H, bool); wall_h = np.zeros_like(H)
VINE = np.zeros_like(H, bool)
DEPTH, WALL_W, WALL_H = 2.5, 1.9, 1.7                       # embudo de 2,5 mm, zoco de 1,9 mm de ancho y 1,7 de alto
for cx, cy, R in pts:
    x0, x1 = max(int((cx - R * 1.5) / RES), 0), min(int((cx + R * 1.5) / RES) + 1, nx)
    y0, y1 = max(int((cy - R * 1.5) / RES), 0), min(int((cy + R * 1.5) / RES) + 1, ny)
    sx, sy = X[y0:y1, x0:x1], Y[y0:y1, x0:x1]
    d = np.hypot(sx - cx, sy - cy); a = np.arctan2(sy - cy, sx - cx)
    t = np.clip(d / R, 0, 1)
    H[y0:y1, x0:x1] -= DEPTH * (1 - t ** 2) ** 1.3 * (d < R) + 0.0
    ori = WIND + np.radians(180)
    off = np.abs(np.angle(np.exp(1j * (a - ori)))); span = np.radians(72)
    rw, half = R + 0.25 + WALL_W / 2, WALL_W / 2
    ring = (np.abs(d - rw) < half) & (off > span)
    ends = np.clip((off - span) / np.radians(22), 0, 1) ** 0.6
    hw = WALL_H * np.sqrt(np.clip(1 - ((d - rw) / half) ** 2, 0, 1)) ** 0.6 * ends
    wall_h[y0:y1, x0:x1] = np.maximum(wall_h[y0:y1, x0:x1], np.where(ring, hw, 0))
    stones[y0:y1, x0:x1] |= ring
    # parra: cepa rastrera con hojas en abanico desde el centro (misma en todos)
    floor = G - DEPTH
    prng = np.random.default_rng(99)
    sub = H[y0:y1, x0:x1]; vsub = VINE[y0:y1, x0:x1]
    trunk = np.clip(1 - d / 1.1, 0, 1); sub[:] = np.maximum(sub, floor + 0.9 * np.sqrt(trunk) * (d < 1.1)); vsub |= d < 1.1
    for k in range(34):
        ang = prng.uniform(0, 2 * np.pi); r2 = prng.uniform(0.8, 6.8)
        bx, by = cx + r2 * np.cos(ang), cy + r2 * np.sin(ang); br = prng.uniform(0.9, 1.7) * (1 - r2 / 11)
        q = 1 - ((sx - bx) ** 2 + (sy - by) ** 2) / br ** 2; m = q > 0
        base_ = floor + DEPTH * (1 - (1 - (r2 / R) ** 2) ** 1.3)          # cota del embudo bajo la hoja
        leaf = base_ + 0.35 + br * 0.45 * np.sqrt(q[m]) + 0.12 * np.cos(6 * np.arctan2(sy[m] - by, sx[m] - bx))   # hoja lobulada
        sub[m] = np.maximum(sub[m], leaf); vsub[m] = True
    for k in range(12):                                         # sarmientos
        ang = prng.uniform(0, 2 * np.pi); L_ = prng.uniform(3, 6.5)
        u = ((sx - cx) * np.cos(ang) + (sy - cy) * np.sin(ang)); v = (-(sx - cx) * np.sin(ang) + (sy - cy) * np.cos(ang))
        m = (u > 0) & (u < L_) & (np.abs(v - 0.15 * np.sin(u * 1.3)) < 0.22)
        base_ = floor + DEPTH * (1 - (1 - (np.clip(u[m], 0, R) / R) ** 2) ** 1.3)
        sub[m] = np.maximum(sub[m], base_ + 0.45); vsub[m] = True
inpit = np.zeros_like(H, bool)
for cx, cy, R in pts:
    inpit |= np.hypot(X - cx, Y - cy) < R - 0.3
wall_h[inpit] = 0; stones &= ~inpit
H += wall_h
# --- texturas volcánicas (celdas de Worley: granos, escorias y piedras)
def worley(n, rmin, rmax, hmin, hmax, mask=None, seed=0, shape='domo'):
    r = np.random.default_rng(seed)
    P = r.uniform([0, 0], [W, D], (n, 2)); rads = r.uniform(rmin, rmax, n); hs = r.uniform(hmin, hmax, n)
    tr = cKDTree(P); out = np.zeros(H.shape, np.float32)
    sel = np.ones(H.shape, bool) if mask is None else mask
    q = np.c_[X[sel], Y[sel]]
    dd, ii = tr.query(q, k=1, workers=-1)
    u = np.clip(1 - dd / rads[ii], 0, 1)
    out[sel] = hs[ii] * (np.sqrt(np.clip(1 - (dd / rads[ii]) ** 2, 0, 1)) if shape == 'domo' else np.minimum(u * 2.2, 1) ** 0.8)
    return out
area = W * D
grain = worley(int(area / 0.11), 0.22, 0.38, 0.06, 0.16, seed=7)            # picón (lapilli de 2-4 mm reales)
scoria = worley(int(area / 20), 0.45, 1.0, 0.12, 0.34, mask=~stones, seed=8, shape='arista')  # escorias sueltas, de canto vivo
H += np.where(stones, 0, np.maximum(grain, scoria + 0.6 * grain))
# muros: piedras de basalto de tamaños y alturas distintos, juntas marcadas
tr = cKDTree(np.random.default_rng(9).uniform([0, 0], [W, D], (int(area / 0.28), 2)))
dd, ii = tr.query(np.c_[X[stones], Y[stones]], k=2, workers=-1)
hrand = np.random.default_rng(10).uniform(0.15, 0.45, int(area / 0.28))
H[stones] += np.clip((dd[:, 1] - dd[:, 0]) / 0.14, 0, 1) ** 0.5 * hrand[ii[:, 0]] - 0.18
# surcos de arrastre del picón ladera abajo en los hoyos y rugosidad fina general
H += 0.05 * fnoise(0.35, 11)
H = cv2.GaussianBlur(H.astype(np.float32), (0, 0), 0.45)
# --- última onza (delante, a la derecha): logo en relieve sobre superficie lisa
import os
LOGO = sys.argv[5] if len(sys.argv) > 5 else os.environ.get('GERIA_LOGO', 'logo_el_grifo.jpg')
import os
if os.path.exists(LOGO):
    lrgb = np.asarray(Image.open(LOGO).convert('RGB')).astype(np.float32)
    mk = lrgb.min(2) < 170                                  # todo lo que no es fondo blanco (sirve para logos en color)
    ys_, xs_ = np.where(mk)
    mk = mk[ys_.min():ys_.max() + 1, xs_.min():xs_.max() + 1]; lrgb = lrgb[ys_.min():ys_.max() + 1, xs_.min():xs_.max() + 1]
    NL_ = int(os.environ.get('GERIA_LOGO_ONZAS', '1'))     # 2 = las dos últimas onzas de delante unidas en un rectángulo
    ox_, oy_ = RIM + (NCX - NL_) * CELL, RIM               # onza(s) delante-derecha
    inner_w, inner = NL_ * CELL - GROOVE_W - 2.4, CELL - GROOVE_W - 2.4   # margen liso alrededor del logo
    sc_ = min(inner_w / mk.shape[1], inner / mk.shape[0])   # mm por píxel del logo
    lw, lh = mk.shape[1] * sc_, mk.shape[0] * sc_
    cxl, cyl = ox_ + NL_ * CELL / 2, oy_ + CELL / 2
    # trazos mínimos de ~0,4 mm para que se copien en chocolate y en lámina
    k = max(0, int(round(float(os.environ.get('GERIA_DIL', '0.11')) / sc_)))
    mk0 = mk.astype(np.uint8)
    mk = cv2.dilate(mk0, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * k + 1, 2 * k + 1))) if k else mk0
    if os.environ.get('GERIA_HUECOS'):                      # los ojos de las letras (a, e, o…) no se cierran al engrosar
        holes_ = nd.binary_fill_holes(mk0) & ~mk0.astype(bool)
        mk = (mk.astype(bool) & ~holes_).astype(np.uint8)
    cell = (X > ox_) & (X < ox_ + NL_ * CELL) & (Y > oy_) & (Y < oy_ + CELL)
    u = (X[cell] - (cxl - lw / 2)) / sc_; v = ((cyl + lh / 2) - Y[cell]) / sc_   # fila 0 del logo arriba (hacia el fondo)
    inside_ = (u >= 0) & (u < mk.shape[1] - 1) & (v >= 0) & (v < mk.shape[0] - 1)
    val = np.zeros(u.shape, np.float32)
    from scipy import ndimage as _nd
    val[inside_] = _nd.map_coordinates(mk.astype(np.float32), [v[inside_], u[inside_]], order=1)
    LG = np.zeros_like(H); LG[cell] = val
    LOGO_RGB = np.zeros(H.shape + (3,), np.float32)
    for ch in range(3):
        tmp = np.ones(u.shape, np.float32) * 255
        tmp[inside_] = _nd.map_coordinates(lrgb[..., ch], [v[inside_], u[inside_]], order=1)
        LOGO_RGB[..., ch][cell] = tmp
    LG = cv2.GaussianBlur(LG, (0, 0), float(os.environ.get('GERIA_CANTO', '0.06')) / RES)   # cantos del relieve en talud (desmoldeo)
    FLAT, RELIEF = G - 0.7, float(os.environ.get('GERIA_RELIEVE', '0.8'))
    LEVEL = np.ones_like(H)
    if os.environ.get('GERIA_NIVELES') == 'circulo':       # logo de pinceladas: por tono, lo que va encima más alto
        hsv_ = cv2.cvtColor(np.clip(LOGO_RGB, 0, 255).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
        hue_ = hsv_[..., 0] * 2; sat_ = hsv_[..., 1]
        LEVEL[:] = 1.0
        col_ = sat_ > 60
        LEVEL[col_ & ((hue_ < 20) | (hue_ > 320))] = 1.0                  # rojo (encima del azul)
        LEVEL[col_ & (hue_ >= 20) & (hue_ < 55)] = 0.82                   # amarillo (encima del verde)
        LEVEL[col_ & (hue_ >= 170) & (hue_ < 260)] = 0.62                 # azul
        LEVEL[col_ & (hue_ >= 55) & (hue_ < 170)] = 0.42                  # verde lima
        LEVEL = cv2.GaussianBlur(LEVEL.astype(np.float32), (0, 0), 0.05 / RES)
    elif os.environ.get('GERIA_NIVELES'):                    # logo en color: cada color a una altura para que se lea en gris
        R_, G_, B_ = LOGO_RGB[..., 0], LOGO_RGB[..., 1], LOGO_RGB[..., 2]
        LEVEL[:] = 1.0
        LEVEL[(R_ > 170) & (G_ > 140) & (B_ < 120)] = 0.45                # anillo amarillo: bajo
        LEVEL[(R_ < 90) & (G_ < 90) & (B_ < 90)] = 0.7                    # centro negro: medio
        LEVEL[(R_ > 150) & (G_ < 120)] = 1.0                              # rayos rojos: arriba
        LEVEL[(G_ > R_ + 25) & (G_ > B_)] = 1.0                           # letras verdes: arriba
        LEVEL = cv2.GaussianBlur(LEVEL.astype(np.float32), (0, 0), 0.05 / RES)
    H = np.where(cell, FLAT + RELIEF * np.clip(LG * 1.25, 0, 1) * LEVEL, H)
    VINE &= ~cell; stones &= ~cell
    LOGO_M = cell & (LG > 0.4); LOGO_C = cell
# --- onzas: ranuras en V y marco
_NL = int(os.environ.get('GERIA_LOGO_ONZAS', '1')) if 'LOGO_C' in globals() else 1
gx = np.min([np.where((k > NCX - _NL) & (Y < RIM + CELL), 1e3, np.abs(X - (RIM + k * CELL))) for k in range(1, NCX)], axis=0)   # sin ranura dentro del rectángulo del logo
gy = np.min([np.abs(Y - (RIM + k * CELL)) for k in range(1, NCY)], axis=0)
gd = np.minimum(gx, gy)
inside = (X > RIM) & (X < W - RIM) & (Y > RIM) & (Y < D - RIM)
bord = np.minimum.reduce([X - RIM, W - RIM - X, Y - RIM, D - RIM - Y])
edge = np.clip(np.minimum(np.maximum(gd - GROOVE_W / 2 + 0.4, 0) / GROOVE_E, bord / 1.0), 0, 1) if GROOVE_W != 1.6 else np.clip(np.minimum(gd, bord) / 1.0, 0, 1)
top = 0.3 + (np.maximum(H, 0.3) - 0.3) * edge
g = np.clip(1 - gd / (GROOVE_W / 2), 0, 1)
top = top - GROOVE_D * g
Z = BASE + np.where(inside, top, 0.3)
r = 3.0
qx = np.clip(np.abs(X - W / 2) - (W / 2 - r), 0, None); qy = np.clip(np.abs(Y - D / 2) - (D / 2 - r), 0, None)
sd = np.hypot(qx, qy) - r + np.minimum(np.maximum(np.abs(X - W / 2) - W / 2, np.abs(Y - D / 2) - D / 2), 0)
M = sd < -0.02
Z = np.where(M, BASE * np.clip(-sd / 0.6, 0.6, 1) + (Z - BASE), Z)
if 'LOGO_M' not in globals(): LOGO_M = np.zeros_like(H, bool); LOGO_C = np.zeros_like(H, bool)
if 'LOGO_RGB' not in globals(): LOGO_RGB = np.zeros(H.shape + (3,), np.float32)
if os.environ.get('GERIA_MASKS'):
    np.savez_compressed(os.environ['GERIA_MASKS'], Z=Z.astype(np.float32), M=M, vine=VINE, stones=stones, logo=LOGO_M, logocell=LOGO_C, logo_rgb=LOGO_RGB.astype(np.uint8), res=RES)
    sys.exit(0)
# ---- malla: superficie superior simplificada (borde fijo) + paredes + fondo plano triangulado
import pyfqmr, mapbox_earcut as earcut, trimesh
C = M[:-1, :-1] & M[:-1, 1:] & M[1:, :-1] & M[1:, 1:]
idx = np.arange(nx * ny).reshape(ny, nx)
cy_, cx_ = np.where(C)
a_ = idx[cy_, cx_]; b_ = idx[cy_, cx_ + 1]; c_ = idx[cy_ + 1, cx_ + 1]; d_ = idx[cy_ + 1, cx_]
Ft = np.vstack([np.stack([a_, b_, c_], 1), np.stack([a_, c_, d_], 1)])
Pt = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
used = np.unique(Ft); rm = -np.ones(len(Pt), int); rm[used] = np.arange(len(used)); Pt = Pt[used]; Ft = rm[Ft]
sim = pyfqmr.Simplify(); sim.setMesh(Pt, Ft)
sim.simplify_mesh(target_count=int(sys.argv[3]) if len(sys.argv) > 3 else 450000, aggressiveness=5, preserve_border=True, verbose=False)
Pt, Ft, _ = sim.getMesh()
top = trimesh.Trimesh(Pt, Ft, process=True)
# borde: aristas usadas una sola vez, encadenadas en un lazo
e = np.sort(top.edges, axis=1); u, cnt = np.unique(e, axis=0, return_counts=True)
bnd = top.edges[np.isin(e.view([('a', e.dtype), ('b', e.dtype)]).ravel(), u[cnt == 1].view([('a', u.dtype), ('b', u.dtype)]).ravel())]
nxt = {int(a): int(b) for a, b in bnd}
loop = [int(bnd[0, 0])]
while True:
    n_ = nxt[loop[-1]]
    if n_ == loop[0]: break
    loop.append(n_)
assert len(loop) == len(bnd), (len(loop), len(bnd))
V = top.vertices; nv = len(V); L = np.array(loop)
Vb = V[L].copy(); Vb[:, 2] = 0
allV = np.vstack([V, Vb]); bi = nv + np.arange(len(L))
walls = []
for k in range(len(L)):
    a0, a1 = L[k], L[(k + 1) % len(L)]; b0, b1 = bi[k], bi[(k + 1) % len(L)]
    walls += [[a1, a0, b0], [a1, b0, b1]]
tri = earcut.triangulate_float64(Vb[:, :2], np.array([len(L)], dtype=np.uint32)).reshape(-1, 3)
bottom = bi[tri]
mesh = trimesh.Trimesh(allV, np.vstack([top.faces, np.array(walls), bottom]), process=True)
if mesh.volume < 0: mesh.invert()
trimesh.repair.fix_normals(mesh)
mesh.export(sys.argv[1])
F = mesh.faces
print('estanca:', mesh.is_watertight, mesh.is_winding_consistent)
# render cenital con luz rasante
Zf = np.where(M, Z, 0)
gy_, gx_ = np.gradient(Zf, RES); l = np.array([-0.6, 0.6, 0.5]); l /= np.linalg.norm(l)
nr = np.dstack([-gx_, -gy_, np.ones_like(Zf)]); nr /= np.linalg.norm(nr, axis=2, keepdims=True)
sh = np.clip(nr @ l, 0, 1); ao = np.clip(1 - (cv2.GaussianBlur(Zf.astype(np.float32), (0, 0), 12) - Zf) * 0.45, 0.4, 1)
rgb = np.clip(np.array([0.40, 0.23, 0.13]) * (0.18 + 1.15 * sh * ao)[..., None] * 1.35, 0, 1); rgb[~M] = [0.95, 0.93, 0.9]
Image.fromarray((rgb[::-1] * 255).astype(np.uint8)).save(sys.argv[2])
print(f"{W:.1f} x {D:.1f} x {Z[M].max():.1f} mm · {len(pts)} hoyos · {len(F)} tri · ~{Z[M].sum() * RES * RES / 1000 * 1.3:.0f} g")
