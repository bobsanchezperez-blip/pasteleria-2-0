"""Concepto La Gomera: el Roque de Agando sobre las laderas verdes, con nubes de relieve (foto de Roberto).
Bajorrelieve en chocolate, de atrás hacia delante:
  cielo con nubes en relieve suave · sierras del fondo (derecha) · cresta con acantilados (izquierda) ·
  lomas verdes con la carretera en curva y pinos · el roque (lo más alto, con sus grietas verticales)."""
import os, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
import conceptos as C

HERE = os.path.dirname(os.path.abspath(__file__))
src = cv2.imread(os.path.join(HERE, 'gomera_agando_ref.png'))
TOP = 28                                                    # cielo añadido arriba: la cima del roque no toca el borde
src = np.vstack([np.repeat(src[:1], TOP, axis=0), src])
h0 = src.shape[0]
CW = int(round(h0 * C.W / C.D)); X0 = src.shape[1] - CW          # recorte por la izquierda: el roque queda centrado
ref = src[:, X0:]
w0 = ref.shape[1]
hsv = cv2.cvtColor(cv2.GaussianBlur(ref, (0, 0), 1.2), cv2.COLOR_BGR2HSV).astype(np.float32)
HUE, S, V = hsv[..., 0] * 2, hsv[..., 1], hsv[..., 2]
L = cv2.cvtColor(ref, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32)

def P(pts):                       # polígono en coordenadas de la foto original
    m = np.zeros((h0, w0), np.uint8)
    cv2.fillPoly(m, [np.array(pts, np.int32) - [X0, -TOP]], 1, cv2.LINE_AA)
    return m.astype(bool)

AGANDO = P([(528, 562), (528, 330), (532, 298), (536, 268), (548, 230), (565, 190), (588, 142), (608, 96), (624, 62),
            (645, 30), (670, 14), (702, 9), (740, 11), (766, 20), (786, 40), (802, 70), (816, 102), (830, 140),
            (845, 182), (854, 228), (861, 262), (872, 290), (902, 312), (930, 342), (955, 382), (974, 422), (990, 462),
            (1000, 502), (1006, 540), (1010, 562)])
LEFT_RIDGE = P([(0, 562), (0, 244), (40, 250), (100, 262), (160, 272), (205, 276), (245, 279), (300, 281), (350, 276),
                (420, 271), (468, 278), (500, 288), (514, 300), (528, 312), (528, 562)])
RIGHT_MTS = P([(860, 562), (860, 300), (930, 316), (965, 309), (1000, 303), (1040, 298), (1068, 291), (1100, 289),
               (1130, 284), (1154, 282), (1154, 562)])
LAND = LEFT_RIDGE | RIGHT_MTS | AGANDO
yy, xx = np.mgrid[0:h0, 0:w0]
green = (HUE > 55) & (HUE < 170) & (S > 55) & LAND
road = (S < 40) & (V > 150) & LAND & ~AGANDO & (yy > 300 + TOP)
rock = AGANDO & ~(green & (yy > 280 + TOP))                               # el pie del roque cubierto de verde es ladera
cloud = ~LAND & (S < 50) & (V > 185)

def g(a):
    return cv2.resize(a.astype(np.float32), (C.NX, C.NY), interpolation=cv2.INTER_LINEAR)

LANDg, ROCK, GREEN, ROAD, CLOUD, RIGHT, LEFT = [g(m) > 0.5 for m in (LAND, rock, green, road, cloud, RIGHT_MTS & ~AGANDO, LEFT_RIDGE)]
Lg = g(L); Ls = cv2.bilateralFilter(Lg, 7, 14, 5)
det = Ls - cv2.GaussianBlur(Ls, (0, 0), 20)
det2 = Lg - cv2.GaussianBlur(Lg, (0, 0), 5)
ytop = (245 + TOP) / h0 * C.D
yn = np.clip((C.Y - ytop) / (C.D - ytop), 0, 1)

# cielo y nubes
H = np.full((C.NY, C.NX), 0.1, np.float32)
cl = cv2.GaussianBlur(np.where(CLOUD, np.clip((Lg - 170) / 70, 0, 1), 0).astype(np.float32), (0, 0), 6)
H = H + 0.75 * cl + 0.06 * np.where(CLOUD, np.clip(det / 12, -1, 1), 0)
# sierras de la derecha (lejos, bajas)
Hr = 0.7 + 0.5 * yn + 0.15 * np.clip(det / 12, -1.5, 1.5)
H = np.where(RIGHT, Hr, H)
# cresta de la izquierda con acantilados
Hl = 1.0 + 1.6 * yn ** 0.8 + 0.22 * np.clip(det / 12, -1.6, 1.6) + 0.06 * np.clip(det2 / 6, -1.6, 1.6)
H = np.where(LEFT, Hl, H)
# vegetación: bultitos de matorral y pinos en la parte baja
veg, _ = C.dots(0.35, 0.35, 12, GREEN)
pines, pm = C.dots(0.06, 0.8, 13, GREEN & (C.Y > C.D * 0.72) & (C.X > C.W * 0.4))
H = H + np.where(GREEN, 0.12 * veg + 0.5 * pines, 0)
# carretera: surco liso
H = np.where(cv2.dilate(ROAD.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0, H - 0.25, H)
# el roque: lo más alto, abombado, con las grietas verticales de la pared
dr = cv2.distanceTransform(ROCK.astype(np.uint8), cv2.DIST_L2, 5) * C.R
dome = np.clip(dr / 10.0, 0, 1) ** 0.55
k = np.zeros((41, 41), np.float32); k[4:37, 20] = 1; k = cv2.warpAffine(k, cv2.getRotationMatrix2D((20, 20), 12, 1), (41, 41)); k /= k.sum()
fis = cv2.filter2D(C.noise(0.15, 14), -1, k); fis /= fis.std() + 1e-6           # fisuras verticales de la fonolita
Lbig = cv2.GaussianBlur(Lg, (0, 0), 25)
Hk = 2.8 + 1.1 * dome + 0.45 * np.clip((Lbig - 120) / 40, -1.5, 1.5) + 0.30 * np.clip(det / 12, -1.6, 1.6) + 0.04 * np.clip(det2 / 6, -1.6, 1.6) + 0.22 * fis
H = np.where(ROCK, np.maximum(H, Hk), H)
H = cv2.GaussianBlur(H.astype(np.float32), (0, 0), 0.3)

np.save(os.path.join(HERE, 'la_gomera_agando_altura.npy'), H)
LOGO_COL = 0
Ht, col, logo = C.tableta(H, np.zeros((C.NY, C.NX, 3), np.float32), logo_col=LOGO_COL)
img = C.render(Ht, col, logo)
im = Image.fromarray(img).resize((1600, int(1600 * C.NY / C.NX)), Image.LANCZOS)
f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 24)
lx = int((C.RIM + LOGO_COL * C.CELL + C.CELL / 2) / C.W * im.width); ly = int((C.RIM + (C.NCY - 1) * C.CELL + C.CELL / 2) / C.D * im.height)
ImageDraw.Draw(im).text((lx, ly), 'LOGO', fill=(150, 120, 100), font=f, anchor='mm')
im.save(os.path.join(HERE, 'concepto_la_gomera_agando_chocolate.png'))
ph = Image.fromarray(cv2.cvtColor(ref, cv2.COLOR_BGR2RGB)).resize((im.width, im.height))
both = Image.new('RGB', (im.width, im.height * 2 + 20), (238, 234, 227)); both.paste(ph, (0, 0)); both.paste(im, (0, im.height + 20))
both.save(os.path.join(HERE, 'la_gomera_agando_comparacion.png'))
zx0, zy0 = int(im.width * 0.4), int(im.height * 0.0)
im.crop((zx0, zy0, zx0 + 700, zy0 + 470)).resize((1050, 705), Image.LANCZOS).save(os.path.join(HERE, 'la_gomera_agando_detalle.png'))
print('ok', X0, CW)
