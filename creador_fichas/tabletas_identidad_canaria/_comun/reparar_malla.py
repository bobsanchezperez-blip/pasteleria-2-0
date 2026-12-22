import sys, trimesh, numpy as np, mapbox_earcut as earcut
s = trimesh.load(sys.argv[1])
for it in range(5):
    e = np.sort(s.edges, axis=1); u, inv, c = np.unique(e, axis=0, return_inverse=True, return_counts=True)
    bad = np.where(c[inv] > 2)[0]
    if len(bad) == 0: break
    fb = np.unique(s.edges_face[bad])
    ring = set(fb.tolist())
    for _ in range(2):                                   # agranda un poco la zona a rehacer
        adj = s.face_adjacency[np.isin(s.face_adjacency, list(ring)).any(1)].ravel(); ring |= set(adj.tolist())
    keep = np.ones(len(s.faces), bool); keep[list(ring)] = False
    s = trimesh.Trimesh(s.vertices, s.faces[keep], process=False)
    # rellena cada agujero proyectando en XY (la cara superior es un mapa de alturas)
    e = np.sort(s.edges, axis=1); u, c = np.unique(e, axis=0, return_counts=True)
    ed = s.edges[np.isin(np.sort(s.edges, 1).view([('a', int), ('b', int)]).ravel(), u[c == 1].view([('a', int), ('b', int)]).ravel())]
    nxt = {}
    for a, b in ed: nxt.setdefault(int(a), []).append(int(b))
    seen = set(); newf = []
    for a0 in list(nxt):
        if a0 in seen: continue
        loop = [a0]; seen.add(a0); cur = a0; ok = True
        while True:
            nb = [n for n in nxt.get(cur, []) if n not in seen or n == a0]
            if not nb: ok = False; break
            n_ = nb[0]
            if n_ == a0: break
            loop.append(n_); seen.add(n_); cur = n_
        if not ok or len(loop) < 3: continue
        P = s.vertices[loop]
        if P[:, 2].max() < 1e-6: continue                      # no tocar el fondo
        tri = earcut.triangulate_float64(P[:, :2], np.array([len(loop)], dtype=np.uint32)).reshape(-1, 3)
        newf.append(np.array(loop)[tri][:, ::-1])
    if newf: s = trimesh.Trimesh(s.vertices, np.vstack([s.faces] + newf), process=True)
    trimesh.repair.fix_normals(s)
    print(it, len(bad), s.is_watertight, s.is_winding_consistent)
print('final', s.is_watertight, s.is_winding_consistent, round(s.volume / 1000 * 1.3, 2), len(s.faces))
s.export(sys.argv[2])
