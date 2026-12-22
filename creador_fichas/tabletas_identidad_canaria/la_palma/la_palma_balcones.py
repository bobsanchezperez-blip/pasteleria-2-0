"""Concepto La Palma: balcones canarios de la Avenida Marítima de Santa Cruz de La Palma (foto de Roberto).
Bajorrelieve en chocolate, de atrás hacia delante:
  cielo liso · fachadas encaladas con sus ventanas hundidas · balcones de madera volados (lo más alto),
  con balaustres, tejadillos y el hueco en sombra detrás de la baranda · palmera a la derecha."""
import os, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
import conceptos as C

HERE = os.path.dirname(os.path.abspath(__file__))
src = cv2.imread(os.path.join(HERE, 'la_palma_ref.jpg'))
w0 = src.shape[1]
h0 = int(round(w0 * C.D / C.W)); Y0 = 52
ref = src[Y0:Y0 + h0]
hsv = cv2.cvtColor(cv2.GaussianBlur(ref, (0, 0), 0.8), cv2.COLOR_BGR2HSV).astype(np.float32)
HUE, S, V = hsv[..., 0] * 2, hsv[..., 1], hsv[..., 2]
L = cv2.cvtColor(ref, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32)
yy, xx = np.mgrid[0:h0, 0:w0]; ya = yy + Y0

# línea de tejados dibujada a mano sobre la foto (coordenadas del recorte): por encima, cielo
ROOFLINE = [(204, 0), (238, 23), (276, 20), (297, 70), (327, 68), (365, 68), (365, 83), (414, 87), (424, 108), (467, 111),
            (492, 114), (509, 127), (531, 125), (556, 127), (565, 140), (567, 187), (586, 204), (679, 204)]
m = np.zeros((h0, w0), np.uint8)
cv2.fillPoly(m, [np.array(ROOFLINE + [(679, 0)], np.int32)], 1, cv2.LINE_AA)
sky = m.astype(bool) & ~((xx > 575) & (V < 120))
palm = (xx > 575) & (ya < 330) & ~sky & ((V < 120) | ((HUE > 60) & (HUE < 170) & (S > 40)))
palm = cv2.morphologyEx(palm.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)).astype(bool)
# balcones dibujados a mano sobre la foto (coordenadas del recorte), de izquierda a derecha
BALCS = [[(0, 0), (60, 0), (62, 140), (55, 190), (0, 195)],
         [(57, 128), (135, 128), (233, 178), (228, 195), (222, 290), (70, 292), (57, 250)],
         [(205, 92), (270, 85), (360, 135), (356, 232), (300, 235), (265, 222), (208, 215)],
         [(325, 140), (370, 135), (465, 185), (462, 322), (330, 322), (325, 235)],
         [(418, 148), (470, 143), (545, 182), (545, 320), (455, 322), (455, 200)],
         [(530, 175), (560, 175), (592, 195), (600, 320), (540, 320)]]
m = np.zeros((h0, w0), np.uint8)
for p in BALCS:
    cv2.fillPoly(m, [np.array(p, np.int32)], 1, cv2.LINE_AA)
for a, b in (((250, 232), (232, 300)), ((300, 234), (268, 300)), ((345, 232), (305, 300))):   # tornapuntas
    cv2.line(m, a, b, 1, 4, cv2.LINE_AA)
BAL = m.astype(bool) & ~sky & ~palm
win = (V < 90) & ~BAL & ~sky & ~palm
win = cv2.morphologyEx(win.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)).astype(bool)                                  # ventanas y puertas de las fachadas

def g(a):
    return cv2.resize(a.astype(np.float32), (C.NX, C.NY), interpolation=cv2.INTER_LINEAR)

SKY, PALM, BA, WIN = [g(m) > 0.5 for m in (sky, palm, BAL, win)]
Lg = g(L)
Ls = cv2.bilateralFilter(Lg, 9, 18, 5)
det2 = Ls - cv2.GaussianBlur(Ls, (0, 0), 3)
detv = cv2.filter2D(det2, -1, np.full((9, 1), 1 / 9, np.float32))      # detalle vertical: balaustres y pies derechos

H = np.full((C.NY, C.NX), 0.1, np.float32)
WALL = ~SKY & ~PALM & ~BA
H = np.where(WALL, 1.0, H)
H = np.where(WIN & WALL, 0.55, H)
H = cv2.GaussianBlur(H, (0, 0), 0.6)
# balcones: volados, con la baranda por delante y el hueco en sombra detrás
d = cv2.distanceTransform(BA.astype(np.uint8), cv2.DIST_L2, 5) * C.R
Lb = Lg[BA]; mb, sb = Lb.mean(), Lb.std() + 1e-6
shb = cv2.GaussianBlur(np.where(BA, (Ls - mb) / sb, 0).astype(np.float32), (0, 0), 1.5)
deep = np.clip(-shb - 0.8, 0, 2)                                       # interior del balcón en sombra
Hb = 2.3 + 0.5 * np.clip(d / 1.2, 0, 1) + 0.35 * np.clip(shb, -1.5, 1.5) - 0.7 * deep + 0.22 * np.clip(detv / 8, -1.5, 1.5)
H = np.where(BA, np.maximum(H, Hb), H)
# palmera: hojas peinadas, por delante de todo
dp = cv2.distanceTransform(PALM.astype(np.uint8), cv2.DIST_L2, 5) * C.R
H = np.where(PALM, np.maximum(H, 2.4 + 0.5 * np.clip(dp / 0.8, 0, 1) + 0.2 * np.clip(det2 / 8, -1.5, 1.5)), H)
H = cv2.GaussianBlur(H.astype(np.float32), (0, 0), 0.3)

np.save(os.path.join(HERE, 'la_palma_balcones_altura.npy'), H)
Ht_, col, logo = C.tableta(H, np.zeros((C.NY, C.NX, 3), np.float32))
img = C.render(Ht_, col, logo)
im = Image.fromarray(img).resize((1600, int(1600 * C.NY / C.NX)), Image.LANCZOS)
im.save(os.path.join(HERE, 'concepto_la_palma_balcones_chocolate.png'))
ph = Image.fromarray(cv2.cvtColor(ref, cv2.COLOR_BGR2RGB)).resize((im.width, im.height))
both = Image.new('RGB', (im.width, im.height * 2 + 20), (238, 234, 227)); both.paste(ph, (0, 0)); both.paste(im, (0, im.height + 20))
both.save(os.path.join(HERE, 'la_palma_balcones_comparacion.png'))
print('ok', h0)
