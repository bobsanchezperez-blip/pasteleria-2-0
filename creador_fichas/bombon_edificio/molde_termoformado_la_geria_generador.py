"""Molde macho para TERMOFORMADO (vacuum forming) de la tableta clásica «La Geria».
- Positivo de la tableta (la cara de contacto de la lámina copia el relieve; el chocolate vertido en la
  cavidad reproduce la tableta tal cual).
- Laterales con desmoldeo de 6°, aristas suavizadas, sin contrasalidas (mapa de alturas).
- Placa de montaje de 3 mm con 12 mm de margen y canto achaflanado.
- Respiraderos pasantes de 0,9 mm en los puntos bajos: fondo de cada hoyo, ranuras de las onzas y pie de la tableta.
Uso: python molde_termoformado_geria.py salida.stl [caras]"""
import sys, numpy as np, cv2, trimesh, pyfqmr, mapbox_earcut as earcut, manifold3d as m3
from scipy.spatial import cKDTree
src = open('tableta_clasica_geria_gen.py').read().split("r = 3.0\nqx")[0]
g = {}; sys_argv = sys.argv; sys.argv = ['x', '/tmp/_.stl', '/tmp/_.png']
exec(src, g); sys.argv = sys_argv
Zt, Wt, Dt, RES, BASE, RIM, CELL, NCX, NCY, pts = g['Z'], g['W'], g['D'], g['RES'], g['BASE'], g['RIM'], g['CELL'], g['NCX'], g['NCY'], g['pts']
del g
PLATE, MARGIN, DRAFT, VENT = 3.0, 12.0, 6.0, 0.9
pad = int(round(MARGIN / RES))
Zt = np.pad(Zt, pad, mode='edge')
ny, nx = Zt.shape
X, Y = np.meshgrid(np.arange(nx) * RES, np.arange(ny) * RES)
ox = oy = pad * RES                                          # origen de la tableta dentro del molde
# distancia con signo al contorno de la tableta (rectángulo de esquinas redondeadas r = 3)
r = 3.0; cx0, cy0 = ox + Wt / 2, oy + Dt / 2
qx = np.clip(np.abs(X - cx0) - (Wt / 2 - r), 0, None); qy = np.clip(np.abs(Y - cy0) - (Dt / 2 - r), 0, None)
sd = np.hypot(qx, qy) - r + np.minimum(np.maximum(np.abs(X - cx0) - Wt / 2, np.abs(Y - cy0) - Dt / 2), 0)
HEDGE = BASE + 0.3
slope = 1 / np.tan(np.radians(DRAFT))                        # caída por mm de avance (pared a 6° de la vertical)
side = np.clip(HEDGE - slope * np.maximum(sd, 0), 0, None)
H = np.where(sd <= 0, Zt, side)
Hb_ = cv2.GaussianBlur(H.astype(np.float32), (0, 0), 0.35 / RES)   # sólo el canto de la tableta y el pie: suavizados (r ~0,4 mm)
H = np.where(sd > -1.0, Hb_, H)
H = np.where(sd > 2.0, 0, H)
# placa con chaflán exterior de 1 mm
Wb, Db = Wt + 2 * MARGIN, Dt + 2 * MARGIN
edge = np.minimum.reduce([X, Wb - X, Y, Db - Y])
Zb = np.minimum(PLATE, 2.0 + edge) + H
Zb = Zb.astype(np.float32)
# ---- malla: superficie (simplificada, borde fijo) + paredes + fondo
idx = np.arange(nx * ny).reshape(ny, nx)
a_ = idx[:-1, :-1].ravel(); b_ = idx[:-1, 1:].ravel(); c_ = idx[1:, 1:].ravel(); d_ = idx[1:, :-1].ravel()
Ft = np.vstack([np.stack([a_, b_, c_], 1), np.stack([a_, c_, d_], 1)])
Pt = np.stack([X.ravel(), Y.ravel(), Zb.ravel()], 1)
sim = pyfqmr.Simplify(); sim.setMesh(Pt, Ft)
sim.simplify_mesh(target_count=int(sys.argv[2]) if len(sys.argv) > 2 else 470000, aggressiveness=5, preserve_border=True, verbose=False)
Pt, Ft, _ = sim.getMesh()
top = trimesh.Trimesh(Pt, Ft, process=True)
e = np.sort(top.edges, axis=1); u, cnt = np.unique(e, axis=0, return_counts=True)
key = lambda a: a.view([('a', a.dtype), ('b', a.dtype)]).ravel()
bnd = top.edges[np.isin(key(np.ascontiguousarray(e)), key(np.ascontiguousarray(u[cnt == 1])))]
nxt = {int(a): int(b) for a, b in bnd}; loop = [int(bnd[0, 0])]
while nxt[loop[-1]] != loop[0]: loop.append(nxt[loop[-1]])
V = top.vertices; L = np.array(loop); Vb = V[L].copy(); Vb[:, 2] = 0
allV = np.vstack([V, Vb]); bi = len(V) + np.arange(len(L))
walls = [[L[(k + 1) % len(L)], L[k], bi[k]] for k in range(len(L))] + [[L[(k + 1) % len(L)], bi[k], bi[(k + 1) % len(L)]] for k in range(len(L))]
tri = earcut.triangulate_float64(Vb[:, :2], np.array([len(L)], dtype=np.uint32)).reshape(-1, 3)
mesh = trimesh.Trimesh(allV, np.vstack([top.faces, np.array(walls), bi[tri]]), process=True)
if mesh.volume < 0: mesh.invert()
trimesh.repair.fix_normals(mesh)
mesh.export('/tmp/_molde_sin_respiraderos.stl')
import subprocess; subprocess.run([sys.executable, 'reparar.py', '/tmp/_molde_sin_respiraderos.stl', '/tmp/_molde_rep.stl'], check=True)
mesh = trimesh.load('/tmp/_molde_rep.stl')
# ---- respiraderos en los puntos bajos
zf = lambda x, y: Zb[int(round(y / RES)), int(round(x / RES))]
vents = []
for cx, cy, R in pts:                                        # dos por hoyo, en el fondo del embudo (fuera de la parra)
    cx += ox; cy += oy; cand = []
    for ang in np.linspace(0, 2 * np.pi, 36, endpoint=False):
        for rr in (7.5, 8.5, 9.5):
            x, y = cx + rr * np.cos(ang), cy + rr * np.sin(ang)
            if ox + 1.5 < x < ox + Wt - 1.5 and oy + 1.5 < y < oy + Dt - 1.5: cand.append((zf(x, y), x, y))
    cand.sort()
    for z, x, y in cand:
        if all(np.hypot(x - a, y - b) > 6 for a, b in vents[-2:]) and len([v for v in vents if np.hypot(v[0] - cx, v[1] - cy) < 11]) < 2:
            vents.append((x, y))
for k in range(1, NCX):                                       # ranuras de las onzas
    x = ox + RIM + k * CELL
    for y in np.arange(oy + RIM + 4, oy + Dt - RIM - 2, 8.0): vents.append((x, y))
for k in range(1, NCY):
    y = oy + RIM + k * CELL
    for x in np.arange(ox + RIM + 4, ox + Wt - RIM - 2, 8.0): vents.append((x, y))
per = np.linspace(0, 1, 46, endpoint=False)                   # pie de la tableta (rincón con la placa)
for t in per:
    s_ = t * 2 * (Wt + Dt); off_ = 1.05 + HEDGE / slope
    if s_ < Wt: x, y = ox + s_, oy - off_
    elif s_ < Wt + Dt: x, y = ox + Wt + off_, oy + s_ - Wt
    elif s_ < 2 * Wt + Dt: x, y = ox + Wt - (s_ - Wt - Dt), oy + Dt + off_
    else: x, y = ox - off_, oy + Dt - (s_ - 2 * Wt - Dt)
    if ox + 4 < x < ox + Wt - 4 or oy + 4 < y < oy + Dt - 4: vents.append((x, y))
vents = np.array(vents)
keep = []; tr = []
for v in vents:
    if all(np.hypot(*(v - k)) > 2.0 for k in keep): keep.append(v)
vents = np.array(keep)
man = m3.Manifold(m3.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32), tri_verts=np.asarray(mesh.faces, np.uint32)))
holes = m3.Manifold.batch_boolean([m3.Manifold.cylinder(40, VENT / 2, VENT / 2, 12).translate((x, y, -5)) for x, y in vents], m3.OpType.Add)
res = (man - holes).to_mesh()
out = trimesh.Trimesh(np.array(res.vert_properties)[:, :3], np.array(res.tri_verts), process=True)
out.export(sys.argv[1])
e = out.extents
print(f"molde {e[0]:.1f} x {e[1]:.1f} x {e[2]:.1f} mm · {len(vents)} respiraderos de {VENT} mm · {len(out.faces)} tri · cerrado={out.is_watertight}")
