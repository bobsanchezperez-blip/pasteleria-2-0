"""Anuncio La Geria (24 s, 1080x1920, 30 fps). Uso: python render.py [frames...]  (sin argumentos: vídeo completo)"""
import sys, subprocess, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from base import *

FPS, N = 30, 720
def ss(t): t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)
def lerp(a, b, t): return a + (b - a) * t
def seg(f, a, b): return np.clip((f - a) / (b - a), 0, 1)

big, (TCX, TCY), _ = textura_paisaje()
P2 = Pieza(2); P1 = None
RW, RH = W_MM * PXMM, D_MM * PXMM
SCX, SCY = FW / 2, FH / 2
R0 = (int(SCX - RW / 2), int(SCY - RH / 2), int(SCX + RW / 2), int(SCY + RH / 2))
yy, xx = np.mgrid[0:FH, 0:FW].astype(np.float32)
VIG = (1 - 0.55 * np.clip(((xx - SCX) / FW) ** 2 * 2.2 + ((yy - SCY) / FH) ** 2 * 2.0, 0, 1))[..., None]

def camara(z, th, k, ox, oy):
    """vista de la textura del paisaje: z = px de textura por px de pantalla, th giro, k inclinación (0 = cenital)."""
    cs = []
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        x, y = sx * SCX * z, sy * SCY * z
        if sy < 0: x *= 1 + 1.1 * k; y *= 1 + 1.3 * k
        else: x *= 1 - 0.2 * k; y *= 1 - 0.1 * k
        c, s = np.cos(th), np.sin(th)
        cs.append((TCX + ox + x * c - y * s, TCY + oy + x * s + y * c))
    M = cv2.getPerspectiveTransform(np.float32([[0, 0], [FW, 0], [FW, FH], [0, FH]]), np.float32(cs))
    img = cv2.warpPerspective(big, M, (FW, FH), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT)
    img = img.astype(np.float32)
    if k > 0.01:                                             # bruma dorada al fondo en el plano inclinado
        haze = np.clip(1 - yy / (FH * 0.55), 0, 1)[..., None] ** 1.5 * k
        far = cv2.GaussianBlur(img, (0, 0), 3)
        img = img * (1 - 0.6 * haze) + far * 0.6 * haze
        img = img * (1 - 0.55 * haze) + np.array([120, 185, 245], np.float32) * 0.55 * haze
    return img

CEN = camara(1.0, 0.0, 0.0, 0, 0)

def grade(img, warm=1.0):
    img = img * VIG
    img = img * np.array([0.96, 1.0, 1.04 + 0.04 * warm], np.float32)
    return img

# ---------- cuchillo ----------
def cuchillo(img, tip, ang, alpha=1.0):
    L, w0 = 1250, 150
    d = np.array([np.cos(ang), np.sin(ang)]); n = np.array([-d[1], d[0]])
    tip = np.array(tip, np.float32)
    poly = np.float32([tip, tip + d * L + n * w0 * 0.5, tip + d * L - n * w0 * 0.5 + n * 6, tip - n * 4])
    sh = poly + np.float32([34, 46])
    m = np.zeros((FH, FW), np.float32)
    cv2.fillPoly(m, [sh.astype(np.int32)], 1, cv2.LINE_AA); m = cv2.GaussianBlur(m, (0, 0), 14)
    img *= (1 - 0.55 * alpha * m)[..., None]
    mb = np.zeros((FH, FW), np.uint8); cv2.fillPoly(mb, [(poly * 4).astype(np.int32)], 255, cv2.LINE_AA, shift=2)
    mb = mb.astype(np.float32) / 255
    # degradado metálico a lo ancho de la hoja + reflejo
    px, py = xx - tip[0], yy - tip[1]
    across = (px * n[0] + py * n[1]) / (w0 * 0.5)
    along = (px * d[0] + py * d[1]) / L
    metal = 170 + 70 * np.cos(across * 2.2 + 0.6) + 40 * np.exp(-((across - 0.25) / 0.08) ** 2) - 30 * along
    col = np.dstack([metal * 1.02, metal * 1.0, metal * 0.97])
    a = (mb * alpha)[..., None]
    return img * (1 - a) + np.clip(col, 0, 255) * a

def linea_corte(img, p0, p1):
    p0 = tuple(int(v) for v in p0); p1 = tuple(int(v) for v in p1)
    cv2.line(img, p0, p1, (6, 5, 5), 4, cv2.LINE_AA)
    cv2.line(img, (p0[0] + 1, p0[1] + 2), (p1[0] + 1, p1[1] + 2), (70, 78, 86), 1, cv2.LINE_AA)

CORNERS = [(R0[0], R0[1]), (R0[2], R0[1]), (R0[2], R0[3]), (R0[0], R0[3]), (R0[0], R0[1])]

def con_cortes(img, f):
    """dibuja los cortes hechos hasta el frame f (S2: 120-239)."""
    prog = (f - 125) / 28.0
    tip = None
    for i in range(4):
        t = np.clip(prog - i, 0, 1)
        if t <= 0: break
        a, b = np.array(CORNERS[i], np.float32), np.array(CORNERS[i + 1], np.float32)
        e = a + (b - a) * ss(t)
        linea_corte(img, a, e)
        if t < 1: tip = e
    return img, tip

# ---------- hueco ----------
def hueco(img, depth=1.0):
    x0, y0, x1, y1 = R0
    img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - depth) + np.array([9, 8, 8], np.float32) * depth
    g = np.linspace(1, 0, 40)[:, None, None]
    img[y0:y0 + 40, x0:x1] = img[y0:y0 + 40, x0:x1] * (1 - 0.5 * g * depth) + np.array([40, 44, 50], np.float32) * 0.5 * g * depth
    return img

# ---------- partículas de picón ----------
RNG = np.random.default_rng(7)
PART = np.c_[RNG.uniform(-W_MM / 2, W_MM / 2, 260), RNG.uniform(0, 1, 260), RNG.uniform(1.5, 3.8, 260), RNG.uniform(0, 0.4, 260)]

def particulas(img, f, base_y, cx, esc, fade=1.0):
    t = (f - 250) / FPS
    for x, ph, sz, delay in PART:
        tt = t - delay - ph * 1.5
        if tt < 0: continue
        y = base_y + 40 + 900 * tt * tt * 0.5 + 60 * tt
        if y > FH: continue
        a = np.clip(1 - tt / 2.2, 0, 1) * fade
        cv2.circle(img, (int(cx + x * esc), int(y)), int(sz), (22 * a + img[min(FH - 1, int(y)), min(FW - 1, max(0, int(cx + x * esc)))][0] * (1 - a),) * 3, -1, cv2.LINE_AA)
    return img

# ---------- estudio y piedra volcánica ----------
STUDIO = np.zeros((FH, FW, 3), np.float32)
glow = np.exp(-(((xx - 80) / 700) ** 2 + ((yy - 820) / 900) ** 2))[..., None]
STUDIO += glow * np.array([30, 70, 120], np.float32) + 6

def piedra_volcanica():
    rng = np.random.default_rng(11)
    h = sum(cv2.resize(rng.standard_normal((FH // s + 2, FW // s + 2)).astype(np.float32), (FW * 2, FH * 2), interpolation=cv2.INTER_CUBIC) * a
            for s, a in ((96, 6), (32, 3), (8, 1.2), (2, 0.5)))
    pores = (cv2.resize(rng.random((FH // 3, FW // 3)).astype(np.float32), (FW * 2, FH * 2), interpolation=cv2.INTER_NEAREST) > 0.965).astype(np.float32)
    h -= cv2.GaussianBlur(pores, (0, 0), 3) * 6
    gy, gx = np.gradient(h); n = np.dstack([-gx, -gy, np.full_like(h, 1.5)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    l = np.array([-0.6, -0.4, 0.7]); l /= np.linalg.norm(l)
    sh = np.clip(n @ l, 0, 1)
    tex = (np.array([22, 22, 24], np.float32) * (0.4 + 1.1 * sh[..., None]))
    # plano inclinado hacia el fondo
    src = np.float32([[0, 0], [FW * 2, 0], [FW * 2, FH * 2], [0, FH * 2]])
    dst = np.float32([[FW * 0.25, FH * 0.38], [FW * 0.75, FH * 0.38], [FW * 1.6, FH * 1.05], [-FW * 0.6, FH * 1.05]])
    M = cv2.getPerspectiveTransform(src, dst)
    pl = cv2.warpPerspective(tex, M, (FW, FH), borderValue=(0, 0, 0))
    mask = cv2.warpPerspective(np.ones((FH * 2, FW * 2), np.float32), M, (FW, FH))
    light = np.exp(-(((xx - 540) / 650) ** 2 + ((yy - 1250) / 520) ** 2))[..., None] * np.array([1.0, 1.35, 1.9], np.float32)
    out = STUDIO * 0.6 * (1 - mask[..., None]) + pl * (0.5 + 1.6 * light) * mask[..., None]
    return out

PIEDRA = piedra_volcanica()

# ---------- texto ----------
FONT = '/usr/share/fonts/truetype/google-fonts/ofl/cardo/Cardo-Regular.ttf'
FONTI = '/usr/share/fonts/truetype/google-fonts/ofl/cardo/Cardo-Italic.ttf'
def capa_texto(txt, font, size, y, track=0):
    im = Image.new('L', (FW, 220), 0); d = ImageDraw.Draw(im); fn = ImageFont.truetype(font, size)
    widths = [d.textlength(c, font=fn) for c in txt]; tw = sum(widths) + track * (len(txt) - 1)
    x = (FW - tw) / 2
    for c, w in zip(txt, widths):
        d.text((x, 40), c, font=fn, fill=255); x += w + track
    a = np.zeros((FH, FW), np.float32); a[y:y + 220] = np.asarray(im, np.float32) / 255
    return a
T1 = capa_texto('UN PEDACITO DE LANZAROTE.', FONT, 52, 300, track=5)
T2 = capa_texto('Literalmente.', FONTI, 72, 400)
GOLD = np.dstack([60 + 40 * (yy / FH), 165 + 30 * np.sin(yy / 23.0) * 0 + 20 * (1 - yy / FH), 222 + 0 * yy]).astype(np.float32)

def poner_texto(img, a, alpha):
    a = a * alpha
    sh = cv2.GaussianBlur(a, (0, 0), 6)[..., None]
    img = img * (1 - 0.5 * sh)
    return img * (1 - a[..., None]) + GOLD * a[..., None]

def componer(bg, pieza_img, pieza_a, sombra_off=(0, 0), sombra_k=0.0):
    if sombra_k > 0:
        s = np.roll(np.roll(pieza_a, int(sombra_off[1]), 0), int(sombra_off[0]), 1)
        s = cv2.GaussianBlur(s, (0, 0), 25)
        bg = bg * (1 - sombra_k * s)[..., None]
    return bg * (1 - pieza_a[..., None]) + pieza_img * pieza_a[..., None]

LUZ_P = (0.8, -0.35, 0.45)

def frame(f):
    global P1
    if f < 120:                                                    # S1 vuelo de dron
        t = ss(f / 119)
        img = camara(lerp(1.55, 1.0, t), lerp(np.radians(32), 0, t), lerp(0.9, 0, ss(f / 105)), lerp(-180, 0, t), lerp(420, 0, t))
        return grade(img, 1.0)
    if f < 240:                                                    # S2 el corte
        img = CEN.copy()
        img, tip = con_cortes(img, f)
        k = (f - 120)
        alpha = ss(seg(f, 120, 132)) * (1 - ss(seg(f, 232, 239)))
        if tip is None:
            tip = CORNERS[0] if f < 130 else CORNERS[4]
            tip = (tip[0] + (1 - ss(seg(f, 120, 130))) * 600, tip[1] - (1 - ss(seg(f, 120, 130))) * 300) if f < 130 else (tip[0] - 400 * ss(seg(f, 232, 239)), tip[1] - 200 * ss(seg(f, 232, 239)))
        img = cuchillo(img, tip, np.radians(-35), alpha)
        return grade(img)
    if f < 360:                                                    # S3 un pedazo de Lanzarote
        t = ss(seg(f, 240, 340))
        bg = hueco(CEN.copy(), 1.0)
        for i in range(4): linea_corte(bg, CORNERS[i], CORNERS[i + 1])
        bg = cv2.GaussianBlur(bg, (0, 0), 0.1 + 3 * t) * (1 - 0.25 * t)
        pitch, esc, cy, yaw = lerp(0, 0.62, t), lerp(PXMM, 5.6, t), lerp(SCY, 800, t), lerp(0, -0.12, t)
        pimg, pa = P2.render(yaw, pitch, esc, SCX, cy, 0.0, LUZ_P)
        bg = particulas(bg, f, cy + D_MM / 2 * esc * np.cos(pitch), SCX, esc)
        img = componer(bg, pimg, pa, (20, 60 + 120 * t), 0.6 * t)
        return grade(img)
    if f < 480:                                                    # S4 la transformación
        t = seg(f, 362, 470)
        front = lerp(-W_MM / 2 - 25, W_MM / 2 + 25, ss(t))
        xs = np.concatenate([P2.x])
        m = np.clip((front - P2.x) / 22 + 0.5, 0, 1).astype(np.float32)
        m = m * m * (3 - 2 * m)
        bob = np.sin(f / 14) * 6
        bg = hueco(CEN.copy(), 1.0)
        for i in range(4): linea_corte(bg, CORNERS[i], CORNERS[i + 1])
        bg = cv2.GaussianBlur(bg, (0, 0), 3.1) * 0.75
        yaw, pitch = lerp(-0.12, -0.22, ss(seg(f, 360, 480))), lerp(0.62, 0.7, ss(seg(f, 360, 480)))
        pimg, pa = P2.render(yaw, pitch, 5.6, SCX, 800 + bob, m, LUZ_P)
        bg = particulas(bg, f, 800 + D_MM / 2 * 5.6 * np.cos(pitch), SCX, 5.6, fade=1 - seg(f, 360, 400))
        img = componer(bg, pimg, pa, (20, 180), 0.6)
        return grade(img)
    if f < 600:                                                    # S5 la obra de arte
        tb = ss(seg(f, 480, 525))
        land = hueco(CEN.copy(), 1.0); land = cv2.GaussianBlur(land, (0, 0), 6) * 0.75
        bg = land * (1 - tb) + STUDIO * tb
        t = ss(seg(f, 480, 600))
        yaw, pitch = lerp(-0.22, 0.5, t), lerp(0.7, 0.82, t)
        zm = ss(seg(f, 555, 600))
        esc = lerp(5.6, 13.0, zm)
        cx = lerp(SCX, SCX + 260, zm); cy = lerp(800, 900, zm)
        luz = (lerp(0.8, -0.85, tb), lerp(-0.35, -0.25, tb), lerp(0.45, 0.5, tb))
        if zm > 0.3:
            if P1 is None: P1 = Pieza(1)
            pimg, pa = P1.render(yaw, pitch, esc, cx, cy, 1.0, luz)
        else:
            pimg, pa = P2.render(yaw, pitch, esc, cx, cy, 1.0, luz)
        img = componer(bg, pimg, pa, (30, 160), 0.45 * (1 - tb))
        return img * (0.9 + 0.1 * VIG)
    # S6 la identidad
    t = ss(seg(f, 600, 650))
    yaw, pitch = lerp(0.5, 0.22, t), lerp(0.82, 0.98, t)
    esc = lerp(13.0, 4.8, ss(seg(f, 600, 628)))
    cx = lerp(SCX + 260, SCX, ss(seg(f, 600, 628))); cy = lerp(900, 1210, t)
    bg = STUDIO * (1 - t) + PIEDRA * t
    if esc > 9:
        if P1 is None: P1 = Pieza(1)
        pimg, pa = P1.render(yaw, pitch, esc, cx, cy, 1.0, (-0.85, -0.25, 0.5))
    else:
        pimg, pa = P2.render(yaw, pitch, esc, cx, cy, 1.0, (-0.7, -0.45, 0.55))
    img = componer(bg, pimg, pa, (40, 70 * (1 - t) + 18), 0.75 * t)
    img = poner_texto(img, T1, ss(seg(f, 645, 675)))
    img = poner_texto(img, T2, ss(seg(f, 672, 700)))
    return img * (0.92 + 0.08 * VIG)

def out8(img): return np.clip(img, 0, 255).astype(np.uint8)

if __name__ == '__main__':
    if len(sys.argv) > 1:
        for a in sys.argv[1:]:
            f = int(a); cv2.imwrite(f'prev_{f:03d}.jpg', out8(frame(f)), [cv2.IMWRITE_JPEG_QUALITY, 88]); print(f)
    else:
        p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{FW}x{FH}', '-r', str(FPS), '-i', '-',
                              '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', 'video_mudo.mp4'], stdin=subprocess.PIPE)
        for f in range(N):
            p.stdin.write(cv2.cvtColor(out8(frame(f)), cv2.COLOR_BGR2RGB).tobytes())
            if f % 30 == 0: print(f, flush=True)
        p.stdin.close(); p.wait()
