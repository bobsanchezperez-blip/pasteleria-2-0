"""Plantillas (stencils) para aerografiar la tableta de chocolate «La Geria» (versión logo Lanzarote en gris).
Dos rectángulos que se apoyan sobre el chocolate ya desmoldado:
  - VIDES: deja al aire sólo las parras verdes del fondo de cada hoyo.
  - ZOCOS: deja al aire sólo las coronas marrones (muros de piedra en media luna).
Cada plantilla:
  - Cara inferior con la forma negativa del relieve de la tableta (holgura 0,3 mm): encaja sola, no baila
    y apoya pegada al chocolate, así el borde de la pintura sale nítido.
  - Faldón de 2,5 mm que abraza el canto de la tableta y dos pestañas para levantarla, con el nombre grabado.
  - Ventanas abocinadas 30° hacia arriba para que el aerógrafo no haga sombra en las ventanas hondas.
  - Islas sujetas con puentes de 1,2 mm levantados 0,8 mm del chocolate: la pintura pasa por debajo.
  - Se exporta en posición de impresión (cara plana sobre la cama, sin soportes) y un SVG plano por si se
    prefiere cortar en acetato.
Uso: python estarcidos_geria.py [mascaras.npz] [carpeta_salida] [escala]"""
import sys, os, numpy as np, cv2, trimesh, pyfqmr
from scipy import ndimage as nd

MSK = sys.argv[1] if len(sys.argv) > 1 else 'mascaras_lanzarote_gris.npz'
OUT = sys.argv[2] if len(sys.argv) > 2 else '.'
ESC = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0       # p. ej. 0.995 si el chocolate encoge al cristalizar
RES = 0.1
CLR, SKIRT, SK_LOW, TOPPAD = 0.3, 2.5, 1.5, 1.2              # holgura, faldón, altura del faldón sobre la mesa, chapa sobre lo más alto
FLARE = np.tan(np.radians(30))                               # abocinado de las ventanas
BR_W, BR_LIFT = 1.2, 0.8                                     # puentes
TAB_W, TAB_L, TAB_T = 18.0, 10.0, 2.5                        # pestañas
PAD = 14.0
m = np.load(MSK)
r0 = float(m['res']); Zs = m['Z']
Wt, Dt = (Zs.shape[1] - 1) * r0, (Zs.shape[0] - 1) * r0
nx, ny = int(round((Wt + 2 * PAD) / RES)) + 1, int(round((Dt + 2 * PAD) / RES)) + 1
X, Y = np.meshgrid(np.arange(nx) * RES - PAD, np.arange(ny) * RES - PAD)   # coordenadas de la tableta (0..Wt, 0..Dt)
Xs, Ys = (X - Wt / 2) / ESC + Wt / 2, (Y - Dt / 2) / ESC + Dt / 2
mapx, mapy = (Xs / r0).astype(np.float32), (Ys / r0).astype(np.float32)
samp = lambda a, interp: cv2.remap(a.astype(np.float32), mapx, mapy, interp, borderMode=cv2.BORDER_REPLICATE)
Zt = samp(Zs, cv2.INTER_LINEAR) * ESC
vine = samp(m['vine'], cv2.INTER_LINEAR) > 0.5
stones = samp(m['stones'], cv2.INTER_LINEAR) > 0.5
logoc = samp(m['logocell'], cv2.INTER_NEAREST) > 0.5
# --- chocolate = forma del molde macho (mismo perfil de canto que molde_termoformado_geria.py)
r = 3.0 * ESC; W2, D2 = Wt * ESC / 2, Dt * ESC / 2
qx = np.clip(np.abs(X - Wt / 2) - (W2 - r), 0, None); qy = np.clip(np.abs(Y - Dt / 2) - (D2 - r), 0, None)
sd = np.hypot(qx, qy) - r + np.minimum(np.maximum(np.abs(X - Wt / 2) - W2, np.abs(Y - Dt / 2) - D2), 0)
HEDGE = (3.9 + 0.3) * ESC; slope = 1 / np.tan(np.radians(6.0))
H = np.where(sd <= 0, Zt, np.clip(HEDGE - slope * np.maximum(sd, 0), 0, None)).astype(np.float32)
H = np.where(sd > -1.0, cv2.GaussianBlur(H, (0, 0), 0.35 / RES), H)
H = np.where(sd > 2.0, 0, H)
TAB = (sd > 0) & (np.abs(Y - Dt / 2) < TAB_W / 2) & ((X < -SKIRT) & (X > -SKIRT - TAB_L) | (X > Wt + SKIRT) & (X < Wt + SKIRT + TAB_L))
# --- cara inferior: el relieve ensanchado con una bola de radio CLR (holgura uniforme también en taludes)
k = int(np.ceil(CLR / RES)); yy, xx = np.mgrid[-k:k + 1, -k:k + 1] * RES
ball = np.sqrt(np.clip(CLR ** 2 - xx ** 2 - yy ** 2, 0, None)); fp = (xx ** 2 + yy ** 2) <= CLR ** 2
U = nd.grey_dilation(H, footprint=fp, structure=np.where(fp, ball, 0)).astype(np.float32)
FOOT = (sd < 0.45 + CLR + SKIRT) | TAB
FOOT = cv2.GaussianBlur(FOOT.astype(np.float32), (0, 0), 0.6 / RES) > 0.5      # esquinas de las pestañas redondeadas
L = np.maximum(U, SK_LOW)
T = float(U[sd < 0.45].max() + TOPPAD)
L = np.where(TAB & (sd > 0.45 + CLR + 0.5), T - TAB_T, L)
TAB = TAB & FOOT
inside = sd < -0.6                                           # zona pintable (el canto redondeado queda tapado)
disk = lambda mm: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * int(round(mm / RES)) + 1,) * 2)

def ventanas(base, cierre, margen):
    o = base.astype(np.uint8)
    if cierre: o = cv2.morphologyEx(o, cv2.MORPH_CLOSE, disk(cierre))
    o = cv2.dilate(o, disk(margen)) > 0
    o = nd.binary_fill_holes(o) & inside & ~cv2.dilate(logoc.astype(np.uint8), disk(0.4)).astype(bool)
    lab, n = nd.label(o); area = nd.sum(o, lab, range(1, n + 1)) * RES * RES
    o = np.isin(lab, 1 + np.where(area >= 0.8)[0])
    mat = cv2.morphologyEx((FOOT & ~o).astype(np.uint8), cv2.MORPH_OPEN, disk(0.35)) > 0   # sin láminas < 0,7 mm
    return FOOT & ~mat

def puentes(o):
    """Une cada isla de chapa con el marco mediante puentes rectos y cortos."""
    br = np.zeros_like(o)
    for _ in range(60):
        mat = FOOT & ~o & ~br
        lab, n = nd.label(mat | br)
        main = lab[int((Dt / 2 + PAD) / RES), int((-SKIRT - TAB_L / 2 + PAD) / RES)]
        isl = [i for i in range(1, n + 1) if i != main]
        if not isl: break
        dm, (iy, ix) = nd.distance_transform_edt(lab != main, return_indices=True)
        for i in isl:
            ys, xs = np.where(lab == i)
            j = np.argmin(dm[ys, xs]); y0, x0 = ys[j], xs[j]; y1, x1 = iy[y0, x0], ix[y0, x0]
            v = np.array([x1 - x0, y1 - y0], float); v /= np.linalg.norm(v) + 1e-9
            p0 = (int(x0 - v[0] * 8), int(y0 - v[1] * 8)); p1 = (int(x1 + v[0] * 8), int(y1 + v[1] * 8))
            tmp = np.zeros((ny, nx), np.uint8); cv2.line(tmp, p0, p1, 1, int(round(BR_W / RES)))
            br |= tmp.astype(bool) & o
            if len(ys) * RES * RES > 40:                    # islas grandes: segundo puente en sentido contrario
                c = np.array([xs.mean(), ys.mean()]); w = c - np.array([x0, y0]); w /= np.linalg.norm(w) + 1e-9
                ray = [(c + w * t).astype(int) for t in range(0, 400)]
                hit = next((q for q in ray if 0 <= q[1] < ny and 0 <= q[0] < nx and lab[q[1], q[0]] == main), None)
                if hit is not None:
                    tmp[:] = 0; cv2.line(tmp, tuple(int(a) for a in c), (int(hit[0] + w[0] * 8), int(hit[1] + w[1] * 8)), 1, int(round(BR_W / RES)))
                    br |= tmp.astype(bool) & o
    return br

def zrem(o, Ub):
    """Cota desde la que se quita material: conos invertidos de 30° sobre el fondo de cada ventana."""
    z = np.full(o.shape, np.inf, np.float32)
    lv = np.arange(np.floor(Ub[o].min() * 4) / 4, Ub[o].max() + 0.25, 0.25)
    for a in lv:
        s = o & (Ub >= a) & (Ub < a + 0.25)
        if s.any(): z = np.minimum(z, a + nd.distance_transform_edt(~s) * RES / FLARE)
    return z

def texto(txt, Tp):
    t = np.zeros((ny, nx), np.uint8)
    for sx_, ang in ((-SKIRT - TAB_L / 2, 90), (Wt + SKIRT + TAB_L / 2, -90)):
        img = np.zeros((300, 1400), np.uint8)
        cv2.putText(img, txt, (20, 220), cv2.FONT_HERSHEY_DUPLEX, 7, 255, 22, cv2.LINE_AA)
        ys_, xs_ = np.where(img > 0); img = img[ys_.min():ys_.max() + 1, xs_.min():xs_.max() + 1]
        img = cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE if ang == 90 else cv2.ROTATE_90_CLOCKWISE)
        img = np.flipud(img)                                 # filas = +Y: así se lee bien mirando la plantilla desde arriba
        sc = min((TAB_W - 4) / RES / img.shape[0], (TAB_L - 3.5) / RES / img.shape[1])
        img = cv2.resize(img, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
        cx_, cy_ = int((sx_ + PAD) / RES), int((Dt / 2 + PAD) / RES)
        h_, w_ = img.shape; t[cy_ - h_ // 2:cy_ - h_ // 2 + h_, cx_ - w_ // 2:cx_ - w_ // 2 + w_] |= (img > 110)
    return np.where(t.astype(bool) & TAB, Tp - 0.6, Tp)

def malla(Tp, Lb, mat, nombre):
    C = mat[:-1, :-1] & mat[:-1, 1:] & mat[1:, :-1] & mat[1:, 1:]
    for _ in range(10):                                      # celdas que sólo se tocan por una esquina -> se quita una
        a, b, c, d = C[:-1, :-1], C[:-1, 1:], C[1:, :-1], C[1:, 1:]
        k1 = a & d & ~b & ~c; k2 = b & c & ~a & ~d
        if not (k1.any() or k2.any()): break
        C[:-1, :-1][k1] = False; C[:-1, 1:][k2] = False
    idx = np.arange(nx * ny).reshape(ny, nx)
    a_, b_, c_, d_ = idx[:-1, :-1][C], idx[:-1, 1:][C], idx[1:, 1:][C], idx[1:, :-1][C]
    N = nx * ny
    top = np.vstack([np.stack([a_, b_, c_], 1), np.stack([a_, c_, d_], 1)])
    bot = np.vstack([np.stack([a_, c_, b_], 1), np.stack([a_, d_, c_], 1)]) + N
    Cp = np.pad(C, 1)
    walls = []
    # aristas de borde: celda con material a un lado y vacío al otro
    for (dy, dx, e0, e1) in ((-1, 0, (0, 0), (0, 1)), (1, 0, (1, 1), (1, 0)), (0, -1, (1, 0), (0, 0)), (0, 1, (0, 1), (1, 1))):
        nb = Cp[1 + dy:1 + dy + C.shape[0], 1 + dx:1 + dx + C.shape[1]]
        jy, jx = np.where(C & ~nb)
        p = idx[jy + e0[0], jx + e0[1]]; q = idx[jy + e1[0], jx + e1[1]]
        walls.append(np.stack([q, p, p + N], 1)); walls.append(np.stack([q, p + N, q + N], 1))
    F = np.vstack([top, bot] + walls)
    # impresión: cara plana abajo -> (x, y, z) pasa a (x, -y, T - z)
    P = np.vstack([np.stack([X.ravel(), -Y.ravel(), T - Tp.ravel()], 1), np.stack([X.ravel(), -Y.ravel(), T - Lb.ravel()], 1)])
    used = np.unique(F); remap = np.full(len(P), -1); remap[used] = np.arange(len(used))
    P, F = P[used], remap[F]
    F = F[:, ::-1]                                           # el volteo en y invierte la orientación
    sim = pyfqmr.Simplify(); sim.setMesh(P, F)
    sim.simplify_mesh(target_count=450000, aggressiveness=4, preserve_border=True, verbose=False)
    P, F, _ = sim.getMesh()
    me = trimesh.Trimesh(P, F, process=True)
    me.apply_translation(-me.bounds[0])
    if me.volume < 0: me.invert()
    me.export(os.path.join(OUT, nombre))
    return me

def svg(o, br, nombre):
    cut = (o & ~br & inside).astype(np.uint8)
    cs, _ = cv2.findContours(np.flipud(cut), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    x0, y0 = PAD - 5, PAD - 5
    Wd, Hd = Wt + 10, Dt + 10
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{Wd:.2f}mm" height="{Hd:.2f}mm" viewBox="0 0 {Wd:.2f} {Hd:.2f}">',
           f'<rect x="0" y="0" width="{Wd:.2f}" height="{Hd:.2f}" fill="none" stroke="#000" stroke-width="0.1"/>',
           f'<rect x="5" y="5" width="{Wt:.2f}" height="{Dt:.2f}" rx="3" fill="none" stroke="#c00" stroke-width="0.1" stroke-dasharray="1 1"/>']
    for c in cs:
        c = cv2.approxPolyDP(c, 0.6, True)[:, 0] * RES
        if len(c) < 3: continue
        d = 'M' + ' L'.join(f'{px - x0:.2f},{py - (ny * RES - y0 - Hd):.2f}' for px, py in c) + 'Z'
        out.append(f'<path d="{d}" fill="none" stroke="#000" stroke-width="0.1"/>')
    out.append('</svg>')
    open(os.path.join(OUT, nombre), 'w').write('\n'.join(out))

def estarcido(base, cierre, margen, txt, nombre):
    o = ventanas(base, cierre, margen)
    br = puentes(o)
    hole = o & ~br
    Ub = np.where(hole, U, 0)
    Tp = np.minimum(T, zrem(hole, U)) if hole.any() else np.full_like(U, T)
    Tp = np.where(TAB, T, Tp)
    Tp = np.where(br, T, Tp)
    Lb = np.where(br, np.minimum(U + BR_LIFT, T - 0.6), L)
    Tp = texto(txt, Tp)
    mat = FOOT & ~hole & (Tp - Lb > 0.3)
    me = malla(Tp, Lb, mat, nombre + '.stl')
    svg(o, br, nombre + '_plano.svg')
    print(nombre, 'ventanas', nd.label(hole)[1], 'puentes px', int(br.sum()), 'estanca', me.is_watertight,
          'medidas', np.round(me.extents, 2), 'vol cm3', round(me.volume / 1000, 1))
    return o, br, Tp, Lb, mat

res = {}
res['vides'] = estarcido(vine, 0.8, 0.3, 'VIDES', 'estarcido_la_geria_vides')
res['zocos'] = estarcido(stones, 0, 0.3, 'ZOCOS', 'estarcido_la_geria_zocos')
np.savez_compressed(os.path.join(OUT, '_estarcidos_debug.npz'), H=H, T=T,
                    **{f'{k}_{n}': v[i] for k, v in res.items() for i, n in enumerate(['o', 'br', 'Tp', 'Lb', 'mat'])})
