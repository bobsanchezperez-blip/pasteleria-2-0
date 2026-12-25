# Proyecto La Geria

Tableta de chocolate La Geria (Lanzarote). Es la primera de la serie de 8 «tabletas con identidad canaria», en colaboración con Bombonería / Chocolates La Corona.

> No publicar el diseño antes de presentarlo en la OEPM.
> El logo de La Corona solo se usa con su archivo original y su autorización.

## Contenido de esta carpeta

### caja_con_ventana/ (diciembre 2026)

Estuche plegable de cartulina crema de 350 g.
- Interior de 160 × 84 × 12 mm.
- Ventana de PET de 142 × 66 mm con filete dorado.
- Precinto dorado de Ø22 mm.
- La tableta va en una funda de film apto para alimentos (OPP o celulosa de 50 µm).

Carpetas:
- `troquel/`: plantilla de troquel abierta (SVG y DXF, en mm, escala 1:1). Tiene tres capas: CORTE (rojo), HENDIDO (azul discontinuo) y PET_VENTANA (verde). Es un borrador que tiene que validar la imprenta.
- `vistas/`: vista previa de la caja con la tableta dentro, del troquel y el render isométrico (`render_isometrico_caja_la_geria.png`, generado con `render_caja_blender.py`). El render lleva el logo de La Corona en el precinto, sacado de la captura de Instagram en baja resolución, y la firma «by Bobmoulds» en el marco de la tapa. Para imprenta hace falta el logo original en vector.
- `modelo_3d/`: archivos fuente del modelo 3D (caja, ventana, funda, tableta y precinto) y la guía de fabricación (`build_it.tab`).
- Modelo en línea: https://claude.ai/artifact/Li7XDaX5bgGmEWEkJBefXY

Pendiente:
- Logo original de La Corona en vector.
- Muestra en blanco de la imprenta para probarla con una tableta real.
- Cartulina y tintas de baja migración aptas para alimentos, con su declaración de conformidad.

## Resto del material de La Geria (sigue en su sitio)

Rutas dentro de `creador_fichas/tabletas_identidad_canaria/`:

| Qué | Dónde |
|---|---|
| Tabletas, máster, moldes, estarcidos, renders | `lanzarote/` |
| Solicitud OEPM de La Geria (5 vistas) | `_comun/registro_oepm/solicitud_la_geria/` |
| Foto de origen y créditos | `_comun/registro_oepm/fotos_origen/lanzarote/` |
| Anuncio de vídeo para La Corona y referencias | `_comun/video_la_corona/` |
| Dossier del proyecto | `_comun/dossier/` |
| Estudio de mercado | `_comun/estudio_mercado/` |
| Máscaras del relieve | `_comun/mascaras_la_geria.npz` |
