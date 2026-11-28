"""Bombón «caracola»: cúpula con desmoldeo de 10° en la falda y una caracola en relieve encima.
Es una superficie de altura z = f(x, y) sobre la base plana: todo sale hacia arriba, sin contrasalidas."""
import numpy as np, struct, sys, json

P = dict(R=15.0, Hd=13.0, draft=10.0, cx=-2.6, cy=2.2, a=0.85, W=2.05, turns=3.0, Hs=3.0, cono=1.6, surco=0.45, costillas=0.1)
P.update(json.loads(sys.argv[1]) if len(sys.argv) > 1 else {})
R, Hd = P["R"], P["Hd"]; K = 1 / np.tan(np.radians(P["draft"]))      # pendiente máxima de la pared (82°)

# perfil de la cúpula: elipse hasta que la pendiente llega a 82°, luego falda recta con 8° de desmoldeo
rr = np.linspace(0, R, 20001); zz = Hd * np.sqrt(np.clip(1 - (rr / R) ** 2, 0, 1)); dz = np.gradient(-zz, rr)
i1 = np.argmax(dz >= K); r1, z1 = rr[i1], zz[i1]; RB = r1 + z1 / K
def dome(r):
    return np.where(r <= r1, Hd * np.sqrt(np.clip(1 - (np.minimum(r, r1) / R) ** 2, 0, 1)), np.maximum(0, z1 - (r - r1) * K))

sstep = lambda t: np.clip(t, 0, 1) ** 2 * (3 - 2 * np.clip(t, 0, 1))
k = np.log(P["W"]) / (2 * np.pi)
def shell(x, y):
    dx, dy = x - P["cx"], y - P["cy"]; rho = np.hypot(dx, dy) + 1e-9
    phi = np.arctan2(dy, dx) - np.radians(-35)                      # la boca de la caracola, hacia abajo a la derecha
    phi = (phi + np.pi) % (2 * np.pi) - np.pi
    T = np.log(rho / P["a"]) / (2 * np.pi * k)                      # vueltas desde el ápice
    s = T - phi / (2 * np.pi); n = np.floor(s); f = s - n           # f: posición dentro de la vuelta (0 y 1 = sutura)
    N = np.floor(P["turns"])
    inside = (n >= 0) & (n <= N)
    width = rho * (1 - 1 / P["W"])                                  # ancho de la vuelta en ese punto
    bump = np.sin(np.pi * f) ** 0.55 * np.minimum(P["Hs"], 0.42 * width)
    surco = P["surco"] * np.minimum(1, width / 3) * (1 - sstep(np.minimum(f, 1 - f) / 0.07))
    cost = P["costillas"] * np.minimum(1, width / 3) * np.cos(phi * 14 + 1.3 * T) ** 24 * np.sin(np.pi * f)
    cono = P["cono"] * (1 - np.clip(T / (N + 1), 0, 1))             # la espira se levanta hacia el ápice
    fin = np.where(n == N, sstep((np.pi * 0.92 - phi) / (0.75 * np.pi)), 1.0)   # la última vuelta se funde con la cúpula
    relieve = np.where(inside, bump - surco - cost, 0.0) * fin
    base = cono * sstep((P["turns"] - T) / 0.6) * np.where(n == N, fin, np.where(n > N, 0.0, 1.0))
    base = np.where(n > N, cono * sstep((P["turns"] - T) / 0.6) * sstep((N + 1.15 - s) / 0.15), base)
    apex = 0.6 * np.exp(-(rho / 0.5) ** 2)
    return np.maximum(relieve + base, 0) + apex

def height(x, y):
    r = np.hypot(x, y)
    return dome(r) + shell(x, y) * sstep((r1 - 1.2 - r) / 1.5)    # el relieve no toca la falda

# malla polar cerrada: superficie de arriba + base plana
nr, na = 320, 1080
rs = RB * (1 - (1 - np.linspace(0, 1, nr)) ** 1.35)                 # anillos más juntos hacia el borde
ph = np.linspace(0, 2 * np.pi, na, endpoint=False)
X = rs[1:, None] * np.cos(ph); Y = rs[1:, None] * np.sin(ph)
Z = height(X, Y); Z[-1] = 0
top = np.column_stack([X.ravel(), Y.ravel(), Z.ravel()])
c_top = np.array([[0, 0, height(np.array(0.0), np.array(0.0))]]); c_bot = np.array([[0, 0, 0.0]])
V = np.vstack([c_top, c_bot, top]); idx = lambda i, j: 2 + i * na + (j % na)
F = []
j = np.arange(na)
F.append(np.column_stack([np.zeros(na, int), idx(0, j), idx(0, j + 1)]))
for i in range(nr - 2):
    a, b, c, d = idx(i, j), idx(i, j + 1), idx(i + 1, j), idx(i + 1, j + 1)
    F.append(np.column_stack([a, c, b])); F.append(np.column_stack([b, c, d]))
F.append(np.column_stack([np.ones(na, int), idx(nr - 2, j + 1), idx(nr - 2, j)]))
F = np.vstack(F)
# comprobación de desmoldeo: pendiente máxima de la superficie (vista desde arriba)
g = np.linspace(-RB, RB, 900); GX, GY = np.meshgrid(g, g); GZ = height(GX, GY); m = np.hypot(GX, GY) < RB - 0.05
gy, gx = np.gradient(GZ, g, g); ang = np.degrees(np.arctan(np.hypot(gx, gy)))[m]
tri = V[F]; n_ = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
vol = np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6
out = sys.argv[2] if len(sys.argv) > 2 else "bombon_caracola.stl"
with open(out, "wb") as fh:
    fh.write(b"Pasteleria 2.0 - bombon caracola (mm)".ljust(80, b" ")); fh.write(struct.pack("<I", len(F)))
    nn = n_ / np.linalg.norm(n_, axis=1, keepdims=True).clip(1e-12)
    rec = np.zeros(len(F), dtype=[("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]); rec["n"] = nn; rec["v"] = tri.reshape(-1, 9); fh.write(rec.tobytes())
e = np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1); _, cnt = np.unique(e, axis=0, return_counts=True)
print(json.dumps({"base_mm": round(2 * RB, 2), "alto_mm": round(float(V[:, 2].max()), 2), "volumen_ml": round(vol / 1000, 2),
                  "triangulos": len(F), "aristas_no_cerradas": int((cnt != 2).sum()), "pendiente_max_grados": round(float(ang.max()), 1),
                  "pct_mas_de_82": round(float((ang > 82).mean() * 100), 3)}))
