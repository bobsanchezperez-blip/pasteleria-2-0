"""Bombón semiesférico (alargado) con la caracola áurea en sobrerrelieve de 2 mm, envuelta sobre la cúpula.

- Cúpula: medio elipsoide (R = 19,42 mm deja la base en Ø 40 mm con la falda) y altura H; donde la pared llega a 80° sigue una falda recta
  con 10° de desmoldeo hasta la base.
- Caracola: dibujo en planta (vista lateral de la concha) con vueltas que decrecen en proporción áurea (1/φ),
  suturas marcadas y el lóbulo de la última vuelta. Se aplica a lo largo de la normal de la cúpula y
  centrada en el polo, medida sobre la superficie (no proyectada), de modo que sigue el contorno.
- Salida: STL binario cerrado, en milímetros, con la base plana en z = 0.
"""
import json, struct, sys
import numpy as np
from scipy import ndimage

P = dict(R=19.42, H=30.0, relieve=2.0, draft=10.0, largo=30.0, giro=0.0)
P.update(json.loads(sys.argv[1]) if len(sys.argv) > 1 else {})
PHI = (1 + 5 ** 0.5) / 2
REL = P["relieve"]
C = P["H"] - REL                    # la caracola llega justo a la altura pedida

# ---- 1. perfil de la cúpula (r → z) con falda de desmoldeo
K = 1 / np.tan(np.radians(P["draft"]))
rr = np.linspace(0, P["R"], 40001)
zz = C * np.sqrt(np.clip(1 - (rr / P["R"]) ** 2, 0, 1))
slope = -np.gradient(zz, rr)
i1 = int(np.argmax(slope >= K)); r1, z1 = rr[i1], zz[i1]
RB = r1 + z1 / K                    # radio real de la base
def zr(r):
    r = np.asarray(r, float)
    return np.where(r <= r1, C * np.sqrt(np.clip(1 - (np.minimum(r, r1) / P["R"]) ** 2, 0, 1)), np.maximum(0, z1 - (r - r1) * K))
def dzr(r):
    r = np.asarray(r, float); rc = np.minimum(r, r1 - 1e-9)
    return np.where(r <= r1, -C * rc / (P["R"] ** 2 * np.sqrt(np.clip(1 - (rc / P["R"]) ** 2, 1e-12, 1))), -K)
# longitud de arco sobre la cúpula desde el polo
ds = np.sqrt(1 + np.gradient(zr(rr), rr) ** 2); S = np.concatenate([[0], np.cumsum((ds[1:] + ds[:-1]) / 2 * np.diff(rr))])
arc = lambda r: np.interp(r, rr, S)

# ---- 2. la caracola en planta (vista lateral), en mm, raster de 0,04 mm
L = P["largo"]; px = 0.04
nx, ny = int(L * 1.15 / px), int(L * 0.85 / px)
u = (np.arange(nx) - nx / 2) * px; v = (np.arange(ny) - ny / 2) * px
U, V = np.meshgrid(u, v)
th = np.radians(P["giro"]); U, V = U * np.cos(th) + V * np.sin(th), -U * np.sin(th) + V * np.cos(th)
k_scale = L / 30.0
shapes = []                          # (cx, cy, rx, ry, altura)
rx, ry = 7.6 * k_scale, 7.4 * k_scale
cx, cy = 3.2 * k_scale, 0.9 * k_scale
shapes.append((cx, cy, rx, ry, 1.0))                                   # última vuelta (cuerpo)
for k in range(1, 7):                                                   # espira: cada vuelta 1/φ de la anterior
    nrx, nry = rx / PHI, ry / PHI
    cx = cx - (rx * 0.80 + nrx * 0.35); cy = cy - 0.15 * k_scale / k
    rx, ry = nrx, nry
    shapes.append((cx, cy, rx * 1.05, ry, max(0.42, PHI ** (-0.55 * k))))
shapes.append((7.9 * k_scale, -3.3 * k_scale, 5.6 * k_scale, 4.4 * k_scale, 0.92))   # lóbulo de la abertura
Hs = []
for (sx, sy, a, b, hh) in shapes:
    d2 = ((U - sx) / a) ** 2 + ((V - sy) / b) ** 2
    Hs.append(np.where(d2 < 1, hh * np.sqrt(np.clip(1 - d2, 0, 1)) ** 0.8, 0.0))
Hs = np.stack(Hs)
top2 = np.sort(Hs, axis=0)[-2:]; hmax, hsec = top2[1], top2[0]
relief = hmax.copy()
sutura = 0.22 * np.exp(-((hmax - hsec) / 0.06) ** 2) * (hsec > 0.05)      # surcos donde se tocan dos vueltas
relief = relief - sutura
inside = hmax > 0
dist = ndimage.distance_transform_edt(inside) * px                        # bordes con pendiente limitada (≈ 50°)
relief = np.minimum(relief * REL, dist * 1.2)
relief = ndimage.gaussian_filter(np.clip(relief, 0, None), 1.6)
relief *= REL / relief.max()
def rel_at(x, y):                                                         # bilineal en el raster
    fx = np.clip(x / px + nx / 2, 0, nx - 1.001); fy = np.clip(y / px + ny / 2, 0, ny - 1.001)
    return ndimage.map_coordinates(relief, [fy.ravel(), fx.ravel()], order=1, mode="constant").reshape(np.shape(x))

# ---- 3. superficie desplazada por el relieve a lo largo de la normal (muestreo denso)
P.setdefault("desmoldeo_relieve", 5.0)
nr0, na0 = 1100, 4200
rs0 = np.linspace(0, RB, nr0); ph0 = np.linspace(0, 2 * np.pi, na0, endpoint=False)
Rg, PH = np.meshgrid(rs0, ph0, indexing="ij")
s = arc(Rg); h = rel_at(s * np.cos(PH), s * np.sin(PH))
dz = dzr(Rg); nrm = np.sqrt(1 + dz ** 2)
Xd = (Rg + h * (-dz / nrm)) * np.cos(PH); Yd = (Rg + h * (-dz / nrm)) * np.sin(PH); Zd = zr(Rg) + h / nrm
# ---- 4. lo que el molde puede soltar: la envolvente vista desde arriba (rellena cualquier contrasalida)
#         y una pendiente máxima de 90° − desmoldeo en todo el relieve (dilatación con un cono)
cell = 0.04; half = RB + 2.5; G = int(2 * half / cell) + 1
gx = np.arange(G) * cell - half
base_hf = zr(np.hypot(*np.meshgrid(gx, gx)))
# lo que el relieve sube sobre la cúpula, medido en la posición exacta de cada punto (sin error de rejilla)
dlt = np.full((G, G), -1.0)
ix = np.clip(np.rint((Xd.ravel() + half) / cell).astype(int), 0, G - 1); iy = np.clip(np.rint((Yd.ravel() + half) / cell).astype(int), 0, G - 1)
np.maximum.at(dlt, (iy, ix), Zd.ravel() - zr(np.hypot(Xd.ravel(), Yd.ravel())))
for _ in range(4):                                        # huecos del muestreo
    hole = dlt < 0; dlt = np.where(hole, ndimage.grey_dilation(dlt, size=3), dlt)
dlt = np.maximum(dlt, 0)
kk = np.tan(np.radians(90 - P["desmoldeo_relieve"])) * cell
rad = 40; yy, xx = np.mgrid[-rad:rad + 1, -rad:rad + 1]; dd = np.hypot(xx, yy)
cone = np.where(dd <= rad, -kk * dd, -1e9)
hf = ndimage.grey_dilation(base_hf + dlt, structure=cone) - base_hf     # contrasalidas rellenas, pendiente máxima 85°
hf = np.where(hf < 1e-4, 0.0, hf)
def top_at(x, y):
    fx = (x + half) / cell; fy = (y + half) / cell
    return ndimage.map_coordinates(hf, [fy.ravel(), fx.ravel()], order=1).reshape(np.shape(x))
# radio real del pie: donde la envolvente vuelve a cero (la falda del bombón no cambia: el relieve no llega allí)
nr, na = 480, 1600
t = np.linspace(0, 1, nr); rs = RB * (1 - (1 - t) ** 1.25); rs = rs[1:]
ph = np.linspace(0, 2 * np.pi, na, endpoint=False)
Rg, PH = np.meshgrid(rs, ph, indexing="ij")
X, Y = Rg * np.cos(PH), Rg * np.sin(PH); Z = zr(Rg) + np.where(Rg < r1 - 0.5, top_at(X, Y), 0.0); Z[-1] = 0
pole = np.array([[0, 0, C + float(top_at(np.array(0.0), np.array(0.0)))]])
Vt = np.vstack([pole, [[0, 0, 0]], np.column_stack([X.ravel(), Y.ravel(), Z.ravel()])])
idx = lambda i, j: 2 + i * na + (j % na); j = np.arange(na); F = [np.column_stack([np.zeros(na, int), idx(0, j), idx(0, j + 1)])]
for i in range(nr - 2):
    a, b, c, d = idx(i, j), idx(i, j + 1), idx(i + 1, j), idx(i + 1, j + 1)
    F += [np.column_stack([a, c, b]), np.column_stack([b, c, d])]
F.append(np.column_stack([np.ones(na, int), idx(nr - 2, j + 1), idx(nr - 2, j)]))
F = np.vstack(F)
tri = Vt[F]; n_ = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); ln = np.linalg.norm(n_, axis=1); ok = ln > 1e-12
nn = n_ / ln[:, None].clip(1e-12)
topf = ok & (np.abs(tri[:, :, 2]).max(1) > 1e-6)                              # caras de arriba (sin la base)
draft_min = float(np.degrees(np.arcsin(np.clip(nn[topf, 2], -1, 1))).min())   # ángulo de la cara con la dirección de desmoldeo
vol = np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6
out = sys.argv[2] if len(sys.argv) > 2 else "bombon_caracola_aurea.stl"
rec = np.zeros(len(F), dtype=[("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]); rec["n"] = nn; rec["v"] = tri.reshape(-1, 9)
with open(out, "wb") as fh:
    fh.write(b"Pasteleria 2.0 - bombon caracola aurea (mm)".ljust(80, b" ")); fh.write(struct.pack("<I", len(F))); fh.write(rec.tobytes())
e = np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1); _, cnt = np.unique(e, axis=0, return_counts=True)
print(json.dumps({"base_mm": round(2 * RB, 2), "alto_mm": round(float(Vt[:, 2].max()), 2), "volumen_ml": round(vol / 1000, 2),
                  "relieve_max_mm": round(float(relief.max()), 2), "triangulos": len(F), "aristas_abiertas": int((cnt != 2).sum()),
                  "desmoldeo_min_grados": round(draft_min, 1), "caras_con_contrasalida": int((nn[topf, 2] <= 0).sum())}))
np.save("relieve_planta.npy", relief)
