"""Concepto Gran Canaria: la cumbre vista desde lejos, en bajorrelieve por capas (foto de referencia de Roberto).
Capas de atrás hacia delante: cielo liso con nubes, montañas del fondo, Roque Bentayga, macizo del Roque Nublo, pinar.
Siluetas trazadas a mano sobre la foto; la textura interior sale del detalle de la propia foto."""
import os, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
import conceptos as C

HERE = os.path.dirname(os.path.abspath(__file__))
ref = cv2.imread(os.path.join(HERE, 'gc_ref.png'))
h0, w0 = ref.shape[:2]                         # 688 x 1624
X0 = 224                                        # recorte horizontal para la proporción de la tableta
CW = int(round(h0 * C.W / C.D))                 # ancho del recorte

def poly(pts, bottom=True):
    m = np.zeros((h0, w0), np.uint8)
    p = [q for q in pts if q[1] < h0] + [(pts[-1][0], h0), (pts[0][0], h0)]
    cv2.fillPoly(m, [np.array(p, np.int32)], 255, cv2.LINE_AA)
    return m.astype(np.float32) / 255

FONDO = [(470, 260), (500, 218), (600, 196), (700, 194), (800, 200), (880, 186), (912, 128), (1000, 118),
         (1080, 130), (1150, 163), (1220, 152), (1290, 143), (1400, 158), (1500, 160), (1624, 188), (1624, 688)]
BENTAYGA = [(1150, 400), (1185, 368), (1250, 336), (1272, 300), (1284, 266), (1304, 257), (1322, 270),
            (1338, 326), (1380, 366), (1460, 408), (1550, 440), (1624, 456), (1624, 688)]
NUBLO = [(0, 182), (22, 174), (60, 196), (110, 164), (230, 150), (270, 134), (293, 117), (301, 134), (318, 140),
         (321, 96), (334, 76), (358, 71), (375, 92), (371, 140), (390, 174), (450, 204), (490, 238), (560, 262),
         (680, 284), (800, 278), (1000, 270), (1098, 246), (1140, 238), (1160, 252), (1170, 300), (1174, 362),
         (1210, 420), (1290, 470), (1400, 520), (1624, 560), (1624, 688)]
PINAR = [(0, 625), (300, 600), (650, 625), (1000, 605), (1250, 600), (1450, 585), (1624, 575), (1624, 688)]

layers = [(poly(FONDO, False), 0.9), (poly(BENTAYGA, False), 1.7), (poly(NUBLO, False), 2.4), (poly(PINAR, False), 2.9)]
yy, xx = np.mgrid[0:h0, 0:w0]
pin_nublo = layers[2][0] * ((xx > 312) & (xx < 382) & (yy < 150))                       # el monolito, con su silueta real
pin_bent = layers[1][0] * ((xx > 1240) & (xx < 1350) & (yy < 345)) * np.clip((345 - yy) / 40, 0, 1)

def to_grid(a, interp=cv2.INTER_LINEAR):
    a = a[:, X0:X0 + CW]
    return cv2.resize(a, (C.NX, C.NY), interpolation=interp)

px = C.D / h0                                    # mm por píxel de la foto
H = np.full((C.NY, C.NX), 0.15, np.float32)
H += 0.06 * np.sin(to_grid(np.tile(np.arange(h0, dtype=np.float32)[:, None], (1, w0))) * px / 1.6 + 1.5 * C.noise(12, 5))  # nubes
for m, z in layers:
    mg = to_grid(m)
    d = cv2.distanceTransform((mg > 0.5).astype(np.uint8), cv2.DIST_L2, 5) * C.R
    ramp = np.clip(d / 1.4, 0, 1) ** 0.7          # canto redondeado de cada capa (desmoldeo)
    H = np.where(mg > 0.5, np.maximum(H, z - 0.5 + 0.5 * ramp), H)
# textura de la roca y el pinar desde la foto (detalle de luminancia)
L = cv2.cvtColor(ref, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32)
L = cv2.bilateralFilter(L, 9, 18, 5)
det = cv2.GaussianBlur(L, (0, 0), 1.4) - cv2.GaussianBlur(L, (0, 0), 7)
detg = to_grid(det) / 25.0
solid = to_grid(sum(m for m, _ in layers)) > 0.5
H = H + np.where(solid, 0.22 * np.clip(detg, -1.5, 1.5), 0)
# roques: un punto más de relieve
H = H + 0.45 * cv2.GaussianBlur(to_grid(pin_nublo), (0, 0), 3) + 0.35 * cv2.GaussianBlur(to_grid(pin_bent), (0, 0), 3)
# pinar: copas en la franja delantera
ph, _ = C.dots(0.45, 0.55, 9, to_grid(layers[3][0]) > 0.5)
H = H + 0.35 * ph
H = cv2.GaussianBlur(H, (0, 0), 0.35)

Hs = H.copy()
H, col, logo = C.tableta(H, np.zeros((C.NY, C.NX, 3), np.float32))
img = C.render(H, col, logo)
im = Image.fromarray(img).resize((1400, int(1400 * C.NY / C.NX)), Image.LANCZOS)
dr = ImageDraw.Draw(im)
lx = int((C.RIM + (C.NCX - 1) * C.CELL + C.CELL / 2) / C.W * im.width); ly = int((C.RIM + (C.NCY - 1) * C.CELL + C.CELL / 2) / C.D * im.height)
dr.text((lx, ly), 'LOGO', fill=(150, 120, 100), font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 22), anchor='mm')
im.save(os.path.join(HERE, 'concepto_gran_canaria_cumbre_chocolate.png'))
# comparación con la foto
ph_ = Image.open(os.path.join(HERE, 'gc_ref.png')).convert('RGB').crop((X0, 0, X0 + CW, h0)).resize((im.width, im.height))
both = Image.new('RGB', (im.width, im.height * 2 + 20), (238, 234, 227)); both.paste(ph_, (0, 0)); both.paste(im, (0, im.height + 20))
both.save(os.path.join(HERE, 'gran_canaria_cumbre_comparacion.png'))
np.save(os.path.join(HERE, 'gran_canaria_cumbre_altura.npy'), Hs)
print('ok', CW)
