"""Concepto La Graciosa: Caleta de Sebo desde el mar, con sus casas blancas, muros de piedra, la playa
y la montaña volcánica al fondo (foto de Roberto). Bajorrelieve en chocolate, de atrás hacia delante:
  cielo con nubes · montaña · llano del fondo · casas (cubos con caras, puertas y ventanas hundidas) ·
  muros de piedra seca y matorral · arena y rocas de la orilla · mar con ondas (delante, lo más bajo)."""
import os, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
import conceptos as C

HERE = os.path.dirname(os.path.abspath(__file__))
src = cv2.imread(os.path.join(HERE, 'graciosa_ref.png'))
Y0 = src.shape[0] - int(round(src.shape[1] * C.D / C.W))           # fuera un poco de cielo arriba
ref = src[Y0:]
h0, w0 = ref.shape[:2]
hsv = cv2.cvtColor(cv2.GaussianBlur(ref, (0, 0), 1.0), cv2.COLOR_BGR2HSV).astype(np.float32)
HUE, S, V = hsv[..., 0] * 2, hsv[..., 1], hsv[..., 2]
L = cv2.cvtColor(ref, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32)
yy, xx = np.mgrid[0:h0, 0:w0]

def P(pts):
    m = np.zeros((h0, w0), np.uint8)
    cv2.fillPoly(m, [np.array(pts, np.int32) - [0, Y0]], 1, cv2.LINE_AA)
    return m.astype(bool)

def line_y(pts):                                           # polilínea -> y(x) en la foto recortada
    xs, ys = zip(*pts)
    return np.interp(np.arange(w0), xs, np.array(ys) - Y0)

MOUNT = P([(280, 236), (295, 213), (320, 200), (360, 185), (400, 172), (430, 166), (470, 170), (510, 180), (545, 186),
           (575, 182), (610, 176), (650, 170), (690, 175), (720, 188), (750, 205), (780, 225), (800, 236)])
sky_line = line_y([(0, 212), (140, 210), (280, 236), (295, 213), (360, 185), (430, 166), (510, 180), (575, 182),
                   (650, 170), (720, 188), (780, 225), (800, 234), (1010, 234)])
sea_line = line_y([(0, 425), (100, 424), (300, 414), (500, 396), (650, 386), (800, 372), (1010, 368)])
SKY = (yy < sky_line[None, :]) & ~MOUNT
SEA = yy > sea_line[None, :]
LANDZ = ~SKY & ~SEA & ~MOUNT
house = LANDZ & (S < 38) & (V > 150) & (yy < 340 - Y0)
house = cv2.morphologyEx(house.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)).astype(bool)
house_zone = cv2.dilate(house.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool) & LANDZ & (yy < 335 - Y0)
window = house_zone & ~house & (V < 120)
ochre = LANDZ & (HUE > 20) & (HUE < 45) & (S > 60) & (V > 140) & (yy < 310 - Y0) & (xx > 590) & (xx < 740)   # la casa de piedra
stone = LANDZ & (V < 85) & ~window & (yy > 280 - Y0)
bush = LANDZ & (HUE > 35) & (HUE < 130) & (S > 70) & (V < 130) & (yy < 380 - Y0)
cloud = SKY & (S < 40) & (V > 185)

def g(a):
    return cv2.resize(a.astype(np.float32), (C.NX, C.NY), interpolation=cv2.INTER_LINEAR)

SKYg, SEAg, MOU, HOU, WIN, OCH, STO, BUS, CLO = [g(m) > 0.5 for m in (SKY, SEA, MOUNT, house, window, ochre, stone, bush, cloud)]
Lg = g(L); Vg = g(V); Ls = cv2.bilateralFilter(Lg, 7, 14, 5)
det = Ls - cv2.GaussianBlur(Ls, (0, 0), 15)
det2 = Lg - cv2.GaussianBlur(Lg, (0, 0), 4)
sky_mm = np.interp(np.arange(C.NX) * C.R, np.arange(w0) / w0 * C.W, sky_line / h0 * C.D)[None, :]
sea_mm = np.interp(np.arange(C.NX) * C.R, np.arange(w0) / w0 * C.W, sea_line / h0 * C.D)[None, :]
yn = np.clip((C.Y - sky_mm) / np.maximum(sea_mm - sky_mm, 1), 0, 1)

# cielo y nubes
H = np.full((C.NY, C.NX), 0.1, np.float32)
cl = cv2.GaussianBlur(np.where(CLO, np.clip((Lg - 175) / 60, 0, 1), 0).astype(np.float32), (0, 0), 8)
H = H + 0.55 * cl
# montaña: domo con sus regueros
dm = cv2.distanceTransform(MOU.astype(np.uint8), cv2.DIST_L2, 5) * C.R
Hm = 0.5 + 0.9 * np.clip(dm / 8, 0, 1) ** 0.6 + 0.12 * np.clip(det / 10, -1.5, 1.5)
H = np.where(MOU, Hm, H)
# suelo (llano del fondo, calles, arena): sube hacia la orilla
Hg = 1.0 + 0.9 * yn + 0.06 * np.clip(cv2.GaussianBlur(det, (0, 0), 3) / 10, -1.5, 1.5) + 0.03 * C.noise(0.3, 33)
LANDg = ~SKYg & ~SEAg & ~MOU
H = np.where(LANDg, Hg, H)
# casas: cubos que salen del suelo; caras iluminadas algo más altas que las de sombra (se leen los volúmenes)
face = np.clip((Vg - 175) / 50, 0, 1)
Hh = Hg + 1.4 + 0.3 * face
Hh = np.where(OCH, Hg + 1.3 + 0.15 * np.clip(det2 / 6, -1.5, 1.5), Hh)          # casa de piedra con textura
H = np.where(HOU | OCH, Hh, H)
H = np.where(WIN & (H > 1.5), H - 0.55, H)                                                     # puertas y ventanas hundidas
# muros de piedra seca y matorral
H = np.where(STO, Hg + 0.45 + 0.25 * np.clip(det2 / 6, -1.6, 1.6), H)
bh, _ = C.dots(1.2, 0.5, 31, BUS)
H = np.where(BUS, Hg + 0.4 + 0.45 * bh, H)
# mar: lo más bajo, ondas horizontales que se abren hacia delante y reflejos
sd = np.clip((C.Y - sea_mm) / (C.D - sea_mm.min()), 0, 1)
waves = np.sin(C.Y / (0.35 + 0.9 * sd) + 1.5 * C.noise(8, 32))
Hs = 0.55 + 0.06 * waves + 0.05 * np.clip(det / 10, -1.5, 1.5)
H = np.where(SEAg, Hs, H)
H = cv2.GaussianBlur(H.astype(np.float32), (0, 0), 0.25)

np.save(os.path.join(HERE, 'la_graciosa_caleta_altura.npy'), H)
Ht, col, logo = C.tableta(H, np.zeros((C.NY, C.NX, 3), np.float32))               # logo abajo a la derecha, sobre el mar
img = C.render(Ht, col, logo)
im = Image.fromarray(img).resize((1600, int(1600 * C.NY / C.NX)), Image.LANCZOS)
f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 24)
lx = int((C.RIM + (C.NCX - 1) * C.CELL + C.CELL / 2) / C.W * im.width); ly = int((C.RIM + (C.NCY - 1) * C.CELL + C.CELL / 2) / C.D * im.height)
ImageDraw.Draw(im).text((lx, ly), 'LOGO', fill=(150, 120, 100), font=f, anchor='mm')
im.save(os.path.join(HERE, 'concepto_la_graciosa_caleta_chocolate.png'))
ph = Image.fromarray(cv2.cvtColor(ref, cv2.COLOR_BGR2RGB)).resize((im.width, im.height))
both = Image.new('RGB', (im.width, im.height * 2 + 20), (238, 234, 227)); both.paste(ph, (0, 0)); both.paste(im, (0, im.height + 20))
both.save(os.path.join(HERE, 'la_graciosa_caleta_comparacion.png'))
zx0, zy0 = int(im.width * 0.0), int(im.height * 0.25)
im.crop((zx0, zy0, zx0 + 800, zy0 + 450)).resize((1200, 675), Image.LANCZOS).save(os.path.join(HERE, 'la_graciosa_caleta_detalle.png'))
print('ok', Y0)
