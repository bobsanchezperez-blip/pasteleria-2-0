"""Máster DOBLE modular para termoformado de la tableta «La Geria» (2 tabletas por lámina, Vaquform DT2).
- Placa con dos positivos de la tableta (157 x 80,5 mm) separados 25 mm, margen de 8 mm: ~173 x 202 mm.
- En cada tableta, las dos onzas de delante a la derecha quedan como HUECO rectangular (51 x 25,5 mm) con suelo plano.
  En el hueco encajan piezas intercambiables:
    · normal: onza Geria (posición 4) + onza con logo (posición 5)
    · logo ancho: rectángulo de logo de 2 onzas
    · sin logo: onza Geria 4 + onza Geria 5
  Las juntas caen en el fondo de las ranuras de las onzas y en el canto interior del marco, donde no se ven.
- Pivotes de posición en el suelo del hueco, distintos en cada posición: cada pieza solo entra en su sitio y del derecho.
- Respiraderos de 0,9 mm como en el molde sencillo; los de las piezas atraviesan el suelo del hueco.
Uso: python master_doble_modular.py carpeta_salida"""
import sys, os, json, subprocess, numpy as np, cv2, trimesh, pyfqmr, mapbox_earcut as earcut, manifold3d as m3
from scipy import ndimage as nd
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
_BASE = os.environ.get('MODULAR_BASE', 'z_ninguno.npz')          # mapa de alturas de la tableta sin logo
if not os.path.exists(_BASE):
    subprocess.run([sys.executable, 'modular_variantes.py', 'ninguno', _BASE], check=True, env=dict(os.environ, GERIA_LOGO='__ninguno__'))
V0 = np.load(_BASE)
RES, W, D, BASE, RIM, CELL = [float(V0[k]) for k in ('RES', 'W', 'D', 'BASE', 'RIM', 'CELL')]
NCX, NCY, GW = int(V0['NCX']), int(V0['NCY']), float(V0['GW'])
PTS = V0['pts']
PLATE, DRAFT, VENT = 3.0, 6.0, 0.9
PM, PG = 114, 357                       # margen y separación en píxeles (7,98 y 24,99 mm)
SIN_HUECO = os.environ.get('SIN_HUECO') == '1'   # máster completo, sin hueco para piezas
ZF = 3.8                                # cota del suelo del hueco (mm sobre la mesa)
CLR = 0.12                              # holgura por lado entre pieza y hueco
PIN_R, PIN_H, HOLE_R, HOLE_H = 1.3, 1.2, 1.5, 1.6
KEY = {4: (-5.0, 4.0), 5: (5.0, 4.0)}   # pivote de cada posición, respecto al centro de la onza
nyt, nxt = V0['Z'].shape
nx, ny = nxt + 2 * PM, 2 * nyt + PG + 2 * PM
X, Y = np.meshgrid(np.arange(nx) * RES, np.arange(ny) * RES)
SLOTS = [(PM, PM), (PM, PM + nyt + PG)]  # origen (px) de cada tableta
ORG = [(sx * RES, sy * RES) for sx, sy in SLOTS]

def pocket(o):                            # rectángulo del hueco en coordenadas de la placa
    ox, oy = o
    return ox + RIM + (NCX - 2) * CELL, ox + W - RIM, oy + RIM, oy + RIM + CELL

def cellc(o, k):                           # centro de la onza k de la fila de delante
    return o[0] + RIM + (k + 0.5) * CELL, o[1] + RIM + 0.5 * CELL

def height_plate(Zt):
    """Mapa de alturas de la placa con dos tabletas (como el molde sencillo: desmoldeo 6°, canto suavizado)."""
    slope = 1 / np.tan(np.radians(DRAFT)); HEDGE = BASE + 0.3; r = 3.0
    H = np.zeros((ny, nx), np.float32); SD = np.full((ny, nx), 1e9, np.float32)
    for (sx, sy), (ox, oy) in zip(SLOTS, ORG):
        T = np.pad(Zt, ((sy, ny - sy - nyt), (sx, nx - sx - nxt)), mode='edge')
        cx0, cy0 = ox + W / 2, oy + D / 2
        qx = np.clip(np.abs(X - cx0) - (W / 2 - r), 0, None); qy = np.clip(np.abs(Y - cy0) - (D / 2 - r), 0, None)
        sd = np.hypot(qx, qy) - r + np.minimum(np.maximum(np.abs(X - cx0) - W / 2, np.abs(Y - cy0) - D / 2), 0)
        side = np.clip(HEDGE - slope * np.maximum(sd, 0), 0, None)
        H = np.maximum(H, np.where(sd <= 0, T, side)); SD = np.minimum(SD, sd)
    Hb = cv2.GaussianBlur(H, (0, 0), 0.35 / RES)
    H = np.where(SD > -1.0, Hb, H); H = np.where(SD > 2.0, 0, H)
    Wb, Db = (nx - 1) * RES, (ny - 1) * RES
    edge = np.minimum.reduce([X, Wb - X, Y, Db - Y])
    return (np.minimum(PLATE, 2.0 + edge) + H).astype(np.float32)

def mesh_from_grid(Xg, Yg, Zg, faces, tmp, tiles=1):
    """Superficie de mapa de alturas (simplificada por franjas con borde fijo) + paredes verticales + fondo plano, reparada."""
    ny_, nx_ = Zg.shape; cuts = np.linspace(0, ny_ - 1, tiles + 1).astype(int); PP, FF, off = [], [], 0
    for t in range(tiles):
        r0, r1 = cuts[t], cuts[t + 1]
        z = Zg[r0:r1 + 1]; h_, w_ = z.shape
        idx = np.arange(z.size, dtype=np.int32).reshape(z.shape)
        a_ = idx[:-1, :-1].ravel(); b_ = idx[:-1, 1:].ravel(); c_ = idx[1:, 1:].ravel(); d_ = idx[1:, :-1].ravel()
        Ft = np.vstack([np.stack([a_, b_, c_], 1), np.stack([a_, c_, d_], 1)])
        Pt = np.stack([Xg[r0:r1 + 1].ravel(), Yg[r0:r1 + 1].ravel(), z.ravel()], 1).astype(np.float64)
        sim = pyfqmr.Simplify(); sim.setMesh(Pt, Ft); del Ft, Pt
        sim.simplify_mesh(target_count=faces // tiles, aggressiveness=5, preserve_border=True, verbose=False)
        p, f, _ = sim.getMesh(); del sim
        PP.append(p); FF.append(f + off); off += len(p)
    Pt, Ft = np.vstack(PP), np.vstack(FF)
    top = trimesh.Trimesh(Pt, Ft, process=True)
    e = np.sort(top.edges, axis=1); u, cnt = np.unique(e, axis=0, return_counts=True)
    key = lambda a: a.view([('a', a.dtype), ('b', a.dtype)]).ravel()
    bnd = top.edges[np.isin(key(np.ascontiguousarray(e)), key(np.ascontiguousarray(u[cnt == 1])))]
    nxt_ = {int(a): int(b) for a, b in bnd}; loop = [int(bnd[0, 0])]
    while nxt_[loop[-1]] != loop[0]: loop.append(nxt_[loop[-1]])
    Vt = top.vertices; L = np.array(loop); Vb = Vt[L].copy(); Vb[:, 2] = 0
    allV = np.vstack([Vt, Vb]); bi = len(Vt) + np.arange(len(L))
    walls = [[L[(k + 1) % len(L)], L[k], bi[k]] for k in range(len(L))] + [[L[(k + 1) % len(L)], bi[k], bi[(k + 1) % len(L)]] for k in range(len(L))]
    tri = earcut.triangulate_float64(Vb[:, :2], np.array([len(L)], dtype=np.uint32)).reshape(-1, 3)
    m = trimesh.Trimesh(allV, np.vstack([top.faces, np.array(walls), bi[tri]]), process=True)
    if m.volume < 0: m.invert()
    trimesh.repair.fix_normals(m)
    m.export(tmp + '_a.stl')
    subprocess.run([sys.executable, 'reparar.py', tmp + '_a.stl', tmp + '_b.stl'], check=True, stdout=subprocess.DEVNULL)
    return trimesh.load(tmp + '_b.stl')

def to_man(m): return m3.Manifold(m3.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
def from_man(M):
    r = M.to_mesh(); return trimesh.Trimesh(np.array(r.vert_properties)[:, :3], np.array(r.tri_verts), process=True)
def cyl(x, y, r, z0, h, n=40): return m3.Manifold.cylinder(h, r, r, n).translate((x, y, z0))

def hoyo_vents(Zabs, org):
    """Respiraderos en el fondo de cada hoyo (mismo criterio que el molde sencillo)."""
    ox, oy = org; zf = lambda x, y: Zabs(x, y); vents = []
    for cx, cy, R in PTS:
        cx += ox; cy += oy; cand = []
        for ang in np.linspace(0, 2 * np.pi, 36, endpoint=False):
            for rr in (7.5, 8.5, 9.5):
                x, y = cx + rr * np.cos(ang), cy + rr * np.sin(ang)
                if ox + 1.5 < x < ox + W - 1.5 and oy + 1.5 < y < oy + D - 1.5: cand.append((zf(x, y), x, y))
        cand.sort()
        for z, x, y in cand:
            if all(np.hypot(x - a, y - b) > 6 for a, b in vents[-2:]) and len([v for v in vents if np.hypot(v[0] - cx, v[1] - cy) < 11]) < 2:
                vents.append((x, y))
    return vents

def inside_rect(p, rc, m=0.0): return rc[0] + m < p[0] < rc[1] - m and rc[2] + m < p[1] < rc[3] - m

# ------------------------------------------------------------------ máster (base)
Zb = height_plate(V0['Z'])
zval = lambda x, y: Zb[int(round(y / RES)), int(round(x / RES))]
vents, cell_vents = [], {4: [], 5: []}
slope = 1 / np.tan(np.radians(DRAFT)); HEDGE = BASE + 0.3
for o in ORG:
    ox, oy = o; pr = pocket(o)
    hv = hoyo_vents(zval, o)
    for k in range(1, NCX):
        x = ox + RIM + k * CELL
        for y in np.arange(oy + RIM + 4, oy + D - RIM - 2, 8.0): hv.append((x, y))
    for k in range(1, NCY):
        y = oy + RIM + k * CELL
        for x in np.arange(ox + RIM + 4, ox + W - RIM - 2, 8.0): hv.append((x, y))
    for t in np.linspace(0, 1, 46, endpoint=False):
        s_ = t * 2 * (W + D); off_ = 1.05 + HEDGE / slope
        if s_ < W: x, y = ox + s_, oy - off_
        elif s_ < W + D: x, y = ox + W + off_, oy + s_ - W
        elif s_ < 2 * W + D: x, y = ox + W - (s_ - W - D), oy + D + off_
        else: x, y = ox - off_, oy + D - (s_ - 2 * W - D)
        if ox + 4 < x < ox + W - 4 or oy + 4 < y < oy + D - 4: hv.append((x, y))
    for v in hv:
        if inside_rect(v, pr, -0.8) and not SIN_HUECO:                          # dentro del hueco: pasa a ser respiradero de la pieza
            for k in (4, 5):
                cx, cy = cellc(o, k)
                if abs(v[0] - cx) < CELL / 2 - 1.2 and abs(v[1] - cy) < CELL / 2 - 1.2 and o == ORG[0]:
                    cell_vents[k].append((v[0] - cx, v[1] - cy))
        else:
            vents.append(v)
keep = []
for v in vents:
    if all(np.hypot(v[0] - k[0], v[1] - k[1]) > 2.0 for k in keep): keep.append(v)
vents = keep
for k in (4, 5):                                              # sin respiraderos encima de los pivotes
    dx, dy = KEY[k]
    cell_vents[k] = [v for v in cell_vents[k] if np.hypot(v[0] - dx, v[1] - dy) > HOLE_R + 1.2]
print('respiraderos placa', len(vents), '· onza 4', len(cell_vents[4]), '· onza 5', len(cell_vents[5]))

FACES_BASE = int(os.environ.get('CARAS_MASTER', '1450000'))
base = mesh_from_grid(X, Y, Zb, FACES_BASE, '/tmp/_master', tiles=3)
M = to_man(base)
cut, add, holes = [], [], []
for o in ([] if SIN_HUECO else ORG):
    x0, x1, y0, y1 = pocket(o)
    cut.append(m3.Manifold.cube((x1 - x0, y1 - y0, 40)).translate((x0, y0, ZF)))
    for k in (4, 5):
        cx, cy = cellc(o, k); dx, dy = KEY[k]
        add.append(cyl(cx + dx, cy + dy, PIN_R, ZF - 0.2, PIN_H + 0.2))
        for vx, vy in cell_vents[k]: holes.append(cyl(cx + vx, cy + vy, 0.8, -5, 20, 24))
for x, y in vents: holes.append(cyl(x, y, VENT / 2, -5, 30, 24))
if cut:
    M = M - m3.Manifold.batch_boolean(cut, m3.OpType.Add)
    M = M + m3.Manifold.batch_boolean(add, m3.OpType.Add)
M = M - m3.Manifold.batch_boolean(holes, m3.OpType.Add)
master = from_man(M)
master.export(f"{OUT}/{os.environ.get('NOMBRE', 'master_doble_la_geria_modular')}.stl")
e = master.extents
print(f'máster {e[0]:.1f} x {e[1]:.1f} x {e[2]:.1f} mm · {len(master.faces)} tri · cerrado={master.is_watertight}')
json.dump({'cell_vents': {str(k): v for k, v in cell_vents.items()}, 'org': ORG[0]}, open(f'{OUT}/_vents.json', 'w'))
