"""Concepto Tenerife: el Roque Cinchado con el Teide detrás, en Las Cañadas (foto de Roberto).
Bajorrelieve en chocolate, de atrás hacia delante:
  cielo liso · pared de Las Cañadas · el Teide (coladas en regueros y la cumbre) · llano con retamas ·
  Roque Cinchado (lo más alto, con sus estratos horizontales) · rocas del primer plano a ambos lados."""
import os, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
import conceptos as C

HERE = os.path.dirname(os.path.abspath(__file__))
src = cv2.imread(os.path.join(HERE, 'tenerife_ref.png'))
h0 = src.shape[0]
CW = int(round(h0 * C.W / C.D)); X0 = 40
ref = src[:, X0:X0 + CW]; w0 = ref.shape[1]
hsv = cv2.cvtColor(cv2.GaussianBlur(ref, (0, 0), 1.0), cv2.COLOR_BGR2HSV).astype(np.float32)
HUE, S, V = hsv[..., 0] * 2, hsv[..., 1], hsv[..., 2]
L = cv2.cvtColor(ref, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32)
yy, xx = np.mgrid[0:h0, 0:w0]

def P(pts):
    m = np.zeros((h0, w0), np.uint8)
    cv2.fillPoly(m, [np.array(pts, np.int32) - [X0, 0]], 1, cv2.LINE_AA)
    return m.astype(bool)

sky = (HUE > 195) & (HUE < 240) & (S > 120)
TEIDE = P([(288, 213), (330, 205), (400, 190), (470, 175), (540, 160), (600, 140), (650, 120), (700, 100), (730, 85),
           (760, 77), (790, 88), (840, 90), (880, 100), (920, 108), (960, 118), (998, 130), (998, 240), (930, 250),
           (870, 245), (800, 252), (740, 272), (690, 292), (600, 282), (500, 266), (400, 256), (330, 256), (290, 250)]) & ~sky
CINCH = P([(192, 95), (202, 94), (240, 99), (267, 114), (283, 129), (284, 145), (284, 172), (286, 191), (288, 210), (284, 221), (283, 237), (281, 256), (279, 271), (277, 287), (273, 302), (269, 321), (260, 325), (229, 317), (202, 312), (179, 306), (175, 298), (183, 292), (198, 287), (210, 277), (215, 264), (212, 248), (200, 233), (187, 221), (182, 210), (185, 191), (189, 172), (192, 156), (189, 145), (194, 129), (190, 114)])
BASE = P([(262, 262), (300, 270), (330, 290), (355, 315), (370, 350), (360, 366), (300, 356), (262, 336)])
RROCK = P([(560, 472), (570, 420), (560, 400), (590, 360), (600, 345), (640, 340), (680, 300), (730, 280), (780, 265),
           (800, 245), (850, 240), (900, 250), (950, 240), (998, 235), (998, 472)])
LROCK = P([(0, 225), (30, 235), (55, 265), (70, 300), (75, 340), (70, 380), (110, 370), (150, 380), (170, 400),
           (180, 440), (195, 472), (0, 472)])
orange = (HUE > 8) & (HUE < 40) & (S > 90) & (V > 120)
RROCK &= orange | (V < 110)                                         # las piedras y sus sombras, no el matorral
LROCK &= orange | (V < 110)
shrub = (S < 70) & (V > 120) & ~sky & (yy > 300) & ~CINCH

def g(a):
    return cv2.resize(a.astype(np.float32), (C.NX, C.NY), interpolation=cv2.INTER_LINEAR)

SKY, TEI, CIN, BAS, RR, LR, SHR = [g(m) > 0.5 for m in (sky, TEIDE, CINCH, BASE, RROCK, LROCK, shrub)]
Lg = g(L); Ls = cv2.bilateralFilter(Lg, 7, 14, 5)
det = Ls - cv2.GaussianBlur(Ls, (0, 0), 15)
det2 = Lg - cv2.GaussianBlur(Lg, (0, 0), 4)
skyl = np.argmax(~sky, axis=0)                                     # primera fila que no es cielo, por columna
sky_mm = np.interp(np.arange(C.NX) * C.R, np.arange(w0) / w0 * C.W, skyl / h0 * C.D)[None, :]
yn = np.clip((C.Y - sky_mm) / (C.D - sky_mm), 0, 1)

H = np.full((C.NY, C.NX), 0.1, np.float32)
# suelo de Las Cañadas: sube hacia delante, con la pared del fondo y matorral de retama
Hg = 0.5 + 1.2 * yn ** 0.9 + 0.08 * np.clip(det / 10, -1.5, 1.5)
H = np.where(~SKY, Hg, H)
rh, _ = C.dots(0.5, 0.45, 41, SHR)
H = H + np.where(SHR, 0.35 * rh, 0)
# el Teide: domo grande con las coladas en regueros (detalle de la foto, reforzado en diagonal)
dt = cv2.distanceTransform(TEI.astype(np.uint8), cv2.DIST_L2, 5) * C.R
Ht = 0.5 + 1.3 * np.clip(dt / 14, 0, 1) ** 0.6 + 0.25 * np.clip(det / 10, -1.6, 1.6) + 0.06 * np.clip(det2 / 6, -1.6, 1.6)
H = np.where(TEI, np.maximum(Ht, 0.6), H)
# roques y piedras del primer plano: bloques redondeados con grietas
for M, base_h in ((LR, 2.6), (RR, 2.4), (BAS, 2.5)):
    d = cv2.distanceTransform(M.astype(np.uint8), cv2.DIST_L2, 5) * C.R
    Hr = base_h + 0.8 * np.clip(d / 3.5, 0, 1) ** 0.6 + 0.35 * np.clip(det / 10, -1.6, 1.6) + 0.10 * np.clip(det2 / 6, -1.6, 1.6)
    H = np.where(M, np.maximum(H, Hr), H)
# Roque Cinchado: lo más alto; estratos horizontales marcados
CIN = CIN & ~SKY                                                   # la silueta exacta contra el cielo, de la propia foto
# volumen de columna: perfil cilíndrico fila a fila (cada franja del roque es redonda de lado a lado)
cyl = np.zeros_like(Lg)
for r in np.where(CIN.any(1))[0]:
    xs = np.where(CIN[r])[0]
    a, b = xs.min(), xs.max()
    u = (np.arange(a, b + 1) - a) / max(b - a, 1)
    cyl[r, a:b + 1] = np.sqrt(np.clip(1 - (2 * u - 1) ** 2, 0, 1))
cyl = cv2.GaussianBlur(cyl, (0, 0), 3) * CIN
# la luz y la sombra de la foto modelan el volumen: cara iluminada adelantada, cara en sombra retrasada
Lroc = np.where(CIN, Lg, np.nan)
mroc = np.nanmean(Lroc); sroc = np.nanstd(Lroc) + 1e-6
shade = cv2.GaussianBlur(np.where(CIN, (Lg - mroc) / sroc, 0).astype(np.float32), (0, 0), 5)
kh = np.zeros((1, 61), np.float32) + 1 / 61
strata = cv2.filter2D(det, -1, kh)                                 # el detalle promediado en horizontal = bandas
cav = np.clip(-shade - 0.9, 0, 2) * CIN                         # huecos en sombra profunda (bajo la cabeza, la cintura)
Hc = 3.1 + 1.0 * cyl + 0.95 * np.clip(shade, -1.8, 1.8) - 0.9 * cav + 0.40 * np.clip(strata / 6, -1.6, 1.6) + 0.12 * np.clip(det2 / 6, -1.6, 1.6)
H = np.where(CIN, np.maximum(H, Hc), H)
H = cv2.GaussianBlur(H.astype(np.float32), (0, 0), 0.25)

np.save(os.path.join(HERE, 'tenerife_cinchado_altura.npy'), H)
Ht_, col, logo = C.tableta(H, np.zeros((C.NY, C.NX, 3), np.float32))
img = C.render(Ht_, col, logo)
im = Image.fromarray(img).resize((1600, int(1600 * C.NY / C.NX)), Image.LANCZOS)
f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 24)
lx = int((C.RIM + (C.NCX - 1) * C.CELL + C.CELL / 2) / C.W * im.width); ly = int((C.RIM + (C.NCY - 1) * C.CELL + C.CELL / 2) / C.D * im.height)
ImageDraw.Draw(im).text((lx, ly), 'LOGO', fill=(150, 120, 100), font=f, anchor='mm')
im.save(os.path.join(HERE, 'concepto_tenerife_cinchado_chocolate.png'))
ph = Image.fromarray(cv2.cvtColor(ref, cv2.COLOR_BGR2RGB)).resize((im.width, im.height))
both = Image.new('RGB', (im.width, im.height * 2 + 20), (238, 234, 227)); both.paste(ph, (0, 0)); both.paste(im, (0, im.height + 20))
both.save(os.path.join(HERE, 'tenerife_cinchado_comparacion.png'))
zx0, zy0 = int(im.width * 0.08), int(im.height * 0.12)
im.crop((zx0, zy0, zx0 + 420, zy0 + 560)).resize((630, 840), Image.LANCZOS).save(os.path.join(HERE, 'tenerife_cinchado_detalle.png'))
print('ok', CW)
