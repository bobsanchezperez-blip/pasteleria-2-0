"""Concepto Gran Canaria «La Ventana del Nublo»: el arco de roca enmarca el Roque Nublo, el Bentayga y el Teide al fondo.
Bajorrelieve con mucho detalle, solo chocolate:
  - marco de roca: lo más alto, con estratos y grietas sacados de la foto + microtextura;
  - dentro de la ventana la profundidad sale de la bruma del atardecer (más claro = más lejos): cielo liso,
    Teide en relieve mínimo, sierras del fondo, Bentayga, macizo del Nublo y pinar delante con copas."""
import os, numpy as np, cv2
from scipy import ndimage as nd
from PIL import Image, ImageDraw, ImageFont
import conceptos as C

HERE = os.path.dirname(os.path.abspath(__file__))
ref = cv2.imread(os.path.join(HERE, 'gc_ventana_ref.png'))[:, 18:]          # fuera la franja oscura de la izquierda
h0, w0 = ref.shape[:2]
L = cv2.cvtColor(ref, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32)

# --- marco de roca: donde la foto tiene textura fuerte, unido al borde
mu = cv2.GaussianBlur(L, (0, 0), 3); sd = np.sqrt(np.clip(cv2.GaussianBlur(L * L, (0, 0), 3) - mu * mu, 0, None))
sd = cv2.GaussianBlur(sd, (0, 0), 4)
fr = cv2.morphologyEx((sd > 10).astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21)))
lab, n = nd.label(fr); edge = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]])) - {0}
fr = np.isin(lab, list(edge))
yy, xx = np.mgrid[0:h0, 0:w0]
fr &= ~((yy > 470) & (xx > 470) & (xx < 990))                                  # el pinar de abajo no es marco
fr = nd.binary_fill_holes(fr)
fr = cv2.erode(fr.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))).astype(bool)
fr = cv2.GaussianBlur(fr.astype(np.float32), (0, 0), 1.5) > 0.5
win = ~fr

def g(a, interp=cv2.INTER_LINEAR):
    return cv2.resize(a.astype(np.float32), (C.NX, C.NY), interpolation=interp)

Lg = g(L); FR = g(fr) > 0.5; WIN = ~FR
Ls = cv2.bilateralFilter(Lg, 9, 12, 6)
det = Ls - cv2.GaussianBlur(Ls, (0, 0), 2.5 / C.R * 0.1 * 10)                   # detalle fino (≈2,5 mm)
det2 = Ls - cv2.GaussianBlur(Ls, (0, 0), 0.8 / C.R * 0.1 * 10)                   # microdetalle (≈0,8 mm)

# --- dentro de la ventana: profundidad por la bruma
sky = WIN & (Ls > 150)
cl = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(4, 8)).apply(np.clip(Ls, 0, 255).astype(np.uint8)).astype(np.float32)
d0 = np.clip((150 - cv2.GaussianBlur(Ls, (0, 0), 2)) / 75, 0, 1)                 # 0 lejos (claro) .. 1 cerca (oscuro)
d1 = np.clip((200 - cv2.GaussianBlur(cl, (0, 0), 3)) / 150, 0, 1)
depth = np.clip(0.55 * d0 + 0.45 * d1, 0, 1)
NB = 6                                                                           # planos de profundidad con canto nítido
q = depth * NB; fq = q - np.floor(q)
depth = (np.floor(q) + np.clip((fq - 0.75) / 0.25, 0, 1) ** 2) / NB
Hw = 0.25 + 3.0 * depth
Hw = np.where(sky, 0.15, Hw)
# Teide y la loma de su izquierda: silueta trazada sobre la foto
teide = np.zeros((h0, w0), np.uint8)
cv2.fillPoly(teide, [np.array([(522, 172), (540, 166), (562, 163), (584, 158), (598, 149), (606, 147), (616, 150),
                               (634, 160), (652, 168), (660, 173)], np.int32) - [18, 0]], 1, cv2.LINE_AA)
cv2.fillPoly(teide, [np.array([(458, 172), (472, 167), (492, 166), (508, 171)], np.int32) - [18, 0]], 1, cv2.LINE_AA)
TE = g(teide) > 0.5
dte = cv2.distanceTransform(TE.astype(np.uint8), cv2.DIST_L2, 5) * C.R
Hw = np.where(TE, 0.15 + 0.45 * np.clip(dte / 0.8, 0, 1), Hw)
# Roque Bentayga: silueta trazada (en la bruma la luminancia no lo separa del fondo)
ben = np.zeros((h0, w0), np.uint8)
cv2.fillPoly(ben, [np.array([(848, 556), (850, 420), (866, 400), (878, 382), (883, 364), (890, 352), (897, 348),
                             (907, 350), (913, 362), (916, 384), (928, 406), (952, 432), (982, 458), (1004, 488),
                             (1012, 556)], np.int32) - [18, 0]], 1, cv2.LINE_AA)
BE = g(ben) > 0.5
dbe = cv2.distanceTransform(BE.astype(np.uint8), cv2.DIST_L2, 5) * C.R
Hbe = 2.0 + 0.5 * np.clip(dbe / 0.8, 0, 1) ** 0.6 + 0.15 * np.clip(det / 12, -1.5, 1.5)
Hw = np.where(BE, np.maximum(Hw, Hbe), Hw)
# nubes del atardecer: bandas horizontales muy suaves en el cielo
Hw = Hw + np.where(sky, 0.05 * np.sin(C.Y / 2.2 + 1.2 * C.noise(15, 3)), 0)
# detalle de roca y vegetación en las sierras
Hw = Hw + np.where(sky | TE, 0, 0.22 * np.clip(det / 12, -1.5, 1.5) + 0.06 * np.clip(det2 / 6, -1.5, 1.5))
# pinar delantero: copas
pin_zone = WIN & (C.Y > C.D * 0.86)
ph, _ = C.dots(0.9, 0.45, 11, pin_zone)
Hw = Hw + 0.4 * ph * pin_zone

# --- marco: roca alta con estratos y grietas
dfr = cv2.distanceTransform(FR.astype(np.uint8), cv2.DIST_L2, 5) * C.R
Hf = 4.2 + 0.9 * np.clip(dfr / 6, 0, 1) ** 0.6                                  # sube hacia fuera: el arco «abraza» la ventana
Lf = cv2.bilateralFilter(Lg, 15, 25, 12)
detf = Lf - cv2.GaussianBlur(Lf, (0, 0), 30)
Hf = Hf + 0.6 * np.clip(detf / 18, -1.6, 1.6) + 0.08 * np.clip(det2 / 7, -1.6, 1.6)
Hf = Hf + 0.35 * (cv2.GaussianBlur(Lg, (0, 0), 30) - Lg.mean()) / 40             # volúmenes grandes de la roca
Hf = Hf + 0.08 * C.noise(0.25, 21)                                              # poro de la roca
ramp = np.clip(dfr / 1.2, 0, 1)                                                 # canto interior en talud (desmoldeo)
H = np.where(FR, Hw * (1 - ramp) + Hf * ramp, Hw).astype(np.float32)
H = cv2.GaussianBlur(H, (0, 0), 0.25)

np.save(os.path.join(HERE, 'gran_canaria_ventana_altura.npy'), H)
LOGO_COL = 0                                                                    # logo abajo a la IZQUIERDA: el Bentayga queda libre
Ht, col, logo = C.tableta(H, np.zeros((C.NY, C.NX, 3), np.float32), logo_col=LOGO_COL)
img = C.render(Ht, col, logo)
im = Image.fromarray(img).resize((1600, int(1600 * C.NY / C.NX)), Image.LANCZOS)
dr = ImageDraw.Draw(im)
f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 24)
lx = int((C.RIM + LOGO_COL * C.CELL + C.CELL / 2) / C.W * im.width); ly = int((C.RIM + (C.NCY - 1) * C.CELL + C.CELL / 2) / C.D * im.height)
dr.text((lx, ly), 'LOGO', fill=(150, 120, 100), font=f, anchor='mm')
im.save(os.path.join(HERE, 'concepto_gran_canaria_ventana_chocolate.png'))
ph_ = Image.open(os.path.join(HERE, 'gc_ventana_ref.png')).convert('RGB').crop((18, 0, 1096, 556)).resize((im.width, im.height))
both = Image.new('RGB', (im.width, im.height * 2 + 20), (238, 234, 227)); both.paste(ph_, (0, 0)); both.paste(im, (0, im.height + 20))
both.save(os.path.join(HERE, 'gran_canaria_ventana_comparacion.png'))
# detalle ampliado de la zona del Nublo
zx0, zy0 = int(im.width * 0.2), int(im.height * 0.3)
im.crop((zx0, zy0, zx0 + 700, zy0 + 420)).resize((1050, 630), Image.LANCZOS).save(os.path.join(HERE, 'gran_canaria_ventana_detalle.png'))
print('ok')
