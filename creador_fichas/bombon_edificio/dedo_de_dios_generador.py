"""Bombón del Dedo de Dios (Roque Partido, Agaete) antes de la tormenta Delta (nov. 2005).
Silueta calcada de la foto de Wikimedia Commons «Dedo de Dios am 30.09.2005» (CC BY-SA) y
textura de estratos sacada de la propia foto. Uso: python dedo_de_dios_gen.py foto_2005.png salida.stl"""
import sys, numpy as np, cv2, trimesh
from PIL import Image
from scipy import ndimage as nd
from skimage import measure
I = np.asarray(Image.open(sys.argv[1]).convert('RGB')).astype(np.float32)
Lum = I.mean(2); Ls = cv2.GaussianBlur(Lum, (0, 0), 1.5)
m = cv2.morphologyEx((Ls < 118).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5)))
n, lab, st, _ = cv2.connectedComponentsWithStats(m)
sil = nd.binary_fill_holes(lab == lab[100, 435])
# limpieza: piedras del fondo pegadas al dedo, acantilado de la derecha y plataforma
sil[:235, :405] = False; sil[:235, 466:] = False
sil[:, 648:] = False
TOP, FOOT = 30, 655                                  # filas: punta del dedo / pie del roque
sil[FOOT:] = False
sil = cv2.morphologyEx(sil.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5))).astype(bool)
nl, lb = cv2.connectedComponents(sil.astype(np.uint8)); sil = lb == lb[100, 435]
low = cv2.morphologyEx(sil.astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))).astype(bool)
sil[240:] = low[240:]                                   # sin repisas ni salientes de un píxel en la base
# dedo calcado a mano sobre la foto (fila, centro, ancho en píxeles): cabeza redondeada, cuerpo y cuello
PERFIL = [(30, 431, 8), (36, 431, 18), (44, 436, 38), (60, 432, 41), (100, 436, 45), (140, 434, 44),
          (156, 434, 37), (172, 430, 34), (188, 428, 29), (204, 427, 26), (212, 427, 27), (222, 430, 34), (232, 442, 66)]
pr = np.array(PERFIL, float)
sil[:232] = False
for r in range(30, 233):
    c = np.interp(r, pr[:, 0], pr[:, 1]); w = np.interp(r, pr[:, 0], pr[:, 2])
    sil[r, int(round(c - w / 2)):int(round(c + w / 2)) + 1] = True
# textura de la foto (estratos y grietas)
hp = cv2.GaussianBlur(Lum, (0, 0), 1.2) - cv2.GaussianBlur(Lum, (0, 0), 6); hp = np.clip(hp / (np.percentile(np.abs(hp[sil]), 95) + 1e-6), -1, 1)
# ---- escala: roque de 40 mm
HZ = 40.0; sz = HZ / (FOOT - TOP); sx = sz / 1.4      # la foto está tomada desde lo alto: se recupera la altura real
cols = np.where(sil.any(0))[0]; c0, c1 = cols.min(), cols.max()
V = 0.11
xs = np.arange((c0 - 5 - 220) * sx, (c1 + 5 - c0 + 30) * sx + (c0 - 220) * sx, V)   # deja sitio a la plataforma de la izquierda
xs = np.arange(-12.0, (c1 - c0) * sx + 2.0, V)
ys = np.arange(-9.0, 9.0, V); zs = np.arange(-3.2, HZ + 0.8, V)
nx, ny, nz = len(xs), len(ys), len(zs)
# silueta frontal remuestreada a la rejilla del modelo (x, z)
Xs, Zs = np.meshgrid(xs, zs, indexing='ij')
col_ = np.clip(np.round(c0 + Xs / sx).astype(int), 0, sil.shape[1] - 1)
row_ = np.clip(np.round(FOOT - Zs / sz).astype(int), 0, sil.shape[0] - 1)
S = sil[row_, col_] & (Zs >= 0) & (Zs <= HZ)
TX = hp[row_, col_]
# el dedo nunca más fino de 2,3 mm (resistencia del chocolate)
for k in np.where(zs > 25.0)[0]:
    on = np.where(S[:, k])[0]
    if len(on):
        c = (xs[on.min()] + xs[on.max()]) / 2
        w = max(xs[on.max()] - xs[on.min()], 2.4 * np.sqrt(np.clip((HZ + 0.15 - zs[k]) / 1.25, 0, 1)))   # cabeza redondeada
        S[:, k] |= np.abs(xs - c) <= w / 2
# grosor en profundidad a partir de la propia silueta (inflado elíptico, continuo, sin escalones)
k0 = int(np.argmax(zs >= 0.15)); npad = int(4.0 / V)
Se = S.copy(); Se[:, :k0] = S[:, k0:k0 + 1]; S[:, :k0] &= False                       # el pie continúa bajo el mar: sin socavón
Se = np.concatenate([np.repeat(Se[:, :1], npad, 1), Se], 1)
DT = nd.distance_transform_edt(Se)[:, npad:] * V
Rm = nd.maximum_filter(DT, size=int(3.0 / V))
f = 0.62 + 0.36 * np.clip((Zs - 25) / 5, 0, 1)
HD = f * np.sqrt(np.clip(2 * DT * Rm - DT ** 2, 0, None))
HD = nd.gaussian_filter(HD, 1.5) * S
HD = HD + (0.13 - 0.11 * np.clip((Zs - 22) / 4, 0, 1)) * TX * (HD > 0.3)
yc = 0.25 * np.sin(zs * 0.15)
occ = np.abs(ys[None, :, None] - yc[None, None, :]) < HD[:, None, :]
# ---- estratos inclinados (lavas superpuestas), surcos finos en la parte maciza
X3, Z3 = np.meshgrid(xs, zs, indexing='ij')
ph = Z3 + 0.22 * X3 + 0.35 * np.sin(X3 * 0.7) + 0.25 * np.sin(Z3 * 0.37 + X3 * 0.2)
strata = (np.mod(ph, 1.6) < 0.12) & (Z3 < 21) & (Z3 > 0.8) & False   # la textura de la foto ya marca los estratos
shell = occ & ~nd.binary_erosion(occ, iterations=1)
occ &= ~(shell & strata[:, None, :])
# ---- peana: plataforma de roca hacia la izquierda (como en la foto) y mar alrededor
X, Yg = np.meshgrid(xs, ys, indexing='ij')
cx0 = (c1 - c0) * sx * 0.55
plat = (((X - cx0 + 3) / 17.0) ** 2 + (Yg / 8.0) ** 2) < 1
rng = np.random.default_rng(3)
for k, z in enumerate(zs):
    if -3.0 <= z <= 0.2: occ[:, :, k] |= plat
hl = np.zeros_like(X)                                   # alturas: laja de la plataforma (izquierda) y callaos abombados
lj = 1 - (((X - 3) / 8.0) ** 2 + ((Yg + 1.0) / 4.0) ** 2)
hl = np.maximum(hl, np.where(lj > 0, 0.55 + 0.15 * np.sin(X * 1.3) * np.cos(Yg * 0.9), 0))
for _ in range(11):
    a = rng.uniform(0, 2 * np.pi); px, py = cx0 - 3 + 14.3 * np.cos(a), 6.5 * np.sin(a); rr_ = rng.uniform(0.7, 1.4)
    q = 1 - ((X - px) ** 2 + (Yg - py) ** 2) / rr_ ** 2
    hl = np.maximum(hl, np.where(q > 0, 0.2 + rr_ * 0.75 * np.sqrt(np.clip(q, 0, 1)), 0))
hl *= plat
for k, z in enumerate(zs):
    if 0.2 < z: occ[:, :, k] |= (hl > z)
occ[:, :, zs < -3.0] = False
lab3, nl3 = nd.label(occ); occ = lab3 == (1 + np.argmax(nd.sum(occ, lab3, range(1, nl3 + 1))))
fld = nd.gaussian_filter(occ.astype(np.float32), 0.9)
fld[0] = fld[-1] = 0; fld[:, 0] = fld[:, -1] = 0; fld[:, :, 0] = fld[:, :, -1] = 0
v, f, _, _ = measure.marching_cubes(fld, 0.5, spacing=(V, V, V))
mesh = trimesh.Trimesh(v, f, process=True)
mesh = max(mesh.split(only_watertight=False), key=lambda s: len(s.faces)); trimesh.repair.fix_normals(mesh)
mesh.apply_translation(-mesh.bounds[0])
mesh.export(sys.argv[2]); e = mesh.extents
print(f"{e[0]:.1f} x {e[1]:.1f} x {e[2]:.1f} mm · {mesh.volume/1000*1.3:.1f} g · {len(mesh.faces)} tri · cerrado={mesh.is_watertight}")
