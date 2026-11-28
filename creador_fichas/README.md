# Creador de fichas técnicas

Para **generar automáticamente con Codex**, abrir [INICIAR_CREADOR.cmd](INICIAR_CREADOR.cmd) en Windows (o ejecutar [INICIAR_CREADOR.ps1](INICIAR_CREADOR.ps1)) y visitar **http://127.0.0.1:8765/catalogo** en el navegador de este equipo. La pestaña **Índice de elaboraciones** muestra una imagen por ficha y abre la ficha seleccionada; **Subir foto / crear ficha** contiene el editor; **Catálogo de fichas** muestra las seis fichas iniciales y las nuevas con la misma estructura. Requiere Codex CLI instalada y autenticada. El servidor sólo escucha en la dirección local; no almacena permanentemente las fotos ni las respuestas hasta que se pulsa **Añadir al catálogo**. Al pulsar **Generar ficha con Codex**, envía la primera foto al servicio de Codex mediante la CLI y recibe una propuesta estructurada. No envía nada antes de pulsar.

**En Codex, pulsar el enlace del archivo .cmd abre su código; no lo ejecuta.** Para arrancarlo manualmente, usa «Mostrar en carpeta» y haz doble clic en INICIAR_CREADOR.cmd desde el Explorador de Windows. Si el servidor ya está activo, basta con recargar la pestaña http://127.0.0.1:8765/.

Si se abre [CREADOR_FICHAS.html](CREADOR_FICHAS.html) directamente como archivo, sigue funcionando para editar, guardar y exportar, pero la generación automática indica claramente que necesita el servidor local. Un HTML descargado puede compartirse y abrirse en móvil, pero **no genera con Codex desde el móvil sin un servicio accesible y autenticado**.

1. Añadir una foto. El sabor es opcional: en blanco, Codex propone uno.
2. Pulsar **Generar ficha con Codex**. La propuesta trae nombre, sabores, capas, fórmulas en gramos, proceso, montaje, controles y alérgenos previstos.
3. Editar cualquiera de esos campos; añadir fotos, capas o ingredientes si hace falta.
4. Descargar la ficha HTML para compartirla o imprimirla. **Guardar borrador** permite retomarlo; **Abrir borrador** lo restaura.
5. Tras revisar la propuesta, pulsar **Añadir al catálogo**: incorpora un ensayo no liberado a `../fichas/recetas.json`, guarda sus imágenes por hash en `../fichas/imagenes/` y regenera las vistas de escritorio y móvil. Si trabajas desde la pestaña del catálogo, al añadirla vuelve automáticamente a la ficha nueva. El archivo móvil autocontenido se encuentra en `../fichas/FICHAS_PRODUCCION_MOVIL.html`. El código se asigna automáticamente si se deja en blanco; repetir la misma ficha no duplica la entrada y un código usado por otra ficha se rechaza. No registra un producto comercial en `brainspark_products.catalog` ni publica nada.
6. Como alternativa, **Descargar encargo para Codex** crea un JSON con los datos y fotos incrustadas para adjuntarlo a esta conversación y hacer la revisión aquí.

## Edición de fichas incorporadas

En **Índice de elaboraciones**, todas las fichas muestran **Editar ficha**. El editor recupera imágenes, fórmulas, montaje y controles y guarda sobre el mismo código; después regenera las vistas local y móvil. Para las seis fichas iniciales `P20-01` a `P20-06`, carga como imagen editable únicamente el recorte individual que ya mostraba su ficha, no el cartel completo. El código no se puede cambiar durante la edición y un reintento no duplica la ficha.

La foto no permite **conocer** ingredientes o pesos reales. Codex genera una **hipótesis de receta** para ensayar, nunca una reconstrucción verificada. La herramienta señala datos pendientes y sólo cambia de BORRADOR a COMPLETA PARA ENSAYO cuando hay nombre, imagen, capas, gramos, ingredientes, procesos, montaje y alérgenos. **Completa para ensayo no significa liberada para venta**: el obrador debe confirmar volumen y material del molde, rendimientos reales, alérgenos, trazabilidad y vida útil.

Las imágenes permanecen en la memoria de la página hasta que el usuario descarga un archivo, pulsa generación o añade la ficha al catálogo. El servidor guarda la primera imagen sólo en un directorio temporal durante la llamada a Codex y la elimina al terminar. Al pulsar **Añadir al catálogo**, conserva las imágenes de esa ficha dentro del catálogo local. No usa almacenamiento automático del navegador. El JSON exportado puede contener fotos grandes: compartirlo como documento, no pegar su contenido en un mensaje. Revisar que las fotos no muestren datos personales.
# Acceso móvil por invitación

El creador puede compartirse mediante un portal autenticado separado:

1. Ejecuta `INICIAR_PORTAL_COMPARTIDO.cmd`.
2. Abre `private/ADMIN_INICIAL.txt` y usa la cuenta inicial en `http://127.0.0.1:8766/login`. El archivo se elimina tras ese primer acceso correcto.
3. Como administrador, abre `/acceso/admin` y crea una invitación de lectura o de edición. El enlace caduca en siete días y sólo se acepta una vez; el invitado elige un usuario y una contraseña de al menos 12 caracteres.
4. Dentro del catálogo, el botón **Perfil** muestra el usuario y su permiso. La cuenta `admin` dispone de **Administrar invitaciones**, con las pestañas **Crear código** y **Aceptar invitación**. También se puede introducir directamente un código desde la pantalla de acceso.
4. `PUBLICAR_ENLACE_TEMPORAL.cmd` crea un enlace HTTPS temporal de Cloudflare hacia el portal protegido. No apunta directamente al servidor que ejecuta Codex.

Las cuentas de lectura acceden al catálogo, índice, fichas, glosario e imágenes. Las cuentas de edición también pueden generar y modificar fichas. Las sesiones caducan a las 12 horas. El enlace temporal depende de que el ordenador, el servidor, el portal y el túnel permanezcan activos; para un servicio permanente se necesita un túnel administrado y un dominio.

# Etiquetas y alérgenos

Pestaña **Etiquetas** del catálogo (`/etiquetas`): ingredientes por peso, alérgenos, trazas, QUID, nutrición, lote y caducidad, más el cartel de alérgenos para la vitrina. Documentación completa en [ETIQUETAS.md](ETIQUETAS.md).

# Profesor virtual

Panel «Profesor · BrainSpark» en cada lección de la Escuela. Es una extensión de BrainSpark (`POST /api/profesor` en 127.0.0.1:8300). Regla inquebrantable: solo usa fuentes contrastadas y cita cada dato. Detalle técnico en `C:\BRAIN_SPARK_LAB\RESULTADO_NEXUS-PROFESOR-001.md`; el corpus está en `profesor.py`.

# Taller de moldes

Pestaña «Taller de moldes»: idea → Tripo → revisión técnica del 3D → MoldBoxer → impresión y coste → silicona. Detalle en [TALLER_MOLDES.md](TALLER_MOLDES.md).

# Bombón arquitectónico

Pestaña **Moldes › Bombón arquitectónico** (`/edificio`): de las fotos de un edificio a un bombón paramétrico con STL para MoldBoxer. Todo se calcula en el navegador (manifold-3d en WebAssembly + three.js de `/vr`); no envía nada al servidor ni a internet.

1. **Referencias:** subir, arrastrar o pegar (Ctrl+V) una vista superior (satélite sin etiquetas, con la barra de escala) y un alzado. Un enlace de Google Maps abre la vista satélite para capturarla; los enlaces a imágenes de otras webs los bloquea la política de contenido, así que se pegan como captura.
2. **Planta:** calibrar con la barra de escala, trazar el contorno real (no suponer un rectángulo) y alinear el eje largo con X.
3. **Alturas:** calibrar el alzado con los dos extremos del edificio a ras de suelo y dibujar el perfil del tejado (recta, suave, cóncava, convexa); cada altura vale para todo el fondo de la planta.
4. **Fachadas:** huecos rebajados y relieves, con serie rápida para filas de ventanas.
5. **Salientes:** triangulares (ángulo con la fachada), trapecio o rectangulares, con terraza, huecos y **zócalo** para desmoldar.
6. **Base y molde:** escala (mm/m o largo objetivo), base de roca, losa o ninguna, y comprobaciones de moldeo (detalles < 1,2 mm, pretil fino, salientes sin zócalo, cavidad, límite de 260 mm de la impresora).

El proyecto se guarda en el navegador y se exporta/importa como JSON (con fotos y calibraciones). Plantilla incluida: Hotel Puntagrande (El Hierro). Archivos: `BOMBON_EDIFICIO_LOCAL.html` y `bombon_edificio/` (`geometria.js` es el núcleo y se puede usar desde Node). Pruebas: `python -m unittest test_bombon_edificio`. Es la única página con `'wasm-unsafe-eval'` en su política de contenido. En el portal compartido queda oculta para las cuentas de lectura, como el resto de Moldes.

## Bombón arquitectónico · análisis automático

En **1 · Referencias**, **Analizar automáticamente** encadena seis pasos (`POST /api/edificio`, módulo `edificio_auto.py`):

1. **Identificar** (a partir del nombre que escribas en «¿Qué edificio es?», de la foto o de los dos) con Codex CLI y búsqueda web en vivo (`-c web_search="live"`, sandbox de solo lectura): nombre, dirección, coordenadas, plantas, altura y fuentes. Si no está seguro, pide una pista o las coordenadas / enlace de Google Maps.
2. **Contrastar** con BrainSpark (`/api/pasteleria/investiga`), con fuentes. Si BrainSpark no está arrancado, se sigue sin él.
3. **Mapa:** contorno real del edificio en OpenStreetMap (Overpass) y vista aérea de Esri World Imagery ya calibrada (sin marcar la escala a mano). Si OSM no tiene el edificio, se traza sobre la vista aérea.
4. **Montar:** planta alineada, altura (OSM > Codex > 2 plantas por defecto), ventanas por planta y puerta, escala a ≈ 45 mm. Todo editable.
5. **Medios libres:** fotos y vídeos de Wikimedia Commons, con autor y licencia.
6. **Vídeos de dron:** búsqueda en YouTube con `yt-dlp`. Solo se descargan y se extraen fotogramas (ffmpeg) de los vídeos con licencia **Creative Commons**; del resto se da el enlace.

Requisitos en este PC: Codex CLI autenticado (ya usado por el creador), y para los vídeos `winget install yt-dlp.yt-dlp` y `winget install Gyan.FFmpeg`. Sin ellos, el resto del análisis funciona igual.

**Frontera de red (cambio decidido el 2026-11-25):** `edificio_auto.py` es el único módulo de Pastelería que sale a internet por sí mismo, y solo a overpass-api.de, server.arcgisonline.com, commons/upload.wikimedia.org y YouTube (vía yt-dlp). No guarda nada en disco. Atribución obligatoria al usar los resultados: «© colaboradores de OpenStreetMap (ODbL)», «Esri, Maxar, Earthstar Geographics» y el autor/licencia de cada foto o vídeo libre. Pruebas: `python -m unittest test_edificio_auto test_bombon_edificio`.

### Vistas y bombón de fachada (2026-11-25)

Tras localizar el edificio, el análisis reúne todas las vistas que encuentra (tu foto, la vista aérea, fotos libres de Commons y fotogramas de vídeos con licencia libre) y Codex las clasifica: vista superior, fachada frontal, lateral, oblicua… (`accion: "vistas"`, sin búsqueda web). Después decide el tipo de bombón:

- **Hay contorno en planta (OpenStreetMap):** edificio en 3D; la mejor fachada frontal queda como alzado en «3 · Alturas».
- **Solo se ve la fachada:** **bombón de fachada en relieve.** La silueta de la fachada (paredes y remate del tejado) es el contorno del bombón y la fachada, con ventanas y puertas rebajadas y carteles en relieve, es su cara superior. Se ajusta en «2 · Contorno» sobre la propia foto (ya calibrada) y en «6 · Base y molde» (grosor, bisel, lado mayor).

El tipo se puede cambiar a mano en «6 · Base y molde» sin perder el otro. Pruebas: `python -m unittest test_edificio_auto test_bombon_edificio`.

### Detalles desde la foto y Limpiar (2026-11-25)

Codex analiza cada foto frontal con más detalle y el bombón lo reproduce:

- **Huecos con marco y alféizar** en relieve cuando la foto los muestra.
- **Volúmenes de la fachada** (saliente, balcón, cornisa, banda, zócalo, escalera, barandilla, rehundido), cada uno a su nivel de relieve; se editan en «4 · Fachadas › Volúmenes de la fachada».
- **Material del muro** → textura grabada: piedra (hiladas irregulares) o ladrillo (aparejo), en «6 · Base y molde › Textura del muro». En el 3D cada muro lleva su aparejo y deja una esquinera lisa, más ancha en las esquinas agudas, para que el sólido siga cerrado.
- **Edificio 3D:** los huecos reales de la mejor fachada se colocan en la pared que le corresponde y **el perfil del tejado sale de la silueta** de esa fachada (tramos altos, curvas del remate).
- Tarjeta **«Detalles desde una foto»** en «4 · Fachadas»: analiza cualquier foto de frente y la aplica a la cara (modo fachada) o a la pared elegida (3D).
- Botón **Limpiar** (arriba): borra fotos, contorno, análisis, detalles y lo guardado en el navegador para empezar de cero. No toca los STL ni JSON descargados.

Pruebas: `python -m unittest test_edificio_auto test_bombon_edificio` (incluye un barrido de plantas agudas, en L y horarias con piedra y ladrillo).
