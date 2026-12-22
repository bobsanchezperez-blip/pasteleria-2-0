"""Calcula el mapa de alturas de la tableta La Geria en varias variantes (sin logo, logo de 1 onza, logo de 2 onzas)
y lo guarda en .npz para montar el máster modular y sus piezas.
Uso: python modular_variantes.py nombre salida.npz  (variables GERIA_* como en el generador)"""
import sys, os, numpy as np
src = open('tableta_clasica_geria_gen.py').read().split("r = 3.0\nqx")[0]
name, out = sys.argv[1], sys.argv[2]
sys.argv = ['x', '/tmp/_.stl', '/tmp/_.png']
g = {}
exec(src, g)
np.savez_compressed(out, Z=g['Z'].astype(np.float32), W=g['W'], D=g['D'], RES=g['RES'], BASE=g['BASE'], RIM=g['RIM'],
                    CELL=g['CELL'], NCX=g['NCX'], NCY=g['NCY'], GW=g['GROOVE_W'], pts=np.array(g['pts']))
print(name, g['Z'].shape, float(g['Z'].max()))
