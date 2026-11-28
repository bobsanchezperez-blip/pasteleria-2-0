"""Bombón del Roque Nublo con el modelo 3D detallado NUBLO_3.obj (Houdini) encajado en el terreno real.
- NUBLO_3.obj: Roque Nublo, La Rana y la meseta de El Tablón (recorte circular de 85 unidades).
- Encaje automático sobre el MDT de 5 m del IGN: escala, giro y posición que minimizan la diferencia de cotas de la
  meseta. Resultado: 1 unidad = 1,341 m, giro −27,7°, cima del Nublo a 1.812 m (la real, 1.813 m).
- El bombón es una sola superficie de alturas a 0,5 m (≈0,11 mm): dentro del recorte del OBJ manda el OBJ (su cara
  superior, vista desde arriba), fuera el MDT tal cual; entre ambos, un empalme de 8 m.
  Al ser una superficie de alturas no tiene contrasalidas: desmolda en molde de una pieza.
Tableta de 31,7 × 44 mm (lado largo N-S), escala 1:4.545."""
import json, math
import numpy as np, cv2, trimesh

import os
AQUI = os.path.dirname(os.path.abspath(__file__))
OBJ = os.path.join(AQUI, 'NUBLO_3.obj')
_, S_OBJ, GIRO, TX, TY, TZ = np.load(os.path.join(AQUI, 'nublo_ajuste_obj.npy'))
h5 = np.load(os.path.join(AQUI, 'nublo_mdt05_5m.npy'))
HX, HY, CY = 72.0, 100.0, -22.0
ESC = 44.0 / (2 * HY)
ZOC = 3.0
PASO = 0.5                                                       # rejilla final (m)

# --- MDT a la rejilla final (solo interpolación bicúbica) ---
pj, pi = np.unravel_index(np.argmax(h5), h5.shape)
xs = np.arange(-HX, HX + 1e-6, PASO); ys = np.arange(CY + HY, CY - HY - 1e-6, -PASO)
X, Y = np.meshgrid(xs, ys)
mapx = (X / 5.0 + pi).astype(np.float32); mapy = (-Y / 5.0 + pj).astype(np.float32)
h = cv2.remap(h5.astype(np.float32), mapx, mapy, cv2.INTER_CUBIC)

# --- OBJ en coordenadas del terreno y su cara superior por rayos verticales ---
ob = trimesh.load(OBJ, force='mesh', process=True)
th = math.radians(GIRO); c, s = math.cos(th), math.sin(th)
V = np.asarray(ob.vertices, float) * S_OBJ
V = np.c_[c * V[:, 0] - s * V[:, 1] + TX, s * V[:, 0] + c * V[:, 1] + TY, V[:, 2] + TZ]
ob = trimesh.Trimesh(V, ob.faces, process=False)
R_OBJ = 42.39 * S_OBJ
d_c = np.hypot(X - TX, Y - TY)
dentro = d_c <= R_OBJ + 0.5
# cara superior: máximo de cotas del OBJ por celda (vértices, centros y puntos medios de aristas de cada triángulo)
T = ob.triangles
pts = np.vstack([ob.vertices, T.mean(1), (T[:, 0] + T[:, 1]) / 2, (T[:, 1] + T[:, 2]) / 2, (T[:, 2] + T[:, 0]) / 2])
ci = np.round((pts[:, 0] - xs[0]) / PASO).astype(int); ri = np.round((ys[0] - pts[:, 1]) / PASO).astype(int)
okp = (ci >= 0) & (ci < len(xs)) & (ri >= 0) & (ri < len(ys))
H_OBJ = np.full(h.shape, -np.inf); np.maximum.at(H_OBJ, (ri[okp], ci[okp]), pts[okp, 2])
huecos = (~np.isfinite(H_OBJ)) & dentro
H_OBJ[~np.isfinite(H_OBJ)] = np.nan
idx_ray = np.nonzero(~huecos[dentro])[0]; orig = np.nonzero(dentro.ravel())[0]
if huecos.any():                                      # celdas sin punto: se rellenan con las vecinas
    base_ = np.nan_to_num(H_OBJ, nan=float(np.nanmin(H_OBJ)))
    H_OBJ = cv2.inpaint(((base_ - 1600) * 50).clip(0, 65535).astype(np.uint16), huecos.astype(np.uint8), 2, cv2.INPAINT_TELEA).astype(float) / 50 + 1600
# el corte del OBJ deja láminas de roca de 1-2 m de grueso (frágiles en chocolate y que no existen): se quitan con una apertura de 3 m
abierta = cv2.morphologyEx(np.nan_to_num(H_OBJ, nan=0).astype(np.float32), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
H_OBJ = np.where(np.isfinite(H_OBJ), abierta, H_OBJ)
borde = np.nanmedian(H_OBJ[(d_c > R_OBJ - 4) & (d_c < R_OBJ - 1.5)])
H_OBJ = np.where(np.isnan(H_OBJ), borde, H_OBJ)

# --- fuera del OBJ, el MDT de 5 m prolonga el roque como una loma redondeada (no existe: las paredes son verticales
#     y el roque entero está en el OBJ). Solo ahí se sustituye por la meseta que la rodea. ---
roca_mdt = (h > 1765).astype(np.uint8)
_, lab = cv2.connectedComponents(roca_mdt)
jj, ii = np.unravel_index(np.argmax(h), h.shape); roca_mdt = (lab == lab[jj, ii]).astype(np.uint8)
roca_mdt = cv2.dilate(roca_mdt, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25)))      # +6 m de falda
quitar = (roca_mdt > 0) & (d_c > R_OBJ - 3)
if quitar.any():
    # se rellena toda la loma (también la parte bajo el círculo) desde la meseta que la rodea
    rel = cv2.inpaint(((h - 1600) * 50).clip(0, 65535).astype(np.uint16), roca_mdt, 10, cv2.INPAINT_NS).astype(float) / 50 + 1600
    rel = cv2.GaussianBlur(rel.astype(np.float32), (0, 0), 3)
    h = np.where(quitar, np.minimum(h, rel), h)
print('celdas de loma ficticia sustituidas fuera del OBJ:', int(quitar.sum()))
# --- empalme suave entre el modelo y el terreno ---
# 1) El suelo del OBJ (sin rocas) y el MDT no están a la misma cota en el borde del círculo: la diferencia se reparte
#    hacia fuera en 30 m, subiendo o bajando el MDT poco a poco, para que no quede un escalón.
suelo_obj = cv2.erode(H_OBJ.astype(np.float32), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (37, 37)))   # suelo: mínimo en 18 m
suelo_obj = cv2.GaussianBlur(suelo_obj, (0, 0), 4.0)
anillo = (d_c > R_OBJ - 10) & (d_c < R_OBJ - 3)
dif = np.zeros_like(h, dtype=np.float32); dif[anillo] = (suelo_obj - h)[anillo]
pesos = cv2.GaussianBlur(anillo.astype(np.float32), (0, 0), 6); dif_s = cv2.GaussianBlur(dif, (0, 0), 6) / np.maximum(pesos, 1e-3)
dif_s = np.where(pesos > 1e-3, dif_s, 0)
dif_s = cv2.inpaint(((dif_s + 50) * 500).clip(0, 65535).astype(np.uint16), (pesos <= 0.02).astype(np.uint8), 8, cv2.INPAINT_TELEA).astype(float) / 500 - 50
caida = np.clip(1 - (d_c - (R_OBJ - 3)) / 30.0, 0, 1); caida = caida * caida * (3 - 2 * caida)
h_aj = h + dif_s * caida
# 2) Los últimos 12 m del círculo del OBJ pasan de su relieve al terreno ajustado; en el empalme solo se lleva el suelo.
t = np.clip((d_c - (R_OBJ - 14)) / 13.0, 0, 1); w = t * t * (3 - 2 * t)
h_fin = (1 - w) * H_OBJ + w * h_aj
# 3) suavizado del anillo de unión (solo ahí)
banda = cv2.GaussianBlur(((d_c > R_OBJ - 16) & (d_c < R_OBJ + 22)).astype(np.float32), (0, 0), 3)
banda *= ~cv2.dilate(((H_OBJ - suelo_obj) > 15).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
h_fin = h_fin * (1 - banda) + cv2.GaussianBlur(h_fin.astype(np.float32), (0, 0), 2.5) * banda

# 4) las rocas del OBJ (más de 3 m sobre su suelo) se conservan tal cual aunque toquen el borde del círculo
_alto = (H_OBJ - cv2.morphologyEx(H_OBJ.astype(np.float32), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (81, 81)))).astype(np.float32)   # altura sobre el suelo (apertura de 40 m)
_n, _lab = cv2.connectedComponents((_alto > 6).astype(np.uint8))
_keep = [k for k in range(1, _n) if _alto[_lab == k].max() > 15]          # solo el Nublo y La Rana, no los cantiles del borde
roca_obj = cv2.dilate(np.isin(_lab, _keep).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))) > 0
roca_obj &= d_c <= R_OBJ - 0.5
h_fin = np.where(roca_obj, np.maximum(h_fin, H_OBJ), h_fin)

# --- picos y láminas sueltos: todo lo que sobresale más de 6 m del suelo y no es el Nublo ni La Rana se rebaja ---
suelo = cv2.morphologyEx(h_fin.astype(np.float32), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (61, 61)))
sobre = ((h_fin - suelo) > 6).astype(np.uint8)
n_, lab_, st_, _ = cv2.connectedComponentsWithStats(sobre)
# se conservan los cuerpos que contienen las cimas del Nublo y de La Rana (coordenadas del OBJ: (-24, 24) y (-15, -13))
def _celda(u, v):
    x = S_OBJ * (c * u - s * v) + TX; y = S_OBJ * (s * u + c * v) + TY
    j0, i0 = int(round((ys[0] - y) / PASO)), int(round((x - xs[0]) / PASO))
    win = lab_[j0 - 6:j0 + 7, i0 - 6:i0 + 7]; vals = win[win > 0]
    return int(np.bincount(vals).argmax()) if len(vals) else 0
grandes = np.array(sorted(({_celda(-24, 24), _celda(-15, -13)} | set((1 + np.argsort(st_[1:, 4])[::-1][:2]).tolist())) - {0}))   # Nublo, La Rana y el otro bloque grande junto al Nublo
quitar = (lab_ > 0) & ~np.isin(lab_, grandes)
# además, las aletas finas pegadas al Nublo (menos de 4 m de grueso): apertura de 4 m solo sobre lo que sobresale
ab = cv2.morphologyEx(h_fin.astype(np.float32), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
nucleo = cv2.erode(np.isin(lab_, grandes).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))) > 0   # interior de los dos cuerpos (no se toca)
aleta = ((h_fin - ab) > 4) & (sobre > 0) & ~nucleo
quitar = cv2.dilate((quitar | aleta).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
rel = cv2.inpaint(((h_fin - 1600) * 50).clip(0, 65535).astype(np.uint16), quitar.astype(np.uint8), 4, cv2.INPAINT_TELEA).astype(float) / 50 + 1600
h_fin = np.where(quitar, np.minimum(h_fin, np.maximum(rel, suelo)), h_fin)
print('celdas de picos/aletas rebajadas:', int(quitar.sum()), ' cuerpos conservados:', [int(st_[g, 4] * PASO * PASO) for g in grandes], 'm²')
# --- ajuste del Nublo a las 4 fotos de la roca (casco visual) ---
import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import ajuste_siluetas
_jn, _in = np.unravel_index(np.argmax(h_fin), h_fin.shape)
_masc = cv2.dilate((lab_ == lab_[_jn, _in]).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
SIL = np.load(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'nublo_siluetas.npy'))
FIT = json.load(open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'nublo_vistas_fit.json')))
h_fin, _inf = ajuste_siluetas.ajustar(X, Y, h_fin, _masc, SIL, FIT)
print('ajuste a las fotos:', {k: round(v, 1) for k, v in _inf.items()})
# --- malla cerrada de la superficie de alturas ---
zmin = float(h_fin.min())
Z = (h_fin - zmin) * ESC + ZOC
ny, nx = Z.shape; idx = np.arange(nx * ny).reshape(ny, nx)
top = np.c_[X.ravel() * ESC, (Y.ravel() - CY) * ESC, Z.ravel()]; bot = top.copy(); bot[:, 2] = 0
VV = np.vstack([top, bot]); off = nx * ny
a, b, cc, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
F = [np.c_[a, d, cc], np.c_[a, cc, b]]
for ids in (idx[0, :], idx[-1, :], idx[:, 0], idx[:, -1]):
    ids = list(ids)
    F.append(np.array([[u, v, v + off] for u, v in zip(ids, ids[1:])] + [[u, v + off, u + off] for u, v in zip(ids, ids[1:])]))
# fondo plano en abanico desde el centro (sin rejilla interior)
borde_inf = list(idx[0, :]) + list(idx[1:, -1]) + list(idx[-1, -2::-1]) + list(idx[-2:0:-1, 0])
cen = len(VV); VV = np.vstack([VV, [[0, 0, 0]]])
F.append(np.array([[cen, u + off, v + off] for u, v in zip(borde_inf, borde_inf[1:] + borde_inf[:1])]))
tm = trimesh.Trimesh(VV, np.vstack(F), process=False)
tm.remove_unreferenced_vertices(); tm.fix_normals()
tm.export(os.path.join(AQUI, 'bombon_roque_nublo.stl'))
print(json.dumps({"mm": [round(float(x), 2) for x in tm.extents], "estanca": bool(tm.is_watertight), "volumen_cm3": round(tm.volume / 1000, 2),
                  "gramos": round(tm.volume / 1000 * 1.3, 1), "triangulos": len(tm.faces), "cota_minima": round(zmin),
                  "rayos_con_impacto": f"{len(idx_ray)}/{len(orig)}",
                  "ajuste": {"m_por_unidad": round(float(S_OBJ), 3), "giro": round(float(GIRO), 1), "cima_nublo": round(float(h_fin.max()), 1)},
                  "escala": f"1:{round(1000 / ESC):,}"}))
