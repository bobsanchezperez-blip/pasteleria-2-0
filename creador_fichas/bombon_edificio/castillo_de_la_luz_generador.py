"""Bombón del Castillo de la Luz (Las Palmas de Gran Canaria), fiel a las fotos.
Planta del diseño guardado en la web (contorno de OpenStreetMap) · escala 1,284 mm por unidad.
Uso: python castillo_luz_gen.py salida.stl"""
import sys, numpy as np, manifold3d as m3, trimesh
ESC, LOSA, MARGEN = 1.284, 3.0, 0.6          # como en el diseño original: losa de 3 mm, margen 0,6 mm
M = m3.Manifold; CS = m3.CrossSection
X0, X1, Y0, Y1 = -13.48, 15.2, 2.34, 30.1   # cuerpo cuadrado
A = (-13.05, 28.29, 4.65)                    # cubo grande (torre original)
R = (13.66, 3.85, 3.87)                      # cubo pequeño
HM, HA = 10.2, 11.5                          # adarve (muro) y remate de almenas
def cyl(x, y, r, z0, z1, r1=None, n=96): return M.cylinder(z1 - z0, r, r if r1 is None else r1, n).translate((x, y, z0))
def box(x0, y0, z0, x1, y1, z1): return M.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))
def U(l): return M.batch_boolean(l, m3.OpType.Add)
add, sub = [], []
# --- cuerpo con zócalo en talud
add.append(box(X0, Y0, 0, X1, Y1, HM))
add.append(M.extrude(CS.square((X1 - X0 + 0.7, Y1 - Y0 + 0.7)), 1.2, scale_top=((X1 - X0) / (X1 - X0 + 0.7), (Y1 - Y0) / (Y1 - Y0 + 0.7))).translate((X0 - 0.35, Y0 - 0.35, 0)))
# --- cubos (talud leve) con hiladas de piedra oscura (surcos finos)
for (x, y, r), h in ((A, HM + 0.25), (R, HM + 0.1)):
    add.append(cyl(x, y, r + 0.3, 0, 1.2, r))
    add.append(cyl(x, y, r, 0, h))
    add.append(cyl(x, y, r + 0.12, h - 0.5, h))                       # remate del cubo
    for zc in (3.4, 3.9, 6.6):                                       # hiladas oscuras
        sub.append(cyl(x, y, r + 0.5, zc, zc + 0.16) - cyl(x, y, r - 0.12, zc - 0.1, zc + 0.3))
    sub.append(cyl(x, y, r - 0.45, h - 0.25, h + 1))                  # azotea rehundida
# --- almenas (merlones anchos de sillería) en los cuatro lienzos
def almenas(p0, p1, segs):
    (xa, ya), (xb, yb) = p0, p1; L = np.hypot(xb - xa, yb - ya); ux, uy = (xb - xa) / L, (yb - ya) / L
    nx, ny = uy, -ux                                                  # normal hacia fuera (sentido horario)
    out = []
    for s0, s1 in segs:
        a0, a1 = s0 * L, s1 * L
        m = box(0, -0.75, HM, a1 - a0, 0.0, HA).rotate((0, 0, np.degrees(np.arctan2(uy, ux)))).translate((xa + ux * a0, ya + uy * a0, 0))
        out.append(m)
    return out
segs = [(0.00, 0.10), (0.14, 0.27), (0.31, 0.47), (0.51, 0.67), (0.71, 0.86), (0.90, 1.0)]
add += almenas((X0, Y1), (X1, Y1), [(0.18, 0.27), (0.31, 0.47), (0.51, 0.67), (0.71, 0.84)])   # lienzo norte (entre cubo A y garitón)
add += almenas((X1, Y1), (X1, Y0), [(0.10, 0.24), (0.28, 0.45), (0.49, 0.66), (0.70, 0.80)])   # lienzo este (cara del arco cegado)
add += almenas((X1, Y0), (X0, Y0), [(0.18, 0.33), (0.37, 0.53), (0.57, 0.73), (0.77, 0.93)])   # lienzo sur
add += almenas((X0, Y0), (X0, Y1), [(0.08, 0.24), (0.28, 0.44), (0.48, 0.62), (0.66, 0.74)])   # lienzo oeste (entrada)
sub.append(box(X0 + 0.75, Y0 + 0.75, HM - 0.3, X1 - 0.75, Y1 - 0.75, HM + 2))                    # patio de armas / azotea rehundida
# --- esquinas sin cubo: sillares en cadena (piedra oscura) y garitones cónicos en voladizo
for cx, cy, dx, dy in ((X1, Y1, 1, 1), (X0, Y0, -1, -1)):
    for k in range(9):                                               # cadena de esquina, alterna largo/corto
        z = 0.4 + k * 0.6; l = 1.3 if k % 2 == 0 else 0.8
        add.append(box(min(cx, cx - dx * l), min(cy, cy - dy * 0.6), z, max(cx, cx - dx * l) + 0.0, max(cy, cy - dy * 0.6), z + 0.5).translate((dx * 0.1, 0, 0)))
        add.append(box(min(cx, cx - dx * 0.6), min(cy, cy - dy * l), z, max(cx, cx - dx * 0.6), max(cy, cy - dy * l), z + 0.5).translate((0, dy * 0.1, 0)))
    gx, gy, gr = cx + dx * 0.55, cy + dy * 0.55, 1.6
    add.append(cyl(gx, gy, 0.35, 5.6, 6.6, gr))                        # ménsula troncocónica
    add.append(cyl(gx, gy, gr + 0.12, 6.55, 6.85))                     # moldura
    add.append(cyl(gx, gy, gr, 6.6, HA + 0.6))                         # cuerpo del garitón
    add.append(cyl(gx, gy, gr + 0.1, HA + 0.45, HA + 0.75))            # cornisa
    add.append(cyl(gx, gy, gr + 0.05, HA + 0.75, HA + 2.7, 0.08))      # chapitel cónico
    for a in (0, 2.1, 4.2):                                           # aspilleras
        sub.append(box(-0.15, -0.3, 0, 0.15, 0.3, 0.9).translate((0, 0, 0)).rotate((0, 0, np.degrees(a))).translate((gx + (gr - 0.1) * np.cos(a), gy + (gr - 0.1) * np.sin(a), 9.6)))
# --- garitas pequeñas con cupulín sobre los cubos, en el borde exterior
for (x, y, r), ang, h in ((A, np.radians(150), HM + 0.25), (R, np.radians(-35), HM + 0.1)):
    gx, gy = x + (r - 0.55) * np.cos(ang), y + (r - 0.55) * np.sin(ang)
    add.append(cyl(gx, gy, 0.95, h - 0.4, h + 1.3, n=48))
    add.append(cyl(gx, gy, 1.05, h + 1.2, h + 1.4, n=48))
    add.append(M.sphere(0.95, 48).scale((1, 1, 0.65)).translate((gx, gy, h + 1.4)))
    add.append(cyl(gx, gy, 0.12, h + 1.9, h + 2.25, n=12))           # pináculo
    sub.append(box(-0.2, -0.25, 0, 0.2, 0.25, 0.6).rotate((0, 0, np.degrees(ang))).translate((gx + 0.9 * np.cos(ang), gy + 0.9 * np.sin(ang), h + 0.25)))
# matacán bajo la garita del cubo grande
ang = np.radians(150); mx, my = A[0] + (A[2] + 0.1) * np.cos(ang), A[1] + (A[2] + 0.1) * np.sin(ang)
add.append(box(-0.5, -0.9, HM - 0.9, 0.5, 0.9, HM - 0.5).rotate((0, 0, np.degrees(ang))).translate((mx, my, 0)))
# --- huecos (casi ciego): entrada con arco de dovelas en el lienzo oeste, ventanuco encima
def puerta(px, py, eje, sentido, w, h, z0=0.25, prof=0.6):
    # eje 'y': muro perpendicular a X (lienzos este/oeste). sentido = +1/-1 hacia fuera
    r = w / 2; outs, ins = [], []
    hole = U([box(-r, -prof, z0, r, 0.05, z0 + h - r), M.cylinder(prof + 0.05, r, r, 48).rotate((-90, 0, 0)).translate((0, -prof, z0 + h - r))])
    ring = U([box(-r - 0.45, -0.05, z0, r + 0.45, 0.12, z0 + h - r), M.cylinder(0.17, r + 0.45, r + 0.45, 48).rotate((-90, 0, 0)).translate((0, -0.05, z0 + h - r))]) - \
           U([box(-r, -1, z0 - 0.1, r, 1, z0 + h - r), M.cylinder(2, r, r, 48).rotate((-90, 0, 0)).translate((0, -1, z0 + h - r))])
    for k in range(1, 9):                                            # juntas entre dovelas
        a = 180 * k / 9 - 90
        ring = ring - box(-0.05, -1, r - 0.1, 0.05, 1, r + 0.6).rotate((0, a, 0)).translate((0, 0, z0 + h - r))
    rot = -90 * sentido                                              # el +Y local mira hacia fuera del lienzo
    return hole.rotate((0, 0, rot)).translate((px, py, 0)), ring.rotate((0, 0, rot)).translate((px, py, 0))
yP = Y1 - 0.56 * (Y1 - Y0)
h_, r_ = puerta(X0, yP, 'y', -1, 1.7, 3.0); sub.append(h_); add.append(r_)
# ventanuco con marco de cantería sobre la puerta
for (xx, yy, nx) in ((X0, yP, -1), (X1, Y0 + 0.5 * (Y1 - Y0), 1)):
    add.append(box(xx - 0.12 if nx < 0 else xx, yy - 0.75, 4.35, xx if nx < 0 else xx + 0.12, yy + 0.75, 5.75))
    sub.append(box(xx - 0.5, yy - 0.42, 4.65, xx + 0.5, yy + 0.42, 5.45))
# arco cegado a ras de suelo en el lienzo este
h_, r_ = puerta(X1, Y0 + 0.5 * (Y1 - Y0), 'y', 1, 1.9, 1.6, z0=0.0, prof=0.35); sub.append(h_); add.append(r_)
# troneras en los cubos
for (x, y, r), angs, z in ((A, (115, 160, 205), 1.6), (R, (-80, -10), 1.6)):
    for a in angs:
        t = np.radians(a); bx, by = x + r * np.cos(t), y + r * np.sin(t)
        add.append(box(-0.15, -0.7, z - 0.25, 0.25, 0.7, z + 0.95).rotate((0, 0, a)).translate((bx, by, 0)))
        sub.append(box(-0.6, -0.42, z, 0.3, 0.42, z + 0.65).rotate((0, 0, a)).translate((bx, by, 0)))
for (x, y, r), a, z in ((A, 180, 5.6), (R, -55, 5.2)):               # aspillera alta
    t = np.radians(a); sub.append(box(-0.5, -0.15, z, 0.3, 0.15, z + 0.9).rotate((0, 0, a)).translate((x + r * np.cos(t), y + r * np.sin(t), 0)))
solid = U(add) - U(sub)
# --- escala a mm y losa de base con el contorno (+ margen)
solid = solid.scale((ESC, ESC, ESC)).translate((0, 0, LOSA))
foot = solid.slice(LOSA + 0.05)
foot = foot.offset(MARGEN, m3.JoinType.Round)
solid = solid + M.extrude(foot, LOSA + 0.06)
mm = solid.to_mesh()
t = trimesh.Trimesh(np.array(mm.vert_properties)[:, :3], np.array(mm.tri_verts), process=False)
t.apply_translation(-t.bounds[0] * np.array([1, 1, 0]))
t.export(sys.argv[1]); b = t.extents
print(f"{b[0]:.1f} x {b[1]:.1f} x {b[2]:.1f} mm · {t.volume/1000:.2f} cm3 · {t.volume/1000*1.3:.1f} g · {len(t.faces)} triángulos · cerrado={t.is_watertight} · piezas={len(t.split(only_watertight=False))}")
