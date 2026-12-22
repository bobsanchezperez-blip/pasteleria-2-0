"""Concepto Tenerife (alternativa): Roques de García con el Roque Cinchado y el Teide (panorámica de Roberto).
Bajorrelieve en chocolate, de atrás hacia delante:
  cielo con nubes suaves · el Teide (coladas y la cumbre) · llano de Las Cañadas con retamas y piedras ·
  Roque Cinchado (volumen modelado con la sombra de la foto) · gran roque del primer plano a la izquierda."""
import os, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
import conceptos as C

HERE = os.path.dirname(os.path.abspath(__file__))
src = cv2.imread(os.path.join(HERE, 'tenerife2_ref.png'))
h0 = src.shape[0]
CW = int(round(h0 * C.W / C.D)); X0 = 175
ref = src[:, X0:X0 + CW]; w0 = ref.shape[1]
hsv = cv2.cvtColor(cv2.GaussianBlur(ref, (0, 0), 1.0), cv2.COLOR_BGR2HSV).astype(np.float32)
HUE, S, V = hsv[..., 0] * 2, hsv[..., 1], hsv[..., 2]
L = cv2.cvtColor(ref, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32)
yy, xx = np.mgrid[0:h0, 0:w0]; xa = xx + X0

def P(pts):
    m = np.zeros((h0, w0), np.uint8)
    cv2.fillPoly(m, [np.array(pts, np.int32) - [X0, 0]], 1, cv2.LINE_AA)
    return m.astype(bool)

TEIDE = P([(375, 205), (420, 195), (480, 180), (540, 165), (590, 150), (625, 135), (650, 130), (670, 138), (720, 155),
           (780, 175), (850, 195), (920, 215), (1000, 235), (1000, 300), (880, 290), (790, 302), (700, 300),
           (600, 280), (500, 262), (420, 252), (375, 245)])
CINCH = P([(318, 60), (345, 57), (372, 63), (385, 80), (386, 110), (382, 140), (378, 170), (372, 200), (368, 225),
           (355, 245), (330, 248), (305, 235), (292, 218), (305, 205), (320, 195), (325, 175), (318, 155), (305, 135),
           (300, 110), (305, 85)])
BIG = P([(170, 112), (195, 115), (225, 128), (250, 150), (265, 180), (272, 215), (285, 255), (305, 295), (325, 330),
         (340, 360), (345, 395), (340, 410), (170, 410)])
blue = (HUE > 195) & (HUE < 245) & (S > 80)
cloud = (S < 75) & (V > 185) & (yy < 235) & ~TEIDE & ~CINCH & ~BIG
sky = (blue | cloud) & ~TEIDE & ~CINCH & ~BIG
sky = cv2.morphologyEx(sky.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)).astype(bool)
orange = (HUE > 5) & (HUE < 40) & (S > 85) & (V > 110)
ROCKS = (orange | (V < 75)) & (yy > 280) & (xa > 560) & ~sky & ~TEIDE
ROCKS = cv2.morphologyEx(ROCKS.astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
shrub = (HUE > 38) & (HUE < 110) & (S > 40) & (V > 80) & (yy > 240) & ~BIG & ~CINCH & ~TEIDE
shrub = cv2.morphologyEx(shrub.astype(np.uint8), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
shrub = cv2.morphologyEx(shrub, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))).astype(bool)   # cojines de retama, no granos
ROCKS = cv2.morphologyEx(ROCKS, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))).astype(bool) & ~shrub
road = (S < 40) & (V > 170) & (yy > 370) & (xa > 380) & (xa < 700)

def g(a):
    return cv2.resize(a.astype(np.float32), (C.NX, C.NY), interpolation=cv2.INTER_LINEAR)

SKY, CLD, TEI, CIN, BG, RK, SHR, RD = [g(m) > 0.5 for m in (sky, cloud & sky, TEIDE, CINCH, BIG, ROCKS, shrub, road)]
CIN &= ~SKY; BG &= ~SKY
Lg = g(L); Ls = cv2.bilateralFilter(Lg, 7, 14, 5)
det = Ls - cv2.GaussianBlur(Ls, (0, 0), 15)
det2 = Lg - cv2.GaussianBlur(Lg, (0, 0), 4)
skyl = np.argmax(~sky, axis=0)
sky_mm = np.interp(np.arange(C.NX) * C.R, np.arange(w0) / w0 * C.W, skyl / h0 * C.D)[None, :]
yn = np.clip((C.Y - sky_mm) / (C.D - sky_mm), 0, 1)

H = np.full((C.NY, C.NX), 0.1, np.float32)
# nubes: relieve muy bajo y suave, barrido en la dirección del viento
cl = cv2.GaussianBlur(np.where(CLD, np.clip((Lg - 70) / 30, 0, 1), 0).astype(np.float32), (0, 0), 4)
H = H + 0.35 * cl
# suelo de Las Cañadas, retamas en cojín, carretera lisa
Hg = 0.5 + 1.2 * yn ** 0.9 + 0.03 * np.clip(det / 10, -1.5, 1.5)
G = ~SKY & ~TEI
H = np.where(G, Hg, H)
rh, _ = C.dots(0.6, 0.5, 41, SHR)
dsh = cv2.distanceTransform(SHR.astype(np.uint8), cv2.DIST_L2, 5) * C.R
H = H + np.where(SHR, 0.7 * np.clip(dsh / 3, 0, 1) ** 0.5 + 0.12 * rh, 0)
H = np.where(RD, Hg - 0.15, H)
# el Teide: domo con regueros de coladas y la cumbre
dt = cv2.distanceTransform(TEI.astype(np.uint8), cv2.DIST_L2, 5) * C.R
detT = cv2.GaussianBlur(det, (0, 0), 1.8)                          # regueros suaves, sin grano
Ht = 0.5 + 1.7 * np.clip(dt / 16, 0, 1) ** 0.6 + 0.16 * np.clip(detT / 8, -1.6, 1.6)
Tm = Lg[TEI].mean(); Ts = Lg[TEI].std() + 1e-6
shT = cv2.GaussianBlur(np.where(TEI, (Lg - Tm) / Ts, 0).astype(np.float32), (0, 0), 7)   # cara en sombra / cara al sol
Ht = Ht + 0.45 * np.clip(shT, -1.6, 1.6)
H = np.where(TEI, np.maximum(Ht, 0.6), H)
# piedras del llano
d = cv2.distanceTransform(RK.astype(np.uint8), cv2.DIST_L2, 5) * C.R
Hr = Hg + 0.5 + 0.7 * np.clip(d / 2.5, 0, 1) ** 0.6 + 0.3 * np.clip(det / 10, -1.6, 1.6)
H = np.where(RK, np.maximum(H, Hr), H)

def roque(M, base, k_cyl, k_sh, k_st=0.35):
    """Volumen modelado con la luz de la foto: columna redonda fila a fila, caras en sombra hundidas."""
    cyl = np.zeros_like(Lg)
    for r in np.where(M.any(1))[0]:
        xs = np.where(M[r])[0]; a, b = xs.min(), xs.max()
        u = (np.arange(a, b + 1) - a) / max(b - a, 1)
        cyl[r, a:b + 1] = np.sqrt(np.clip(1 - (2 * u - 1) ** 2, 0, 1))
    cyl = cv2.GaussianBlur(cyl, (0, 0), 3) * M
    Lr = Lg[M]; m, s = Lr.mean(), Lr.std() + 1e-6
    sh = cv2.GaussianBlur(np.where(M, (Lg - m) / s, 0).astype(np.float32), (0, 0), 5)
    cav = np.clip(-sh - 0.9, 0, 2) * M
    strata = cv2.filter2D(det, -1, np.full((1, 41), 1 / 41, np.float32))
    return (base + k_cyl * cyl + k_sh * np.clip(sh, -1.8, 1.8) - 0.9 * cav
            + k_st * np.clip(strata / 6, -1.6, 1.6) + 0.15 * np.clip(det2 / 6, -1.6, 1.6))

H = np.where(CIN, np.maximum(H, roque(CIN, 2.9, 1.0, 0.95)), H)
H = np.where(BG, np.maximum(H, roque(BG, 3.0, 1.2, 0.8, 0.12)), H)
H = cv2.GaussianBlur(H.astype(np.float32), (0, 0), 0.25)

np.save(os.path.join(HERE, 'tenerife_roques_altura.npy'), H)
Ht_, col, logo = C.tableta(H, np.zeros((C.NY, C.NX, 3), np.float32))
img = C.render(Ht_, col, logo)
im = Image.fromarray(img).resize((1600, int(1600 * C.NY / C.NX)), Image.LANCZOS)
f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 24)
lx = int((C.RIM + (C.NCX - 1) * C.CELL + C.CELL / 2) / C.W * im.width); ly = int((C.RIM + (C.NCY - 1) * C.CELL + C.CELL / 2) / C.D * im.height)
ImageDraw.Draw(im).text((lx, ly), 'LOGO', fill=(150, 120, 100), font=f, anchor='mm')
im.save(os.path.join(HERE, 'concepto_tenerife_roques_chocolate.png'))
ph = Image.fromarray(cv2.cvtColor(ref, cv2.COLOR_BGR2RGB)).resize((im.width, im.height))
both = Image.new('RGB', (im.width, im.height * 2 + 20), (238, 234, 227)); both.paste(ph, (0, 0)); both.paste(im, (0, im.height + 20))
both.save(os.path.join(HERE, 'tenerife_roques_comparacion.png'))
print('ok', CW)
