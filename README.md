# Tranque Pérez Caldera: la laguna vista desde el satélite

Visor web estático de la superficie de agua del tranque Pérez Caldera (cuenca alta del río San Francisco, Lo Barnechea, Chile) entre 2017 y 2026, con datos públicos de Copernicus.

Página: https://ealvaradopincheira-collab.github.io/perez-caldera-satelital/

- **Color:** 44 imágenes Sentinel-2 L2A. Una por trimestre desde 2017, más las disponibles de noviembre y diciembre de 2026.
- **Radar:** 16 pasadas Sentinel-1 RTC, del 14-11 al 27-12-2026.

## Uso

Se abre con `index.html`, sin servidor ni conexión: no carga nada externo. GitHub Pages publica la rama `main`, de modo que **subir cambios a `main` los hace públicos de inmediato**.

## Estructura

| Ruta | Contenido |
|---|---|
| `index.html`, `estilo.css`, `visor.js` | Página. Se editan a mano. |
| `datos/` | `datos.js` y `contornos.json`, generados por `build_site.py` |
| `data/` | Cuatro CSV. De aquí salen todas las cifras. |
| `img/` | Imágenes sin marco que usa la página |
| `assets/` | Láminas con coordenadas y mosaicos, enlazados desde la página |
| `lib/` | Apache ECharts y tipografía Archivo, con sus licencias |

## Actualizar

```bash
python build_site.py --bajar   # baja imágenes, mide contornos y compara con los CSV
python build_site.py           # solo regenera datos/datos.js
```

`--bajar` se detiene si alguna superficie recalculada no coincide con su CSV. Para el radar necesita los GeoTIFF originales, que no están en el repositorio; su carpeta se indica en la variable `PC_ORIGEN`.

Los hitos del gráfico están en `HITOS`, dentro de `build_site.py`. Solo se incluyen los que tienen documento publicado.

## Método

- **Sector medido:** E 374.300 a 375.600, N 6.323.000 a 6.326.000 (390 ha, EPSG:32719).
- **Superficie de agua:** NDWI de McFeeters mayor que 0,20, a 20 m. Se excluyen nubes, sombras y nieve.
- **Offset:** `BOA_ADD_OFFSET` se corrige por escena según `s2:processing_baseline` (0 antes de 04.00; 1000 desde 04.00). Los dos tramos no se unen en el gráfico.
- **Radar:** VV bajo −17,00 dB (órbita 83) o −15,25 dB (órbita 18), ajustado con la imagen de color del 28-12-2026.
- **Sin interpolación:** la línea se corta entre el 03-12 y el 28-12-2026.
- **CSV en Python:** leer con `dtype={'baseline': str}`.

Las cifras miden superficie, no volumen ni nivel del agua.
