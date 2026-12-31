/* Visor del tranque Pérez Caldera. Sin servidor: los datos vienen de datos/datos.js (build_site.py). */
"use strict";

const FUENTE = "Archivo, system-ui, 'Segoe UI', sans-serif";
const VER = document.currentScript.src.split("?")[1] || "v=0";
const { serie: S, radar: R, hitos: HITOS } = DATOS;
const $ = (id) => document.getElementById(id);
const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const angosto = matchMedia("(max-width: 560px)");
function el(tag, attrs = {}, ...hijos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined) e.setAttribute(k, v);
  }
  e.append(...hijos.filter((h) => h !== null && h !== undefined));
  return e;
}
const formato = {};
const num = (v, d = 1) => (formato[d] ||= new Intl.NumberFormat("es-CL", { minimumFractionDigits: d, maximumFractionDigits: d })).format(v);
const MES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
const diaMes = (f) => `${+f.slice(8)} ${MES[+f.slice(5, 7) - 1]}`;
const fecha = (f) => `${diaMes(f)} ${f.slice(0, 4)}`;
const ts = (f) => +new Date(f + "T12:00");
const dias = (a, b) => Math.round((ts(b) - ts(a)) / 864e5);
const mediana = (l) => { const o = [...l].sort((a, b) => a - b), m = o.length >> 1; return o.length % 2 ? o[m] : (o[m - 1] + o[m]) / 2; };
function segmento(id, attr, fn) {
  $(id).addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (b) { marcar(id, attr, b.dataset[attr]); fn(b.dataset[attr]); }
  });
}
const marcar = (id, attr, v) => { for (const x of $(id).querySelectorAll("button")) x.setAttribute("aria-pressed", x.dataset[attr] === v); };
function tabla(cols, filas) {
  return el("table", {},
    el("thead", {}, el("tr", {}, ...cols.map(([t, c]) => el("th", { scope: "col", class: c }, t)))),
    el("tbody", {}, ...filas.map((f) => el("tr", {}, ...f.map((x, i) => el("td", { class: cols[i][1] }, x))))));
}

// ------------------------------------------------------------------ resumen
const porFecha = Object.fromEntries(S.map((r) => [r.f, r]));
const ULT = S.at(-1), INI = S.find((r) => r.cont);
const DIC = [...new Map(S.filter((r) => r.q === 4).map((r) => [r.f.slice(0, 4), r])).values()];
const HABITUAL = mediana(DIC.filter((r) => r.f >= "2022" && r.f < "2026").map((r) => r.ha));
const previos = S.filter((r) => !r.cont && !r.nevada);
const MAXPREV = previos.reduce((a, b) => (b.ha > a.ha ? b : a));
const graficos = {};
const grafico = (id) => (graficos[id] ||= echarts.init($(id)));

function resumen() {
  const max = Math.max(...S.map((r) => r.ha));
  $("corte").textContent = `Última imagen: ${fecha(ULT.f)}, ${ULT.sat}.`;
  $("credito").textContent = `Contiene datos Copernicus Sentinel-2, ${fecha(ULT.f)}`;
  $("ahora-tit").textContent = `Superficie al ${fecha(ULT.f)}`;
  $("ahora-intro").textContent = ULT.ha === max ? `Es la mayor superficie de agua de las ${S.length} imágenes revisadas desde 2017.` : `Se revisaron ${S.length} imágenes desde 2017.`;
  const celdas = [
    ["Superficie de agua", num(ULT.ha), "ha", `El ${diaMes(INI.f)} medía ${num(INI.ha)} ha. Es ${num(ULT.ha / INI.ha)} veces esa superficie, ${dias(INI.f, ULT.f)} días después.`, S.filter((r) => r.cont)],
    ["Diciembre habitual", num(HABITUAL), "ha", "Valor central de los cuatro diciembres de 2022 a 2025.", DIC.filter((r) => r.f >= "2022" && r.f < "2026")],
    ["Máximo anterior", num(MAXPREV.ha), "ha", `El ${fecha(MAXPREV.f)}, antes de noviembre de 2026 y sin contar las imágenes con mucha nieve.`, previos.filter((r) => r.nueva && r.f <= MAXPREV.f)],
    ["Pasadas de radar", String(R.length), "", `Entre el ${diaMes(R[0].f)} y el ${fecha(R.at(-1).f)}. El radar atraviesa las nubes.`, null],
  ];
  $("lecturas").replaceChildren(...celdas.map(([rot, v, u, t], i) => el("div", { class: "lectura" }, el("div", { class: "rot" }, rot), el("div", { class: "val" }, v + " ", el("small", {}, u)), el("div", { class: "chispa", id: "chispa" + i, "aria-hidden": "true" }), el("p", {}, t))));
  celdas.forEach(([, , , , l], i) => l && grafico("chispa" + i).setOption({
    animation: false, grid: { left: 2, right: 8, top: 6, bottom: 6 }, xAxis: { type: "time", show: false }, yAxis: { show: false, min: 0, max: 34 },
    series: [{ type: "line", silent: true, symbol: "circle", symbolSize: 4, lineStyle: { width: 2, color: css("--chispa") }, itemStyle: { color: css("--chispa") }, data: l.map((r) => [ts(r.f), r.ha]),
      markPoint: { silent: true, symbol: "circle", symbolSize: 8, itemStyle: { color: css("--chispa") }, label: { show: false }, data: [{ coord: [ts(l.at(-1).f), l.at(-1).ha] }] } }],
  }));
  const z = DIC.filter((r) => r.ha === 0);
  $("pozas").textContent = z.map((r) => `${num(r.scl)} ha`).join(" y ");
  const d28 = DATOS.partes["2026-12-28"];
  $("dos-cifras").replaceChildren(`Para el 28 dic 2026 este visor indica ${num(porFecha["2026-12-28"].ha, 2)} ha: ${num(d28[0], 2)} de la laguna y ${num(d28[1], 2)} de una poza oscura más al norte. El `, el("a", { href: "https://ealvaradopincheira-collab.github.io/visor-mapocho/#tranque" }, "visor del río Mapocho"), " mide solo la laguna, con otro criterio para separar agua y suelo, y da 29,7 ha, con un rango de 27,0 a 30,4. Los dos valores de la laguna son compatibles.");
}

// ------------------------------------------------------------------ gráfico de superficie
let periodo = "h";
const texto = () => ({ color: css("--tinta2"), fontFamily: FUENTE, fontSize: 12 });
const fuerte = () => ({ color: css("--tinta"), fontFamily: FUENTE, fontWeight: 650 });
function globo(o) {
  const d = o.data;
  if (!d || !d.r) return "";
  const r = d.r;
  if (r.o) return `${fecha(r.f)}, radar<br><b>${num(r.ha)} ha</b> con señal baja`;
  return `${fecha(r.f)}, ${r.sat}<br><b>${num(r.ha)} ha</b> de agua<br>Criterio amplio: ${num(r.amp)} ha<br>Copernicus: ${num(r.scl)} ha` + (r.nieve >= 1 ? `<br>Nieve: ${num(r.nieve, 0)} % del sector` : "") + (r.desp < 98 ? `<br>Despejado: ${num(r.desp, 0)} %` : "");
}
function pintar() {
  const g = grafico("g-sup"), h = periodo === "h", m = angosto.matches, base = h ? S : S.filter((r) => r.cont);
  const A = css("--s1"), series = [], punto = (r, k = "ha") => ({ value: [ts(r.f), r[k]], r });
  const linea = (name, data, color, x = {}) => series.push({ name, type: "line", data, symbol: "circle", symbolSize: h ? 9 : 11, z: 3, connectNulls: false, lineStyle: { width: 2, color }, itemStyle: { color, borderColor: css("--sup"), borderWidth: 1 }, ...x });
  let guias, zona = [];
  const extra = [];
  if ($("ver-amp").checked) extra.push({ name: "Criterio amplio", type: "scatter", symbol: "emptyCircle", symbolSize: 6, data: base.map((r) => punto(r, "amp")), itemStyle: { color: css("--tinta2") } });
  if ($("ver-scl").checked) extra.push({ name: "Clasificación de Copernicus", type: "scatter", symbol: "rect", symbolSize: 7, data: base.map((r) => punto(r, "scl")), itemStyle: { color: css("--uso") } });
  if (h) {
    const limpias = S.filter((r) => !r.nevada), nuevas = limpias.filter((r) => r.nueva).map((r) => punto(r));
    nuevas[nuevas.length - 1].label = { show: true, position: "left", distance: 12, ...fuerte(), fontSize: 14, formatter: `${num(ULT.ha)} ha` };
    linea("Hasta septiembre de 2021", limpias.filter((r) => !r.nueva).map((r) => punto(r)), css("--eje"), { itemStyle: { color: css("--tinta2") } });
    linea("Desde diciembre de 2021", nuevas, A, { areaStyle: { color: css("--banda") } });
    series.push({ name: "Con mucha nieve", type: "scatter", symbolSize: 9, z: 4, data: S.filter((r) => r.nevada).map((r) => punto(r)), itemStyle: { color: css("--sup"), borderColor: A, borderWidth: 2 } });
    const corte = (ts(S.filter((r) => !r.nueva).at(-1).f) + ts(S.find((r) => r.nueva).f)) / 2;
    guias = [
      [{ coord: [ts("2022-01-01"), HABITUAL], label: { ...texto(), position: "end", formatter: m ? "" : `Diciembre\nhabitual\n${num(HABITUAL)}` } }, { coord: [ts("2027-02-01"), HABITUAL] }],
      { xAxis: corte, lineStyle: { type: "dotted" }, label: { ...texto(), position: "end", formatter: "Cambia el procesamiento" } },
    ];
  } else {
    const d = base.map((r, i) => ({ ...punto(r), label: { show: i < base.length - 2 || i === base.length - 1, position: "bottom", distance: 8, ...fuerte(), formatter: num(r.ha) } }));
    // La línea se corta en el período nublado: ahí no hay medición.
    linea("Color (Sentinel-2)", d.flatMap((p, i) => (i && dias(base[i - 1].f, base[i].f) > 20 ? [{ value: [(p.value[0] + d[i - 1].value[0]) / 2, null] }, p] : [p])), A);
    if ($("ver-radar").checked) for (const [o, n, s] of [["desc", "Radar, mañana", "triangle"], ["asc", "Radar, tarde", "diamond"]]) series.push({ name: n, type: "scatter", symbol: s, symbolSize: 11, data: R.filter((r) => r.o === o).map((r) => punto(r)), itemStyle: { color: css("--s2") } });
    guias = HITOS.map((x, i) => ({ xAxis: ts(x.f), label: { ...fuerte(), position: "end", formatter: "ABCDEFGH"[i] } }));
    const nub = DATOS.catalogo.filter((r) => r.s.startsWith("Sentinel-2") && r.e === "Rechazada");
    zona = [[{ xAxis: ts(nub[0].f) - 432e5, name: "Nubes" }, { xAxis: ts(nub.at(-1).f) + 432e5 }]];
  }
  series.push(...extra);
  const nombres = series.map((s) => s.name), filas = Math.ceil(nombres.reduce((s, x) => s + x.length * 6.6 + 30, 0) / ($("g-sup").clientWidth - 40));
  series.push({ type: "line", silent: true, data: [], markLine: { symbol: "none", silent: true, animation: false, lineStyle: { color: css("--tinta2"), type: "dashed", width: 1 }, data: guias }, markArea: { silent: true, itemStyle: { color: css("--sup2"), opacity: 0.75 }, label: { ...texto(), position: "insideBottomLeft" }, data: zona } });
  series.push({ id: "sel", type: "scatter", silent: true, z: 5, symbolSize: 21, itemStyle: { color: "transparent", borderColor: css("--tinta"), borderWidth: 2 }, data: seleccion() });
  const marcas = h ? Array.from({ length: 11 }, (_, i) => 2017 + i).filter((a) => !m || a % 2).map((a) => +new Date(a, 0, 1))
    : ["2026-11-13", "2026-11-20", "2026-11-27", "2026-12-04", "2026-12-11", "2026-12-18", "2026-12-25", "2027-01-01"].filter((_, i) => !m || i % 2 === 0).map(ts);
  g.dispatchAction({ type: "hideTip" });
  g.setOption({
    animation: false, textStyle: texto(),
    title: { text: "Superficie de agua (hectáreas)", left: 12, top: 12, textStyle: { ...fuerte(), fontSize: 13 } },
    legend: { selectedMode: false, left: 8, right: 8, top: 34, itemWidth: 14, itemHeight: 10, data: nombres, textStyle: texto() },
    grid: { left: 44, right: h && !m ? 84 : 20, top: 66 + 22 * filas, bottom: 36 },
    xAxis: { type: "time", min: ts(h ? "2016-12-15" : "2026-11-10"), max: ts(h ? "2027-02-01" : "2027-01-03"), axisLine: { lineStyle: { color: css("--eje") } }, axisTick: { show: false }, splitLine: { show: false },
      axisLabel: { ...texto(), customValues: marcas, formatter: (v) => { const d = new Date(v); return h ? String(d.getFullYear()) : `${d.getDate()} ${MES[d.getMonth()]}`; } } },
    yAxis: { type: "value", min: 0, max: (v) => Math.max(40, Math.ceil(v.max / 10) * 10), interval: 10, axisLabel: texto(), axisLine: { show: false }, axisTick: { show: false }, splitLine: { lineStyle: { color: css("--grilla") } } },
    tooltip: { trigger: "item", confine: true, backgroundColor: css("--sup"), borderColor: css("--eje"), textStyle: { color: css("--tinta"), fontSize: 13, fontFamily: FUENTE }, formatter: globo },
    series,
  }, true);
  $("c-radar").hidden = h; $("hitos").hidden = h;
  $("g-nota").textContent = h
    ? "Los dos tramos no se unen porque cambió el procesamiento de las imágenes y no son del todo comparables. Las fechas con mucha nieve quedan fuera de la línea."
    : "La línea se corta en el período con nubes, porque ahí no hay medición de color.";
}
function seleccion() {
  const r = E.t === "radar" ? (periodo === "c" && $("ver-radar").checked ? R.find((x) => x.f === E.f) : null) : porFecha[E.f];
  return r && (periodo === "h" || r.f >= INI.f) ? [[ts(r.f), r.ha]] : [];
}

// ------------------------------------------------------------------ una fecha
const E = { t: "color", f: ULT.f };
let reloj = null;
const CONTINGENCIA = S.filter((r) => r.cont);
const listaDe = (t) => (t === "color" ? S : t === "radar" ? R : CONTINGENCIA);
const NOMBRE = { color: "color", infrarrojo: "infrarrojo", indice: "índice de agua", radar: "radar" };
const ruta = (t, f) => `img/${t}_${f}.webp?${VER}`;
const boton = (txt, attrs, activo, fn) => el("button", { type: "button", ...attrs, "aria-pressed": activo, onclick: fn }, txt);
function elegir(t, f) {
  const l = listaDe(t), cambia = t !== E.t;
  // Si el tipo nuevo no tiene esa fecha, se usa la más cercana.
  const r = l.find((x) => x.f === f) || l.reduce((a, b) => (Math.abs(ts(b.f) - ts(f)) < Math.abs(ts(a.f) - ts(f)) ? b : a));
  const foco = document.activeElement?.closest("#anios, #fechas")?.id;
  E.t = t; E.f = r.f;
  if (cambia) marcar("tipo", "t", t);
  const anio = r.f.slice(0, 4), anios = [...new Set(l.map((x) => x.f.slice(0, 4)))];
  $("anios").replaceChildren(el("span", {}, "Año"), el("div", {}, ...anios.map((a) => boton(a, {}, a === anio, () => { parar(); const d = l.filter((x) => x.f.startsWith(a)); elegir(t, d.at(-1).f); }))));
  $("fechas").replaceChildren(el("span", {}, "Fecha"), el("div", {}, ...l.filter((x) => x.f.startsWith(anio)).map((x) => boton(diaMes(x.f), {}, x.f === r.f, () => { parar(); elegir(t, x.f); }))));
  if (foco) $(foco).querySelector('[aria-pressed="true"]').focus({ preventScroll: true });
  const img = $("sat-img"), clave = `${t}_${r.f}`;
  img.src = ruta(t, r.f); img.alt = `Tranque Pérez Caldera el ${fecha(r.f)}, imagen de ${NOMBRE[t]}`; img.classList.toggle("pixel", t === "indice");
  $("sat-borde").innerHTML = `<path class="borde" d="${DATOS.contornos[clave]}"/><path class="linea" d="${DATOS.contornos[clave]}"/>`;
  $("sat-borde").classList.toggle("oculto", !$("sat-ver").checked);
  const pie = [el("strong", {}, `${fecha(r.f)}: ${num(r.ha)} ha`), t === "radar" ? ` con señal baja. ${r.sat}, ${r.h} UTC.` : ` de agua. ${r.sat}, ${r.h} UTC.`];
  if (t !== "radar" && r.nevada) pie.push(` La nieve cubre ${num(r.nieve, 0)} % del sector y altera la medición.`);
  if (t !== "radar" && r.ha < 0.05 && r.scl >= 0.5) pie.push(` El criterio usado no reconoce agua en esta fecha; Copernicus cuenta ${num(r.scl)} ha.`);
  if (t === "indice") pie.push(" Azul es agua, rojo es suelo seco y gris no se mide.");
  if (DATOS.laminas[clave]) pie.push(" ", el("a", { href: DATOS.laminas[clave] }, "Ver lámina con coordenadas"));
  $("sat-pie").replaceChildren(...pie);
  const i = l.indexOf(r);
  $("sat-ant").disabled = i === 0; $("sat-sig").disabled = i === l.length - 1;
  if (graficos["g-sup"]) grafico("g-sup").setOption({ series: [{ id: "sel", data: seleccion() }] });
}
function mover(n) {
  const l = listaDe(E.t), i = l.findIndex((x) => x.f === E.f) + n;
  if (l[i]) elegir(E.t, l[i].f);
  return !!l[i + n];
}
function parar() { clearInterval(reloj); reloj = null; $("sat-rep").textContent = "Reproducir"; $("sat-rep").setAttribute("aria-pressed", "false"); }
async function reproducir() {
  if (reloj) return parar();
  const l = listaDe(E.t);
  for (const x of l) new Image().src = ruta(E.t, x.f);
  if (E.f === l.at(-1).f) elegir(E.t, l[0].f);
  $("sat-rep").textContent = "Detener"; $("sat-rep").setAttribute("aria-pressed", "true");
  reloj = setInterval(() => { if (!mover(1)) parar(); }, 1100);
}
const irA = (t, f) => { parar(); elegir(t, f); $("imagenes").scrollIntoView(); };

// ------------------------------------------------------------------ antes y después
function comparar() {
  const a = porFecha[$("cmp-sa").value], b = porFecha[$("cmp-sb").value];
  for (const [k, r] of [["a", a], ["b", b]]) {
    $("cmp-" + k).src = ruta("color", r.f); $("cmp-" + k).alt = `Tranque Pérez Caldera el ${fecha(r.f)}`;
    $("cmp-r" + k).textContent = fecha(r.f);
  }
  const d = b.ha - a.ha;
  $("cmp-pie").textContent = `De ${num(a.ha, 2)} a ${num(b.ha, 2)} ha: ${Math.abs(d) < 0.005 ? "sin diferencia" : `${num(Math.abs(d), 2)} ha ${d > 0 ? "más" : "menos"}`}.` + (a.nueva !== b.nueva ? " Son de distinto procesamiento: compáralas con cautela." : "");
}

// ------------------------------------------------------------------ mosaicos
const tarjeta = (t, r, tope) => el("button", { type: "button", class: "dic" + (t === "radar" ? " radar" : ""), onclick: () => irA(t, r.f), "aria-label": `${fecha(r.f)}: ${num(r.ha)} hectáreas. Ver la imagen` },
  el("span", { class: "caja" }, el("img", { src: ruta(t, r.f), alt: "", loading: "lazy", width: 896, height: 1120 })), el("span", { class: "medida", style: `--p:${Math.min(100, (100 * r.ha) / tope)}%` }), el("b", {}, num(r.ha) + " ", el("small", {}, "ha")), el("span", { class: "cuando" }, fecha(r.f)));
function pintarRadar(o) {
  const l = R.filter((r) => r.o === o), v = l.map((r) => r.ha);
  $("pasadas-radar").replaceChildren(...l.map((r) => tarjeta("radar", r, Math.max(...R.map((x) => x.ha)))));
  $("radar-nota").textContent = `En estas pasadas la superficie con señal baja varió entre ${num(Math.min(...v))} y ${num(Math.max(...v))} ha: ${num(v[0])} en la primera y ${num(v.at(-1))} en la última. El radar da más que la imagen de color porque también marca parte del sector gris al sur del muro y manchas en las laderas. Además cambia bastante entre pasadas. Sirve para ver que la laguna seguía ahí bajo las nubes, no para medirla con precisión.`;
}

// ------------------------------------------------------------------ inicio
function iniciar() {
  resumen();
  $("hitos").replaceChildren(...HITOS.map((h, i) => el("li", {}, el("strong", {}, "ABCDEFGH"[i]), el("span", {}, `${diaMes(h.f)}. ${h.t} `, el("a", { href: h.s[1] }, h.s[0])))));
  $("t-serie").replaceChildren(tabla([["Fecha"], ["Estación"], ["Satélite"], ["Agua (ha)", "n"], ["Criterio amplio (ha)", "n"], ["Copernicus (ha)", "n"], ["Despejado (%)", "n"], ["Nieve (%)", "n"], ["Versión", "n"], ["Identificador", "id"]],
    [...S].reverse().map((r) => [fecha(r.f), r.est, r.sat, num(r.ha, 2), num(r.amp, 2), num(r.scl, 2), num(r.desp), num(r.nieve), r.v, r.id])));
  $("t-cat").replaceChildren(tabla([["Fecha"], ["Hora UTC"], ["Satélite"], ["Resultado"], ["Despejado (%)", "n"], ["Identificador", "id"]],
    DATOS.catalogo.map((r) => [fecha(r.f), r.h, r.s, r.e === "Rechazada" ? "Descartada por nubes" : "Usada", num(r.d), r.id])));
  for (const id of ["cmp-sa", "cmp-sb"]) {
    const anios = [...new Set(S.map((r) => r.f.slice(0, 4)))].reverse();
    $(id).replaceChildren(...anios.map((a) => el("optgroup", { label: a }, ...S.filter((r) => r.f.startsWith(a)).map((r) => el("option", { value: r.f }, `${fecha(r.f)}, ${num(r.ha)} ha`)))));
    $(id).addEventListener("change", comparar);
  }
  $("cmp-sa").value = INI.f; $("cmp-sb").value = ULT.f; comparar();
  $("cmp-x").addEventListener("input", (e) => $("cmp").style.setProperty("--x", e.target.value + "%"));
  $("dics").replaceChildren(...DIC.map((r) => tarjeta("color", r, DIC.at(-1).ha)));
  segmento("orbita", "o", pintarRadar); pintarRadar("desc");

  elegir("color", ULT.f);
  segmento("tipo", "t", (t) => { parar(); elegir(t, E.f); });
  $("sat-ant").addEventListener("click", () => { parar(); mover(-1); });
  $("sat-sig").addEventListener("click", () => { parar(); mover(1); });
  $("sat-rep").addEventListener("click", reproducir);
  $("sat-ver").addEventListener("change", (e) => $("sat-borde").classList.toggle("oculto", !e.target.checked));
  // Flechas del teclado, solo con la sección a la vista y sin otro control que las use.
  let aLaVista = false;
  new IntersectionObserver((e) => { aLaVista = e.at(-1).isIntersecting; }).observe($("sat-img"));
  addEventListener("keydown", (e) => {
    if (!aLaVista || e.altKey || e.ctrlKey || e.metaKey || e.target.matches("input, select") || !["ArrowLeft", "ArrowRight"].includes(e.key)) return;
    e.preventDefault(); parar(); mover(e.key === "ArrowRight" ? 1 : -1);
  });

  segmento("periodo", "p", (p) => { periodo = p; pintar(); });
  for (const id of ["ver-radar", "ver-scl", "ver-amp"]) $(id).addEventListener("change", pintar);
  pintar();
  grafico("g-sup").on("click", (o) => { if (o.data && o.data.r) irA(o.data.r.o ? "radar" : "color", o.data.r.f); });

  $("tema").addEventListener("click", () => {
    const osc = document.documentElement.dataset.tema !== "oscuro";
    document.documentElement.dataset.tema = osc ? "oscuro" : "claro";
    $("tema").textContent = osc ? "Modo claro" : "Modo oscuro";
    pintar();
  });
  let ancho = innerWidth;
  addEventListener("resize", () => { if (innerWidth === ancho) return; ancho = innerWidth; for (const g of Object.values(graficos)) g.resize(); pintar(); });

  const enlaces = [...document.querySelectorAll(".barra nav a")], secciones = enlaces.map((a) => document.querySelector(a.hash));
  const ubicar = () => {
    const fin = innerHeight + scrollY >= document.documentElement.scrollHeight - 4;
    const i = fin ? secciones.length - 1 : secciones.findLastIndex((s) => s.getBoundingClientRect().top < innerHeight * 0.4);
    enlaces.forEach((a, k) => {
      const era = a.hasAttribute("aria-current");
      if (k !== i) return a.removeAttribute("aria-current");
      a.setAttribute("aria-current", "true");
      if (!era) { const n = a.parentElement; n.scrollLeft = a.offsetLeft - n.offsetLeft - 24; }
    });
  };
  addEventListener("scroll", ubicar, { passive: true }); ubicar();
}
document.fonts.load("16px Archivo").finally(iniciar);
