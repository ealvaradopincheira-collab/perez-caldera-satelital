"""
Construye el sitio web estático unificado para GitHub Pages:
  GitHub/perez-caldera-satelital/
Une ambos paquetes ya verificados sin modificar los archivos de origen:
  1) Historico_2017_2026/ (44 escenas Sentinel-2 L2A RGB 10 m + mosaicos)
  2) satelital/ (Contingencia nov-dic 2026: S2 RGB/SWIR/NDWI + S1 SAR rel=83 y rel=18 + mosaicos)
Las series temporales se renderizan de forma interactiva con Plotly.js (con fallback WebP offline).
"""

from __future__ import annotations

import json
import math
import shutil
from pathlib import Path
from typing import Any

import pandas as pd
from PIL import Image

# ==============================================================================
# RUTAS
# ==============================================================================
REPO_DIR = Path(__file__).resolve().parent
SRC_NOVDIC = Path(r"c:\Users\ealva\Desktop\Proyectos Antigravity\Proyectos\2026-12_Mapocho_Vertidos_Los_Bronces\satelital")
SRC_HIST = SRC_NOVDIC / "Historico_2017_2026"

DATA_DIR = REPO_DIR / "data"
ASSETS_DIR = REPO_DIR / "assets"

SUBDIRS = {
    "hist_rgb": ASSETS_DIR / "hist_rgb",
    "hist_mos": ASSETS_DIR / "hist_mosaicos",
    "cont_rgb": ASSETS_DIR / "cont_rgb",
    "cont_swir": ASSETS_DIR / "cont_swir",
    "cont_ndwi": ASSETS_DIR / "cont_ndwi",
    "cont_r83": ASSETS_DIR / "cont_sar_r83",
    "cont_r18": ASSETS_DIR / "cont_sar_r18",
    "cont_mos": ASSETS_DIR / "cont_mosaicos",
}

for d in [DATA_DIR, *SUBDIRS.values()]:
    d.mkdir(parents=True, exist_ok=True)


def clean_num(val: Any, ndigits: int = 2) -> float | None:
    if val is None or pd.isna(val):
        return None
    f = float(val)
    if not math.isfinite(f):
        return None
    return round(f, ndigits)


# ==============================================================================
# CONVERSIÓN A WEBP
# ==============================================================================
def to_webp(src: Path, dst: Path, quality: int = 88, max_height: int | None = None) -> tuple[int, int]:
    """Convierte PNG a WebP RGB (sin canal alfa). Devuelve (bytes_png, bytes_webp)."""
    png_bytes = src.stat().st_size
    with Image.open(src) as im:
        if im.mode in ("RGBA", "LA", "P"):
            rgba = im.convert("RGBA")
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=rgba.split()[-1])
            rgb = bg
        else:
            rgb = im.convert("RGB")
        if max_height is not None and rgb.height > max_height:
            ratio = max_height / rgb.height
            new_size = (max(1, int(round(rgb.width * ratio))), max_height)
            rgb = rgb.resize(new_size, Image.Resampling.LANCZOS)
        rgb.save(dst, "WEBP", quality=quality, method=5)
    return png_bytes, dst.stat().st_size


def main() -> None:
    total_png = 0
    total_webp = 0

    def convert(src: Path, out_dir: Path, name_override: str | None = None, quality: int = 88, max_h: int | None = None) -> str:
        nonlocal total_png, total_webp
        if not src.exists():
            raise FileNotFoundError(f"Archivo de origen no encontrado: {src}")
        out_name = (name_override or src.stem) + ".webp"
        dst = out_dir / out_name
        pb, wb = to_webp(src, dst, quality=quality, max_height=max_h)
        total_png += pb
        total_webp += wb
        return dst.relative_to(REPO_DIR).as_posix()

    # 1. Copiar CSVs limpios a data/
    csv_map = [
        (SRC_HIST / "serie_historica_2017_2026.csv", DATA_DIR / "serie_historica_2017_2026.csv"),
        (SRC_HIST / "catalogo_evaluado_2017_2026.csv", DATA_DIR / "catalogo_evaluado_2017_2026.csv"),
        (SRC_NOVDIC / "series_cubeta_perez_caldera.csv", DATA_DIR / "series_cubeta_novdic_2026.csv"),
        (SRC_NOVDIC / "catalogo_fechas_evaluadas.csv", DATA_DIR / "catalogo_evaluado_novdic_2026.csv"),
    ]
    for src_c, dst_c in csv_map:
        shutil.copy2(src_c, dst_c)

    # 2. Leer CSVs con baseline como string
    df_hist = pd.read_csv(SRC_HIST / "serie_historica_2017_2026.csv", dtype={"baseline": str})
    df_novdic = pd.read_csv(SRC_NOVDIC / "series_cubeta_perez_caldera.csv", dtype={"baseline": str})
    df_cat_nov = pd.read_csv(SRC_NOVDIC / "catalogo_fechas_evaluadas.csv", dtype={"baseline": str})

    # 3. Convertir imágenes Histórico 2017–2026 + registros numéricos para Plotly
    hist_records = []
    for _, r in df_hist.sort_values("fecha").iterrows():
        src_png = SRC_HIST / str(r["archivo_rgb_png"])
        rel_webp = convert(src_png, SUBDIRS["hist_rgb"], quality=88)
        hist_records.append({
            "date": str(r["fecha"]),
            "yq": str(r["trimestre"]),
            "anio": int(r["anio"]),
            "q": int(r["q"]),
            "estacion": str(r["estacion"]),
            "grupo": str(r["grupo"]),
            "rep": bool(r["es_representativa_trimestre"]),
            "plat": str(r["plataforma"]),
            "bl": str(r["baseline"]),
            "offset": int(r["offset_aplicado"]),
            "regimen": str(r["regimen_procesamiento"]),
            "clear": f"{float(r['cubeta_despejada_pct']):.1f}%",
            "nieve": f"{float(r['cubeta_nieve_pct']):.1f}%",
            "flag_nieve": bool(r["flag_nieve_alta"]),
            "ndwi02": f"{float(r['ndwi_gt02_ha']):.2f} ha",
            "ndwi00": f"{float(r['ndwi_agua_ha']):.2f} ha",
            "scl6": f"{float(r['scl_agua_ha']):.2f} ha",
            "ndmi": f"{float(r['ndmi_mediana']):.3f}" if pd.notna(r["ndmi_mediana"]) else "—",
            "ndwi02_num": clean_num(r["ndwi_gt02_ha"], 2),
            "ndwi00_num": clean_num(r["ndwi_agua_ha"], 2),
            "scl6_num": clean_num(r["scl_agua_ha"], 2),
            "nieve_num": clean_num(r["cubeta_nieve_pct"], 1),
            "clear_num": clean_num(r["cubeta_despejada_pct"], 1),
            "ndmi_num": clean_num(r["ndmi_mediana"], 4),
            "file": rel_webp,
            "id": str(r["item_id"]),
        })

    # Mosaicos Histórico (mantener el PNG de serie estática en assets/ como fallback offline)
    hist_series_fallback = convert(SRC_HIST / "Mosaicos" / "Serie_Historica_10Anios_2017_2026.png", SUBDIRS["hist_mos"], quality=88)
    hist_mosaics = [
        (
            "Mosaico_Homologo_NovDic_2017_2026.png",
            "Comparativa homóloga Q4 (Nov–Dic 2017–2026, RGB 10 m)",
            "Permite contrastar dic-2026 (30-12) contra los 9 diciembres previos. La poza oscura al sur de PC1 es exclusiva de dic-2026.",
            None,
        ),
        (
            "Mosaico_Verano_Q1_2017_2026.png",
            "Comparativa estival Q1 (Ene–Mar 2017–2026, RGB 10 m)",
            "Referencia de verano seco; confirma visualmente la cubeta seca en 2022–2023 y su llenado progresivo desde fines de 2023.",
            None,
        ),
        (
            "Mosaico_Resumen_Estacional_40.png",
            "Resumen sinóptico de 40 trimestres (2017–2026, Q1–Q4)",
            "Vista compacta de los 10 años completos sin huecos trimestrales (escala optimizada para decodificación web y móvil).",
            3200,
        ),
    ]
    hist_mos_out = []
    for fname, title, desc, max_h in hist_mosaics:
        rel_w = convert(SRC_HIST / "Mosaicos" / fname, SUBDIRS["hist_mos"], quality=88, max_h=max_h)
        hist_mos_out.append({"title": title, "desc": desc, "file": rel_w})

    # 4. Convertir imágenes Contingencia Nov–Dic 2026 (Óptico + SAR)
    def build_cont_opt_records(mask, col: str, out_dir: Path) -> list[dict]:
        rows = []
        sub = df_novdic[mask].sort_values("fecha")
        for _, r in sub.iterrows():
            rel_f = str(r.get(col) or "")
            if not rel_f:
                continue
            rel_w = convert(SRC_NOVDIC / rel_f, out_dir, quality=88)
            rows.append({
                "date": str(r["fecha"]),
                "utc": str(r["hora_utc"]),
                "plat": str(r["plataforma"]),
                "orbit": str(r["orbita_tile"]),
                "res": f"{int(r['resolucion_m'])} m",
                "bl": str(r["baseline"]) if pd.notna(r["baseline"]) and str(r["baseline"]) else "—",
                "offset": str(int(r["offset_aplicado"])) if pd.notna(r["offset_aplicado"]) else "0",
                "clear": f"{float(r['cubeta_despejada_pct']):.1f}%" if pd.notna(r["cubeta_despejada_pct"]) else "—",
                "ndwi02": f"{float(r['ndwi_gt02_ha']):.2f} ha" if pd.notna(r["ndwi_gt02_ha"]) else "—",
                "ndwi00": f"{float(r['ndwi_agua_ha']):.2f} ha" if pd.notna(r["ndwi_agua_ha"]) else "—",
                "scl6": f"{float(r['scl_agua_ha']):.2f} ha" if pd.notna(r["scl_agua_ha"]) else "—",
                "vv_med": f"{float(r['sar_vv_mediana_db']):.1f} dB" if pd.notna(r["sar_vv_mediana_db"]) else "—",
                "sar_ha": f"{float(r['sar_baja_retrodisp_ha_estimada']):.2f} ha (estim.)" if pd.notna(r["sar_baja_retrodisp_ha_estimada"]) else "—",
                "ndwi02_num": clean_num(r["ndwi_gt02_ha"], 2),
                "ndwi00_num": clean_num(r["ndwi_agua_ha"], 2),
                "scl6_num": clean_num(r["scl_agua_ha"], 2),
                "clear_num": clean_num(r["cubeta_despejada_pct"], 1),
                "sar_ha_num": clean_num(r["sar_baja_retrodisp_ha_estimada"], 2),
                "vv_med_num": clean_num(r["sar_vv_mediana_db"], 2),
                "file": rel_w,
                "id": str(r["item_id"]),
                "nota": "Línea base pre-evento" if str(r["fecha"]) == "2026-11-13" else "",
            })
        return rows

    cont_rgb = build_cont_opt_records(df_novdic["sensor"] == "Sentinel-2 L2A", "archivo_rgb_png", SUBDIRS["cont_rgb"])
    row_dec30 = df_hist[df_hist["fecha"] == "2026-12-30"]
    if len(row_dec30):
        r30 = row_dec30.iloc[0]
        rel_w30 = convert(SRC_HIST / str(r30["archivo_rgb_png"]), SUBDIRS["cont_rgb"], name_override="S2_20261230_PerezCaldera_RGB_10m", quality=88)
        cont_rgb.append({
            "date": "2026-12-30",
            "utc": str(r30["hora_utc"]),
            "plat": str(r30["plataforma"]),
            "orbit": str(r30["tile"]),
            "res": "10 m",
            "bl": str(r30["baseline"]),
            "offset": str(int(r30["offset_aplicado"])),
            "clear": f"{float(r30['cubeta_despejada_pct']):.1f}%",
            "ndwi02": f"{float(r30['ndwi_gt02_ha']):.2f} ha",
            "ndwi00": f"{float(r30['ndwi_agua_ha']):.2f} ha",
            "scl6": f"{float(r30['scl_agua_ha']):.2f} ha",
            "vv_med": "—",
            "sar_ha": "—",
            "ndwi02_num": clean_num(r30["ndwi_gt02_ha"], 2),
            "ndwi00_num": clean_num(r30["ndwi_agua_ha"], 2),
            "scl6_num": clean_num(r30["scl_agua_ha"], 2),
            "clear_num": clean_num(r30["cubeta_despejada_pct"], 1),
            "sar_ha_num": None,
            "vv_med_num": None,
            "file": rel_w30,
            "id": str(r30["item_id"]),
            "nota": "Adición 30-12 (desde serie histórica)",
        })
    cont_rgb.sort(key=lambda x: x["date"])

    cont_swir = build_cont_opt_records(df_novdic["sensor"] == "Sentinel-2 L2A", "archivo_swir_png", SUBDIRS["cont_swir"])
    cont_ndwi = build_cont_opt_records(df_novdic["sensor"] == "Sentinel-2 L2A", "archivo_ndwi_png", SUBDIRS["cont_ndwi"])
    cont_r83 = build_cont_opt_records(
        (df_novdic["sensor"] == "Sentinel-1 RTC SAR") & (df_novdic["orbita_tile"].str.startswith("rel=83_")),
        "archivo_sar_png",
        SUBDIRS["cont_r83"],
    )
    cont_r18 = build_cont_opt_records(
        (df_novdic["sensor"] == "Sentinel-1 RTC SAR") & (df_novdic["orbita_tile"].str.startswith("rel=18_")),
        "archivo_sar_png",
        SUBDIRS["cont_r18"],
    )

    cont_layers = {
        "rgb": {"label": "Sentinel-2 RGB (10 m)", "items": cont_rgb},
        "swir": {"label": "Sentinel-2 SWIR FC (20 m)", "items": cont_swir},
        "ndwi": {"label": "Sentinel-2 NDWI (20 m)", "items": cont_ndwi},
        "r83": {"label": "Sentinel-1 SAR Desc. rel=83", "items": cont_r83},
        "r18": {"label": "Sentinel-1 SAR Asc. rel=18", "items": cont_r18},
    }

    cont_series_payload = {
        "s2": [
            {
                "date": x["date"],
                "plat": x["plat"],
                "bl": x["bl"],
                "clear_num": x["clear_num"],
                "ndwi02_num": x["ndwi02_num"],
                "ndwi00_num": x["ndwi00_num"],
                "scl6_num": x["scl6_num"],
            }
            for x in cont_rgb
        ],
        "r83": [
            {
                "date": x["date"],
                "plat": x["plat"],
                "sar_ha_num": x["sar_ha_num"],
                "vv_med_num": x["vv_med_num"],
            }
            for x in cont_r83
        ],
        "r18": [
            {
                "date": x["date"],
                "plat": x["plat"],
                "sar_ha_num": x["sar_ha_num"],
                "vv_med_num": x["vv_med_num"],
            }
            for x in cont_r18
        ],
        "hitos": [
            {"date": "2026-11-24", "label": "24-11: Inicio desvío PLS a PC", "color": "#F87171", "y": 0.99},
            {"date": "2026-12-03", "label": "03-12: Colapso canaleta PLS", "color": "#FB923C", "y": 0.99},
            {"date": "2026-12-18", "label": "18-12: Res. 3472 SMA", "color": "#A78BFA", "y": 0.99, "align": "right"},
            {"date": "2026-12-19", "label": "19-12: Exigencia cese Sernageomin", "color": "#C084FC", "y": 0.89, "align": "left"},
            {"date": "2026-12-23", "label": "23-12: Clausura Sernageomin", "color": "#CBD5E1", "y": 0.99, "align": "left"},
        ],
    }

    # Mantener gráfico estático nov-dic como fallback offline
    cont_series_fallback = convert(SRC_NOVDIC / "Mosaicos" / "Serie_Temporal_Espejo_Agua_Perez_Caldera.png", SUBDIRS["cont_mos"], quality=88)
    cont_mosaics = [
        (
            "Mosaico_Sentinel2_RGB_10m.png",
            "Mosaico Sentinel-2 RGB 10 m (13-11 al 28-12)",
            "Expansión progresiva de la laguna turquesa en PC2 y aparición de la poza oscura al sur de PC1 el 28-12.",
        ),
        (
            "Mosaico_Sentinel2_SWIR_NDWI_20m.png",
            "Comparativa Falso Color SWIR y NDWI McFeeters (20 m)",
            "El agua líquida oscura en SWIR (B11-B08-B04) coincide con el contorno cian NDWI > 0,20 en todas las escenas despejadas.",
        ),
        (
            "Mosaico_Sentinel1_SAR_rel83_Descendente.png",
            "Sentinel-1 RTC SAR Descendente rel=83 (8 fechas, 6 días)",
            "Cubre la ventana nubosa del 08 al 23 de diciembre. Umbral calibrado VV ≤ −17,00 dB (F1=0,711, IoU=0,551 vs S2 28-12).",
        ),
        (
            "Mosaico_Sentinel1_SAR_rel18_Ascendente.png",
            "Sentinel-1 RTC SAR Ascendente rel=18 (8 fechas, 6 días)",
            "Órbita independiente de confirmación. Umbral calibrado VV ≤ −15,25 dB (F1=0,667, IoU=0,501 vs S2 28-12).",
        ),
    ]
    cont_mos_out = []
    for fname, title, desc in cont_mosaics:
        rel_w = convert(SRC_NOVDIC / "Mosaicos" / fname, SUBDIRS["cont_mos"], quality=88)
        cont_mos_out.append({"title": title, "desc": desc, "file": rel_w})

    # 5. Catálogo evaluado nov-dic 2026
    cat_nov_records = []
    for _, r in df_cat_nov.sort_values(["sensor", "fecha"]).iterrows():
        cat_nov_records.append({
            "sensor": str(r["sensor"]),
            "plat": str(r["plataforma"]),
            "fecha": str(r["fecha"]),
            "orbita": str(r["tile_orbita"]),
            "res": f"{int(r['resolucion_m'])} m",
            "tile_cc": f"{float(r['nubosidad_escena_pct']):.1f}%" if pd.notna(r["nubosidad_escena_pct"]) else "—",
            "cub_clear": f"{float(r['cubeta_despejada_pct']):.1f}%" if pd.notna(r["cubeta_despejada_pct"]) else "—",
            "estado": str(r["estado"]),
            "id": str(r["item_id"]),
        })

    # 6. Ensamblar index.html mediante reemplazo seguro de marcadores
    html = HTML_TEMPLATE
    replacements = {
        "__HIST_DATA__": json.dumps(hist_records, ensure_ascii=False, allow_nan=False),
        "__HIST_MOS__": json.dumps(hist_mos_out, ensure_ascii=False, allow_nan=False),
        "__CONT_LAYERS__": json.dumps(cont_layers, ensure_ascii=False, allow_nan=False),
        "__CONT_SERIES__": json.dumps(cont_series_payload, ensure_ascii=False, allow_nan=False),
        "__CONT_MOS__": json.dumps(cont_mos_out, ensure_ascii=False, allow_nan=False),
        "__CAT_NOV__": json.dumps(cat_nov_records, ensure_ascii=False, allow_nan=False),
        "__HIST_FALLBACK__": json.dumps(hist_series_fallback, ensure_ascii=False),
        "__CONT_FALLBACK__": json.dumps(cont_series_fallback, ensure_ascii=False),
    }
    for k, v in replacements.items():
        html = html.replace(k, v)

    (REPO_DIR / "index.html").write_text(html, encoding="utf-8")

    print(f"Imágenes convertidas: PNG origen = {total_png / 1e6:.2f} MB -> WebP = {total_webp / 1e6:.2f} MB (reducción {100 * (1 - total_webp / total_png):.1f}%)")
    print(f"Escenas histórico: {len(hist_records)} | Cont RGB: {len(cont_rgb)} | SWIR: {len(cont_swir)} | NDWI: {len(cont_ndwi)} | SAR r83: {len(cont_r83)} | SAR r18: {len(cont_r18)}")
    print("index.html (con Plotly interactivo) generado OK.")


# ==============================================================================
# PLANTILLA HTML (SIN F-STRING PARA EVITAR CONFLICTOS DE LLAVES)
# ==============================================================================
HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Monitoreo Satelital Multitemporal — Tranque Pérez Caldera (2017–2026)</title>
  <meta name="description" content="Visor multitemporal interactivo (Plotly + comparador satelital) con imágenes Sentinel-2 L2A (2017–2026) y Sentinel-1 RTC SAR (Nov–Dic 2026) sobre el Tranque Pérez Caldera.">
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    :root {
      --bg:#0B1120; --panel:#111827; --panel2:#1E293B; --border:#334155;
      --text:#F8FAFC; --muted:#94A3B8; --accent:#0284C7; --cyan:#38BDF8;
      --ok:#10B981; --warn:#F59E0B; --bad:#EF4444; --snow:#93C5FD;
    }
    * { box-sizing:border-box; margin:0; padding:0; }
    body {
      font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
      background:var(--bg); color:var(--text); line-height:1.45; min-height:100vh;
    }
    .wrap { max-width:1420px; margin:0 auto; padding:16px 20px 42px; }
    header {
      display:flex; justify-content:space-between; align-items:flex-end; flex-wrap:wrap;
      gap:14px; padding-bottom:14px; border-bottom:1px solid var(--border);
    }
    header h1 { font-size:1.5rem; color:var(--cyan); letter-spacing:-0.02em; }
    header p { font-size:0.88rem; color:var(--muted); margin-top:3px; }
    .kpis { display:grid; grid-template-columns:repeat(4,minmax(150px,1fr)); gap:10px; margin:14px 0 16px; }
    @media (max-width:860px) { .kpis { grid-template-columns:repeat(2,1fr); } }
    .kpi { background:var(--panel); border:1px solid var(--border); border-radius:10px; padding:10px 14px; }
    .kpi .val { font-size:1.25rem; font-weight:700; color:var(--text); }
    .kpi .val.hi { color:var(--cyan); }
    .kpi .val.alert { color:#F87171; }
    .kpi .lbl { font-size:0.75rem; color:var(--muted); margin-top:2px; }

    .tabs { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:16px; border-bottom:1px solid var(--border); padding-bottom:10px; }
    .tab-btn {
      padding:9px 14px; border-radius:9px; border:1px solid var(--border);
      background:var(--panel); color:var(--muted); font-size:0.86rem; font-weight:600; cursor:pointer;
      transition:all .15s;
    }
    .tab-btn:hover { color:var(--text); border-color:var(--cyan); }
    .tab-btn.active { background:var(--accent); border-color:var(--cyan); color:#fff; }

    .tab-panel { display:none; }
    .tab-panel.active { display:block; }

    .layout { display:grid; grid-template-columns:360px 1fr; gap:18px; align-items:start; }
    @media (max-width:1024px) { .layout { grid-template-columns:1fr; } }
    .card { background:var(--panel); border:1px solid var(--border); border-radius:12px; padding:16px; }
    .card h3 { font-size:0.9rem; color:var(--cyan); margin-bottom:9px; padding-bottom:5px; border-bottom:1px solid rgba(148,163,184,.2); }
    .mt14 { margin-top:14px; }
    .mt18 { margin-top:18px; }
    .btn-grid { display:grid; grid-template-columns:1fr 1fr; gap:6px; margin-bottom:12px; }
    .btn-col { display:grid; grid-template-columns:1fr; gap:6px; margin-bottom:12px; }
    .btn {
      padding:7px 10px; border:1px solid #475569; background:var(--bg); color:var(--text);
      border-radius:8px; cursor:pointer; font-size:0.8rem; font-weight:600; text-align:center;
      transition:background .15s, border-color .15s;
    }
    .btn.left { text-align:left; }
    .btn:hover { border-color:var(--cyan); }
    .btn.active { background:var(--accent); border-color:var(--cyan); color:#fff; }
    .row { display:flex; gap:7px; margin-bottom:10px; }
    .row .btn { flex:1; }
    .slbl { display:flex; justify-content:space-between; font-size:0.82rem; font-weight:600; margin-bottom:4px; }
    input[type="range"] { width:100%; accent-color:var(--cyan); cursor:pointer; }
    select {
      width:100%; padding:7px 9px; background:var(--bg); color:var(--text);
      border:1px solid #475569; border-radius:6px; font-size:0.82rem; margin-bottom:8px;
    }
    .meta { list-style:none; font-size:0.79rem; margin-top:6px; }
    .meta li { display:flex; justify-content:space-between; gap:8px; padding:5px 0; border-bottom:1px solid rgba(255,255,255,.06); }
    .meta .k { color:var(--muted); }
    .meta .v { font-weight:600; text-align:right; word-break:break-word; }
    .alert-box {
      margin-top:10px; padding:8px 10px; border-radius:8px; font-size:0.77rem;
      border:1px solid var(--warn); background:rgba(245,158,11,.13); color:#FDE68A; display:none;
    }
    .hint { font-size:0.74rem; color:var(--muted); margin-top:8px; }

    .viewer {
      background:#060A13; border:1px solid var(--border); border-radius:12px;
      min-height:540px; display:flex; flex-direction:column; align-items:center; justify-content:center; padding:10px;
    }
    .viewer img.single-img { max-width:100%; max-height:760px; border-radius:6px; display:block; }
    .compare-box {
      position:relative; width:100%; max-width:640px; aspect-ratio:640/760;
      overflow:hidden; border-radius:6px; display:none; user-select:none; touch-action:none; cursor:ew-resize;
    }
    .compare-box img { position:absolute; inset:0; width:100%; height:100%; object-fit:contain; pointer-events:none; }
    .compare-top { position:absolute; inset:0; clip-path:inset(0 50% 0 0); pointer-events:none; }
    .split-line { position:absolute; top:0; bottom:0; left:50%; width:2px; background:var(--cyan); pointer-events:none; box-shadow:0 0 8px rgba(56,189,248,.9); }
    .split-knob {
      position:absolute; top:50%; left:50%; transform:translate(-50%,-50%);
      width:30px; height:30px; border-radius:50%; background:var(--cyan); color:#0B1120;
      font-weight:900; font-size:0.78rem; display:flex; align-items:center; justify-content:center;
      box-shadow:0 2px 10px rgba(0,0,0,.6); pointer-events:none;
    }
    .split-tag {
      position:absolute; top:10px; padding:3px 8px; border-radius:5px;
      background:rgba(11,17,32,.88); border:1px solid rgba(56,189,248,.4);
      font-size:0.74rem; font-weight:700; color:var(--cyan); pointer-events:none;
    }

    /* Plotly containers */
    .plotly-box { width:100%; min-height:460px; }
    .plotly-box.tall { min-height:560px; }
    .fallback-img { width:100%; border-radius:8px; background:#fff; display:block; }

    /* Galería mosaicos */
    .gal-title { font-size:1.05rem; color:var(--cyan); margin:16px 0 10px; }
    .gal-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(360px,1fr)); gap:14px; margin-bottom:22px; }
    @media (max-width:500px) { .gal-grid { grid-template-columns:1fr; } }
    .gal-card {
      background:var(--panel); border:1px solid var(--border); border-radius:12px;
      overflow:hidden; display:flex; flex-direction:column; cursor:pointer; transition:border-color .15s, transform .15s;
    }
    .gal-card:hover { border-color:var(--cyan); transform:translateY(-2px); }
    .gal-img-wrap { background:#fff; padding:6px; display:flex; align-items:center; justify-content:center; min-height:220px; }
    .gal-img-wrap img { width:100%; max-height:310px; object-fit:contain; display:block; }
    .gal-body { padding:12px 14px; }
    .gal-body h4 { font-size:0.9rem; color:var(--text); margin-bottom:4px; }
    .gal-body p { font-size:0.78rem; color:var(--muted); }

    /* Lightbox */
    .lightbox {
      position:fixed; inset:0; background:rgba(2,6,23,.94); z-index:999;
      display:none; flex-direction:column; align-items:center; justify-content:center; padding:18px;
    }
    .lightbox.open { display:flex; }
    .lightbox img { max-width:96vw; max-height:84vh; object-fit:contain; background:#fff; border-radius:8px; }
    .lb-bar { margin-top:10px; text-align:center; max-width:900px; }
    .lb-bar h4 { color:var(--cyan); font-size:0.95rem; }
    .lb-bar p { color:var(--muted); font-size:0.8rem; margin-top:2px; }
    .lb-close {
      position:fixed; top:14px; right:18px; width:38px; height:38px; border-radius:50%;
      background:var(--panel2); border:1px solid var(--cyan); color:#fff; font-size:1.2rem; cursor:pointer;
    }

    /* Metodología y tablas */
    .info-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(300px,1fr)); gap:14px; margin-bottom:18px; }
    .info-grid p, .info-grid li { font-size:0.83rem; color:#CBD5E1; margin-top:5px; }
    .info-grid ul { padding-left:18px; }
    .dl-row { display:flex; flex-wrap:wrap; gap:8px; margin-top:10px; }
    .dl-btn {
      display:inline-block; padding:8px 12px; border-radius:8px; border:1px solid var(--accent);
      background:rgba(2,132,199,.18); color:var(--cyan); text-decoration:none; font-size:0.8rem; font-weight:600;
    }
    .dl-btn:hover { background:var(--accent); color:#fff; }
    .tbl-wrap { overflow-x:auto; margin-top:8px; }
    table { width:100%; border-collapse:collapse; font-size:0.78rem; }
    th, td { padding:7px 9px; text-align:left; border-bottom:1px solid var(--border); white-space:nowrap; }
    th { background:var(--bg); color:var(--cyan); position:sticky; top:0; }
    tr:hover td { background:rgba(255,255,255,.03); }
    .tag-pre { color:#CBD5E1; }
    .tag-post { color:var(--ok); font-weight:700; }
    .tag-warn { color:var(--warn); font-weight:700; }
    .tag-bad { color:#F87171; font-weight:700; }
    .tag-snow { color:var(--snow); font-weight:700; }
    footer { margin-top:26px; padding-top:12px; border-top:1px solid var(--border); font-size:0.76rem; color:var(--muted); text-align:center; }
  </style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>Monitoreo Satelital Multitemporal — Tranque Pérez Caldera</h1>
      <p>Cuenca alta del río San Francisco / Mapocho · Sentinel-2 L2A (2017–2026) y Sentinel-1 RTC SAR (Nov–Dic 2026) · EPSG:32719</p>
    </div>
    <span style="font-size:0.78rem;color:var(--cyan);border:1px solid var(--accent);background:rgba(2,132,199,.16);padding:4px 10px;border-radius:999px;font-weight:600;">Plotly interactivo · Planetary Computer STAC</span>
  </header>

  <section class="kpis">
    <div class="kpi"><div class="val hi">44</div><div class="lbl">Escenas históricas S2 (40/40 trimestres + dic-2026)</div></div>
    <div class="kpi"><div class="val alert">31,56 ha</div><div class="lbl">Máximo NDWI &gt; 0,20 en 10 años (28 y 30-12-2026)</div></div>
    <div class="kpi"><div class="val alert">15,40 ha</div><div class="lbl">Clasificación agua SCL-6 al 30-12-2026</div></div>
    <div class="kpi"><div class="val">16 pasadas</div><div class="lbl">Radar SAR S1 (cubre nubes 08–23 dic 2026)</div></div>
  </section>

  <nav class="tabs" role="tablist">
    <button class="tab-btn active" data-tab="hist" onclick="switchTab('hist')">1. Histórico 2017–2026 (44)</button>
    <button class="tab-btn" data-tab="cont" onclick="switchTab('cont')">2. Contingencia Nov–Dic 2026 (Óptico + SAR)</button>
    <button class="tab-btn" data-tab="mos" onclick="switchTab('mos')">3. Gráficos y Mosaicos</button>
    <button class="tab-btn" data-tab="docs" onclick="switchTab('docs')">4. Datos, Catálogo y Metodología</button>
  </nav>

  <!-- TAB 1: HISTÓRICO 2017-2026 -->
  <section id="tab-hist" class="tab-panel active">
    <div class="layout">
      <div class="card">
        <h3>1. Subconjunto</h3>
        <div class="btn-grid" id="h-subsets"></div>

        <h3>2. Modo de Visualización</h3>
        <div class="row">
          <button class="btn active" id="h-btn-single" onclick="hSetMode('single')">Serie</button>
          <button class="btn" id="h-btn-split" onclick="hSetMode('split')">Split Antes/Después</button>
        </div>

        <div id="h-single-ctrl">
          <div class="slbl"><span>Fecha</span><span id="h-lbl-date" style="color:var(--cyan);">—</span></div>
          <input type="range" id="h-slider" min="0" max="0" value="0" oninput="hSlide(this.value)">
          <div class="row" style="margin-top:8px;">
            <button class="btn" onclick="hStep(-1)">◀ Ant.</button>
            <button class="btn" id="h-btn-play" onclick="hTogglePlay()">▶ Play</button>
            <button class="btn" onclick="hStep(1)">Sig. ▶</button>
          </div>
        </div>

        <div id="h-split-ctrl" style="display:none;">
          <div class="slbl"><span>Izquierda (Antes)</span></div>
          <select id="h-sel-l" onchange="hUpdateSplit()"></select>
          <div class="slbl"><span>Derecha (Después)</span></div>
          <select id="h-sel-r" onchange="hUpdateSplit()"></select>
          <div class="slbl"><span>Divisor</span><span id="h-lbl-split">50%</span></div>
          <input type="range" id="h-split-range" min="0" max="100" value="50" oninput="hMoveSplit(this.value)">
        </div>

        <h3 class="mt14">3. Metadatos de la Escena</h3>
        <ul class="meta" id="h-meta"></ul>
        <div class="alert-box" id="h-alert"></div>
        <p class="hint">Atajos: flechas ← / → avanzan fechas · clic en un punto del gráfico inferior salta a esa escena.</p>
      </div>

      <div class="viewer">
        <img id="h-main-img" class="single-img" alt="Tranque Pérez Caldera histórico">
        <div class="compare-box" id="h-comp-box">
          <img id="h-comp-r" alt="Después">
          <div class="compare-top" id="h-comp-top"><img id="h-comp-l" alt="Antes"></div>
          <div class="split-line" id="h-split-line"></div>
          <div class="split-knob" id="h-split-knob">⇆</div>
          <div class="split-tag" style="left:10px;" id="h-tag-l"></div>
          <div class="split-tag" style="right:10px;" id="h-tag-r"></div>
        </div>
      </div>
    </div>

    <div class="card mt18">
      <h3>Serie histórica interactiva 2017–2026 (Plotly — clic en cualquier punto para abrir la imagen)</h3>
      <div id="plot-hist-tab1" class="plotly-box tall"></div>
      <p class="hint">Puedes hacer zoom por arrastre, activar/ocultar trazas desde la leyenda (incl. <code>NDWI &gt; 0,0</code>) y usar los botones superiores de rango temporal. Las dos mitades (<code>pre_04.00</code> y <code>post_04.00</code>) no se unen por la ruptura de procesamiento Sen2Cor del 25-01-2022.</p>
    </div>
  </section>

  <!-- TAB 2: CONTINGENCIA NOV-DIC 2026 -->
  <section id="tab-cont" class="tab-panel">
    <div class="layout">
      <div class="card">
        <h3>1. Capa / Sensor</h3>
        <div class="btn-col" id="c-layers"></div>

        <h3>2. Modo de Visualización</h3>
        <div class="row">
          <button class="btn active" id="c-btn-single" onclick="cSetMode('single')">Serie</button>
          <button class="btn" id="c-btn-split" onclick="cSetMode('split')">Split Antes/Después</button>
        </div>

        <div id="c-single-ctrl">
          <div class="slbl"><span>Fecha</span><span id="c-lbl-date" style="color:var(--cyan);">—</span></div>
          <input type="range" id="c-slider" min="0" max="0" value="0" oninput="cSlide(this.value)">
          <div class="row" style="margin-top:8px;">
            <button class="btn" onclick="cStep(-1)">◀ Ant.</button>
            <button class="btn" id="c-btn-play" onclick="cTogglePlay()">▶ Play</button>
            <button class="btn" onclick="cStep(1)">Sig. ▶</button>
          </div>
        </div>

        <div id="c-split-ctrl" style="display:none;">
          <div class="slbl"><span>Izquierda (Antes)</span></div>
          <select id="c-sel-l" onchange="cUpdateSplit()"></select>
          <div class="slbl"><span>Derecha (Después)</span></div>
          <select id="c-sel-r" onchange="cUpdateSplit()"></select>
          <div class="slbl"><span>Divisor</span><span id="c-lbl-split">50%</span></div>
          <input type="range" id="c-split-range" min="0" max="100" value="50" oninput="cMoveSplit(this.value)">
        </div>

        <h3 class="mt14">3. Metadatos de la Escena</h3>
        <ul class="meta" id="c-meta"></ul>
        <p class="hint">Clic en un punto del gráfico inferior cambia la capa/fecha automáticamente. Calibración SAR vs S2 28-12 (NDWI &gt; 0,20): rel=83 VV ≤ −17,00 dB (F1=0,711) · rel=18 VV ≤ −15,25 dB (F1=0,667).</p>
      </div>

      <div class="viewer">
        <img id="c-main-img" class="single-img" alt="Tranque Pérez Caldera contingencia 2026">
        <div class="compare-box" id="c-comp-box">
          <img id="c-comp-r" alt="Después">
          <div class="compare-top" id="c-comp-top"><img id="c-comp-l" alt="Antes"></div>
          <div class="split-line" id="c-split-line"></div>
          <div class="split-knob" id="c-split-knob">⇆</div>
          <div class="split-tag" style="left:10px;" id="c-tag-l"></div>
          <div class="split-tag" style="right:10px;" id="c-tag-r"></div>
        </div>
      </div>
    </div>

    <div class="card mt18">
      <h3>Evolución superficial Nov–Dic 2026 (Plotly — Óptico S2 + Estimación derivada SAR S1)</h3>
      <div id="plot-cont-tab2" class="plotly-box"></div>
      <p class="hint">Sin interpolación en fechas nubosas (banda gris 08–23 dic). La serie radar SAR mide baja retrodispersión VV calibrada y no equivale directamente a volumen ni a NDWI óptico.</p>
    </div>
  </section>

  <!-- TAB 3: GRÁFICOS Y MOSAICOS -->
  <section id="tab-mos" class="tab-panel">
    <div class="card">
      <h3>Serie histórica interactiva 2017–2026 (Plotly)</h3>
      <div id="plot-hist-tab3" class="plotly-box tall"></div>
    </div>
    <div class="card mt14">
      <h3>Evolución superficial Nov–Dic 2026 — Óptico + SAR (Plotly)</h3>
      <div id="plot-cont-tab3" class="plotly-box"></div>
    </div>

    <h2 class="gal-title">Mosaicos Históricos 2017–2026 (3 láminas)</h2>
    <div class="gal-grid" id="gal-hist"></div>
    <h2 class="gal-title">Mosaicos Contingencia Nov–Dic 2026 — Óptico y Radar SAR (4 láminas)</h2>
    <div class="gal-grid" id="gal-cont"></div>
    <p class="hint">Haz clic en cualquier mosaico para abrirlo a pantalla completa (ESC para cerrar).</p>
  </section>

  <!-- TAB 4: DATOS, CATÁLOGO Y METODOLOGÍA -->
  <section id="tab-docs" class="tab-panel">
    <div class="info-grid">
      <div class="card">
        <h3>Fuente, Proyección y Referencias</h3>
        <ul>
          <li><strong>Catálogo:</strong> Microsoft Planetary Computer STAC (<code>sentinel-2-l2a</code>, <code>sentinel-1-rtc</code>, <code>landsat-c2-l2</code>).</li>
          <li><strong>CRS:</strong> <code>EPSG:32719</code> (UTM WGS84 Huso 19 Sur).</li>
          <li><strong>AOI principal (1.800 ha):</strong> E 373.200–376.800, N 6.322.000–6.327.000.</li>
          <li><strong>Sub-ventana cubeta (390 ha):</strong> E 374.300–375.600, N 6.323.000–6.326.000.</li>
          <li><strong>Referencias SEA / SERNAGEOMIN:</strong> Copihue (375.109, 6.325.787), PC1 (375.040, 6.325.202), PC2 (374.800, 6.324.044).</li>
        </ul>
      </div>
      <div class="card">
        <h3>Estándares y Ruptura de Baseline</h3>
        <ul>
          <li><strong>BOA_ADD_OFFSET (S2 L2A):</strong> leído por escena desde <code>s2:processing_baseline</code> (0 si &lt; 04.00; 1000 si ≥ 04.00). Reflectancia negativa residual truncada a 0 antes de índices.</li>
          <li><strong>Ruptura Sen2Cor 04.00 (25-01-2022):</strong> cambio oficial del procesador de Copernicus que añadió offset −1000 y modificó el clasificador atmosférico/SCL. Aunque el offset sí se corrige, existe una discontinuidad residual; por eso se separan 2017–2021 y 2022–2026.</li>
          <li><strong>Ventana nubosa nov–dic 2026:</strong> entre el 08 y el 23-12 las 5 pasadas S2 tuvieron 95,7 %–100 % nubes sobre cubeta (no se interpola).</li>
          <li><strong>Radar SAR:</strong> las hectáreas reportadas corresponden a baja retrodispersión γ⁰ VV calibrada (estimación derivada, no equivale a volumen).</li>
        </ul>
      </div>
      <div class="card">
        <h3>Descarga de Datos CSV</h3>
        <p>Al leer los CSV en Python usar <code>dtype={'baseline': str}</code> para conservar ceros iniciales (<code>'02.12'</code>, <code>'05.13'</code>).</p>
        <div class="dl-row">
          <a class="dl-btn" href="data/serie_historica_2017_2026.csv" download>⬇ Serie Histórica 2017–2026</a>
          <a class="dl-btn" href="data/catalogo_evaluado_2017_2026.csv" download>⬇ Catálogo Evaluado 2017–2026</a>
          <a class="dl-btn" href="data/series_cubeta_novdic_2026.csv" download>⬇ Serie Nov–Dic 2026 (S2 + SAR)</a>
          <a class="dl-btn" href="data/catalogo_evaluado_novdic_2026.csv" download>⬇ Catálogo Nov–Dic 2026</a>
        </div>
      </div>
    </div>

    <div class="card">
      <h3>Serie Histórica Completa (44 escenas Sentinel-2 L2A)</h3>
      <div class="tbl-wrap">
        <table>
          <thead><tr><th>Fecha</th><th>Trim.</th><th>Estación</th><th>Plataforma</th><th>Baseline</th><th>Offset</th><th>Régimen</th><th>Clear</th><th>Nieve</th><th>NDWI&gt;0,20</th><th>NDWI&gt;0,0</th><th>SCL-6</th></tr></thead>
          <tbody id="tbl-hist"></tbody>
        </table>
      </div>
    </div>

    <div class="card mt14">
      <h3>Catálogo Evaluado Contingencia Nov–Dic 2026 (incluye escenas nubladas rechazadas)</h3>
      <div class="tbl-wrap">
        <table>
          <thead><tr><th>Sensor</th><th>Plataforma</th><th>Fecha</th><th>Tile / Órbita</th><th>Res.</th><th>Nubes Esc.</th><th>Clear Cub.</th><th>Estado</th><th>ID STAC</th></tr></thead>
          <tbody id="tbl-nov"></tbody>
        </table>
      </div>
    </div>
  </section>

  <footer>
    Visualizador estático de datos satelitales públicos (Copernicus Sentinel-2 L2A y Sentinel-1 RTC vía Microsoft Planetary Computer). Gráficos interactivos con Plotly.js y respaldo estático offline.
  </footer>
</div>

<!-- Lightbox -->
<div class="lightbox" id="lightbox" onclick="if(event.target===this) closeLB()">
  <button class="lb-close" onclick="closeLB()" aria-label="Cerrar">×</button>
  <img id="lb-img" alt="">
  <div class="lb-bar"><h4 id="lb-title"></h4><p id="lb-desc"></p></div>
</div>

<script>
const HIST_DATA = __HIST_DATA__;
const HIST_MOS = __HIST_MOS__;
const CONT_LAYERS = __CONT_LAYERS__;
const CONT_SERIES = __CONT_SERIES__;
const CONT_MOS = __CONT_MOS__;
const CAT_NOV = __CAT_NOV__;
const HIST_FALLBACK = __HIST_FALLBACK__;
const CONT_FALLBACK = __CONT_FALLBACK__;

let activeTab = 'hist';
function switchTab(t) {
  hStopPlay(); cStopPlay();
  activeTab = t;
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('active', b.dataset.tab === t));
  document.querySelectorAll('.tab-panel').forEach(p => p.classList.toggle('active', p.id === 'tab-' + t));
  if (typeof Plotly !== 'undefined') {
    setTimeout(() => {
      if (t === 'hist') resizePlot('plot-hist-tab1');
      if (t === 'cont') resizePlot('plot-cont-tab2');
      if (t === 'mos') { resizePlot('plot-hist-tab3'); resizePlot('plot-cont-tab3'); }
    }, 45);
  }
}

function resizePlot(id) {
  const el = document.getElementById(id);
  if (el && el.data) Plotly.Plots.resize(el);
}

// ===================== PLOTLY HELPERS =====================
function showFallback(divId, imgSrc, altText) {
  const el = document.getElementById(divId);
  if (!el) return;
  el.innerHTML = `<img class="fallback-img" src="${imgSrc}" alt="${altText}">` +
    `<p class="hint">Plotly.js no pudo cargarse (sin conexión); se muestra el gráfico estático de respaldo.</p>`;
}

function renderHistPlotly(divId, onClickDate) {
  if (typeof Plotly === 'undefined') {
    showFallback(divId, HIST_FALLBACK, 'Serie histórica 2017–2026');
    return;
  }
  const el = document.getElementById(divId);
  const preOk = HIST_DATA.filter(r => r.regimen === 'pre_04.00' && !r.flag_nieve);
  const preSnow = HIST_DATA.filter(r => r.regimen === 'pre_04.00' && r.flag_nieve);
  const postOk = HIST_DATA.filter(r => r.regimen === 'post_04.00' && !r.flag_nieve);
  const postSnow = HIST_DATA.filter(r => r.regimen === 'post_04.00' && r.flag_nieve);
  const preAll = HIST_DATA.filter(r => r.regimen === 'pre_04.00');
  const postAll = HIST_DATA.filter(r => r.regimen === 'post_04.00');

  // Mediana Q4 post-04.00 (2022–2025, baja nieve)
  const q4PostVals = HIST_DATA
    .filter(r => r.q === 4 && r.anio >= 2022 && r.anio <= 2025 && !r.flag_nieve)
    .map(r => r.ndwi02_num).sort((a, b) => a - b);
  const medQ4 = q4PostVals.length
    ? (q4PostVals.length % 2 ? q4PostVals[(q4PostVals.length - 1) / 2] : (q4PostVals[q4PostVals.length / 2 - 1] + q4PostVals[q4PostVals.length / 2]) / 2)
    : 14.7;
  const maxQ4 = q4PostVals.length ? Math.max(...q4PostVals) : 21.7;

  const hoverTop = r => [
    `<b>${r.date} (${r.yq} ${r.estacion})</b>`,
    `NDWI &gt; 0,20: <b>${r.ndwi02_num.toFixed(2)} ha</b>`,
    `NDWI &gt; 0,0: ${r.ndwi00_num.toFixed(2)} ha`,
    `SCL-6: ${r.scl6_num.toFixed(2)} ha`,
    `Clear: ${r.clear_num.toFixed(1)}% · Nieve: ${r.nieve_num.toFixed(1)}%`,
    `Baseline: ${r.bl} (off=${r.offset}, ${r.regimen})`,
  ].join('<br>');

  const traces = [
    {
      x: preOk.map(r => r.date), y: preOk.map(r => r.ndwi02_num),
      text: preOk.map(hoverTop), customdata: preOk.map(r => r.date),
      hovertemplate: '%{text}<extra></extra>',
      name: 'NDWI > 0,20 — pre_04.00 (off=0)',
      mode: 'lines+markers', line: { color: '#94A3B8', width: 2 },
      marker: { size: 7, color: '#94A3B8' }, xaxis: 'x', yaxis: 'y',
    },
    {
      x: postOk.map(r => r.date), y: postOk.map(r => r.ndwi02_num),
      text: postOk.map(hoverTop), customdata: postOk.map(r => r.date),
      hovertemplate: '%{text}<extra></extra>',
      name: 'NDWI > 0,20 — post_04.00 (off=1000)',
      mode: 'lines+markers', line: { color: '#38BDF8', width: 2.4 },
      marker: { size: 7.5, color: '#38BDF8' }, xaxis: 'x', yaxis: 'y',
    },
    {
      x: [...preSnow, ...postSnow].map(r => r.date),
      y: [...preSnow, ...postSnow].map(r => r.ndwi02_num),
      text: [...preSnow, ...postSnow].map(hoverTop),
      customdata: [...preSnow, ...postSnow].map(r => r.date),
      hovertemplate: '%{text}<extra>Alta nieve</extra>',
      name: 'NDWI > 0,20 — alta nieve / parcial',
      mode: 'markers',
      marker: { size: 8.5, color: '#0B1120', line: { color: '#38BDF8', width: 2 } },
      xaxis: 'x', yaxis: 'y',
    },
    {
      x: HIST_DATA.map(r => r.date), y: HIST_DATA.map(r => r.ndwi00_num),
      text: HIST_DATA.map(hoverTop), customdata: HIST_DATA.map(r => r.date),
      hovertemplate: '%{text}<extra>NDWI > 0,0</extra>',
      name: 'NDWI > 0,0 (incl. borde húmedo)',
      mode: 'lines+markers', visible: 'legendonly',
      line: { color: '#7DD3FC', width: 1.3, dash: 'dot' },
      marker: { size: 4.5, color: '#7DD3FC' }, xaxis: 'x', yaxis: 'y',
    },
    {
      x: ['2022-01-25', '2026-12-31'], y: [medQ4, medQ4],
      name: `Mediana Q4 2022–2025: ${medQ4.toFixed(1)} ha (máx. ${maxQ4.toFixed(1)})`,
      mode: 'lines', line: { color: '#0EA5E9', width: 1.4, dash: 'dot' },
      hovertemplate: `Mediana Q4 2022–2025: ${medQ4.toFixed(2)} ha<extra></extra>`,
      xaxis: 'x', yaxis: 'y',
    },
    // Panel inferior: SCL-6 y Nieve
    {
      x: preAll.map(r => r.date), y: preAll.map(r => r.scl6_num),
      customdata: preAll.map(r => r.date),
      hovertemplate: '<b>%{x}</b><br>SCL-6: %{y:.2f} ha<extra>pre_04.00</extra>',
      name: 'SCL-6 Agua — pre_04.00',
      mode: 'lines+markers', line: { color: '#64748B', width: 1.6, dash: 'dash' },
      marker: { size: 5.5, symbol: 'square', color: '#64748B' }, xaxis: 'x', yaxis: 'y2',
    },
    {
      x: postAll.map(r => r.date), y: postAll.map(r => r.scl6_num),
      customdata: postAll.map(r => r.date),
      hovertemplate: '<b>%{x}</b><br>SCL-6: %{y:.2f} ha<extra>post_04.00</extra>',
      name: 'SCL-6 Agua — post_04.00',
      mode: 'lines+markers', line: { color: '#10B981', width: 1.8, dash: 'dash' },
      marker: { size: 6, symbol: 'square', color: '#10B981' }, xaxis: 'x', yaxis: 'y2',
    },
    {
      x: HIST_DATA.map(r => r.date), y: HIST_DATA.map(r => r.nieve_num),
      type: 'bar', name: 'Nieve SCL-11 cubeta (%)',
      marker: { color: 'rgba(147,197,253,0.45)' },
      width: 1000 * 60 * 60 * 24 * 22,
      hovertemplate: '<b>%{x}</b><br>Nieve SCL-11: %{y:.1f}%<extra></extra>',
      xaxis: 'x', yaxis: 'y3',
    },
  ];

  const layout = {
    paper_bgcolor: '#111827',
    plot_bgcolor: '#0B1120',
    font: { color: '#E2E8F0', size: 11.5, family: '-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif' },
    margin: { t: 54, r: 58, b: 84, l: 58 },
    hovermode: 'closest',
    barmode: 'overlay',
    legend: { orientation: 'h', y: -0.15, x: 0.5, xanchor: 'center', font: { size: 10.5 } },
    xaxis: {
      range: ['2016-11-01', '2027-02-15'],
      gridcolor: '#1E293B', linecolor: '#334155', zeroline: false,
      rangeselector: {
        bgcolor: '#1E293B', activecolor: '#0284C7', font: { color: '#F8FAFC', size: 10.5 },
        x: 0, y: 1.11,
        buttons: [
          { count: 10, label: 'Todo (2017–2026)', step: 'year', stepmode: 'backward' },
          { label: 'Post-04.00', step: 'all', args: ['xaxis.range', ['2021-11-15', '2027-02-01']] },
        ],
      },
    },
    yaxis: {
      title: 'NDWI > 0,20 (ha)', domain: [0.46, 1.0], range: [0, 38],
      gridcolor: '#1E293B', linecolor: '#334155', zeroline: false,
    },
    yaxis2: {
      title: 'SCL-6 (ha)', domain: [0.0, 0.38], range: [0, 28],
      gridcolor: '#1E293B', linecolor: '#334155', zeroline: false, titlefont: { color: '#10B981' }, tickfont: { color: '#10B981' },
    },
    yaxis3: {
      title: 'Nieve (%)', domain: [0.0, 0.38], range: [0, 105],
      overlaying: 'y2', side: 'right', showgrid: false, titlefont: { color: '#93C5FD' }, tickfont: { color: '#93C5FD' },
    },
    shapes: [
      { type: 'line', xref: 'x', yref: 'paper', x0: '2022-01-25', x1: '2022-01-25', y0: 0, y1: 1, line: { color: '#94A3B8', width: 1.5, dash: 'dash' } },
      { type: 'rect', xref: 'x', yref: 'paper', x0: '2026-11-24', x1: '2026-12-31', y0: 0, y1: 1, fillcolor: 'rgba(248,113,113,0.16)', line: { width: 0 }, layer: 'below' },
    ],
    annotations: [
      {
        xref: 'x', yref: 'y', x: '2022-01-25', y: 34.5, xanchor: 'left', xshift: 8,
        text: 'Ruptura baseline 04.00<br>(25-01-2022, Sen2Cor)',
        showarrow: false, font: { size: 10.5, color: '#E2E8F0' },
        bgcolor: 'rgba(30,41,59,0.92)', bordercolor: '#64748B', borderwidth: 1, borderpad: 4,
      },
      {
        xref: 'x', yref: 'y', x: '2026-12-30', y: 31.56, ax: -58, ay: -26,
        text: '<b>Máx. 31,6 ha</b><br>(28 y 30-12)', showarrow: true, arrowcolor: '#F87171', arrowhead: 2,
        font: { size: 10, color: '#FECACA' }, bgcolor: 'rgba(127,29,29,0.9)', bordercolor: '#F87171', borderwidth: 1, borderpad: 3,
      },
    ],
    updatemenus: [{
      type: 'buttons', direction: 'right', x: 1, xanchor: 'right', y: 1.11,
      bgcolor: '#1E293B', bordercolor: '#475569', font: { color: '#F8FAFC', size: 10.5 },
      showactive: false,
      buttons: [
        { label: 'Todo 2017–2026', method: 'relayout', args: [{ 'xaxis.range': ['2016-11-01', '2027-02-15'] }] },
        { label: 'Post-04.00 (2022–2026)', method: 'relayout', args: [{ 'xaxis.range': ['2021-11-15', '2027-01-20'] }] },
        { label: 'Contingencia 2026', method: 'relayout', args: [{ 'xaxis.range': ['2026-11-01', '2027-01-05'] }] },
      ],
    }],
  };
  // Ocultar rangeselector automático duplicado y dejar solo updatemenus limpios
  delete layout.xaxis.rangeselector;

  const config = { responsive: true, displaylogo: false, modeBarButtonsToRemove: ['lasso2d', 'select2d'] };
  Plotly.newPlot(el, traces, layout, config).then(() => {
    if (onClickDate) {
      el.on('plotly_click', ev => {
        const d = ev.points && ev.points[0] && ev.points[0].customdata;
        if (d) onClickDate(d);
      });
    }
  });
}

function renderContPlotly(divId, onClickPoint) {
  if (typeof Plotly === 'undefined') {
    showFallback(divId, CONT_FALLBACK, 'Serie temporal nov–dic 2026');
    return;
  }
  const el = document.getElementById(divId);
  const s2 = CONT_SERIES.s2;
  const r83 = CONT_SERIES.r83;
  const r18 = CONT_SERIES.r18;

  const traces = [
    {
      x: s2.map(d => d.date), y: s2.map(d => d.ndwi02_num),
      text: s2.map(d => `<b>${d.date}</b> (${d.plat})<br>NDWI &gt; 0,20: <b>${d.ndwi02_num.toFixed(2)} ha</b><br>NDWI &gt; 0,0: ${d.ndwi00_num.toFixed(2)} ha<br>SCL-6: ${d.scl6_num.toFixed(2)} ha<br>Clear cubeta: ${d.clear_num.toFixed(1)}% · bl=${d.bl}`),
      customdata: s2.map(d => ({ layer: 'rgb', date: d.date })),
      hovertemplate: '%{text}<extra></extra>',
      name: 'Sentinel-2 NDWI > 0,20 (agua nítida)',
      mode: 'lines+markers', line: { color: '#38BDF8', width: 2.8 },
      marker: { size: 9, color: '#38BDF8', line: { color: '#0B1120', width: 1 } },
    },
    {
      x: s2.map(d => d.date), y: s2.map(d => d.ndwi00_num),
      text: s2.map(d => `<b>${d.date}</b><br>NDWI &gt; 0,0: <b>${d.ndwi00_num.toFixed(2)} ha</b> (incl. borde húmedo/neblina)`),
      customdata: s2.map(d => ({ layer: 'ndwi', date: d.date })),
      hovertemplate: '%{text}<extra></extra>',
      name: 'Sentinel-2 NDWI > 0,0 (incl. borde/neblina)',
      mode: 'lines+markers', line: { color: '#7DD3FC', width: 1.5, dash: 'dot' },
      marker: { size: 6, color: '#7DD3FC' },
    },
    {
      x: s2.map(d => d.date), y: s2.map(d => d.scl6_num),
      text: s2.map(d => `<b>${d.date}</b><br>SCL-6 Sen2Cor: <b>${d.scl6_num.toFixed(2)} ha</b>`),
      customdata: s2.map(d => ({ layer: 'rgb', date: d.date })),
      hovertemplate: '%{text}<extra></extra>',
      name: 'Sentinel-2 SCL-6 Agua (Sen2Cor)',
      mode: 'lines+markers', line: { color: '#10B981', width: 2.0, dash: 'dash' },
      marker: { size: 7.5, symbol: 'square', color: '#10B981' },
    },
    {
      x: r83.map(d => d.date), y: r83.map(d => d.sar_ha_num),
      text: r83.map(d => `<b>${d.date}</b> (${d.plat} Desc. rel=83)<br>Baja retrodisp. estim.: <b>${d.sar_ha_num.toFixed(2)} ha</b><br>VV mediana cubeta: ${d.vv_med_num.toFixed(2)} dB`),
      customdata: r83.map(d => ({ layer: 'r83', date: d.date })),
      hovertemplate: '%{text}<extra>Estim. SAR</extra>',
      name: 'Estim. derivada S1 SAR Desc. rel=83 (VV≤−17,0 dB, F1=0,71)',
      mode: 'lines+markers', line: { color: '#F87171', width: 1.8 },
      marker: { size: 7.5, symbol: 'triangle-up', color: '#F87171' },
    },
    {
      x: r18.map(d => d.date), y: r18.map(d => d.sar_ha_num),
      text: r18.map(d => `<b>${d.date}</b> (${d.plat} Asc. rel=18)<br>Baja retrodisp. estim.: <b>${d.sar_ha_num.toFixed(2)} ha</b><br>VV mediana cubeta: ${d.vv_med_num.toFixed(2)} dB`),
      customdata: r18.map(d => ({ layer: 'r18', date: d.date })),
      hovertemplate: '%{text}<extra>Estim. SAR</extra>',
      name: 'Estim. derivada S1 SAR Asc. rel=18 (VV≤−15,25 dB, F1=0,67)',
      mode: 'lines+markers', line: { color: '#C084FC', width: 1.8 },
      marker: { size: 7.5, symbol: 'triangle-down', color: '#C084FC' },
    },
  ];

  const shapes = [
    { type: 'rect', xref: 'x', yref: 'paper', x0: '2026-12-07 12:00', x1: '2026-12-23 12:00', y0: 0, y1: 1, fillcolor: 'rgba(148,163,184,0.16)', line: { width: 0 }, layer: 'below' },
    ...CONT_SERIES.hitos.map(h => ({
      type: 'line', xref: 'x', yref: 'paper', x0: h.date, x1: h.date, y0: 0, y1: 1,
      line: { color: h.color, width: 1.3, dash: 'dot' },
    })),
  ];

  const annotations = [
    {
      xref: 'x', yref: 'paper', x: '2026-12-15', y: 0.03, showarrow: false,
      text: 'Ventana nubosa óptica S2 (95,7–100 % nube · sin interpolar)',
      font: { size: 10, color: '#CBD5E1' }, bgcolor: 'rgba(15,23,42,0.75)', borderpad: 3,
    },
    ...CONT_SERIES.hitos.map(h => ({
      xref: 'x', yref: 'paper', x: h.date, y: h.y,
      xanchor: h.align || 'left', xshift: (h.align === 'right') ? -4 : 4,
      text: h.label, showarrow: false,
      font: { size: 9.5, color: h.color },
      bgcolor: 'rgba(15,23,42,0.9)', bordercolor: h.color, borderwidth: 0.8, borderpad: 2.5,
    })),
  ];

  const layout = {
    paper_bgcolor: '#111827',
    plot_bgcolor: '#0B1120',
    font: { color: '#E2E8F0', size: 11.5, family: '-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif' },
    margin: { t: 28, r: 28, b: 96, l: 58 },
    hovermode: 'closest',
    legend: { orientation: 'h', y: -0.22, x: 0.5, xanchor: 'center', font: { size: 10.5 } },
    xaxis: { range: ['2026-11-12', '2027-01-01'], gridcolor: '#1E293B', linecolor: '#334155', zeroline: false },
    yaxis: { title: 'Superficie en cubeta (ha)', range: [0, 78], gridcolor: '#1E293B', linecolor: '#334155', zeroline: false },
    shapes,
    annotations,
  };

  const config = { responsive: true, displaylogo: false, modeBarButtonsToRemove: ['lasso2d', 'select2d'] };
  Plotly.newPlot(el, traces, layout, config).then(() => {
    if (onClickPoint) {
      el.on('plotly_click', ev => {
        const cd = ev.points && ev.points[0] && ev.points[0].customdata;
        if (cd && cd.date) onClickPoint(cd.layer, cd.date);
      });
    }
  });
}

// Utilidad drag mouse + touch para split comparators
function bindSplitDrag(boxId, moveFn, rangeId) {
  const box = document.getElementById(boxId);
  let active = false;
  const apply = clientX => {
    const rect = box.getBoundingClientRect();
    const pct = Math.max(0, Math.min(100, Math.round(((clientX - rect.left) / rect.width) * 100)));
    document.getElementById(rangeId).value = pct;
    moveFn(pct);
  };
  box.addEventListener('pointerdown', e => { active = true; box.setPointerCapture(e.pointerId); apply(e.clientX); });
  box.addEventListener('pointermove', e => { if (active) apply(e.clientX); });
  box.addEventListener('pointerup', () => { active = false; });
  box.addEventListener('pointercancel', () => { active = false; });
}

// ===================== TAB 1: HISTÓRICO =====================
const H_SUBSETS = {
  q4:  { label: 'Homóloga Q4 (14)', fn: r => r.q === 4 },
  all: { label: 'Todas (44)', fn: r => true },
  q1:  { label: 'Verano Q1 (10)', fn: r => r.q === 1 },
  q2:  { label: 'Otoño Q2 (10)', fn: r => r.q === 2 },
  q3:  { label: 'Invierno Q3 (10)', fn: r => r.q === 3 },
  c26: { label: 'Cont. 2026 (5)', fn: r => r.grupo === 'Contingencia_2026' },
};
let hSub = 'q4', hItems = [], hMode = 'single', hTimer = null;

function hRenderSubBtns() {
  const w = document.getElementById('h-subsets');
  w.innerHTML = '';
  for (const [k, v] of Object.entries(H_SUBSETS)) {
    const b = document.createElement('button');
    b.className = 'btn' + (k === hSub ? ' active' : '');
    b.textContent = v.label;
    b.onclick = () => hSetSubset(k);
    w.appendChild(b);
  }
}
function hSetSubset(k, targetDate = null) {
  hStopPlay();
  hSub = k;
  hItems = HIST_DATA.filter(H_SUBSETS[k].fn);
  hRenderSubBtns();
  const s = document.getElementById('h-slider');
  s.max = Math.max(0, hItems.length - 1);
  let startIdx = Math.max(0, hItems.length - 1);
  if (targetDate) {
    const fi = hItems.findIndex(x => x.date === targetDate);
    if (fi >= 0) startIdx = fi;
  }
  s.value = startIdx;
  hSlide(startIdx);
  const sl = document.getElementById('h-sel-l'), sr = document.getElementById('h-sel-r');
  sl.innerHTML = ''; sr.innerHTML = '';
  hItems.forEach((it, i) => {
    const txt = `${it.date} (${it.yq}, ${it.regimen === 'pre_04.00' ? 'pre' : 'post'})`;
    sl.add(new Option(txt, i)); sr.add(new Option(txt, i));
  });
  if (k === 'q4') {
    const idx25 = hItems.findIndex(x => x.date === '2025-12-18');
    sl.value = idx25 >= 0 ? idx25 : Math.max(0, hItems.length - 2);
  } else {
    sl.value = Math.max(0, hItems.length - 2);
  }
  sr.value = Math.max(0, hItems.length - 1);
  hUpdateSplit();
}
function hJumpToDate(dateStr) {
  let idx = hItems.findIndex(x => x.date === dateStr);
  if (idx < 0) {
    hSetSubset('all', dateStr);
  } else {
    hSetMode('single');
    document.getElementById('h-slider').value = idx;
    hSlide(idx);
  }
  window.scrollTo({ top: 0, behavior: 'smooth' });
}
function hSetMode(m) {
  hStopPlay(); hMode = m;
  document.getElementById('h-btn-single').classList.toggle('active', m === 'single');
  document.getElementById('h-btn-split').classList.toggle('active', m === 'split');
  document.getElementById('h-single-ctrl').style.display = m === 'single' ? 'block' : 'none';
  document.getElementById('h-split-ctrl').style.display = m === 'split' ? 'block' : 'none';
  document.getElementById('h-main-img').style.display = m === 'single' ? 'block' : 'none';
  document.getElementById('h-comp-box').style.display = m === 'split' ? 'block' : 'none';
  if (m === 'split') hUpdateSplit();
}
function hSlide(idx) {
  if (!hItems.length) return;
  const it = hItems[Number(idx)];
  document.getElementById('h-lbl-date').textContent = `${it.date} (${it.yq})`;
  document.getElementById('h-main-img').src = it.file;
  document.getElementById('h-meta').innerHTML = `
    <li><span class="k">Trimestre / estación</span><span class="v">${it.yq} · ${it.estacion}</span></li>
    <li><span class="k">Plataforma</span><span class="v">${it.plat}</span></li>
    <li><span class="k">Baseline / offset</span><span class="v">${it.bl} / ${it.offset}</span></li>
    <li><span class="k">Régimen Sen2Cor</span><span class="v">${it.regimen}</span></li>
    <li><span class="k">Cubeta despejada</span><span class="v">${it.clear}</span></li>
    <li><span class="k">Nieve cubeta (SCL-11)</span><span class="v">${it.nieve}</span></li>
    <li><span class="k">NDWI &gt; 0,20 (agua nítida)</span><span class="v">${it.ndwi02}</span></li>
    <li><span class="k">NDWI &gt; 0,0</span><span class="v">${it.ndwi00}</span></li>
    <li><span class="k">SCL-6 (Sen2Cor)</span><span class="v">${it.scl6}</span></li>
    <li><span class="k">NDMI mediana</span><span class="v">${it.ndmi}</span></li>
    <li><span class="k">ID STAC</span><span class="v" style="font-family:monospace;font-size:0.67rem;">${it.id}</span></li>
  `;
  const ab = document.getElementById('h-alert');
  const msgs = [];
  if (it.regimen === 'pre_04.00') msgs.push('Escena pre-04.00 (offset 0). No comparar valores absolutos de NDWI/SCL directamente con 2022–2026 sin declarar la ruptura de ene-2022.');
  if (it.flag_nieve) msgs.push('Alta cobertura de nieve en cubeta o < 50 % píxeles válidos NDWI.');
  ab.style.display = msgs.length ? 'block' : 'none';
  ab.textContent = msgs.join(' ');
}
function hUpdateSplit() {
  if (!hItems.length) return;
  const l = hItems[Number(document.getElementById('h-sel-l').value || 0)];
  const r = hItems[Number(document.getElementById('h-sel-r').value || 0)];
  document.getElementById('h-comp-l').src = l.file;
  document.getElementById('h-comp-r').src = r.file;
  document.getElementById('h-tag-l').textContent = `${l.date} (${l.ndwi02})`;
  document.getElementById('h-tag-r').textContent = `${r.date} (${r.ndwi02})`;
  const ab = document.getElementById('h-alert');
  if (l.regimen !== r.regimen) {
    ab.style.display = 'block'; ab.textContent = 'Atención: comparando regímenes Sen2Cor distintos (pre_04.00 vs post_04.00).';
  } else if (l.flag_nieve || r.flag_nieve) {
    ab.style.display = 'block'; ab.textContent = 'Una de las escenas seleccionadas presenta alta nieve en cubeta.';
  } else ab.style.display = 'none';
}
function hMoveSplit(pct) {
  document.getElementById('h-lbl-split').textContent = pct + '%';
  document.getElementById('h-comp-top').style.clipPath = `inset(0 ${100 - pct}% 0 0)`;
  document.getElementById('h-split-line').style.left = pct + '%';
  document.getElementById('h-split-knob').style.left = pct + '%';
}
function hStep(d) {
  const s = document.getElementById('h-slider');
  const mx = Number(s.max); if (mx <= 0) return;
  let n = Number(s.value) + d; if (n > mx) n = 0; if (n < 0) n = mx;
  s.value = n; hSlide(n);
}
function hTogglePlay() {
  if (hTimer) hStopPlay();
  else { document.getElementById('h-btn-play').textContent = '⏸ Pausa'; hTimer = setInterval(() => hStep(1), 950); }
}
function hStopPlay() { if (hTimer) { clearInterval(hTimer); hTimer = null; } document.getElementById('h-btn-play').textContent = '▶ Play'; }

// ===================== TAB 2: CONTINGENCIA =====================
let cKey = 'rgb', cMode = 'single', cTimer = null;
function cRenderLayerBtns() {
  const w = document.getElementById('c-layers');
  w.innerHTML = '';
  for (const [k, v] of Object.entries(CONT_LAYERS)) {
    const b = document.createElement('button');
    b.className = 'btn left' + (k === cKey ? ' active' : '');
    b.textContent = `${v.label} (${v.items.length})`;
    b.onclick = () => cSetLayer(k);
    w.appendChild(b);
  }
}
function cSetLayer(k, targetDate = null) {
  cStopPlay(); cKey = k; cRenderLayerBtns();
  const items = CONT_LAYERS[k].items;
  const s = document.getElementById('c-slider');
  s.max = Math.max(0, items.length - 1);
  let startIdx = Math.max(0, items.length - 1);
  if (targetDate) {
    const fi = items.findIndex(x => x.date === targetDate);
    if (fi >= 0) startIdx = fi;
  }
  s.value = startIdx;
  cSlide(startIdx);
  const sl = document.getElementById('c-sel-l'), sr = document.getElementById('c-sel-r');
  sl.innerHTML = ''; sr.innerHTML = '';
  items.forEach((it, i) => {
    const lbl = it.date + (it.nota ? ` (${it.nota})` : '');
    sl.add(new Option(lbl, i)); sr.add(new Option(lbl, i));
  });
  sl.value = 0; sr.value = Math.max(0, items.length - 1);
  cUpdateSplit();
}
function cJumpTo(layerKey, dateStr) {
  const lk = CONT_LAYERS[layerKey] ? layerKey : 'rgb';
  cSetMode('single');
  const exists = CONT_LAYERS[lk].items.some(x => x.date === dateStr);
  cSetLayer(exists ? lk : 'rgb', dateStr);
  window.scrollTo({ top: 0, behavior: 'smooth' });
}
function cSetMode(m) {
  cStopPlay(); cMode = m;
  document.getElementById('c-btn-single').classList.toggle('active', m === 'single');
  document.getElementById('c-btn-split').classList.toggle('active', m === 'split');
  document.getElementById('c-single-ctrl').style.display = m === 'single' ? 'block' : 'none';
  document.getElementById('c-split-ctrl').style.display = m === 'split' ? 'block' : 'none';
  document.getElementById('c-main-img').style.display = m === 'single' ? 'block' : 'none';
  document.getElementById('c-comp-box').style.display = m === 'split' ? 'block' : 'none';
  if (m === 'split') cUpdateSplit();
}
function cSlide(idx) {
  const items = CONT_LAYERS[cKey].items; if (!items.length) return;
  const it = items[Number(idx)];
  document.getElementById('c-lbl-date').textContent = it.date;
  document.getElementById('c-main-img').src = it.file;
  document.getElementById('c-meta').innerHTML = `
    <li><span class="k">Fecha / hora UTC</span><span class="v">${it.utc}</span></li>
    <li><span class="k">Plataforma</span><span class="v">${it.plat}</span></li>
    <li><span class="k">Tile / órbita</span><span class="v">${it.orbit}</span></li>
    <li><span class="k">Resolución</span><span class="v">${it.res}</span></li>
    <li><span class="k">Baseline / offset</span><span class="v">${it.bl} / ${it.offset}</span></li>
    <li><span class="k">Cubeta despejada/válida</span><span class="v">${it.clear}</span></li>
    <li><span class="k">NDWI &gt; 0,20</span><span class="v">${it.ndwi02}</span></li>
    <li><span class="k">NDWI &gt; 0,0</span><span class="v">${it.ndwi00}</span></li>
    <li><span class="k">SCL-6</span><span class="v">${it.scl6}</span></li>
    <li><span class="k">SAR VV med. cubeta</span><span class="v">${it.vv_med}</span></li>
    <li><span class="k">SAR baja retrodisp.</span><span class="v">${it.sar_ha}</span></li>
    <li><span class="k">ID STAC</span><span class="v" style="font-family:monospace;font-size:0.67rem;">${it.id}</span></li>
  `;
}
function cUpdateSplit() {
  const items = CONT_LAYERS[cKey].items; if (!items.length) return;
  const l = items[Number(document.getElementById('c-sel-l').value || 0)];
  const r = items[Number(document.getElementById('c-sel-r').value || 0)];
  document.getElementById('c-comp-l').src = l.file;
  document.getElementById('c-comp-r').src = r.file;
  document.getElementById('c-tag-l').textContent = l.date;
  document.getElementById('c-tag-r').textContent = r.date;
}
function cMoveSplit(pct) {
  document.getElementById('c-lbl-split').textContent = pct + '%';
  document.getElementById('c-comp-top').style.clipPath = `inset(0 ${100 - pct}% 0 0)`;
  document.getElementById('c-split-line').style.left = pct + '%';
  document.getElementById('c-split-knob').style.left = pct + '%';
}
function cStep(d) {
  const s = document.getElementById('c-slider');
  const mx = Number(s.max); if (mx <= 0) return;
  let n = Number(s.value) + d; if (n > mx) n = 0; if (n < 0) n = mx;
  s.value = n; cSlide(n);
}
function cTogglePlay() {
  if (cTimer) cStopPlay();
  else { document.getElementById('c-btn-play').textContent = '⏸ Pausa'; cTimer = setInterval(() => cStep(1), 1050); }
}
function cStopPlay() { if (cTimer) { clearInterval(cTimer); cTimer = null; } document.getElementById('c-btn-play').textContent = '▶ Play'; }

// ===================== TAB 3: GALERÍA Y LIGHTBOX =====================
function renderGallery(containerId, list) {
  const el = document.getElementById(containerId);
  el.innerHTML = list.map((m, i) => `
    <div class="gal-card" data-gal="${containerId}" data-idx="${i}">
      <div class="gal-img-wrap"><img src="${m.file}" alt="${m.title}" loading="lazy"></div>
      <div class="gal-body"><h4>${m.title}</h4><p>${m.desc}</p></div>
    </div>
  `).join('');
  el.querySelectorAll('.gal-card').forEach(c => c.addEventListener('click', () => {
    const item = list[Number(c.dataset.idx)];
    document.getElementById('lb-img').src = item.file;
    document.getElementById('lb-title').textContent = item.title;
    document.getElementById('lb-desc').textContent = item.desc;
    document.getElementById('lightbox').classList.add('open');
  }));
}
function closeLB() { document.getElementById('lightbox').classList.remove('open'); }

// ===================== TAB 4: TABLAS =====================
document.getElementById('tbl-hist').innerHTML = HIST_DATA.map(r => `
  <tr>
    <td><strong>${r.date}</strong></td><td>${r.yq}</td><td>${r.estacion}</td><td>${r.plat}</td>
    <td><code>${r.bl}</code></td><td>${r.offset}</td>
    <td class="${r.regimen === 'post_04.00' ? 'tag-post' : 'tag-pre'}">${r.regimen}</td>
    <td>${r.clear}</td>
    <td class="${r.flag_nieve ? 'tag-snow' : ''}">${r.nieve}</td>
    <td><strong>${r.ndwi02}</strong></td><td>${r.ndwi00}</td><td>${r.scl6}</td>
  </tr>
`).join('');

document.getElementById('tbl-nov').innerHTML = CAT_NOV.map(c => {
  const cls = c.estado.startsWith('Aceptada_Parcial') ? 'tag-warn' : (c.estado.startsWith('Aceptada') ? 'tag-post' : 'tag-bad');
  return `<tr>
    <td>${c.sensor}</td><td>${c.plat}</td><td><strong>${c.fecha}</strong></td><td>${c.orbita}</td>
    <td>${c.res}</td><td>${c.tile_cc}</td><td>${c.cub_clear}</td>
    <td class="${cls}">${c.estado}</td>
    <td style="font-family:monospace;font-size:0.7rem;">${c.id}</td>
  </tr>`;
}).join('');

// Teclado
window.addEventListener('keydown', e => {
  if (e.key === 'Escape') { closeLB(); return; }
  if (e.key === 'ArrowLeft') {
    if (activeTab === 'hist' && hMode === 'single') hStep(-1);
    else if (activeTab === 'cont' && cMode === 'single') cStep(-1);
  } else if (e.key === 'ArrowRight') {
    if (activeTab === 'hist' && hMode === 'single') hStep(1);
    else if (activeTab === 'cont' && cMode === 'single') cStep(1);
  }
});

// Init
bindSplitDrag('h-comp-box', hMoveSplit, 'h-split-range');
bindSplitDrag('c-comp-box', cMoveSplit, 'c-split-range');
hSetSubset('q4');
cSetLayer('rgb');
renderGallery('gal-hist', HIST_MOS);
renderGallery('gal-cont', CONT_MOS);
renderHistPlotly('plot-hist-tab1', hJumpToDate);
renderContPlotly('plot-cont-tab2', cJumpTo);
renderHistPlotly('plot-hist-tab3', null);
renderContPlotly('plot-cont-tab3', null);
</script>
</body>
</html>
"""


if __name__ == "__main__":
    main()
