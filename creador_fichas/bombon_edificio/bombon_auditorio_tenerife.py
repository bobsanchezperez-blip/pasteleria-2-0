"""Bombón 3D del Auditorio de Tenerife «Adán Martín» (Santiago Calatrava, 2003).
Plinto con la huella real de OpenStreetMap, concha de la sala con el arco de la entrada y la ola de hormigón
que sube desde la parte trasera hasta 58 m y cae en punta sobre la entrada.
Perfiles laterales medidos sobre una foto de Wikimedia Commons («Auditorio de Tenerife (sea side).JPG»)."""
import math, json
import numpy as np
import manifold3d as m3d
from manifold3d import Manifold as M, CrossSection as CS

K = 0.0806                    # m por px de la foto ampliada
XZ = lambda zx, zy: ((zx - 760) * K, (700 - zy) * K + 4.0)   # x (m), z (m); el plinto llega a 4 m
def ccw(p):
    return p[::-1] if sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(p, p[1:] + p[:1])) < 0 else p
ESC = 0.36                    # mm por m → ~45 mm de largo

# ---- plinto: huella real (OSM, vía 38313227), desplazada al eje del modelo ----
osm = [[-62.4,26.4],[-50.5,-4.1],[-44.9,-1.6],[-42.6,-4.7],[-38.6,-9.4],[-38.1,-9.2],[-36.2,-11.3],[-34.9,-10.4],[-31,-13.9],[-26.4,-17.2],[-20.9,-20.5],[-16.1,-22.7],[-10.8,-24.5],[-5.4,-25.8],[1.1,-26.6],[6,-26.7],[6.6,-28.9],[10.9,-28.7],[12.3,-24.8],[17.2,-24.3],[18,-26.2],[18.3,-26.3],[18.9,-24.7],[19.9,-25],[19,-27.7],[22.2,-37.1],[42.3,-44.7],[40.6,-36.5],[42.5,-37.1],[42.7,-34],[51.8,-17.4],[55.9,0.8],[57.8,3.4],[56.1,4.2],[62.7,9.1],[52,13.3],[42.8,16.9],[34.2,12.1],[33.1,9.5],[32.1,9.8],[32.5,11.6],[30.5,10.8],[27.3,14.5],[28.7,18.4],[25.8,21.3],[23.8,20],[21.3,22.3],[18.5,24.5],[14.3,27.2],[10,29.6],[4.4,32],[-0.4,33.5],[-6.4,34.8],[-11.3,35.3],[-17.5,35.3],[-17.9,36.9],[-20.8,36.6],[-20.9,37],[-26.2,36.4],[-30.8,35.5],[-33.3,41.1]]
DX, DY = -10.5, -5.0
_h = [(x + DX, y + DY) for x, y in osm]
if sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(_h, _h[1:] + _h[:1])) < 0: _h = _h[::-1]
huella = CS([_h]).offset(1.5, m3d.JoinType.Round).offset(-1.5, m3d.JoinType.Round)
huella = huella.simplify(0.3)
partes = [M.extrude(huella.offset(1.0, m3d.JoinType.Miter), 2.5), M.extrude(huella, 4.0)]

# ---- concha de la sala ----
perfil = [(0, 610), (140, 600), (300, 480), (470, 350), (600, 290), (700, 250), (775, 225), (800, 262), (812, 290),
          (975, 275), (980, 600), (1000, 610), (1100, 665), (1100, 700), (0, 700)]
lateral = CS([ccw([XZ(*p) for p in perfil])])
lado = M.extrude(lateral, 80).translate([0, 0, -40]).rotate([90, 0, 0])          # perfil (x,z) extruido en y
planta_sala = huella ^ CS.square([90, 80]).translate([-60, -40])
def ahusado(f_y):
    capas = []
    for z, f in f_y:
        capas.append(M.extrude(planta_sala.scale([1.0 - 0.15 * (1 - f), f]), 0.2).translate([0, 0, z]))
    return M.batch_hull(capas)
cuerpo = ahusado([(0, 1.0), (8, 0.96), (16, 0.85), (24, 0.69), (32, 0.52), (40, 0.34), (46, 0.21), (52, 0.1)])
concha = lado ^ cuerpo
# arco de la entrada: hueco acristalado en los dos costados, 6 m de fondo
arco = [(90, 700), (150, 640), (230, 585), (330, 552), (430, 537), (530, 535), (630, 545), (720, 568), (800, 600), (860, 640), (895, 700)]
arco_m = M.extrude(CS([ccw([XZ(*p) for p in arco])]), 80).translate([0, 0, -40]).rotate([90, 0, 0]).translate([0, 0, -0.5])
nucleo = ahusado([(0, 0.8), (8, 0.76), (16, 0.66), (24, 0.52), (32, 0.38), (40, 0.24), (46, 0.13), (52, 0.05)])
concha = concha - (arco_m - nucleo)
# moldura del borde del arco (canto de la concha)
canto = [(p[0], p[1] - 14) for p in arco[1:-1]]
canto_cs = CS([ccw([XZ(*p) for p in arco[1:-1]] + [XZ(*p) for p in canto[::-1]])])
concha = concha + ((M.extrude(canto_cs, 80).translate([0, 0, -40]).rotate([90, 0, 0])) ^ cuerpo)
# cascarón superior (casco) que asoma sobre la vela principal
casco = CS([ccw([XZ(*p) for p in [(470, 350), (600, 290), (700, 250), (775, 225), (800, 262), (812, 290), (640, 330)]])])
concha = concha + (M.extrude(casco, 80).translate([0, 0, -40]).rotate([90, 0, 0]) ^ ahusado([(30, 0.62), (40, 0.5), (46, 0.36), (52, 0.22)]))
partes.append(concha)

# ---- la ola ----
pares = [((125, 322), (125, 322), 3.0), ((200, 255), (215, 275), 4), ((300, 185), (330, 215), 5.5), ((420, 115), (450, 172), 7),
         ((560, 62), (590, 150), 8), ((700, 33), (720, 160), 9), ((820, 30), (805, 200), 10), ((950, 60), (905, 240), 10.5),
         ((1080, 130), (1005, 315), 11), ((1180, 220), (1060, 395), 11.5), ((1260, 330), (1120, 470), 12),
         ((1320, 430), (1180, 545), 12.5), ((1370, 540), (1240, 590), 13), ((1405, 665), (1285, 665), 13.5), ((1410, 700), (1290, 700), 13.5)]
def suaviza(p, n=4):
    """Interpola cada tramo en n pasos con Catmull-Rom (curva suave que pasa por los puntos medidos)."""
    p = np.array(p, float); out = []
    for i in range(len(p) - 1):
        p0, p1, p2, p3 = p[max(i - 1, 0)], p[i], p[i + 1], p[min(i + 2, len(p) - 1)]
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(p[-1]); return out
_o = suaviza([q[0] for q in pares]); _i = suaviza([q[1] for q in pares]); _w = suaviza([[q[2], 0] for q in pares])
pares = [(tuple(o), tuple(i), float(w[0])) for o, i, w in zip(_o, _i, _w)]
def estacion(o, i, w):
    (xo, zo), (xi, zi) = XZ(*o), XZ(*i)
    dx, dz = xi - xo, zi - zo; L = math.hypot(dx, dz)
    if L < 3.2:                                  # grosor mínimo de 3,2 m en la punta (≈1,2 mm de chocolate)
        nx, nz = (dx / L, dz / L) if L > 1e-6 else (0.55, -0.83)
        xi, zi = xo + nx * 3.2, zo + nz * 3.2
    pts = []
    for (x, z), sgn in (((xo, zo), 1), ((xi, zi), -1)):
        for y in (-w / 2, 0, w / 2):
            bombeo = 0.9 if y == 0 else 0.0        # lomo ligeramente abombado (segmento de cono)
            pts.append((x, y, z + bombeo * sgn * 0.6))
    return pts
est = [estacion(o, i, w) for o, i, w in pares]
trozos = []
for a, b in zip(est, est[1:]):
    trozos.append(M.hull_points(a + b))
partes.append(M.batch_boolean(trozos, m3d.OpType.Add))

# ---- escalinata trasera bajo la ola y gradas de la plaza delantera ----
for k in range(5):
    x0, x1 = XZ(1050 + k * 18, 0)[0], XZ(1190, 0)[0]
    partes.append(M.cube([x1 - x0, 24, 0.9]).translate([x0, -12, 4.0 + k * 0.9]))
for k in range(6):
    x0 = -73 + k * 2.4
    partes.append(M.cube([2.4 * (6 - k), 30, 0.7]).translate([x0, -5, 4.0 + k * 0.7]) ^ M.extrude(huella, 20))

solido = M.batch_boolean(partes, m3d.OpType.Add)
solido = max(solido.decompose(), key=lambda p: p.volume()).scale([ESC, ESC, ESC])
mesh = solido.to_mesh()
v = np.array(mesh.vert_properties)[:, :3]; f = np.array(mesh.tri_verts)
import trimesh
tm = trimesh.Trimesh(v, f, process=False)
tm.export('/mnt/user-data/outputs/bombon_auditorio_tenerife.stl')
print(json.dumps({"mm": [round(float(x), 2) for x in (v.max(0) - v.min(0))], "genus": solido.genus(), "estanco": bool(tm.is_watertight),
                  "volumen_cm3": round(solido.volume() / 1000, 2), "gramos": round(solido.volume() / 1000 * 1.3, 1), "triangulos": len(f)}))
