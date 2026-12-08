"""Bombón del hotel Santa Catalina (Las Palmas de GC): edificio principal según la planta del proyecto original
(J. M. MacLaren, 1890): cuerpo central y dos alas en ángulo hacia el jardín, torreones octogonales con cúpula en los
codos, torrecillas redondas en los extremos de las alas, mirador central y balcones corridos en las fachadas al patio.
Medidas en metros (escala: el bombón usa P.escala mm por metro). La fachada principal (patio) mira a -y."""
import json, math
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union

L, D = 73.0, 18.4            # cuerpo central: largo y fondo
ANG = math.radians(60.6)     # inclinación de las alas respecto al cuerpo central
WL, WW = 45.0, 19.0          # alas: largo de la fachada exterior y ancho
H, HT, CUP = 16.0, 21.0, 4.5 # cubierta (4 plantas), torreones y cúpula
BAL = [(4.0, 5.3), (8.0, 9.3), (12.0, 13.3)]  # balcones corridos (forjados de las plantas 1-3)

def r2(p): return [round(p[0], 2), round(p[1], 2)]

central = Polygon([(-L/2, 0), (L/2, 0), (L/2, D), (-L/2, D)])
alas, esquinas, interiores = [], [], []
for s in (1, -1):
    d = (s * math.cos(ANG), -math.sin(ANG)); n = (-s * math.sin(ANG), -math.cos(ANG))  # n: hacia el patio
    a = (s * L/2, D); b = (a[0] + d[0] * WL, a[1] + d[1] * WL); c = (b[0] + n[0] * WW, b[1] + n[1] * WW)
    # arista interior: desde c hacia atrás (−d) hasta cortar la fachada del patio (y = 0)
    k = (0 - c[1]) / (-d[1]); e = (c[0] - d[0] * k, 0.0)
    alas.append(Polygon([a, b, c, e, (e[0], D)]))
    esquinas += [b, c]; interiores.append((e, c, n))
huella = unary_union([central, *alas])
huella = huella.simplify(0.05)
planta = [r2(p) for p in list(huella.exterior.coords)[:-1]]

def octo(cx, cy, ap):
    R = ap / math.cos(math.pi / 8)
    return [r2((cx + R * math.cos(math.radians(22.5 + 45 * i)), cy + R * math.sin(math.radians(22.5 + 45 * i)))) for i in range(8)]

vol = []
for (e, c, n) in interiores:
    vol.append({"nombre": "Torreón octogonal", "planta": octo(e[0], e[1], 5.0), "h": HT, "cupula": {"alto": CUP}})
# Cuerpo bajo delantero: la planta baja de la fachada principal (al patio) sale hacia delante a lo largo del
# cuerpo central y de las dos alas, y termina antes de los testeros
PORCHE_F, PORCHE_H = 6.0, 3.2
eL, cL, nL = interiores[1]; eR, cR, nR = interiores[0]
def antes(e, c, m):
    ux, uy = c[0] - e[0], c[1] - e[1]; L_ = math.hypot(ux, uy); return (c[0] - ux / L_ * m, c[1] - uy / L_ * m)
linea = LineString([antes(eL, cL, -0.45), eL, eR, antes(eR, cR, -0.45)])   # hasta el testero, enrasado por fuera del zócalo (sin escalón)
porche = linea.buffer(PORCHE_F, cap_style=2, join_style=2, single_sided=True)
if porche.intersection(central).area > 1: porche = linea.buffer(-PORCHE_F, cap_style=2, join_style=2, single_sided=True)
porche = porche.union(linea.buffer(0.4, cap_style=2, join_style=2)).simplify(0.02)   # se mete 0,4 m en el muro: sin rendijas
if porche.geom_type != "Polygon": porche = max(porche.geoms, key=lambda g: g.area)
vol.append({"nombre": "Cuerpo bajo delantero", "planta": [r2(p) for p in list(porche.exterior.coords)[:-1]], "h": PORCHE_H})
# Cuerpo central de la entrada: sale un poco más y es más alto, con remate en arco (escalonado para desmoldar)
CW, CF, CH, ARCO = 13.0, PORCHE_F + 2.5, 7.0, 2.6
pasos = 7
for k in range(pasos + 1):
    hw = max(1.2, CW / 2 * math.cos(math.pi / 2 * k / (pasos + 1)))
    hk = CH + ARCO * math.sin(math.pi / 2 * k / pasos)
    vol.append({"nombre": f"Entrada central {k}", "planta": [r2(p) for p in [(-hw, 0.5), (hw, 0.5), (hw, -CF), (-hw, -CF)]], "h": round(hk, 2)})

# ---------------- Detalle de fachadas ----------------
# Cornisa perimetral bajo la cubierta y zócalo de piedra (vuelos pequeños, desmoldan con silicona)
def anillo(poly, d):
    return [r2(p) for p in list(poly.buffer(d, 8, join_style=2).simplify(0.05).exterior.coords)[:-1]]
vol.append({"nombre": "Zócalo", "planta": anillo(huella, 0.35), "h": 1.0})
vol.append({"nombre": "Cornisa", "planta": anillo(huella, 0.5), "z0": H - 0.9, "h": H})
vol.append({"nombre": "Imposta planta 1", "planta": anillo(huella, 0.25), "z0": 3.6, "h": 4.0})
for (e, c, n) in interiores:
    vol.append({"nombre": "Cornisa torreón", "planta": octo(e[0], e[1], 5.5), "z0": HT - 0.8, "h": HT})
    vol.append({"nombre": "Balconada torreón", "planta": octo(e[0], e[1], 5.8), "z0": H, "h": H + 1.1})

# Ventanas con recercado y pilastras entre ellas, repartidas en cada fachada recta; se evitan torreones,
# torrecillas y mirador. Pisos: baja + 3 (las ventanas quedan entre las bandas de los balcones).
evitar = [((e[0], e[1]), 7.0) for (e, c, n) in interiores]
PISOS = [(1.3, 2.3), (5.6, 2.1), (9.6, 2.1), (13.6, 1.5)]
PASO, ANCHO_V = 4.2, 1.5
elementos = []
for i in range(len(planta)):
    a, b = planta[i], planta[(i + 1) % len(planta)]
    Lp = math.hypot(b[0] - a[0], b[1] - a[1])
    if Lp < 7: continue
    n_v = int((Lp - 4.0) // PASO)
    if n_v < 1: continue
    off = (Lp - (n_v - 1) * PASO) / 2
    libres = []
    for k in range(n_v):
        t = (off + k * PASO) / Lp
        p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        if any(math.hypot(p[0] - q[0], p[1] - q[1]) < r for q, r in evitar): continue
        libres.append(t)
        dx, dy = b[0] - a[0], b[1] - a[1]
        delante = [Point(p[0] + dy / Lp * s_ * 1.2, p[1] - dx / Lp * s_ * 1.2) for s_ in (1, -1)]
        tapada = any(porche.buffer(0.3).contains(q) or porche.buffer(0.3).intersects(q) for q in delante) or abs(p[0]) < CW / 2 + 1 and abs(p[1]) < 1
        for z, alto in PISOS:
            if tapada and z < PORCHE_H + 0.5 + (CH + ARCO - PORCHE_H) * (abs(p[0]) < CW / 2 + 1): continue
            elementos.append({"tipo": "hueco", "pared": i, "pos": round(t, 4), "z": z, "ancho": ANCHO_V, "alto": alto, "marco": 0.22, "rebaje": 0.35})
    for t0, t1 in zip(libres, libres[1:]):
        tm = (t0 + t1) / 2; pm = (a[0] + (b[0] - a[0]) * tm, a[1] + (b[1] - a[1]) * tm)
        if abs(pm[1]) < 1 and abs(pm[0]) < CW / 2 + 2.5: continue   # junto a la entrada central, sin pilastra
        if (t1 - t0) * Lp < PASO * 1.5:   # pilastra solo entre ventanas contiguas
            elementos.append({"tipo": "relieve", "pared": i, "pos": round((t0 + t1) / 2, 4), "z": 3.9, "ancho": 0.6, "alto": round(H - 0.75 - 3.9, 2), "relieve": 0.22})

xs = [p[0] for p in planta]
P = {
    "nombre": "Santa Catalina, a Royal Hideaway Hotel", "escala": 0.375, "modo": "edificio",
    "planta": planta,
    "muro": {"grosorPretil": 0, "alturaPretil": 0, "hundidoCubierta": 0},
    "tejado": [{"x": min(xs) - 1, "h": H, "curva": "recta"}, {"x": max(xs) + 1, "h": H, "curva": "recta"}],
    "elementos": elementos, "salientes": [],
    "base": {"tipo": "losa", "alto": 3, "margen": 0.6, "semilla": 1, "bultos": 6, "rugosidad": 0.15},
    "rebajeHuecos": 0.7, "relieveElementos": 0.4, "planos": [],
    "textura": {"tipo": "ninguna", "paso": 1.6, "junta": 0.35, "profundidad": 0.25, "semilla": 3},
    "volumenes": vol,
}
json.dump(P, open("santa_catalina.json", "w"), ensure_ascii=False)
ys = [p[1] for p in planta]
print(len(planta), "vértices,", len(vol), "volúmenes,", len(elementos), "elementos; huella", round(max(xs) - min(xs), 1), "×", round(max(ys) - min(ys), 1), "m")
