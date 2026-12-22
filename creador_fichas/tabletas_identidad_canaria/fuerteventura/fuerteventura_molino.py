"""Concepto Fuerteventura: molino de viento majorero con la montaña detrás (foto de Roberto).
Bajorrelieve en chocolate, de atrás hacia delante:
  cielo con nubes suaves · montaña con barrancos (luz y sombra de la foto) · lomas del fondo ·
  llano con el caserío blanco · torre del molino (cilindro con piedras vistas) y techo de tablas ·
  aspas de celosía con sus tablones, lo más alto de la tableta. Logo abajo a la izquierda."""
import os, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
import conceptos as C

HERE = os.path.dirname(os.path.abspath(__file__))
LOGO_COL = 0
src = cv2.imread(os.path.join(HERE, 'fuerteventura_ref.jpg'))
h0 = src.shape[0]
CW = int(round(h0 * C.W / C.D)); X0 = 60
ref = src[:, X0:X0 + CW]; w0 = ref.shape[1]
hsv = cv2.cvtColor(cv2.GaussianBlur(ref, (0, 0), 1.0), cv2.COLOR_BGR2HSV).astype(np.float32)
HUE, S, V = hsv[..., 0] * 2, hsv[..., 1], hsv[..., 2]
L = cv2.cvtColor(ref, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32)
yy, xx = np.mgrid[0:h0, 0:w0]

def P(pts):
    m = np.zeros((h0, w0), np.uint8)
    cv2.fillPoly(m, [np.array(pts, np.int32) - [X0, 0]], 1, cv2.LINE_AA)
    return m.astype(bool)

def Lines(segs, th):
    m = np.zeros((h0, w0), np.uint8)
    for a, b in segs:
        cv2.line(m, (a[0] - X0, a[1]), (b[0] - X0, b[1]), 1, th, cv2.LINE_AA)
    return m.astype(bool)

MOUNT = P([(0, 215), (60, 212), (140, 207), (185, 214), (240, 235), (300, 262), (370, 295), (430, 325), (500, 362),
           (560, 395), (620, 425), (680, 445), (740, 455), (812, 462), (812, 500), (0, 500)])
HILLS = P([(1085, 432), (1150, 428), (1200, 438), (1235, 432), (1300, 405), (1376, 388), (1376, 500), (1085, 500)])
TOWER = P([(822, 302), (1078, 302), (1082, 360), (1086, 450), (1086, 540), (812, 540), (814, 450), (818, 360)])
ROOF = P([(872, 192), (956, 184), (1000, 215), (1045, 255), (1085, 302), (868, 306)])
ANNEX = P([(1086, 446), (1128, 446), (1128, 542), (1086, 542)])
SAILS = [P([(712, 105), (768, 28), (830, 170), (795, 228), (755, 210)]),
         P([(885, 120), (1000, 0), (1032, 40), (912, 195), (850, 178)]),
         P([(665, 415), (740, 290), (760, 250), (818, 268), (800, 345), (722, 482), (690, 472)]),
         P([(830, 300), (870, 238), (892, 228), (978, 380), (932, 462), (880, 440)])]
HUB = (836, 228)
BEAMS = Lines([((692, 470), HUB), (HUB, (1012, 12)), ((746, 62), HUB), (HUB, (940, 430)), ((690, 178), (806, 218)),
               ((1082, 345), (1200, 490))], 5)
BOARDS = [P([(768, 190), (800, 125), (822, 135), (795, 222)]),          # tablones de cada aspa, junto al eje
          P([(852, 172), (882, 118), (910, 140), (880, 205)]),
          P([(755, 285), (790, 250), (815, 270), (790, 345)]),
          P([(812, 290), (858, 230), (888, 262), (840, 330)])]
BOARD = np.any(BOARDS, axis=0)
SAIL = np.any(SAILS, axis=0)
# celosía: líneas más oscuras que su entorno dentro del contorno de cada aspa
lat = (cv2.GaussianBlur(L, (0, 0), 3) - L) > 7
lat &= SAIL & ~BOARD
lat = cv2.morphologyEx(lat.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)).astype(bool)
LAT = lat | BEAMS | BOARD
FRONT = TOWER | ROOF | ANNEX
blue = (HUE > 190) & (HUE < 250) & (S > 40)
sky = ~MOUNT & ~HILLS & ~FRONT & (yy < 470)
sky &= (yy < 455) | blue
houses = (S < 45) & (V > 185) & (yy > 455) & ~FRONT & ~SAIL

def g(a):
    return cv2.resize(a.astype(np.float32), (C.NX, C.NY), interpolation=cv2.INTER_LINEAR)

SKY, MNT, HIL, TOW, ROO, ANX, LT, BRD, HOU = [g(m) > 0.5 for m in (sky, MOUNT, HILLS, TOWER, ROOF, ANNEX, LAT, BOARD, houses)]
LTs = g(LAT)
Lg = g(L); Ls = cv2.bilateralFilter(Lg, 7, 14, 5)
det = Ls - cv2.GaussianBlur(Ls, (0, 0), 15)
det2 = Lg - cv2.GaussianBlur(Lg, (0, 0), 4)

def shade(M, sig):
    m, s = Lg[M].mean(), Lg[M].std() + 1e-6
    return cv2.GaussianBlur(np.where(M, (Lg - m) / s, 0).astype(np.float32), (0, 0), sig)

H = np.full((C.NY, C.NX), 0.1, np.float32)
# nubes: relieve muy bajo, las más claras algo más altas
cl = cv2.GaussianBlur(Lg, (0, 0), 4) - cv2.GaussianBlur(Lg, (0, 0), 30)
cl = cv2.GaussianBlur(np.where(SKY, np.clip(cl / 18, -1, 1), 0).astype(np.float32), (0, 0), 3)
H = H + 0.3 + 0.3 * cl * SKY
# lomas del fondo y montaña: domo suave + luz y sombra de la foto (barrancos y crestas)
for M, b, k in ((HIL, 0.4, 0.6), (MNT, 0.5, 1.5)):
    d = cv2.distanceTransform(M.astype(np.uint8), cv2.DIST_L2, 5) * C.R
    Hm = b + k * np.clip(d / 18, 0, 1) ** 0.6 + 0.45 * np.clip(shade(M, 5), -1.8, 1.8) + 0.08 * np.clip(det2 / 6, -1.5, 1.5)
    H = np.where(M, np.maximum(Hm, b), H)
# llano: sube hacia delante; caserío en bloques blancos
yg = np.clip((C.Y - 0.76 * C.D) / (0.24 * C.D), 0, 1)
gnd = ~SKY & ~MNT & ~HIL
Hg = 0.6 + 1.0 * yg + 0.06 * np.clip(det / 10, -1.5, 1.5)
H = np.where(gnd, Hg, H)
H = np.where(HOU & gnd, Hg + 0.45, H)
# torre: cilindro con piedras vistas (las piedras oscuras salen sobre el encalado)
cyl = np.zeros_like(Lg)
for r in np.where(TOW.any(1))[0]:
    xs = np.where(TOW[r])[0]; a, b = xs.min(), xs.max()
    u = (np.arange(a, b + 1) - a) / max(b - a, 1)
    cyl[r, a:b + 1] = np.sqrt(np.clip(1 - (2 * u - 1) ** 2, 0, 1))
cyl = cv2.GaussianBlur(cyl, (0, 0), 3)
tw = Lg[TOW]
stones = cv2.GaussianBlur((((Lg < np.percentile(tw, 55) - 25)) & (TOW | ANX)).astype(np.float32), (0, 0), 1.0)
stones = cv2.morphologyEx(stones, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
Htw = 2.0 + 1.5 * cyl ** 0.7 + 0.45 * stones
H = np.where(TOW, Htw, H)
H = np.where(ANX, 2.0 + 0.45 * stones, H)
# techo: cono de tablas, más alto hacia el vértice, con las juntas de la foto
ys_, xs_ = np.where(ROO); ax_, ay_ = (936 - X0) / w0 * C.NX, 186 / h0 * C.NY
rr = np.hypot(C.X / C.R - ax_, C.Y / C.R - ay_)
Hroof = 3.4 - 0.008 * rr + 0.2 * np.clip(det2 / 6, -1.5, 1.5)
H = np.where(ROO, np.maximum(H, Hroof), H)
# aspas: celosía y tablones por delante de todo
H = np.where(LTs > 0.3, np.maximum(H, 3.8 + 0.3 * LTs), H)
H = np.where(BRD, np.maximum(H, 4.0 + 0.1 * np.clip(det2 / 6, -1.5, 1.5)), H)
H = cv2.GaussianBlur(H.astype(np.float32), (0, 0), 0.3)

np.save(os.path.join(HERE, 'fuerteventura_molino_altura.npy'), H)
Ht_, col, logo = C.tableta(H, np.zeros((C.NY, C.NX, 3), np.float32), logo_col=LOGO_COL)
img = C.render(Ht_, col, logo)
im = Image.fromarray(img).resize((1600, int(1600 * C.NY / C.NX)), Image.LANCZOS)
f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 24)
lx = int((C.RIM + LOGO_COL * C.CELL + C.CELL / 2) / C.W * im.width); ly = int((C.RIM + (C.NCY - 1) * C.CELL + C.CELL / 2) / C.D * im.height)
ImageDraw.Draw(im).text((lx, ly), 'LOGO', fill=(150, 120, 100), font=f, anchor='mm')
im.save(os.path.join(HERE, 'concepto_fuerteventura_molino_chocolate.png'))
ph = Image.fromarray(cv2.cvtColor(ref, cv2.COLOR_BGR2RGB)).resize((im.width, im.height))
both = Image.new('RGB', (im.width, im.height * 2 + 20), (238, 234, 227)); both.paste(ph, (0, 0)); both.paste(im, (0, im.height + 20))
both.save(os.path.join(HERE, 'fuerteventura_molino_comparacion.png'))
print('ok', CW)
