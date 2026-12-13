import numpy as np, trimesh, manifold3d as mf
def M(tm): return mf.Manifold(mf.Mesh(vert_properties=np.asarray(tm.vertices,np.float32),tri_verts=np.asarray(tm.faces,np.uint32)))
def T(m): me=m.to_mesh(); return trimesh.Trimesh(me.vert_properties[:,:3],me.tri_verts,process=True)
def cyl(r0,r1,h,z=0,seg=96,x=0,y=0): return mf.Manifold.cylinder(h,r0,r1,seg).translate([x,y,z])
def cube(sx,sy,sz,x=0,y=0,z=0): return mf.Manifold.cube([sx,sy,sz],True).translate([x,y,z+sz/2])
def union(L):
    out=L[0]
    for m in L[1:]: out=out+m
    return out
def peana(r=12.5,h=5.0):
    # base con zócalo, bocel y bisel superior (estilo Staunton)
    return union([cyl(r,r,0.8,0),cyl(r,r-0.3,1.2,0.8),cyl(r-0.3,r-1.0,0.4,2.0),cyl(r-1.0,r-1.0,1.6,2.4),cyl(r-1.0,r-1.6,1.0,4.0)])
def heightfield_solid(H,dx,z0=0.0,mask=None):
    """Sólido cerrado desde un campo de alturas (filas = y). H en mm, celdas de dx mm, base en z0."""
    ny,nx=H.shape; xs=(np.arange(nx)-(nx-1)/2)*dx; ys=(np.arange(ny)-(ny-1)/2)*dx
    X,Y=np.meshgrid(xs,ys); idx=np.arange(nx*ny).reshape(ny,nx); off=nx*ny
    P=np.vstack([np.stack([X.ravel(),Y.ravel(),H.ravel()],1),np.stack([X.ravel(),Y.ravel(),np.full(nx*ny,z0)],1)])
    a=idx[:-1,:-1].ravel();b=idx[:-1,1:].ravel();c=idx[1:,1:].ravel();d=idx[1:,:-1].ravel()
    F=[np.stack([a,b,c],1),np.stack([a,c,d],1),np.stack([a+off,c+off,b+off],1),np.stack([a+off,d+off,c+off],1)]
    def side(e): e0,e1=e[:-1],e[1:]; return [np.stack([e0,e0+off,e1+off],1),np.stack([e0,e1+off,e1],1)]
    F+=side(idx[0,:])+side(idx[:,-1])+side(idx[-1,::-1])+side(idx[::-1,0])
    return trimesh.Trimesh(P,np.vstack(F),process=True)
def save(m,path):
    t=T(m); t.export(path); return t
