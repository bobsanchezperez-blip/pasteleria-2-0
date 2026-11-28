"""Escuela de Pastelería 2.0: cursos con lecciones y consultoría/talleres con presupuesto.

Las lecciones reutilizan lo que ya existe en el proyecto: técnicas del glosario (con su
método paso a paso), fichas de producción, práctica en el obrador virtual, taller VR de
montaje, material y lecciones de texto propias. Todo se guarda en fichas/escuela.json.
"""

from __future__ import annotations

import json
import os
import re
import threading
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FICHAS = ROOT.parent / "fichas"
DATA = FICHAS / "escuela.json"
GLOSSARY = ROOT / "glosario.json"
METHODS = ROOT / "metodos_glosario.json"
LOCK = threading.Lock()
SLUG = re.compile(r"[a-z0-9][a-z0-9_-]{0,59}")
TYPES = ("tecnica", "ficha", "obrador", "taller", "material", "texto", "maridaje")
LEVELS = ("Iniciación", "Intermedio", "Avanzado")
STATES = ("propuesta", "aceptado", "en curso", "entregado", "cancelado")
PROJECT_TYPES = ("Diseño de moldes a medida", "Taller práctico", "Formación en empresa", "Asesoría de producción")

DEFAULT_RATES = {
    "tarifa_hora": 45.0,          # consultoría / diseño (€/h)
    "tarifa_taller_hora": 60.0,   # impartir taller (€/h)
    "material_alumno": 12.0,      # materia prima y desechables por alumno
    "km_eur": 0.30,               # desplazamiento por km
    "igic_servicios": 7.0,        # IGIC general de servicios
    "validez_dias": 30.0,
}


def _text(title: str, body: str, points: list[str]) -> dict:
    return {"tipo": "texto", "titulo": title, "contenido": body, "puntos": points}


def _lesson(kind: str, ref: str, title: str = "") -> dict:
    return {"tipo": kind, "ref": ref, "titulo": title}


SEED = [
    {"id": "entremets", "titulo": "Entremets: de la ficha al montaje", "nivel": "Intermedio", "horas": 12,
     "descripcion": "Las técnicas que sostienen un entremet moderno en molde de silicona, practicadas sobre una ficha real de principio a fin.",
     "lecciones": [
         _lesson("tecnica", "Mise en place"), _lesson("tecnica", "Gelatina hidratada"), _lesson("tecnica", "Emulsión"),
         _lesson("tecnica", "Cremoso"), _lesson("tecnica", "Mousse"), _lesson("tecnica", "Dacquoise"),
         _lesson("tecnica", "Montaje inverso"), _lesson("tecnica", "Abatimiento y congelación"),
         _lesson("ficha", "P20-09", "La ficha completa: Naranja sanguina y lima"),
         _lesson("obrador", "P20-09", "Practica cada elaboración en el obrador virtual"),
         _lesson("taller", "P20-09", "Monta la sección capa a capa en el taller VR"),
         _lesson("material", "P20-09", "Material necesario para esta ficha"),
     ]},
    {"id": "glaseados", "titulo": "Glaseados y acabados", "nivel": "Intermedio", "horas": 8,
     "descripcion": "Glaseado espejo, terciopelo, chocolate templado y decoraciones de azúcar: temperaturas, errores típicos y cómo corregirlos.",
     "lecciones": [
         _lesson("tecnica", "Glaseado espejo"), _lesson("tecnica", "Efecto terciopelo"),
         _lesson("tecnica", "Templado de chocolate"), _lesson("tecnica", "Isomalt"), _lesson("tecnica", "Cristal de azúcar"),
         _lesson("obrador", "P20-09", "Practica el glaseado a 30–32 °C en el obrador virtual"),
         _lesson("material", "decorar", "Material de manga, alisado y decoración"),
     ]},
    {"id": "moldes", "titulo": "Diseña y fabrica tus moldes de silicona", "nivel": "Avanzado", "horas": 10,
     "descripcion": "El método Bobmoulds: de una idea o una foto a un molde de silicona alimentaria listo para producir.",
     "lecciones": [
         _text("De la idea a la forma 3D",
               "Parte de una foto, un boceto o una referencia y conviértela en un modelo 3D con Tripo 3D. Piensa ya en el desmoldado: "
               "evita ángulos cerrados y huecos que atrapen la silicona, y decide qué cara será la superficie visible del postre.",
               ["Una forma por cavidad, sin contrasalidas imposibles.", "Escala real en milímetros desde el principio.",
                "La cara visible del postre es el fondo del molde."]),
         _text("Caja de colada con Blender y MoldBoxer",
               "En Blender limpia la malla (cerrada y sin agujeros) y genera con MoldBoxer el máster, la base, la caja y los clips. "
               "Deja al menos 8–10 mm de silicona alrededor de la pieza para que el molde no se deforme.",
               ["Malla cerrada: comprueba que el volumen es positivo.", "Pared de silicona de 8–10 mm.",
                "Respiraderos donde la silicona pueda atrapar aire."]),
         _text("Imprimir el juego",
               "Imprime el máster con buena calidad de superficie (capa fina, paredes suficientes) y la caja con más velocidad. "
               "Todo lo que toque la silicona debe quedar liso: cada marca de capa se copiará en el postre. "
               "El coste de filamento, luz y máquina lo tienes en Escandallo › Moldes.",
               ["Máster: capa fina y lijado suave.", "Caja: rapidez y estanqueidad.", "Anota gramos y horas del laminador."]),
         _text("Colada de silicona alimentaria",
               "Usa silicona apta para alimentos con certificado (por ejemplo Oh! Mold, CE). Pesa las dos partes con exactitud, mezcla "
               "sin batir, desgasifica si puedes y vierte en un hilo fino desde el punto más bajo. Respeta el tiempo de curado del "
               "fabricante antes de desmoldar.",
               ["Proporción exacta A+B por peso.", "Verter en hilo fino para no atrapar aire.",
                "Curado completo antes de desmoldar y lavar antes del primer uso."]),
         _text("Desmoldar, limpiar y validar",
               "Desmolda con cuidado, recorta rebabas y lava el molde. Haz un lote de prueba con su ficha y regístralo en "
               "Escandallo › Lotes con fotos y cata: así sabrás si el molde está listo para vender.",
               ["Lavado y, si el fabricante lo indica, postcurado.", "Primer lote de prueba con fotos.",
                "Revisa que el volumen real encaja con la ficha."]),
         _lesson("material", "moldeo", "Material para fabricar moldes propios"),
     ]},
    {"id": "foodpairing", "titulo": "Foodpairing aplicado a la pastelería", "nivel": "Iniciación", "horas": 4,
     "descripcion": "Por qué combinan los sabores, cómo equilibrar un entremet y cómo usar la pestaña Maridaje para crear fichas nuevas.",
     "lecciones": [
         _text("Compuestos compartidos y contraste",
               "Dos ingredientes tienden a combinar cuando comparten compuestos aromáticos (naranja y lima comparten limoneno), "
               "pero los mejores postres también buscan contraste: ácido frente a graso, crujiente frente a cremoso.",
               ["Puente aromático entre capas.", "Un ácido que corte la grasa.", "Al menos un contraste de textura."]),
         _lesson("tecnica", "Afinidad de sabores"), _lesson("tecnica", "Contraste de texturas"),
         _lesson("maridaje", "", "Explora y combina ingredientes en Maridaje"),
         _lesson("ficha", "P20-05", "Ejemplo: Mango y maracuyá"),
     ]},
]

CURSO_PAN = {"id": "panaderia", "titulo": "Panadería: ciencia y oficio", "nivel": "Intermedio", "horas": 16,
     "descripcion": "Del grano a la corteza: harinas, porcentaje panadero, temperatura de masa, fermentación, amasado, formado y horneado, "
                    "practicado con las fichas de la pestaña Panadería y en el obrador virtual.",
     "lecciones": [
         _text("Harinas y gluten",
               "Al hidratar y amasar la harina de trigo, dos grupos de proteínas, las gliadinas y las gluteninas, forman el gluten: una red "
               "elástica y extensible que retiene el gas de la fermentación. Las gluteninas aportan sobre todo elasticidad y las gliadinas "
               "extensibilidad.\n\n"
               "La fuerza de una harina se mide con el alveógrafo (valor W). Como orientación, las harinas flojas se usan en galletería, las "
               "panificables en pan común y las de fuerza en masas largas, muy hidratadas o enriquecidas con huevo y grasa. La clasificación "
               "francesa por tipos (T55, T65, T80…) indica el contenido de cenizas: cuanto más alto el número, más parte del grano conserva.\n\n"
               "El centeno apenas forma red de gluten útil: su estructura depende de los pentosanos, que retienen mucha agua. Por eso las masas "
               "de centeno se amasan poco, son pegajosas y necesitan la acidez de una masa madre.",
               ["Gluten = gliadinas (extensibilidad) + gluteninas (elasticidad).", "W alto: masas largas, hidratadas o enriquecidas.",
                "T65, T80…: más número, más cenizas y más grano entero.", "Centeno: pentosanos, poco amasado y masa madre."]),
         _text("Porcentaje panadero e hidratación",
               "En panadería todos los ingredientes se expresan como porcentaje del peso total de harina, que vale siempre 100 %. Así una "
               "fórmula se escala a cualquier cantidad y se compara de un vistazo con otra.\n\n"
               "La hidratación es el agua sobre la harina: una masa con 650 g de agua por cada 1000 g de harina tiene un 65 % de hidratación. "
               "Cuando hay leche o huevo, la calculadora los suma como líquido completo; es una aproximación, porque contienen también sólidos.\n\n"
               "Para escalar: masa total = piezas × peso de la pieza (más la merma) y harina total = masa total ÷ (suma de porcentajes ÷ 100). "
               "Cada ingrediente es su porcentaje por la harina total. La pestaña Panadería hace estas cuentas y separa el prefermento de la masa final.",
               ["Harina = 100 %; el resto, sobre la harina.", "Hidratación = agua ÷ harina.",
                "Harina total = masa total ÷ (suma de % ÷ 100).", "Con prefermento, la masa final descuenta su harina y su agua."]),
         _text("Temperatura de masa y fricción",
               "La temperatura de la masa al terminar de amasar marca la velocidad de la fermentación. Por eso cada ficha fija una temperatura de "
               "masa deseada (TMD) y se ajusta la del agua, que es la única fácil de cambiar.\n\n"
               "Con el método de los factores: agua = TMD × n − (harina + ambiente + fricción), donde n vale 3, o 4 si se suma también la "
               "temperatura del prefermento. La fricción es el calor que aporta el amasado y depende de la amasadora y del tiempo: se calibra "
               "amasando una vez y despejando la fórmula con la temperatura real de la masa.\n\n"
               "Si el agua sale demasiado fría se puede usar parte de hielo picado; si sale muy caliente conviene templar los ingredientes o el "
               "obrador en lugar de usar agua a más de unos 45 °C.",
               ["Agua = TMD × n − (harina + ambiente [+ prefermento] + fricción).", "n = 3, o 4 con prefermento.",
                "Calibra la fricción de tu amasadora una vez.", "La TMD es el reloj de la fermentación."]),
         _text("Fermentación y prefermentos",
               "La levadura transforma los azúcares de la masa en gas carbónico, que hincha la red de gluten, y en alcohol y compuestos "
               "aromáticos. En la masa madre conviven levaduras salvajes y bacterias lácticas, que además producen ácidos: más aroma, miga "
               "más firme y mejor conservación.\n\n"
               "Un prefermento es una parte de la harina, el agua y la levadura que se fermenta antes. El poolish es líquido (misma cantidad de "
               "agua que de harina) y aporta extensibilidad y aroma; la biga es firme y da fuerza; la masa madre aporta acidez y levadura propia. "
               "El frío ralentiza la fermentación: el retardo en nevera desarrolla aroma y permite organizar el horario del obrador.\n\n"
               "La sal ralentiza la levadura y refuerza el gluten; en pan común suele rondar el 2 % sobre la harina.",
               ["Levadura: gas + alcohol + aroma.", "Masa madre: levaduras + bacterias lácticas (acidez).",
                "Poolish líquido, biga firme.", "El frío ralentiza y da aroma; la sal ralentiza y refuerza."]),
         _text("Amasado, autólisis y pliegues",
               "Amasar ordena y desarrolla la red de gluten. La prueba de la ventana comprueba el punto: un trozo de masa estirado entre los "
               "dedos forma una lámina fina y translúcida sin romperse. Pasarse de amasado calienta la masa y puede debilitarla.\n\n"
               "En la autólisis se mezclan solo harina y agua y se dejan reposar antes de añadir el resto: la harina se hidrata, el gluten "
               "empieza a formarse solo y hace falta menos amasado, con una masa más extensible.\n\n"
               "En masas muy hidratadas se sustituye parte del amasado por pliegues durante la fermentación en bloque: cada pliegue estira y "
               "dobla la masa para darle fuerza sin desgasificarla del todo.",
               ["Prueba de la ventana: lámina fina sin romperse.", "Autólisis: harina + agua en reposo, antes de sal y levadura.",
                "Pliegues: fuerza sin amasado largo.", "Sobreamasar calienta y debilita."]),
         _text("Formado, greñado y horneado",
               "Formar es dar tensión a la superficie de la pieza para que crezca hacia arriba y no se abra. El greñado es el corte que guía "
               "por dónde se expande el pan en el horno: un corte con la cuchilla tumbada levanta la «oreja» de la baguette.\n\n"
               "El vapor al principio del horneado mantiene la superficie húmeda y flexible: el pan termina de crecer en el horno y la corteza "
               "queda fina y brillante. Después, la corteza se dora por las reacciones de Maillard y la caramelización.\n\n"
               "Un pan magro está cocido cuando el centro alcanza unos 96–99 °C. Hay que dejarlo enfriar en rejilla antes de cortar, porque la "
               "miga termina de asentarse al salir el vapor; en los panes de mucho centeno se espera incluso de un día para otro.",
               ["Formar = tensión de superficie.", "Greñar guía la expansión.", "Vapor al inicio: más volumen y corteza brillante.",
                "Pan magro cocido: 96–99 °C en el centro; enfriar antes de cortar."]),
         _lesson("obrador", "PAN-01", "Practica la baguette de poolish en el obrador virtual"),
         _lesson("obrador", "PAN-02", "Practica el pan de campo de masa madre en el obrador virtual"),
         _text("Tu fórmula en la pestaña Panadería",
               "Elige un pan, escribe cuántas piezas y de qué peso necesitas y la calculadora te da la fórmula en gramos, el prefermento, la "
               "masa final, la temperatura del agua y el horario del día. En «Fichas de pan» puedes crear tus propias fórmulas.",
               ["Calcula para tus piezas.", "Ajusta el agua a tu TMD.", "Crea y guarda tus fórmulas."]),
     ]}
SEED.append(CURSO_PAN)
NEW_COURSES = ("panaderia",)  # cursos añadidos después: se incorporan una sola vez a los datos existentes


# ---------------------------------------------------------------- datos
def _load() -> dict:
    try:
        data = json.loads(DATA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data.get("cursos"), list):
        data["cursos"] = json.loads(json.dumps(SEED))
        data["cursos_incorporados"] = list(NEW_COURSES)
    added = data.setdefault("cursos_incorporados", [])
    for course in SEED:
        if course["id"] in NEW_COURSES and course["id"] not in added:
            if not any(c.get("id") == course["id"] for c in data["cursos"]):
                data["cursos"].append(json.loads(json.dumps(course)))
            added.append(course["id"])
            try:
                _save(data)
            except OSError:
                pass
    consult = data.setdefault("consultoria", {})
    consult.setdefault("proyectos", [])
    rates = dict(DEFAULT_RATES)
    rates.update({k: float(v) for k, v in (consult.get("tarifas") or {}).items() if k in DEFAULT_RATES})
    consult["tarifas"] = rates
    return data


def _save(data: dict) -> None:
    tmp = DATA.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, DATA)


def _glossary() -> dict:
    try:
        terms = json.loads(GLOSSARY.read_text(encoding="utf-8"))["terminos"]
    except (OSError, ValueError, KeyError):
        terms = []
    try:
        methods = json.loads(METHODS.read_text(encoding="utf-8"))["metodos"]
    except (OSError, ValueError, KeyError):
        methods = {}
    return {t["termino"]: {**t, "metodo": methods.get(t["termino"])} for t in terms}


def _breads() -> dict:
    try:
        import panaderia
        return {p["id"]: panaderia.vr_recipe(p) for p in panaderia.panes()}
    except Exception:
        return {}


def _recipes() -> dict:
    try:
        data = json.loads((FICHAS / "recetas.json").read_text(encoding="utf-8"))["recetas"]
    except (OSError, ValueError, KeyError):
        data = []
    out = {str(r["id"]): r for r in data}
    for key, bread in _breads().items():
        out.setdefault(key, bread)  # los panes también se pueden practicar desde un curso
    return out


def _material() -> dict:
    try:
        return json.loads((FICHAS / "material.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"material": [], "categorias": []}


def resolve(lesson: dict, glossary: dict, recipes: dict, material: dict) -> dict:
    """Contenido listo para pintar de una lección."""
    kind, ref = lesson.get("tipo"), str(lesson.get("ref", ""))
    out = {"tipo": kind, "ref": ref, "titulo": lesson.get("titulo") or ""}
    if kind == "tecnica":
        term = glossary.get(ref)
        out["titulo"] = out["titulo"] or ref
        if term:
            out.update({"definicion": term.get("definicion", ""), "funcion": term.get("funcion", ""),
                        "control": term.get("control", ""), "categoria": term.get("categoria", ""),
                        "fichas": term.get("fichas", [])[:8], "metodo": term.get("metodo")})
        else:
            out["aviso"] = "Esta técnica ya no está en el glosario."
    elif kind in ("ficha", "obrador", "taller"):
        recipe = recipes.get(ref)
        name = re.sub(r"\s+", " ", str(recipe.get("nombre", ""))) if recipe else ""
        out["ficha_nombre"] = name
        out["titulo"] = out["titulo"] or {"ficha": "Ficha", "obrador": "Obrador virtual", "taller": "Taller VR"}[kind] + " · " + name
        if recipe:
            out["perfil"] = str(recipe.get("perfil", ""))
            out["componentes"] = [str(c.get("nombre", "")) for c in recipe.get("componentes", [])]
        else:
            out["aviso"] = "Esa ficha ya no está en el catálogo."
    elif kind == "material":
        items = material.get("material", [])
        if ref in recipes:
            import sys
            if str(FICHAS) not in sys.path:
                sys.path.insert(0, str(FICHAS))
            try:
                import material as glossary_module
                chosen = glossary_module.for_recipe(recipes[ref])
            except Exception:
                chosen = []
        else:
            chosen = [m for m in items if m.get("categoria") == ref]
        out["titulo"] = out["titulo"] or "Material"
        out["material"] = [{"nombre": m["nombre"], "nivel": m.get("nivel", ""), "descripcion": m.get("descripcion", "")} for m in chosen][:30]
    elif kind == "texto":
        out["contenido"] = str(lesson.get("contenido", ""))
        out["puntos"] = [str(p) for p in lesson.get("puntos", [])][:12]
    elif kind == "maridaje":
        out["titulo"] = out["titulo"] or "Maridaje"
    return out


def courses() -> dict:
    data = _load()
    glossary, recipes, material = _glossary(), _recipes(), _material()
    out = []
    for course in data["cursos"]:
        lessons = [resolve(l, glossary, recipes, material) for l in course.get("lecciones", [])]
        out.append({**{k: course.get(k) for k in ("id", "titulo", "nivel", "horas", "descripcion")},
                    "lecciones": lessons, "editable": course.get("lecciones", [])})
    refs = {
        "tecnicas": sorted(glossary),
        "fichas": [{"id": k, "nombre": re.sub(r"\s+", " ", str(v.get("nombre", "")))} for k, v in recipes.items()],
        "categorias_material": material.get("categorias", []),
    }
    return {"cursos": out, "referencias": refs, "niveles": LEVELS, "tipos": TYPES}


def _clean_lesson(raw: dict, recipes: dict, glossary: dict, material_ids: set) -> dict:
    if not isinstance(raw, dict) or raw.get("tipo") not in TYPES:
        raise ValueError("Tipo de lección no válido.")
    kind = raw["tipo"]
    lesson = {"tipo": kind, "titulo": str(raw.get("titulo", ""))[:140]}
    ref = str(raw.get("ref", ""))[:80]
    if kind == "tecnica" and ref not in glossary:
        raise ValueError("Esa técnica no está en el glosario.")
    if kind in ("ficha", "obrador", "taller") and ref not in recipes:
        raise ValueError("Esa ficha no está en el catálogo.")
    if kind == "material" and ref not in recipes and ref not in material_ids:
        raise ValueError("Elige una ficha o una categoría de material.")
    if kind == "texto":
        if not lesson["titulo"]:
            raise ValueError("La lección de texto necesita un título.")
        lesson["contenido"] = str(raw.get("contenido", ""))[:6000]
        lesson["puntos"] = [str(p)[:300] for p in (raw.get("puntos") or []) if str(p).strip()][:12]
    else:
        lesson["ref"] = ref
    return lesson


def save_course(request: object) -> dict:
    if not isinstance(request, dict):
        raise ValueError("Solicitud no válida.")
    glossary, recipes = _glossary(), _recipes()
    material_ids = {c["id"] for c in _material().get("categorias", [])}
    with LOCK:
        data = _load()
        if request.get("borrar"):
            before = len(data["cursos"])
            data["cursos"] = [c for c in data["cursos"] if c.get("id") != request["borrar"]]
            if len(data["cursos"]) == before:
                raise ValueError("Ese curso no existe.")
            _save(data)
            return {"ok": True}
        title = str(request.get("titulo", "")).strip()[:120]
        if not title:
            raise ValueError("El curso necesita un título.")
        ident = str(request.get("id") or "").strip()
        if not ident:
            ident = re.sub(r"[^a-z0-9]+", "-", title.casefold())[:40].strip("-") or "curso"
            base, n = ident, 2
            while any(c["id"] == ident for c in data["cursos"]):
                ident, n = f"{base}-{n}", n + 1
        if not SLUG.fullmatch(ident):
            raise ValueError("Identificador de curso no válido.")
        level = request.get("nivel") if request.get("nivel") in LEVELS else "Intermedio"
        hours = float(request.get("horas") or 0)
        if not 0 <= hours <= 1000:
            raise ValueError("Horas fuera de rango.")
        lessons = [_clean_lesson(l, recipes, glossary, material_ids) for l in (request.get("lecciones") or [])][:60]
        course = {"id": ident, "titulo": title, "nivel": level, "horas": hours,
                  "descripcion": str(request.get("descripcion", ""))[:1200], "lecciones": lessons}
        for i, existing in enumerate(data["cursos"]):
            if existing.get("id") == ident:
                data["cursos"][i] = course
                break
        else:
            data["cursos"].append(course)
        _save(data)
    return {"ok": True, "id": ident}


# ---------------------------------------------------------------- consultoría
def _num(value, low=0.0, high=1_000_000.0) -> float:
    value = float(value or 0)
    if not low <= value <= high:
        raise ValueError("Valor fuera de rango.")
    return value


def quote(project: dict, rates: dict, mold_view: dict, general: dict) -> dict:
    """Presupuesto: líneas con coste y precio, subtotal, IGIC y margen."""
    molds = mold_view.get("moldes", {})
    params = mold_view.get("parametros_molde", {})
    mold_margin = min(max(float(params.get("margen_molde", 60)), 0), 95) / 100
    hourly_cost = float(general.get("coste_hora", 15))
    lines = []
    for item in project.get("moldes_existentes", []):
        m = molds.get(item.get("carpeta"))
        units = float(item.get("unidades") or 0)
        if not m or not units:
            continue
        unit_cost = m["coste_molde"] + m["packaging"]
        unit_price = (float(m["precio_venta"]) / (1 + general.get("igic", 7) / 100)) if m.get("precio_venta") else m["pvp_sin_igic"]
        lines.append({"concepto": f"Molde de silicona «{item['carpeta']}»", "cantidad": units, "unidad": "ud",
                      "precio_unitario": round(unit_price, 2), "importe": round(units * unit_price, 2), "coste": round(units * unit_cost, 2)})
    for item in project.get("moldes_nuevos", []):
        units = float(item.get("unidades") or 0)
        name = str(item.get("nombre") or "Molde a medida")
        grams = float(item.get("gramos") or 300)
        hours = float(item.get("horas") or 17)
        silicone = float(item.get("silicona_g") or 400)
        machine = (mold_view.get("maquinas") or [{}])[0]
        filament = (mold_view.get("filamentos") or {}).get("pla", {"precio_kg": 20})
        waste = 1 + float(params.get("fallos_pct", 10)) / 100
        print_set = (grams / 1000 * float(filament.get("precio_kg", 20))
                     + hours * float(machine.get("potencia_w", 150)) / 1000 * general.get("kwh", 0.22)
                     + hours * (float(machine.get("precio_eur", 650)) / max(float(machine.get("vida_horas", 5000)), 1) + float(machine.get("mantenimiento_eur_h", 0.05)))) * waste
        design_hours = float(item.get("horas_diseno") or (float(params.get("diseno_min", 90)) + float(params.get("postprocesado_min", 30))) / 60)
        design_price = design_hours * rates["tarifa_hora"]
        lines.append({"concepto": f"Diseño 3D y juego impreso «{name}»", "cantidad": 1, "unidad": "diseño",
                      "precio_unitario": round(design_price + print_set / (1 - mold_margin), 2),
                      "importe": round(design_price + print_set / (1 - mold_margin), 2),
                      "coste": round(design_hours * hourly_cost + print_set, 2)})
        if units:
            unit_cost = (silicone / 1000 * float(params.get("silicona_eur_kg", 21.33)) * waste
                         + float(params.get("colada_min", 30)) / 60 * hourly_cost + float(params.get("packaging_molde", 1.5)))
            unit_price = unit_cost / (1 - mold_margin)
            lines.append({"concepto": f"Molde de silicona «{name}»", "cantidad": units, "unidad": "ud",
                          "precio_unitario": round(unit_price, 2), "importe": round(units * unit_price, 2), "coste": round(units * unit_cost, 2)})
    if float(project.get("horas_consultoria") or 0):
        h = float(project["horas_consultoria"])
        lines.append({"concepto": "Consultoría y asesoría", "cantidad": h, "unidad": "h", "precio_unitario": rates["tarifa_hora"],
                      "importe": round(h * rates["tarifa_hora"], 2), "coste": round(h * hourly_cost, 2)})
    for workshop in project.get("talleres", []):
        h, students = float(workshop.get("horas") or 0), float(workshop.get("alumnos") or 0)
        if h:
            lines.append({"concepto": f"Taller «{workshop.get('titulo') or 'Taller práctico'}»" + (f" · {workshop['fecha']}" if workshop.get("fecha") else ""),
                          "cantidad": h, "unidad": "h", "precio_unitario": rates["tarifa_taller_hora"],
                          "importe": round(h * rates["tarifa_taller_hora"], 2), "coste": round(h * hourly_cost, 2)})
        if students:
            lines.append({"concepto": "Materia prima y material por alumno", "cantidad": students, "unidad": "alumno",
                          "precio_unitario": rates["material_alumno"], "importe": round(students * rates["material_alumno"], 2),
                          "coste": round(students * rates["material_alumno"] * 0.7, 2)})
    km = float(project.get("desplazamiento_km") or 0)
    if km:
        lines.append({"concepto": "Desplazamiento", "cantidad": km, "unidad": "km", "precio_unitario": rates["km_eur"],
                      "importe": round(km * rates["km_eur"], 2), "coste": round(km * rates["km_eur"], 2)})
    subtotal = round(sum(l["importe"] for l in lines), 2)
    cost = round(sum(l["coste"] for l in lines), 2)
    tax = round(subtotal * rates["igic_servicios"] / 100, 2)
    return {"lineas": lines, "subtotal": subtotal, "igic": tax, "igic_pct": rates["igic_servicios"], "total": round(subtotal + tax, 2),
            "coste": cost, "margen_pct": round((subtotal - cost) / subtotal * 100, 1) if subtotal else None}


def consulting(mold_view: dict, general: dict) -> dict:
    data = _load()
    rates = data["consultoria"]["tarifas"]
    projects = [{**p, "presupuesto": quote(p, rates, mold_view, general)} for p in data["consultoria"]["proyectos"]]
    return {"proyectos": projects, "tarifas": rates, "estados": STATES, "tipos": PROJECT_TYPES,
            "moldes": sorted(mold_view.get("moldes", {})), "cursos": [{"id": c["id"], "titulo": c["titulo"]} for c in data["cursos"]]}


def save_project(request: object) -> dict:
    if not isinstance(request, dict):
        raise ValueError("Solicitud no válida.")
    with LOCK:
        data = _load()
        consult = data["consultoria"]
        if "tarifas" in request:
            for key, value in (request["tarifas"] or {}).items():
                if key not in DEFAULT_RATES:
                    raise ValueError("Tarifa desconocida.")
                consult["tarifas"][key] = _num(value)
        if request.get("borrar"):
            consult["proyectos"] = [p for p in consult["proyectos"] if p.get("id") != request["borrar"]]
        elif "proyecto" in request:
            raw = request["proyecto"] or {}
            client = str(raw.get("cliente", "")).strip()[:120]
            if not client:
                raise ValueError("Indica el cliente.")
            ident = str(raw.get("id") or "")
            if not ident:
                n = len(consult["proyectos"]) + 1
                ident = f"{date.today().year}-{n:03d}"
                while any(p["id"] == ident for p in consult["proyectos"]):
                    n += 1
                    ident = f"{date.today().year}-{n:03d}"
            if not re.fullmatch(r"[0-9A-Za-z-]{1,20}", ident):
                raise ValueError("Número de proyecto no válido.")
            project = {
                "id": ident, "cliente": client, "contacto": str(raw.get("contacto", ""))[:200],
                "fecha": str(raw.get("fecha") or date.today().isoformat())[:10],
                "estado": raw.get("estado") if raw.get("estado") in STATES else "propuesta",
                "tipo": raw.get("tipo") if raw.get("tipo") in PROJECT_TYPES else PROJECT_TYPES[0],
                "descripcion": str(raw.get("descripcion", ""))[:3000],
                "moldes_existentes": [{"carpeta": str(m.get("carpeta", ""))[:120], "unidades": _num(m.get("unidades"), 0, 10_000)}
                                      for m in (raw.get("moldes_existentes") or []) if m.get("carpeta")][:40],
                "moldes_nuevos": [{"nombre": str(m.get("nombre", ""))[:120] or "Molde a medida", "unidades": _num(m.get("unidades"), 0, 10_000),
                                   "gramos": _num(m.get("gramos")) or None, "horas": _num(m.get("horas")) or None,
                                   "silicona_g": _num(m.get("silicona_g")) or None, "horas_diseno": _num(m.get("horas_diseno")) or None}
                                  for m in (raw.get("moldes_nuevos") or [])][:40],
                "horas_consultoria": _num(raw.get("horas_consultoria"), 0, 10_000),
                "talleres": [{"titulo": str(t.get("titulo", ""))[:120], "fecha": str(t.get("fecha", ""))[:10],
                              "horas": _num(t.get("horas"), 0, 1000), "alumnos": _num(t.get("alumnos"), 0, 1000),
                              "curso": str(t.get("curso", ""))[:60]} for t in (raw.get("talleres") or [])][:20],
                "desplazamiento_km": _num(raw.get("desplazamiento_km"), 0, 100_000),
                "entregables": [{"texto": str(e.get("texto", ""))[:200], "hecho": bool(e.get("hecho"))}
                                for e in (raw.get("entregables") or []) if str(e.get("texto", "")).strip()][:40],
                "notas": str(raw.get("notas", ""))[:3000],
            }
            for i, existing in enumerate(consult["proyectos"]):
                if existing.get("id") == ident:
                    consult["proyectos"][i] = project
                    break
            else:
                consult["proyectos"].append(project)
            request["_id"] = ident
        _save(data)
    return {"ok": True, "id": request.get("_id")}
