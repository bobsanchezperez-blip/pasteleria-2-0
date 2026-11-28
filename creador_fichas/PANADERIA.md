# Panadería · Pastelería 2.0

Parte del proyecto dedicada solo a panes: pestaña **Panadería** del catálogo, curso de la **Escuela**, práctica en el **obrador VR** y **fuentes fiables**.

## 1. Pestaña Panadería (`/panaderia`)

- **Calculadora.** Eliges un pan, las piezas, el peso por pieza y la merma, y obtienes:
  - la fórmula en porcentaje panadero y en gramos;
  - el prefermento y la masa final (ya descontado el prefermento);
  - las equivalencias de levadura: fresca ×1, seca activa ×0,5, instantánea ×⅓.
- **Temperatura del agua.**
  - Fórmula: agua = TMD × n − (harina + ambiente [+ prefermento] + fricción), con n = 3, o 4 si hay prefermento.
  - Incluye un calibrador del factor de fricción de tu amasadora.
- **Plan del día.** Horario a partir de la hora de inicio, con el retardo en frío en su sitio.
- **Fichas de pan.** Editor de fórmulas propias. Las harinas tienen que sumar 100 % y el prefermento no puede llevar más harina que la fórmula.
- **Fuentes fiables.** Listado agrupado con enlace, licencia y si la fuente se ha verificado.

## 2. Datos

- `creador_fichas/panaderia.py`: cálculo, plan, validación, adaptador para la VR y textos para el profesor.
- `fichas/panes.json`: se crea al guardar el primer cambio. Mientras no exista, se usan los 10 panes de serie, todos en estado «ensayo»:
  - baguette de poolish, pan de campo de masa madre, chapata de biga, pan de molde, brioche;
  - focaccia, centeno al 70 %, pan de hamburguesa, integral al 100 % y bagel.
- `fichas/fuentes_panaderia.json`: fuentes (normativa, datos públicos, libros abiertos, ciencia revisada por pares y repositorios) y **datos verificados**. Los datos verificados son extractos comprobados en el texto oficial y son lo único de esas fuentes que usa el profesor:
  - RD 308/2019: masa madre, «elaborado con masa madre», sal, pan integral, pan común y especial;
  - RD 142/2026: cambios de 2026 en la norma del pan;
  - Codex CXS 152-1985: harina de trigo.
- Rutas:
  - `GET /api/panaderia`;
  - `POST /api/panaderia` (con token), acciones: `calcular`, `agua`, `friccion`, `guardar`, `borrar`.

## 3. Escuela y profesor

- **Curso «Panadería: ciencia y oficio»** (16 h): 6 lecciones de texto, dos prácticas en el obrador (PAN-01 y PAN-02) y una guía de la pestaña. Se añade una sola vez a los cursos que ya existían.
- **Corpus del profesor:** incorpora las fichas de pan (como «ficha propia en ensayo»), los datos normativos verificados con su enlace y las lecciones.
- **Mismas reglas de siempre:** sin fuente, el profesor no responde, y cada dato va citado.

## 4. Obrador VR de pan

- **Dónde aparecen:** los panes salen en el selector del obrador.
- **Pasos:**
  - pesar los ingredientes del prefermento y de la masa final;
  - elegir la maduración del prefermento;
  - elegir la temperatura del agua (calculada con la fórmula de la TMD);
  - **amasar** hasta superar la prueba de la ventana (en centeno, mezclar sin buscar el velo);
  - elegir la fermentación en bloque.
- **Formado y horneado:**
  - elegir el retardo en frío (si lo hay), la fermentación final y el greñado;
  - programar el horno y elegir el vapor;
  - elegir la temperatura interna que indica que el pan está cocido.
- **Respuestas:** las correctas salen siempre de la ficha. El profesor comenta los fallos con las fuentes.

## 5. Derechos de autor

Modernist Bread (copia del usuario), Hamelman, Calvel y Suas figuran solo como bibliografía de consulta. No se reproducen sus recetas ni sus textos. Los PDF de Modernist Bread son imágenes escaneadas, sin texto que se pueda buscar.

## 6. Pruebas

`test_panaderia.py` (7 pruebas) cubre:
- el escalado y el prefermento;
- el agua y la fricción;
- el plan;
- la edición;
- las rutas con token;
- la VR;
- el curso, el corpus y las fuentes.

## 7. Obrador: estantería de ingredientes y horno de pisos

- **Estantería (pared derecha):**
  - Tiene todos los ingredientes de la receta elegida (pastelería o pan), hasta 24 botes con etiqueta y color según el ingrediente.
  - Los demás ingredientes de la receta sirven de distractores.
- **Coger antes de pesar:**
  - Cada paso «Pesa…» empieza con «Coge el ingrediente». La báscula no se activa hasta coger el bote correcto, y el profesor señala la estantería.
  - Si coges uno equivocado, el panel dice cuál es y cuál buscas, y el paso pierde 15 puntos por cada error.
  - Cada bote correcto se queda en la mesa, en fila, como mise en place.
- **Horno de pisos (pared izquierda):**
  - Tres cámaras con cristal, panel con pantalla, botón de vapor, campana y pala de madera.
  - Con los panes, el horneado, el vapor y la temperatura interna se hacen en este horno: muestra la temperatura elegida, se ilumina al hornear y suelta vapor si eliges «Con vapor».
  - Las recetas de pastelería siguen usando el horno de convección.
