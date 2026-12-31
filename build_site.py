"""
Prepara los datos y las imágenes del visor satelital del tranque Pérez Caldera.

  python build_site.py --bajar   baja las imágenes sin marco y mide su contorno (img/ y datos/contornos.json)
  python build_site.py           genera datos/datos.js a partir de data/*.csv y de los contornos

La página (index.html, estilo.css, visor.js) se edita a mano: este script no la toca.
Las cifras publicadas salen siempre de data/*.csv. Al bajar, la superficie se vuelve a
calcular desde las bandas y el proceso se detiene si no coincide con el CSV.
"""
from __future__ import annotations

import csv
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parent
DATA, IMG, DATOS = REPO / "data", REPO / "img", REPO / "datos"
# GeoTIFF de radar ya verificados; no se versionan por tamaño.
ORIGEN = Path(os.environ.get("PC_ORIGEN", REPO.parents[1] / "Proyectos/2026-12_Mapocho_Vertidos_Los_Bronces/satelital"))

VISTA = (373820, 6322820, 376060, 6325620)    # encuadre de las imágenes, 4:5, EPSG:32719
CUBETA = (374300, 6323000, 375600, 6326000)   # sector donde se mide, 390 ha
PORTADA = (367000, 6320100, 378520, 6327300)

# Solo hitos con documento publicado. Mismas fuentes que el visor del río Mapocho.
R3472 = ["SMA, Resolución 3472", "https://snifa.sma.gob.cl/General/Descargar/2070700009394"]
RENOV = ["SMA, solicitud de renovación al Tribunal Ambiental", "https://snifa.sma.gob.cl/General/Descargar/2072600009434"]
HITOS = [
    {"f": "2026-11-17", "t": "Primer desvío de solución ácida al tranque, durante 24 horas.", "s": R3472},
    {"f": "2026-11-24", "t": "Comienza el desvío sostenido de solución ácida.", "s": R3472},
    {"f": "2026-12-18", "t": "Sernageomin advierte riesgo de vertimiento y ordena bajar el envío hasta cero el 22 de diciembre.", "s": R3472},
    {"f": "2026-12-23", "t": "Sernageomin paraliza la producción por el estado del tranque.", "s": RENOV},
]


def leer(nombre: str) -> list[dict]:
    with open(DATA / nombre, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def n(v: str, d: int = 2):
    return round(float(v), d) if v not in ("", None) else None


def bajar() -> None:
    import numpy as np
    import planetary_computer as pc
    import pystac_client
    import rasterio
    from matplotlib import colormaps
    from PIL import Image
    from rasterio.features import shapes
    from rasterio.transform import from_origin
    from rasterio.windows import from_bounds
    from scipy import ndimage

    IMG.mkdir(exist_ok=True)
    DATOS.mkdir(exist_ok=True)
    env = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT=30, GDAL_HTTP_MAX_RETRY=4, GDAL_HTTP_RETRY_DELAY=1)

    def banda(item, nombre, caja, veinte=False):
        kw = {"overview_level": 0} if veinte and nombre not in ("B11", "SCL") else {}
        with rasterio.Env(**env), rasterio.open(pc.sign(item.assets[nombre].href), **kw) as d:
            assert d.crs.to_epsg() == 32719, d.crs
            return d.read(1, window=from_bounds(*caja, d.transform).round_offsets().round_lengths()).astype("f4")

    def realce(x, a, b, g):
        return (np.clip((x - a) / (b - a), 0, 1) ** (1 / g) * 255).astype("u1")

    def guardar(a, nombre, k, filtro=Image.LANCZOS, calidad=84):
        im = Image.fromarray(a)
        im.resize((im.width * k, im.height * k), filtro).save(IMG / f"{nombre}.webp", quality=calidad, method=6)

    def trazo(mascara, lado):
        """Contorno de la máscara de la cubeta, en unidades del encuadre (10 m por unidad)."""
        t = from_origin((CUBETA[0] - VISTA[0]) / 10, 0, lado / 10, -lado / 10)
        y0, partes = (VISTA[3] - CUBETA[3]) / 10, []
        for g, v in shapes(mascara.astype("u1"), mask=mascara, transform=t):
            for anillo in g["coordinates"]:
                partes.append("M" + "L".join(f"{x:g} {y + y0:g}" for x, y in anillo[:-1]) + "Z")
        return "".join(partes)

    filas = leer("serie_historica_2017_2026.csv")
    cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1")
    items = {i.id: i for i in cat.search(collections=["sentinel-2-l2a"], ids=[r["item_id"] for r in filas]).items()}
    assert len(items) == len(filas), "Faltan escenas en el catálogo"
    contornos, partes, errores = {}, {}, []

    def escena(r):
        it, f, off = items[r["item_id"]], r["fecha"], float(r["offset_aplicado"])
        ref = lambda b, caja, v=False: (banda(it, b, caja, v) - off) / 1e4
        guardar(np.dstack([realce(ref(b, VISTA), .02, .32, 1.15) for b in ("B04", "B03", "B02")]), f"color_{f}", 4)

        def indice(caja):
            g, i, s = np.maximum(ref("B03", caja, True), 0), np.maximum(ref("B08", caja, True), 0), banda(it, "SCL", caja)
            with np.errstate(divide="ignore", invalid="ignore"):
                return np.where(np.isin(s, [4, 5, 6, 7]) & (g + i > 0), (g - i) / (g + i), np.nan)

        agua = np.nan_to_num(indice(CUBETA), nan=-1) > .2
        assert agua.shape == (150, 65), agua.shape
        ha = round(float(agua.sum()) * .04, 2)
        if abs(ha - float(r["ndwi_gt02_ha"])) > .001:
            errores.append((f, ha, r["ndwi_gt02_ha"]))
        contornos["color_" + f] = trazo(agua, 20)
        if r["grupo"] == "Contingencia_2026":
            et, k = ndimage.label(agua, np.ones((3, 3)))
            partes[f] = sorted((round(float(x) * .04, 2) for x in ndimage.sum(agua, et, range(1, k + 1))), reverse=True)
            guardar(np.dstack([realce(ref(b, VISTA, True), .02, .42, 1.10) for b in ("B11", "B08", "B04")]), f"infrarrojo_{f}", 8)
            v = indice(VISTA)
            c = (colormaps["RdYlBu"](np.clip((np.nan_to_num(v) + .6) / 1.2, 0, 1))[..., :3] * 255).astype("u1")
            c[np.isnan(v)] = (0x33, 0x41, 0x55)
            guardar(c, f"indice_{f}", 8, Image.NEAREST)
            for k_ in ("infrarrojo_", "indice_"):
                contornos[k_ + f] = contornos["color_" + f]

    with ThreadPoolExecutor(12) as e:
        list(e.map(escena, filas))

    ult = max(filas, key=lambda r: r["fecha"])
    p = np.dstack([realce((banda(items[ult["item_id"]], b, PORTADA) - float(ult["offset_aplicado"])) / 1e4, .02, .32, 1.15) for b in ("B04", "B03", "B02")])
    guardar(p, "portada", 2, calidad=80)
    Image.fromarray(p[58:663]).resize((1200, 630), Image.LANCZOS).save(IMG / "compartir.jpg", quality=86)

    for r in leer("series_cubeta_novdic_2026.csv"):
        if not r["sensor"].startswith("Sentinel-1"):
            continue
        rel = "18" if "18" in r["orbita_tile"] else "83"
        tif = next(ORIGEN.glob(f"Sentinel1_SAR_10m/rel{rel}_*/S1_{r['fecha'].replace('-', '')}_*VVVH*.tif"))
        with rasterio.open(tif) as d:
            v = d.read(1, window=from_bounds(*VISTA, d.transform).round_offsets().round_lengths())
            c = d.read(1, window=from_bounds(*CUBETA, d.transform).round_offsets().round_lengths())
        bajo = np.nan_to_num(c, nan=0) <= float(r["sar_umbral_vv_db"])
        ha = round(float(bajo.sum()) * .01, 2)
        if abs(ha - float(r["sar_baja_retrodisp_ha_estimada"])) > .011:
            errores.append(("radar " + r["fecha"], ha, r["sar_baja_retrodisp_ha_estimada"]))
        guardar(realce(np.nan_to_num(v, nan=-24), -24, -2, 1), f"radar_{r['fecha']}", 4)
        contornos["radar_" + r["fecha"]] = trazo(bajo, 10)

    print(f"{len(contornos)} contornos. Diferencias con los CSV: {errores or 'ninguna'}")
    if errores:
        sys.exit("La superficie recalculada no coincide con el CSV; no se guardaron los contornos.")
    (DATOS / "contornos.json").write_text(json.dumps({"contornos": contornos, "partes": partes}, sort_keys=True), encoding="utf-8")


def construir() -> None:
    c = json.loads((DATOS / "contornos.json").read_text(encoding="utf-8"))
    serie = [{
        "f": r["fecha"], "h": r["hora_utc"][11:16], "est": r["estacion"].replace("Prim./Deshielo", "Primavera"), "q": int(r["q"]),
        "sat": r["plataforma"], "v": r["baseline"], "nueva": r["regimen_procesamiento"].startswith("post"),
        "ha": n(r["ndwi_gt02_ha"]), "amp": n(r["ndwi_agua_ha"]), "scl": n(r["scl_agua_ha"]),
        "desp": n(r["cubeta_despejada_pct"], 1), "nieve": n(r["cubeta_nieve_pct"], 1), "nevada": r["flag_nieve_alta"] == "True",
        "cont": r["grupo"] == "Contingencia_2026", "id": r["item_id"],
    } for r in leer("serie_historica_2017_2026.csv")]
    radar = [{
        "f": r["fecha"], "h": r["hora_utc"][11:16], "sat": "Sentinel-1" + r["plataforma"][-1].upper(),
        "o": "asc" if "18" in r["orbita_tile"] else "desc", "ha": n(r["sar_baja_retrodisp_ha_estimada"]), "u": n(r["sar_umbral_vv_db"]),
    } for r in leer("series_cubeta_novdic_2026.csv") if r["sensor"].startswith("Sentinel-1")]
    radar.sort(key=lambda r: r["f"])
    catalogo = [{"f": r["fecha"], "h": r["hora_utc"][11:16], "s": r["sensor"], "e": r["estado"].split("_")[0], "d": n(r["cubeta_despejada_pct"], 1), "id": r["item_id"].replace(";", " ")}
                for r in leer("catalogo_evaluado_novdic_2026.csv")]
    catalogo.sort(key=lambda r: (r["f"], r["h"]))
    # Láminas con coordenadas, publicadas desde la primera versión del visor.
    laminas = {}
    for p in sorted((REPO / "assets").glob("*/S[12]_*.webp")):
        d = p.name.split("_")[1]
        tipo = {"hist_rgb": "color", "cont_rgb": "color", "cont_swir": "infrarrojo", "cont_ndwi": "indice"}.get(p.parent.name, "radar")
        laminas.setdefault(f"{tipo}_{d[:4]}-{d[4:6]}-{d[6:]}", p.relative_to(REPO).as_posix())
    faltan = [x for x in c["contornos"] if not (IMG / f"{x}.webp").exists()]
    assert not faltan, faltan
    datos = {"serie": serie, "radar": radar, "catalogo": catalogo, "hitos": HITOS, "laminas": laminas, "partes": c["partes"], "contornos": c["contornos"]}
    (DATOS / "datos.js").write_text("const DATOS = " + json.dumps(datos, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    print(f"datos.js: {len(serie)} imágenes de color, {len(radar)} de radar, {len(catalogo)} en catálogo, {len(laminas)} láminas")


if __name__ == "__main__":
    if "--bajar" in sys.argv:
        bajar()
    construir()
