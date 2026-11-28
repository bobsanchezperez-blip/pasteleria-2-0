# Taller de moldes

Pestaña **Taller de moldes** del catálogo (`/taller`). Es la parte técnica de creación: cada molde tiene su **expediente** y avanza por 6 etapas.

| Etapa | Qué haces | Qué hace la app |
|---|---|---|
| 1 · Idea | Nombre, ficha vinculada, tamaño objetivo (alto, lado mayor o ml), cavidades e idea | Propone el texto para Tripo («Proponer texto»), lo copia y abre tripo3d.ai |
| 2 · Modelo 3D | Descargas el modelo de Tripo (STL, OBJ o GLB, máx. 80 MB) y lo arrastras | Lo guarda en `fichas/taller/<molde>/fuente.*` |
| 3 · Revisión técnica | Ajustas la escala o el eje vertical si hace falta | Ver tabla de la revisión técnica |
| 4 · MoldBoxer | Generas y exportas el molde | Abre el Blender de MoldBoxer con el máster importado en milímetros y te dice en qué carpeta exportar |
| 5 · Impresión y coste | Anotas impresora, filamento e incidencias | Muestra piezas, filamento, horas, silicona, coste y PVP del escandallo |
| 6 · Silicona y validación | Colada, desmoldeo y prueba con la elaboración | Estados «Silicona colada» y «Validado» |

**Qué hace la revisión técnica (etapa 3):**
- Mide el modelo y comprueba que la malla está cerrada, que tiene base plana y cuánta retención tendrá al desmoldar.
- Lo escala al tamaño objetivo, lo centra y lo apoya en Z = 0.
- Guarda el máster `master_<molde>_<ml>ml.stl` y una vista 3D ligera.

## Comprobaciones técnicas (etapa 3)

- **Estanca:** todos los bordes compartidos por dos triángulos. Si no, hay que reparar la malla antes de MoldBoxer.
- **Normales invertidas:** volumen negativo; se recalculan en Blender.
- **Triángulos:** más de 500.000 hace lento a MoldBoxer; conviene diezmar a unos 200.000.
- **Base plana:** % de la huella apoyada en el plano inferior. Por debajo del 15 % conviene cortar una base.
- **Retención:** % de la superficie que mira hacia abajo, que es lo que sujeta la pieza al desmoldar.
  - Por encima del 12 % se recomienda «two parts» o «direct skin».
  - Es un umbral orientativo.
- **Escala:** Tripo exporta sin unidades reales. La escala sale del tamaño objetivo (alto, lado mayor o volumen) o se pone a mano.
- **Eje vertical:** los GLB y glTF tienen Y hacia arriba y se giran a Z; los STL de impresión ya vienen en Z.

## MoldBoxer

- MoldBoxer (MOLDBOXER, S.L., v2.3.2) es un complemento comercial de Blender con cuenta propia. **El taller no lo modifica ni lo automatiza.**
- Solo abre `Descargas\MoldboxerBlender\Moldboxer Blender\blender.exe` con `taller_blender.py`. Ese script:
  - pone la escena en milímetros;
  - importa el máster;
  - deja una nota «LEEME_Bobmoulds» con la carpeta de exportación.
- Otra ruta de Blender: variable de entorno `BOBMOULDS_BLENDER`.
- **Exporta siempre en** `Descargas\moldboxer\<molde>`. Así el escandallo mide las piezas y el obrador VR las encuentra.
- Los 41 moldes que ya había en esa carpeta aparecen como expedientes «de MoldBoxer», con su vista 3D y su coste.

## Archivos

- `taller.py`: lectura de STL, OBJ y GLB, revisión, escala, vista previa y expedientes.
- `TALLER_LOCAL.html`: la página, con visor three.js.
- `taller_blender.py`: preparación de la escena en Blender.
- `test_taller.py`: 5 pruebas.
- Datos: `fichas/taller_moldes.json` (expedientes) y `fichas/taller/<molde>/` (fuente, máster y vista).
