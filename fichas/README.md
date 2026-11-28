# Pastelería 2.0 · fichas de producción

Abrir [FICHAS_PRODUCCION.html](FICHAS_PRODUCCION.html) en un navegador. Contiene seis fichas, foto conceptual recortada del cartel proporcionado, diagrama de sección, gramajes completos, proceso, dosificación, controles y una plantilla reutilizable al final. El botón **Imprimir / guardar PDF** permite sacar las fichas para obrador.

Para enviarlo a un móvil, compartir **[FICHAS_PRODUCCION_MOVIL.html](FICHAS_PRODUCCION_MOVIL.html) como archivo/documento**. Es una sola copia autocontenida: lleva las imágenes incrustadas y no necesita la carpeta ni el JPEG original. El destinatario debe guardarlo y abrirlo con el navegador del teléfono; la previsualización de algunas aplicaciones de mensajería puede mostrar sólo el archivo adjunto.

## Estado de las recetas

Son **formulaciones originales propuestas para ensayo**, no recetas verificadas de los pasteleros citados. Las referencias se usan para estudiar arquitectura de entremets, emulsiones, insertos y acabados. Cada lote está formulado con margen para recortes y dosificación; la masa aplicada en ocho unidades cuadra con el esquema de capas, pero el rendimiento real debe pesarse después de la cocción y del glaseado.

Las imágenes del cartel son conceptuales. Antes de usar una ficha para venta, sustituir cada recorte por una fotografía de la pieza elaborada en el molde real, registrar su lote, comprobar volumen y desmoldeo, confirmar que el material está autorizado para contacto alimentario y validar vida útil y controles APPCC. No se asigna caducidad comercial en estas fichas.

## Mantenimiento

- Fuente editable: `recetas.json`.
- Regeneración: `python build.py` desde este directorio (Python 3.10+; sólo biblioteca estándar).
- El generador comprueba las seis fichas iniciales y las añadidas desde el creador, IDs únicos, suma de capas, gramajes aplicados y que cada fórmula de lote cubra su dosificación declarada. Las fichas nuevas permanecen como ensayos no liberados y sus imágenes se conservan en `imagenes/`.
- Los alérgenos de la ficha son preliminares; cotejar con fichas técnicas de proveedores y prevención de contaminación cruzada antes de publicar o vender.

## Referencias

- [Dinara Kasko: Geometry #7 y The cake Dulcey](https://dinarakasko.com/category/video/) — inspiración de estructura y moldes geométricos.
- [Callebaut: mousse de chocolate a partir de ganache](https://www.callebaut.com/en-GB/recipes/dark-chocolate-mousse-ganache-based/1248) — referencia de emulsión.
- [Callebaut: Entremets Pabana](https://www.callebaut.com/en/recipes/Entremets-Pabana/4226) — referencia de inserto, mousse y glaseado.
- [Valrhona: Strawberry Roulade Entremets](https://dam.valrhona.com/m/67b8966e3bdeb749/original/us-valrhona-com-PRALINE2019-updateDigital.pdf) — combinación frutal y montaje.
- [AESAN: información alimentaria y alérgenos](https://aesan.gob.es/seguridad-alimentaria/informacion-alimentaria/etiquetado-general) — información exigible antes de venta.
