"""Vistas en color estilo La Geria de la tableta: isométrica 45°, frontal, lateral y superior, en una lámina.
Uso: python render_vistas_geria.py mascaras.npz salida.png [titulo]"""
import sys, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
src = open('render_color_geria.py').read().split("# --- vista en perspectiva")[0]
argv = sys.argv; sys.argv = ['x', argv[1], '/tmp/_r.png']; g = {}; exec(src, g); sys.argv = argv
Z, M, img, RES, PICON = g['Z'], g['M'], g['img'], g['RES'], g['PICON']
ny, nx = Z.shape
yy, xx = np.mgrid[0:ny, 0:nx]
X = (xx * RES).astype(np.float32); Y = (yy * RES).astype(np.float32)
# puntos de la superficie + «faldones» verticales en los escalones (paredes de zocos, logo, ranuras y cantos)
Zm = np.where(M, Z, 0).astype(np.float32)
low = cv2.erode(Zm, np.ones((3, 3), np.uint8))
dz = np.where(M, Zm - low, 0)
P = [np.c_[X[M], Y[M], Zm[M]]]; C = [img[M]]
step = RES * 0.6
sel = M & (dz > step)
xs, ys, zs, ds, cs = X[sel], Y[sel], Zm[sel], dz[sel], img[sel]; outer = low[sel] < 0.01
side_col = np.clip(PICON * 1.55, 0, 1).astype(np.float32)
nmax = int(np.ceil(ds.max() / step))
for k in range(1, nmax + 1):
    m = ds > k * step
    if not m.any(): break
    z = zs[m] - k * step
    t = (k * step / np.maximum(ds[m], 1e-6))[:, None]
    c = cs[m] * (1 - 0.3 * t)
    edge = outer[m]                                            # cantos exteriores de la tableta
    c[edge] = side_col * (0.9 + 0.1 * np.random.default_rng(1).random((int(edge.sum()), 1)))
    P.append(np.c_[xs[m], ys[m], z]); C.append(c)
P = np.vstack(P).astype(np.float32); C = np.vstack(C).astype(np.float32)
P[:, 0] -= P[:, 0].mean(); P[:, 1] -= P[:, 1].mean()
def view(az, el, pix=0.075):
    a, e = np.radians(az), np.radians(el)
    xr = P[:, 0] * np.cos(a) + P[:, 1] * np.sin(a)
    yr = -P[:, 0] * np.sin(a) + P[:, 1] * np.cos(a)
    up = P[:, 2] * np.cos(e) + yr * np.sin(e)
    depth = yr * np.cos(e) - P[:, 2] * np.sin(e)
    u = ((xr - xr.min()) / pix).astype(int); v = ((up.max() - up) / pix).astype(int)
    W_, H_ = u.max() + 1, v.max() + 1
    order = np.argsort(-depth)                                  # de lejos a cerca: lo cercano queda encima
    out = np.full((H_, W_, 3), -1, np.float32)
    out[v[order], u[order]] = C[order]
    hole = out[..., 0] < 0
    for _ in range(3):                                          # cierra huecos de muestreo
        fill = cv2.dilate(np.where(hole[..., None], 0, out), np.ones((3, 3), np.uint8))
        cnt = cv2.dilate((~hole).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
        inner = hole & cnt & (cv2.erode((~hole).astype(np.uint8), np.ones((1, 1), np.uint8)) >= 0)
        # sólo rellena huecos rodeados (no el fondo): usa un cierre morfológico de la silueta
        sil = cv2.morphologyEx((~hole).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)).astype(bool)
        m = hole & sil
        out[m] = fill[m]; hole = out[..., 0] < 0
    bg = 0.92
    res = np.where(hole[..., None], bg, out)
    # sombra suave en el suelo
    sh = cv2.GaussianBlur((~hole).astype(np.float32), (0, 0), 10)
    sh = cv2.warpAffine(sh, np.float32([[1, 0, 10], [0, 1, 14]]), (W_, H_))
    res = np.where(hole[..., None], bg * (1 - 0.25 * sh[..., None]), res)
    return np.clip(res, 0, 1)
views = [('Isométrica 45°', view(45, 35.26)), ('Frontal', view(0, 0)), ('Lateral', view(90, 0)), ('Superior', view(0, 90))]
# lámina 2 x 2
font_p = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
try: font = ImageFont.truetype(font_p, 34); fsm = ImageFont.truetype(font_p, 22)
except OSError: font = fsm = ImageFont.load_default()
ims = []
for name, v in views:
    im = Image.fromarray((v * 255).astype(np.uint8))
    arr = np.asarray(im).astype(int); fg = np.abs(arr - 235).sum(2) > 18
    ys_, xs_ = np.where(fg); im = im.crop((max(xs_.min() - 20, 0), max(ys_.min() - 20, 0), min(xs_.max() + 40, im.width), min(ys_.max() + 40, im.height)))
    ims.append(im)
iso, fro, lat, sup = ims
# fila 1: isométrica y superior; fila 2: alzado frontal y lateral a la MISMA escala, ampliados x1,6 (sin deformar)
Z_ = 1.6
fro = fro.resize((int(fro.width * Z_), int(fro.height * Z_)), Image.LANCZOS)
lat = lat.resize((int(lat.width * Z_), int(lat.height * Z_)), Image.LANCZOS)
W1 = iso.width + sup.width + 160; W2 = fro.width + lat.width + 160
WS = max(W1, W2)
H1 = max(iso.height, sup.height) + 90; H2 = max(fro.height, lat.height) + 90
sheet = Image.new('RGB', (WS, 100 + H1 + H2 + 60), (235, 235, 235)); d = ImageDraw.Draw(sheet)
title = argv[3] if len(argv) > 3 else 'Tableta La Geria'
d.text((40, 25), title, fill=(30, 30, 30), font=font)
def put(im, name, x, y):
    d.text((x, y), name, fill=(40, 40, 40), font=font); sheet.paste(im, (x, y + 60))
put(iso, 'Isométrica 45°', 40, 100); put(sup, 'Superior', 40 + iso.width + 80, 100)
put(fro, 'Frontal', 40, 100 + H1); put(lat, 'Lateral', 40 + fro.width + 80, 100 + H1)
d.text((40, sheet.height - 45), 'Picón gris volcánico, zocos de basalto y vides verdes · 157 × 80,5 × 9,3 mm · alzados ampliados x1,6', fill=(90, 90, 90), font=fsm)
sheet = sheet.resize((sheet.width * 3 // 5, sheet.height * 3 // 5), Image.LANCZOS)
sheet.save(argv[2]); print(sheet.size)
