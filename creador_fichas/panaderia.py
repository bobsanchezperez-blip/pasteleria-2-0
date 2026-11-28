"""Panadería: fichas de pan en porcentaje panadero, calculadora y plan de fermentación.

- Las fórmulas se guardan en fichas/panes.json (semilla incluida: propuestas propias de ensayo).
- calcular(): escala por piezas y merma, separa prefermento y masa final, convierte la levadura,
  calcula la temperatura del agua para la temperatura de masa deseada (TMD) y el horario del día.
- Todo en gramos, °C y minutos. Los porcentajes son sobre el total de harina (100 %).

Bibliografía de referencia (consultada, no copiada): Myhrvold y Migoya, Modernist Bread (The Cooking Lab, 2017);
Calvel, Le goût du pain (1990); Hamelman, Bread (2.ª ed., 2013); Suas, Advanced Bread and Pastry (2008).
"""
from __future__ import annotations

import json
import os
import re
import threading
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "fichas" / "panes.json"
SOURCES = ROOT.parent / "fichas" / "fuentes_panaderia.json"
LOCK = threading.Lock()
ID = re.compile(r"PAN-\d{2,3}")
PREFERMENTOS = ("ninguno", "poolish", "biga", "masa madre")
LEVADURAS = ("fresca", "seca activa", "instantánea", "ninguna")
# Equivalencias habituales respecto a la levadura fresca (prensada)
EQUIV = {"fresca": 1.0, "seca activa": 0.5, "instantánea": 1 / 3}
ALERGENOS = ("gluten", "huevo", "leche", "sésamo", "soja", "frutos de cáscara", "mostaza", "altramuces")
BIBLIOGRAFIA = [
    "Myhrvold, N. y Migoya, F. Modernist Bread, vols. 2–6. The Cooking Lab, 2017.",
    "Calvel, R. Le goût du pain. Éditions Jérôme Villette, 1990.",
    "Hamelman, J. Bread: A Baker's Book of Techniques and Recipes, 2.ª ed. Wiley, 2013.",
    "Suas, M. Advanced Bread and Pastry. Delmar Cengage, 2008.",
]


def _pan(pid, nombre, tipo, nivel, desc, harinas, agua, sal, lev, pref, extras, alerg, pieza, piezas, proceso):
    return {"id": pid, "nombre": nombre, "tipo": tipo, "nivel": nivel, "descripcion": desc, "estado": "ensayo",
            "harinas": [{"nombre": n, "pct": p} for n, p in harinas], "agua_pct": agua, "sal_pct": sal,
            "levadura": {"tipo": lev[0], "pct": lev[1]}, "prefermento": pref,
            "extras": [{"nombre": n, "pct": p, "liquido": liq} for n, p, liq in extras],
            "alergenos": alerg, "pieza_g": pieza, "piezas": piezas, "proceso": proceso}


def _proc(tmd, auto, amasado, bloque, pliegues, division, reposo, formado, final, greñado, horno, interna, frio=None, notas=""):
    return {"tmd": tmd, "autolisis_min": auto, "amasado": amasado, "bloque_min": bloque, "pliegues": pliegues,
            "division": division, "reposo_min": reposo, "formado": formado, "final_min": final, "greñado": greñado,
            "horno": horno, "interna": interna, "frio_h": frio, "notas": notas}


SEED = [
    _pan("PAN-01", "Baguette de poolish", "Barra", "Intermedio",
         "Barra fina de corteza crujiente y miga alveolada; el poolish aporta aroma y extensibilidad.",
         [("Harina de trigo T65", 100)], 68, 2.0, ("fresca", 0.5),
         {"tipo": "poolish", "harina_pct": 30, "hidratacion": 100, "levadura_pct": 0.1, "maduracion": "12–16 h a 18–20 °C"},
         [], ["gluten"], 350, 6,
         _proc([24, 25], 20, "Velocidad lenta 4 min y media 3–4 min, hasta velo fino", [90, 105], 1,
               "Divide en piezas de 350 g", 20, "Preforma en cilindro y forma barras de 50–55 cm con tensión",
               [45, 60], "5–7 cortes solapados, cuchilla a unos 30°", {"temp": 250, "vapor": True, "min": [22, 25]}, [96, 98],
               notas="Fermenta las barras sobre lino enharinado.")),
    _pan("PAN-02", "Pan de campo de masa madre", "Hogaza", "Avanzado",
         "Hogaza rústica con algo de integral y centeno, fermentación lenta y retardo en frío.",
         [("Harina panificable", 85), ("Harina integral de trigo", 10), ("Harina de centeno", 5)], 75, 2.1, ("ninguna", 0),
         {"tipo": "masa madre", "harina_pct": 20, "hidratacion": 100, "levadura_pct": 0, "inoculo_pct": 20,
          "maduracion": "4–6 h a 26 °C (masa madre en su punto)"},
         [], ["gluten"], 900, 2,
         _proc([25, 26], 45, "Mezcla lenta 5 min y media 3 min; masa todavía algo pegajosa", [210, 240], 3,
               "Divide en piezas de 900 g", 30, "Forma hogaza redonda u ovalada y pon en banneton",
               [30, 60], "Un corte largo en oreja o cuadrícula", {"temp": 245, "temp_final": 230, "vapor": True, "min": [40, 45]},
               [96, 99], frio=[12, 16], notas="Tras formar, retarda 12–16 h a 4 °C y hornea directamente del frío.")),
    _pan("PAN-03", "Chapata de biga", "Chapata", "Intermedio",
         "Masa muy hidratada sin formado, de miga abierta y corteza fina.",
         [("Harina de fuerza", 100)], 78, 2.2, ("fresca", 0.8),
         {"tipo": "biga", "harina_pct": 40, "hidratacion": 50, "levadura_pct": 1.0, "maduracion": "16–18 h a 16–18 °C"},
         [], ["gluten"], 300, 6,
         _proc([24, 26], 0, "Amasado mejorado añadiendo el agua final poco a poco (bassinage)", [120, 150], 3,
               "Corta rectángulos de 300 g sin desgasificar", 0, "Sin formado: voltea sobre lino enharinado",
               [30, 45], "Sin greñado", {"temp": 240, "vapor": True, "min": [25, 30]}, [96, 98])),
    _pan("PAN-04", "Pan de molde", "Molde", "Iniciación",
         "Miga tierna y regular para tostar y sándwich.",
         [("Harina de fuerza", 100)], 58, 2.0, ("fresca", 3.0), {"tipo": "ninguno"},
         [("Mantequilla", 6, False), ("Azúcar", 5, False), ("Leche en polvo", 3, False)], ["gluten", "leche"], 900, 2,
         _proc([25, 27], 0, "Amasado intensivo; la mantequilla, al final", [60, 75], 0,
               "Divide en piezas de 900 g", 15, "Forma en cilindro y pon en molde engrasado",
               [60, 90], "Sin greñado", {"temp": 195, "vapor": False, "min": [30, 35]}, [93, 96])),
    _pan("PAN-05", "Brioche", "Bollería de masa fermentada", "Avanzado",
         "Masa rica en huevo y mantequilla; se trabaja fría para que la mantequilla no se separe.",
         [("Harina de fuerza", 100)], 0, 2.0, ("fresca", 3.0), {"tipo": "ninguno"},
         [("Huevo", 55, True), ("Leche", 10, True), ("Mantequilla", 50, False), ("Azúcar", 12, False)],
         ["gluten", "huevo", "leche"], 400, 3,
         _proc([22, 24], 0, "Amasa con huevo y leche hasta velo fino; añade la mantequilla fría en dados poco a poco", [60, 90], 0,
               "Divide en piezas de 400 g (o bolas para molde)", 20, "Forma en bolas y coloca en molde",
               [90, 150], "Sin greñado; pinta con huevo", {"temp": 175, "vapor": False, "min": [20, 25]}, [88, 92],
               frio=[8, 12], notas="Tras el bloque, enfría la masa 8–12 h a 4 °C para poder formarla.")),
    _pan("PAN-06", "Focaccia de aceite de oliva", "Bandeja", "Iniciación",
         "Masa muy hidratada en bandeja aceitada, con hoyuelos y sal en escamas.",
         [("Harina de fuerza", 100)], 80, 2.2, ("fresca", 1.0), {"tipo": "ninguno"},
         [("Aceite de oliva virgen extra", 6, False)], ["gluten"], 1200, 1,
         _proc([24, 26], 20, "Mezcla corta y pliegues en lugar de amasado largo", [120, 150], 4,
               "Pasa toda la masa a una bandeja aceitada", 0, "Estira con los dedos y marca hoyuelos",
               [45, 60], "Sin greñado; aceite y sal en escamas", {"temp": 235, "vapor": False, "min": [22, 25]}, [96, 98])),
    _pan("PAN-07", "Pan de centeno 70 %", "Centeno", "Avanzado",
         "Pan denso y aromático; el centeno necesita acidez de masa madre y poco amasado.",
         [("Harina de centeno integral", 70), ("Harina panificable", 30)], 80, 2.0, ("ninguna", 0),
         {"tipo": "masa madre", "harina_pct": 35, "hidratacion": 100, "levadura_pct": 0, "inoculo_pct": 10,
          "maduracion": "14–16 h a 24–26 °C (masa madre de centeno)"},
         [], ["gluten"], 1000, 2,
         _proc([27, 29], 0, "Mezcla lenta 6–8 min; el centeno no desarrolla red de gluten", [20, 30], 0,
               "Divide en piezas de 1000 g con las manos húmedas", 0, "Forma con agua o harina y pon en molde o cesto",
               [50, 70], "Pincha o deja que se agriete", {"temp": 240, "temp_final": 210, "vapor": True, "min": [55, 65]}, [98, 99],
               notas="Deja reposar 12–24 h antes de cortar: la miga se asienta.")),
    _pan("PAN-08", "Pan de hamburguesa", "Bollo", "Iniciación",
         "Bollo tierno y ligeramente dulce que aguanta la jugosidad del relleno.",
         [("Harina de fuerza", 100)], 45, 2.0, ("fresca", 4.0), {"tipo": "ninguno"},
         [("Leche", 15, True), ("Huevo", 10, True), ("Mantequilla", 10, False), ("Azúcar", 8, False), ("Sésamo", 2, False)],
         ["gluten", "leche", "huevo", "sésamo"], 90, 12,
         _proc([25, 26], 0, "Amasado intensivo; mantequilla al final", [60, 75], 0,
               "Divide en bolas de 90 g", 10, "Bolea con tensión y aplasta ligeramente",
               [60, 75], "Sin greñado; pinta con huevo y pon sésamo", {"temp": 200, "vapor": False, "min": [12, 15]}, [90, 94])),
    _pan("PAN-09", "Pan integral 100 %", "Integral", "Intermedio",
         "Todo el grano; la autólisis larga hidrata el salvado y suaviza la miga.",
         [("Harina integral de trigo", 100)], 80, 2.0, ("fresca", 1.0), {"tipo": "ninguno"},
         [], ["gluten"], 800, 2,
         _proc([25, 26], 60, "Amasado medio, sin pasarse: el salvado corta la red", [90, 120], 2,
               "Divide en piezas de 800 g", 20, "Forma en barra o en molde",
               [50, 70], "Un corte longitudinal", {"temp": 230, "vapor": True, "min": [35, 40]}, [96, 98])),
    _pan("PAN-10", "Bagel", "Hervido", "Intermedio",
         "Masa firme que se hierve antes de hornear: corteza brillante y miga densa.",
         [("Harina de fuerza", 100)], 55, 2.0, ("fresca", 1.0), {"tipo": "ninguno"},
         [("Extracto de malta", 2, False)], ["gluten"], 110, 10,
         _proc([24, 25], 0, "Amasado largo de masa firme", [60, 60], 0,
               "Divide en piezas de 110 g", 15, "Forma aros uniendo los extremos",
               [30, 45], "Sin greñado; hierve 30–60 s por cada lado", {"temp": 230, "vapor": False, "min": [18, 20]}, [93, 96],
               frio=[12, 18], notas="Retardo en frío 12–18 h tras formar; hervir directamente del frío.")),
]


# ---------------------------------------------------------------- datos
def _load() -> dict:
    try:
        data = json.loads(DATA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data.get("panes"), list):
        data["panes"] = json.loads(json.dumps(SEED, ensure_ascii=False))
    return data


def _save(data: dict) -> None:
    DATA.parent.mkdir(parents=True, exist_ok=True)
    tmp = DATA.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, DATA)


def panes() -> list[dict]:
    return _load()["panes"]


def by_id(pid: str) -> dict | None:
    return next((p for p in panes() if p.get("id") == pid), None)


def _num(value, low=0.0, high=1_000_000.0) -> float:
    try:
        v = float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        raise ValueError("Número no válido: " + str(value))
    if not low <= v <= high:
        raise ValueError(f"Valor fuera de rango ({low}–{high}): {value}")
    return v


def _r(v: float) -> float:
    return round(v, 1) if v < 100 else round(v)


# ---------------------------------------------------------------- cálculo
def formula_total(pan: dict) -> float:
    """Suma de porcentajes (harina = 100 %)."""
    extras = sum(e["pct"] for e in pan.get("extras", []))
    lev = pan["levadura"]["pct"] if pan["levadura"]["tipo"] != "ninguna" else 0
    return 100 + pan["agua_pct"] + pan["sal_pct"] + lev + extras


def hidratacion(pan: dict) -> float:
    """Hidratación total: agua más líquidos (huevo y leche cuentan como líquido completo, aproximación habitual)."""
    return pan["agua_pct"] + sum(e["pct"] for e in pan.get("extras", []) if e.get("liquido"))


def calcular(pan: dict, piezas: int | None = None, pieza_g: float | None = None, merma_pct: float = 2.0,
             levadura: str | None = None) -> dict:
    piezas = int(_num(piezas if piezas is not None else pan["piezas"], 1, 5000))
    pieza_g = _num(pieza_g if pieza_g is not None else pan["pieza_g"], 10, 5000)
    merma = _num(merma_pct, 0, 30)
    masa = piezas * pieza_g * (1 + merma / 100)
    harina = masa / (formula_total(pan) / 100)
    k = harina / 100
    lev_tipo = pan["levadura"]["tipo"]
    usar = levadura if levadura in EQUIV else lev_tipo
    factor = EQUIV.get(usar, 1.0) / EQUIV.get(lev_tipo, 1.0) if lev_tipo in EQUIV else 1.0

    total = [{"nombre": h["nombre"], "pct": h["pct"], "g": h["pct"] * k} for h in pan["harinas"]]
    if pan["agua_pct"]:
        total.append({"nombre": "Agua", "pct": pan["agua_pct"], "g": pan["agua_pct"] * k})
    total.append({"nombre": "Sal", "pct": pan["sal_pct"], "g": pan["sal_pct"] * k})
    if lev_tipo != "ninguna" and pan["levadura"]["pct"]:
        total.append({"nombre": f"Levadura {usar}", "pct": round(pan["levadura"]["pct"] * factor, 3), "g": pan["levadura"]["pct"] * factor * k})
    for e in pan.get("extras", []):
        total.append({"nombre": e["nombre"], "pct": e["pct"], "g": e["pct"] * k})

    pref = pan.get("prefermento") or {"tipo": "ninguno"}
    out_pref, final = None, [dict(t) for t in total]
    if pref.get("tipo") in ("poolish", "biga", "masa madre") and pref.get("harina_pct"):
        fp = harina * pref["harina_pct"] / 100
        wp = fp * pref.get("hidratacion", 100) / 100
        yp = fp * pref.get("levadura_pct", 0) / 100 * factor
        items = [{"nombre": pan["harinas"][0]["nombre"], "g": fp}, {"nombre": "Agua", "g": wp}]
        if yp:
            items.append({"nombre": f"Levadura {usar}", "g": yp})
        if pref["tipo"] == "masa madre" and pref.get("inoculo_pct"):
            items.append({"nombre": "Masa madre madura (inóculo)", "g": fp * pref["inoculo_pct"] / 100, "aparte": True})
        out_pref = {"tipo": pref["tipo"], "maduracion": pref.get("maduracion", ""), "harina_pct": pref["harina_pct"],
                    "hidratacion": pref.get("hidratacion", 100), "ingredientes": [{**i, "g": _r(i["g"])} for i in items],
                    "total_g": _r(fp + wp + yp)}
        # La masa final descuenta lo que ya va en el prefermento (la harina sale de la primera harina de la fórmula)
        final[0]["g"] -= fp
        if not any(t["nombre"] == "Agua" for t in final):
            raise ValueError("Con prefermento, la fórmula necesita agua.")
        for t in final:
            if t["nombre"] == "Agua":
                t["g"] -= wp
            if t["nombre"].startswith("Levadura"):
                t["g"] -= yp
        final = [t for t in final if t["g"] > 0.05]
        final.insert(0, {"nombre": pref["tipo"].capitalize() + " (todo)", "g": fp + wp + yp})
        if final[1]["g"] < 0:
            raise ValueError("El prefermento lleva más harina de la que tiene la fórmula.")
    return {
        "id": pan["id"], "nombre": pan["nombre"], "piezas": piezas, "pieza_g": pieza_g, "merma_pct": merma,
        "masa_total_g": _r(masa), "harina_total_g": _r(harina), "hidratacion_pct": round(hidratacion(pan), 1),
        "formula": [{**t, "g": _r(t["g"])} for t in total],
        "prefermento": out_pref, "masa_final": [{"nombre": t["nombre"], "g": _r(t["g"])} for t in final],
        "levadura_usada": usar if lev_tipo != "ninguna" else "ninguna",
        "equivalencias": {k2: round(v / EQUIV.get(lev_tipo, 1.0) * pan["levadura"]["pct"] * k, 1) for k2, v in EQUIV.items()}
        if lev_tipo in EQUIV and pan["levadura"]["pct"] else {},
    }


def agua_tmd(tmd: float, t_harina: float, t_ambiente: float, friccion: float, t_prefermento: float | None = None) -> dict:
    """Temperatura del agua para la temperatura de masa deseada (método de los factores, todo en °C).

    agua = TMD × n − (harina + ambiente [+ prefermento] + fricción), con n = 3 o 4 si hay prefermento.
    El factor de fricción depende de la amasadora y del tiempo: mídelo con calibrar_friccion()."""
    tmd, th, ta, fr = (_num(tmd, 10, 40), _num(t_harina, -10, 50), _num(t_ambiente, -10, 50), _num(friccion, 0, 40))
    if t_prefermento is None or t_prefermento == "":
        factores, suma = 3, th + ta
    else:
        factores, suma = 4, th + ta + _num(t_prefermento, -10, 50)
    agua = tmd * factores - suma - fr
    aviso = ""
    if agua < 2:
        aviso = "Sale por debajo de 2 °C: usa agua muy fría o sustituye parte del agua por hielo picado."
    elif agua > 45:
        aviso = "Sale por encima de 45 °C: no pases de ahí para no dañar la levadura; templa la harina o el obrador."
    return {"agua_c": round(agua, 1), "factores": factores, "aviso": aviso}


def calibrar_friccion(t_masa: float, t_agua: float, t_harina: float, t_ambiente: float, t_prefermento: float | None = None) -> dict:
    """Factor de fricción real de tu amasadora a partir de una masa ya amasada."""
    vals = [_num(t_masa, 5, 45), _num(t_agua, -5, 60), _num(t_harina, -10, 50), _num(t_ambiente, -10, 50)]
    n, suma = 3, vals[1] + vals[2] + vals[3]
    if t_prefermento not in (None, ""):
        n, suma = 4, suma + _num(t_prefermento, -10, 50)
    return {"friccion_c": round(vals[0] * n - suma, 1), "factores": n}


def plan(pan: dict, inicio: str) -> list[dict]:
    """Horario desde la mezcla (HH:MM) con los tiempos medios de la ficha."""
    try:
        t = datetime.strptime(inicio, "%H:%M")
    except ValueError:
        raise ValueError("Hora de inicio con formato HH:MM.")
    p = pan["proceso"]
    mid = lambda r: (r[0] + r[1]) / 2 if isinstance(r, list) else float(r or 0)
    steps = []
    if p.get("autolisis_min"):
        steps.append(("Autólisis (harina y agua)", p["autolisis_min"]))
    steps.append(("Amasado: " + p["amasado"], 15))
    bloque = mid(p["bloque_min"])
    if p.get("pliegues"):
        steps.append((f"Fermentación en bloque con {p['pliegues']} pliegue(s)", bloque))
    else:
        steps.append(("Fermentación en bloque", bloque))
    if p.get("frio_h") and "formar" not in p.get("notas", ""):
        steps.append(("Frío a 4 °C", mid(p["frio_h"]) * 60))
    steps.append(("División y preformado: " + p["division"], 15))
    if p.get("reposo_min"):
        steps.append(("Reposo", p["reposo_min"]))
    steps.append(("Formado: " + p["formado"], 15))
    if p.get("frio_h") and "formar" in p.get("notas", ""):
        # retardo tras formar: fermentación final a temperatura ambiente, luego frío y al horno directamente del frío
        steps.append(("Fermentación final", mid(p["final_min"])))
        steps.append(("Retardo en frío a 4 °C (al horno directamente del frío)", mid(p["frio_h"]) * 60))
    else:
        steps.append(("Fermentación final", mid(p["final_min"])))
    h = p["horno"]
    steps.append((f"Horneado a {h['temp']} °C" + (f" → {h['temp_final']} °C" if h.get("temp_final") else "")
                  + (" con vapor" if h.get("vapor") else ""), mid(h["min"])))
    out = []
    for label, minutes in steps:
        out.append({"paso": label, "inicio": t.strftime("%H:%M"), "min": round(minutes)})
        t += timedelta(minutes=minutes)
    out.append({"paso": "Sale del horno (enfriar en rejilla)", "inicio": t.strftime("%H:%M"), "min": 0})
    return out


def sources() -> dict:
    """Fuentes fiables de panadería (normativa, datos públicos, libros abiertos y ciencia revisada)."""
    try:
        return json.loads(SOURCES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"fuentes": [], "datos_verificados": []}


def overview() -> dict:
    src = sources()
    return {"panes": panes(), "prefermentos": PREFERMENTOS, "levaduras": LEVADURAS, "alergenos": ALERGENOS,
            "bibliografia": BIBLIOGRAFIA, "fuentes": src.get("fuentes", []), "criterio": src.get("criterio", "")}


# ---------------------------------------------------------------- edición
def _clean(raw: dict, existing: list[dict]) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("Ficha de pan no válida.")
    name = str(raw.get("nombre", "")).strip()[:90]
    if not name:
        raise ValueError("El pan necesita un nombre.")
    pid = str(raw.get("id") or "")
    if not ID.fullmatch(pid):
        nums = [int(p["id"][4:]) for p in existing if ID.fullmatch(str(p.get("id")))]
        pid = f"PAN-{(max(nums) + 1 if nums else 1):02d}"
    flours = [{"nombre": str(h.get("nombre", "")).strip()[:60], "pct": _num(h.get("pct"), 0.1, 100)}
              for h in raw.get("harinas") or [] if str(h.get("nombre", "")).strip()]
    if not flours or abs(sum(h["pct"] for h in flours) - 100) > 0.5:
        raise ValueError("Las harinas tienen que sumar 100 %.")
    lev = raw.get("levadura") or {}
    lev_t = lev.get("tipo") if lev.get("tipo") in LEVADURAS else "fresca"
    pref = raw.get("prefermento") or {}
    pt = pref.get("tipo") if pref.get("tipo") in PREFERMENTOS else "ninguno"
    pref_out = {"tipo": pt}
    if pt != "ninguno":
        pref_out.update({"harina_pct": _num(pref.get("harina_pct", 20), 1, 100), "hidratacion": _num(pref.get("hidratacion", 100), 40, 200),
                         "levadura_pct": _num(pref.get("levadura_pct", 0), 0, 5), "maduracion": str(pref.get("maduracion", ""))[:80]})
        if pt == "masa madre":
            pref_out["inoculo_pct"] = _num(pref.get("inoculo_pct", 20), 0, 100)
        if pref_out["harina_pct"] > flours[0]["pct"]:
            raise ValueError("El prefermento no puede llevar más harina que la primera harina de la fórmula.")
    old = next((p for p in existing if p["id"] == pid), {})
    proc = dict(old.get("proceso") or SEED[0]["proceso"])
    for key in ("amasado", "division", "formado", "greñado", "notas"):
        if key in (raw.get("proceso") or {}):
            proc[key] = str(raw["proceso"][key])[:300]
    rp = raw.get("proceso") or {}
    if "tmd" in rp:
        proc["tmd"] = [_num(rp["tmd"][0], 15, 35), _num(rp["tmd"][1], 15, 35)]
    for key, hi in (("bloque_min", 2000), ("final_min", 2000)):
        if key in rp:
            proc[key] = [_num(rp[key][0], 0, hi), _num(rp[key][1], 0, hi)]
    for key in ("autolisis_min", "reposo_min", "pliegues"):
        if key in rp:
            proc[key] = int(_num(rp[key], 0, 600))
    if "horno" in rp:
        h = rp["horno"]
        proc["horno"] = {"temp": int(_num(h.get("temp"), 100, 320)), "vapor": bool(h.get("vapor")),
                         "min": [_num(h["min"][0], 1, 240), _num(h["min"][1], 1, 240)]}
        if h.get("temp_final"):
            proc["horno"]["temp_final"] = int(_num(h["temp_final"], 100, 320))
    return {"id": pid, "nombre": name, "tipo": str(raw.get("tipo", "Pan"))[:40], "nivel": str(raw.get("nivel", "Intermedio"))[:20],
            "descripcion": str(raw.get("descripcion", ""))[:400], "estado": str(raw.get("estado", "ensayo"))[:20],
            "harinas": flours, "agua_pct": _num(raw.get("agua_pct"), 0, 150), "sal_pct": _num(raw.get("sal_pct"), 0, 5),
            "levadura": {"tipo": lev_t, "pct": _num(lev.get("pct", 0), 0, 10) if lev_t != "ninguna" else 0},
            "prefermento": pref_out,
            "extras": [{"nombre": str(e.get("nombre", "")).strip()[:60], "pct": _num(e.get("pct"), 0.1, 120), "liquido": bool(e.get("liquido"))}
                       for e in raw.get("extras") or [] if str(e.get("nombre", "")).strip()][:12],
            "alergenos": [a for a in raw.get("alergenos") or [] if a in ALERGENOS],
            "pieza_g": _num(raw.get("pieza_g", 500), 10, 5000), "piezas": int(_num(raw.get("piezas", 1), 1, 5000)),
            "proceso": proc}


def update(request: dict) -> dict:
    action = request.get("accion")
    if action == "calcular":
        pan = by_id(str(request.get("id"))) if request.get("id") else None
        if pan is None:
            raise ValueError("Ese pan no existe.")
        out = calcular(pan, request.get("piezas"), request.get("pieza_g"), request.get("merma_pct", 2), request.get("levadura"))
        if request.get("inicio"):
            out["plan"] = plan(pan, str(request["inicio"]))
        return out
    if action == "agua":
        return agua_tmd(request.get("tmd"), request.get("t_harina"), request.get("t_ambiente"), request.get("friccion", 12),
                        request.get("t_prefermento"))
    if action == "friccion":
        return calibrar_friccion(request.get("t_masa"), request.get("t_agua"), request.get("t_harina"), request.get("t_ambiente"),
                                 request.get("t_prefermento"))
    with LOCK:
        data = _load()
        if action == "guardar":
            pan = _clean(request.get("pan") or {}, data["panes"])
            calcular(pan)  # valida que la fórmula se puede calcular
            data["panes"] = [p for p in data["panes"] if p["id"] != pan["id"]] + [pan]
            data["panes"].sort(key=lambda p: p["id"])
            _save(data)
            return {"ok": True, "pan": pan, **overview()}
        if action == "borrar":
            pid = str(request.get("id"))
            if not any(p["id"] == pid for p in data["panes"]):
                raise ValueError("Ese pan no existe.")
            data["panes"] = [p for p in data["panes"] if p["id"] != pid]
            _save(data)
            return {"ok": True, **overview()}
    raise ValueError("Acción no válida.")


# ---------------------------------------------------------------- VR y profesor
def vr_recipe(pan: dict) -> dict:
    """Pan en el formato de ficha de la VR: prefermento y masa final como elaboraciones, con pasos de panadería."""
    c = calcular(pan)
    p, h = pan["proceso"], pan["proceso"]["horno"]
    comps = []
    if c["prefermento"]:
        comps.append({"nombre": c["prefermento"]["tipo"].capitalize(), "uso_g": c["prefermento"]["total_g"],
                      "ingredientes": [[i["nombre"], i["g"]] for i in c["prefermento"]["ingredientes"] if not i.get("aparte")],
                      "proceso": f"Mezcla y deja madurar {c['prefermento']['maduracion']}."})
    comps.append({"nombre": "Masa final", "uso_g": c["masa_total_g"],
                  "ingredientes": [[i["nombre"], i["g"]] for i in c["masa_final"]],
                  "proceso": f"{p['amasado']}. Fermentación en bloque."})
    return {"id": pan["id"], "nombre": pan["nombre"], "perfil": pan.get("descripcion", ""), "alergenos": ", ".join(pan.get("alergenos", [])),
            "alergenos_lista": [], "capas": [], "gramos_por_unidad": pan["pieza_g"], "unidades": pan["piezas"],
            "componentes": comps, "montaje": "", "control": f"Temperatura interna al sacar: {p['interna'][0]}–{p['interna'][1]} °C.",
            "imagen": None, "maridaje": None,
            "pan": {"tmd": p["tmd"], "bloque_min": p["bloque_min"], "final_min": p["final_min"], "pliegues": p.get("pliegues", 0),
                    "formado": p["formado"], "greñado": p["greñado"], "horno": h, "interna": p["interna"],
                    "frio_h": p.get("frio_h"), "tipo": pan.get("tipo", ""), "levadura": pan["levadura"]["tipo"],
                    "prefermento": (c["prefermento"] or {}).get("tipo"), "maduracion": (c["prefermento"] or {}).get("maduracion", ""),
                    "centeno": any("centeno" in h["nombre"].lower() and h["pct"] >= 50 for h in pan["harinas"]),
                    "notas": p.get("notas", "")}}


def passages() -> list[dict]:
    """Textos para el corpus del profesor: datos verificados de fuentes oficiales y fichas de pan propias (en ensayo)."""
    out = []
    src = sources()
    by_id = {f["id"]: f for f in src.get("fuentes", [])}
    for n, d in enumerate(src.get("datos_verificados", []), 1):
        f = by_id.get(d.get("fuente"), {})
        out.append({"id": f"fuente:{d.get('fuente')}:{n}", "titulo": d["titulo"], "texto": d["texto"],
                    "origen": f"{f.get('fiabilidad', 'Fuente')} · {f.get('titulo', '')}", "url": f.get("url", ""), "nivel": "contrastado"})
    for pan in panes():
        try:
            c = calcular(pan)
        except ValueError:
            continue
        p, h = pan["proceso"], pan["proceso"]["horno"]
        form = ", ".join(f"{t['nombre']} {t['pct']} %" for t in c["formula"])
        pref = c["prefermento"]
        pref_txt = (f" Prefermento: {pref['tipo']} con el {pref['harina_pct']} % de la harina al {pref['hidratacion']} % de hidratación, "
                    f"maduración {pref['maduracion']}.") if pref else ""
        out.append({"id": f"pan:{pan['id']}", "titulo": f"{pan['nombre']} · fórmula", "texto":
                    f"Pan {pan['id']} {pan['nombre']} ({pan.get('tipo', '')}): {pan.get('descripcion', '')} Fórmula en porcentaje panadero: {form}. "
                    f"Hidratación total {c['hidratacion_pct']} %.{pref_txt} Alérgenos: {', '.join(pan.get('alergenos', []))}."})
        out.append({"id": f"pan:{pan['id']}:proceso", "titulo": f"{pan['nombre']} · proceso", "texto":
                    f"Temperatura de masa deseada {p['tmd'][0]}–{p['tmd'][1]} °C. Amasado: {p['amasado']}. "
                    f"Fermentación en bloque {p['bloque_min'][0]}–{p['bloque_min'][1]} min con {p.get('pliegues', 0)} pliegue(s). "
                    f"{p['division']}. Formado: {p['formado']}. Fermentación final {p['final_min'][0]}–{p['final_min'][1]} min. "
                    f"Greñado: {p['greñado']}. Horno {h['temp']} °C" + (f" bajando a {h.get('temp_final')} °C" if h.get('temp_final') else "")
                    + (" con vapor" if h.get('vapor') else " sin vapor") + f", {h['min'][0]}–{h['min'][1]} min. "
                    f"Temperatura interna al sacar {p['interna'][0]}–{p['interna'][1]} °C. {p.get('notas', '')}"})
    return out
