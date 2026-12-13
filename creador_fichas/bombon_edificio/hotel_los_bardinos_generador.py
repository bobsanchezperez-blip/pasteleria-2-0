"""Bombón del Hotel Los Bardinos (AC Hotel Gran Canaria, Las Palmas). Torre cilíndrica, 48 mm de alto.
Uso: python bardinos_gen.py salida.stl"""
import sys, numpy as np, manifold3d as m3, trimesh
N = 128
S = 7.85 / 8.25   # escala radial: fuste de 15,7 mm como el modelo original
def cyl(r, z0, z1, n=N): return m3.Manifold.cylinder(z1 - z0, r * S, r * S, n).translate((0, 0, z0))
def tube(ro, ri, z0, z1): return cyl(ro, z0, z1) - cyl(ri, z0 - 0.01, z1 + 0.01)
def box_rad(ang, r0, r1, w, z0, z1):  # caja radial
    b = m3.Manifold.cube(((r1 - r0) * S, w, z1 - z0)).translate((r0 * S, -w / 2, z0))
    return b.rotate((0, 0, np.degrees(ang)))
parts = []
# zócalo del bombón y planta baja acristalada
parts.append(cyl(8.6, 0.0, 0.6))
parts.append(cyl(6.9, 0.6, 2.6))                                    # vidrio del vestíbulo, retranqueado
for k in range(16):                                                 # pilares
    a = 2 * np.pi * k / 16
    parts.append(m3.Manifold.cylinder(1.65, 0.28, 0.28, 24).translate((7.55 * S * np.cos(a), 7.55 * S * np.sin(a), 0.6)))
for k in range(32):                                                 # montantes del vidrio
    parts.append(box_rad(2 * np.pi * (k + .5) / 32, 6.5, 7.05, 0.14, 0.6, 2.25))
parts.append(cyl(8.6, 2.25, 2.6))                                   # marquesina
# fuste: 21 plantas de balcones corridos
P0, p, NF = 2.6, 1.78, 21
RW, RS = 7.15, 8.25
parts.append(cyl(RW, P0, P0 + NF * p))                              # muro / vidrio de las habitaciones
for i in range(NF):
    z = P0 + i * p
    parts.append(cyl(RS, z, z + 0.34))                              # forjado del balcón
    parts.append(tube(RS, RS - 0.22, z + 0.34, z + 0.86))           # antepecho
    parts.append(tube(RS + 0.04, RS - 0.02, z + 0.86, z + 0.96))    # pasamanos
    for k in range(24):                                             # separadores entre habitaciones
        parts.append(box_rad(2 * np.pi * k / 24, RW - 0.05, RS - 0.15, 0.26, z + 0.34, z + p))
    for k in range(48):                                             # carpintería de las ventanas
        parts.append(box_rad(2 * np.pi * (k + .5) / 48, RW - 0.05, RW + 0.16, 0.12, z + 0.34, z + p))
zc = P0 + NF * p                                                    # 39,98
# corona de dos plantas con ventanas
crown = cyl(8.5, zc, zc + 5.0)
cut = []
for row in (zc + 0.9, zc + 2.75):
    for k in range(20):
        a = 2 * np.pi * (k + 0.5) / 20
        cut.append(box_rad(a, 8.15, 9.0, 1.75, row, row + 1.35))
crown = crown - m3.Manifold.batch_boolean(cut, m3.OpType.Add)
parts.append(crown)
parts.append(cyl(8.62, zc, zc + 0.3))                               # imposta inferior
parts.append(cyl(8.75, zc + 5.0, zc + 5.6))                          # cornisa
for k in range(16):                                                 # ménsulas
    parts.append(box_rad(2 * np.pi * k / 16, 8.5, 8.93, 0.35, zc + 4.95, zc + 5.32))
parts.append(cyl(8.3, zc + 5.6, zc + 7.1))                          # banda del rótulo (lisa, sin marca)
par = tube(8.3, 7.7, zc + 7.1, 48.0)                                # peto de la azotea con huecos
hol = [box_rad(2 * np.pi * (k + .5) / 18, 7.9, 8.6, 1.5, zc + 7.3, 47.75) for k in range(18)]
par = par - m3.Manifold.batch_boolean(hol, m3.OpType.Add)
parts.append(par); parts.append(cyl(7.75, zc + 7.1, zc + 7.45))     # azotea
solid = m3.Manifold.batch_boolean(parts, m3.OpType.Add)
mm = solid.to_mesh()
t = trimesh.Trimesh(np.array(mm.vert_properties)[:, :3], np.array(mm.tri_verts), process=False)
t.export(sys.argv[1])
b = t.bounds
print(f"{b[1][0]-b[0][0]:.1f} x {b[1][1]-b[0][1]:.1f} x {b[1][2]-b[0][2]:.1f} mm · {t.volume/1000:.2f} cm3 · {t.volume/1000*1.3:.1f} g · {len(t.faces)} triángulos · cerrado={t.is_watertight}, género={t.euler_number}")
