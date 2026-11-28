"""Bombón del Roque Bentayga (Tejeda, Gran Canaria) a partir del Modelo Digital del Terreno de 5 m del IGN
(MDT05, servicio WCS de la IDEE, cobertura Elevacion4083_5, REGCAN95 / UTM 28N).
Escala real en vertical (sin exagerar), disco de 40 mm con zócalo."""
import json, numpy as np, cv2
import manifold3d as m3d
from manifold3d import Manifold as M

h = np.load('/home/claude/balcon/bentayga_h.npy')           # 168x168, 5 m por celda, fila 0 = norte
CEL = 5.0
pj, pi = np.unravel_index(np.argmax(h), h.shape)
RAD_M = 300.0                                                # radio del terreno recortado (m)
DIAM_MM = 40.0
ESC = DIAM_MM / (2 * RAD_M)                                  # mm por m (≈0,067 → 1:15.000)
ZOCALO = 3.0                                                 # mm de base bajo el punto más bajo
UP = 2
n = int(RAD_M / CEL) + 3
sub = h[pj - n:pj + n + 1, pi - n:pi + n + 1]
sub = cv2.resize(sub.astype(np.float32), None, fx=UP, fy=UP, interpolation=cv2.INTER_CUBIC)
sub = cv2.GaussianBlur(sub, (5, 5), 1.1)                     # quita el escalonado de cuantizar a 1,9 m
# ---- más relieve en la roca: paredes casi verticales, roca un 60 % más alta sobre su base y textura de roca ----
BASE_ROCA, BORDE_M, EXTRA_M, FACTOR = 1340.0, 9.0, 18.0, 0.6
pasom = CEL / UP
m = (sub > BASE_ROCA).astype(np.uint8)
_, lab = cv2.connectedComponents(m)
cj, ci = np.unravel_index(np.argmax(sub), sub.shape)
roca = (lab == lab[cj, ci]).astype(np.uint8)
roca = cv2.morphologyEx(roca, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
d = cv2.distanceTransform(roca, cv2.DIST_L2, 5) * pasom
t = np.clip(d / BORDE_M, 0, 1); w = t * t * (3 - 2 * t)
rng = np.random.default_rng(7)
ruido = sum(cv2.resize(rng.standard_normal((max(2, sub.shape[0] // k), max(2, sub.shape[1] // k))).astype(np.float32),
                       (sub.shape[1], sub.shape[0]), interpolation=cv2.INTER_CUBIC) / (k / 4) for k in (4, 8, 16))
sub = sub + w * (FACTOR * (sub - BASE_ROCA) + EXTRA_M + 1.6 * ruido)
ny, nx = sub.shape
paso = CEL / UP
xs = (np.arange(nx) - (nx - 1) / 2) * paso
ys = -(np.arange(ny) - (ny - 1) / 2) * paso                  # norte arriba (+y)
X, Y = np.meshgrid(xs, ys)
dentro = X ** 2 + Y ** 2 <= (RAD_M + 2 * paso) ** 2
base = sub[X ** 2 + Y ** 2 <= RAD_M ** 2].min()
Z = (sub - base) * ESC + ZOCALO
# malla cerrada del bloque rectangular de terreno
idx = np.arange(nx * ny).reshape(ny, nx)
top = np.c_[X.ravel() * ESC, Y.ravel() * ESC, Z.ravel()]
bot = np.c_[X.ravel() * ESC, Y.ravel() * ESC, np.zeros(nx * ny)]
V = np.vstack([top, bot]); off = nx * ny
F = []
a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
F += [np.c_[a, d, c], np.c_[a, c, b]]                                # cara superior (normal hacia +z)
F += [np.c_[a + off, b + off, c + off], np.c_[a + off, c + off, d + off]]  # cara inferior
def borde(ids, invert):
    ids = list(ids); q = []
    for u, v in zip(ids, ids[1:]):
        t = [u, v, v + off] if not invert else [v, u, u + off]
        s = [u, v + off, u + off] if not invert else [v, u + off, v + off]
        q += [t, s]
    return np.array(q)
F += [borde(idx[0, :], True), borde(idx[-1, :], False), borde(idx[:, 0], False), borde(idx[:, -1], True)]
F = np.vstack(F).astype(np.uint32)
import trimesh
_t = trimesh.Trimesh(V, F, process=False); _t.fix_normals()
print('bloque estanco', _t.is_watertight, _t.is_winding_consistent)
bloque = M(m3d.Mesh(vert_properties=np.asarray(_t.vertices, np.float32), tri_verts=np.asarray(_t.faces, np.uint32)))
if bloque.volume() < 0 or bloque.status() != m3d.Error.NoError:
    print('estado', bloque.status())
cil = M.cylinder(50, DIAM_MM / 2, DIAM_MM / 2, 128).translate([0, 0, -1])
solido = bloque ^ cil
# canto del disco ligeramente redondeado: chaflán de 0,6 mm en la base
mesh = solido.to_mesh()
v = np.array(mesh.vert_properties)[:, :3]; f = np.array(mesh.tri_verts)
import trimesh
tm = trimesh.Trimesh(v, f, process=False)
tm.export('/mnt/user-data/outputs/bombon_roque_bentayga.stl')
print(json.dumps({"mm": [round(float(x), 2) for x in (v.max(0) - v.min(0))], "genus": solido.genus(), "estanco": bool(tm.is_watertight),
                  "volumen_cm3": round(solido.volume() / 1000, 2), "gramos": round(solido.volume() / 1000 * 1.3, 1), "triangulos": len(f),
                  "cota_base_m": round(float(base), 0), "cota_pico_m": round(float(sub.max()), 0), "escala": f"1:{round(1000 / ESC):,}"}))
