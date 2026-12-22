"""Imágenes de concepto de las tabletas con identidad canaria (sin modelo 3D).
Mismo formato que La Geria: 157 x 80,5 mm, 6 x 3 onzas, onza del logo abajo a la derecha (lisa, pendiente de logo).
Cada isla = un campo de alturas procedural + un mapa de color; se renderiza en planta con luz rasante."""
import numpy as np, cv2, os
from PIL import Image, ImageDraw, ImageFont

R = 0.1; W, D = 157.0, 80.5
NX, NY = int(W / R) + 1, int(D / R) + 1
X, Y = np.meshgrid(np.arange(NX) * R, np.arange(NY) * R)   # fila 0 = fondo de la tableta (arriba en la imagen)
CELL, RIM, NCX, NCY = 25.5, 2.0, 6, 3
rng = np.random.default_rng(7)
OUT = os.path.dirname(os.path.abspath(__file__))

def noise(sigma_mm, seed=0):
    g = np.random.default_rng(seed).standard_normal((NY, NX)).astype(np.float32)
    g = cv2.GaussianBlur(g, (0, 0), sigma_mm / R)
    return (g - g.mean()) / (g.std() + 1e-9)

def warp(sigma, amp, seed):
    return X + amp * noise(sigma, seed), Y + amp * noise(sigma, seed + 1)

def dots(density, r_mm, seed, mask=None):
    """Puntos (pinos, retamas, sabinas): devuelve altura extra y máscara."""
    m = np.zeros((NY, NX), np.float32)
    g = np.random.default_rng(seed)
    n = int(W * D * density)
    for x, y in zip(g.uniform(0, W, n), g.uniform(0, D, n)):
        ix, iy = int(x / R), int(y / R)
        if mask is not None and not mask[min(iy, NY - 1), min(ix, NX - 1)]: continue
        cv2.circle(m, (ix, iy), max(1, int(r_mm * g.uniform(0.7, 1.3) / R)), 1.0, -1, cv2.LINE_AA)
    return cv2.GaussianBlur(m, (0, 0), 0.6), m > 0.3

# ---------------- islas ----------------
def graciosa():
    wx, wy = warp(9, 5, 11)
    t = (wy * 0.55 + wx * 0.12 + 3 * noise(20, 12))
    layer = t / 2.2
    frac = layer - np.floor(layer)
    H = 1.6 * np.floor(layer) % 3 * 0.35 + 0.9 * np.clip(frac * 3, 0, 1) ** 0.5   # estratos de toba escalonados
    H = cv2.GaussianBlur(H.astype(np.float32), (0, 0), 1.2) + 0.04 * noise(0.6, 13) + 0.05 * noise(2.5, 15)
    sand = H < np.percentile(H, 22)
    H = np.where(sand, np.percentile(H, 22) + 0.05 * noise(0.8, 14), H)
    col = np.zeros((NY, NX, 3), np.float32)
    band = (np.floor(layer) % 3)[..., None]
    col[:] = np.where(band == 0, [212, 168, 86], np.where(band == 1, [190, 140, 66], [226, 190, 118]))
    col[sand] = [232, 214, 170]
    return H, col

def fuerteventura():
    wx, wy = warp(14, 7, 21)
    u = (wx * 0.94 + wy * 0.34) / 19.0
    f = u - np.floor(u)
    dune = np.where(f < 0.72, f / 0.72, (1 - f) / 0.28)             # barlovento suave, sotavento empinado
    H = 2.6 * dune ** 1.3 + 0.6 * noise(25, 22)
    rip = np.sin((wx * 0.34 - wy * 0.94) / 0.9 + 2 * noise(4, 23)) * 0.09   # ondas del viento
    H = H + rip * np.clip(dune, 0.15, 1)
    cone = np.hypot(X - 14, Y - 16)                                  # Montaña Roja en la esquina
    Hc = np.clip(3.4 - cone * 0.28, 0, None)
    H = np.maximum(H, Hc)
    col = np.zeros((NY, NX, 3), np.float32); col[:] = [222, 186, 128]
    col = col * (0.95 + 0.05 * noise(2, 24))[..., None]
    onc = (Hc > 0.15) & (Hc >= H - 0.01)
    col[onc] = [168, 82, 56]
    col[onc & (cone < 3)] = [120, 60, 44]
    return H, col

def gran_canaria():
    cx, cy = 62, 42
    wx, wy = warp(8, 4, 31)
    r = np.hypot(wx - cx, (wy - cy) * 1.3); th = np.arctan2(wy - cy, wx - cx)
    H = 3.0 - r * 0.045
    val = np.abs(np.sin(th * 7 + 0.4 * noise(10, 32)))               # barrancos radiales
    H = H - 1.4 * (1 - val) ** 3 * np.clip(r / 25, 0, 1)
    nub = (np.hypot(X - cx + 4, (Y - cy) * 0.8) < 4.5)                 # Roque Nublo
    ben = (np.hypot(X - cx - 22, (Y - cy - 6) * 0.9) < 3.8)            # Roque Bentayga
    H = np.where(nub, 5.2 + 0.25 * noise(0.6, 33), np.where(ben, 4.4 + 0.25 * noise(0.6, 36), H))
    H = cv2.GaussianBlur(H.astype(np.float32), (0, 0), 0.8) + 0.08 * noise(0.4, 34)
    pine_m = ((1 - val) < 0.6) & (r > 14) & (r < 70)
    ph, pm = dots(0.12, 0.7, 35, pine_m)
    H = H + 0.5 * ph
    col = np.zeros((NY, NX, 3), np.float32); col[:] = [184, 140, 92]
    col[(1 - val) > 0.65] = [146, 108, 72]
    col[pm] = [74, 104, 52]
    col[r < 10] = [200, 162, 110]
    col[nub | ben] = [160, 122, 84]
    return H, col

def tenerife():
    teide = np.hypot(X - 128, (Y - 12) * 1.2)
    Ht = np.clip(4.6 - teide * 0.16, 0, None)
    H = 0.6 + 0.04 * noise(1.5, 41)                                  # Llano de Ucanca
    wx, wy = warp(6, 3, 42)
    lava = np.zeros((NY, NX), np.float32)
    for k, (x0, y0, ang) in enumerate([(120, 20, 2.5), (110, 15, 2.9), (132, 28, 2.1)]):
        u = (wx - x0) * np.cos(ang) + (wy - y0) * np.sin(ang)
        v = -(wx - x0) * np.sin(ang) + (wy - y0) * np.cos(ang)
        width = 7 + 3 * np.sin(u / 9 + k) + 2 * noise(6, 43 + k)
        lava = np.maximum(lava, ((u > 0) & (u < 95) & (np.abs(v) < width)).astype(np.float32))
    lava = cv2.GaussianBlur(lava, (0, 0), 0.8)
    H = H + lava * (0.9 + 0.35 * np.abs(noise(0.5, 47)))
    H = np.maximum(H, Ht)
    roque = (np.hypot(X - 40, Y - 30) < 2.6)                          # Roque Cinchado
    H = np.where(roque, 3.8, H)
    rh, rm = dots(0.05, 0.6, 48, (lava < 0.3) & (Ht < 0.1))           # retamas
    H = H + 0.35 * rh
    col = np.zeros((NY, NX, 3), np.float32); col[:] = [205, 178, 140]
    col[lava > 0.5] = [52, 48, 46]
    col[Ht > 0.05] = [120, 98, 84]
    snow = (Ht > 2.6 + 0.6 * np.abs(np.sin(np.arctan2(Y - 12, X - 128) * 9))) & (Ht < 4.3)
    col[snow] = [244, 244, 242]
    col[Ht > 4.3] = [150, 124, 104]
    col[rm] = [118, 132, 64]
    col[roque] = [138, 104, 84]
    return H, col

def la_gomera():
    wx, wy = warp(18, 8, 51)
    hill = 2.0 * noise(22, 52) + 0.8 * noise(9, 53) + (D - Y) * 0.02
    hill = (hill - hill.min()) / (hill.max() - hill.min()) * 9
    step = 0.32
    q = np.floor(hill / step)
    frac = hill / step - q
    H = q * 0.28 + 0.28 * np.clip((frac - 0.82) / 0.18, 0, 1)        # terrazas planas + muro corto
    H = cv2.GaussianBlur(H.astype(np.float32), (0, 0), 0.5)
    wall = frac > 0.80
    H = H + wall * 0.12 * (0.5 + 0.5 * noise(0.25, 54))               # piedra seca
    laur = hill > 7.6
    lh, lm = dots(0.6, 0.9, 55, laur)
    H = H + 0.6 * lh
    col = np.zeros((NY, NX, 3), np.float32)
    crop = (q % 3)[..., None]
    col[:] = np.where(crop == 0, [128, 150, 70], np.where(crop == 1, [158, 162, 86], [150, 118, 80]))
    col[wall] = [150, 144, 132]
    col[lm | laur] = [52, 86, 50]
    return H, col

def la_palma():
    cx, cy = 70, 44
    wx, wy = warp(7, 3, 61)
    r = np.hypot(wx - cx, (wy - cy) * 1.35); th = np.arctan2(wy - cy, wx - cx)
    H = np.clip(r * 0.06, 0, 3.4)                                       # circo: borde alto, fondo bajo
    ridge = np.abs(np.sin(th * 9 + 0.5 * noise(12, 62)))
    H = H - 0.8 * (1 - ridge) ** 2 * np.clip(r / 20, 0, 1)
    outlet = (np.abs((Y - cy) - (X - cx) * 0.5 - 4 * np.sin((X - cx) / 8)) < 2.4 + (X - cx) * 0.02) & (X > cx - 4)   # Barranco de las Angustias
    H = np.where(outlet, np.minimum(H, 0.3 + (X - cx) * 0.003), H)
    idafe = np.hypot(X - cx + 6, Y - cy + 3) < 2.2                    # Roque Idafe
    H = np.where(idafe, 3.6, H)
    H = cv2.GaussianBlur(H.astype(np.float32), (0, 0), 0.7)
    ph, pm = dots(0.25, 0.6, 63, (r > 8) & ~outlet)
    H = H + 0.45 * ph
    col = np.zeros((NY, NX, 3), np.float32); col[:] = [168, 120, 84]
    col[ridge > 0.7] = [140, 96, 70]
    col[pm] = [64, 100, 54]
    col[outlet] = [150, 132, 110]
    col[(r < 14) & ~outlet & ~pm] = [190, 140, 96]
    col[idafe] = [124, 88, 64]
    return H, col

def el_hierro():
    wx, wy = warp(10, 6, 71)
    lobe = noise(16, 72)
    H = 1.0 + 0.6 * lobe
    for k in range(5):                                                 # lóbulos de lava cordada
        x0 = 15 + k * 32 + 6 * np.sin(k)
        d = np.hypot(wx - x0, (wy - 95) * 0.9)
        ropes = np.sin(d / 0.8 + 0.6 * noise(3, 73 + k)) * 0.5
        m = (d < 55 + 10 * noise(12, 80 + k)) & (d > 6)
        H = H + np.where(m, ropes * np.clip((55 - d) / 10, 0, 1), 0)
    H = H + 0.06 * noise(0.3, 90)
    col = np.zeros((NY, NX, 3), np.float32); col[:] = [96, 92, 90]
    col = col * (0.9 + 0.15 * np.clip(noise(5, 91), -1, 1))[..., None]
    sab_h, sab_m = dots(0.004, 1.6, 92, lobe < -0.3)
    H = H + 0.8 * sab_h
    col[sab_m] = [82, 104, 58]
    return H, col

ISLAS = [('la_graciosa', 'La Graciosa', 'Toba de Montaña Amarilla y calles de arena', graciosa),
         ('fuerteventura', 'Fuerteventura', 'Dunas de Corralejo y Montaña Roja', fuerteventura),
         ('gran_canaria', 'Gran Canaria', 'Barrancos de la cumbre y Roque Nublo', gran_canaria),
         ('tenerife', 'Tenerife', 'Las Cañadas, coladas, Teide y Roque Cinchado', tenerife),
         ('la_gomera', 'La Gomera', 'Bancales y laurisilva', la_gomera),
         ('la_palma', 'La Palma', 'Caldera de Taburiente y Roque Idafe', la_palma),
         ('el_hierro', 'El Hierro', 'Lava cordada', el_hierro)]

# ---------------- tableta común ----------------
def tableta(H, col, logo_col=None):
    H = H.astype(np.float32); H = H - np.percentile(H, 2)
    H = np.clip(H, 0, None) / max(np.percentile(H, 99.5), 1e-3) * 3.0
    lc = NCX - 1 if logo_col is None else logo_col
    logo = (X > RIM + lc * CELL) & (X < RIM + (lc + 1) * CELL) & (Y > RIM + (NCY - 1) * CELL) & (X < W - RIM) & (Y < D - RIM) & (X > RIM)
    H = np.where(logo, 1.2, H)
    col = np.where(logo[..., None], np.array([74, 72, 70], np.float32) * 1.0 + 0 * col, col)
    gx = np.min([np.abs(X - (RIM + k * CELL)) for k in range(1, NCX)], axis=0)
    gy = np.min([np.abs(Y - (RIM + k * CELL)) for k in range(1, NCY)], axis=0)
    g = np.clip(1 - np.minimum(gx, gy) / 0.6, 0, 1)
    inside = (X > RIM) & (X < W - RIM) & (Y > RIM) & (Y < D - RIM)
    H = np.where(inside, H - 1.4 * g, 0.8).astype(np.float32)
    col = np.where(inside[..., None], col * (1 - 0.55 * g[..., None]), np.array([86, 84, 82], np.float32)).astype(np.float32)
    return H, col, logo

MONO = os.environ.get('MONO', '1') == '1'          # por defecto: solo chocolate, el diseño se lee por el relieve
CHOC = np.array([92, 56, 38], np.float32)

def render(H, col, logo):
    if MONO:
        col = np.broadcast_to(CHOC, H.shape + (3,)).astype(np.float32)
    gx = cv2.Sobel(H, cv2.CV_32F, 1, 0, ksize=3) / (8 * R); gy = cv2.Sobel(H, cv2.CV_32F, 0, 1, ksize=3) / (8 * R)
    n = np.dstack([-gx, -gy, np.ones_like(H)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    L = np.array([-0.55, -0.55, 0.63]); L /= np.linalg.norm(L)
    lam = np.clip((n * L).sum(2), 0, 1)
    ao = np.clip(1 + 0.9 * (H - cv2.GaussianBlur(H, (0, 0), 2.0 / R)), 0.55, 1.15)
    hv = np.array([0, 0, 1.0]) + L; hv /= np.linalg.norm(hv)
    spec = np.clip((n * hv).sum(2), 0, 1) ** 30 * (0.28 if MONO else 0.18)
    img = col * ((0.25 + 1.25 * lam) if MONO else (0.35 + 0.8 * lam))[..., None] * ao[..., None] + 255 * spec[..., None]
    img = np.clip(img, 0, 255).astype(np.uint8)
    return img

if __name__ == '__main__':
    font = lambda s: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', s)
    fontb = lambda s: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', s)
    tiles = []
    geria = os.path.join(OUT, 'r_sin.png')
    for slug, name, desc, fn in ISLAS:
        H, col = fn()
        H, col, logo = tableta(H, col)
        img = render(H, col, logo)
        im = Image.fromarray(img).resize((1100, int(1100 * NY / NX)), Image.LANCZOS)
        dr = ImageDraw.Draw(im)
        lx, ly = int((RIM + (NCX - 1) * CELL + CELL / 2) / W * 1100), int((RIM + (NCY - 1) * CELL + CELL / 2) / D * im.height)
        dr.text((lx, ly), 'LOGO', fill=(150, 148, 144), font=fontb(20), anchor='mm')
        im.save(os.path.join(OUT, f'concepto_{slug}' + ('_chocolate' if MONO else '') + '.png'))
        tiles.append((name, desc, im))
    # hoja de conjunto
    tw = 640; th = int(tw * NY / NX)
    sheet = Image.new('RGB', (2 * tw + 3 * 40, 4 * (th + 80) + 110), (238, 234, 227))
    d = ImageDraw.Draw(sheet)
    d.text((40, 30), 'Tabletas con identidad canaria · conceptos en chocolate' if MONO else 'Tabletas con identidad canaria · conceptos para validar', fill=(34, 33, 31), font=fontb(30))
    allt = [('Lanzarote', 'La Geria (hecha)', Image.open(geria).convert('RGB'))] if os.path.exists(geria) else []
    gnpz = os.path.join(OUT, 'mascaras_la_geria.npz')
    if MONO and os.path.exists(gnpz):
        Zg = np.load(gnpz)['Z'].astype(np.float32)
        Zg = cv2.resize(Zg, (NX, NY), interpolation=cv2.INTER_AREA) - 3.9
        gi = Image.fromarray(render(Zg, None, None)).resize((1100, int(1100 * NY / NX)), Image.LANCZOS)
        gi.save(os.path.join(OUT, 'concepto_lanzarote_chocolate.png'))
        allt = [('Lanzarote', 'La Geria (hecha)', gi)]
    allt += tiles
    for i, (name, desc, im) in enumerate(allt):
        cxp, cyp = 40 + (i % 2) * (tw + 40), 100 + (i // 2) * (th + 80)
        sheet.paste(im.resize((tw, th), Image.LANCZOS), (cxp, cyp))
        d.text((cxp, cyp + th + 10), name, fill=(34, 33, 31), font=fontb(22))
        d.text((cxp, cyp + th + 40), desc, fill=(85, 82, 76), font=font(17))
    sheet.save(os.path.join(OUT, 'conceptos_islas_chocolate.png' if MONO else 'conceptos_islas.png'))
    print('ok')
