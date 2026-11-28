"""Bombón en relieve: balcón canario de madera del hotel Santa Catalina (Las Palmas de Gran Canaria).
Se pinta un mapa de alturas por capas (en píxeles de la foto, de atrás hacia delante) y se convierte en un
sólido escalonado: todas las paredes son verticales, así que desmolda sin contrasalidas."""
import math, sys, json
import numpy as np, cv2
import manifold3d as m3d

X0, Y0, X1, Y1 = 80, 345, 1270, 1815         # recorte (px de la foto): sin pérgola ni azotea
ANCHO_MM = 29.5
S = ANCHO_MM / (X1 - X0)                       # mm por px de la foto
RES = 0.02                                     # mm por px del mapa de alturas
K = S / RES
W, H = int(round((X1 - X0) * K)), int(round((Y1 - Y0) * K))
BASE = 3.0                                     # grosor del zócalo del bombón (mm)
hm = np.zeros((H, W), np.float32)

def P(pts):
    return np.array([[(x - X0) * K, (y - Y0) * K] for x, y in pts], np.int32)

def rect(x0, y0, x1, y1, z):
    cv2.rectangle(hm, tuple(P([(x0, y0)])[0]), tuple(P([(x1, y1)])[0] - 1), float(z), -1)

def poly(pts, z):
    cv2.fillPoly(hm, [P(pts)], float(z))

def circ(cx, cy, r, z):
    cv2.circle(hm, tuple(P([(cx, cy)])[0]), int(r * K), float(z), -1)

def marco(x0, y0, x1, y1, g, z):
    rect(x0, y0, x1, y0 + g, z); rect(x0, y1 - g, x1, y1, z); rect(x0, y0, x0 + g, y1, z); rect(x1 - g, y0, x1, y1, z)

def balaustre(cx, y0, y1, z, ancho=18, cuello=9):
    """Balaustre torneado plano: cuello - bulbo - cuello."""
    n = 14; izq, der = [], []
    for i in range(n + 1):
        t = i / n; y = y0 + (y1 - y0) * t
        w = cuello + (ancho - cuello) * math.sin(math.pi * min(1, max(0, (t - 0.15) / 0.7))) ** 1.2
        if t < 0.1 or t > 0.9: w = ancho * 0.9
        izq.append((cx - w / 2, y)); der.append((cx + w / 2, y))
    poly(izq + der[::-1], z)

def fuste(cx, y0, y1, z_bulbo, z_cuello, ancho=22):
    """Columna torneada: anillos y bulbos alternos (más altos los bulbos)."""
    tramos = [(0.00, 0.08, 1.0, z_cuello + 0.1), (0.08, 0.16, 0.6, z_cuello), (0.16, 0.42, 0.95, z_bulbo),
              (0.42, 0.50, 0.6, z_cuello), (0.50, 0.56, 1.0, z_cuello + 0.1), (0.56, 0.64, 0.6, z_cuello),
              (0.64, 0.90, 0.95, z_bulbo), (0.90, 1.00, 1.0, z_cuello + 0.1)]
    for a, b, f, z in tramos:
        w = ancho * f
        rect(cx - w / 2, y0 + (y1 - y0) * a, cx + w / 2, y0 + (y1 - y0) * b, z)

def celosia(x0, y0, x1, y1, z_fondo, z_liston, paso=24):
    """Celosía de rombos: tablero de madera con huecos en rombo (dos filas al tresbolillo)."""
    rect(x0, y0, x1, y1, z_liston)
    filas = 2; hf = (y1 - y0) / filas
    for j in range(filas):
        cy = y0 + hf * (j + 0.5); x = x0 + paso / 2 + (paso / 2 if j % 2 else 0)
        while x < x1 - paso / 2 + 1 - (paso / 2 if j % 2 else 0):
            poly([(x, cy - hf * 0.42), (x + paso * 0.36, cy), (x, cy + hf * 0.42), (x - paso * 0.36, cy)], z_fondo)
            x += paso

def faldon(xa, xb, ytop, ybot_lado, ybot_centro, z):
    """Faldón festoneado bajo el friso: cae junto a las columnas y sube en arco hacia el centro."""
    n = 40; pts = [(xa, ytop), (xb, ytop)]
    for i in range(n, -1, -1):
        t = i / n
        d = min(t, 1 - t)
        if d < 0.06: y = ybot_lado
        elif d < 0.16: y = ybot_lado - (ybot_lado - ybot_centro) * math.sin((d - 0.06) / 0.10 * math.pi / 2)
        else: y = ybot_centro + 4 * math.sin(d * 40)        # pequeño festón ondulado
        pts.append((xa + (xb - xa) * t, y))
    poly(pts, z)

def nivel(x0, x1, y_friso, y_faldon, y_cap, y_baran, y_panel, y_viga, y_fin, cols, paneles, ventanas, casetones):
    rect(x0, y_faldon, x1, y_viga, 0.6)                     # fondo de la galería (pared rosa)
    for wx0, wx1 in ventanas:                                # ventanas: marco, cristal hundido y montante
        rect(wx0, y_cap + 25, wx1, y_baran + 40, 0.95)
        rect(wx0 + 12, y_cap + 37, wx1 - 12, y_baran + 40, 0.3)
        rect((wx0 + wx1) / 2 - 5, y_cap + 37, (wx0 + wx1) / 2 + 5, y_baran + 40, 0.8)
    rect(x0, y_friso, x1, y_faldon, 2.4)                    # friso
    rect(x0, y_friso, x1, y_friso + 10, 2.6)
    for px0, px1 in paneles:
        celosia(px0, y_friso + 22, px1, y_faldon - 18, 1.9, 2.25)
    for a, b in zip(paneles, paneles[1:]):                    # tacos entre celosías
        rect(a[1] + 8, y_friso + 30, b[0] - 8, y_faldon - 26, 2.65)
    for a, b in zip(cols, cols[1:]):
        faldon(a + 22, b - 22, y_faldon - 2, y_faldon + 40, y_faldon + 14, 2.3)
    for a, b in zip(cols, cols[1:]):                         # barandilla de cada vano
        xa, xb = a + 24, b - 24
        rect(xa, y_baran, xb, y_baran + 16, 2.75)            # pasamanos
        nb = int((xb - xa) // 26); x = (xa + xb) / 2 - (nb - 1) * 26 / 2      # balaustres centrados en el vano
        for _ in range(nb):
            balaustre(x, y_baran + 16, y_panel, 2.4); x += 26
        rect(xa, y_panel, xb, y_viga, 2.55)                  # antepecho
        n = casetones; w = (xb - xa - 16) / n
        for i in range(n):
            cx0 = xa + 8 + i * w
            rect(cx0 + 5, y_panel + 9, cx0 + w - 5, y_viga - 9, 2.25)
            rect(cx0 + w * 0.3, y_panel + 18, cx0 + w * 0.7, y_viga - 18, 2.5)
    for cx in cols:                                          # columnas pareadas
        rect(cx - 25, y_faldon - 4, cx + 25, y_cap, 2.65)    # capitel / zapata
        fuste(cx - 12, y_cap, y_baran, 2.85, 2.55)
        fuste(cx + 12, y_cap, y_baran, 2.85, 2.55)
        rect(cx - 25, y_baran, cx + 25, y_viga, 2.7)         # pedestal
        marco(cx - 25, y_baran, cx + 25, y_viga, 7, 2.85)
    rect(x0 - 5, y_viga, x1 + 5, y_fin, 2.95)                # viga de piso
    rect(x0 - 5, y_viga, x1 + 5, y_viga + 10, 3.05)

# ---------------- capas (alzado frontal rectificado y simétrico respecto a XC) ----------------
XC = 675.0
SILUETA = [(XC - 577, 345, XC + 577, 1210), (XC - 590, 1210, XC + 590, 1265), (XC - 542, 1265, XC + 542, 1815)]
for a_, b_, c_, d_ in SILUETA:
    rect(a_, b_, c_, d_, 0.6)
def vanos(x0, x1, n):
    return list(np.linspace(x0 + 30, x1 - 30, n + 1))
def centrados(cols, ancho):
    return [((a + b) / 2 - ancho / 2, (a + b) / 2 + ancho / 2) for a, b in zip(cols, cols[1:])]
def paneles(cols):
    return [(a + 32, b - 32) for a, b in zip(cols, cols[1:])]
# cornisa de cantería
rect(XC - 575, 345, XC + 575, 420, 2.3); rect(XC - 570, 360, XC + 570, 398, 2.5); rect(XC - 575, 345, XC + 575, 352, 2.4)
# dos pisos iguales de 4 vanos
cA = vanos(XC - 570, XC + 570, 4)
for y in (420, 815):
    nivel(XC - 570, XC + 570, y, y + 100, y + 125, y + 230, y + 287, y + 347, y + 395,
          cA, paneles(cA), centrados(cA, 150), 5)
# cornisa volada con dentículos
rect(XC - 590, 1210, XC + 590, 1265, 2.75); rect(XC - 590, 1210, XC + 590, 1237, 3.1)
for x in np.linspace(XC - 565, XC + 565, 23):
    rect(x - 11, 1240, x + 11, 1260, 2.95)
# piso inferior de 3 vanos
cC = vanos(XC - 537, XC + 537, 3)
nivel(XC - 537, XC + 537, 1265, 1362, 1388, 1496, 1564, 1630, 1668,
      cC, paneles(cC), centrados(cC, 190), 7)
# sofito con ménsulas y arquillos
rect(XC - 542, 1668, XC + 542, 1815, 1.2)
xs = np.linspace(XC - 525, XC + 525, 13)
for a, b in zip(xs, xs[1:]):
    rect(a + 18, 1678, b - 18, 1706, 0.95)
    cx, r = (a + b) / 2, (b - a) / 2 - 18
    rect(a + 16, 1724, b - 16, 1781, 1.75)
    poly([(cx - r, 1781), (cx - r, 1751)] + [(cx - r * math.cos(t), 1751 - r * 0.7 * math.sin(t)) for t in np.linspace(0, math.pi, 16)] + [(cx + r, 1781)], 1.35)
for x in xs:
    poly([(x - 16, 1668), (x + 16, 1668), (x + 16, 1716), (x + 10, 1786), (x - 10, 1786), (x - 16, 1716)], 2.6)
rect(XC - 542, 1784, XC + 542, 1815, 2.4)

# ---------------- de mapa de alturas a sólido ----------------
hm = np.round(hm / 0.05) * 0.05
niveles = sorted(set(np.unique(hm).tolist()) - {0.0})

def seccion(mask):
    mask = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    cs, hier = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    polys = []
    for c in cs:
        c = cv2.approxPolyDP(c, 0.5, True)
        if len(c) >= 3 and abs(cv2.contourArea(c)) > 2:
            polys.append([(float(p[0][0]) * RES, float((H - p[0][1])) * RES) for p in c])
    return m3d.CrossSection(polys, m3d.FillRule.EvenOdd).offset(-0.004, m3d.JoinType.Miter) if polys else None

# zócalo con esquinas redondeadas
r = 1.5
zocalo = None
for a_, b_, c_, d_ in SILUETA:
    w_, h_ = (c_ - a_) * S, (d_ - b_) * S; rr = min(1.0, 0.45 * min(w_, h_))
    q = m3d.CrossSection.square([w_ - 2 * rr, h_ - 2 * rr]).translate([(a_ - X0) * S + rr, (Y1 - d_) * S + rr]).offset(rr, m3d.JoinType.Round, circular_segments=24)
    zocalo = q if zocalo is None else zocalo + q
solido = m3d.Manifold.extrude(zocalo, BASE)
piezas = [solido]
prev = 0.0
for z in niveles:
    cs = seccion(hm >= z - 1e-6)
    if cs is None: continue
    piezas.append(m3d.Manifold.extrude(cs ^ zocalo, z - prev).translate([0, 0, BASE + prev]))
    prev = z
solido = m3d.Manifold.batch_boolean(piezas, m3d.OpType.Add)
mesh = solido.to_mesh()
v = np.array(mesh.vert_properties)[:, :3]; f = np.array(mesh.tri_verts)
import trimesh
tm = trimesh.Trimesh(v, f, process=False)
print('topología propia de manifold, estanca:', tm.is_watertight, 'status', solido.status())
tm.export('/mnt/user-data/outputs/bombon_balcon_santa_catalina.stl')
cv2.imwrite('/home/claude/balcon/alturas.png', (hm / hm.max() * 255).astype(np.uint8))
print(json.dumps({"mm": [round(float(x), 2) for x in (v.max(0) - v.min(0))], "niveles": len(niveles), "genus": solido.genus(),
                  "volumen_cm3": round(solido.volume() / 1000, 2), "gramos": round(solido.volume() / 1000 * 1.3, 1),
                  "triangulos": len(f), "estanco": bool(tm.is_watertight)}))
