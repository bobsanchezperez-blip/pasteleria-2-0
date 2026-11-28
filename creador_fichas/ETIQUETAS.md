# Etiquetas y alérgenos

Módulo de etiquetado de Pastelería 2.0 (pestaña **Etiquetas** del catálogo, `http://127.0.0.1:8765/etiquetas`).
Calcula la etiqueta de cada ficha a partir de sus ingredientes y la deja lista para imprimir.

## Dónde se abre

- Pestaña **Etiquetas** en la barra de secciones del catálogo.
- Botón **«Etiqueta y alérgenos →»** dentro de cada ficha (junto a «Registrar lote real →»).
- Directo a una ficha: `/etiquetas?id=P20-01`. Directo a una vista: `/etiquetas?vista=matriz` (`etiqueta`, `matriz`, `materias`, `empresa`).

## Qué calcula

- **Lista de ingredientes** ordenada de mayor a menor peso en una pieza.
  - Usa la parte de cada elaboración que entra en la pieza: `uso_g / gramos de la elaboración / piezas`.
  - Las materias primas son las mismas del escandallo (`escandallo.match`). La «masa de gelatina 1:5» se reparte en gelatina (1/6) y agua (5/6).
  - Los ingredientes compuestos llevan su composición entre paréntesis, por ejemplo «chocolate blanco (azúcar, manteca de cacao, leche entera en polvo, emulgente: lecitina de soja…)».
  - El agua añadida se omite si es menos del 5 % del producto.
- **Alérgenos resaltados** en negrita y mayúsculas dentro de la lista. Son los 14 del Reglamento (UE) 1169/2011: gluten, crustáceos, huevo, pescado, cacahuete, soja, leche, frutos de cáscara, apio, mostaza, sésamo, sulfitos, altramuces y moluscos. «Leche de coco» no se marca como leche.
- **Trazas** («Puede contener trazas de…»): salen de la materia prima, por ejemplo leche en el chocolate negro, y de lo que marques por contaminación cruzada en tu obrador.
- **QUID** (porcentaje de los ingredientes que aparecen en el nombre): se calcula solo, comparando el nombre de la ficha con la primera palabra significativa de cada ingrediente. Ejemplo: «Miel y vainilla» → miel 4,4 %, extracto de vainilla 0,4 %. Se puede cambiar a mano; «Porcentajes automáticos» vuelve al cálculo.
- **Información nutricional por 100 g**: energía en kJ y kcal, grasas, saturadas, hidratos, azúcares, proteínas y sal.
  - Redondeo según la guía de la Comisión Europea (<0,5 g; <0,1 g en saturadas; sal con 2 decimales por debajo de 1 g).
  - En las etiquetas de 100 × 100 y 100 × 150 sale en tabla; en las de 100 × 70 y A4 va en formato lineal.
- **Lote** automático `ID-AAMMDD` según la fecha de elaboración. Sugiere los lotes registrados en el escandallo.
- **Fecha de caducidad** = elaboración + vida útil (3 días por defecto).
- **Peso neto**: el de la ficha (`gramos_por_unidad`). Avisa si el que escribes se aleja más de un 10 % del calculado.
- **Descongelado**: añade «· descongelado» a la denominación y «Producto descongelado. No volver a congelar.».
- **Operador**: nombre o razón social, dirección, n.º RGSEAA y contacto, al pie de cada etiqueta.

## Vistas

1. **Etiqueta**
   - Elige la ficha, la fecha, el lote, las copias y el formato.
   - Edita los datos fijos de la ficha: denominación de venta, peso neto, vida útil, conservación, modo de empleo, descongelado, si incluye nutrición, trazas e ingredientes con porcentaje.
   - Muestra la vista previa a tamaño real y una revisión antes de imprimir.
2. **Alérgenos del catálogo**: matriz de las 17 fichas por los 14 alérgenos (● contiene, ○ trazas). Se imprime como cartel A4 apaisado para la vitrina o el mostrador; también es obligatoria para lo que se vende sin envasar.
3. **Materias primas**: en cada una se editan la denominación en la etiqueta, la composición, los alérgenos, las trazas y los valores por 100 g. Pasan de «por confirmar» a «confirmado» al guardar.
4. **Productos de marca**: 206 referencias de mercado (Valrhona, Callebaut, Cacao Barry, Sosa, Boiron, Ponthier y 21 marcas más) con composición, alérgenos y nutrición. Se aplican a una materia prima con un clic. Detalle en `fichas/REFERENCIAS_MERCADO.md`.
5. **Datos de la empresa**: operador responsable.

## Formatos de impresión

| Formato | Uso | Nutrición |
|---|---|---|
| 100 × 100 mm (rollo) | por defecto | tabla |
| 100 × 150 mm (rollo) | recetas largas | tabla |
| 100 × 70 mm (rollo) | etiqueta pequeña | lineal |
| A4 · 8 etiquetas 105 × 74 mm | impresora normal | lineal |

- La letra respeta el mínimo legal: altura de la x de 1,2 mm, o de 0,9 mm si la superficie es menor de 80 cm².
- Si el texto no cabe, la página lo avisa. Las 17 fichas caben en 100 × 100; la P20-11 no cabe en 100 × 70.
- La etiqueta se imprime **siempre en español y en unidades métricas**, aunque la página esté en otro idioma o en unidades anglosajonas, porque así lo exige la normativa en España. El resto de la pantalla está traducida al inglés, francés y chino.

## Revisión antes de imprimir (avisos)

- **Alérgeno que contienen los ingredientes pero no menciona la ficha.** Al instalarlo: **la soja** (lecitina de los chocolates) en P20-01, P20-02, P20-04, P20-05 y P20-15. Corregir el apartado «alérgenos» de esas fichas.
- **Alérgeno que menciona la ficha pero no lleva ningún ingrediente**, por ejemplo cacahuete o sésamo en P20-07, P20-08, P20-10, P20-12 y P20-14. Si es por contaminación cruzada, márcalo en trazas.
- Ingredientes sin materia prima asignada en el escandallo.
- Materias primas con datos orientativos.
- Falta de valores nutricionales, indicando qué porcentaje del peso cubre la tabla.
- Faltan los datos del operador.
- Peso neto alejado del calculado.
- Agua omitida y producto descongelado (notas informativas).

## Lo que queda por hacer (datos reales)

- [ ] Rellenar **Datos de la empresa**: razón social y dirección (obligatorios); RGSEAA si lo hay.
- [ ] Confirmar cada materia prima con la **ficha técnica del proveedor**, sobre todo los chocolates, el barquillo (feuilletine), los purés con azúcar, la gelatina (origen) y los **colorantes**, que necesitan nombre o número E.
- [ ] Corregir los alérgenos de las fichas P20-01, 02, 04, 05 y 15 (añadir soja).
- [ ] Revisar las trazas reales del obrador.
- [ ] Validar la **vida útil** de cada postre con lotes reales; 3 días es un valor de partida.
- [ ] Pesar la pieza en el primer lote y ajustar el peso neto.

## Notas legales

- Herramienta de ayuda: **la responsabilidad de la etiqueta es del operador**.
- Los valores nutricionales son calculados, no analizados en laboratorio. Están permitidos si los datos de partida son fiables.
- Los productos artesanos que el fabricante vende directamente al consumidor o al comercio local pueden quedar exentos de la información nutricional (Anexo V, punto 19 del Reglamento 1169/2011). Por eso hay un interruptor para quitarla.
- Lo que se vende sin envasar, en vitrina, solo necesita la información de alérgenos; para eso está el cartel.

## Archivos

| Archivo | Qué es |
|---|---|
| `creador_fichas/etiquetas.py` | Cálculo y guardado; valores de partida de 64 materias primas (`SEED`) |
| `creador_fichas/ETIQUETAS_LOCAL.html` | Página de la pestaña |
| `creador_fichas/test_etiquetas.py` | Pruebas automáticas |
| `fichas/referencias_mercado.json` | Productos de marca del mercado (ver `fichas/REFERENCIAS_MERCADO.md`) |
| `fichas/etiquetas.json` | Tus datos: empresa, materias primas corregidas y ajustes por ficha (se crea al guardar la primera vez) |
| `creador_fichas/servidor_codex.py` | Rutas `GET /etiquetas`, `GET /api/etiquetas` y `POST /api/etiquetas` (con token) |
| `creador_fichas/portal_compartido.py` | Los invitados del portal pueden ver e imprimir etiquetas, pero no guardar |
| `creador_fichas/CATALOGO_LOCAL.html` | Pestaña y mensajes entre ficha ↔ etiqueta |
| `fichas/build.py` | Botón «Etiqueta y alérgenos →» en cada ficha |
| `creador_fichas/i18n/*.json` | 98 textos nuevos en inglés, francés y chino |

Copia de seguridad previa: `_antes_de_claude_2026-10-04/antes_etiquetas.tgz`.
