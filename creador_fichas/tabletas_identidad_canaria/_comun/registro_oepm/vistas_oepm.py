"""Vistas para la solicitud de diseño industrial (OEPM): planta, perspectiva, alzado frontal y alzado lateral
de cada tableta, renderizadas desde su mapa de alturas, sobre fondo blanco y sin textos."""
import os, sys, numpy as np, cv2
from PIL import Image
sys.path.insert(0, '/home/claude/canarias')
os.chdir('/home/claude/canarias')
import conceptos as C

OUT = '/home/claude/oepm/vistas'; os.makedirs(OUT, exist_ok=True)
BASE = 6.0                      # grosor del cuerpo bajo el relieve (mm)
CH = np.array([92, 56, 38], np.float32)
ISLAS = [('lanzarote', None, None), ('la_graciosa', 'la_graciosa_caleta', None), ('fuerteventura', 'fuerteventura_molino', 0),
         ('gran_canaria', 'gran_canaria_ventana', 0), ('tenerife', 'tenerife_cinchado', None), ('la_gomera', 'la_gomera_agando', 0),
         ('la_palma', 'la_palma_balcones', None), ('el_hierro', 'el_hierro_sabina', 0)]

def alturas(base, lc):
    if base is None:
        Zg = np.load('mascaras_la_geria.npz')['Z'].astype(np.float32)
        return cv2.resize(Zg, (C.NX, C.NY), interpolation=cv2.INTER_AREA) - 3.9, True
    H = np.load(base + '_altura.npy').astype(np.float32)
    Ht, _, _ = C.tableta(H, np.zeros((C.NY, C.NX, 3), np.float32), logo_col=lc)
    return Ht, False

def blanco(img, pad=60):
    h, w = img.shape[:2]
    o = np.full((h + 2 * pad, w + 2 * pad, 3), 255, np.uint8); o[pad:pad + h, pad:pad + w] = img
    return o

def perspectiva(H, top, elev=26):
    s = 1                                                       # 0,1 mm por píxel
    Hs = cv2.resize(H, (C.NX // s, C.NY // s), interpolation=cv2.INTER_AREA)
    col = cv2.resize(top, (C.NX // s, C.NY // s), interpolation=cv2.INTER_AREA).astype(np.float32)
    ny, nx = Hs.shape; px = C.R * s
    e = np.radians(elev); se, ce = np.sin(e), np.cos(e)
    zmin = Hs.min()
    v = (np.arange(ny)[:, None] * px * se - (Hs - zmin) * ce) / px     # fila de pantalla de cada punto
    vbot = (ny * px * se + BASE * ce) / px
    top_v = v.min(); off = -top_v + 4
    oh = int(vbot + off + 6)
    img = np.full((oh, nx, 3), 255, np.float32)
    rows = np.arange(oh)[:, None]
    vf = v[-1] + off
    face = (rows >= vf[None, :]) & (rows <= vbot + off)
    img[face] = (CH * 0.55)
    ybuf = vf.copy()
    for r in range(ny - 1, -1, -1):
        vr = v[r] + off
        m = (rows >= vr[None, :]) & (rows < ybuf[None, :])
        if m.any():
            img[m] = np.broadcast_to(col[r][None, :, :], (oh, nx, 3))[m]
        ybuf = np.minimum(ybuf, vr)
    return np.clip(img, 0, 255).astype(np.uint8)

def alzado(prof, largo_px, px):
    """Silueta de la tableta vista de canto: cuerpo + perfil máximo del relieve."""
    z = prof - prof.min()
    hmax = z.max() + BASE
    oh = int(hmax / px) + 8
    img = np.full((oh, len(prof), 3), 255, np.uint8)
    for i, zi in enumerate(z):
        top = int((hmax - (zi + BASE)) / px) + 4
        img[top:oh - 4, i] = (CH * 0.9).astype(np.uint8)
    img[oh - 4 - int(BASE / px):oh - 4] = (CH * 0.6).astype(np.uint8)   # cuerpo, algo más oscuro que el relieve
    return img

for n, (isla, base, lc) in enumerate(ISLAS, 1):
    H, raw = alturas(base, lc)
    top = C.render(H, None, None)                               # misma luz que los conceptos, solo color chocolate
    t = cv2.resize(top, (1570, int(1570 * C.NY / C.NX)), interpolation=cv2.INTER_AREA)
    Image.fromarray(blanco(t)).save(f'{OUT}/{n}.1_{isla}_planta.jpg', quality=92)
    p = perspectiva(H, top)
    Image.fromarray(blanco(p)).save(f'{OUT}/{n}.2_{isla}_perspectiva.jpg', quality=92)
    px = 0.1
    fr = alzado(H.max(axis=0), C.NX, px)                        # alzado frontal: a lo largo de 157 mm
    la = alzado(H.max(axis=1), C.NY, px)                        # alzado lateral: a lo largo de 80,5 mm
    fr = cv2.resize(fr, (1570, int(fr.shape[0] * 1570 / fr.shape[1])), interpolation=cv2.INTER_AREA)
    la = cv2.resize(la, (805, int(la.shape[0] * 805 / la.shape[1])), interpolation=cv2.INTER_AREA)
    Image.fromarray(blanco(fr, 80)).save(f'{OUT}/{n}.3_{isla}_alzado_frontal.jpg', quality=92)
    Image.fromarray(blanco(la, 80)).save(f'{OUT}/{n}.4_{isla}_alzado_lateral.jpg', quality=92)
    print(n, isla, p.shape)
