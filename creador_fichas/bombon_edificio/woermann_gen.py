import json, math
X0, X1, Y0, Y1 = -10.45, 10.45, 12.55, 36.99      # huella de la torre (OSM, m)
PISO, ZT, NP = 3.6, 7.2, 16                          # 3,6 m entre forjados; la torre arranca sobre la planta baja retranqueada
ZTOP = ZT + NP * PISO                                # 64,8 m: cubierta (18 plantas contando las 2 bajas)
FL0, FLAIR = 50.4, 3.0                               # el «cabeceo»: desde 50,4 m la fachada +x se abre hasta 3 m

def flare(z):
    if z <= FL0: return 0.0
    t = min(1, (z - FL0) / (ZTOP - FL0)); return round(FLAIR * t * t, 2)

def rrect(x0, y0, x1, y1, r, n=5):
    r = min(r, (x1 - x0) / 2 - 0.01, (y1 - y0) / 2 - 0.01); pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n); pts.append([round(cx + r * math.cos(a), 2), round(cy + r * math.sin(a), 2)])
    return pts

R = 2.6
vol = []
# Planta baja retranqueada 1,5 m: la torre «retrocede en la base para ceder suelo al peatón»
vol.append({"nombre": "Planta baja (retranqueo)", "planta": rrect(X0 + 1.5, Y0 + 1.5, X1 - 1.5, Y1 - 1.5, 1.4), "h": ZT})
# Pabellón acristalado bajo al sur (planta baja hacia la plaza) y su marquesina
vol.append({"nombre": "Pabellón plaza", "planta": rrect(-7.5, 2.0, 7.5, Y0 + 1.6, 1.0), "h": 5.6})
vol.append({"nombre": "Marquesina", "planta": rrect(-8.6, 0.8, 8.6, Y0 + 1.6, 1.2), "z0": 5.0, "h": 5.8})
# Torre: tramo recto hasta 50,4 m y, encima, rodajas de 0,9 m que siguen el «cabeceo» del alzado de Ábalos & Herreros:
# la fachada hacia la plaza (y0, lado del pabellón) se abre en curva y la fachada opuesta (y1) se recoge en las 2 últimas plantas
BACK0, BACK = ZTOP - 2 * PISO, 1.6
def recoge(z):
    return 0.0 if z <= BACK0 else round(BACK * (z - BACK0) / (ZTOP - BACK0), 2)
def contorno(z, extra=0.0, r=R):
    return rrect(X0 - extra, Y0 - flare(z) - extra, X1 + extra, Y1 - recoge(z) + extra, r + extra)
vol.append({"nombre": "Torre", "planta": contorno(FL0), "z0": ZT, "h": FL0})
z = FL0; paso = 0.9
while z < ZTOP - 0.01:
    vol.append({"nombre": f"Cabeceo {z:.1f} m", "planta": contorno(z + paso / 2), "z0": round(z, 2), "h": round(min(z + paso + 0.06, ZTOP), 2)})
    z += paso
# Lamas (brise-soleil): una banda que sobresale 0,5 m en cada forjado
for i in range(0, NP + 1):
    zf = ZT + i * PISO
    if i == 0: continue
    if zf >= ZTOP: continue          # cubierta plana: sin lama sobresaliendo en el borde superior
    vol.append({"nombre": f"Lama {i}", "planta": contorno(zf, 0.5), "z0": round(zf - 0.5, 2), "h": round(zf + 0.5, 2)})
# Cubierta plana (sin marco ni cuarto de máquinas): la cara superior del bombón queda lisa

P = {
 "nombre": "Torre Woermann (Edificio Woermann)", "escala": 0.643,
 # planta baja retranqueada 1,5 m (la torre «retrocede en la base para ceder suelo al peatón»)
 # planta = plataforma de la plaza bajo la torre y el pabellón (de ella sale también la losa de la base)
 "planta": rrect(X0 - 1.2, 0.2, X1 + 1.2, Y1 + 1.2, 1.5),
 "muro": {"grosorPretil": 0, "alturaPretil": 0, "hundidoCubierta": 0},
 "tejado": [{"x": -12.5, "h": 0.4, "curva": "recta"}, {"x": 12.5, "h": 0.4, "curva": "recta"}],
 "elementos": [], "salientes": [],
 "base": {"tipo": "losa", "alto": 3, "margen": 0.6, "semilla": 1, "bultos": 6, "rugosidad": 0.15},
 "rebajeHuecos": 0.7, "relieveElementos": 0.4, "modo": "edificio", "planos": [],
 "textura": {"tipo": "ninguna", "paso": 1.6, "junta": 0.35, "profundidad": 0.25, "semilla": 3},
 "volumenes": vol,
}
json.dump(P, open("woermann.json", "w"), ensure_ascii=False)
print(len(vol), "volúmenes; altura", ZTOP, "m")
