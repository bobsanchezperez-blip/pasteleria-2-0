import os, sys, numpy as np
os.chdir('/home/claude/geria')
os.environ['GERIA_LOGO'] = 'ninguno_no_existe'
src = open('tableta_clasica_geria_gen.py').read()
pre = src.split("# --- última onza")[0]
sys.argv = ['x', '/tmp/_.stl', '/tmp/_.png']
g = {}; exec(pre, g)
H, V, S = g['H'].astype(np.float32), g['VINE'], g['stones']
Z = np.load('z_ninguno.npz')['Z'].astype(np.float32)
print(H.shape, Z.shape, H.min(), H.max(), V.mean(), S.mean())
# cara del chocolate = espejo en X del máster
np.savez_compressed('/home/claude/anuncio/campos.npz', H=H[:, ::-1], V=V[:, ::-1], S=S[:, ::-1], Z=Z[:, ::-1], res=g['RES'])
