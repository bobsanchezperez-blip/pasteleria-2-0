"""Naife (cuchillo canario) visto desde arriba, dibujado en un lienzo local RGBA y colocado en el fotograma."""
import numpy as np, cv2

SS = 2                      # supermuestreo
LB, LV, LH, LP = 430, 22, 330, 46       # hoja, virola, puño, pomo (px de fotograma)
WB = 100                    # ancho máximo de la hoja
L = LB + LV + LH + LP
HALF = 70                   # medio alto del lienzo


def _tri(x): return 1 - 2 * np.abs((x % 1) - 0.5)


# bandas del puño (v de 0 a 1 desde la virola hacia el pomo): (inicio, fin, tipo)
BANDAS = [(0.00, 0.03, 'laton'), (0.03, 0.12, 'negro'), (0.12, 0.14, 'laton'),
          (0.14, 0.30, 'zig'), (0.30, 0.32, 'laton'), (0.32, 0.40, 'rojo'),
          (0.40, 0.42, 'laton'), (0.42, 0.62, 'rombos'), (0.62, 0.64, 'laton'),
          (0.64, 0.72, 'negro'), (0.72, 0.74, 'laton'), (0.74, 0.90, 'puntos'),
          (0.90, 0.92, 'laton'), (0.92, 1.00, 'negro')]

BLANCO = np.array([205, 222, 232], np.float32)    # hueso (BGR)
NEGRO = np.array([22, 20, 20], np.float32)
ROJO = np.array([30, 35, 150], np.float32)
LATON = np.array([55, 150, 205], np.float32)


def _lienzo():
    w, h = L * SS, 2 * HALF * SS
    x = (np.arange(w, dtype=np.float32) + 0.5) / SS
    y = (np.arange(h, dtype=np.float32) + 0.5) / SS - HALF
    X, Y = np.meshgrid(x, y)
    col = np.zeros((h, w, 3), np.float32); a = np.zeros((h, w), np.float32)

    # ---------- hoja ----------
    u = np.clip(X / LB, 0, 1)
    lomo = -0.36 * WB * (1 - (1 - np.minimum(u / 0.16, 1)) ** 2)            # lomo recto, cae en la punta
    filo = 0.64 * WB * np.sqrt(np.minimum(u / 0.78, 1)) * (1 - 0.06 * np.clip((u - 0.9) / 0.1, 0, 1))
    hoja = (X <= LB) & (Y >= lomo) & (Y <= filo)
    t = np.clip((Y - lomo) / np.maximum(filo - lomo, 1e-3), 0, 1)           # 0 lomo, 1 filo
    cepillado = cv2.GaussianBlur(np.random.default_rng(4).standard_normal((h, 1)).astype(np.float32), (0, 0), 1.5)
    metal = 128 + 55 * np.cos(t * 2.6 - 0.9) + 8 * np.repeat(cepillado, w, 1)
    metal += 70 * np.exp(-((t - 0.78) / 0.05) ** 2)                         # línea del afilado
    metal += 45 * (t > 0.8) * (t - 0.8) / 0.2                               # bisel brillante
    metal -= 35 * u
    acero = np.dstack([metal * 1.03, metal * 1.0, metal * 0.96])
    col[hoja] = acero[hoja]; a[hoja] = 1

    # ---------- virola ----------
    x0 = LB
    vir = (X > x0) & (X <= x0 + LV) & (np.abs(Y) <= 31)
    th = np.arcsin(np.clip(Y / 31, -1, 1))
    sh = 0.45 + 0.75 * np.cos(th + 0.45) + 0.6 * np.exp(-((th + 0.5) / 0.18) ** 2)
    nick = np.array([170, 175, 180], np.float32)                            # alpaca
    col[vir] = (nick * sh[..., None])[vir]; a[vir] = 1

    # ---------- puño fusiforme ----------
    x1 = x0 + LV
    v = np.clip((X - x1) / LH, 0, 1)
    r = 29 + 13 * np.sin(np.pi * v ** 0.85) - 9 * v
    puno = (X > x1) & (X <= x1 + LH) & (np.abs(Y) <= r)
    th = np.arcsin(np.clip(Y / np.maximum(r, 1), -1, 1))                    # ángulo sobre el cilindro
    thn = th / (np.pi / 2)
    base = np.zeros_like(col)
    for v0, v1, tipo in BANDAS:
        m = (v >= v0) & (v < v1)
        if tipo == 'laton': c = LATON
        elif tipo == 'negro': c = NEGRO
        elif tipo == 'rojo': c = ROJO
        else:
            c = None
            vv = (v - v0) / (v1 - v0)
            if tipo == 'zig':
                pat = (np.abs(thn - 0.55 * (2 * _tri(vv * 4) - 1)) < 0.13) | (np.abs(np.abs(thn) - 0.92) < 0.05)
            elif tipo == 'rombos':
                p, q = (v1 - v0) * LH / 5, 3.0
                s = (X - x1) / p
                pat = ((np.floor(s + thn * q) + np.floor(s - thn * q)) % 2 == 0)
                pat &= (np.abs(vv - 0.5) < 0.46)
            else:  # puntos
                p = (v1 - v0) * LH / 4
                s = ((X - x1) / p) % 1 - 0.5
                tq = (thn * 3.5) % 1 - 0.5
                pat = (s ** 2 + tq ** 2) < 0.07
            cc = np.where(pat[..., None], NEGRO, BLANCO)
            base[m] = cc[m]
        if c is not None:
            base[m] = c
    sh = 0.42 + 0.72 * np.cos(th + 0.45)
    esp = np.exp(-((th + 0.55) / 0.16) ** 2)
    lat = np.isin(np.round(base[..., 0]), [LATON[0]])
    puno_col = base * sh[..., None] + (90 + 120 * lat)[..., None] * esp[..., None]
    col[puno] = puno_col[puno]; a[puno] = 1

    # ---------- pomo ----------
    x2 = x1 + LH
    w_ = np.clip((X - x2) / LP, 0, 1)
    rp = 20 - 11 * w_ ** 0.9
    pomo = (X > x2) & (X <= x2 + LP) & (np.abs(Y) <= rp)
    th = np.arcsin(np.clip(Y / np.maximum(rp, 1), -1, 1))
    sh = 0.45 + 0.75 * np.cos(th + 0.45) + 0.7 * np.exp(-((th + 0.5) / 0.18) ** 2)
    col[pomo] = (nick * sh[..., None])[pomo]; a[pomo] = 1
    tapa = ((X - (x2 + LP)) ** 2 + Y ** 2) < 9 ** 2
    col[tapa & (X > x2)] = (LATON * 1.3); a[tapa & (X > x2)] = 1

    # contornos suaves
    a = cv2.GaussianBlur(a, (0, 0), 0.6)
    return np.clip(col, 0, 255), a


COL, ALPHA = _lienzo()


def poner_naife_3d(img, tip, ang, pitch, lift=0.0, alpha=1.0, k_sombra=0.55):
    """Naife con la punta en `tip` y el mango levantado hacia la cámara.
    ang: dirección (en pantalla) de la punta hacia el pomo; pitch: inclinación sobre el suelo (rad);
    lift: altura de la punta sobre el suelo (px). Cámara cenital con algo de perspectiva."""
    FH, FW = img.shape[:2]
    d = np.array([np.cos(ang), np.sin(ang)], np.float32); n = np.array([-d[1], d[0]], np.float32)
    tip = np.asarray(tip, np.float32)
    Lc = L * np.cos(pitch)                          # longitud proyectada
    h0, h1 = lift, lift + L * np.sin(pitch)         # altura de la punta y del pomo
    esc = lambda h: 1 + 0.42 * h / 800.0            # más cerca de la cámara, más grande
    luz = np.array([0.6, 0.8], np.float32) * k_sombra
    W, H = COL.shape[1], COL.shape[0]
    src = np.float32([[0, 0], [W, 0], [W, H], [0, H]])

    def quad(p0, p1, w0, w1):
        return np.float32([p0 - n * HALF * w0, p1 - n * HALF * w1, p1 + n * HALF * w1, p0 + n * HALF * w0])

    # sombra: proyección sobre el suelo
    s0 = tip + luz * h0; s1 = tip + d * Lc + luz * h1
    Ms = cv2.getPerspectiveTransform(src, quad(s0, s1, 1.0, 1.0))
    sa = cv2.warpPerspective(ALPHA, Ms, (FW, FH), flags=cv2.INTER_LINEAR, borderValue=0)
    blur = 6 + 10 * min(1.0, h1 / 600)
    sa = cv2.GaussianBlur(sa, (0, 0), blur)
    img = img * (1 - 0.78 * alpha * sa)[..., None]

    # cuchillo: los puntos altos se separan del centro de la imagen (perspectiva)
    c = np.array([FW / 2, FH / 2], np.float32)
    p0 = c + (tip - c) * esc(h0); p1 = c + (tip + d * Lc - c) * esc(h1)
    M = cv2.getPerspectiveTransform(src, quad(p0, p1, esc(h0), esc(h1)))
    colw = cv2.warpPerspective(COL, M, (FW, FH), flags=cv2.INTER_LINEAR, borderValue=0)
    aw = cv2.warpPerspective(ALPHA, M, (FW, FH), flags=cv2.INTER_LINEAR, borderValue=0) * alpha
    return img * (1 - aw[..., None]) + colw * aw[..., None]


def poner_naife(img, tip, ang, alpha=1.0):
    """tip en px de fotograma; ang = dirección de la punta hacia el pomo."""
    FH, FW = img.shape[:2]
    c, s = np.cos(ang), np.sin(ang)
    # local (lx, ly)/SS -> fotograma: tip + lx*d + ly*n,  d=(c,s), n=(-s,c)
    M = np.float32([[c / SS, -s / SS, tip[0] + s * HALF],
                    [s / SS, c / SS, tip[1] - c * HALF]])
    colw = cv2.warpAffine(COL, M, (FW, FH), flags=cv2.INTER_LINEAR, borderValue=0)
    aw = cv2.warpAffine(ALPHA, M, (FW, FH), flags=cv2.INTER_LINEAR, borderValue=0) * alpha
    sombra = cv2.GaussianBlur(np.roll(np.roll(aw, 46, 0), 34, 1), (0, 0), 14)
    img = img * (1 - 0.55 * sombra)[..., None]
    return img * (1 - aw[..., None]) + colw * aw[..., None]


def poner_naife_pov(img, tip, ang, lc, w0, w1, alt, lift=0.0, alpha=1.0):
    """Vista de espectador: punta en `tip` (suelo), el naife sale hacia la cámara.
    ang: dirección en pantalla de la punta al pomo; lc: largo en pantalla; w0/w1: escala de ancho en punta/pomo;
    alt: altura del pomo sobre el suelo (para la sombra); lift: altura de la punta."""
    FH, FW = img.shape[:2]
    d = np.array([np.cos(ang), np.sin(ang)], np.float32); n = np.array([-d[1], d[0]], np.float32)
    tip = np.asarray(tip, np.float32)
    W, H = COL.shape[1], COL.shape[0]
    src = np.float32([[0, 0], [W, 0], [W, H], [0, H]])
    def quad(p0, p1, a0, a1):
        return np.float32([p0 - n * HALF * a0, p1 - n * HALF * a1, p1 + n * HALF * a1, p0 + n * HALF * a0])
    luz = np.array([0.55, 0.45], np.float32)
    # sombra sobre el suelo: de la punta (si toca) hacia el pomo, desplazada por la altura
    g0 = tip + np.array([0, lift * 0.35], np.float32)
    s0 = g0 + luz * lift; s1 = g0 + d * lc * 0.8 + luz * (alt + lift)
    Ms = cv2.getPerspectiveTransform(src, quad(s0, s1, w0, w0 * 1.1))
    sa = cv2.warpPerspective(ALPHA, Ms, (FW, FH), flags=cv2.INTER_LINEAR, borderValue=0)
    sa = cv2.GaussianBlur(sa, (0, 0), 7 + 8 * min(1, (alt + lift) / 500))
    img = img * (1 - 0.75 * alpha * sa)[..., None]
    p0 = tip - np.array([0, lift * 0.65], np.float32)
    M = cv2.getPerspectiveTransform(src, quad(p0, p0 + d * lc, w0, w1))
    colw = cv2.warpPerspective(COL, M, (FW, FH), flags=cv2.INTER_LINEAR, borderValue=0)
    aw = cv2.warpPerspective(ALPHA, M, (FW, FH), flags=cv2.INTER_LINEAR, borderValue=0) * alpha
    return img * (1 - aw[..., None]) + colw * aw[..., None]
