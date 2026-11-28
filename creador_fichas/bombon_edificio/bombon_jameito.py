"""Bombón del jameíto (Munidopsis polymorpha), el cangrejo ciego y albino de los Jameos del Agua (Lanzarote).
Relieve naturalista modelado de forma procedural (vista dorsal), con las proporciones del animal real tomadas de
la foto «Munidopsis polymorpha (Blind albino crab) (Martyx).jpg» (Wikimedia Commons):
caparazón ovalado con surcos transversales y rostro corto, abdomen en anillos con abanico caudal, quelípedos largos
y finos con pinza pequeña, tres pares de patas largas y antenas. Va sobre una placa ovalada de roca volcánica.
Sin contrasalidas: superficie de alturas, molde de una pieza."""
import json, math, os
import numpy as np, cv2, trimesh
import manifold3d as m3d
from manifold3d import Manifold as M, CrossSection as CS

AQUI = os.path.dirname(os.path.abspath(__file__))
RES = 0.05                                     # mm por celda
AX, AY = 24.0, 23.0                            # semiejes de la placa (mm)
BASE = 5.0                                     # grosor de la placa
xs = np.arange(-AX - 0.5, AX + 0.5 + 1e-9, RES); ys = np.arange(-AY - 0.5, AY + 0.5 + 1e-9, RES)
X, Y = np.meshgrid(xs, ys)
H = np.zeros_like(X)                           # relieve del animal (mm sobre la roca)

def cupula(cx, cy, ax, ay, h, pot=0.6, ang=0.0):
    c, s = math.cos(ang), math.sin(ang)
    u = ((X - cx) * c + (Y - cy) * s) / ax; v = (-(X - cx) * s + (Y - cy) * c) / ay
    r2 = u * u + v * v
    return np.where(r2 < 1, h * np.power(np.clip(1 - r2, 0, 1), pot), 0)

def segmento(p0, p1, r0, r1, h0, h1):
    """Artejo: cápsula de sección redondeada que se estrecha de p0 a p1."""
    p0, p1 = np.array(p0, float), np.array(p1, float); d = p1 - p0; L2 = float(d @ d)
    t = np.clip(((X - p0[0]) * d[0] + (Y - p0[1]) * d[1]) / L2, 0, 1)
    qx, qy = p0[0] + t * d[0], p0[1] + t * d[1]
    dist = np.hypot(X - qx, Y - qy); r = r0 + (r1 - r0) * t; h = h0 + (h1 - h0) * t
    return np.where(dist < r, h * np.sqrt(np.clip(1 - (dist / r) ** 2, 0, 1)), 0)

def pata(puntos, r0, r1, h0, h1, nudo=1.15):
    out = np.zeros_like(X); n = len(puntos) - 1
    for i in range(n):
        a, b = i / n, (i + 1) / n
        out = np.maximum(out, segmento(puntos[i], puntos[i + 1], r0 + (r1 - r0) * a, r0 + (r1 - r0) * b, h0 + (h1 - h0) * a, h0 + (h1 - h0) * b))
        if 0 < i:   # articulación ligeramente más gruesa
            out = np.maximum(out, cupula(puntos[i][0], puntos[i][1], (r0 + (r1 - r0) * a) * nudo, (r0 + (r1 - r0) * a) * nudo, h0 + (h1 - h0) * a + 0.08))
    return out

# ---- caparazón (cefalotórax) ----
CX, CY = 0.0, -4.0
cap = cupula(CX, CY, 6.0, 7.6, 3.0, 0.55)
# surco cervical (en V hacia atrás) y surcos transversales de la parte posterior
sur = np.zeros_like(X)
for yy, prof in ((CY + 1.2, 0.35),):
    vline = yy - 0.35 * np.abs(X - CX)
    sur = np.maximum(sur, prof * np.exp(-((Y - vline) / 0.22) ** 2) * (np.abs(X) < 5.2))
for k, yy in enumerate(np.arange(CY - 2.4, CY - 7.0, -1.05)):
    sur = np.maximum(sur, 0.22 * np.exp(-((Y - yy - 0.12 * (X / 6) ** 2 * 4) / 0.16) ** 2))
# región gástrica (dos lóbulos) y cardíaca, suaves
cap = cap + cupula(CX - 1.6, CY + 2.6, 1.9, 2.3, 0.25) + cupula(CX + 1.6, CY + 2.6, 1.9, 2.3, 0.25) + cupula(CX, CY - 1.5, 1.6, 1.4, 0.18)
cap = np.where(cap > 0, np.maximum(cap - sur, 0.05), 0)
# rostro corto y ancho (triángulo redondeado)
rost = segmento((CX, CY + 7.0), (CX, CY + 9.4), 1.3, 0.35, 1.9, 1.1)
# ---- abdomen: 4 anillos que se estrechan, separados por surcos, y abanico caudal ----
abd = np.zeros_like(X)
yy0 = CY - 7.4
anchos = [5.3, 4.9, 4.4]
for i, w in enumerate(anchos):
    yc = yy0 - 0.95 - i * 1.85
    abd = np.maximum(abd, cupula(CX, yc, w, 1.05, 2.25 - 0.22 * i, 0.5))
telson = cupula(CX, yy0 - 7.0, 1.4, 1.6, 1.15, 0.5)
uro_i = cupula(CX - 2.3, yy0 - 6.8, 1.3, 1.8, 0.95, 0.5, ang=0.4)
uro_d = cupula(CX + 2.3, yy0 - 6.8, 1.3, 1.8, 0.95, 0.5, ang=-0.4)
cola = np.maximum.reduce([telson, uro_i, uro_d])
# ---- quelípedos (primer par): largos, finos, pinza pequeña de dos dedos ----
quel = np.zeros_like(X)
for sx in (-1, 1):
    P = [(sx * 4.8, CY + 5.0), (sx * 8.7, CY + 9.8), (sx * 10.3, CY + 15.0), (sx * 10.9, CY + 20.6)]
    quel = np.maximum(quel, pata(P, 1.05, 0.95, 1.95, 1.75))
    palma = segmento(P[-1], (sx * 11.1, CY + 21.4), 1.15, 1.0, 1.85, 1.8)
    dedo_fijo = segmento((sx * 11.3, CY + 21.2), (sx * 12.2, CY + 24.0), 0.55, 0.22, 1.5, 1.1)
    dedo_mov = segmento((sx * 10.7, CY + 21.3), (sx * 10.3, CY + 24.1), 0.55, 0.22, 1.5, 1.1)
    quel = np.maximum.reduce([quel, palma, dedo_fijo, dedo_mov])
# ---- tres pares de patas marchadoras, largas y finas ----
patas = np.zeros_like(X)
for sx in (-1, 1):
    # mero sube y sale; carpo-propodo baja; dáctilo afilado hacia atrás (como en la foto)
    for k, (y0, yr, yc, yp) in enumerate(((CY + 3.4, 4.6, 3.0, -1.8), (CY + 0.9, 2.6, 0.2, -5.6), (CY - 1.6, 0.4, -2.8, -9.4))):
        P = [(sx * 5.4, y0), (sx * (10.6 + 0.3 * k), y0 + yr), (sx * (15.2 + 0.4 * k), y0 + yc), (sx * (17.2 + 0.4 * k), y0 + yp)]
        patas = np.maximum(patas, pata(P, 0.75, 0.32, 1.6, 0.9))
# ---- antenas: finas, en arco hacia delante ----
ant = np.zeros_like(X)
for sx in (-1, 1):
    t = np.linspace(0, 1, 9)
    pts = [(sx * (1.0 + 7.5 * tt ** 1.4), CY + 9.2 + 13.5 * tt - 2.0 * tt ** 3) for tt in t]
    ant = np.maximum(ant, pata(pts, 0.32, 0.2, 0.75, 0.55, nudo=1.0))
    ant = np.maximum(ant, segmento((sx * 1.0, CY + 9.0), (sx * 1.6, CY + 10.4), 0.5, 0.4, 1.3, 1.0))   # pedúnculo
H = np.maximum.reduce([cap, rost, abd, cola, quel, patas, ant])
animal = H > 0.02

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
trimesh.Trimesh(v, f, process=False).export(os.path.join('/mnt/user-data/outputs', 'bombon_jameito.stl'))
np.save('/home/claude/jameito/Z.npy', Z)
print(json.dumps({"mm": [round(float(x), 2) for x in (v.max(0) - v.min(0))], "genus": solido.genus(), "volumen_cm3": round(solido.volume() / 1000, 2),
                  "gramos": round(solido.volume() / 1000 * 1.3, 1), "triangulos": len(f), "relieve_max": round(float(H.max()), 2)}))
