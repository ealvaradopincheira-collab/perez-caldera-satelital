# Monitoreo Satelital Multitemporal — Tranque Pérez Caldera (2017–2026)

Visor web estático que integra dos series satelitales públicas de **Microsoft Planetary Computer STAC** sobre el complejo de relaves **Tranque Pérez Caldera** (Copihue, PC1 y PC2; cuenca alta del río San Francisco / Mapocho, Lo Barnechea, Chile):

1. **Histórico estacional 2017–2026 (Sentinel-2 L2A):** 44 escenas RGB 10 m (`40/40` trimestres cubiertos sin huecos + detalle adicional de dic-2026 incluyendo `2026-12-30`).
2. **Contingencia Nov–Dic 2026 (Óptico + SAR):** Sentinel-2 L2A (`RGB 10 m`, `Falso Color SWIR 20 m`, `NDWI McFeeters 20 m`) + Sentinel-1 RTC SAR (`rel=83` descendente y `rel=18` ascendente, 16 pasadas cubriendo la ventana nubosa `08–23 dic`).

## URL pública (GitHub Pages)

`https://ealvaradopincheira-collab.github.io/perez-caldera-satelital/`

## Cómo publicar este repositorio en GitHub Pages

1. Crear un repositorio vacío llamado **`perez-caldera-satelital`** en la cuenta `ealvaradopincheira-collab` (sin inicializar con README ni `.gitignore`).
2. Desde esta carpeta ejecutar:
   ```bash
   git push -u origin main
   ```
3. En GitHub ir a **Settings → Pages → Build and deployment**, seleccionar **Deploy from a branch**, rama **`main`** y carpeta **`/ (root)`**, y guardar.

## Estructura

- `index.html`: visor interactivo en 4 pestañas (sin dependencias externas / CDN).
- `assets/`: imágenes optimizadas en formato WebP (`quality=88`) para carga rápida en escritorio y móvil.
- `data/`: 4 tablas CSV trazables (`serie_historica_2017_2026.csv`, `catalogo_evaluado_2017_2026.csv`, `series_cubeta_novdic_2026.csv`, `catalogo_evaluado_novdic_2026.csv`). Leer con `dtype={'baseline': str}` en Python.
- `build_site.py`: script reproducible que empaqueta los PNG y CSV verificados hacia este repositorio.

## Notas metodológicas clave

- **Proyección y área:** `EPSG:32719` (UTM WGS84 19S). Sub-ventana de cubeta `E 374.300–375.600, N 6.323.000–6.326.000` (390 ha).
- **Corrección `BOA_ADD_OFFSET`:** aplicada por escena según `s2:processing_baseline` (`0` para `< 04.00`; `1000` para `≥ 04.00`). Reflectancias negativas residuales truncadas a `0,0` antes de calcular `NDWI`/`NDMI`.
- **Ruptura Sen2Cor `04.00` (25-01-2022):** declarada en gráficos y metadatos; no se unen series cuantitativas cruzando la ruptura.
- **Datos radar SAR:** las hectáreas reportadas corresponden a baja retrodispersión `γ⁰ VV` calibrada frente a `S2 2026-12-28` (`NDWI > 0,20`) y no equivalen directamente a volumen almacenado.
- **Sin datos sintéticos ni interpolación:** la ventana nubosa `08–23 dic 2026` (95,7 %–100 % nube en Sentinel-2) queda explícitamente registrada en el catálogo.
