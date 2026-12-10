import sys
import numpy as np, struct
R=0.05; W,H=50.0,34.0; BASE=6.0
nx,ny=int(round(W/R))+1,int(round(H/R))+1
X,Y=np.meshgrid(np.linspace(0,W,nx),np.linspace(0,H,ny))
h=np.zeros_like(X)
def box(x0,x1,y0,y1): return (X>=x0)&(X<=x1)&(Y>=y0)&(Y<=y1)
def S(m,v): h[m]=v
def MX(m,v): h[m]=np.maximum(h[m],v)
# muro: sillería dibujada muy suave
row=np.floor(Y/1.5); jw=((np.mod(Y,1.5)<0.09)|(np.mod(X+np.where(row%2==0,0,1.3),2.6)<0.09))
S(jw,-0.05)
# zócalo de cantería
S(box(0,W,0,4.4),0.5)
r2=np.floor(Y/2.2); jz=box(0,W,0,4.4)&((np.mod(Y,2.2)<0.12)|(np.mod(X+np.where(r2%2==0,0,1.7),3.4)<0.12)); S(jz,0.32)
S(box(0,W,4.2,4.4),0.6)
bays=[6.0,15.5,25.0,34.5,44.0]
def grid(x0,x1,y0,y1,dx,dy,bar,v):
    m=box(x0,x1,y0,y1)&((np.mod(X-x0,dx)<bar)|(np.mod(Y-y0,dy)<bar)); S(m,v)
def scallop_frame(c,hw,y0,y1,v,r=0.26,step=0.66):
    S(box(c-hw,c+hw,y0,y1),v)
    for xx in np.arange(c-hw,c+hw+0.01,step):
        for yy in (y0,y1): MX(((X-xx)**2+(Y-yy)**2)<r*r,v)
    for yy in np.arange(y0,y1+0.01,step):
        for xx in (c-hw,c+hw): MX(((X-xx)**2+(Y-yy)**2)<r*r,v)
# ---- planta baja
for i,c in enumerate(bays):
    if i==2:
        scallop_frame(c,3.6,0.3,15.0,0.35)
        S(box(c-2.9,c+2.9,0.3,14.6),0.6)                 # marco de madera
        S(box(c-2.5,c+2.5,0.3,12.6),-0.4)                # hoja
        for k in range(7):
            for q in range(4):
                cx=c-1.875+q*1.25; cy=1.0+k*1.65
                S(box(cx-0.45,cx+0.45,cy,cy+1.3),-0.12)  # cuarterones
                MX(((X-cx)**2+(Y-cy-0.65)**2)<0.16**2,0.05)   # clavo
        S(box(c-0.08,c+0.08,0.3,12.6),-0.5)              # junta de las dos hojas
        S(box(c-2.5,c+2.5,12.8,14.4),-0.6)               # montante con reja
        bars=box(c-2.5,c+2.5,12.8,14.4)&(np.mod(X-c,0.55)<0.15); S(bars,-0.1)
    else:
        hw=2.7 if i!=4 else 3.0
        S(box(c-hw,c+hw,5.0,14.0),0.45)                  # marco de madera
        S(box(c-hw+0.35,c+hw-0.35,5.4,7.9),-0.25)        # cuarterones bajos
        for q in (-1,1): S(box(c+q*(hw-0.35)/2-0.9,c+q*(hw-0.35)/2+0.9,5.75,7.55),0.1)
        S(box(c-hw+0.35,c+hw-0.35,8.3,13.6),-0.55)       # celosía
        grid(c-hw+0.35,c+hw-0.35,8.3,13.6,0.72,0.72,0.17,-0.05)
        S(box(c-hw,c+hw,7.9,8.3),0.45)
# placa junto a la puerta
S(box(29.2,31.4,8.6,10.0),0.35); S(box(29.45,31.15,8.85,9.75),0.15)
# ---- imposta
S(box(0,W,15.0,15.8),0.5)
zz=box(0,W,14.5,15.0)&((Y-14.5)>np.abs(np.mod(X,0.7)-0.35)*1.4-0.0); S(zz,0.35)
# ---- planta alta
bw={0:3.6,1:3.6,2:3.8,3:3.8,4:4.3}
for i,c in enumerate(bays):
    big=(i==4); hwT=3.3+(0.3 if big else 0); hwF=2.5+(0.3 if big else 0); top=24.8 if i!=2 else 23.4
    scallop_frame(c,hwT,16.6,top+0.6,0.3)
    if i!=2:
        cr=(Y>top+0.6)&(Y<top+0.6+0.75*np.sqrt(np.clip(1-((X-c)/1.6)**2,0,1)))&(np.abs(X-c)<1.6); S(cr,0.3)
        MX(((X-c)**2+(Y-(top+1.1))**2)<0.25**2,0.45)
    S(box(c-hwF,c+hwF,17.4,top),0.55)
    S(box(c-hwF+0.35,c+hwF-0.35,17.6,top-0.35),-0.45)
    S(box(c-0.1,c+0.1,17.6,top-0.35),0.2)                # mainel
    g0=top-3.0
    grid(c-hwF+0.35,c+hwF-0.35,g0,top-0.35,0.62,0.7,0.14,0.0)   # cuarterones acristalados
    S(box(c-hwF+0.35,c+hwF-0.35,g0-0.25,g0),0.2)
    for q in (-1,1):
        px=c+q*(hwF/2); S(box(px-0.75,px+0.75,18.0,g0-0.6),-0.15)
    # balcón: plataforma con canes
    b=bw[i]
    S(box(c-b,c+b,16.5,17.8),1.9)
    S(box(c-b+0.2,c+b-0.2,15.9,16.5),1.3)
    teeth=box(c-b+0.2,c+b-0.2,15.6,16.5)&(np.mod(X-c,1.0)<0.45); S(teeth,1.85)
    # reja de forja
    rail=box(c-b,c+b,17.8,20.9)
    bars=rail&(np.mod(X-c+0.1,1.0)<0.2); MX(bars,1.5)
    for xx in np.arange(c-b+0.5,c+b-0.3,1.0):
        for yy,rr in ((19.35,0.42),(18.45,0.25),(20.25,0.25)):
            d=np.sqrt((X-xx)**2+(Y-yy)**2); MX((d<rr)&(d>rr-0.17),1.5)
    S(box(c-b,c+b,17.8,18.1),1.7); S(box(c-b,c+b,20.6,20.95),1.75)
    for xx in (c-b,c+b): S(box(xx-0.15,xx+0.15,17.8,21.1),1.75)
    # macetas con geranios
    for f in np.arange(c-b+0.7,c+b-0.5,1.25):
        MX(((X-f)**2/0.36**2+(Y-21.35)**2/0.42**2)<1,1.8)
        for dx,dy in ((-0.22,21.95),(0.22,21.95),(0,22.25)):
            MX(((X-f-dx)**2+(Y-dy)**2)<0.2**2,1.6)
# escudo de piedra sobre la ventana central
c=25.0
S(box(c-1.45,c+1.45,24.2,26.4),0.45); S(box(c-1.15,c+1.15,24.45,26.15),0.2)
d=((X-c)**2/0.7**2+(Y-25.15)**2/0.85**2); MX(d<1,0.6)
S((d<1)&((np.abs(X-c)<0.06)|(np.abs(Y-25.15)<0.06)),0.45)
MX(((X-c)**2+(Y-26.0)**2)<0.28**2,0.65)        # yelmo
for q in (-1,1): MX(((X-c-q*0.85)**2/0.22**2+(Y-25.4)**2/0.55**2)<1,0.5)   # lambrequines
# cornisa en zigzag bajo la galería
S(box(0,W,26.0,26.6),0.4)
zg=box(0,W,26.0,26.6)&((Y-26.0)<np.abs(np.mod(X,0.8)-0.4)*1.4); S(zg,0.2)
# ---- galería de madera
S(box(0,W,26.6,28.6),1.2)
tx=box(0,W,26.6,28.6)&(np.mod(X,1.1)<0.55)
S(tx,np.clip(1.25+(Y[tx]-26.6)*0.6,1.25,2.3)) if False else None
h[tx]=np.clip(1.25+(Y[tx]-26.6)*0.6,1.25,2.3)
S(box(0,W,26.6,26.9),1.2)
S(box(0,W,28.6,29.3),2.4)                                  # viga / piso
S(box(0,W,29.3,30.7),2.2)                                  # antepecho tallado
for xx in np.arange(0.5,W-1.5,2.2):
    S(box(xx,xx+1.8,29.5,30.5),1.9); S(box(xx+0.35,xx+1.45,29.7,30.3),2.1)
S(box(0,W,30.7,31.0),2.4)
S(box(0,W,31.0,32.7),0.8)                                  # sombra del interior
for xx in np.arange(0.35,W,0.75):
    S(box(xx-0.14,xx+0.14,31.0,32.7),2.15)
    MX(((X-xx)**2/0.24**2+(Y-31.85)**2/0.38**2)<1,2.2)      # balaustre torneado
S(box(0,W,32.7,33.1),2.4)
for xx in np.arange(0.45,W,6.2): S(box(xx-0.35,xx+0.35,30.7,33.1),2.4)   # pies derechos
S(box(0,W,33.1,34.0),2.35); S(box(0,W,33.1,34.0)&(np.mod(X,0.5)<0.12),2.15)  # alero de teja
h=np.clip(h,-0.6,2.4)
Z=BASE+h; Z[:,0]=Z[:,-1]=Z[0,:]=Z[-1,:]=BASE
np.save('/tmp/b2.npy',Z)
idx=np.arange(nx*ny).reshape(ny,nx); off=nx*ny
P=np.vstack([np.stack([X.ravel(),Y.ravel(),Z.ravel()],1),np.stack([X.ravel(),Y.ravel(),np.zeros(nx*ny)],1)])
a=idx[:-1,:-1].ravel();b=idx[:-1,1:].ravel();c_=idx[1:,1:].ravel();d_=idx[1:,:-1].ravel()
F=[np.stack([a,b,c_],1),np.stack([a,c_,d_],1),np.stack([a+off,c_+off,b+off],1),np.stack([a+off,d_+off,c_+off],1)]
def side(e): e0,e1=e[:-1],e[1:]; return [np.stack([e0,e0+off,e1+off],1),np.stack([e0,e1+off,e1],1)]
F+=side(idx[0,:])+side(idx[:,-1])+side(idx[-1,::-1])+side(idx[::-1,0]); F=np.vstack(F)
t=P[F].astype(np.float32); n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
rec=np.zeros(len(F),dtype=[('n','<f4',3),('v','<f4',(3,3)),('a','<u2')]); rec['n']=n; rec['v']=t
with open(sys.argv[1],'wb') as f:
    f.write(b'Casa de los Balcones (La Orotava) - fachada en relieve'.ljust(80,b' ')); f.write(struct.pack('<I',len(F))); f.write(rec.tobytes())
# render
gy,gx=np.gradient(Z,R); L=np.array([-0.5,0.6,0.62]);L/=np.linalg.norm(L)
nn=np.dstack([-gx,-gy,np.ones_like(Z)]);nn/=np.linalg.norm(nn,axis=2,keepdims=True)
s=np.clip(nn@L,0,1)*0.7+0.3
from PIL import Image
rgb=np.clip(np.array([0x6a,0x3e,0x24])/255*s[...,None]*1.55,0,1)
Image.fromarray((rgb*255).astype(np.uint8)).transpose(Image.FLIP_TOP_BOTTOM).save(sys.argv[2])
print(len(F))
