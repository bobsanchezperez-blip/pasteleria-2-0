# Pastelería 2.0 / Bobmoulds

Producto de trabajo integrado en BrainSpark Lab para crear, editar, consultar y compartir fichas técnicas de pastelería. Incluye catálogo visual, lectura de fichas tipo libro, glosario técnico, generación asistida por Codex, edición con reescalado y portal privado por invitación.

## Estado honesto

- **Producto:** prototipo operativo local.
- **Contenido actual:** 12 fichas (`P20-01` a `P20-12`).
- **Fuente de verdad:** [`fichas/recetas.json`](fichas/recetas.json).
- **Liberación comercial:** no liberado para venta.
- **Validación gastronómica:** las recetas son propuestas de ensayo hasta verificar rendimiento, inocuidad, alérgenos y vida útil en obrador.
- **Persistencia:** las fichas permanecen en el catálogo existente; no se crea otro almacén de recetas ni se escribe en Journal u OperationalState.

## Iniciar

Ejecutar [`INICIAR_PRODUCTO.cmd`](INICIAR_PRODUCTO.cmd). Después abrir:

- Catálogo y editor local: `http://127.0.0.1:8765/catalogo`
- Portal privado por invitación: ejecutar además [`creador_fichas/INICIAR_PORTAL_COMPARTIDO.cmd`](creador_fichas/INICIAR_PORTAL_COMPARTIDO.cmd) y abrir `http://127.0.0.1:8766/catalogo`.

El enlace público temporal requiere una acción separada y sólo funciona mientras el equipo, el portal y el túnel estén activos.

## Componentes

- [`creador_fichas/`](creador_fichas/): aplicación, autenticación, editor, catálogo, índice y glosario.
- [`fichas/`](fichas/): datos canónicos, imágenes por hash y vistas HTML generadas.
- [`video_anuncio/`](video_anuncio/): material audiovisual del producto.
- [`product.json`](product.json): manifiesto de integración con BrainSpark Lab.
- [`../../audits/PASTELERIA-2-0-INTEGRATION/validation_suite.py`](../../audits/PASTELERIA-2-0-INTEGRATION/validation_suite.py): auditoría determinista de la integración.

## Frontera con BrainSpark

Esta aplicación vive en el espacio de productos y no modifica el núcleo. Sus fichas gastronómicas no se registran como `brainspark_products.catalog.Product`, porque ese contrato representa productos comerciales vinculados a un MoldKit. Una ficha sólo podrá cruzar esa frontera mediante una decisión posterior, con evidencia de fabricación, derechos y liberación comercial.
