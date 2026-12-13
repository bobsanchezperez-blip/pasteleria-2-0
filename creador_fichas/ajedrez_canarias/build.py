import numpy as np, trimesh, manifold3d as mf, json, cv2, sys
from lib import *
from skimage.measure import marching_cubes
OUT='/home/claude/sc/chess/stl/'; import os; os.makedirs(OUT,exist_ok=True)
FP=json.load(open('footprints.json'))
SPEC={'rey':dict(R=12.5,disk=22,H=60),'dama':dict(R=12.5,disk=22,H=55),'alfil':dict(R=11,disk=18,H=50),
      'caballo':dict(R=11,disk=19,H=44),'torre':dict(R=11,disk=20,H=36),'peon':dict(R=9,disk=15,H=30)}
def soporte(kind,model_h):
    s=SPEC[kind]; R=s['R']; pe=peana(R, 5.0 if kind!='peon' else 4.2); zp=5.0 if kind!='peon' else 4.2
    rd=s['disk']/2; td=1.6
    stem=float(np.clip(s['H']-zp-td-model_h,2.0,{'rey':26,'dama':20,'alfil':8,'caballo':12,'torre':3,'peon':6}[kind]))
    parts=[pe]
    rs0,rs1=R*0.52,min(R*0.36,rd*0.55)
    parts.append(cyl(rs0,rs1,stem,zp,96))
    if stem>6: parts.append(cyl(rs1+1.0,rs1+1.0,0.9,zp+stem*0.62,96)); parts.append(cyl(rs1+1.0,rs1+0.2,0.6,zp+stem*0.62+0.9,96))
    zt=zp+stem
    parts.append(cyl(rs1,rd,td*0.6,zt,96)); parts.append(cyl(rd,rd,td*0.4,zt+td*0.6,96))
    return union(parts), zt+td, stem
def ccw(pts):
    p=np.asarray(pts,np.float64); a=0.5*np.sum(p[:,0]*np.roll(p[:,1],-1)-np.roll(p[:,0],-1)*p[:,1])
    return p if a>0 else p[::-1]
def poly(pts,h,z=0):
    cs=mf.CrossSection([ccw(pts)])
    return mf.Manifold.extrude(cs,h).translate([0,0,z])
def fit_scale(pts,diam): 
    p=np.asarray(pts); c=(p.max(0)+p.min(0))/2; r=np.max(np.linalg.norm(p-c,axis=1)); return diam/2/r, c
def terrain_piece(H,cell,radius_m,diam,exag,base_extra=0.8,seg=128):
    """H: rejilla de alturas (m) centrada; recorta un cilindro de radio radius_m y escala al diámetro."""
    s=diam/2/radius_m
    up=cv2.resize(H.astype(np.float32),None,fx=4,fy=4,interpolation=cv2.INTER_CUBIC); c2=cell/4
    hmin=None
    ny,nx=up.shape; yy,xx=np.mgrid[0:ny,0:nx]; d=np.hypot((xx-(nx-1)/2)*c2,(yy-(ny-1)/2)*c2)
    hmin=up[d<=radius_m].min()
    Z=(up-hmin)*s*exag+base_extra
    Z=Z[::-1]   # fila 0 = norte -> y positivo
    hf=heightfield_solid(Z,c2*s,0.0)
    m=M(hf)^cyl(diam/2,diam/2,Z.max()+5,-1,seg)
    return m, float(Z[d[::-1]<=radius_m].max())
# ---------------------------------------------------------------- piezas
def rey_teide():
    H=np.load('teide_hm.npy'); cell=7000/47
    m,h=terrain_piece(H,cell,3200,SPEC['rey']['disk'],3.2)
    return m,h,'Teide · 28,2724 N 16,6425 O · MDT (Terrarium/SRTM) · relieve ×3,2'
def rey_nublo():
    t=trimesh.load('/mnt/user-data/uploads/pasteleria_2_0/creador_fichas/bombon_edificio/bombon_roque_nublo.stl')
    v=t.vertices; c=v[v[:,2]>22][:,:2].mean(0); t.apply_translation([-c[0],-c[1],0])
    m=M(t)^cyl(10.5,10.5,60,12.0,128); m=m.translate([0,0,-12.0]); s=SPEC['rey']['disk']/2/10.5; m=m.scale([s,s,s])
    b=m.bounding_box(); return m,b[5],'Roque Nublo · 27,9706 N 15,6119 O · modelo 3D del roque sobre el MDT05 del IGN (sin exagerar)'
def dama_catedral():
    p=np.array(FP['catedral']); (cx,cy),(w,h),ang=cv2.minAreaRect(p.astype(np.float32))
    # eje largo de la nave
    a=np.deg2rad(ang if w>h else ang+90); L=max(w,h); Wd=min(w,h)
    u=np.array([np.cos(a),np.sin(a)]); 
    if u[0]>0: u=-u        # u apunta al oeste (fachada a la plaza de Santa Ana)
    v=np.array([-u[1],u[0]])
    s,_=fit_scale(p,SPEC['dama']['disk']-1.0); ex=1.8
    loc=lambda du,dv:( (np.array([cx,cy])+u*du+v*dv) )
    def bxm(du,dv,lu,lv,z0,hz):   # caja alineada con la nave, en metros
        q=[loc(du-lu/2,dv-lv/2),loc(du+lu/2,dv-lv/2),loc(du+lu/2,dv+lv/2),loc(du-lu/2,dv+lv/2)]
        return poly(q,hz,z0)
    parts=[poly(p,18,0)]                                     # cuerpo de naves (planta real OSM)
    parts.append(bxm(0,0,L*0.92,Wd*0.42,18,6))              # nave central más alta
    fu=L/2-5.5                                              # torres en la fachada oeste
    for sv in (-1,1):
        tw=bxm(fu,sv*(Wd/2-6),10,10,0,30); parts.append(tw); parts.append(bxm(fu,sv*(Wd/2-6),11.2,11.2,30,1.5))
        c=loc(fu,sv*(Wd/2-6)); parts.append(cyl(3.8,3.8,6,31.5,8,c[0],c[1])); parts.append(cyl(4.2,4.2,0.8,37.5,8,c[0],c[1]))
        parts.append(mf.Manifold.sphere(4.0,48).scale([1,1,1.15]).translate([c[0],c[1],38.3])); parts.append(cyl(0.9,0.4,3.5,42.5,12,c[0],c[1]))
    parts.append(bxm(fu+1,0,6,Wd*0.38,0,26)); parts.append(bxm(fu+1.5,0,4,6,26,4))      # cuerpo central del imafronte
    cc=loc(-L*0.05,0)                                        # cimborrio y cúpula sobre el crucero
    parts.append(cyl(8.5,8.5,9,24,8,cc[0],cc[1])); parts.append(cyl(9.2,9.2,1,33,8,cc[0],cc[1]))
    parts.append(mf.Manifold.sphere(8.2,64).scale([1,1,1.1]).translate([cc[0],cc[1],34])); parts.append(cyl(2.0,2.0,4,42.5,8,cc[0],cc[1])); parts.append(cyl(2.2,0.4,3.5,46.5,8,cc[0],cc[1]))
    m=union(parts)
    m=m.translate([-cx,-cy,0]).scale([s,s,s*ex])
    # girar para que la fachada mire al frente (-y)
    ang_f=np.arctan2(u[1],u[0]); m=m.rotate([0,0,np.rad2deg(-np.pi/2-ang_f)])
    b=m.bounding_box(); return m,b[5],'Catedral de Santa Ana · 28,10084 N 15,41470 O · planta real de OpenStreetMap · alturas ×1,8'
def faro_maspalomas():
    p=np.array(FP['maspalomas']); c=p.mean(0); r=np.max(np.linalg.norm(p-c,axis=1))
    s=0.54
    parts=[cube(24,13,8.5,0,6.5,0), cube(25,14,0.8,0,6.5,8.5)]          # edificio de los fareros (2 plantas)
    parts.append(cube(8,4,2.5,0,6.5,9.3))
    parts.append(cyl(r,r*0.66,49,0,64)); parts.append(cyl(r*0.66+0.9,r*0.66+0.9,1.2,49,64))
    parts.append(cyl(r*0.62,r*0.62,1.6,50.2,64)); parts.append(cyl(2.6,2.6,3.2,51.8,32)); parts.append(cyl(3.0,0.6,2.6,55,32)); parts.append(mf.Manifold.sphere(0.8,24).translate([0,0,57.8]))
    m=union(parts).scale([s,s,s]); b=m.bounding_box()
    return m,b[5],'Faro de Maspalomas · 27,73509 N 15,59893 O · planta OSM del fuste (Ø 8,3 m) y altura real 56 m · proporciones reales'
def torre_concepcion():
    s=1.12; w=7.6; parts=[]; z=0
    for k,(hh,ww) in enumerate([(7.5,w),(6.0,w-0.4),(5.0,w-0.8),(4.5,w-1.2)]):
        parts.append(cube(ww,ww,hh,0,0,z)); parts.append(cube(ww+0.6,ww+0.6,0.45,0,0,z+hh)); z+=hh+0.45
    bw=w-1.6; parts.append(cube(bw,bw,4.0,0,0,z)); 
    belf=cube(bw,bw,4.0,0,0,z)
    for sx,sy in ((1,0),(0,1)):
        for sg in (-1,1):
            cut=cube(1.6 if sx==0 else 1.2, 1.6 if sy==0 else 1.2, 2.8,(sg*bw/2)*sx,(sg*bw/2)*sy,z+0.5)
            parts[-1]=parts[-1]-cut
    z+=4.0; parts.append(cube(bw+0.6,bw+0.6,0.5,0,0,z)); z+=0.5
    for sx in (-1,1):
        for sy in (-1,1): parts.append(cyl(0.45,0.2,1.4,z,12,sx*(bw/2),sy*(bw/2)))
    py=mf.Manifold.cylinder(3.6,bw/2*1.38,0.15,4).rotate([0,0,45]).translate([0,0,z]); parts.append(py); parts.append(mf.Manifold.sphere(0.55,24).translate([0,0,z+3.8]))
    m=union(parts).scale([s,s,s]); b=m.bounding_box()
    return m,b[5],'Torre de la Concepción · 28,49056 N 16,32028 O · torre de unos 28 m · proporciones reales'
def torre_conde():
    p=np.array(FP['torreconde']); c=p.mean(0); p=p-c
    s,_=fit_scale(p,SPEC['torre']['disk']-1.2); ex=1.25
    parts=[poly(p,13.2,0)]
    # cornisa volada y parapeto
    cs=mf.CrossSection([ccw(p)]).offset(0.6,mf.JoinType.Miter)
    parts.append(mf.Manifold.extrude(cs,2.6).translate([0,0,13.2]))
    # garitones (matacanes) en las esquinas
    for v in p[[0,1,4,5]] if len(p)>=6 else p:
        d=v/np.linalg.norm(v); w=v+d*0.6
        parts.append(cube(2.4,2.4,3.2,w[0],w[1],12.4))
    # aspilleras como rebajes
    m=union(parts)
    for v0,v1 in zip(p,np.roll(p,-1,0)):
        mid=(v0+v1)/2; L=np.linalg.norm(v1-v0)
        if L<4: continue
        n=np.array([v1[1]-v0[1],-(v1[0]-v0[0])])/L
        if np.dot(n,mid)<0: n=-n
        for zz in (5.0,9.0):
            hole=cube(0.6,0.6,1.6,0,0,0).rotate([0,0,np.rad2deg(np.arctan2(n[1],n[0]))]).translate([mid[0],mid[1],zz])
            m=m-hole.translate([0,0,0])
    m=m.scale([s,s,s*ex]); b=m.bounding_box()
    return m,b[5],'Torre del Conde · 28,09067 N 17,11166 O · planta real de OSM · 15 m de altura · alturas ×1,25'
def torre_caleta():
    p=np.array(FP['caleta']); c=p.mean(0); p=p-c
    s,_=fit_scale(p,SPEC['torre']['disk']-0.8); ex=1.6
    cs=mf.CrossSection([ccw(p)])
    parts=[mf.Manifold.extrude(cs,7.0,0,0,[0.93,0.93])]
    parts.append(mf.Manifold.extrude(cs.offset(0.45,mf.JoinType.Round),0.7).translate([0,0,7.0]))   # cordón
    par=mf.Manifold.extrude(cs.offset(0.1,mf.JoinType.Round),1.8).translate([0,0,7.7])-mf.Manifold.extrude(cs.offset(-1.0,mf.JoinType.Round),2.0).translate([0,0,8.0])
    parts.append(par)
    # escalera exterior hasta la puerta de la primera planta (lado sur)
    for k in range(8):
        parts.append(cube(1.8,1.6,0.55*(k+1),-6.0+k*1.0,-np.sqrt(max(1,(9.8**2-(-6.0+k)**2)))+0.2,0))
    m=union(parts)
    door=cube(1.4,2.0,2.2,1.6,-9.6,4.4); m=m-door
    m=m.scale([s,s,s*ex]); b=m.bounding_box()
    return m,b[5],'Castillo de Caleta de Fuste (Torre de San Buenaventura) · 28,39348 N 13,85526 O · planta circular real de OSM (Ø 19,4 m) · alturas ×1,6'
def peon_timanfaya():
    H=np.load('tim_dem.npy'); m,h=terrain_piece(H,900/31,430,SPEC['peon']['disk'],3.6)
    return m,h,'Volcán de Timanfaya · 28,99499 N 13,77347 O · MDT (Terrarium) · relieve ×3,6'
def peon_agando():
    H=np.load('agando_dem.npy').copy(); n=H.shape[0]; cell=700/31
    yy,xx=np.mgrid[0:n,0:n]; d=np.hypot((xx-(n-1)/2)*cell,(yy-(n-1)/2)*cell)
    ang=np.arctan2(yy-(n-1)/2,xx-(n-1)/2)
    rr=78+8*np.sin(ang*5)+5*np.sin(ang*9+1)      # sección facetada del pitón
    pit=np.where(d<rr,1250-((d/rr)**2.2)*28,0); flank=np.where((d>=rr)&(d<rr+40),1250-40-(d-rr)*3.2,0)
    H=np.maximum(H,np.maximum(pit,flank))
    m,h=terrain_piece(H,cell,330,SPEC['peon']['disk'],2.1)
    return m,h,'Roque de Agando · 28,10528 N 17,21361 O · ladera del MDT y pitón modelado (cima 1.250 m) · relieve ×2,1'
# ---- formas orgánicas por campo de distancias
def sdf_mesh(fn,bounds,res=0.18,close=0):
    (x0,y0,z0),(x1,y1,z1)=bounds
    xs=np.arange(x0,x1,res); ys=np.arange(y0,y1,res); zs=np.arange(z0,z1,res)
    X,Y,Z=np.meshgrid(xs,ys,zs,indexing='ij'); F=fn(X,Y,Z)
    if close:
        from scipy import ndimage as nd
        B=nd.binary_closing(F<0,structure=nd.generate_binary_structure(3,1),iterations=close)
        B=nd.binary_fill_holes(B); D=nd.distance_transform_edt(~B)-nd.distance_transform_edt(B); F=nd.gaussian_filter(D.astype(np.float32),0.8)
    F[0,:,:]=F[-1,:,:]=F[:,0,:]=F[:,-1,:]=F[:,:,0]=F[:,:,-1]=1
    v,f,_,_=marching_cubes(F,0.0,spacing=(res,res,res)); v+= [x0,y0,z0]
    t=trimesh.Trimesh(v,f[:,::-1]); t.fix_normals(); return t
def smin(a,b,k): h=np.clip(0.5+0.5*(b-a)/k,0,1); return b*(1-h)+a*h-k*h*(1-h)
def capsule(X,Y,Z,a,b,ra,rb):
    a=np.array(a);b=np.array(b); ba=b-a; P=np.stack([X-a[0],Y-a[1],Z-a[2]],-1)
    t=np.clip((P@ba)/(ba@ba),0,1); q=P-t[...,None]*ba; return np.linalg.norm(q,axis=-1)-(ra+(rb-ra)*t)
def ellip(X,Y,Z,c,r):
    return (np.sqrt(((X-c[0])/r[0])**2+((Y-c[1])/r[1])**2+((Z-c[2])/r[2])**2)-1)*min(r)
def dama_drago():
    # Drago Milenario: unos 18 m de alto, tronco de ~20 m de perímetro en la base, copa en sombrilla
    rng=np.random.default_rng(7); caps=[]
    caps.append(((0,0,0),(0,0,6.5),3.6,2.6))
    tips=[]
    def grow(p,d,L,r,lev):
        q=np.array(p)+np.array(d)*L; caps.append((tuple(p),tuple(q),r,r*0.78))
        if lev==0: tips.append(q); return
        for k in range(3):
            th=rng.uniform(0,2*np.pi); tilt=rng.uniform(0.35,0.65) if lev>1 else rng.uniform(0.25,0.5)
            nd=np.array(d)*np.cos(tilt)+np.array([np.cos(th),np.sin(th),0])*np.sin(tilt); nd/=np.linalg.norm(nd)
            grow(q,nd,L*0.78,r*0.72,lev-1)
    for k in range(5):
        th=k*2*np.pi/5+0.3; d=np.array([np.cos(th)*0.55,np.sin(th)*0.55,0.83]); d/=np.linalg.norm(d)
        grow((0,0,6.0),d,2.9,1.45,3)
    def fn(X,Y,Z):
        F=np.full(X.shape,1e3)
        for a,b,ra,rb in caps: F=smin(F,capsule(X,Y,Z,a,b,ra,rb),0.6)
        for t in tips: F=smin(F,ellip(X,Y,Z,(t[0],t[1],t[2]+0.5),(2.0,2.0,1.3)),0.9)
        F=smin(F,ellip(X,Y,Z,(0,0,-0.2),(4.8,4.8,1.2)),0.8)     # raíces
        return F
    t=sdf_mesh(fn,((-11,-11,-1.4),(11,11,20)),0.14,close=4)
    t.apply_translation([0,0,-t.bounds[0][2]]); xy=np.abs(t.vertices[:,:2]).max(); s=(SPEC['dama']['disk']/2-0.4)/max(np.linalg.norm(t.vertices[:,:2],axis=1).max(),1)
    t.apply_scale(s); m=M(t); b=m.bounding_box()
    return m,b[5],'Drago Milenario · 28,3676 N 16,7226 O · árbol de unos 18 m · proporciones reales'
def caballo_sabina():
    # Sabina de El Hierro (El Sabinar): tronco retorcido y copa tumbada por el viento del NE
    caps=[((0,0,0),(1.2,0,2.2),1.5,1.15),((1.2,0,2.2),(2.8,0.2,3.6),1.15,0.95),((2.8,0.2,3.6),(1.0,0.3,4.6),0.95,0.8)]
    blobs=[((-1.5,0.3,4.7),(3.8,2.6,1.5)),((-4.4,0.0,4.3),(3.0,2.2,1.3)),((-6.6,-0.2,3.6),(2.2,1.8,1.1)),((1.2,0.3,5.0),(2.4,2.2,1.3)),((-3.0,0.9,5.4),(2.4,1.8,1.1))]
    def fn(X,Y,Z):
        F=np.full(X.shape,1e3)
        for a,b,ra,rb in caps: F=smin(F,capsule(X,Y,Z,a,b,ra,rb),0.5)
        for c,r in blobs: F=smin(F,ellip(X,Y,Z,c,r),0.7)
        F=smin(F,ellip(X,Y,Z,(0.5,0,-0.1),(2.2,2.0,0.6)),0.6)
        n=0.18*np.sin(X*3.1+Y*2.3)*np.sin(Z*2.7+X); return F+n*(Z>3.0)
    t=sdf_mesh(fn,((-9.5,-4,-1),(5,4,7)),0.08)
    t.apply_translation([0,0,-t.bounds[0][2]]); c=(t.bounds[0][:2]+t.bounds[1][:2])/2; t.apply_translation([-c[0],-c[1],0])
    s=(SPEC['caballo']['disk']/2-0.3)/np.linalg.norm(t.vertices[:,:2],axis=1).max(); t.apply_scale(s)
    m=M(t); b=m.bounding_box()
    return m,b[5],'Sabina de El Hierro · 27,7496 N 18,1219 O · sabina tumbada por el viento · proporciones reales'
def caballo_dromedario():
    # Dromedario echado (Echadero de los Camellos, Timanfaya): cuerpo largo, una joroba, cuello largo hacia delante y cabeza horizontal
    def fn(X,Y,Z):
        F=ellip(X,Y,Z,(1.2,0,2.3),(5.6,2.5,2.4))                                   # cuerpo echado
        F=smin(F,ellip(X,Y,Z,(1.6,0,4.9),(2.6,1.7,1.7)),1.2)                       # joroba
        F=smin(F,capsule(X,Y,Z,(-3.2,0,3.0),(-5.2,0,6.0),1.55,1.15),1.0)           # base del cuello hacia delante
        F=smin(F,capsule(X,Y,Z,(-5.2,0,6.0),(-5.6,0,9.6),1.15,0.95),0.8)           # cuello que sube
        F=smin(F,capsule(X,Y,Z,(-5.5,0,9.9),(-8.4,0,9.4),1.05,0.7),0.6)            # cabeza horizontal
        F=smin(F,ellip(X,Y,Z,(-8.6,0,9.1),(0.85,0.7,0.75)),0.35)                   # hocico
        for sy in (-1,1):
            F=smin(F,ellip(X,Y,Z,(-5.2,sy*0.65,10.9),(0.3,0.2,0.45)),0.12)         # orejas
            F=smin(F,capsule(X,Y,Z,(-2.2,sy*1.4,0.8),(2.8,sy*1.6,0.8),0.8,0.8),1.2)   # patas plegadas
        F=smin(F,capsule(X,Y,Z,(6.2,0,3.0),(6.9,0,2.0),0.45,0.35),0.4)             # cola
        return np.maximum(F,0.15-Z)
    t=sdf_mesh(fn,((-10.5,-4,-0.4),(8.5,4,12.5)),0.09,close=5)
    t.apply_translation([0,0,-t.bounds[0][2]]); c=(t.bounds[0][:2]+t.bounds[1][:2])/2; t.apply_translation([-c[0],-c[1],0])
    s=(SPEC['caballo']['disk']/2-0.2)/np.linalg.norm(t.vertices[:,:2],axis=1).max(); t.apply_scale(s)
    m=M(t); b=m.bounding_box()
    return m,b[5],'Dromedario · Echadero de los Camellos, Timanfaya · 29,0039 N 13,7914 O · animal echado, proporciones reales'
PIECES={'blancas':[('rey','roque_nublo',rey_nublo),('dama','catedral_santa_ana',dama_catedral),('alfil','faro_maspalomas',faro_maspalomas),('caballo','dromedario_timanfaya',caballo_dromedario),('torre','castillo_caleta_fuste',torre_caleta),('peon','volcan_timanfaya',peon_timanfaya)],
        'negras':[('rey','teide',rey_teide),('dama','drago_milenario',dama_drago),('alfil','torre_concepcion',torre_concepcion),('caballo','sabina_el_hierro',caballo_sabina),('torre','torre_del_conde',torre_conde),('peon','roque_agando',peon_agando)]}
def build(side,kind,name,fn):
    m,h,info=fn(); b=m.bounding_box(); m=m.translate([0,0,-b[2]]); h=b[5]-b[2]
    sop,ztop,stem=soporte(kind,h)
    piece=sop+m.translate([0,0,ztop-0.05])
    t=T(piece); fn_out=f'{OUT}{side}_{kind}_{name}.stl'; t.export(fn_out)
    return dict(side=side,kind=kind,name=name,info=info,alto=round(float(t.extents[2]),1),ancho=round(float(max(t.extents[:2])),1),
                vol=round(float(t.volume)/1000,2),g=round(float(t.volume)/1000*1.3,1),watertight=bool(t.is_watertight),genus=int(piece.genus()),stem=round(stem,1),file=fn_out)
if __name__=='__main__':
    sel=sys.argv[1:]; res=[]
    for side,L in PIECES.items():
        for kind,name,fn in L:
            if sel and name not in sel: continue
            r=build(side,kind,name,fn); print(r); res.append(r)
    if not sel: json.dump(res,open('piezas.json','w'),ensure_ascii=False,indent=1)
