# Pastelería 2.0 · Bobmoulds — Dossier completo del proyecto

> Documento fuente para preparar una presentación detallada (pensado para cargarlo en un cuaderno tipo NotebookLM).
> Estado a 5 de octubre de 2026. Autor del proyecto: Chago (Canarias).
> Todo lo descrito funciona hoy como prototipo operativo local, con pruebas automáticas (90 pruebas en verde).

---

## 1. Qué es, en una frase

**Pastelería 2.0 / Bobmoulds** es una plataforma de pastelería profesional que une en un solo sistema el **diseño y la fabricación de moldes de silicona propios**, las **fichas técnicas de producción**, el **conocimiento técnico** (glosario, maridaje, material), la **práctica inmersiva en realidad virtual**, el **control de costes y la validación en obrador**, una **escuela** y la **consultoría**, en **6 idiomas** y con un **segundo cerebro de IA** (BrainSpark).

## 2. El problema que resuelve

- Un pastelero que crea entremets con formas propias depende de **moldes genéricos**, de **recetas dispersas** y de su memoria para temperaturas, tiempos y costes.
- Las fichas suelen estar en papel o PDF: no se reescalan, no se validan con datos reales y no dicen cuánto cuesta cada pieza.
- Formar a un equipo o a alumnos exige tiempo de obrador, materia prima y errores que cuestan dinero.
- Quien diseña moldes no suele saber cuánto le cuesta realmente cada molde (filamento, luz, máquina, silicona, tiempo).

**Pastelería 2.0 conecta todo el ciclo:** idea → molde → ficha → práctica → lote real → coste y precio → enseñanza → venta.

## 3. El negocio detrás (Bobmoulds)

- **Moldes propios de silicona alimentaria**: formas 3D a partir de fotos o ideas (Tripo 3D) → Blender con el complemento MoldBoxer (máster, base, caja de colada y clips) → impresión 3D → silicona alimentaria certificada **Oh! Mold (Grupo Horeca, CE)**.
- Ya hay **ventas reales**: pedidos de unos 20 moldes, de los que se hacen 4–5 contramoldes por pedido; el molde de piña se vende a 25 €.
- Capacidad actual: **2 impresoras 3D**, con plan de añadir 2 más. Objetivo de producción: 10–20 moldes al día, con picos de 40.
- Líneas de negocio previstas:
  1. **Venta de moldes** (catálogo propio y a medida).
  2. **Escuela / formación** (cursos y talleres).
  3. **Consultoría**: diseñador de moldes contratado por proyecto para pastelerías, hoteles y obradores.
- Intención de presentar el proyecto a un **pastelero de renombre** como oportunidad de negocio.

## 4. Cifras del proyecto hoy

| Elemento | Cantidad |
|---|---|
| Fichas técnicas de entremets (P20-01 a P20-17) | 17 |
| Moldes en la carpeta de MoldBoxer | 41 |
| Archivos STL medidos automáticamente | 260 (≈ 7,9 GB) |
| Piezas 3D preparadas para la VR | 38 |
| Términos del glosario técnico (con método paso a paso) | 144 |
| Ingredientes en la base de maridaje | 59 (10 familias aromáticas, 33 compuestos, 45 combinaciones clásicas) |
| Elementos del glosario de material | 66 en 12 categorías |
| Materias primas en el escandallo | 64 (133 ingredientes de las fichas asignados) |
| Idiomas | 6 (español, inglés, chino, francés, coreano, japonés) |
| Textos traducidos | más de 6.000 por idioma |
| Cursos de la Escuela | 4 (30 lecciones) |
| Alérgenos controlados en las etiquetas | 14 (Reglamento UE 1169/2011), con nutrición, QUID, lote y caducidad |
| Productos de marca de referencia | 206 de 27 marcas |
| Pruebas automáticas | 93 (75 de la aplicación + 18 de las fichas) + 30 del profesor en BrainSpark |

## 5. Cómo está construido (resumen técnico)

- **Aplicación local** en Python (sin dependencias externas para el servidor) que sirve el catálogo en `http://127.0.0.1:8765/catalogo`.
- **Fuente de verdad única**: `fichas/recetas.json`. Las vistas HTML se generan a partir de ella.
- **Datos auxiliares** en JSON: estado del obrador, maridaje, material, precios y escandallo, lotes, escuela, traducciones.
- **Realidad virtual** con WebXR + three.js: funciona en el navegador de las **Oculus Quest 2** sin instalar nada.
- **Portal privado por invitación** (usuarios, contraseñas, roles de lectura o edición) y **enlace público temporal** con túnel cifrado (Cloudflare).
- **Integración con BrainSpark** (el sistema de IA personal del autor): servidor MCP, notas en Obsidian y chat.
- **Seguridad**: token local para cualquier cambio, cabeceras CSP por página, los invitados no ven costes ni consultoría ni pueden hablar con BrainSpark, y se hacen copias de seguridad antes de cada cambio.
- Proyecto versionado con Git dentro de BrainSpark Lab.

---

## 6. Recorrido por el producto (pestaña a pestaña)

### 6.1 Colección (escaparate)
- Vista visual de todas las creaciones con foto, estado y alérgenos.
- Dos modos: **Escaparate** (presentación) y **Obrador** (trabajo).
- Indicadores: fichas en ensayo, probadas, liberadas y con molde vinculado.
- Filtros por estado y por alérgeno («sin gluten», «sin huevo», «sin leche», «sin frutos secos», «sin soja») y buscador.
- La «última creación» aparece destacada.

### 6.2 Fichas de producción
- Formato tipo libro, imprimible y en PDF.
- Cada ficha incluye perfil de sabor, formato de ensayo, **sección del entremet** (capas de exterior a base con gramos), ruta de producción (D−1, D0, D+1), **fórmulas en gramos** con **reescalado** por piezas, peso o volumen (×1, ×2, ×3), procesos, montaje, control de calidad, alérgenos y conservación.
- **Sección de maridaje** en cada ficha: rueda de aromas, por qué funciona y equilibrio (ácido, graso, texturas).
- **Material necesario** deducido de las técnicas de la ficha.
- **Estado de ensayo** (En ensayo → Probada → Liberada), notas de lote y **molde vinculado** con comprobación de ajuste («la ficha pide 180 g por pieza y la cavidad tiene 212 ml: encaja»).
- **Escandallo visible**: coste por pieza y PVP sugerido.
- **Modo cocina**: pantalla grande paso a paso, letra ajustable, temporizadores con aviso, casillas de verificación, pantalla siempre encendida y cierre del lote con nota.
- Versión **móvil sin conexión** (HTML y zip).

### 6.3 Crear ficha
- Se sube una foto de referencia y la IA (**Codex**) genera un **borrador de ficha** con capas, fórmulas, proceso y montaje.
- Editor completo: capas, ingredientes y gramos, reescalado automático por unidades, peso objetivo o volumen del molde.
- Botón **«¿Combinan los sabores?»** con FlavorDB2.
- Botón **«Pregunta a BrainSpark»** con el borrador como contexto.
- Al guardar, la ficha se añade al catálogo y **se traduce sola** a los otros 5 idiomas.
- Las fichas generadas son siempre **de ensayo** hasta validarlas en obrador.

### 6.4 Glosario técnico
- 144 términos de pastelería (bases, cremas, aireados, gelificados, glaseados, chocolate, azúcar, procesos…).
- Cada término tiene definición, función, control de calidad, alias, **método paso a paso** y fichas donde se usa.
- Incluye fórmulas de referencia de estudio (por ejemplo, de libros de pastelería francesa).

### 6.5 Maridaje (foodpairing)
- Basado en la teoría de **compuestos aromáticos compartidos** (Ahn et al., *Scientific Reports*, 2011) y en principios de contraste.
- **6 principios** explicados: puente aromático, contraste ácido–graso, textura, etc.
- **Explorar un ingrediente**: con qué combina y por qué.
- **Comparar** dos ingredientes.
- **¿Combinan?**: escribe ingredientes a mano y responde con datos de **FlavorDB2** (IIIT Delhi), con veredicto (sí, probable, posible, arriesgado) y compuestos comunes.
- **Colección por aromas**: las fichas agrupadas por familia aromática dominante.
- Se usa también dentro de cada ficha y en el creador.

### 6.6 Material
- Glosario de **66 elementos** en 12 categorías (medir, mezclar, tamizar, cortar, extender, moldes, decorar, chocolate, cocción, frío, higiene y **fabricar moldes propios**).
- Cada elemento indica nivel (imprescindible, recomendado o avanzado), para qué sirve, qué comprar y fuentes.
- Fuentes de escuelas y profesionales: Le Cordon Bleu (incluido Madrid), The Culinary Institute of America, Auguste Escoffier School, ICE, CALEMI y pasteleros de referencia.
- Comparativa de kits de escuela y marcado de lo que ya tienes.

### 6.7 Obrador virtual (práctica guiada)
- Se practica **cada elaboración de cada ficha**: pesar, calentar, enfriar, montar nata, emulsionar con túrmix, dosificar con manga, insertar, hornear, congelar y glasear.
- **Puntuación** de cada paso y **explicación del error** («Gelificante: un exceso deja la textura gomosa…»).
- Resultado final con estrellas, pasos a repasar y registro en la ficha.
- **Cocina realista en 3D**: encimera de mármol, azulejo, iluminación con sombras, báscula con pantalla, placa de inducción, cazo con vapor, batidora de pie, túrmix, abatidor y horno con displays, rejilla de glaseado, estantería con los botes de los ingredientes de la ficha y utensilios colgados.
- Botón **«Pide consejo a BrainSpark»** con tus fallos.
- Funciona en el ordenador y en las **Oculus Quest 2**.

### 6.8 Realidad virtual para Oculus Quest 2
Cinco modos:
1. **Vitrina**: las creaciones en pedestales a tu alrededor; las señalas para ver la ficha y el molde a tamaño real.
2. **Moldes**: todas las piezas de MoldBoxer en 3D, con volumen y silicona.
3. **Cocina con passthrough**: ves tu cocina real y la ficha flota delante, con pesos, pasos y temporizadores con vibración.
4. **Obrador**: la práctica guiada descrita arriba.
5. **Taller**: montar la sección de un entremet capa a capa en el orden correcto (ideal para alumnos).

Se controla con mandos o con las manos. Se accede por USB o por **Wi-Fi en la misma red**, solo con el navegador. Respeta el idioma y las unidades elegidas.

### 6.9 Escandallo y lotes
**Costes por ficha**
- Coste del lote y **coste por pieza** desglosado: ingredientes, mano de obra, energía (horno y abatidor), packaging (caja, base y etiqueta) y **amortización del molde**.
- **PVP sugerido** con margen e **IGIC** (7 % venta al público y 3 % venta a hostelería en Canarias).
- **Food cost** por ficha.

**Precios**
- Tabla editable con 64 materias primas (precio por kg, litro o unidad, proveedor y fecha); los 133 ingredientes de las fichas se asignan solos.

**Moldes (coste de fabricación del molde)**
- **Mide automáticamente** los 260 STL: volumen, superficie y tamaño.
- Estima los **gramos de filamento** (paredes, relleno y soportes) y las **horas de impresión**.
- **Juego impreso** (una vez por diseño): filamento, **electricidad**, **amortización y mantenimiento de la impresora** (se elige la máquina), fallos y diseño/posprocesado.
- **Cada molde de silicona**: parte del juego impreso, silicona, colada (mano de obra) y packaging.
- **PVP sugerido del molde** y comparación con tu precio real (margen real).
- Tablas editables de **impresoras** (precio, vida útil, consumo, mantenimiento, velocidad) y **filamentos** (PLA, PETG, PLA+).

**Lotes y validación**
- Registro de **lotes reales**: piezas previstas frente a obtenidas (rendimiento), **pesos y temperaturas reales** frente a los de la ficha con su desviación, **cata del 1 al 5** (sabor, textura, aspecto, desmoldado), **hasta 4 fotos** y notas.
- **Reglas de validación**:
  - *Probada*: al menos 1 lote con fotos y cata, y una cata media de 3 o más.
  - *Liberada*: al menos 2 lotes completos, cata de 4 o más en los dos últimos, pesos dentro de ±5 % y rendimiento del 90 % o más.
- El rendimiento real corrige automáticamente el coste por pieza.

### 6.10 Escuela
**Cursos con lecciones** que reutilizan todo el contenido. Tipos de lección: técnica del glosario, ficha, práctica en el obrador virtual, taller VR, material, texto propio y maridaje.

4 cursos de partida:
1. **Entremets: de la ficha al montaje** (intermedio, 12 h, 12 lecciones).
2. **Glaseados y acabados** (intermedio, 8 h, 7 lecciones).
3. **Diseña y fabrica tus moldes de silicona** (avanzado, 10 h, 6 lecciones; el método Bobmoulds de la idea al molde).
4. **Foodpairing aplicado a la pastelería** (iniciación, 4 h, 5 lecciones).

Incluye un editor para crear y ordenar cursos. Los invitados del portal pueden ver los cursos.

**Consultoría y talleres**
- Proyectos por cliente (estado, tipo, entregables).
- Incluye moldes del catálogo, **moldes a medida** (diseño, juego impreso y unidades), horas de consultoría, **talleres** (horas, alumnos y curso) y desplazamiento.
- **Presupuesto imprimible en PDF** con base imponible, IGIC, total y validez, más el margen interno solo para el autor.

### 6.11 Etiquetas y alérgenos
- **Etiqueta de cada ficha calculada desde sus ingredientes**:
  - lista ordenada por peso, con la composición de los ingredientes compuestos;
  - los **14 alérgenos** del Reglamento (UE) 1169/2011 en negrita, y las trazas;
  - **porcentaje de los ingredientes del nombre** (QUID);
  - **información nutricional por 100 g**;
  - peso neto, lote automático, **fecha de caducidad**, conservación, aviso de producto descongelado y datos del operador.
- **Imprime** en rollo de 100 × 100, 100 × 150 o 100 × 70 mm, o en hoja A4 de 8 etiquetas. Respeta el tamaño mínimo de letra legal y avisa si el texto no cabe.
- **Cartel de alérgenos** de todo el catálogo para la vitrina, que también es obligatorio en la venta sin envasar.
- **Revisión automática**: detecta alérgenos que la ficha no menciona y sus ingredientes sí contienen (por ejemplo, la soja de la lecitina de los chocolates).
- Materias primas editables con los datos de la ficha técnica de cada proveedor.
- **206 productos de marca** de referencia (Valrhona, Callebaut, Cacao Barry, Sosa, Les Vergers Boiron, Ponthier y 21 marcas más): se elige el que usas y la etiqueta toma su composición, alérgenos y nutrición.
- La etiqueta sale siempre en español y en unidades métricas; la pantalla está en los 6 idiomas.
- Detalle completo en `creador_fichas/ETIQUETAS.md`.

### 6.11b Profesor virtual (extensión de BrainSpark)
- En cada lección de la Escuela, un **profesor** que explica, pregunta, corrige con nota y guarda el progreso.
- **Regla inquebrantable: no se inventa nada.** Solo usa fuentes contrastadas (glosario con bibliografía, material con fuentes, fórmulas publicadas por escuelas, fichas técnicas de 206 productos de marca y las fichas propias) y **cita cada dato**.
  - BrainSpark lo verifica en código: una frase sin fuente o un número que no esté en la fuente se rechaza.
  - Si no tiene el dato, lo dice.
- **Fase 2 · profesor por voz:**
  - En el obrador VR anuncia cada paso y comenta los fallos en voz alta, con un comentario verificado sobre la ficha.
  - Responde a preguntas habladas con «Pregunta al profesor».
  - En la Escuela: botones 🎙 y 🔊.
  - Usa la voz española de BrainSpark (Piper) y la voz del navegador para en/fr/zh.
- **Fase 3 · avatar en el obrador VR:** el cocinero creado con Tripo, de pie a tu izquierda.
  - Se gira hacia ti y se mueve con el volumen real de su voz.
  - Marca con una flecha dorada el puesto de cada paso, y lo vuelve a señalar cuando fallas.
  - Un anillo indica su estado: verde cuando te escucha, dorado cuando consulta sus fuentes.
  - Si lo tocas con el mando, le preguntas en voz alta.
  - No dice nada nuevo: solo pone cara y gestos a lo que ya dice el profesor verificado.

### 6.11d Panadería
- Pestaña propia con:
  - calculadora en porcentaje panadero (prefermento y masa final);
  - temperatura del agua según la TMD, con calibración de la fricción;
  - plan del día;
  - editor de fichas de pan.
- 10 panes de serie en ensayo.
- Curso «Panadería: ciencia y oficio» en la Escuela.
- Práctica de pan en el obrador VR: amasado con prueba de la ventana, fermentaciones, greñado, horno y vapor.
- Fuentes fiables enlazadas: RD 308/2019 y RD 142/2026 (BOE), Codex CXS 152, BEDCA, USDA, libros abiertos de BCcampus (CC BY) y la revisión de PeerJ sobre masa madre (CC BY).
- Detalle en `creador_fichas/PANADERIA.md`.

### 6.11c Taller de moldes (creación técnica)
- **Expediente por molde en 6 etapas:** idea → modelo 3D en **Tripo** → revisión técnica → **MoldBoxer** → impresión y coste → silicona y validación.
- **Revisión automática del 3D:**
  - medidas, volumen en ml, malla cerrada, normales y nº de triángulos;
  - base plana y **retención al desmoldar**, con el tipo de molde recomendado;
  - escala al tamaño objetivo de la ficha.
- **Un clic abre el Blender de MoldBoxer** con el máster ya importado en milímetros. Las piezas exportadas se detectan solas y pasan al escandallo (filamento, horas, coste y PVP).
- **Visor 3D** de cada máster. Los 41 moldes existentes aparecen como expedientes.

### 6.12 Idiomas y unidades
- Selector en la barra superior: **español, inglés, chino, francés, coreano y japonés**. Coreano y japonés (6451 textos cada uno) se añadieron completos; el profesor responde en esos idiomas con la voz del navegador (ko-KR, ja-JP).
- Selector de unidades: **métrico (g, °C, ml, mm)** o **anglosajón (oz/lb, °F, fl oz, in)**. La conversión es correcta en rangos (82–84 °C → 180–183 °F) y en tolerancias (±2 °C → ±4 °F).
- Se aplica a todo: catálogo, fichas, glosario, maridaje, material, escandallo, escuela y VR.
- Las fichas nuevas se traducen automáticamente.

### 6.13 BrainSpark: el segundo cerebro
- **BrainSpark** es el organismo de IA personal del autor: memoria persistente, búsqueda semántica, modelos locales y en la nube, y agentes que ejecutan tareas.
- **BrainSpark conoce Pastelería**:
  - una nota por ficha en su bóveda de Obsidian, que se actualiza sola;
  - un **servidor MCP** de solo lectura con 5 herramientas: buscar fichas, ver ficha, ¿combinan?, material y estado del obrador.
- **BrainSpark dentro de Pastelería**: botón en el catálogo, el creador de fichas y el obrador VR. Tiene un modo «a fondo» que investiga en los archivos del proyecto antes de responder.

### 6.14 Compartir
- **Portal privado** con invitaciones de un solo uso (7 días), roles de lectura o edición, y usuario y contraseña propios.
- **Enlace HTTPS temporal** para enseñarlo desde cualquier lugar mientras el ordenador esté encendido.
- **Wi-Fi local** para la VR.

---

## 7. Flujo de trabajo completo (la historia para la presentación)

1. **Idea**: una foto o un boceto.
2. **Molde**: Tripo 3D → Blender + MoldBoxer → impresión 3D → silicona alimentaria. El escandallo de moldes dice cuánto cuesta y a cuánto venderlo.
3. **Ficha**: la IA propone un borrador; el maridaje comprueba que los sabores combinan; el editor ajusta capas y gramos al volumen real del molde.
4. **Práctica**: el obrador virtual y la VR permiten ensayar sin gastar materia prima.
5. **Lote real**: fotos, pesos, temperaturas y cata → la ficha pasa de *En ensayo* a *Probada* y a *Liberada*.
6. **Coste y precio**: el escandallo calcula el coste por pieza y el PVP con datos reales.
7. **Etiqueta**: ingredientes, alérgenos, nutrición, lote y caducidad, listos para imprimir y vender.
8. **Enseñar**: la Escuela convierte fichas y técnicas en cursos; los talleres se presupuestan en minutos.
9. **Vender**: moldes, cursos y consultoría (la tienda web es el siguiente paso).
10. **Todo en 6 idiomas** y con BrainSpark como memoria y asesor.

## 8. Qué lo hace diferente

- **Molde + ficha + práctica en un solo producto**: cada molde viene con su receta técnica, su visor 3D y su práctica guiada.
- **Realidad virtual útil en el obrador** (passthrough en la cocina real), no solo como demostración.
- **Coste real del molde**: filamento, luz, horas de máquina y amortización calculados desde los propios STL.
- **Etiquetado legal automático**: alérgenos, nutrición y caducidad salen de la propia ficha, sin copiar a mano.
- **Validación con datos**: una ficha no se «libera» sin lotes, fotos, cata y pesos dentro de tolerancia.
- **Ciencia del sabor** integrada (FlavorDB2) en la creación de fichas.
- **Multilingüe con unidades** para mercados internacionales (EE. UU., China, Francia).
- **IA en local y con memoria** (BrainSpark), sin depender de la nube para lo esencial.
- **Hecho y probado**: 90 pruebas automáticas y copias de seguridad antes de cada cambio.

## 9. Público y casos de uso

- **Pastelerías y obradores** que quieren formas propias y fichas fiables.
- **Hoteles y restauración** (buffets de postres, moldes exclusivos, formación del equipo).
- **Escuelas y alumnos** de pastelería (cursos, práctica VR, taller de montaje).
- **Pasteleros creativos** que quieren diseñar y vender sus propios moldes.
- **Mercado internacional** gracias a los 6 idiomas y las unidades anglosajonas.

## 10. Estado honesto

- **Prototipo operativo local**: funciona entero en el ordenador del autor; no está publicado como web permanente.
- **Fichas**: las 17 están **en ensayo**; son propuestas técnicas hasta validarlas en obrador (rendimiento, inocuidad, alérgenos y vida útil).
- **Precios**: los de ingredientes, impresoras y filamento son **orientativos** hasta cargar albaranes reales.
- **Silicona**: en moldes sin dato en el nombre del archivo se **estima** por el tamaño de la pieza.
- **IGIC**: tipos según la normativa canaria publicada (7 % al público y 3 % entre empresas para repostería); conviene confirmarlo con la gestoría.
- **Etiquetas**: composición, alérgenos y valores nutricionales de las materias primas son **orientativos** hasta confirmarlos con las fichas técnicas de los proveedores; faltan los datos del operador; la vida útil de 3 días es de partida.
- **Exportaciones sin conexión** (PDF/HTML móvil): solo en español.
- **Seguridad alimentaria**: silicona certificada; la vida útil de cada postre debe validarse con evaluación documentada.

## 11. Próximos pasos (hoja de ruta)

1. **Cargar datos reales**: precios de ingredientes, impresoras, filamento y precios de venta de moldes; datos de empresa y fichas técnicas de proveedores para las etiquetas.
2. **Validar fichas en obrador** con lotes reales hasta liberar las primeras.
3. **Web pública permanente** con dominio propio y **tienda de moldes**: cada molde enlazado a su ficha, su visor 3D y su precio; pago con un servicio externo; el cliente que compra desbloquea la ficha completa, el modo cocina y el obrador virtual.
4. **Escuela abierta a alumnos**: usuarios, progreso, exámenes y certificado (opcional).
5. **Packaging y marca** para los moldes.
6. **Ampliar la producción**: 4 impresoras y planificación de pedidos.
7. **Presentación al pastelero de renombre** con esta plataforma como demostración.

## 12. Propuesta de estructura para la presentación (12–15 diapositivas)

1. Portada: *Pastelería 2.0 · Bobmoulds — de la idea al molde, del molde al obrador*.
2. El problema: moldes genéricos, recetas dispersas, costes desconocidos, formación cara.
3. La solución en una imagen: el ciclo idea → molde → ficha → práctica → lote → coste → escuela → venta.
4. Moldes propios: el método (Tripo 3D, Blender + MoldBoxer, impresión, Oh! Mold) y ventas actuales.
5. Fichas técnicas: reescalado, sección, modo cocina, estado de ensayo.
6. Ciencia del sabor: maridaje y FlavorDB2.
7. Obrador virtual y VR en Quest 2 (capturas de la cocina 3D y de la vitrina).
8. Escandallo: coste por pieza y coste real del molde con impresión 3D.
9. Validación con lotes reales: fotos, cata y reglas para liberar.
10. Escuela y consultoría: cursos, talleres y presupuestos.
11. Internacional: 6 idiomas y unidades anglosajonas.
12. BrainSpark: la IA que recuerda y aconseja.
13. Cifras clave (tabla del apartado 4).
14. Estado honesto y hoja de ruta.
15. Propuesta de colaboración / cierre.

## 13. Glosario rápido para el oyente

- **Entremet**: postre de varias capas (mousse, inserto, crujiente, bizcocho, glaseado) montado en molde.
- **Inserto**: capa interior congelada (cremoso, compota…) que se coloca dentro de la mousse.
- **Montaje inverso**: se monta boca abajo en el molde; la superficie visible es el fondo del molde.
- **Glaseado espejo**: cobertura brillante que se aplica a 30–32 °C sobre la pieza congelada.
- **Escandallo**: cálculo del coste de un producto para fijar su precio.
- **Food cost**: porcentaje del precio que corresponde a la materia prima.
- **Máster / juego impreso**: piezas impresas en 3D que sirven para colar la silicona del molde.
- **MoldBoxer**: complemento de Blender que genera la caja de colada del molde.
- **FlavorDB2**: base de datos científica de compuestos aromáticos (IIIT Delhi).
- **Passthrough**: modo de las Quest que muestra la habitación real a través de las cámaras.
- **IGIC**: impuesto indirecto de Canarias (equivalente al IVA).
- **MCP**: protocolo que permite a una IA consultar herramientas externas (aquí, los datos de Pastelería).
