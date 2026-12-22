"""Pieza intercambiable para el máster doble modular de La Geria.
Uso: python pieza_modular.py variante.npz tipo salida.stl [render.png]
  tipo: geria4 (onza de paisaje, posición 4) · geria5 (onza de paisaje, posición 5, para la versión sin logo)
        logo1 (onza con logo, posición 5) · logo2 (rectángulo de logo de 2 onzas)
  variante.npz: mapa de alturas de modular_variantes.py (sin logo para geria4/5; con el logo para logo1/logo2).
La pieza se exporta apoyada en la mesa (cara plana abajo, relieve arriba), con los agujeros de posición debajo."""
import sys, numpy as np, trimesh, manifold3d as m3
from scipy import ndimage as nd
sys.argv, args = sys.argv[:1] + ['/tmp/_x'], sys.argv[1:]
exec(open('master_doble_modular.py').read().split('# ------------------------------------------------------------------ máster (base)')[0])
npz, tipo, out = args[0], args[1], args[2]
Zv = np.load(npz)['Z']
o = ORG[0]; x0, x1, y0, y1 = pocket(o)
if tipo == 'geria4': xa, xb, keys = x0, x0 + CELL, [4]
elif tipo in ('geria5', 'logo1'): xa, xb, keys = x0 + CELL, x1, [5]
elif tipo == 'logo2': xa, xb, keys = x0, x1, [4, 5]
else: raise SystemExit('tipo desconocido')
xa, xb, ya, yb = xa + CLR, xb - CLR, y0 + CLR, y1 - CLR
nxg, nyg = int(round((xb - xa) / RES)) + 1, int(round((yb - ya) / RES)) + 1
xs, ys = np.linspace(xa, xb, nxg), np.linspace(ya, yb, nyg)
Xg, Yg = np.meshgrid(xs, ys)
z = nd.map_coordinates(Zv, [(Yg - o[1]) / RES, (Xg - o[0]) / RES], order=1, mode='nearest')
Zg = (PLATE + z - ZF).astype(np.float32)
pieza = mesh_from_grid(Xg, Yg, Zg, 260000 if tipo == 'logo2' else 140000, '/tmp/_pieza_' + tipo)
P = to_man(pieza)
holes = []
for k in keys:
    cx, cy = cellc(o, k); dx, dy = KEY[k]
    holes.append(cyl(cx + dx, cy + dy, HOLE_R, -1, HOLE_H + 1))
P = P - m3.Manifold.batch_boolean(holes, m3.OpType.Add)
m = from_man(P)
m.apply_translation((0, 0, ZF))
m.export(out.replace('.stl', '_montaje.stl'))            # en su sitio sobre el máster (para comprobar)
m.apply_translation((-xa, -ya, -ZF))
m.export(out)
e = m.extents
print(f'{tipo}: {e[0]:.2f} x {e[1]:.2f} x {e[2]:.2f} mm · grosor mínimo {Zg.min():.2f} mm · {len(m.faces)} tri · cerrado={m.is_watertight}')
