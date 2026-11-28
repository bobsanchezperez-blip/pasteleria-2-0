"""Suelda vértices casi coincidentes (tolerancia 1e-4 mm) para que la malla pase la revisión del taller."""
import sys, numpy as np, trimesh, manifold3d as m3d
t = trimesh.load(sys.argv[1], process=False)
v = np.asarray(t.vertices); f = np.asarray(t.faces)
q = np.round(v / 2e-4).astype(np.int64)
_, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
v2 = v[first]; f2 = inv.ravel()[f]
ok = (f2[:, 0] != f2[:, 1]) & (f2[:, 1] != f2[:, 2]) & (f2[:, 0] != f2[:, 2])
f2 = f2[ok]
f2 = np.unique(np.sort(f2, axis=1), axis=0, return_index=True)[1]
f2 = (inv.ravel()[f])[ok][np.sort(f2)]
m = m3d.Manifold(m3d.Mesh(vert_properties=v2.astype(np.float32), tri_verts=f2.astype(np.uint32)))
print('estado', m.status(), 'genus', m.genus(), 'vol', round(m.volume(), 1))
mm = m.to_mesh(); out = trimesh.Trimesh(np.array(mm.vert_properties)[:, :3], np.array(mm.tri_verts), process=False)
out.export(sys.argv[2])
