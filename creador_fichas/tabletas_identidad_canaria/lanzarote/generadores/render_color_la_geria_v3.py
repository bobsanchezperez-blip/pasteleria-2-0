"""Render en color «paisaje de La Geria» de la tableta: picón gris volcánico, piedra de los zocos y vides verdes.
Colores medidos en fotos reales de La Geria. Uso: python render_color_geria.py mascaras.npz salida.png"""
import sys, numpy as np, cv2
from PIL import Image, ImageFilter
d = np.load(sys.argv[1]); Z = d['Z'].astype(np.float32); M = d['M']; RES = float(d['res'])
vine, stones, logo, logocell = d['vine'], d['stones'], d['logo'], d['logocell']
ny, nx = Z.shape; rng = np.random.default_rng(4)
Z = np.where(M, Z, 0).astype(np.float32)
vine &= Z > 4.8; stones &= Z > 4.6                              # nada de verde ni piedra sobre el marco
# --- colores base (sRGB 0-1) medidos en las fotos
PICON = np.array([62, 63, 63]) / 255; PICON_D = np.array([40, 41, 42]) / 255
STONE = np.array([88, 76, 64]) / 255; VINE_C = np.array([96, 112, 38]) / 255; VINE_L = np.array([126, 140, 52]) / 255
col = np.empty((ny, nx, 3), np.float32)
g1 = cv2.GaussianBlur(rng.random((ny, nx)).astype(np.float32), (0, 0), 1.2); g1 = (g1 - g1.mean()) / g1.std()
g2 = cv2.resize(cv2.GaussianBlur(rng.random((ny // 20, nx // 20)).astype(np.float32), (0, 0), 3), (nx, ny)); g2 = (g2 - g2.mean()) / (g2.std() + 1e-6)
t = np.clip(0.5 + 0.18 * g1 + 0.12 * g2, 0, 1)[..., None]
col[:] = PICON_D * (1 - t) + PICON * t * 1.15                    # picón moteado
ts = np.clip(0.5 + 0.35 * g1, 0, 1)[..., None]
col[stones] = (STONE * (0.75 + 0.5 * ts))[stones]                 # basalto de los zocos
tv = np.clip(0.5 + 0.4 * g1, 0, 1)[..., None]
col[vine] = (VINE_C * (1 - tv) + VINE_L * tv)[vine]                # hojas
col[logocell] = (PICON * 1.05)                                      # onza lisa de picón compactado
col[logo] = STONE * 1.25                                            # logo en piedra clara
import os
if os.environ.get('LOGO_GRIS'):
    col[logo] = PICON * 1.75                                        # logo en gris volcánico claro: se lee por el relieve
elif 'logo_rgb' in d.files:
    lr = d['logo_rgb'].astype(np.float32) / 255
    colored = logo & ((lr.std(2) > 0.08) | (lr.mean(2) < 0.35))       # logo en color (y su negro): se respetan sus colores
    col[colored] = (lr[colored] ** 1.15) * 0.85
# --- sombreado: normales, sombras arrojadas y oclusión
gy, gx = np.gradient(Z, RES)
L = np.array([-0.55, 0.35, 0.76]); L /= np.linalg.norm(L)
n = np.dstack([-gx, -gy, np.ones_like(Z)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
lam = np.clip(n @ L, 0, 1)
sh = np.ones_like(Z); hdir = L[:2] / np.linalg.norm(L[:2]); tan = L[2] / np.linalg.norm(L[:2])
for k in range(1, 90):
    tt = k * 0.08
    dx, dy = hdir[0] * tt / RES, hdir[1] * tt / RES
    Zs = cv2.warpAffine(Z, np.float32([[1, 0, -dx], [0, 1, -dy]]), (nx, ny), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    sh = np.minimum(sh, np.clip(1 - (Zs - (Z + tt * tan)) / 0.25, 0, 1))
sh = cv2.GaussianBlur(sh, (0, 0), 1.2)
ao = np.clip(1 - (cv2.GaussianBlur(Z, (0, 0), 1.5 / RES) - Z) * 0.35, 0.45, 1)
V = np.array([0, -0.6, 0.8]); Hh = (L + V) / np.linalg.norm(L + V)
spec = np.clip(n @ Hh, 0, 1) ** 40 * 0.12 * (vine * 1.5 + 0.4)
shade = (0.30 * ao + 0.95 * lam * sh)[..., None]
img = np.clip(col * shade * 1.25 + spec[..., None], 0, 1)
img = img ** (1 / 1.05)
# --- vista en perspectiva oblicua (cámara delante y arriba, 38°): renderizado por columnas
el = np.radians(56); se, ce = np.sin(el), np.cos(el)
Y = np.arange(ny) * RES
side = None
H_img = int((ny * RES * se + Z.max() * ce) / RES) + 4
out = np.zeros((H_img, nx, 3), np.float32); filled = np.zeros((H_img, nx), bool)
ybuf = np.zeros(nx, int)
cols = np.arange(nx)
for j in range(ny):
    on = M[j]
    sy = ((Y[j] * se + Z[j] * ce) / RES).astype(int)
    sy = np.where(on, sy, -1)
    top_y = sy.copy()
    for k in range(int(max(1, (top_y - ybuf).max() + 1))):
        yy = ybuf + k
        m = (yy <= top_y) & on & (yy < H_img)
        if not m.any(): break
        isface = (yy < top_y - 1) & (j < 3)
        fr = np.clip((yy - ybuf) / max(1, (top_y - ybuf).max()), 0, 1)[:, None]
        c = np.where(isface[:, None], (PICON * (0.62 + 0.18 * fr) * (1 + 0.12 * g1[min(j + 40, ny - 1)][:, None])).astype(np.float32), img[j])   # canto frontal: picón en sombra
        out[yy[m], cols[m]] = c[m]; filled[yy[m], cols[m]] = True
    ybuf = np.maximum(ybuf, np.where(on, top_y + 1, ybuf))
out = out[::-1]; filled = filled[::-1]
# --- fondo de estudio y sombra en el suelo
bg = np.ones_like(out) * 0.92
yy_, xx_ = np.mgrid[0:H_img, 0:nx]

shadow = cv2.GaussianBlur(filled.astype(np.float32), (0, 0), 14)
shadow = cv2.warpAffine(shadow, np.float32([[1, 0, 14], [0, 1, 18]]), (nx, H_img))
bg *= (1 - 0.35 * shadow)[..., None]
res = np.where(filled[..., None], out, bg)
pad = 80
res = np.pad(res, ((pad, pad), (pad, pad), (0, 0)), mode='constant', constant_values=0.92)
im = Image.fromarray((res * 255).astype(np.uint8))
im = im.resize((im.width * 3 // 4, im.height * 3 // 4), Image.LANCZOS).filter(ImageFilter.UnsharpMask(1.2, 60, 2))
im.save(sys.argv[2]); print(im.size)
