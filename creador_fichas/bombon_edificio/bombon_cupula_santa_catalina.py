"""Bombón 3D del torreón (cúpula) del hotel Santa Catalina, Las Palmas de Gran Canaria.
Octógono con zócalo de ménsulas, balcón con barandilla de balaustres, linterna con pilastras barrocas,
óculos y huecos con dintel ondulado, friso, cornisa, cubierta octogonal redondeada y pináculo.
Medidas en px de la foto de referencia (frente a frente), escala S mm/px."""
import math, json
import numpy as np
import manifold3d as m3d
from manifold3d import Manifold as M, CrossSection as CS

S = 0.03
T = math.tan(math.pi / 8)
partes = []

def oct_cs(ap):
    R = ap / math.cos(math.pi / 8)
    return CS([[(R * math.cos(math.radians(-90 + 22.5 + 45 * i)), R * math.sin(math.radians(-90 + 22.5 + 45 * i))) for i in range(8)]])

def prisma_oct(ap, z0, z1):
    return M.extrude(oct_cs(ap), z1 - z0).translate([0, 0, z0])

def en_cara(cs_uz, r0, r1, giro):
    """Prisma con perfil (u, z) en el plano de una cara, entre las distancias radiales r0 y r1; giro en grados."""
    return M.extrude(cs_uz, r1 - r0).translate([0, 0, r0]).rotate([90, 0, 0]).rotate([0, 0, giro])

def caja(u0, u1, z0, z1):
    return CS([[(u0, z0), (u1, z0), (u1, z1), (u0, z1)]])

def circulo(u, z, r, n=40):
    return CS.circle(r, n).translate([u, z])

CARAS = [45 * k for k in range(8)]            # la cara 0 mira al frente (-Y)
ESQ = [22.5 + 45 * k for k in range(8)]

# ---- zócalo, ménsulas y vuelo del balcón ----
partes += [prisma_oct(455, 0, 45), prisma_oct(470, 45, 60), prisma_oct(430, 60, 140)]
for g in CARAS:
    for u in (-135, -45, 45, 135):
        for z0, z1, d in ((70, 95, 448), (95, 118, 465), (118, 140, 482)):
            partes.append(en_cara(caja(u - 16, u + 16, z0, z1), 400, d, g))
    for g2 in (g + 22.5,):                     # ménsula en cada esquina
        pass
partes += [prisma_oct(488, 140, 162), prisma_oct(505, 162, 190)]
# ---- barandilla (antepecho macizo con balaustres en relieve) ----
partes.append(prisma_oct(455, 190, 316))                       # relleno macizo tras la barandilla, hasta poco bajo el pasamanos
anillo = M.extrude(oct_cs(495) - oct_cs(452), 330 - 190).translate([0, 0, 190])
huecos = []
L = 2 * 495 * T
for g in CARAS:
    n = 11; paso = (L - 70) / n
    for i in range(n):
        u = -L / 2 + 35 + paso * (i + 0.5)
        huecos.append(en_cara(caja(u - paso * 0.28, u + paso * 0.28, 222, 318), 482, 520, g))
        huecos.append(en_cara(circulo(u, 270, paso * 0.34, 20), 486, 520, g))     # abombado del balaustre
partes.append(anillo - M.batch_boolean(huecos, m3d.OpType.Add) + M.batch_boolean(
    [en_cara(circulo(-L / 2 + 35 + (L - 70) / 11 * (i + 0.5), 270, (L - 70) / 11 * 0.22, 16), 470, 492, g) for g in CARAS for i in range(11)], m3d.OpType.Add))
partes += [M.extrude(oct_cs(502) - oct_cs(448), 20).translate([0, 0, 326]), M.extrude(oct_cs(497) - oct_cs(453), 6).translate([0, 0, 346])]   # pasamanos
for g in ESQ:                                                                   # postes con remate de bola
    partes.append(en_cara(caja(-22, 22, 190, 372), 470, 520, g))
    partes.append(M.sphere(19, 24).translate([0, -505, 390]).rotate([0, 0, g]))
    partes.append(en_cara(caja(-10, 10, 370, 380), 495, 515, g))
# ---- linterna ----
core = prisma_oct(330, 232, 812)
cortes, relieves = [], []
for g in CARAS:
    # hueco grande con dintel ondulado (más alto en el centro)
    pts = [(-88, 262), (88, 262), (88, 540)] + [(u, 548 + 22 * math.cos(math.pi * u / 88) ** 2 - 8 * (abs(u) / 88)) for u in np.linspace(88, -88, 25)] + [(-88, 540)]
    cortes.append(en_cara(CS([pts]), 288, 400, g))
    relieves.append(en_cara(CS([[(-98, 545), (98, 545)] + [(u, 560 + 26 * math.cos(math.pi * u / 98) ** 2) for u in np.linspace(98, -98, 25)]]), 325, 342, g))
    # óculo con doble moldura
    relieves.append(en_cara(circulo(0, 658, 64) - circulo(0, 658, 44), 325, 348, g))
    relieves.append(en_cara(circulo(0, 658, 44) - circulo(0, 658, 34), 325, 340, g))
    cortes.append(en_cara(circulo(0, 658, 34), 300, 400, g))
    # cinta ondulada del friso con volutas en los extremos
    cinta = [(u, 730 + 18 * math.sin(math.pi * u / 150 + math.pi / 2) ** 2) for u in np.linspace(-150, 150, 31)]
    cinta = CS([cinta + [(u, z + 14) for u, z in cinta[::-1]]])
    relieves.append(en_cara(cinta + circulo(-150, 742, 17) + circulo(150, 742, 17), 325, 346, g))
    # paneles recortados sobre el friso
    relieves.append(en_cara(CS([[(-118, 772), (118, 772), (118, 805), (-118, 805), (-118, 790), (-80, 776), (-40, 788), (0, 774), (40, 788), (80, 776), (118, 790)][:4]]), 325, 340, g))
lantern = core - M.batch_boolean(cortes, m3d.OpType.Add)
partes.append(lantern)
partes.append(M.batch_boolean(relieves, m3d.OpType.Add) - M.batch_boolean(cortes, m3d.OpType.Add))
# pilastras barrocas en las esquinas
RC = 330 / math.cos(math.pi / 8)
for g in ESQ:
    perfil = [(232, 320, 46, 42), (320, 345, 36, 30), (345, 430, 30, 24), (430, 470, 36, 32), (470, 540, 34, 28),
              (540, 600, 30, 24), (600, 640, 38, 34), (640, 705, 32, 26), (705, 740, 44, 40), (740, 800, 38, 34)]
    for z0, z1, w, d in perfil:
        partes.append(en_cara(caja(-w, w, z0, z1), RC - 40, RC + d, g))
    partes.append(M.sphere(20, 20).scale([1, 0.8, 1.3]).translate([0, -(RC + 30), 760]).rotate([0, 0, g]))  # voluta del capitel
# ---- cornisa ----
partes += [prisma_oct(352, 800, 822), prisma_oct(378, 822, 846), prisma_oct(398, 846, 880), prisma_oct(388, 880, 888)]
# ---- cubierta octogonal redondeada ----
cub = [(888, 372), (900, 368), (915, 358), (930, 343), (945, 322), (960, 295), (975, 258), (988, 215), (998, 160), (1003, 100)]
partes.append(M.batch_hull([prisma_oct(ap, z, z + 0.5) for z, ap in cub]))
# ---- pináculo (torneado) ----
partes.append(prisma_oct(64, 1000, 1016))
prof = [(0, 1016), (60, 1016), (60, 1030), (46, 1036), (46, 1050), (58, 1062), (64, 1100), (56, 1132), (40, 1150),
        (34, 1160), (44, 1172), (32, 1188), (16, 1204), (0, 1214)]
partes.append(M.revolve(CS([prof]), 48))

solido = M.batch_boolean(partes, m3d.OpType.Add).scale([S, S, S])
solido = max(solido.decompose(), key=lambda p: p.volume())   # descarta astillas sin volumen
mesh = solido.to_mesh()
v = np.array(mesh.vert_properties)[:, :3]; f = np.array(mesh.tri_verts)
import trimesh
tm = trimesh.Trimesh(v, f, process=False)
tm.export('/mnt/user-data/outputs/bombon_cupula_santa_catalina.stl')
print(json.dumps({"mm": [round(float(x), 2) for x in (v.max(0) - v.min(0))], "genus": solido.genus(), "estanco": bool(tm.is_watertight),
                  "volumen_cm3": round(solido.volume() / 1000, 2), "gramos": round(solido.volume() / 1000 * 1.3, 1), "triangulos": len(f)}))
piezas = solido.decompose()
print('piezas', len(piezas), sorted([round(p.volume(), 4) for p in piezas])[:6])
for p in piezas:
    if abs(p.volume()) > 1:
        b = p.bounding_box(); print(round(p.volume(), 1), [round(x, 1) for x in b])
