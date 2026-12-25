import numpy as np, cv2
d = np.load('campos.npz'); Z = d['Z'].astype(np.float32); R = float(d['res'])
Hh, Ww = Z.shape
W, D, RIM, CELL, GW = 157.0, 80.5, 2.0, 25.5, 1.6
half = GW / 2 + 1.15
Hl = Z.copy()
for k in range(1, 6):                      # ranuras verticales: interpolar en X a través de la ranura
    xc = (RIM + k * CELL) / R; a, b = int(xc - half / R) - 1, int(xc + half / R) + 2
    t = np.linspace(0, 1, b - a)[None, :]
    Hl[:, a:b] = Hl[:, [a]] * (1 - t) + Hl[:, [b]] * t
for k in range(1, 3):
    yc = (RIM + k * CELL) / R; a, b = int(yc - half / R) - 1, int(yc + half / R) + 2
    t = np.linspace(0, 1, b - a)[:, None]
    Hl[a:b, :] = Hl[[a], :] * (1 - t) + Hl[[b], :] * t
m = int(3.2 / R)
Hl = Hl[m:-m, m:-m]; Zc = Z[m:-m, m:-m]
hp = Hl - cv2.GaussianBlur(Hl, (0, 0), 1.5 / R)
low = cv2.GaussianBlur(Hl, (0, 0), 4.0 / R)
med = np.median(low)
S = (hp > 0.45) & (low > med - 0.25)
V = (hp > 0.22) & (low <= med - 0.25)
S = cv2.morphologyEx(S.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
V = cv2.morphologyEx(V.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)) > 0
np.savez_compressed('campos2.npz', H=Hl, V=V, S=S, Z=Z, res=R, m=m)
vis = np.zeros(Hl.shape + (3,), np.uint8); vis[S] = (200, 200, 200); vis[V] = (0, 200, 0)
cv2.imwrite('masks.jpg', cv2.resize(vis, (1100, 540)))
