"""Bombón de la Sabina de El Hierro EN DISCO (versión con base ovalada de roca como el del jameíto).
Original: Bombón de la Sabina de El Hierro (El Sabinar, La Dehesa).
Foto de referencia: «El Hierro Sabinar.JPG» (Wikimedia Commons). Silueta trazada a mano sobre la foto.
Formato: placa-relieve con el contorno de la sabina y su loma de tierra (sin piezas finas que se partan).
- Placa de 3 mm con canto redondeado; relieve hasta +2,8 mm.
- Copa (follaje) en relieve medio con textura; troncos y ramas en relieve alto y abombado, con las vetas
  de la madera sacadas de la luminosidad de la foto; loma de tierra baja."""
import json, numpy as np, cv2, trimesh
import manifold3d as m3d
from manifold3d import Manifold as M, CrossSection as CS
im = cv2.imread('/home/claude/sabina/sabina.jpg')[:533]
Hh, Ww = im.shape[:2]
arbol = [(40,470),(110,481),(200,490),(240,472),(285,442),(300,425),(318,395),(335,362),(355,335),(385,300),(420,268),(470,247),(505,250),(522,264),
         (476,282),(490,330),(503,385),(508,440),(507,472),(560,476),(600,480),(640,466),(680,470),(690,481),(650,491),(600,496),(560,500),
         (645,452),(628,400),(614,330),(606,240),(599,170),(590,110),(575,75),(540,58),(515,40),(505,20),(480,17),(445,33),(420,54),(375,60),
         (340,64),(300,74),(270,72),(230,76),(190,90),(150,120),(120,160),(95,200),(60,228),(30,248),(6,265),(2,300),(10,340),(24,400),(38,440)]
# la raíz derecha va al revés en la lista: se reordena para que el contorno no se cruce
import math as _m
loma = [(int(372 + 352 * _m.cos(t)), int(497 + (28 if _m.sin(t) > 0 else 30) * _m.sin(t))) for t in np.linspace(0, 2 * _m.pi, 60, endpoint=False)]   # loma de tierra: óvalo bajo todo el árbol
mask = np.zeros((Hh, Ww), np.uint8)
pol = np.zeros_like(mask); cv2.fillPoly(pol, [np.array(arbol, np.int32)], 1)
# silueta afinada con GrabCut a partir del trazado a mano (recoge ramas y bordes de la copa)
mask = np.load('/home/claude/sabina/mask_arbol.npy').astype(np.uint8)
mask |= (pol & (np.mgrid[0:Hh, 0:Ww][0] > 440)).astype(np.uint8)      # raíces del trazado
mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
# huecos pequeños (cielo entre ramas) se rellenan: en chocolate serían agujeros frágiles
inv = (1 - mask).astype(np.uint8); n_, lab_, st_, _ = cv2.connectedComponentsWithStats(inv, connectivity=4)
for k in range(1, n_):
    x_, y_, w_, h_, a_ = st_[k]
    if a_ < 900 and x_ > 0 and y_ > 0 and x_ + w_ < Ww and y_ + h_ < Hh: mask[lab_ == k] = 1
loma_m = np.zeros_like(mask); cv2.fillPoly(loma_m, [np.array(loma, np.int32)], 1)
cont = ((mask | loma_m) > 0).astype(np.uint8)
cont = cv2.morphologyEx(cont, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
cont = cv2.morphologyEx(cont, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
cont = (cv2.GaussianBlur(cont.astype(np.float32), (0, 0), 2.5) > 0.5).astype(np.uint8)          # contorno suave, sin dientes
cv2.imwrite('/home/claude/sabina/contorno.png', cont * 255)
# --- clases dentro del árbol ---
hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV).astype(np.float32); Hc, Sc, Vc = hsv[..., 0], hsv[..., 1], hsv[..., 2]
g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
verde = ((Hc > 25) & (Hc < 75) & (Sc > 50)) | (Vc < 70)
madera = (~verde) & (Sc < 80) & (Vc > 95) & (mask > 0)
madera = cv2.morphologyEx(madera.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
madera = cv2.morphologyEx(madera, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
n_m, l_m, st_m, _ = cv2.connectedComponentsWithStats(madera)
madera = np.isin(l_m, 1 + np.nonzero(st_m[1:, 4] >= 60)[0]).astype(np.uint8)      # sin islotes sueltos (picos)
follaje = ((mask > 0) & (madera == 0)).astype(np.uint8)
# --- alturas (mm sobre la placa) ---
S = 46.0 / 720.0                         # mm por px
dist_m = cv2.distanceTransform(madera, cv2.DIST_L2, 5) * S          # mm al borde de la madera
abomb = np.sqrt(np.clip(dist_m / 1.2, 0, 1))                         # sección abombada de troncos y ramas
vetas = g - cv2.GaussianBlur(g, (0, 0), 3)                          # vetas: detalle fino de la luminosidad
rel_madera = 1.2 + 1.5 * abomb + 0.010 * np.clip(vetas, -25, 25)
lum_f = cv2.GaussianBlur(g, (0, 0), 1.5)
dist_f = cv2.distanceTransform(mask, cv2.DIST_L2, 5) * S
rel_follaje = 0.45 + 0.45 * np.sqrt(np.clip(dist_f / 2.0, 0, 1)) \
              + 0.15 * np.clip(cv2.GaussianBlur(g, (0, 0), 1.2) - cv2.GaussianBlur(g, (0, 0), 4), -15, 15) / 15
rel = np.zeros((Hh, Ww), np.float32)
rel = np.where(loma_m > 0, 0.25 + 0.15 * np.clip((g - cv2.GaussianBlur(g, (0, 0), 5)) / 20, -1, 1), rel)
rel = np.where(follaje > 0, rel_follaje, rel)
rel = np.where(madera > 0, rel_madera, rel)
rel = cv2.GaussianBlur(rel, (0, 0), 1.3)
d_borde = cv2.distanceTransform(cont, cv2.DIST_L2, 5) * S
t_ = np.clip(d_borde / 0.9, 0, 1); rel = rel * (t_ * t_ * (3 - 2 * t_))      # el relieve baja suave hacia el canto
rel = np.where(cont > 0, rel, 0)

# ================= versión en disco: la sabina en relieve sobre una placa ovalada de roca =================
import math, os
RES = 0.05
AX, AY = 24.0, 23.0
BASE = 5.0
ANCHO_ARBOL = 39.0                                   # mm que ocupa la sabina (con su loma) dentro del óvalo
ys0, xs0 = np.nonzero(cont)
cxp, cyp = (xs0.min() + xs0.max()) / 2, (ys0.min() + ys0.max()) / 2
Sd = ANCHO_ARBOL / (xs0.max() - xs0.min())           # mm por px de la foto en el disco
xs = np.arange(-AX - 0.5, AX + 0.5 + 1e-9, RES); ys = np.arange(-AY - 0.5, AY + 0.5 + 1e-9, RES)
X, Y = np.meshgrid(xs, ys)
DY = -1.0                                            # la sabina algo baja, centrada a ojo en el óvalo
mapx = (X / Sd + cxp).astype(np.float32); mapy = (cyp - (Y - DY) / Sd).astype(np.float32)
H = cv2.remap(rel.astype(np.float32), mapx, mapy, cv2.INTER_LINEAR, borderValue=0)
animal = cv2.remap(cont.astype(np.float32), mapx, mapy, cv2.INTER_LINEAR, borderValue=0) > 0.5
# comprobación: la silueta queda dentro del óvalo con 1,5 mm de margen
fuera = animal & (((X / (AX - 1.5)) ** 2 + (Y / (AY - 1.5)) ** 2) > 1)
print('celdas de la sabina fuera del margen:', int(fuera.sum()))
# ---- placa de roca volcánica (lava porosa) ----
rng = np.random.default_rng(5)
def ruido(escala_mm):
    n = max(4, int((2 * AX + 1) / escala_mm))
    m = int(n * len(ys) / len(xs)) + 1
    return cv2.resize(rng.standard_normal((m, n)).astype(np.float32), (len(xs), len(ys)), interpolation=cv2.INTER_CUBIC)
roca = 0.22 * ruido(4.0) + 0.12 * ruido(1.6) + 0.06 * ruido(0.6)
poros = (ruido(0.35) > 1.7).astype(np.float32)
roca = roca - 0.18 * cv2.GaussianBlur(poros, (0, 0), 1.5) * 3
roca = cv2.GaussianBlur(roca, (0, 0), 1.0)
roca = roca - roca.min()
# junto al animal, la roca se aplana un poco para que la silueta se lea limpia
cerca = cv2.GaussianBlur(cv2.dilate(animal.astype(np.uint8), np.ones((15, 15), np.uint8)).astype(np.float32), (0, 0), 6)
roca = roca * (1 - 0.6 * cerca)
roca_bajo = cv2.GaussianBlur(roca, (0, 0), 25)          # bajo el animal: sin poros ni grano
mezcla = cv2.GaussianBlur(animal.astype(np.float32), (0, 0), 2)
Z = BASE + roca * (1 - mezcla) + roca_bajo * mezcla + H
# ---- malla: bloque de alturas recortado con el óvalo, cantos redondeados ----
ny, nx = Z.shape; idx = np.arange(ny * nx).reshape(ny, nx)
top = np.c_[X.ravel(), Y.ravel(), Z.ravel()]; bot = top.copy(); bot[:, 2] = 0
V = np.vstack([top, bot]); off = ny * nx
a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
F = [np.c_[a, b, c], np.c_[a, c, d], np.c_[a + off, c + off, b + off], np.c_[a + off, d + off, c + off]]
for ids in (idx[0, :], idx[-1, :], idx[:, 0], idx[:, -1]):
    ids = list(ids)
    F.append(np.array([[u, v, v + off] for u, v in zip(ids, ids[1:])] + [[u, v + off, u + off] for u, v in zip(ids, ids[1:])]))
t = trimesh.Trimesh(V, np.vstack(F), process=False); t.fix_normals()
bloque = M(m3d.Mesh(vert_properties=np.asarray(t.vertices, np.float32), tri_verts=np.asarray(t.faces, np.uint32)))
ovalo = CS.circle(1.0, 160).scale([AX, AY])
capas = []
R = 0.8
for k in range(8):
    z0 = k * 0.1; ins = R - math.sqrt(max(0, R * R - (R - z0 - 0.05) ** 2))
    capas.append(M.extrude(ovalo.offset(-ins, m3d.JoinType.Round), 0.1).translate([0, 0, z0]))
capas.append(M.extrude(ovalo, 30).translate([0, 0, 0.8]))
solido = bloque ^ M.batch_boolean(capas, m3d.OpType.Add)
solido = max(solido.decompose(), key=lambda p: p.volume()).simplify(0.008)
mesh = solido.to_mesh(); v = np.array(mesh.vert_properties)[:, :3]; f = np.array(mesh.tri_verts)
trimesh.Trimesh(v, f, process=False).export(os.path.join('/mnt/user-data/outputs', 'bombon_sabina_el_hierro_disco.stl'))
np.save('/home/claude/sabina/Z_disco.npy', Z)
print(json.dumps({"mm": [round(float(x), 2) for x in (v.max(0) - v.min(0))], "genus": solido.genus(), "volumen_cm3": round(solido.volume() / 1000, 2),
                  "gramos": round(solido.volume() / 1000 * 1.3, 1), "triangulos": len(f), "relieve_max": round(float(H.max()), 2)}))
