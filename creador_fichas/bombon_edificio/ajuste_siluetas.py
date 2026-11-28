"""Ajuste del Roque Nublo a las 4 vistas fotográficas de la roca (casco visual).
Para cada foto se estimó la cámara (acimut, elevación, escala) por máximo IoU con la silueta del modelo.
Aquí, nivel a nivel (cada 0,5 m) en los 42 m superiores del roque:
 - se QUITA el material que en alguna vista cae fuera de la silueta de la foto (tolerancia 1 px ≈ 0,3 m);
 - se AÑADE, hasta 2 m alrededor del roque, el material que cae dentro de las 4 siluetas a la vez.
El resultado sigue siendo una superficie de alturas (sin contrasalidas)."""
import math, json
import numpy as np, cv2

L = 42.0                                   # metros superiores del roque que cubren las fotos


def _proy(Pxyz, a, e):
    d = np.array([math.cos(a), math.sin(a)]); r = np.array([math.sin(a), -math.cos(a)])
    u = Pxyz[:, :2] @ r; dep = Pxyz[:, :2] @ d
    v = Pxyz[:, 2] * math.cos(e) + dep * math.sin(e)
    return u, v


def ajustar(X, Y, h_fin, mascara_nublo, siluetas, fit, paso=0.5, crecer=2.0):
    ztop = float(h_fin[mascara_nublo].max())
    yy, xx = np.nonzero(mascara_nublo)
    cx0, cy0 = X[yy, xx].mean(), Y[yy, xx].mean()
    # nube del modelo original (para reproducir los desplazamientos usados en el encaje)
    pts = []
    PH = h_fin[yy, xx]
    for z in np.arange(ztop - 60, ztop + 0.01, 0.75):
        k = PH >= z
        pts.append(np.c_[X[yy, xx][k] - cx0, Y[yy, xx][k] - cy0, np.full(k.sum(), z - ztop)])
    P0 = np.vstack(pts)
    vistas = []
    for k, sil in enumerate(siluetas):
        _, a, e, s = fit[str(k)]; a, e = math.radians(a), math.radians(e)
        u, v = _proy(P0[P0[:, 2] > -L - 25], a, e)
        rmin = (-v * s).min()
        ys = np.nonzero(sil.any(1))[0]; top = ys[0]; Hc = int(L * s * math.cos(e))
        crop = sil[top:top + Hc]; cxp = float(np.mean(np.nonzero(crop)[1]))
        # centroide horizontal del modelo dentro del recorte (como en el encaje)
        uc, vc = _proy(P0, a, e); rows = -vc * s - rmin
        cm = float(np.mean(uc[rows < Hc] * s + 150))
        vistas.append(dict(a=a, e=e, s=s, rmin=rmin, top=top, Hc=Hc, cm=cm, cxp=cxp,
                           dentro=cv2.dilate(sil, np.ones((5, 5), np.uint8)) > 0, sil=sil > 0))
    zona = cv2.dilate(mascara_nublo.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(2 * crecer / paso) + 1,) * 2)) > 0
    jj, ii = np.nonzero(zona)
    cxs, cys = X[jj, ii] - cx0, Y[jj, ii] - cy0
    z_corte = ztop - L
    niveles = np.arange(z_corte, ztop + 3.0, paso)
    occ = np.zeros((len(niveles), len(jj)), bool)
    hz = h_fin[jj, ii]
    kgrow = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(2 * crecer / paso) + 1,) * 2)
    for n_, z in enumerate(niveles):
        orig = np.zeros_like(h_fin, np.uint8); orig[jj, ii] = hz >= z
        cand_grow = (cv2.dilate(orig, kgrow) > 0)[jj, ii]
        Pz = np.c_[cxs, cys, np.full(len(jj), z - ztop)]
        en_todas = np.ones(len(jj), bool); fuera_alguna = np.zeros(len(jj), bool)
        for V in vistas:
            u, v = _proy(Pz, V['a'], V['e'])
            row = np.round(-v * V['s'] - V['rmin'] + V['top']).astype(int)
            col = np.round(u * V['s'] + 150 - V['cm'] + V['cxp']).astype(int)
            valid = (row >= V['top']) & (row < V['top'] + V['Hc']) & (col >= 0) & (col < V['sil'].shape[1]) & (row < V['sil'].shape[0])
            rr, cc = np.clip(row, 0, V['sil'].shape[0] - 1), np.clip(col, 0, V['sil'].shape[1] - 1)
            ins = V['sil'][rr, cc]; ins_tol = V['dentro'][rr, cc]
            above = row < V['top']                      # por encima de la silueta: fuera
            en_todas &= np.where(valid, ins, ~above)
            fuera_alguna |= np.where(valid, ~ins_tol, above)
        occ[n_] = ((hz >= z) & ~fuera_alguna) | (cand_grow & en_todas)
    # altura nueva: tope del tramo ocupado continuo desde el nivel de corte
    cont = np.cumprod(occ, axis=0).astype(bool)
    top_idx = cont.sum(0)                               # nº de niveles ocupados seguidos
    h_new_z = np.where(top_idx > 0, z_corte + (top_idx - 1) * paso + paso, np.minimum(hz, z_corte))
    h_new = h_fin.copy()
    sel = hz >= z_corte - 1e-6
    h_new[jj[sel], ii[sel]] = h_new_z[sel]
    grow = (hz < z_corte) & (top_idx > 0)
    h_new[jj[grow], ii[grow]] = h_new_z[grow]
    # suavizado ligero de la nueva superficie solo dentro de la zona del roque (quita el escalonado de 0,5 m)
    sm = cv2.GaussianBlur(h_new.astype(np.float32), (0, 0), 0.6)
    h_new = np.where(zona, np.maximum(np.minimum(sm, h_new + 0.3), h_new - 0.3), h_new)
    cambio = (h_new - h_fin)[zona]
    info = dict(quitado_m3=float(-cambio[cambio < 0].sum() * paso * paso), anadido_m3=float(cambio[cambio > 0].sum() * paso * paso),
                cima=float(h_new[zona].max()))
    return h_new, info
