"""Material común del anuncio: texturas del paisaje y del chocolate, y un renderizador 3D por puntos
del relieve de la tableta (mismo mapa de alturas para el paisaje y para el chocolate)."""
import numpy as np, cv2

d = np.load('/home/claude/anuncio/campos2.npz')
HL, VM, SM, ZT, RES, MCROP = d['H'], d['V'], d['S'], d['Z'], float(d['res']), int(d['m'])
FW, FH = 1080, 1920
PXMM = 5.2                                    # píxeles por mm en el plano cenital del paisaje
W_MM, D_MM = 157.0, 80.5


def _normales(h, k=1.0):
    gy, gx = np.gradient(h * k, RES)
    n = np.dstack([-gx, -gy, np.ones_like(h)])
    return (n / np.linalg.norm(n, axis=2, keepdims=True)).astype(np.float32)


def albedo_paisaje(H, V, S):
    rng = np.random.default_rng(3)
    n1 = cv2.GaussianBlur(rng.standard_normal(H.shape).astype(np.float32), (0, 0), 1.0)
    n2 = cv2.GaussianBlur(rng.standard_normal(H.shape).astype(np.float32), (0, 0), 6.0) * 3
    hn = (H - np.percentile(H, 1)) / (np.percentile(H, 99) - np.percentile(H, 1))
    low = cv2.GaussianBlur(H, (0, 0), 3.0 / RES); fondo = np.clip((np.median(low) - low) / 1.5, 0, 1)
    ground = np.array([38, 34, 33], np.float32) * (0.8 + 0.35 * np.clip(hn, 0, 1))[..., None] + (9 * n1 + 4 * n2)[..., None]
    ground = ground * (1 - 0.25 * fondo[..., None])                            # el fondo del hoyo, más húmedo y oscuro
    stone = np.array([70, 80, 92], np.float32) + (22 * n1 + 6 * n2)[..., None]  # basalto con algo de óxido
    vine = np.array([40, 125, 70], np.float32) + (25 * n1)[..., None]
    vm = cv2.GaussianBlur(cv2.dilate(V.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(np.float32), (0, 0), 1.2)[..., None]
    vm = np.clip(vm * 1.6, 0, 1)
    sm = cv2.GaussianBlur(S.astype(np.float32), (0, 0), 0.7)[..., None]
    col = ground * (1 - sm) + stone * sm
    return np.clip(col * (1 - vm) + vine * vm, 0, 255).astype(np.float32)


def albedo_choco(shape):
    rng = np.random.default_rng(5)
    n = cv2.GaussianBlur(rng.standard_normal(shape).astype(np.float32), (0, 0), 8.0)
    return (np.array([30, 52, 86], np.float32) * (1 + 0.04 * n)[..., None]).astype(np.float32)


def sombrear(alb, nrm, luz, vista, spec=0.0, brillo=40, amb=0.28, tinte=(1, 1, 1)):
    l = np.asarray(luz, np.float32); l /= np.linalg.norm(l)
    v = np.asarray(vista, np.float32); v /= np.linalg.norm(v)
    h = l + v; h /= np.linalg.norm(h)
    dif = np.clip(nrm @ l, 0, 1)
    out = alb * (amb + 1.25 * dif[..., None]) * np.asarray(tinte, np.float32)
    if spec:
        out = out + spec * 255 * (np.clip(nrm @ h, 0, 1) ** brillo)[..., None] * np.array([0.82, 0.9, 1.0], np.float32)
    return out


# ---------- paisaje grande (mosaico en espejo) a PXMM px/mm, iluminación de amanecer ----------
def textura_paisaje():
    sc = RES * PXMM                                                            # px de textura por px del campo
    alb = albedo_paisaje(HL, VM, SM)
    nrm = _normales(HL, 1.4)
    lit = sombrear(alb, nrm, (0.8, -0.35, 0.45), (0, 0, 1), spec=0.05, brillo=12, amb=0.22, tinte=(0.78, 0.94, 1.15))
    tile = cv2.resize(np.clip(lit * 1.75, 0, 255).astype(np.uint8), None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
    th, tw = tile.shape[:2]
    cols, rows = 6, 13
    ov = int(14 * PXMM)
    sx, sy = tw - ov, th - ov
    Hb, Wb = rows * sy + ov, cols * sx + ov
    acc = np.zeros((Hb, Wb, 3), np.float32); wacc = np.zeros((Hb, Wb, 1), np.float32)
    ry = np.minimum(np.arange(th), np.arange(th)[::-1]); rx = np.minimum(np.arange(tw), np.arange(tw)[::-1])
    wt = (np.clip(ry / ov, 0.02, 1)[:, None] * np.clip(rx / ov, 0.02, 1)[None, :])[..., None].astype(np.float32)
    rng0 = np.random.default_rng(9)
    for j in range(rows + 1):
        off = int(rng0.uniform(0, sx)) if j != rows // 2 else 0
        for i in range(-1, cols + 1):
            t = tile
            if rng0.random() < 0.5: t = t[:, ::-1]
            if rng0.random() < 0.5: t = t[::-1]
            x0, y0 = i * sx + off, j * sy
            xa, ya = max(0, x0), max(0, y0); xb, yb = min(Wb, x0 + tw), min(Hb, y0 + th)
            if xb <= xa or yb <= ya: continue
            acc[ya:yb, xa:xb] += t[ya - y0:yb - y0, xa - x0:xb - x0].astype(np.float32) * wt[ya - y0:yb - y0, xa - x0:xb - x0]
            wacc[ya:yb, xa:xb] += wt[ya - y0:yb - y0, xa - x0:xb - x0]
    big = (acc / np.maximum(wacc, 1e-3)).astype(np.uint8)
    ci = cols // 2; cj = rows // 2
    x0, y0 = ci * sx, cj * sy
    big[y0:y0 + th, x0:x0 + tw] = tile                                          # tesela central exacta = la tableta
    big = big
    rng = np.random.default_rng(21)
    lf = cv2.resize(rng.standard_normal((rows * 3, cols * 3)).astype(np.float32), (big.shape[1], big.shape[0]), interpolation=cv2.INTER_CUBIC)
    lf2 = cv2.resize(rng.standard_normal((rows * 8, cols * 8)).astype(np.float32), (big.shape[1], big.shape[0]), interpolation=cv2.INTER_CUBIC)
    var = (1 + 0.13 * lf + 0.07 * lf2)[..., None] * np.array([1.0, 0.98 + 0.0 * 1, 1.0], np.float32)
    big = np.clip(big.astype(np.float32) * var, 0, 255).astype(np.uint8)
    cx, cy = x0 + tw / 2, y0 + th / 2               # centro de la tesela central = centro de la tableta
    return big, (cx, cy), (tw, th)


# ---------- renderizador 3D por puntos ----------
class Pieza:
    """Relieve de la tableta como nube de puntos densa con paredes laterales."""
    def __init__(self, paso=1):
        Z = ZT[::paso, ::paso].astype(np.float32)
        self.res = RES * paso
        h, w = Z.shape
        self.h, self.w = h, w
        ys, xs = np.mgrid[0:h, 0:w]
        self.x = (xs * self.res - W_MM / 2).ravel().astype(np.float32)
        self.y = (ys * self.res - D_MM / 2).ravel().astype(np.float32)
        self.z = (Z - Z.min()).ravel().astype(np.float32) * 1.25                   # relieve algo exagerado para la cámara
        gy, gx = np.gradient(Z * 1.25, self.res)
        n = np.dstack([-gx, -gy, np.ones_like(Z)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
        self.n = n.reshape(-1, 3).astype(np.float32)
        # albedos alineados: paisaje (sin ranuras) y chocolate
        Hfull = np.pad(HL, MCROP, mode='reflect')[:ZT.shape[0], :ZT.shape[1]]
        Vf = np.pad(VM, MCROP, mode='reflect')[:ZT.shape[0], :ZT.shape[1]]
        Sf = np.pad(SM, MCROP, mode='reflect')[:ZT.shape[0], :ZT.shape[1]]
        self.alb_p = albedo_paisaje(Hfull, Vf, Sf)[::paso, ::paso].reshape(-1, 3)
        self.nrm_p = _normales(Hfull, 1.4)[::paso, ::paso].reshape(-1, 3)
        self.alb_c = albedo_choco(Z.shape).reshape(-1, 3)
        # paredes laterales: perímetro extruido hacia abajo hasta GROSOR
        self.grosor = 9.0
        per = []
        for X in np.arange(-W_MM / 2, W_MM / 2, self.res):
            per += [(X, -D_MM / 2, 0, -1), (X, D_MM / 2, 0, 1)]
        for Y in np.arange(-D_MM / 2, D_MM / 2, self.res):
            per += [(-W_MM / 2, Y, -1, 0), (W_MM / 2, Y, 1, 0)]
        per = np.array(per, np.float32)
        zs = np.arange(-self.grosor, 0.01, self.res * 0.8, dtype=np.float32)
        P = np.repeat(per, len(zs), axis=0); Zs = np.tile(zs, len(per))
        self.sx, self.sy, self.sz = P[:, 0], P[:, 1], Zs
        self.sn = np.c_[P[:, 2], P[:, 3], np.zeros(len(P))].astype(np.float32)
        self.sstrata = (np.sin(Zs * 2.3) * 0.5 + 0.5).astype(np.float32)

    def render(self, yaw, pitch, escala, cx, cy, mezcla, luz, size=(FW, FH), particulas=None, sombra=True):
        """mezcla 0 = paisaje, 1 = chocolate (puede ser un array por punto). Devuelve imagen BGR float y alfa."""
        cyw, syw = np.cos(yaw), np.sin(yaw); cp, sp = np.cos(pitch), np.sin(pitch)
        X = np.concatenate([self.x, self.sx]); Y = np.concatenate([self.y, self.sy]); Zz = np.concatenate([self.z, self.sz])
        xr = X * cyw - Y * syw; yr = X * syw + Y * cyw
        sy_ = yr * cp - Zz * sp
        depth = -yr * sp - Zz * cp                                               # menor = más cerca de la cámara
        px = (cx + escala * xr).astype(np.int32); py = (cy + escala * sy_).astype(np.int32)
        # luz y vista al sistema del objeto
        vista = np.array([0, -np.sin(pitch), np.cos(pitch)], np.float32)
        def to_obj(v):
            v = np.asarray(v, np.float32)
            return np.array([v[0] * cyw + v[1] * syw, -v[0] * syw + v[1] * cyw, v[2]], np.float32)
        lo = to_obj(luz); vo = to_obj(vista)
        if np.isscalar(mezcla):
            m = np.float32(mezcla)
        else:
            m = mezcla
        top_p = 1.75 * sombrear(self.alb_p, self.nrm_p, lo, vo, spec=0.04, brillo=12, amb=0.22, tinte=(0.78, 0.94, 1.15))
        top_c = sombrear(self.alb_c, self.n, lo, vo, spec=0.55, brillo=55, amb=0.25, tinte=(0.92, 0.98, 1.06))
        mm = m if np.isscalar(m) else m[:, None]
        top = top_p * (1 - mm) + top_c * mm
        ld = np.clip(self.sn @ (lo / np.linalg.norm(lo)), 0, 1)
        side_p = np.array([30, 34, 40], np.float32)[None] * (0.6 + 0.6 * self.sstrata[:, None]) * (0.4 + ld[:, None])
        side_c = np.array([26, 46, 78], np.float32)[None] * (0.45 + 0.9 * ld[:, None])
        ms = np.float32(m) if np.isscalar(m) else np.float32(np.mean(m))
        side = side_p * (1 - ms) + side_c * ms
        col = np.concatenate([top, side]).astype(np.float32)
        W_, H_ = size
        ok = (px >= 0) & (px < W_ - 1) & (py >= 0) & (py < H_ - 1)
        o = np.argsort(-depth[ok], kind='stable')                                # lejos primero
        pxo, pyo, co = px[ok][o], py[ok][o], col[ok][o]
        img = np.zeros((H_, W_, 3), np.float32); a = np.zeros((H_, W_), np.float32)
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            img[pyo + dy, pxo + dx] = co; a[pyo + dy, pxo + dx] = 1
        a = cv2.GaussianBlur(a, (3, 3), 0.6)
        return np.clip(img, 0, 255), a
