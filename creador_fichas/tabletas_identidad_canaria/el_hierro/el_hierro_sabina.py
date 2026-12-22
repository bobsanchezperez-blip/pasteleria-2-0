"""Concepto El Hierro: la Sabina de El Sabinar, doblada por el viento, con el mar al fondo (foto de Roberto).
Bajorrelieve en chocolate con mucho detalle, de atrás hacia delante:
  cielo liso · mar con ondas finas · suelo de tierra y piedras · copa de la sabina (masa abombada, textura de hoja
  peinada por el viento) · tronco y ramas retorcidas (lo más alto, con las fibras de la madera)."""
import os, numpy as np, cv2
from scipy import ndimage as nd
from PIL import Image, ImageDraw, ImageFont
import conceptos as C

HERE = os.path.dirname(os.path.abspath(__file__))
src = cv2.imread(os.path.join(HERE, 'hierro_sabina_ref.png'))
h0 = src.shape[0]
CW = int(round(h0 * C.W / C.D))                       # 1295: fuera la persona del borde derecho
ref = src[:, :CW]
w0 = ref.shape[1]
hsv = cv2.cvtColor(cv2.GaussianBlur(ref, (0, 0), 1.5), cv2.COLOR_BGR2HSV).astype(np.float32)
HUE, S, V = hsv[..., 0] * 2, hsv[..., 1], hsv[..., 2]
L = cv2.cvtColor(ref, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32)
yy, xx = np.mgrid[0:h0, 0:w0]
HOR = 318                                             # línea del horizonte en la foto

blue = (HUE > 185) & (HUE < 235) & (S > 55)
sand = (HUE > 12) & (HUE < 48) & (V >= 120) & (S >= 55)
wood = (S < 62) & (V > 115) & ~blue
green = (HUE > 55) & (HUE < 160) & (S > 45)
# árbol = todo lo que no es cielo/mar ni tierra, unido al tronco
tree = ~blue & ~sand
tree = cv2.morphologyEx(tree.astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))).astype(bool)
lab, n = nd.label(tree)
keep = [lab[300, 900], lab[250, 600], lab[480, 1020]]
tree = np.isin(lab, [k for k in keep if k])
# contorno general del árbol trazado sobre la foto: separa la copa del suelo de igual color
HULL = [(190, 525), (205, 490), (240, 455), (300, 420), (330, 385), (370, 358), (382, 328), (398, 298), (402, 268),
        (422, 243), (452, 213), (482, 184), (522, 158), (562, 138), (622, 113), (682, 88), (722, 68), (782, 57),
        (842, 48), (882, 42), (932, 38), (968, 42), (982, 72), (1002, 78), (1042, 76), (1072, 93), (1088, 122),
        (1098, 152), (1106, 186), (1108, 216), (1098, 242), (1082, 262), (1072, 300), (1074, 350), (1084, 410),
        (1100, 470), (1128, 505), (1152, 538), (1166, 566), (1160, 588), (1120, 606), (1070, 622), (1010, 640),
        (985, 632), (1020, 604), (985, 578), (955, 566), (942, 520), (936, 472), (930, 455), (880, 450), (820, 455),
        (770, 452), (735, 462), (712, 470), (690, 500), (650, 545), (600, 578), (545, 582), (470, 578), (400, 575),
        (330, 572), (262, 560), (215, 545)]
hull = np.zeros((h0, w0), np.uint8); cv2.fillPoly(hull, [np.array(HULL, np.int32)], 1)
tree = (tree | (hull.astype(bool) & ~blue & ~sand)) & hull.astype(bool)
# sombra bajo el arco y hueco del arco: son suelo/mar, no árbol
arch_floor = np.zeros((h0, w0), np.uint8)
cv2.fillPoly(arch_floor, [np.array([(712, 470), (760, 455), (830, 458), (900, 462), (935, 470), (945, 560), (700, 572)], np.int32)], 1)
tree &= ~arch_floor.astype(bool)
tree = nd.binary_fill_holes(tree) & ~(blue & (yy > 360))           # deja ver el mar por los huecos del tronco
shrub = (~blue & ~sand & ~tree) & (yy < 540) & (xx < 330) & (yy > 400)   # matorral de la izquierda
sea = blue & (yy >= HOR)
sky = blue & (yy < HOR)
woodm = wood & tree
folm = tree & ~woodm

def g(a, interp=cv2.INTER_LINEAR):
    return cv2.resize(a.astype(np.float32), (C.NX, C.NY), interpolation=interp)

SKY, SEA, TREE, WOOD, FOL, SHR = [g(m) > 0.5 for m in (sky, sea, tree, woodm, folm, shrub)]
Lg = g(L)
Ls = cv2.bilateralFilter(Lg, 7, 14, 5)
det = Ls - cv2.GaussianBlur(Ls, (0, 0), 20)           # ≈2 mm
det2 = Lg - cv2.GaussianBlur(Lg, (0, 0), 5)           # ≈0,5 mm
yg = C.Y; hor_mm = HOR / h0 * C.D

# suelo: sube hacia delante (perspectiva), con piedras y huellas de la foto
H = 0.7 + 0.9 * np.clip((yg - hor_mm) / (C.D - hor_mm), 0, 1)
H = H + 0.05 * np.clip(cv2.GaussianBlur(det, (0, 0), 4) / 10, -1.5, 1.5) + 0.02 * C.noise(0.4, 5)
st_h, _ = C.dots(0.05, 0.35, 8, (C.Y > hor_mm + 8))
H = H + 0.15 * st_h
# cielo y mar
H = np.where(SKY, 0.1, H)
H = np.where(SEA, 0.3 + 0.05 * np.sin(yg / 0.35 + 2.5 * C.noise(10, 6)) * np.clip((yg - hor_mm) / 3, 0, 1), H)
# matorral de la izquierda
H = np.where(SHR, 1.4 + 0.3 * np.clip(det / 12, -1.5, 1.5), H)
# copa: masa abombada + textura de hoja peinada por el viento (de izquierda a derecha, subiendo)
dt = cv2.distanceTransform(TREE.astype(np.uint8), cv2.DIST_L2, 5) * C.R
dome = np.clip(dt / 9.0, 0, 1) ** 0.6
k = cv2.getRotationMatrix2D((15, 15), -22, 1.0)
k = cv2.getRotationMatrix2D((30, 30), -22, 1.0)
streak = np.zeros((61, 61), np.float32); streak[30, 4:57] = 1; streak = cv2.warpAffine(streak, k, (61, 61)); streak /= streak.sum()
comb = cv2.filter2D(C.noise(0.18, 7), -1, streak)
comb = comb / (comb.std() + 1e-6)
Hf = 2.0 + 1.3 * dome + 0.30 * comb + 0.08 * np.clip(det / 12, -1.6, 1.6)
H = np.where(FOL, Hf, H)
# madera: lo más alto, fibras a lo largo de las ramas (detalle de la foto) y canto redondeado
dw = cv2.distanceTransform(WOOD.astype(np.uint8), cv2.DIST_L2, 5) * C.R
round_w = np.clip(dw / 0.9, 0, 1) ** 0.5
Hw = np.maximum(Hf, 2.8 + 1.0 * dome) + 1.0 * round_w + 0.12 * np.clip(cv2.GaussianBlur(det2, (0, 0), 1) / 6, -1.6, 1.6) + 0.10 * np.clip(det / 12, -1.6, 1.6)
H = np.where(WOOD, Hw, H)
# borde de la copa y del tronco contra el cielo/mar: talud corto para desmoldear
H = cv2.GaussianBlur(H.astype(np.float32), (0, 0), 0.3)

np.save(os.path.join(HERE, 'el_hierro_sabina_altura.npy'), H)
LOGO_COL = 0                                          # logo abajo a la izquierda: a la derecha están las raíces
Ht, col, logo = C.tableta(H, np.zeros((C.NY, C.NX, 3), np.float32), logo_col=LOGO_COL)
img = C.render(Ht, col, logo)
im = Image.fromarray(img).resize((1600, int(1600 * C.NY / C.NX)), Image.LANCZOS)
f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 24)
lx = int((C.RIM + LOGO_COL * C.CELL + C.CELL / 2) / C.W * im.width); ly = int((C.RIM + (C.NCY - 1) * C.CELL + C.CELL / 2) / C.D * im.height)
ImageDraw.Draw(im).text((lx, ly), 'LOGO', fill=(150, 120, 100), font=f, anchor='mm')
im.save(os.path.join(HERE, 'concepto_el_hierro_sabina_chocolate.png'))
ph = Image.fromarray(cv2.cvtColor(ref, cv2.COLOR_BGR2RGB)).resize((im.width, im.height))
both = Image.new('RGB', (im.width, im.height * 2 + 20), (238, 234, 227)); both.paste(ph, (0, 0)); both.paste(im, (0, im.height + 20))
both.save(os.path.join(HERE, 'el_hierro_sabina_comparacion.png'))
zx0, zy0 = int(im.width * 0.45), int(im.height * 0.08)
im.crop((zx0, zy0, zx0 + 700, zy0 + 470)).resize((1050, 705), Image.LANCZOS).save(os.path.join(HERE, 'el_hierro_sabina_detalle.png'))
print('ok', CW, int(TREE.mean() * 100), int(WOOD.mean() * 100))
