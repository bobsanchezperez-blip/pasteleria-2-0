# Tabletas con identidad canaria

Colección de tabletas de chocolate que reproducen en relieve un paisaje icónico de cada isla. Todas parten de la fórmula de **La Geria (Lanzarote)**:

- **Formato común:** 157 × 80,5 × 9,3 mm, 6 × 3 onzas de 25,5 mm, con ranuras para partir.
- **Paisaje** en relieve y bajorrelieve sobre toda la tableta, con su textura propia (picón, arena, lava…).
- **Onza del logo** abajo a la derecha (o dos onzas unidas en rectángulo para logos anchos), con relieve por niveles si el logo tiene varios colores.
- **Molde de termoformado** con desmoldeo ≥ 6°, placa de 3 mm y respiraderos de 0,9 mm, impreso en plano con capa adaptativa y planchado.
- **Plantillas de aerógrafo** encajables: una por cada color del paisaje.
- **Logos:** solo con autorización por escrito de su titular (la gestiona Chocolates La Corona).

## Estructura de carpetas

```
tabletas_identidad_canaria/
├── _comun/                 utilidades compartidas (reparar_malla.py)
├── lanzarote/              La Geria — HECHA
│   ├── tabletas/           STL de cada versión de tableta
│   ├── moldes_termoformado/
│   ├── proyectos_impresion/  .3mf de Creality Print (gris = impresión validada)
│   ├── estarcidos_aerografo/ plantillas vides y zocos (STL + SVG plano)
│   ├── logos/
│   ├── renders/
│   └── generadores/        scripts y máscaras para regenerar todo
├── la_graciosa/
├── fuerteventura/
├── gran_canaria/
├── tenerife/
├── la_gomera/
├── la_palma/
└── el_hierro/
```

Los originales de Lanzarote siguen también en `creador_fichas/bombon_edificio/` (no se ha movido nada, solo copiado).

## Propuesta por isla

| Isla | Paisaje icónico | Cómo se traduce a la tableta | Colores para aerógrafo |
|---|---|---|---|
| **Lanzarote** ✅ | La Geria: hoyos en el picón con zocos de piedra y parras | 25 hoyos de 25 mm, zocos en media luna, parras en el fondo, textura de picón | Gris picón, marrón zoco, verde parra |
| **La Graciosa** | Calles de arena de Caleta de Sebo y Montaña Amarilla, con sus capas de toba en «olas petrificadas» | Bandas onduladas de toba estratificada cruzando la tableta, arena fina en las vaguadas; onza con el cono de Montaña Amarilla | Ocre amarillo, arena clara, turquesa |
| **Fuerteventura** | Dunas de Corralejo, con Montaña Roja al sur | Grandes dunas suaves con ondulaciones de viento (ripples) en la superficie; cono volcánico rojizo en una esquina | Arena dorada, rojo volcánico |
| **Gran Canaria** | Cumbre: Roque Nublo y Roque Bentayga sobre la caldera de Tejeda | Barrancos radiales que bajan desde la cumbre, pinar en textura y el perfil del Roque Nublo en relieve alto; reutiliza los bombones ya hechos de Nublo y Bentayga | Ocre roca, verde pino, blanco nube |
| **Tenerife** | Las Cañadas: Roques de García con el Roque Cinchado y el Teide al fondo | Llano de Ucanca liso, coladas de lava en textura, silueta escalonada del Teide y el Roque Cinchado en una onza | Marrón cañada, negro lava, blanco cumbre |
| **La Gomera** | Bancales que trepan por las laderas (Valle Gran Rey) y el Roque de Agando | Terrazas escalonadas siguiendo curvas de nivel: el relieve más «escultórico» de la colección; Roque de Agando en la onza | Verde cultivo, piedra seca, verde laurisilva |
| **La Palma** | Caldera de Taburiente con el Roque Idafe, o la colada del Tajogaite (2021) | Circo de barrancos que convergen hacia el Barranco de las Angustias; alternativa: textura de lava escoriácea reciente | Verde pino canario, negro ceniza, cobrizo |
| **El Hierro** | Lava cordada (pahoehoe) y la sabina retorcida por el viento | Cuerdas de lava en bandas curvas sobre toda la tableta; la sabina (ya hecha como bombón) en la onza | Negro lava, gris basalto, verde sabina |

## Estado de los conceptos (monocromo chocolate)

| Isla | Concepto | Estado |
|---|---|---|
| Lanzarote | La Geria | ✅ Hecha (modelo, molde y plantillas) |
| Gran Canaria | Ventana del Nublo: arco de roca, Roque Nublo, Bentayga y Teide al fondo (logo abajo a la izquierda) | ⏸️ En pausa, se deja así de momento |
| El Hierro | La Sabina doblada por el viento, con el mar al fondo (logo abajo a la izquierda) | ✅ Validada, pendiente de modelo 3D |
| La Gomera | Roque de Agando con nubes en relieve, lomas, carretera y pinos (logo abajo a la izquierda) | ⏸️ Se mantiene de momento |
| La Graciosa | Caleta de Sebo desde el mar: casas blancas, muros de piedra, montaña y mar con ondas (logo abajo a la derecha) | ✅ Validada, pendiente de modelo 3D |
| Tenerife | Roque Cinchado con el Teide detrás, Las Cañadas y rocas en primer plano (logo abajo a la derecha) | ✅ Validada, pendiente de modelo 3D (la alternativa con la panorámica de los Roques de García, `tenerife_roques`, queda descartada) |
| Fuerteventura | Molino majorero (torre de piedra vista, techo de tablas, aspas de celosía) con la montaña detrás y el caserío; logo abajo a la izquierda | ✅ Validada, pendiente de modelo 3D (engrosar la celosía de las aspas para el molde) |
| La Palma | Balcones canarios de la Avenida Marítima de Santa Cruz de La Palma (balcones volados en relieve, fachadas lisas, palmera); logo abajo a la derecha | Concepto hecho, pendiente de validar |

## Siguientes pasos

1. Elegir la isla con la que seguir.
2. Reunir fotos de referencia del paisaje (propias o con licencia libre).
3. Generar la tableta, el molde, el render en color y las plantillas de aerógrafo con el mismo flujo que La Geria.
4. Añadir la isla al tríptico de la colección.
