"""Vistas para la solicitud de diseño industrial (OEPM) de la tableta La Geria, versión final sin logo.
Parte del mapa de alturas del máster (z_ninguno.npz) y lo invierte en X, porque la cara del chocolate
es la imagen especular del máster. Fondo blanco, sin textos ni cotas."""
import sys, numpy as np, cv2

src = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/geria/z_ninguno.npz'
out = sys.argv[2] if len(sys.argv) > 2 else '.'
d = np.load(src)
Z = d['Z'].astype(np.float32)[:, ::-1].copy()          # cara vista del chocolate
RES = float(d['RES'])
Z -= Z.min()
CUERPO = 4.0                                            # grosor bajo el fondo de las ranuras (mm), solo para dibujar el canto
CH = np.array([38, 62, 98], np.float32)                 # BGR chocolate

def sombreado(H, luz=(-1, -1, 1.6)):
    gy, gx = np.gradient(H, RES)
    n = np.dstack([-gx, -gy, np.ones_like(H)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    l = np.array(luz, np.float32); l /= np.linalg.norm(l)
    s = np.clip((n * l).sum(2), 0, 1)
    return 0.35 + 0.85 * s

def color(H):
    s = sombreado(H)[..., None]
    alto = (H / H.max())[..., None]
    return np.clip(CH * s * (0.85 + 0.35 * alto), 0, 255)

def marco(img, pad=80):
    h, w = img.shape[:2]
    o = np.full((h + 2 * pad, w + 2 * pad, 3), 255, np.uint8); o[pad:pad + h, pad:pad + w] = img
    return o

def perspectiva(H, elev=48, esc=1):
    Hs = H[::esc, ::esc]; col = color(H)[::esc, ::esc]
    ny, nx = Hs.shape; px = RES * esc
    e = np.radians(elev); se, ce = np.sin(e), np.cos(e)
    v = (np.arange(ny)[:, None] * px * se - Hs * ce) / px
    vbot = v[-1] + CUERPO * ce / px
    off = -v.min() + 4; oh = int(vbot.max() + off + 6)
    img = np.full((oh, nx, 3), 255, np.float32)
    rows = np.arange(oh)[:, None]
    # canto frontal
    cara = (rows >= (v[-1] + off)[None, :]) & (rows <= (vbot + off)[None, :])
    img[cara] = CH * 0.55
    ybuf = v[-1] + off
    for r in range(ny - 1, -1, -1):
        vr = v[r] + off
        m = (rows >= vr[None, :]) & (rows < ybuf[None, :])
        if m.any():
            img[m] = np.broadcast_to(col[r][None], (oh, nx, 3))[m]
        ybuf = np.minimum(ybuf, vr)
    return np.clip(img, 0, 255).astype(np.uint8)

def alzado(perfil):
    """Vista de canto: cuerpo + silueta máxima del relieve."""
    px = RES
    hmax = perfil.max() + CUERPO
    oh = int(np.ceil(hmax / px)) + 2
    img = np.full((oh, len(perfil), 3), 255, np.uint8)
    yb = oh - 1
    for i, z in enumerate(perfil):
        yt = int(round(yb - (z + CUERPO) / px))
        img[yt:yb + 1, i] = (CH * 0.8).astype(np.uint8)
    yc = int(round(yb - CUERPO / px))
    img[yc:yb + 1] = np.where(img[yc:yb + 1] == 255, 255, (CH * 0.6).astype(np.uint8))
    return img

vistas = {
    '1_superior': color(Z).astype(np.uint8),
    '2_perspectiva': perspectiva(Z),
    '3_frontal': alzado(Z.max(axis=0)),
    '4_lateral': alzado(Z.max(axis=1)),
    '5_inferior': np.full(Z.shape + (3,), (CH * 0.75).astype(np.uint8), np.uint8),
}
for k, im in vistas.items():
    cv2.imwrite(f'{out}/la_geria_vista_{k}.jpg', marco(im), [cv2.IMWRITE_JPEG_QUALITY, 92])
    print(k, im.shape)
