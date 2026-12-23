/* ==========================================================================
   Observatorio del gasto subnacional en regiones del Perú – Grupo Estrategia
   Aplicación estática (sin CDN ni backend). Datos relativos en ./data/
   ========================================================================== */

(function () {
  "use strict";

  // --------------------------------------------------------------------------
  // Paleta GE y catálogos de etiquetas (editar aquí textos/colores de gráficos)
  // --------------------------------------------------------------------------
  const COLORS = {
    red: "#F23F39",
    redDark: "#B92622",
    ink: "#282828",
    muted: "#5A626E",
    grayBar: "#9AA1AB",
    grayLight: "#D6DBE1",
    grayLine: "#C8CDD5",
    grayPrev: "#7C8490",
    noDataBg: "#E6E8EC",
    noDataHatch: "#AEB5BF",
    // Paleta secuencial neutra-roja para mapas coropléticos (5 tramos)
    mapScale: ["#F2F3F5", "#E8C5C3", "#E98E8A", "#EC5B55", "#C42621"],
    // Paleta sobria para desglose de conceptos de canon/regalías/FOCAM
    conceptPalette: {
      "Canon gasífero": "#F23F39",
      "Canon gasífero – Regalías": "#F23F39",
      "Canon gasífero – Renta": "#C82B26",
      "Canon minero": "#3F4752",
      "Regalías": "#737D8A",
      "Regalía minera": "#737D8A",
      "Regalía contractual": "#555E6B",
      "FOCAM": "#E07A5F",
      "FOCAM – Fondo de Desarrollo de Camisea": "#E07A5F",
      "Canon petrolero": "#9AA1AB",
      "Canon hidroenergético": "#B4BBC4",
      "Canon pesquero": "#CED3DA",
      "Canon pesquero – Impuesto a la renta": "#B8C0CA",
      "Canon pesquero – Derechos de pesca": "#D0D6DE",
      "Canon regional": "#8A94A0",
      "Canon forestal": "#DFE3E8",
    },
  };

  const RUBRO18_OFICIAL =
    "Rubro 18: Canon y sobrecanon, regalías, renta de aduanas y participaciones";

  const DEP_LABELS = {
    "01": "Amazonas",
    "02": "Áncash",
    "03": "Apurímac",
    "04": "Arequipa",
    "05": "Ayacucho",
    "06": "Cajamarca",
    "07": "Callao",
    "08": "Cusco",
    "09": "Huancavelica",
    "10": "Huánuco",
    "11": "Ica",
    "12": "Junín",
    "13": "La Libertad",
    "14": "Lambayeque",
    "15": "Lima",
    "16": "Loreto",
    "17": "Madre de Dios",
    "18": "Moquegua",
    "19": "Pasco",
    "20": "Piura",
    "21": "Puno",
    "22": "San Martín",
    "23": "Tacna",
    "24": "Tumbes",
    "25": "Ucayali",
  };

  // Tablas de correspondencia solo para rótulos con tildes/ñ en el sitio (los códigos MEF/INEI no cambian)
  const FUNCION_LABELS = {
    "01": "Legislativa",
    "02": "Relaciones Exteriores",
    "03": "Planeamiento, Gestión y Reserva de Contingencia",
    "04": "Defensa y Seguridad Nacional",
    "05": "Orden Público y Seguridad",
    "06": "Justicia",
    "07": "Trabajo",
    "08": "Comercio",
    "09": "Turismo",
    "10": "Agropecuaria",
    "11": "Pesca",
    "12": "Energía",
    "13": "Minería",
    "14": "Industria",
    "15": "Transporte",
    "16": "Comunicaciones",
    "17": "Ambiente",
    "18": "Saneamiento",
    "19": "Vivienda y Desarrollo Urbano",
    "20": "Salud",
    "21": "Cultura y Deporte",
    "22": "Educación",
    "23": "Protección Social",
    "24": "Previsión Social",
    "25": "Deuda Pública",
  };

  const GENERICA_LABELS = {
    "2.0": "Reserva de Contingencia",
    "2.1": "Personal y Obligaciones Sociales",
    "2.2": "Pensiones y Otras Prestaciones Sociales",
    "2.3": "Bienes y Servicios",
    "2.4": "Donaciones y Transferencias",
    "2.5": "Otros Gastos",
    "2.6": "Adquisición de Activos No Financieros",
    "2.7": "Adquisición de Activos Financieros",
    "2.8": "Servicio de la Deuda Pública",
  };

  const FUENTE_LABELS = {
    "1": "Recursos Ordinarios",
    "2": "Recursos Directamente Recaudados",
    "3": "Recursos por Operaciones Oficiales de Crédito",
    "4": "Donaciones y Transferencias",
    "5": "Recursos Determinados",
  };

  const RUBRO_LABELS = {
    "00": "Recursos Ordinarios",
    "07": "Fondo de Compensación Municipal",
    "08": "Impuestos Municipales",
    "09": "Recursos Directamente Recaudados",
    "13": "Donaciones y Transferencias",
    "15": "Fondo de Compensación Regional – FONCOR",
    "18": "Canon y sobrecanon, regalías, renta de aduanas y participaciones",
    "19": "Recursos por Operaciones Oficiales de Crédito",
  };

  const PROVINCIA_LABELS = {
    "LA CONVENCION": "La Convención",
  };

  const DISTRITO_LABELS_BY_UBIGEO = {
    "080104": "San Jerónimo",
    "080105": "San Sebastián",
    "080206": "Rondocán",
    "080207": "Sangarará",
    "080405": "Písac",
    "080508": "Túpac Amaru",
    "080604": "Maranganí",
    "080701": "Santo Tomás",
    "080707": "Quiñota",
    "080918": "Unión Asháninka",
    "081106": "Kosñipata",
    "110102": "La Tinguiña",
    "110105": "Pachacútec",
    "110109": "San José de los Molinos",
    "110202": "Alto Larán",
    "110203": "Chavín",
    "110208": "San Juan de Yánac",
    "110403": "Río Grande",
    "110502": "Huáncano",
    "110506": "San Andrés",
    "110508": "Túpac Amaru Inca",
  };

  const MESES_CORTOS = [
    "Ene", "Feb", "Mar", "Abr", "May", "Jun",
    "Jul", "Ago", "Sep", "Oct", "Nov", "Dic",
  ];

  const MESES_LARGOS = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
  ];

  const REGION_SLUG = { "08": "cusco", "11": "ica" };

  // --------------------------------------------------------------------------
  // Formateo numérico propio: coma decimal y punto de miles (NO usar es-PE)
  // --------------------------------------------------------------------------
  function isNum(v) {
    return v !== null && v !== undefined && v !== "" && Number.isFinite(Number(v));
  }

  function fmtNum(val, decimals) {
    if (!isNum(val)) return "Sin dato";
    const d = decimals === undefined ? 1 : decimals;
    const num = Number(val);
    const neg = num < 0 ? "-" : "";
    const fixed = Math.abs(num).toFixed(d);
    const parts = fixed.split(".");
    const intPart = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    return d > 0 ? `${neg}${intPart},${parts[1]}` : `${neg}${intPart}`;
  }

  function fmtSolesM(val, decimals) {
    if (!isNum(val)) return "Sin dato";
    return `S/ ${fmtNum(Number(val) / 1e6, decimals === undefined ? 1 : decimals)} M`;
  }

  function fmtSolesMPlain(val, decimals) {
    if (!isNum(val)) return "Sin dato";
    return fmtNum(Number(val) / 1e6, decimals === undefined ? 1 : decimals);
  }

  function fmtSolesExact(val) {
    if (!isNum(val)) return "Sin dato";
    return `S/ ${fmtNum(val, 2)}`;
  }

  function fmtPct(val, decimals) {
    if (!isNum(val)) return "Sin dato";
    return `${fmtNum(val, decimals === undefined ? 1 : decimals)} %`;
  }

  // Diferencia en puntos porcentuales con signo (+3,1 / −0,9), redondeada una sola vez
  function fmtPp(v) {
    const r = Math.round(Number(v) * 10) / 10;
    const sign = r > 0 ? "+" : r < 0 ? "−" : "";
    return `${sign}${fmtNum(Math.abs(r), 1)}`;
  }

  function fmtPerCapita(val) {
    if (!isNum(val)) return "Sin dato";
    return `S/ ${fmtNum(val, 0)}`;
  }

  function fmtCutoffDate(isoDate) {
    if (!isoDate || typeof isoDate !== "string") return "Sin fecha";
    const m = isoDate.match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return isoDate;
    const day = parseInt(m[3], 10);
    const monthIdx = parseInt(m[2], 10) - 1;
    const year = m[1];
    return `${day} de ${MESES_LARGOS[monthIdx] || m[2]} de ${year}`;
  }

  function fmtCutoffDmy(isoDate) {
    if (!isoDate || typeof isoDate !== "string") return "sin fecha";
    const m = isoDate.match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return isoDate;
    return `${m[3]}-${m[2]}-${m[1]}`;
  }

  function depLabel(depCode, fallback) {
    const k = String(depCode || "").padStart(2, "0");
    return DEP_LABELS[k] || fallback || k;
  }

  function stripAccents(str) {
    return String(str || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();
  }

  function funcionLabel(cod, fallback) {
    const k = String(cod || "").padStart(2, "0");
    return FUNCION_LABELS[k] || titleCaseEs(fallback || k);
  }

  function genericaLabel(cod, fallback) {
    const s = String(cod || "");
    const k = s.startsWith("2.") ? s : `2.${s}`;
    return GENERICA_LABELS[k] || titleCaseEs(fallback || k);
  }

  function fuenteLabel(cod, fallback) {
    const k = String(cod || "").trim();
    return FUENTE_LABELS[k] || titleCaseEs(fallback || k);
  }

  function rubroLabel(cod, fallback) {
    const k = String(cod || "").padStart(2, "0");
    return RUBRO_LABELS[k] || titleCaseEs(fallback || k);
  }

  function provLabel(raw) {
    if (!raw) return "";
    const upper = String(raw).trim().toUpperCase();
    return PROVINCIA_LABELS[upper] || titleCaseEs(raw);
  }

  function distLabel(ubigeo, fallback) {
    const u = String(ubigeo || "").padStart(6, "0");
    if (DISTRITO_LABELS_BY_UBIGEO[u]) return DISTRITO_LABELS_BY_UBIGEO[u];
    return titleCaseEs(fallback || "");
  }

  function gobDisplayName(cat) {
    if (!cat) return "";
    if (cat.tipo_gobierno === "GR") {
      return `GR ${depLabel(cat.dep_code, cat.departamento)}`;
    }
    const dName = distLabel(cat.ubigeo_inei, cat.distrito);
    if (cat.tipo_gobierno === "MP") return `M.P. ${dName}`;
    if (cat.tipo_gobierno === "MD") return `M.D. ${dName}`;
    return cat.nombre_normalizado || dName;
  }

  function escapeHtml(str) {
    return String(str === null || str === undefined ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function titleCaseEs(str) {
    if (!str) return "";
    const lower = str.toLowerCase();
    const minor = new Set(["de", "del", "la", "las", "los", "el", "y", "e", "en", "a"]);
    return lower
      .split(/\s+/)
      .map((w, idx) =>
        idx > 0 && minor.has(w) ? w : w.charAt(0).toUpperCase() + w.slice(1)
      )
      .join(" ");
  }

  // --------------------------------------------------------------------------
  // Descarga de CSV (UTF-8 con BOM para compatibilidad directa con Excel)
  // --------------------------------------------------------------------------
  function downloadCsv(filename, headers, rows) {
    const esc = (v) => {
      if (v === null || v === undefined) return "";
      const s = String(v);
      return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    };
    const lines = [headers.map(esc).join(",")];
    for (const r of rows) {
      lines.push(r.map(esc).join(","));
    }
    const blob = new Blob(["\uFEFF" + lines.join("\r\n")], {
      type: "text/csv;charset=utf-8;",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  // --------------------------------------------------------------------------
  // Estado global y caché de carga diferida
  // --------------------------------------------------------------------------
  const state = {
    activeTab: "resumen",
    resumenNacional: null,
    catalogo: null,
    catalogoById: new Map(),
    catalogoByUbigeo: new Map(),
    cache: {
      tendenciaAgregada: null,
      regionResumen: {},
      regionMensual: {},
      cortes: {},
      geo: {},
      proyectosIndex: null,
      proyectos: {},
      avanceGr: null,
      geoPeru: null,
    },
    resSelectedDep: null,
    resMapClickBound: false,
    charts: {},
    territorySort: { key: "pim", dir: "desc" },
    territoryRows: [],
    proySort: { key: "pim", dir: "desc" },
    proyRegSort: { key: "pim", dir: "desc" },
    proyGobSort: { key: "pim", dir: "desc" },
    proyGobRows: [],
    proyGovRows: [],
    proyRegAlertRows: [],
    lastProyTop10Args: null,
    lastProyTop10Tier: null,
    lastGasExport: null,
    lastCmpExport: null,
    lastTenExport: null,
  };

  async function fetchJson(relPath) {
    // "no-cache": el navegador revalida con el servidor antes de usar su copia, para no
    // mostrar datos de un corte anterior después de una actualización.
    const resp = await fetch(relPath, { cache: "no-cache" });
    if (!resp.ok) {
      throw new Error(`No se pudo cargar ${relPath} (HTTP ${resp.status})`);
    }
    return resp.json();
  }

  async function loadRegionResumen(depCode) {
    const slug = REGION_SLUG[depCode];
    if (!state.cache.regionResumen[slug]) {
      state.cache.regionResumen[slug] = await fetchJson(`data/json/${slug}_resumen.json`);
    }
    return state.cache.regionResumen[slug];
  }

  async function loadRegionMensual(depCode) {
    const slug = REGION_SLUG[depCode];
    if (!state.cache.regionMensual[slug]) {
      state.cache.regionMensual[slug] = await fetchJson(`data/json/${slug}_mensual.json`);
    }
    return state.cache.regionMensual[slug];
  }

  async function loadCortes(depCode, anio) {
    const slug = REGION_SLUG[depCode];
    const key = `${slug}_${anio}`;
    if (!state.cache.cortes[key]) {
      state.cache.cortes[key] = await fetchJson(`data/json/cortes/${key}.json`);
    }
    return state.cache.cortes[key];
  }

  async function loadGeo(depCode) {
    const slug = REGION_SLUG[depCode];
    if (!state.cache.geo[slug]) {
      const gj = await fetchJson(`data/geo/${slug}_distritos.geojson`);
      for (const f of gj.features || []) {
        if (f.properties && f.properties.ubigeo) {
          f.properties.name = String(f.properties.ubigeo).padStart(6, "0");
        }
      }
      echarts.registerMap(`mapa_${slug}`, gj);
      state.cache.geo[slug] = gj;
    }
    return state.cache.geo[slug];
  }

  async function loadTendenciaAgregada() {
    if (!state.cache.tendenciaAgregada) {
      state.cache.tendenciaAgregada = await fetchJson(
        "data/json/tendencia_mensual_agregada.json"
      );
    }
    return state.cache.tendenciaAgregada;
  }

  async function loadProyectos(depCode, anio) {
    if (!state.cache.proyectosIndex) {
      state.cache.proyectosIndex = await fetchJson("data/json/proyectos/index.json");
    }
    const key = `${depCode}_${anio}`;
    if (!state.cache.proyectos[key]) {
      const files = (state.cache.proyectosIndex.archivos || {})[key] || [];
      const merged = {};
      if (files.length) {
        const parts = await Promise.all(
          files.map((fname) => fetchJson(`data/json/proyectos/${fname}`))
        );
        for (const p of parts) {
          Object.assign(merged, p.por_gobierno || {});
        }
      }
      state.cache.proyectos[key] = {
        dep_code: depCode,
        anio: Number(anio),
        por_gobierno: merged,
      };
    }
    return state.cache.proyectos[key];
  }

  function getChart(domId) {
    if (!state.charts[domId]) {
      const el = document.getElementById(domId);
      if (!el) return null;
      const chart = echarts.init(el, null, { renderer: "canvas" });
      // Todos los tooltips quedan dentro del gráfico (confine) y con ancho máximo, para que
      // no se salgan de la pantalla en gráficos pegados a un borde (p. ej. mapa de Territorio).
      const setOptionOrig = chart.setOption.bind(chart);
      chart.setOption = (opt, ...rest) => {
        if (opt && opt.tooltip && !Array.isArray(opt.tooltip)) {
          opt.tooltip = {
            confine: true,
            extraCssText: "max-width: 340px; white-space: normal; overflow-wrap: break-word;",
            ...opt.tooltip,
          };
        }
        return setOptionOrig(opt, ...rest);
      };
      state.charts[domId] = chart;
    }
    return state.charts[domId];
  }

  function resizeVisibleCharts() {
    const activePanel = document.getElementById(`panel-${state.activeTab}`);
    if (!activePanel) return;
    for (const [id, ch] of Object.entries(state.charts)) {
      const el = document.getElementById(id);
      if (el && activePanel.contains(el)) {
        ch.resize();
      }
    }
    if (state.activeTab === "proyectos" && state.lastProyTop10Args) {
      const top10El = document.getElementById("chart-proy-top10");
      const width = (top10El && top10El.clientWidth) || window.innerWidth;
      if (getProyTop10Tier(width) !== state.lastProyTop10Tier) {
        renderProyTop10Chart(...state.lastProyTop10Args);
      }
    }
  }

  window.addEventListener("resize", () => {
    clearTimeout(window._geResizeTimer);
    window._geResizeTimer = setTimeout(resizeVisibleCharts, 120);
  });

  function showGlobalError(msg) {
    const el = document.getElementById("global-status");
    el.textContent = msg;
    el.classList.remove("hidden");
  }

  // --------------------------------------------------------------------------
  // Utilidades de acceso a datos agregados
  // --------------------------------------------------------------------------
  function getComparatorDepCodes() {
    return state.resumenNacional.comparadores
      .filter((c) => c.es_comparador)
      .map((c) => String(c.dep_code).padStart(2, "0"));
  }

  function getPromNacional(anio, nivel) {
    return state.resumenNacional.promedios_nacionales.find(
      (p) => Number(p.anio) === Number(anio) && p.nivel === nivel
    );
  }

  function getAggRow(anio, gobId) {
    return state.resumenNacional.gobiernos_agregados.find(
      (r) => Number(r.anio) === Number(anio) && r.gob_id === gobId
    );
  }

  function getAmount(row, fieldBase, moneda) {
    if (!row) return null;
    if (moneda === "constante") {
      const cField = `${fieldBase}_const_2025`;
      if (isNum(row[cField])) return Number(row[cField]);
    }
    return isNum(row[fieldBase]) ? Number(row[fieldBase]) : null;
  }

  function populateYearSelect(selectId, years, defaultYear) {
    const sel = document.getElementById(selectId);
    sel.innerHTML = "";
    const desc = [...years].sort((a, b) => b - a);
    for (const y of desc) {
      const opt = document.createElement("option");
      opt.value = String(y);
      opt.textContent = String(y);
      if (Number(y) === Number(defaultYear)) opt.selected = true;
      sel.appendChild(opt);
    }
  }

  // --------------------------------------------------------------------------
  // PESTAÑA 1: RESUMEN (mapa del Perú + avance del GR al mismo periodo)
  // --------------------------------------------------------------------------
  const RES_REGIONES = { "08": "GR_446", "11": "GR_449" };

  async function loadAvanceGr() {
    if (!state.cache.avanceGr) {
      state.cache.avanceGr = await fetchJson("data/json/avance_gr_mensual.json");
    }
    return state.cache.avanceGr;
  }

  async function loadGeoPeru() {
    if (!state.cache.geoPeru) {
      const gj = await fetchJson("data/geo/peru_departamentos.geojson");
      echarts.registerMap("mapa_peru", gj);
      state.cache.geoPeru = gj;
    }
    return state.cache.geoPeru;
  }

  function daysInMonth(anio, mes) {
    return new Date(Number(anio), Number(mes), 0).getDate();
  }

  // Esquema mixto: lo del año en curso va al día (fecha de corte); las comparaciones entre
  // años usan el último mes cerrado, que declara metadata (si falta, se deduce de la fecha).
  function getMesCerrado() {
    const meta = state.resumenNacional.metadata || {};
    if (isNum(meta.mes_cerrado_ultimo_anio)) return Number(meta.mes_cerrado_ultimo_anio);
    const curYear = Number(meta.anio_en_curso);
    const [, mm, dd] = String(meta.fecha_corte_ultimo_anio || `${curYear}-12-31`)
      .split("-")
      .map(Number);
    return dd >= daysInMonth(curYear, mm) ? mm : Math.max(1, mm - 1);
  }

  function getPeriodoCerrado(anio) {
    const meta = state.resumenNacional.metadata || {};
    const curYear = Number(meta.anio_en_curso || anio);
    const mes = getMesCerrado();
    const diasMes = daysInMonth(anio, mes);
    const fecha = `${String(diasMes).padStart(2, "0")}-${String(mes).padStart(2, "0")}-${anio}`;
    return { mes, dia: diasMes, diasMes, isCurrent: Number(anio) === curYear, fecha, curYear };
  }

  // Año en curso: al día. Años anteriores: al cierre del último mes cerrado (dato real).
  function getResPeriodo(anio) {
    const meta = state.resumenNacional.metadata || {};
    const curYear = Number(meta.anio_en_curso || anio);
    if (Number(anio) !== curYear) return getPeriodoCerrado(anio);
    const corte = String(meta.fecha_corte_ultimo_anio || `${curYear}-12-31`);
    const [, mm, dd] = corte.split("-").map(Number);
    const isCurrent = Number(anio) === curYear;
    const diasMes = daysInMonth(anio, mm);
    const dia = Math.min(dd, diasMes);
    const fecha = `${String(dia).padStart(2, "0")}-${String(mm).padStart(2, "0")}-${anio}`;
    return { mes: mm, dia, diasMes, isCurrent, fecha, curYear };
  }

  function avanceAlPeriodo(data, gobId, anio, periodo) {
    const serie = ((data.series || {})[gobId] || {})[String(anio)];
    const pim = ((data.pim || {})[gobId] || {})[String(anio)];
    if (!serie || !isNum(pim) || Number(pim) <= 0) return null;
    const m = periodo.mes;
    let dev;
    if (periodo.isCurrent || periodo.dia >= periodo.diasMes) {
      dev = Number(serie[m - 1]) || 0;
    } else {
      const prev = m > 1 ? Number(serie[m - 2]) || 0 : 0;
      const actual = Number(serie[m - 1]) || 0;
      dev = prev + (actual - prev) * (periodo.dia / periodo.diasMes);
    }
    return { gobId, pim: Number(pim), dev, avance: (dev / Number(pim)) * 100 };
  }

  function grLabel(data, gobId) {
    const dep = (data.dep_code || {})[gobId];
    return `GR ${depLabel(dep, gobId)}`;
  }

  async function renderResumenMap() {
    await loadGeoPeru();
    const sel = state.resSelectedDep;
    const data = Object.keys(DEP_LABELS).map((code) => {
      const activa = Boolean(RES_REGIONES[code]);
      const elegida = code === sel;
      return {
        name: code,
        value: activa ? 1 : 0,
        itemStyle: {
          areaColor: elegida ? COLORS.redDark : activa ? COLORS.red : "#E4E7EB",
          borderColor: "#FFFFFF",
          borderWidth: elegida ? 1.6 : 0.8,
        },
        emphasis: activa
          ? { itemStyle: { areaColor: COLORS.redDark }, label: { show: false } }
          : { disabled: true },
        label: {
          show: activa,
          formatter: depLabel(code),
          color: "#FFFFFF",
          fontWeight: 700,
          fontSize: 12,
        },
      };
    });
    const chart = getChart("chart-res-map");
    chart.setOption(
      {
        animation: false,
        tooltip: {
          trigger: "item",
          formatter: (p) =>
            RES_REGIONES[p.name]
              ? `<strong>${escapeHtml(depLabel(p.name))}</strong><br/>Clic para ver el avance del GR`
              : `${escapeHtml(depLabel(p.name))}<br/><span style="color:${COLORS.muted}">Aún no disponible</span>`,
        },
        series: [
          {
            type: "map",
            map: "mapa_peru",
            roam: false,
            selectedMode: false,
            layoutCenter: ["50%", "50%"],
            layoutSize: "96%",
            aspectScale: 1,
            data,
          },
        ],
      },
      true
    );
    if (!state.resMapClickBound) {
      chart.on("click", (p) => {
        if (p && RES_REGIONES[p.name]) selectResumenRegion(p.name);
      });
      state.resMapClickBound = true;
    }
  }

  function selectResumenRegion(depCode, { render = true } = {}) {
    state.resSelectedDep = depCode;
    for (const chip of document.querySelectorAll(".region-chip")) {
      const on = chip.dataset.dep === depCode;
      chip.classList.toggle("active", on);
      chip.setAttribute("aria-pressed", on ? "true" : "false");
    }
    document.getElementById("res-placeholder").classList.add("hidden");
    document.getElementById("res-content").classList.remove("hidden");
    // Desde Tendencia solo se sincroniza; el Resumen se redibuja al abrir su pestaña
    if (!render) return;
    renderResumen().then(() => {
      // En pantallas angostas el mapa va arriba: llevar la vista al detalle
      if (window.innerWidth <= 960) {
        document.getElementById("res-content").scrollIntoView({ behavior: "smooth", block: "start" });
      }
    });
  }

  function renderDonut(domId, avance, color, centerTitle, size) {
    const chart = getChart(domId);
    const av = isNum(avance) ? Number(avance) : null;
    const ejec = av === null ? 0 : Math.max(0, Math.min(100, av));
    const big = size === "main";
    chart.setOption(
      {
        animationDuration: 400,
        tooltip: {
          trigger: "item",
          formatter: (p) => `${escapeHtml(p.name)}: <strong>${fmtPct(p.data.pct, 1)}</strong> del PIM`,
        },
        title: {
          text: av === null ? "Sin dato" : `${fmtNum(av, 1)} %`,
          subtext: centerTitle,
          left: "center",
          top: "center",
          itemGap: 2,
          textStyle: { fontSize: big ? 30 : 19, fontWeight: 800, color: COLORS.ink },
          subtextStyle: { fontSize: big ? 12 : 10.5, color: COLORS.muted },
        },
        series: [
          {
            type: "pie",
            radius: big ? ["62%", "84%"] : ["60%", "82%"],
            center: ["50%", "50%"],
            startAngle: 90,
            avoidLabelOverlap: false,
            label: { show: false },
            labelLine: { show: false },
            emphasis: { scale: false },
            data: [
              { name: "Ejecutado (devengado)", value: ejec, pct: av, itemStyle: { color } },
              {
                name: "Por ejecutar",
                value: 100 - ejec,
                pct: av === null ? null : Math.max(0, 100 - av),
                itemStyle: { color: COLORS.grayLight },
              },
            ],
          },
        ],
      },
      true
    );
  }

  // Ranking de los 25 GR (mayor a menor avance) con el GR de interés en rojo,
  // el de mayor y el de menor avance en gris oscuro y el promedio nacional.
  function renderResumenRanking(data, todos, gobId, promNac, anio, periodo) {
    document.getElementById("res-unit-rank").textContent =
      `Unidad: % del PIM ${anio}, al ${periodo.fecha}. Línea punteada: promedio nacional (promedio simple de los ${todos.length} GR).`;
    if (!todos.length) {
      renderEmptyChart("chart-res-rank", "Sin dato");
      return;
    }
    const maxId = todos[0].gobId;
    const minId = todos[todos.length - 1].gobId;
    const rows = [...todos].reverse(); // el eje de categorías dibuja de abajo hacia arriba
    const nombre = (r) => depLabel((data.dep_code || {})[r.gobId], r.gobId);
    const estilo = (r) => {
      if (r.gobId === gobId) return "foco";
      if (r.gobId === maxId || r.gobId === minId) return "extremo";
      return "resto";
    };
    const color = { foco: COLORS.red, extremo: COLORS.ink, resto: COLORS.grayLight };
    const isMobile = window.innerWidth < 520;

    const chart = getChart("chart-res-rank");
    chart.setOption(
      {
        animationDuration: 350,
        grid: { left: 8, right: 8, top: 24, bottom: 8, containLabel: true },
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "shadow" },
          formatter: (params) => {
            const r = rows[params[0].dataIndex];
            const puesto = todos.indexOf(r) + 1;
            return [
              `<strong>GR ${escapeHtml(nombre(r))}</strong> (puesto ${puesto} de ${todos.length})`,
              `Avance: <strong>${fmtPct(r.avance, 1)}</strong> del PIM`,
              `PIM: ${fmtSolesM(r.pim, 1)} · Devengado: ${fmtSolesM(r.dev, 1)}`,
            ].join("<br/>");
          },
        },
        xAxis: {
          type: "value",
          min: 0,
          max: Math.max(100, Math.ceil(todos[0].avance / 10) * 10),
          splitNumber: isMobile ? 4 : 5,
          axisLabel: { formatter: (v) => `${v} %`, color: COLORS.muted, fontSize: 11 },
          splitLine: { lineStyle: { color: "#EEF0F3" } },
        },
        yAxis: [
          {
            type: "category",
            data: rows.map((r) => `${estilo(r)}|${nombre(r)}`),
            axisTick: { show: false },
            axisLine: { lineStyle: { color: "#D5DAE0" } },
            axisLabel: {
              fontSize: 11.5,
              formatter: (v) => {
                const [tipo, txt] = v.split("|");
                return `{${tipo}|${txt}}`;
              },
              rich: {
                resto: { color: COLORS.muted, fontSize: 11.5 },
                extremo: { color: COLORS.ink, fontWeight: 700, fontSize: 11.5 },
                foco: { color: COLORS.redDark, fontWeight: 800, fontSize: 12.5 },
              },
            },
          },
          {
            // Cifras en una columna fija a la derecha: no se cruzan con la línea del promedio
            type: "category",
            position: "right",
            data: rows.map((r) => `${estilo(r)}|${fmtNum(r.avance, 1)} %`),
            axisTick: { show: false },
            axisLine: { show: false },
            axisLabel: {
              align: "right",
              margin: 44,
              formatter: (v) => {
                const [tipo, txt] = v.split("|");
                return `{${tipo}|${txt}}`;
              },
              rich: {
                resto: { color: COLORS.muted, fontSize: 11 },
                extremo: { color: COLORS.ink, fontWeight: 700, fontSize: 11.5 },
                foco: { color: COLORS.redDark, fontWeight: 800, fontSize: 12.5 },
              },
            },
          },
        ],
        series: [
          {
            type: "bar",
            barCategoryGap: "28%",
            data: rows.map((r) => ({
              value: Number(r.avance.toFixed(2)),
              itemStyle: { color: color[estilo(r)], borderRadius: [0, 2, 2, 0] },
            })),
            z: 3,
          },
          {
            // Promedio nacional en una serie aparte, debajo de las cifras de las barras
            type: "line",
            data: [],
            z: 1,
            silent: true,
            markLine: {
              silent: true,
              symbol: ["none", "none"],
              lineStyle: { color: COLORS.ink, type: "dashed", width: 1.4 },
              label: {
                show: true,
                position: "end",
                formatter: `Promedio ${fmtNum(promNac, 1)} %`,
                color: COLORS.ink,
                fontSize: 11,
                fontWeight: 700,
              },
              data: isNum(promNac) ? [{ xAxis: Number(promNac.toFixed(2)) }] : [],
            },
          },
        ],
      },
      true
    );
  }

  // Brecha por año: avance del GR menos el promedio simple de los 25 GR, al cierre del
  // mismo mes en todos los años (mismo periodo que el ranking). Clic en una barra = ver ese año.
  function renderResumenBrecha(data, gobId, anioSel) {
    const curYear = Number((state.resumenNacional.metadata || {}).anio_en_curso);
    const anios = [
      ...new Set(Object.values(data.series || {}).flatMap((s) => Object.keys(s).map(Number))),
    ]
      .filter((y) => y <= curYear)
      .sort((a, b) => a - b);
    // Cada año se compara consigo mismo (todos los GR a la misma fecha): los años
    // anteriores al cierre del año (31-12) y el año en curso al día (resultado parcial).
    const filas = anios.map((y) => {
      const periodo =
        y === curYear
          ? getResPeriodo(y)
          : { mes: 12, dia: 31, diasMes: 31, isCurrent: false, fecha: `31-12-${y}`, curYear };
      const todos = Object.keys(data.series || {})
        .map((g) => avanceAlPeriodo(data, g, y, periodo))
        .filter((r) => r !== null)
        .sort((a, b) => b.avance - a.avance);
      const propio = todos.find((r) => r.gobId === gobId);
      if (!propio || !todos.length) return { y, periodo, brecha: null };
      const prom = todos.reduce((s, r) => s + r.avance, 0) / todos.length;
      return {
        y,
        periodo,
        avance: propio.avance,
        prom,
        brecha: propio.avance - prom,
        puesto: todos.indexOf(propio) + 1,
        n: todos.length,
      };
    });
    const corte = getResPeriodo(curYear);
    const ddmm = `${String(corte.dia).padStart(2, "0")}-${String(corte.mes).padStart(2, "0")}`;
    const parcial = !(corte.mes === 12 && corte.dia >= 31);
    document.getElementById("res-unit-brecha").textContent =
      `Unidad: puntos porcentuales (pp): avance del GR menos el promedio simple de los 25 GR a la misma fecha. ` +
      `Años anteriores: al cierre del año (31-12). ${curYear}: al ${ddmm}` +
      (parcial ? " (resultado parcial, barra rayada)." : ".");

    const vals = filas.filter((f) => isNum(f.brecha)).map((f) => f.brecha);
    if (!vals.length) {
      renderEmptyChart("chart-res-brecha", "Sin dato");
      return;
    }
    // Eje fijo de ±10 pp (se amplía solo si hace falta) para leer Cusco e Ica en la misma escala
    const yMax = Math.max(10, Math.ceil(Math.max(...vals) / 5) * 5);
    const yMin = Math.min(-10, Math.floor(Math.min(...vals) / 5) * 5);
    const isMobile = window.innerWidth < 520;

    const chart = getChart("chart-res-brecha");
    chart.setOption(
      {
        animationDuration: 350,
        grid: { left: 50, right: 12, top: 22, bottom: parcial && !isMobile ? 40 : 28 },
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "shadow" },
          formatter: (params) => {
            const f = filas[params[0].dataIndex];
            if (!f || !isNum(f.brecha)) return `<strong>${f ? f.y : ""}</strong><br/>Sin dato`;
            const esParcial = parcial && f.y === curYear;
            return [
              `<strong>${f.y}</strong>, al ${escapeHtml(f.periodo.fecha)}${esParcial ? " (resultado parcial)" : " (cierre del año)"}`,
              `${escapeHtml(grLabel(data, gobId))}: ${fmtPct(f.avance, 1)}`,
              `Promedio de los ${f.n} GR: ${fmtPct(f.prom, 1)}`,
              `<strong>Brecha: ${fmtPp(f.brecha)} pp</strong>`,
              `Puesto: ${f.puesto} de ${f.n}`,
            ].join("<br/>");
          },
        },
        xAxis: {
          type: "category",
          data: filas.map((f) => String(f.y)),
          axisTick: { show: false },
          axisLine: { onZero: false, lineStyle: { color: "#D5DAE0" } },
          axisLabel: {
            color: COLORS.ink,
            fontSize: isMobile ? 10 : 11,
            interval: 0,
            formatter: (v) => {
              const esParcial = parcial && Number(v) === curYear;
              const txt = isMobile ? `'${String(v).slice(2)}${esParcial ? "*" : ""}` : v;
              const base = Number(v) === anioSel ? `{sel|${txt}}` : txt;
              return esParcial && !isMobile ? `${base}\n{parc|al ${ddmm}}` : base;
            },
            rich: {
              sel: { color: COLORS.redDark, fontWeight: 800, fontSize: 11.5 },
              parc: { color: COLORS.muted, fontSize: 9.5, lineHeight: 14 },
            },
          },
        },
        yAxis: {
          type: "value",
          min: yMin,
          max: yMax,
          interval: 5,
          axisLabel: { formatter: (v) => `${fmtNum(v, 0)} pp`, color: COLORS.muted, fontSize: 11 },
          splitLine: { lineStyle: { color: "#EEF0F3" } },
        },
        series: [
          {
            type: "bar",
            barMaxWidth: 30,
            cursor: "pointer",
            data: filas.map((f) =>
              isNum(f.brecha)
                ? {
                    value: Number(f.brecha.toFixed(4)),
                    itemStyle: {
                      color: f.brecha >= 0 ? COLORS.red : COLORS.grayPrev,
                      opacity: f.y === anioSel ? 1 : 0.55,
                      borderRadius: f.brecha >= 0 ? [3, 3, 0, 0] : [0, 0, 3, 3],
                      // Año en curso: barra rayada (resultado parcial)
                      decal:
                        parcial && f.y === curYear
                          ? {
                              symbol: "rect",
                              symbolSize: 1,
                              dashArrayX: [1, 0],
                              dashArrayY: [3, 3],
                              rotation: -Math.PI / 4,
                              color: "rgba(255,255,255,0.6)",
                            }
                          : null,
                    },
                    label: { position: f.brecha >= 0 ? "top" : "bottom" },
                  }
                : null
            ),
            label: {
              show: !isMobile,
              fontSize: 10.5,
              color: COLORS.ink,
              formatter: (p) => {
                const f = filas[p.dataIndex];
                return f && isNum(f.brecha) ? fmtPp(f.brecha) : "";
              },
            },
            markLine: {
              silent: true,
              symbol: "none",
              label: { show: false },
              lineStyle: { color: COLORS.ink, width: 1, type: "solid" },
              data: [{ yAxis: 0 }],
            },
          },
        ],
      },
      true
    );
    chart.off("click");
    chart.on("click", (p) => {
      const f = filas[p.dataIndex];
      const sel = document.getElementById("res-anio");
      if (!f || !sel || Number(sel.value) === f.y) return;
      sel.value = String(f.y);
      renderResumen();
    });
  }

  async function renderResumen() {
    await renderResumenMap();
    const depCode = state.resSelectedDep;
    if (!depCode) return;

    const data = await loadAvanceGr();
    const anio = Number(document.getElementById("res-anio").value);
    const periodo = getResPeriodo(anio);
    const gobId = RES_REGIONES[depCode];

    const todos = Object.keys(data.series || {})
      .map((g) => avanceAlPeriodo(data, g, anio, periodo))
      .filter((r) => r !== null)
      .sort((a, b) => b.avance - a.avance);
    const propio = todos.find((r) => r.gobId === gobId) || null;
    const puesto = propio ? todos.indexOf(propio) + 1 : null;
    const promNac = todos.length
      ? todos.reduce((s, r) => s + r.avance, 0) / todos.length
      : null;

    document.getElementById("res-title").textContent =
      `Gobierno Regional de ${depLabel(depCode)}: avance de ejecución presupuestal`;
    document.getElementById("res-unit-donut").textContent =
      `Unidad: % del PIM ${anio}, al ${periodo.fecha}; montos en soles corrientes.`;

    renderDonut("chart-res-donut-main", propio ? propio.avance : null, COLORS.red, "del PIM", "main");

    document.getElementById("res-facts").innerHTML = propio
      ? `
        <div class="fact-item"><span>PIM ${anio}</span><strong>${escapeHtml(fmtSolesM(propio.pim, 1))}</strong></div>
        <div class="fact-item"><span>Devengado al ${escapeHtml(periodo.fecha)}</span><strong>${escapeHtml(fmtSolesM(propio.dev, 1))}</strong></div>
        <div class="fact-item"><span>Por ejecutar</span><strong>${escapeHtml(fmtSolesM(Math.max(0, propio.pim - propio.dev), 1))}</strong></div>
        <div class="fact-item"><span>Puesto entre los ${todos.length} GR</span><strong>${puesto}.º</strong></div>`
      : `<p class="sin-dato">Sin dato para ${anio}.</p>`;

    renderResumenRanking(data, todos, gobId, promNac, anio, periodo);
    renderResumenBrecha(data, gobId, anio);
    setTimeout(resizeVisibleCharts, 30);

    document.getElementById("btn-csv-resumen").onclick = () => {
      const rows = todos.map((r, i) => [
        anio,
        periodo.fecha,
        grLabel(data, r.gobId),
        i + 1,
        r.pim.toFixed(2),
        r.dev.toFixed(2),
        r.avance.toFixed(2),
      ]);
      rows.push([anio, periodo.fecha, `Promedio simple de ${todos.length} GR`, "", "", "", isNum(promNac) ? promNac.toFixed(2) : ""]);
      downloadCsv(
        `avance_gr_${anio}_al_${periodo.fecha}.csv`,
        ["anio", "fecha_periodo", "gobierno_regional", "puesto", "pim_soles", "devengado_al_periodo_soles", "avance_pct"],
        rows
      );
    };
  }

  // --------------------------------------------------------------------------
  // PESTAÑA 3: ¿EN QUÉ SE GASTA?
  // --------------------------------------------------------------------------
  function populateGasProvincias(depCode) {
    const provSel = document.getElementById("gas-provincia");
    const munis = state.catalogo.gobiernos.filter(
      (g) => String(g.dep_code).padStart(2, "0") === depCode && g.nivel === "M"
    );
    const provs = [...new Set(munis.map((m) => m.provincia))].sort((a, b) =>
      a.localeCompare(b, "es")
    );
    provSel.innerHTML = "";
    const optGr = document.createElement("option");
    optGr.value = "__GR__";
    optGr.textContent = `Gobierno Regional (${depLabel(depCode)})`;
    provSel.appendChild(optGr);

    const optAll = document.createElement("option");
    optAll.value = "__ALL__";
    optAll.textContent = `Todas las municipalidades (${munis.length})`;
    provSel.appendChild(optAll);

    for (const p of provs) {
      const opt = document.createElement("option");
      opt.value = p;
      opt.textContent = `Provincia: ${provLabel(p)}`;
      provSel.appendChild(opt);
    }
    populateGasGobiernos(depCode, provSel.value);
  }

  function populateGasGobiernos(depCode, provFilter, preferredGobId) {
    const gobSel = document.getElementById("gas-gobierno");
    gobSel.innerHTML = "";
    let list = [];
    if (provFilter === "__GR__") {
      list = state.catalogo.gobiernos.filter(
        (g) => String(g.dep_code).padStart(2, "0") === depCode && g.nivel === "R"
      );
    } else if (provFilter === "__ALL__") {
      list = state.catalogo.gobiernos
        .filter((g) => String(g.dep_code).padStart(2, "0") === depCode && g.nivel === "M")
        .sort((a, b) => gobDisplayName(a).localeCompare(gobDisplayName(b), "es"));
    } else {
      list = state.catalogo.gobiernos
        .filter(
          (g) =>
            String(g.dep_code).padStart(2, "0") === depCode &&
            g.nivel === "M" &&
            g.provincia === provFilter
        )
        .sort((a, b) => {
          if (a.tipo_gobierno !== b.tipo_gobierno) return a.tipo_gobierno === "MP" ? -1 : 1;
          return distLabel(a.ubigeo_inei, a.distrito).localeCompare(
            distLabel(b.ubigeo_inei, b.distrito),
            "es"
          );
        });
    }

    for (const g of list) {
      const opt = document.createElement("option");
      opt.value = g.gob_id;
      const gName = gobDisplayName(g);
      opt.textContent =
        g.nivel === "R" ? gName : `${gName} (${provLabel(g.provincia)})`;
      if (preferredGobId && g.gob_id === preferredGobId) opt.selected = true;
      gobSel.appendChild(opt);
    }
  }

  async function renderGasto() {
    const depCode = document.getElementById("gas-region").value;
    const gobId = document.getElementById("gas-gobierno").value;
    const anio = Number(document.getElementById("gas-anio").value);
    const metaGob = state.catalogoById.get(gobId);

    const [regRes, cortes] = await Promise.all([
      loadRegionResumen(depCode),
      loadCortes(depCode, anio),
    ]);

    const row = regRes.resumen.find(
      (r) => r.gob_id === gobId && Number(r.anio) === anio
    );

    const gobDisplay = metaGob ? gobDisplayName(metaGob) : gobId;
    const notice = document.getElementById("gas-notice");
    if (!row) {
      const primer = metaGob ? metaGob.primer_anio : null;
      notice.textContent = primer && anio < Number(primer)
        ? `${gobDisplay}: sin registro SIAF en ${anio} (distrito creado después de 2012; primer registro en ${primer}).`
        : `Sin datos registrados en SIAF para este gobierno en ${anio}.`;
      notice.classList.remove("hidden");
    } else if (Number(row.pim) === 0) {
      notice.textContent = `${gobDisplay}: PIM igual a S/ 0,00 en ${anio}; el avance porcentual se presenta como Sin dato.`;
      notice.classList.remove("hidden");
    } else if (metaGob && metaGob.nivel === "M" && anio <= 2017) {
      notice.textContent =
        "Nota: la serie oficial de población distrital del INEI inicia en 2018; para 2012–2017 el gasto per cápita distrital figura como Sin dato.";
      notice.classList.remove("hidden");
    } else {
      notice.classList.add("hidden");
    }

    // Banda resumen del gobierno
    const strip = document.getElementById("gas-summary");
    const stripItems = [
      { label: "PIM", value: row ? fmtSolesM(row.pim, 2) : "Sin dato", sub: row ? fmtSolesExact(row.pim) : "" },
      { label: "Devengado", value: row ? fmtSolesM(row.devengado, 2) : "Sin dato", sub: row ? fmtSolesExact(row.devengado) : "" },
      { label: "Avance (% del PIM)", value: row ? fmtPct(row.avance_pct, 1) : "Sin dato", sub: metaGob ? `${metaGob.tipo_gobierno} · Cód. ${metaGob.codigo_mef}` : "", hi: true },
      { label: "Gasto per cápita", value: row ? fmtPerCapita(row.gasto_per_capita) : "Sin dato", sub: row && isNum(row.poblacion) ? `Pob. INEI: ${fmtNum(row.poblacion, 0)}` : "Sin dato INEI" },
      { label: "Inversión (Gen. 2.6)", value: row ? fmtPct(row.participacion_inversion_pct, 1) : "Sin dato", sub: row ? fmtSolesM(row.inversion_devengado, 1) : "" },
      { label: "Canon, regalías y FOCAM", value: row ? fmtSolesM(row.canon_regalias_focam_acreditado, 2) : "Sin dato", sub: row ? `Rubro 18 en gasto: ${fmtPct(row.peso_rubro18_pct, 1)}` : "", hi: true },
    ];
    strip.innerHTML = stripItems
      .map(
        (it) => `
      <div class="strip-item${it.hi ? " highlight" : ""}">
        <span class="strip-label">${escapeHtml(it.label)}</span>
        <span class="strip-value">${escapeHtml(it.value)}</span>
        <span class="strip-sub">${escapeHtml(it.sub)}</span>
      </div>`
      )
      .join("");

    const gobName = gobDisplay;

    // 1. Función
    const funcs = (cortes.funcion || [])
      .filter((f) => f.gob_id === gobId)
      .sort((a, b) => (Number(b.dev) || 0) - (Number(a.dev) || 0));
    renderGastoFuncion(funcs, gobName, anio);

    // 2. Genérica
    const gens = (cortes.generica || [])
      .filter((g) => g.gob_id === gobId)
      .sort((a, b) => (Number(b.dev) || 0) - (Number(a.dev) || 0));
    renderGastoGenerica(gens, gobName, anio);

    // 3. Fuente / Rubro
    const rubros = (cortes.fuente_rubro || [])
      .filter((r) => r.gob_id === gobId)
      .sort((a, b) => (Number(b.dev) || 0) - (Number(a.dev) || 0));
    renderGastoRubro(rubros, gobName, anio);

    // 4. Transferencias Canon, regalías y FOCAM por concepto
    const transfs = (cortes.transferencias || []).filter((t) => t.gob_id === gobId);
    renderGastoCanonTransf(transfs, gobName, anio);

    // CSV export
    document.getElementById("btn-csv-gasto").onclick = () => {
      const exportRows = [];
      for (const f of funcs) {
        exportRows.push([anio, gobId, gobName, "Función", f.c, funcionLabel(f.c, f.n), f.pim, f.dev, ""]);
      }
      for (const g of gens) {
        exportRows.push([anio, gobId, gobName, "Genérica", g.c, genericaLabel(g.c, g.n), g.pim, g.dev, ""]);
      }
      for (const r of rubros) {
        exportRows.push([
          anio,
          gobId,
          gobName,
          "Fuente/Rubro",
          r.rc,
          r.r18 ? RUBRO18_OFICIAL : `${r.rc} - ${rubroLabel(r.rc, r.rn)}`,
          r.pim,
          r.dev,
          "",
        ]);
      }
      for (const t of transfs) {
        if (t.crf) {
          exportRows.push([anio, gobId, gobName, "Transferencia Canon/Regalías/FOCAM", t.rc, t.cn, "", "", t.ma]);
        }
      }
      downloadCsv(
        `gasto_${gobId}_${anio}.csv`,
        ["anio", "gob_id", "gobierno", "corte", "codigo", "concepto", "pim_soles", "devengado_soles", "transferencia_acreditada_soles"],
        exportRows
      );
    };
  }

  function renderEmptyChart(domId, message) {
    const ch = getChart(domId);
    ch.setOption(
      {
        title: {
          text: message,
          left: "center",
          top: "middle",
          textStyle: { color: COLORS.muted, fontSize: 13, fontWeight: 500 },
        },
        xAxis: { show: false },
        yAxis: { show: false },
        series: [],
      },
      true
    );
  }

  function renderGastoFuncion(funcs, gobName, anio) {
    document.getElementById("gas-chart-func-title").textContent =
      `Gasto por función (PIM y devengado) — ${gobName}, ${anio}`;
    if (!funcs.length) {
      renderEmptyChart("chart-gas-func", `Sin datos por función en ${anio}`);
      return;
    }
    let top = funcs.slice(0, 9);
    if (funcs.length > 9) {
      const rest = funcs.slice(9);
      top.push({
        c: "OTR",
        n: `OTRAS FUNCIONES (${rest.length})`,
        pim: rest.reduce((s, r) => s + (Number(r.pim) || 0), 0),
        dev: rest.reduce((s, r) => s + (Number(r.dev) || 0), 0),
      });
    }
    top = top.reverse();
    const chart = getChart("chart-gas-func");
    chart.setOption(
      {
        animationDuration: 300,
        legend: { top: 0, textStyle: { fontSize: 11.5, color: COLORS.ink } },
        grid: { left: 10, right: 20, top: 32, bottom: 42, containLabel: true },
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "shadow" },
          formatter: (params) => {
            const idx = params[0].dataIndex;
            const f = top[idx];
            const av = f.pim > 0 ? (f.dev / f.pim) * 100 : null;
            const label = f.c === "OTR" ? titleCaseEs(f.n) : funcionLabel(f.c, f.n);
            return [
              `<strong>${escapeHtml(label)}</strong>`,
              `PIM: ${fmtSolesExact(f.pim)} (${fmtSolesM(f.pim, 2)})`,
              `Devengado: ${fmtSolesExact(f.dev)} (${fmtSolesM(f.dev, 2)})`,
              `Avance: ${fmtPct(av, 1)}`,
            ].join("<br/>");
          },
        },
        xAxis: {
          type: "value",
          name: "S/ millones",
          nameLocation: "middle",
          nameGap: 25,
          splitNumber: window.innerWidth < 520 ? 4 : 5,
          nameTextStyle: { fontSize: 10.5, color: COLORS.muted },
          axisLabel: { formatter: (v) => fmtNum(v, 0), fontSize: 11, color: COLORS.muted },
          splitLine: { lineStyle: { color: "#EEF0F3" } },
        },
        yAxis: {
          type: "category",
          data: top.map((f) => {
            const t = f.c === "OTR" ? titleCaseEs(f.n) : funcionLabel(f.c, f.n);
            return t.length > 24 ? t.slice(0, 22) + "…" : t;
          }),
          axisLabel: { fontSize: 11, color: COLORS.ink },
          axisLine: { lineStyle: { color: "#D5DAE0" } },
        },
        series: [
          {
            name: "PIM",
            type: "bar",
            barGap: "-60%",
            barMaxWidth: 16,
            itemStyle: { color: COLORS.grayLight, borderRadius: [0, 3, 3, 0] },
            data: top.map((f) => Number(((Number(f.pim) || 0) / 1e6).toFixed(4))),
          },
          {
            name: "Devengado",
            type: "bar",
            barMaxWidth: 12,
            itemStyle: { color: COLORS.red, borderRadius: [0, 3, 3, 0] },
            data: top.map((f) => Number(((Number(f.dev) || 0) / 1e6).toFixed(4))),
          },
        ],
      },
      true
    );
  }

  function renderGastoGenerica(gens, gobName, anio) {
    document.getElementById("gas-chart-gen-title").textContent =
      `Gasto por genérica (inversión frente a corriente) — ${gobName}, ${anio}`;
    if (!gens.length) {
      renderEmptyChart("chart-gas-gen", `Sin datos por genérica en ${anio}`);
      return;
    }
    const totalDev = gens.reduce((s, g) => s + (Number(g.dev) || 0), 0);
    const items = [...gens].reverse();
    const chart = getChart("chart-gas-gen");
    chart.setOption(
      {
        animationDuration: 300,
        grid: { left: 10, right: 56, top: 18, bottom: 42, containLabel: true },
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "shadow" },
          formatter: (params) => {
            const g = items[params[0].dataIndex];
            const share = totalDev > 0 ? (g.dev / totalDev) * 100 : null;
            const codeLbl = String(g.c).startsWith("2.") ? g.c : `2.${g.c}`;
            return [
              `<strong>${escapeHtml(codeLbl)} – ${escapeHtml(genericaLabel(g.c, g.n))}</strong>`,
              `Devengado: ${fmtSolesExact(g.dev)} (${fmtSolesM(g.dev, 2)})`,
              `PIM: ${fmtSolesExact(g.pim)}`,
              `Participación del devengado: ${fmtPct(share, 1)}`,
            ].join("<br/>");
          },
        },
        xAxis: {
          type: "value",
          name: "S/ millones",
          nameLocation: "middle",
          nameGap: 25,
          splitNumber: window.innerWidth < 520 ? 4 : 5,
          nameTextStyle: { fontSize: 10.5, color: COLORS.muted },
          axisLabel: { formatter: (v) => fmtNum(v, 0), fontSize: 11, color: COLORS.muted },
          splitLine: { lineStyle: { color: "#EEF0F3" } },
        },
        yAxis: {
          type: "category",
          data: items.map((g) => {
            const codeLbl = String(g.c).startsWith("2.") ? g.c : `2.${g.c}`;
            const lbl = `${codeLbl} ${genericaLabel(g.c, g.n)}`;
            return lbl.length > 26 ? lbl.slice(0, 24) + "…" : lbl;
          }),
          axisLabel: { fontSize: 11, color: COLORS.ink },
          axisLine: { lineStyle: { color: "#D5DAE0" } },
        },
        series: [
          {
            type: "bar",
            barMaxWidth: 20,
            data: items.map((g) => {
              const isInv = String(g.c) === "2.6" || String(g.c) === "6";
              return {
                value: Number(((Number(g.dev) || 0) / 1e6).toFixed(4)),
                itemStyle: {
                  color: isInv ? COLORS.red : COLORS.grayBar,
                  borderRadius: [0, 3, 3, 0],
                },
              };
            }),
            label: {
              show: true,
              position: "right",
              fontSize: 10.5,
              color: COLORS.ink,
              formatter: (p) => {
                const g = items[p.dataIndex];
                const share = totalDev > 0 ? (g.dev / totalDev) * 100 : 0;
                return `${fmtNum(share, 1)} %`;
              },
            },
          },
        ],
      },
      true
    );
  }

  function renderGastoRubro(rubros, gobName, anio) {
    document.getElementById("gas-chart-rubro-title").textContent =
      `Gasto por rubro de financiamiento — ${gobName}, ${anio}`;
    if (!rubros.length) {
      renderEmptyChart("chart-gas-rubro", `Sin datos por rubro en ${anio}`);
      return;
    }
    const totalDev = rubros.reduce((s, r) => s + (Number(r.dev) || 0), 0);
    const items = rubros.slice(0, 8).reverse();
    const chart = getChart("chart-gas-rubro");
    chart.setOption(
      {
        animationDuration: 300,
        grid: { left: 10, right: 56, top: 18, bottom: 42, containLabel: true },
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "shadow" },
          formatter: (params) => {
            const r = items[params[0].dataIndex];
            const share = totalDev > 0 ? (r.dev / totalDev) * 100 : null;
            const fullName = r.r18 ? RUBRO18_OFICIAL : `Rubro ${r.rc}: ${rubroLabel(r.rc, r.rn)}`;
            return [
              `<strong>${escapeHtml(fullName)}</strong>`,
              `Fuente: ${escapeHtml(fuenteLabel(r.fc, r.fn))}`,
              `Devengado: ${fmtSolesExact(r.dev)} (${fmtSolesM(r.dev, 2)})`,
              `PIM: ${fmtSolesExact(r.pim)}`,
              `Participación: ${fmtPct(share, 1)}`,
            ].join("<br/>");
          },
        },
        xAxis: {
          type: "value",
          name: "S/ millones",
          nameLocation: "middle",
          nameGap: 25,
          splitNumber: window.innerWidth < 520 ? 4 : 5,
          nameTextStyle: { fontSize: 10.5, color: COLORS.muted },
          axisLabel: { formatter: (v) => fmtNum(v, 0), fontSize: 11, color: COLORS.muted },
          splitLine: { lineStyle: { color: "#EEF0F3" } },
        },
        yAxis: {
          type: "category",
          data: items.map((r) => {
            if (r.r18) return "Rubro 18 (Canon, reg.…)";
            const lbl = `Rubro ${r.rc}: ${rubroLabel(r.rc, r.rn)}`;
            return lbl.length > 26 ? lbl.slice(0, 24) + "…" : lbl;
          }),
          axisLabel: { fontSize: 11, color: COLORS.ink },
          axisLine: { lineStyle: { color: "#D5DAE0" } },
        },
        series: [
          {
            type: "bar",
            barMaxWidth: 20,
            data: items.map((r) => ({
              value: Number(((Number(r.dev) || 0) / 1e6).toFixed(4)),
              itemStyle: {
                color: r.r18 ? COLORS.red : COLORS.grayBar,
                borderRadius: [0, 3, 3, 0],
              },
            })),
            label: {
              show: true,
              position: "right",
              fontSize: 10.5,
              color: COLORS.ink,
              formatter: (p) => {
                const r = items[p.dataIndex];
                const share = totalDev > 0 ? (r.dev / totalDev) * 100 : 0;
                return `${fmtNum(share, 1)} %`;
              },
            },
          },
        ],
      },
      true
    );
  }

  function renderGastoCanonTransf(transfs, gobName, anio) {
    document.getElementById("gas-chart-canon-title").textContent =
      `Canon, regalías y FOCAM (transferencias acreditadas) — ${gobName}, ${anio}`;

    const canonOnly = transfs
      .filter((t) => t.crf && Number(t.ma) > 0)
      .sort((a, b) => (Number(b.ma) || 0) - (Number(a.ma) || 0));
    const otrosSum = transfs
      .filter((t) => !t.crf)
      .reduce((s, t) => s + (Number(t.ma) || 0), 0);

    const noteEl = document.getElementById("gas-canon-note");
    const totCanon = canonOnly.reduce((s, t) => s + (Number(t.ma) || 0), 0);
    noteEl.textContent =
      otrosSum > 0
        ? `Unidad: S/ millones (soles corrientes). Total canon, regalías y FOCAM: ${fmtSolesM(totCanon, 2)}. Excluidos del indicador (otros Rubro 18: participaciones, fondos, Plan de Incentivos, renta de aduanas): ${fmtSolesM(otrosSum, 2)}.`
        : `Unidad: S/ millones (soles corrientes). Total canon, regalías y FOCAM: ${fmtSolesM(totCanon, 2)}.`;

    if (!canonOnly.length) {
      renderEmptyChart(
        "chart-gas-canon",
        `Sin transferencias acreditadas de canon, regalías o FOCAM en ${anio}`
      );
      return;
    }

    const items = [...canonOnly].reverse();
    const chart = getChart("chart-gas-canon");
    chart.setOption(
      {
        animationDuration: 300,
        grid: { left: 10, right: 72, top: 18, bottom: 42, containLabel: true },
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "shadow" },
          formatter: (params) => {
            const t = items[params[0].dataIndex];
            const share = totCanon > 0 ? (t.ma / totCanon) * 100 : null;
            return [
              `<strong>${escapeHtml(t.cn)}</strong> (Cód. ${escapeHtml(t.rc)})`,
              `Monto acreditado: <strong>${fmtSolesExact(t.ma)}</strong> (${fmtSolesM(t.ma, 2)})`,
              `Participación del indicador: ${fmtPct(share, 1)}`,
            ].join("<br/>");
          },
        },
        xAxis: {
          type: "value",
          name: "S/ millones",
          nameLocation: "middle",
          nameGap: 25,
          splitNumber: window.innerWidth < 520 ? 4 : 5,
          nameTextStyle: { fontSize: 10.5, color: COLORS.muted },
          axisLabel: { formatter: (v) => fmtNum(v, 1), fontSize: 11, color: COLORS.muted },
          splitLine: { lineStyle: { color: "#EEF0F3" } },
        },
        yAxis: {
          type: "category",
          data: items.map((t) => (t.cn.length > 28 ? t.cn.slice(0, 26) + "…" : t.cn)),
          axisLabel: { fontSize: 11, color: COLORS.ink },
          axisLine: { lineStyle: { color: "#D5DAE0" } },
        },
        series: [
          {
            type: "bar",
            barMaxWidth: 22,
            data: items.map((t) => ({
              value: Number(((Number(t.ma) || 0) / 1e6).toFixed(4)),
              itemStyle: {
                color: COLORS.conceptPalette[t.cn] || COLORS.conceptPalette[t.cg] || COLORS.red,
                borderRadius: [0, 3, 3, 0],
              },
            })),
            label: {
              show: true,
              position: "right",
              fontSize: 10.5,
              color: COLORS.ink,
              formatter: (p) => fmtSolesM(items[p.dataIndex].ma, 2),
            },
          },
        ],
      },
      true
    );
  }

  // --------------------------------------------------------------------------
  // PESTAÑA 4: TERRITORIO (Mapa GeoJSON + Tabla ordenable/buscable + CSV)
  // --------------------------------------------------------------------------
  const TER_INDICATORS = {
    avance_pct: {
      label: "Avance de ejecución (% del PIM)",
      unit: "%",
      mode: "fixed_avance",
      fmt: (v) => fmtPct(v, 1),
      fmtExact: (v) => fmtPct(v, 2),
    },
    gasto_per_capita: {
      label: "Gasto per cápita (S/ por habitante)",
      unit: "S/ por habitante",
      mode: "quantiles",
      fmt: (v) => fmtPerCapita(v),
      fmtExact: (v) => (isNum(v) ? `S/ ${fmtNum(v, 2)} / hab.` : "Sin dato"),
    },
    participacion_inversion_pct: {
      label: "Participación de inversión – Genérica 2.6 (%)",
      unit: "%",
      mode: "fixed_20",
      fmt: (v) => fmtPct(v, 1),
      fmtExact: (v) => fmtPct(v, 2),
    },
    peso_rubro18_pct: {
      label: "Peso del Rubro 18 en el devengado (%)",
      unit: "%",
      mode: "fixed_20",
      fmt: (v) => fmtPct(v, 1),
      fmtExact: (v) => fmtPct(v, 2),
    },
    canon_regalias_focam_acreditado: {
      label: "Canon, regalías y FOCAM – transferencias (S/ millones)",
      unit: "S/ millones",
      mode: "quantiles_millions",
      fmt: (v) => fmtSolesM(v, 2),
      fmtExact: (v) => fmtSolesExact(v),
    },
  };

  function buildMapPieces(indicatorKey, numericValues) {
    const spec = TER_INDICATORS[indicatorKey];
    const pal = COLORS.mapScale;
    if (spec.mode === "fixed_avance") {
      return {
        desc: "Cortes fijos documentados (%): <50, 50–65, 65–75, 75–85 y >85.",
        pieces: [
          { lt: 50, label: "< 50 %", color: pal[0] },
          { gte: 50, lt: 65, label: "50 – 65 %", color: pal[1] },
          { gte: 65, lt: 75, label: "65 – 75 %", color: pal[2] },
          { gte: 75, lt: 85, label: "75 – 85 %", color: pal[3] },
          { gte: 85, label: "≥ 85 %", color: pal[4] },
        ],
      };
    }
    if (spec.mode === "fixed_20") {
      return {
        desc: "Cortes fijos documentados en tramos de 20 puntos porcentuales.",
        pieces: [
          { lt: 20, label: "< 20 %", color: pal[0] },
          { gte: 20, lt: 40, label: "20 – 40 %", color: pal[1] },
          { gte: 40, lt: 60, label: "40 – 60 %", color: pal[2] },
          { gte: 60, lt: 80, label: "60 – 80 %", color: pal[3] },
          { gte: 80, label: "≥ 80 %", color: pal[4] },
        ],
      };
    }

    // Quintiles sobre valores válidos
    const vals = numericValues
      .filter((v) => isNum(v))
      .map((v) => (spec.mode === "quantiles_millions" ? Number(v) / 1e6 : Number(v)))
      .sort((a, b) => a - b);

    if (vals.length < 5) {
      return {
        desc: "Sin suficientes datos válidos para clasificar por quintiles en este año.",
        pieces: [{ gte: 0, label: "Con dato", color: pal[2] }],
      };
    }
    const q = (p) => vals[Math.min(vals.length - 1, Math.floor(p * vals.length))];
    const rawBreaks = [q(0.2), q(0.4), q(0.6), q(0.8)];
    const dec = spec.mode === "quantiles_millions" ? 1 : 0;
    const suffix = spec.mode === "quantiles_millions" ? " M" : "";
    const prefix = "S/ ";

    // Evitar cortes duplicados si hay muchos ceros
    const uniqueBreaks = [];
    for (const b of rawBreaks) {
      const r = Number(b.toFixed(dec === 0 ? 0 : 2));
      if (!uniqueBreaks.length || r > uniqueBreaks[uniqueBreaks.length - 1]) {
        uniqueBreaks.push(r);
      }
    }
    const pieces = [];
    let prev = null;
    for (let i = 0; i < uniqueBreaks.length; i++) {
      const curr = uniqueBreaks[i];
      if (prev === null) {
        pieces.push({
          lt: curr,
          label: `< ${prefix}${fmtNum(curr, dec)}${suffix}`,
          color: pal[0],
        });
      } else {
        pieces.push({
          gte: prev,
          lt: curr,
          label: `${prefix}${fmtNum(prev, dec)} – ${fmtNum(curr, dec)}${suffix}`,
          color: pal[Math.min(i, pal.length - 2)],
        });
      }
      prev = curr;
    }
    if (prev !== null) {
      pieces.push({
        gte: prev,
        label: `≥ ${prefix}${fmtNum(prev, dec)}${suffix}`,
        color: pal[pal.length - 1],
      });
    }
    return {
      desc: `Clasificación por quintiles (${pieces.length} tramos) sobre distritos con dato válido.`,
      pieces,
    };
  }

  async function renderTerritorio() {
    const depCode = document.getElementById("ter-region").value;
    const anio = Number(document.getElementById("ter-anio").value);
    const indKey = document.getElementById("ter-indicador").value;
    const slug = REGION_SLUG[depCode];
    const spec = TER_INDICATORS[indKey];

    const [regRes, gj] = await Promise.all([
      loadRegionResumen(depCode),
      loadGeo(depCode),
    ]);

    const resByGob = new Map();
    for (const r of regRes.resumen) {
      if (Number(r.anio) === anio && r.nivel === "M") {
        resByGob.set(r.gob_id, r);
      }
    }

    const munisCat = state.catalogo.gobiernos.filter(
      (g) => String(g.dep_code).padStart(2, "0") === depCode && g.nivel === "M"
    );

    // Poblar filtro de provincia si cambió región
    const provFilter = document.getElementById("ter-prov-filter");
    if (provFilter.dataset.dep !== depCode) {
      provFilter.dataset.dep = depCode;
      const provs = [...new Set(munisCat.map((m) => m.provincia))].sort((a, b) =>
        a.localeCompare(b, "es")
      );
      provFilter.innerHTML = `<option value="">Todas (${provs.length})</option>`;
      for (const p of provs) {
        const opt = document.createElement("option");
        opt.value = p;
        opt.textContent = provLabel(p);
        provFilter.appendChild(opt);
      }
    }

    // Combinar catálogo (116 / 43 distritos) con resumen del año seleccionado
    const combined = munisCat.map((cat) => {
      const r = resByGob.get(cat.gob_id) || null;
      return {
        gob_id: cat.gob_id,
        ubigeo: String(cat.ubigeo_inei).padStart(6, "0"),
        distrito: distLabel(cat.ubigeo_inei, cat.distrito),
        nombre_normalizado: gobDisplayName(cat),
        tipo_gobierno: cat.tipo_gobierno,
        provincia: cat.provincia,
        provincia_label: provLabel(cat.provincia),
        primer_anio: Number(cat.primer_anio),
        nota: cat.nota || "",
        existsInYear: Boolean(r),
        pim: r && isNum(r.pim) ? Number(r.pim) : null,
        devengado: r && isNum(r.devengado) ? Number(r.devengado) : null,
        avance_pct: r && isNum(r.avance_pct) ? Number(r.avance_pct) : null,
        gasto_per_capita: r && isNum(r.gasto_per_capita) ? Number(r.gasto_per_capita) : null,
        participacion_inversion_pct:
          r && isNum(r.participacion_inversion_pct)
            ? Number(r.participacion_inversion_pct)
            : null,
        peso_rubro18_pct:
          r && isNum(r.peso_rubro18_pct) ? Number(r.peso_rubro18_pct) : null,
        canon_regalias_focam_acreditado:
          r && isNum(r.canon_regalias_focam_acreditado)
            ? Number(r.canon_regalias_focam_acreditado)
            : null,
        poblacion: r && isNum(r.poblacion) ? Number(r.poblacion) : null,
      };
    });
    state.territoryRows = combined;

    // Aviso de casos borde (sin dato per cápita 2012-2017 o distritos no creados aún)
    const missingCount = combined.filter((r) => !isNum(r[indKey])).length;
    const notice = document.getElementById("ter-notice");
    if (indKey === "gasto_per_capita" && anio <= 2017) {
      notice.textContent = `Sin dato de población distrital INEI en ${anio} (la serie oficial distrital cubre 2018–2026). Todos los distritos aparecen en gris rayado («Sin dato») sin interpolación.`;
      notice.classList.remove("hidden");
    } else if (missingCount > 0) {
      notice.textContent = `${missingCount} de ${combined.length} distritos presentan «Sin dato» en ${anio} (distritos creados después de ${anio} o con PIM igual a cero).`;
      notice.classList.remove("hidden");
    } else {
      notice.classList.add("hidden");
    }

    // Construir cortes y serie del mapa
    const numericValues = combined.map((r) => r[indKey]).filter((v) => isNum(v));
    const { desc, pieces } = buildMapPieces(indKey, numericValues);

    document.getElementById("ter-map-title").textContent =
      `${spec.label} — Distritos de ${depLabel(depCode)}, ${anio}`;
    document.getElementById("ter-map-subtitle").textContent =
      `Unidad: ${spec.unit}. ${desc}` +
      (indKey === "peso_rubro18_pct" ? ` ${RUBRO18_OFICIAL}.` : "");

    const byUbigeo = new Map(combined.map((r) => [r.ubigeo, r]));
    const mapData = (gj.features || []).map((f) => {
      const ub = String(f.properties.ubigeo).padStart(6, "0");
      const rec = byUbigeo.get(ub);
      const rawVal = rec ? rec[indKey] : null;
      const plotVal = isNum(rawVal)
        ? spec.mode === "quantiles_millions"
          ? Number((Number(rawVal) / 1e6).toFixed(4))
          : Number(rawVal)
        : null;

      if (plotVal === null) {
        return {
          name: ub,
          value: NaN,
          rec,
          itemStyle: {
            areaColor: COLORS.noDataBg,
            decal: {
              symbol: "rect",
              dashArrayX: [1, 0],
              dashArrayY: [2, 4],
              rotation: Math.PI / 4,
              color: COLORS.noDataHatch,
            },
          },
        };
      }
      return { name: ub, value: plotVal, rec };
    });

    const chart = getChart("chart-ter-map");
    chart.off("click");
    chart.setOption(
      {
        animationDurationUpdate: 250,
        tooltip: {
          trigger: "item",
          formatter: (p) => {
            const rec = p.data && p.data.rec;
            if (!rec) return `<strong>Ubigeo ${escapeHtml(p.name)}</strong><br/>Sin dato`;
            const statusLine = !rec.existsInYear
              ? `<span style="color:#B92622">Sin registro SIAF en ${anio} (primer año: ${rec.primer_anio})</span>`
              : `<strong>${escapeHtml(spec.label)}:</strong> ${escapeHtml(spec.fmtExact(rec[indKey]))}`;
            return [
              `<strong>${escapeHtml(rec.nombre_normalizado)}</strong> (${escapeHtml(rec.tipo_gobierno)})`,
              `Provincia: ${escapeHtml(rec.provincia_label)} · Ubigeo ${escapeHtml(rec.ubigeo)}`,
              statusLine,
              `PIM: ${fmtSolesM(rec.pim, 2)} | Devengado: ${fmtSolesM(rec.devengado, 2)}`,
              `Avance: ${fmtPct(rec.avance_pct, 1)} | Per cápita: ${fmtPerCapita(rec.gasto_per_capita)}`,
              `<span style="color:#5A626E;font-size:11px">Clic en el distrito para ver desagregación en pestaña 3</span>`,
            ].join("<br/>");
          },
        },
        visualMap: {
          type: "piecewise",
          left: 10,
          bottom: 10,
          orient: "vertical",
          itemWidth: 14,
          itemHeight: 11,
          itemGap: 4,
          backgroundColor: "rgba(255,255,255,0.92)",
          borderColor: "#DFE3E8",
          borderWidth: 1,
          padding: [8, 10],
          textStyle: { fontSize: 11, color: COLORS.ink },
          pieces,
        },
        series: [
          {
            type: "map",
            map: `mapa_${slug}`,
            nameProperty: "ubigeo",
            roam: true,
            zoom: 1.08,
            emphasis: {
              label: { show: false },
              itemStyle: { areaColor: COLORS.red, borderColor: COLORS.ink, borderWidth: 1.2 },
            },
            select: { disabled: true },
            itemStyle: {
              borderColor: "#FFFFFF",
              borderWidth: 0.7,
            },
            data: mapData,
          },
        ],
      },
      true
    );

    chart.on("click", (params) => {
      const rec = params.data && params.data.rec;
      if (rec) {
        openGovernmentInTab2(depCode, rec.provincia, rec.gob_id, anio);
      }
    });

    renderTerritoryTable();

    document.getElementById("btn-csv-territorio").onclick = () => {
      const filtered = getFilteredTerritoryRows();
      downloadCsv(
        `territorio_${slug}_${anio}.csv`,
        [
          "anio",
          "ubigeo",
          "gob_id",
          "municipalidad",
          "tipo",
          "provincia",
          "pim_soles",
          "devengado_soles",
          "avance_pct",
          "poblacion_inei",
          "gasto_per_capita_soles",
          "inversion_pct",
          "peso_rubro18_pct",
          "canon_regalias_focam_acreditado_soles",
        ],
        filtered.map((r) => [
          anio,
          r.ubigeo,
          r.gob_id,
          r.nombre_normalizado,
          r.tipo_gobierno,
          r.provincia_label,
          r.pim !== null ? r.pim.toFixed(2) : "",
          r.devengado !== null ? r.devengado.toFixed(2) : "",
          r.avance_pct !== null ? r.avance_pct.toFixed(2) : "",
          r.poblacion !== null ? r.poblacion : "",
          r.gasto_per_capita !== null ? r.gasto_per_capita.toFixed(2) : "",
          r.participacion_inversion_pct !== null ? r.participacion_inversion_pct.toFixed(2) : "",
          r.peso_rubro18_pct !== null ? r.peso_rubro18_pct.toFixed(2) : "",
          r.canon_regalias_focam_acreditado !== null ? r.canon_regalias_focam_acreditado.toFixed(2) : "",
        ])
      );
    };
  }

  function getFilteredTerritoryRows() {
    const q = stripAccents((document.getElementById("ter-search").value || "").trim());
    const prov = document.getElementById("ter-prov-filter").value;
    const { key, dir } = state.territorySort;

    let rows = state.territoryRows.filter((r) => {
      if (prov && r.provincia !== prov) return false;
      if (q) {
        const hay = stripAccents(`${r.nombre_normalizado} ${r.distrito} ${r.provincia_label} ${r.ubigeo}`);
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    rows.sort((a, b) => {
      const va = a[key];
      const vb = b[key];
      const nullA = va === null || va === undefined || va === "";
      const nullB = vb === null || vb === undefined || vb === "";
      if (nullA && nullB) return 0;
      if (nullA) return 1;
      if (nullB) return -1;
      let cmp = 0;
      if (typeof va === "number" && typeof vb === "number") {
        cmp = va - vb;
      } else {
        cmp = String(va).localeCompare(String(vb), "es");
      }
      return dir === "asc" ? cmp : -cmp;
    });
    return rows;
  }

  function renderTerritoryTable() {
    const depCode = document.getElementById("ter-region").value;
    const anio = Number(document.getElementById("ter-anio").value);
    const rows = getFilteredTerritoryRows();

    document.getElementById("ter-table-count").textContent =
      `Mostrando ${rows.length} de ${state.territoryRows.length} municipalidades`;

    // Actualizar indicadores visuales de orden
    for (const th of document.querySelectorAll("#ter-table thead th")) {
      th.classList.remove("sort-asc", "sort-desc");
      if (th.dataset.sort === state.territorySort.key) {
        th.classList.add(state.territorySort.dir === "asc" ? "sort-asc" : "sort-desc");
      }
    }

    const fmtCell = (val, fn) =>
      isNum(val) ? escapeHtml(fn(val)) : `<span class="sin-dato">Sin dato</span>`;

    const tbody = document.getElementById("ter-tbody");
    tbody.innerHTML = rows
      .map(
        (r) => `
      <tr class="clickable" data-gob="${escapeHtml(r.gob_id)}" data-prov="${escapeHtml(r.provincia)}">
        <td title="${escapeHtml(r.nombre_normalizado)}">${escapeHtml(r.nombre_normalizado)}</td>
        <td><span class="pill-tipo${r.tipo_gobierno === "MP" ? " mp" : ""}">${escapeHtml(r.tipo_gobierno)}</span></td>
        <td>${escapeHtml(r.provincia_label)}</td>
        <td class="num">${fmtCell(r.pim, (v) => fmtSolesMPlain(v, 1))}</td>
        <td class="num">${fmtCell(r.devengado, (v) => fmtSolesMPlain(v, 1))}</td>
        <td class="num">${fmtCell(r.avance_pct, (v) => fmtPct(v, 1))}</td>
        <td class="num">${fmtCell(r.gasto_per_capita, (v) => fmtNum(v, 0))}</td>
        <td class="num">${fmtCell(r.participacion_inversion_pct, (v) => fmtPct(v, 1))}</td>
        <td class="num">${fmtCell(r.peso_rubro18_pct, (v) => fmtPct(v, 1))}</td>
        <td class="num">${fmtCell(r.canon_regalias_focam_acreditado, (v) => fmtSolesMPlain(v, 2))}</td>
      </tr>`
      )
      .join("");

    for (const tr of tbody.querySelectorAll("tr.clickable")) {
      tr.addEventListener("click", () => {
        openGovernmentInTab2(depCode, tr.dataset.prov, tr.dataset.gob, anio);
      });
    }
  }

  function openGovernmentInTab2(depCode, provincia, gobId, anio) {
    document.getElementById("gas-region").value = depCode;
    populateGasProvincias(depCode);
    document.getElementById("gas-provincia").value = provincia;
    populateGasGobiernos(depCode, provincia, gobId);
    document.getElementById("gas-anio").value = String(anio);
    switchTab("gasto");
  }

  // --------------------------------------------------------------------------
  // PESTAÑA 5: COMPARACIÓN
  // --------------------------------------------------------------------------
  const CMP_INDICATORS = {
    avance_pct: { label: "Avance de ejecución (% del PIM)", unit: "%", scaleM: false, dec: 1, suffix: " %" },
    gasto_per_capita: { label: "Gasto per cápita (S/ por habitante)", unit: "S/ por habitante", scaleM: false, dec: 0, prefix: "S/ " },
    participacion_inversion_pct: { label: "Participación de inversión – Genérica 2.6 (%)", unit: "%", scaleM: false, dec: 1, suffix: " %" },
    canon_regalias_focam_acreditado: { label: "Canon, regalías y FOCAM – transferencias acreditadas (S/ millones)", unit: "S/ millones", scaleM: true, dec: 1, prefix: "S/ ", suffix: " M" },
    peso_rubro18_pct: { label: "Peso del Rubro 18 en el devengado (%)", unit: "%", scaleM: false, dec: 1, suffix: " %" },
  };

  function renderComparacion() {
    const nivel = document.getElementById("cmp-nivel").value;
    const anio = Number(document.getElementById("cmp-anio").value);
    const indKey = document.getElementById("cmp-indicador").value;
    const ind = CMP_INDICATORS[indKey];
    const nivelTxt =
      nivel === "R" ? "Gobiernos Regionales" : "Agregado municipal departamental";

    document.getElementById("cmp-chart-rank-title").textContent =
      `${ind.label} — ${nivelTxt}, ${anio}`;
    document.getElementById("cmp-chart-rank-unit").textContent =
      `Unidad: ${ind.unit}. Barras rojas: Cusco e Ica. Barras grises: 10 departamentos comparadores.` +
      (indKey === "peso_rubro18_pct" ? ` ${RUBRO18_OFICIAL}.` : "");

    const compSet = new Set(["08", "11", ...getComparatorDepCodes()]);
    const rows = state.resumenNacional.gobiernos_agregados
      .filter(
        (r) =>
          Number(r.anio) === anio &&
          r.nivel === nivel &&
          !r.es_regimen_especial &&
          compSet.has(String(r.dep_code).padStart(2, "0"))
      )
      .sort((a, b) => (Number(a[indKey]) || -1) - (Number(b[indKey]) || -1));

    const promNac = getPromNacional(anio, nivel === "R" ? "R" : "M");

    // Líneas de referencia nacional según indicador
    const markLines = [];
    let nacVal = null;
    let nacMed = null;
    if (promNac) {
      if (indKey === "avance_pct") {
        nacVal = promNac.avance_ponderado_pct;
        nacMed = promNac.avance_mediana_pct;
      } else if (indKey === "gasto_per_capita") {
        nacVal = promNac.gasto_per_capita;
      } else if (indKey === "participacion_inversion_pct") {
        nacVal = promNac.participacion_inversion_pct;
      } else if (indKey === "peso_rubro18_pct") {
        nacVal = promNac.peso_rubro18_pct;
      }
    }
    if (isNum(nacVal)) {
      markLines.push({
        xAxis: Number(nacVal),
        lineStyle: { color: COLORS.ink, type: "dashed", width: 1.8 },
        label: {
          show: true,
          position: "end",
          distance: 4,
          formatter: `Prom. nac. ${ind.prefix || ""}${fmtNum(nacVal, ind.dec)}${ind.suffix || ""}`,
          color: COLORS.ink,
          fontSize: 10.5,
          fontWeight: 600,
        },
      });
    }
    if (isNum(nacMed)) {
      markLines.push({
        xAxis: Number(nacMed),
        lineStyle: { color: COLORS.muted, type: "dotted", width: 1.6 },
        label: { show: false },
      });
    }

    const refNotes = [];
    if (isNum(nacVal)) refNotes.push(`Promedio nacional: ${ind.prefix || ""}${fmtNum(nacVal, ind.dec)}${ind.suffix || ""}`);
    if (isNum(nacMed)) refNotes.push(`Mediana nacional: ${fmtPct(nacMed, 1)}`);
    document.getElementById("cmp-chart-rank-unit").textContent =
      `Unidad: ${ind.unit}. Rojo: Cusco e Ica; gris: 10 comparadores.` +
      (refNotes.length ? ` ${refNotes.join(" · ")}.` : "") +
      (indKey === "peso_rubro18_pct" ? ` ${RUBRO18_OFICIAL}.` : "");

    const chart = getChart("chart-cmp-rank");
    chart.setOption(
      {
        animationDuration: 350,
        grid: { left: 10, right: 66, top: 28, bottom: 42, containLabel: true },
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "shadow" },
          formatter: (params) => {
            const r = params[0].data.raw;
            return [
              `<strong>${escapeHtml(depLabel(r.dep_code, r.departamento))} – ${nivelTxt} (${anio})</strong>`,
              `PIM: ${fmtSolesExact(r.pim)} (${fmtSolesM(r.pim, 1)})`,
              `Devengado: ${fmtSolesExact(r.devengado)} (${fmtSolesM(r.devengado, 1)})`,
              `Avance: ${fmtPct(r.avance_pct, 2)}`,
              `Gasto per cápita: ${fmtPerCapita(r.gasto_per_capita)}`,
              `Inversión (Gen. 2.6): ${fmtPct(r.participacion_inversion_pct, 1)}`,
              `Rubro 18 en gasto: ${fmtPct(r.peso_rubro18_pct, 1)}`,
              `Canon, regalías y FOCAM (transf.): ${fmtSolesM(r.canon_regalias_focam_acreditado, 2)}`,
            ].join("<br/>");
          },
        },
        xAxis: {
          type: "value",
          min: 0,
          max: indKey === "avance_pct" ? 100 : undefined,
          name: ind.unit,
          nameLocation: "middle",
          nameGap: 25,
          splitNumber: window.innerWidth < 520 ? 4 : 5,
          nameTextStyle: { fontSize: 10.5, color: COLORS.muted },
          axisLabel: { formatter: (v) => fmtNum(v, 0), fontSize: 11, color: COLORS.muted },
          splitLine: { lineStyle: { color: "#EEF0F3" } },
        },
        yAxis: {
          type: "category",
          data: rows.map((r) => depLabel(r.dep_code, r.departamento)),
          axisLine: { lineStyle: { color: "#D5DAE0" } },
          axisLabel: {
            fontSize: 11.5,
            color: COLORS.ink,
            formatter: (name) => (name === "Cusco" || name === "Ica" ? `{focal|${name}}` : name),
            rich: { focal: { fontWeight: 700, color: COLORS.redDark } },
          },
        },
        series: [
          {
            type: "bar",
            barMaxWidth: 20,
            data: rows.map((r) => {
              const code = String(r.dep_code).padStart(2, "0");
              const raw = r[indKey];
              const plotVal = isNum(raw)
                ? ind.scaleM
                  ? Number((Number(raw) / 1e6).toFixed(4))
                  : Number(raw)
                : null;
              return {
                value: plotVal,
                itemStyle: {
                  color: code === "08" ? COLORS.red : code === "11" ? COLORS.redDark : COLORS.grayBar,
                  borderRadius: [0, 3, 3, 0],
                },
                raw: r,
              };
            }),
            label: {
              show: true,
              position: "right",
              fontSize: 10.5,
              color: COLORS.ink,
              formatter: (p) =>
                isNum(p.value)
                  ? `${ind.prefix || ""}${fmtNum(p.value, ind.dec)}${ind.suffix || ""}`
                  : "Sin dato",
            },
            markLine: { symbol: ["none", "none"], silent: true, data: markLines },
          },
        ],
      },
      true
    );

    const sortedDesc = [...rows].reverse();
    document.getElementById("btn-csv-comparacion").onclick = () => {
      const csvRows = sortedDesc.map((r) => [
        anio,
        nivelTxt,
        depLabel(r.dep_code, r.departamento),
        r.es_focal ? "Focal" : "Comparador",
        r.pim,
        r.devengado,
        r.avance_pct,
        r.gasto_per_capita,
        r.participacion_inversion_pct,
        r.peso_rubro18_pct,
        r.canon_regalias_focam_acreditado,
      ]);
      downloadCsv(
        `comparacion_${nivel.toLowerCase()}_${anio}.csv`,
        [
          "anio",
          "nivel",
          "departamento",
          "grupo",
          "pim_soles",
          "devengado_soles",
          "avance_pct",
          "gasto_per_capita_soles",
          "inversion_pct",
          "peso_rubro18_pct",
          "canon_regalias_focam_acreditado_soles",
        ],
        csvRows
      );
    };
  }

  // --------------------------------------------------------------------------
  // PESTAÑA 2: TENDENCIA 2012-2026 (solo la región elegida en el mapa del Resumen)
  // --------------------------------------------------------------------------
  const TEN_REGION_NOMBRE = { "08": "Cusco", "11": "Ica" };

  // Ámbito: solo Cusco o Ica (gobierno regional); sincronizado con el mapa del Resumen
  function populateTenAmbitos(depCode) {
    const sel = document.getElementById("ten-ambito");
    if (!sel.options.length) {
      sel.replaceChildren(
        ...["08", "11"].map((dep) => new Option(TEN_REGION_NOMBRE[dep], dep))
      );
    }
    sel.value = depCode;
  }

  function populateTenMunis(depCode) {
    const sel = document.getElementById("ten-muni");
    sel.innerHTML = "";
    const munis = state.catalogo.gobiernos
      .filter((g) => String(g.dep_code).padStart(2, "0") === depCode && g.nivel === "M")
      .sort((a, b) => gobDisplayName(a).localeCompare(gobDisplayName(b), "es"));
    for (const m of munis) {
      const opt = document.createElement("option");
      opt.value = m.gob_id;
      opt.textContent = `${gobDisplayName(m)} (${provLabel(m.provincia)})`;
      sel.appendChild(opt);
    }
    // Preseleccionar Megantoni en Cusco o Pisco en Ica si existe para mostrar caso real útil
    const preferred = depCode === "08" ? "M_301884" : "M_300995";
    if ([...sel.options].some((o) => o.value === preferred)) {
      sel.value = preferred;
    }
  }

  async function renderTendencia() {
    const depSel = state.resSelectedDep;
    const tenPlaceholder = document.getElementById("ten-placeholder");
    const tenContent = document.getElementById("ten-content");
    if (!depSel || !RES_REGIONES[depSel]) {
      tenPlaceholder.classList.remove("hidden");
      tenContent.classList.add("hidden");
      return;
    }
    tenPlaceholder.classList.add("hidden");
    tenContent.classList.remove("hidden");
    populateTenAmbitos(depSel);
    const ambito = RES_REGIONES[depSel];
    const moneda = "corriente"; // todo el sitio en soles corrientes
    const muniGroup = document.getElementById("ten-muni-group");
    const years = state.resumenNacional.metadata.anios_disponibles.map(Number);
    const currentYear = Number(state.resumenNacional.metadata.anio_en_curso);
    const cutoffIso = state.resumenNacional.metadata.fecha_corte_ultimo_anio || "";
    const cutoffMatch = cutoffIso.match(/^(\d{4})-(\d{2})-(\d{2})/);
    const cutoffMonth = cutoffMatch ? parseInt(cutoffMatch[2], 10) : 12;
    const cutoffDay = cutoffMatch ? parseInt(cutoffMatch[3], 10) : 31;
    const daysInCutoffMonth = new Date(currentYear, cutoffMonth, 0).getDate();
    const isPartialCutoffMonth = Boolean(cutoffMatch && cutoffDay < daysInCutoffMonth);
    const cutoffShort = cutoffMatch ? `${cutoffMatch[3]}-${cutoffMatch[2]}` : "";

    let gobId = ambito;
    let gobLabel = "";
    let nivelRef = "R";
    let annualRows = [];
    let mensualMap = {};
    let isDistrict = false;
    let metaGob = null;

    if (ambito === "MUNI_08" || ambito === "MUNI_11") {
      const depCode = ambito === "MUNI_08" ? "08" : "11";
      muniGroup.classList.remove("hidden");
      if (muniGroup.dataset.dep !== depCode) {
        muniGroup.dataset.dep = depCode;
        populateTenMunis(depCode);
      }
      gobId = document.getElementById("ten-muni").value;
      metaGob = state.catalogoById.get(gobId);
      gobLabel = metaGob ? gobDisplayName(metaGob) : gobId;
      nivelRef = "M";
      isDistrict = true;

      const [regRes, regMens] = await Promise.all([
        loadRegionResumen(depCode),
        loadRegionMensual(depCode),
      ]);
      annualRows = regRes.resumen.filter((r) => r.gob_id === gobId);
      mensualMap = (regMens.series && regMens.series[gobId]) || {};
    } else {
      muniGroup.classList.add("hidden");
      const labels = {
        GR_446: "GR Cusco",
        MDEP_08: "Municipalidades de Cusco (agregado)",
        GR_449: "GR Ica",
        MDEP_11: "Municipalidades de Ica (agregado)",
      };
      gobLabel = labels[ambito] || ambito;
      nivelRef = ambito.startsWith("GR_") ? "R" : "M";
      annualRows = state.resumenNacional.gobiernos_agregados.filter(
        (r) => r.gob_id === gobId
      );
      const tenAgg = await loadTendenciaAgregada();
      mensualMap = (tenAgg.series && tenAgg.series[gobId]) || {};
    }

    const byYear = new Map(annualRows.map((r) => [Number(r.anio), r]));

    // Aviso de casos borde (huecos 2012-2017 o creación post-2012)
    const notice = document.getElementById("ten-notice");
    const notes = [];
    if (isDistrict) {
      if (metaGob && Number(metaGob.primer_anio) > years[0]) {
        notes.push(
          `${gobLabel} registra datos SIAF desde ${metaGob.primer_anio} (distrito creado después de 2012); los años anteriores aparecen vacíos.`
        );
      }
    }
    if (notes.length) {
      notice.textContent = notes.join(" ");
      notice.classList.remove("hidden");
    } else {
      notice.classList.add("hidden");
    }

    const monedaLabel =
      moneda === "constante" ? "soles constantes de 2025" : "soles corrientes";

    // Año en curso incompleto (va al día): se rotula «al dd-mm» en el eje y su punto va
    // hueco, para no leerlo como un año completo junto a los anteriores.
    const yearPartial = cutoffMonth < 12 || isPartialCutoffMonth;
    const periodoCorto = `al ${cutoffShort}`;
    const isPartialYear = (y) => yearPartial && Number(y) === currentYear;
    const yearAxisLabel = (v) => (isPartialYear(v) ? `${v}\n${periodoCorto}` : String(v));
    const yearTipLabel = (v) => (isPartialYear(v) ? `${v} (${periodoCorto})` : String(v));
    const hollowLast = (arr, color) =>
      arr.map((v, i) =>
        isNum(v) && isPartialYear(years[i])
          ? {
              value: v,
              symbol: "circle",
              symbolSize: 9,
              itemStyle: { color: "#FFFFFF", borderColor: color, borderWidth: 2.5 },
            }
          : v
      );

    // 5A. PIM y devengado anuales (2012-2026)
    document.getElementById("ten-chart-montos-title").textContent =
      `PIM y devengado anuales (2012–2026) — ${gobLabel} (${monedaLabel})`;

    const pimSeries = years.map((y) => {
      const r = byYear.get(y);
      const v = getAmount(r, "pim", moneda);
      return v !== null ? Number((v / 1e6).toFixed(4)) : null;
    });
    const devSeries = years.map((y) => {
      const r = byYear.get(y);
      const v = getAmount(r, "devengado", moneda);
      return v !== null ? Number((v / 1e6).toFixed(4)) : null;
    });

    getChart("chart-ten-montos").setOption(
      {
        animationDuration: 350,
        legend: { top: 0, textStyle: { fontSize: 11.5, color: COLORS.ink } },
        grid: { left: 64, right: 20, top: 34, bottom: yearPartial ? 42 : 28 },
        tooltip: {
          trigger: "axis",
          formatter: (params) => {
            const y = Number(params[0].axisValue);
            const r = byYear.get(y);
            if (!r) return `<strong>${y}</strong><br/>Sin dato (sin registro SIAF)`;
            const pim = getAmount(r, "pim", moneda);
            const dev = getAmount(r, "devengado", moneda);
            return [
              `<strong>${escapeHtml(gobLabel)} (${yearTipLabel(y)})</strong>`,
              `PIM (${monedaLabel}): <strong>${fmtSolesExact(pim)}</strong> (${fmtSolesM(pim, 1)})`,
              `Devengado: <strong>${fmtSolesExact(dev)}</strong> (${fmtSolesM(dev, 1)})`,
              `Avance: ${fmtPct(r.avance_pct, 2)}`,
            ].join("<br/>");
          },
        },
        xAxis: {
          type: "category",
          data: years.map(String),
          axisLabel: { color: COLORS.ink, fontSize: 11, formatter: yearAxisLabel },
          axisLine: { lineStyle: { color: "#D5DAE0" } },
        },
        yAxis: {
          type: "value",
          name: "S/ millones",
          nameTextStyle: { color: COLORS.muted, fontSize: 11 },
          axisLabel: { formatter: (v) => fmtNum(v, 0), color: COLORS.muted, fontSize: 11 },
          splitLine: { lineStyle: { color: "#EEF0F3" } },
        },
        series: [
          {
            name: "PIM",
            type: "line",
            connectNulls: false,
            symbol: "circle",
            symbolSize: 6,
            lineStyle: { color: COLORS.ink, width: 2.2 },
            itemStyle: { color: COLORS.ink },
            data: hollowLast(pimSeries, COLORS.ink),
          },
          {
            name: "Devengado",
            type: "line",
            connectNulls: false,
            symbol: "circle",
            symbolSize: 6,
            lineStyle: { color: COLORS.red, width: 2.6 },
            itemStyle: { color: COLORS.red },
            data: hollowLast(devSeries, COLORS.red),
          },
        ],
      },
      true
    );

    // 5B. Avance anual (%) vs Promedio nacional del mismo nivel (connectNulls: false!)
    document.getElementById("ten-chart-avance-title").textContent =
      `Avance de ejecución anual (% del PIM), 2012–2026 — ${gobLabel}`;
    const avGob = years.map((y) => {
      const r = byYear.get(y);
      return r && isNum(r.avance_pct) ? Number(r.avance_pct) : null;
    });
    const avNac = years.map((y) => {
      const p = getPromNacional(y, nivelRef);
      // Promedio simple (cada gobierno pesa igual), el mismo criterio del Resumen
      return p && isNum(p.avance_promedio_simple_pct) ? Number(p.avance_promedio_simple_pct) : null;
    });

    getChart("chart-ten-avance").setOption(
      {
        animationDuration: 350,
        legend: { top: 0, textStyle: { fontSize: 11.5, color: COLORS.ink } },
        grid: { left: 52, right: 20, top: 34, bottom: yearPartial ? 42 : 28 },
        tooltip: {
          trigger: "axis",
          formatter: (params) => {
            const y = params[0].axisValue;
            const lines = [`<strong>${escapeHtml(yearTipLabel(y))}</strong>`];
            for (const p of params) {
              lines.push(`${p.marker}${escapeHtml(p.seriesName)}: <strong>${fmtPct(p.value, 1)}</strong>`);
            }
            return lines.join("<br/>");
          },
        },
        xAxis: {
          type: "category",
          data: years.map(String),
          axisLabel: { color: COLORS.ink, fontSize: 11, formatter: yearAxisLabel },
          axisLine: { lineStyle: { color: "#D5DAE0" } },
        },
        yAxis: {
          type: "value",
          min: 0,
          max: 100,
          axisLabel: { formatter: (v) => `${v} %`, color: COLORS.muted, fontSize: 11 },
          splitLine: { lineStyle: { color: "#EEF0F3" } },
        },
        series: [
          {
            name: gobLabel,
            type: "line",
            connectNulls: false,
            symbol: "circle",
            symbolSize: 6,
            lineStyle: { color: COLORS.red, width: 2.6 },
            itemStyle: { color: COLORS.red },
            data: hollowLast(avGob, COLORS.red),
          },
          {
            name: nivelRef === "R" ? "Promedio nacional GR" : "Promedio nacional municipal",
            type: "line",
            connectNulls: false,
            symbol: "none",
            lineStyle: { color: COLORS.ink, width: 1.8, type: "dashed" },
            itemStyle: { color: COLORS.ink },
            data: avNac,
          },
        ],
      },
      true
    );

    // 5D. Diferencia mensual (pp) entre el avance acumulado del año en curso y el promedio
    // simple de los cuatro años anteriores en el mismo mes, solo para meses cerrados.
    const prevYears = years.filter((y) => y >= currentYear - 4 && y < currentYear);
    const prevLabel = `${currentYear - 4}–${currentYear - 1}`;
    document.getElementById("ten-chart-mensual-title").textContent =
      `Diferencia del avance acumulado de ${currentYear} frente al promedio ${prevLabel}, por mes — ${gobLabel}`;
    const mensualUnitEl = document.getElementById("ten-chart-mensual-unit");
    if (mensualUnitEl) {
      mensualUnitEl.textContent =
        `Unidad: puntos porcentuales (pp) del avance acumulado (% del PIM anual); promedio simple de ${prevLabel}; solo meses cerrados.` +
        (nivelRef === "R"
          ? " Línea punteada: la misma diferencia para el promedio simple de los 25 GR."
          : "");
    }

    const acumPct = (y) => {
      const r = byYear.get(y);
      const arr = mensualMap[String(y)];
      if (!r || !isNum(r.pim) || Number(r.pim) <= 0 || !arr || !arr.length) return null;
      const pim = Number(r.pim);
      return arr.map((v) => (isNum(v) ? (Number(v) / pim) * 100 : null));
    };
    // Comparación entre años: solo meses cerrados (el mes en curso queda fuera)
    const mesCerrado = getMesCerrado();
    const valorPrevio = (pct, y, idx) => (isNum(pct[idx]) ? pct[idx] : null);
    const curPct = acumPct(currentYear);
    const prevPcts = prevYears.map((y) => ({ y, pct: acumPct(y) })).filter((o) => o.pct);
    const difRows = MESES_CORTOS.map((mes, idx) => {
      const cur = curPct && idx < mesCerrado ? curPct[idx] : null;
      const previos = prevPcts
        .map((o) => ({ y: o.y, v: valorPrevio(o.pct, o.y, idx) }))
        .filter((o) => isNum(o.v));
      if (!isNum(cur) || !previos.length) return { mes, idx, cur: null, prom: null, dif: null, previos };
      const prom = previos.reduce((s, o) => s + o.v, 0) / previos.length;
      return { mes, idx, cur, prom, dif: cur - prom, previos };
    });

    // Referencia nacional (solo GR): la misma diferencia para el promedio simple de los 25 GR,
    // para ver si la mejora del GR es propia o es la tendencia general.
    const avGr = nivelRef === "R" ? await loadAvanceGr() : null;
    const nacPct = (y, idx) => {
      if (!avGr) return null;
      const vals = Object.keys(avGr.series || {})
        .map((g) => {
          const serie = (avGr.series[g] || {})[String(y)];
          const pim = ((avGr.pim || {})[g] || {})[String(y)];
          return serie && isNum(serie[idx]) && isNum(pim) && Number(pim) > 0
            ? (Number(serie[idx]) / Number(pim)) * 100
            : null;
        })
        .filter(isNum);
      return vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : null;
    };
    const nacRows = MESES_CORTOS.map((mes, idx) => {
      if (!avGr || idx >= mesCerrado) return null;
      const cur = nacPct(currentYear, idx);
      const prev = prevYears.map((y) => nacPct(y, idx)).filter(isNum);
      if (!isNum(cur) || !prev.length) return null;
      return cur - prev.reduce((a, b) => a + b, 0) / prev.length;
    });
    const nacLabel = "Promedio nacional (25 GR)";

    // Eje en múltiplos redondos; al menos 0–10 pp (y −5 si hay valores negativos) para no
    // exagerar diferencias pequeñas y leer Cusco e Ica en una escala comparable.
    const difVals = [
      ...difRows.filter((r) => isNum(r.dif)).map((r) => r.dif),
      ...nacRows.filter(isNum),
    ];
    const difRange = difVals.length ? Math.max(...difVals) - Math.min(0, ...difVals) : 0;
    const difStep = difRange > 30 ? 10 : 5;
    const difMax = Math.max(10, Math.ceil(Math.max(0, ...difVals) / difStep) * difStep);
    const difMin = difVals.some((v) => v < 0)
      ? Math.min(-5, Math.floor(Math.min(...difVals) / difStep) * difStep)
      : 0;

    getChart("chart-ten-mensual").setOption(
      {
        animationDuration: 350,
        grid: { left: 56, right: 26, top: avGr ? 36 : 24, bottom: 28 },
        legend: avGr
          ? {
              top: 0,
              data: [gobLabel, nacLabel],
              textStyle: { fontSize: 11.5, color: COLORS.ink },
            }
          : { show: false },
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "shadow" },
          formatter: (params) => {
            const row = difRows[params[0].dataIndex];
            const nac = nacRows[params[0].dataIndex];
            if (!row || !isNum(row.dif)) {
              return `<strong>${escapeHtml(row ? row.mes : "")}</strong><br/>Sin datos`;
            }
            return [
              `<strong>${escapeHtml(row.mes)} — ${escapeHtml(gobLabel)}</strong>`,
              `${currentYear}: ${fmtPct(row.cur, 1)}`,
              `Promedio ${prevLabel}: ${fmtPct(row.prom, 1)}`,
              `<strong>Diferencia: ${fmtPp(row.dif)} pp</strong>`,
              `<span style="color:#5A626E;font-size:11px">${row.previos
                .map((o) => `${o.y}: ${fmtPct(o.v, 1)}`)
                .join(" · ")}</span>`,
              ...(isNum(nac) ? [`${escapeHtml(nacLabel)}: ${fmtPp(nac)} pp`] : []),
            ].join("<br/>");
          },
        },
        xAxis: {
          type: "category",
          data: MESES_CORTOS,
          axisLabel: { color: COLORS.ink, fontSize: 11.5 },
          axisLine: { onZero: false, lineStyle: { color: "#D5DAE0" } },
          axisTick: { show: false },
        },
        yAxis: {
          type: "value",
          min: difMin,
          max: difMax,
          interval: difStep,
          axisLabel: { formatter: (v) => `${fmtNum(v, 0)} pp`, color: COLORS.muted, fontSize: 11 },
          splitLine: { lineStyle: { color: "#EEF0F3" } },
        },
        series: [
          {
            name: gobLabel,
            type: "bar",
            barMaxWidth: 34,
            itemStyle: { color: COLORS.red },
            data: difRows.map((r) =>
              isNum(r.dif)
                ? {
                    value: Number(r.dif.toFixed(4)),
                    itemStyle: {
                      color: r.dif >= 0 ? COLORS.red : COLORS.grayPrev,
                      borderRadius: r.dif >= 0 ? [3, 3, 0, 0] : [0, 0, 3, 3],
                    },
                    // Cifra dentro de la barra (junto a la base) para que la línea nacional
                    // no la cruce; si la barra es muy corta, va fuera.
                    label:
                      r.dif >= 0.8
                        ? { position: "insideBottom", color: "#FFFFFF", fontWeight: 700 }
                        : { position: r.dif >= 0 ? "top" : "bottom", color: COLORS.ink },
                  }
                : null
            ),
            label: {
              show: true,
              fontSize: 11,
              color: COLORS.ink,
              formatter: (p) => {
                const row = difRows[p.dataIndex];
                return row && isNum(row.dif) ? fmtPp(row.dif) : "";
              },
            },
            markLine: {
              silent: true,
              symbol: "none",
              label: { show: false },
              lineStyle: { color: COLORS.ink, width: 1, type: "solid" },
              data: [{ yAxis: 0 }],
            },
          },
          {
            name: nacLabel,
            type: "line",
            z: 5,
            connectNulls: false,
            symbol: "circle",
            symbolSize: 5,
            lineStyle: { color: COLORS.ink, width: 1.8, type: "dashed" },
            itemStyle: { color: COLORS.ink },
            data: nacRows.map((v) => (isNum(v) ? Number(v.toFixed(4)) : null)),
          },
        ],
      },
      true
    );

    // Exportar CSV de Tendencia
    document.getElementById("btn-csv-tendencia").onclick = () => {
      const csvRows = years.map((y) => {
        const r = byYear.get(y);
        return [
          y,
          gobId,
          gobLabel,
          monedaLabel,
          r ? getAmount(r, "pim", moneda) : "",
          r ? getAmount(r, "devengado", moneda) : "",
          r && isNum(r.avance_pct) ? r.avance_pct : "",
          r ? getAmount(r, "gasto_per_capita", moneda) : "",
          r && isNum(r.participacion_inversion_pct) ? r.participacion_inversion_pct : "",
          r && isNum(r.canon_regalias_focam_acreditado) ? r.canon_regalias_focam_acreditado : "",
        ];
      });
      downloadCsv(
        `tendencia_${gobId}_2012_2026.csv`,
        [
          "anio",
          "gob_id",
          "gobierno",
          "escala_monetaria",
          "pim_soles",
          "devengado_soles",
          "avance_pct",
          "gasto_per_capita_soles",
          "inversion_pct",
          "canon_regalias_focam_acreditado_soles",
        ],
        csvRows
      );
    };
  }

  // --------------------------------------------------------------------------
  // PESTAÑA 6: PROYECTOS (carga diferida por región y año)
  // --------------------------------------------------------------------------
  // Parte del año transcurrida a la fecha de corte (1 en años cerrados)
  function getProyFraccionAnio(anio) {
    const meta = state.resumenNacional.metadata || {};
    const cur = Number(meta.anio_en_curso || 2026);
    const fc = meta.fecha_corte_ultimo_anio;
    if (Number(anio) !== cur || !fc) return 1;
    const t = Date.parse(`${fc}T00:00:00Z`);
    if (!Number.isFinite(t)) return 1;
    const ini = Date.UTC(cur, 0, 1);
    const fin = Date.UTC(cur + 1, 0, 1);
    const f = (t - ini + 86400000) / (fin - ini);
    return Math.min(1, Math.max(0, f));
  }

  function getProyAlertConfig(anio) {
    const pimInput = document.getElementById("proy-alerta-pim");
    const avInput = document.getElementById("proy-alerta-avance");
    const genCheck = document.getElementById("proy-incluir-genericos");

    const rawPim = parseFloat(pimInput ? pimInput.value : "5");
    const rawAv = parseFloat(avInput ? avInput.value : "50");
    const minPimMillones = Number.isFinite(rawPim) && rawPim >= 0 ? rawPim : 5;
    const maxAvancePct = Number.isFinite(rawAv) ? rawAv : 50;
    const incluirGenericos = Boolean(genCheck && genCheck.checked);
    const fraccion = getProyFraccionAnio(anio);
    return {
      minPimMillones,
      minPimSoles: minPimMillones * 1e6,
      maxAvancePct,
      fraccion,
      umbralPct: maxAvancePct * fraccion,
      incluirGenericos,
    };
  }

  function evaluateProyAlert(pim, devengado, generico, cfg) {
    if (generico && !cfg.incluirGenericos) return false;
    if (!isNum(pim) || !isNum(devengado)) return false;
    const pimN = Number(pim);
    const devN = Number(devengado);
    if (pimN <= 0 || pimN < cfg.minPimSoles) return false;
    const avance = (devN / pimN) * 100;
    return avance < cfg.umbralPct;
  }

  function populateProyGobiernos(depCode, searchText, preferredGobId) {
    const sel = document.getElementById("proy-gobierno");
    const prevValue = preferredGobId || sel.value;
    const q = stripAccents((searchText || "").trim());

    const allRegion = state.catalogo.gobiernos
      .filter((g) => String(g.dep_code).padStart(2, "0") === depCode)
      .sort((a, b) => {
        if (a.nivel !== b.nivel) return a.nivel === "R" ? -1 : 1;
        return gobDisplayName(a).localeCompare(gobDisplayName(b), "es");
      });

    const filtered = q
      ? allRegion.filter((g) => {
          const disp = gobDisplayName(g);
          const hay = stripAccents(
            `${disp} ${g.nombre_normalizado || ""} ${provLabel(g.provincia)} ${g.distrito || ""} ${g.ubigeo_inei || ""} ${g.codigo_mef || ""}`
          );
          return hay.includes(q);
        })
      : allRegion;

    sel.innerHTML = "";
    if (!filtered.length) {
      const opt = document.createElement("option");
      opt.value = "";
      opt.textContent = "Sin gobiernos coincidentes";
      opt.disabled = true;
      opt.selected = true;
      sel.appendChild(opt);
      return;
    }

    let matchedPrev = false;
    for (const g of filtered) {
      const opt = document.createElement("option");
      opt.value = g.gob_id;
      const gName = gobDisplayName(g);
      opt.textContent =
        g.nivel === "R" ? gName : `${gName} (${provLabel(g.provincia)})`;
      if (prevValue && g.gob_id === prevValue) {
        opt.selected = true;
        matchedPrev = true;
      }
      sel.appendChild(opt);
    }
    if (!matchedPrev && sel.options.length > 0) {
      sel.options[0].selected = true;
    }
  }

  function hydrateProyTuple(t, gobId, cfg) {
    // [cui, nombre, funcion_cod, n_funciones, pim_r18, devengado_r18, generico, anio_inicio, pim_total]
    // pim y devengado son la parte del proyecto financiada con Rubro 18 (canon y afines)
    const cui = String(t[0] || "");
    const nombre = String(t[1] || "");
    const funcionCod = String(t[2] || "").padStart(2, "0");
    const nFunciones = Number(t[3]) || 1;
    const pim = isNum(t[4]) ? Number(t[4]) : 0;
    const devengado = isNum(t[5]) ? Number(t[5]) : 0;
    const generico = Boolean(t[6]);
    const inicio = isNum(t[7]) ? Number(t[7]) : null;
    const pimTotal = isNum(t[8]) ? Number(t[8]) : null;
    const avance = pim > 0 ? (devengado / pim) * 100 : null;
    const alerta = evaluateProyAlert(pim, devengado, generico, cfg);
    const metaGob = state.catalogoById.get(gobId);
    const gobLabel = metaGob ? gobDisplayName(metaGob) : gobId;
    return {
      gob_id: gobId,
      gobierno: gobLabel,
      provincia: metaGob && metaGob.nivel === "M" ? provLabel(metaGob.provincia) : "Gobierno Regional",
      cui,
      nombre,
      funcion_cod: funcionCod,
      funcion: funcionLabel(funcionCod, funcionCod),
      n_funciones: nFunciones,
      pim,
      devengado,
      avance,
      generico,
      alerta,
      inicio,
      pim_total: pimTotal,
      pct_canon: isNum(pimTotal) && pimTotal > 0 ? (pim / pimTotal) * 100 : null,
      nuevo: inicio === null,
      inicio_label: proyInicioLabel(inicio),
      // Orden: sin gasto previo = el más reciente
      inicio_orden: inicio === null ? 9999 : inicio,
    };
  }

  function proyInicioLabel(inicio) {
    if (inicio === null) return "Sin gasto previo";
    return inicio <= 2012 ? "Desde 2012 o antes" : `Desde ${inicio}`;
  }

  function proyInicioCell(r) {
    return r.nuevo
      ? `<span class="pill-nuevo" title="Sin devengado en años anteriores (desde 2012)">Sin gasto previo</span>`
      : escapeHtml(r.inicio_label);
  }

  function truncateLabel(str, maxLen) {
    if (!str) return "";
    if (str.length <= maxLen) return str;
    return `${str.slice(0, Math.max(1, maxLen - 1)).trimEnd()}…`;
  }

  function getProyTop10Tier(width) {
    if (width <= 560) return "mobile";
    if (width <= 900) return "tablet";
    return "desktop";
  }

  function formatProyAxisLabel(row, tier) {
    const cui = String(row.cui || "").trim();
    const prefix = row.generico ? "[Genérico] " : "";
    const limits = {
      mobile: row.generico ? 8 : 13,
      tablet: row.generico ? 18 : 26,
      desktop: row.generico ? 30 : 38,
    };
    const shortName = truncateLabel(String(row.nombre || "").trim(), limits[tier] || 38);
    return shortName ? `${prefix}${cui} · ${shortName}` : `${prefix}${cui}`;
  }

  async function renderProyectos() {
    const depCode = document.getElementById("proy-region").value;
    const gobId = document.getElementById("proy-gobierno").value;
    const anio = Number(document.getElementById("proy-anio").value);
    const cfg = getProyAlertConfig(anio);

    const meta = state.resumenNacional.metadata || {};
    const currentYear = Number(meta.anio_en_curso || 2026);
    const isCurrentYear = anio === currentYear;
    const cutoffDmy = fmtCutoffDmy(meta.fecha_corte_ultimo_anio);
    const cutoffPhrase = isCurrentYear ? `a la fecha de corte ${cutoffDmy}` : "";

    const umbralHoy = document.getElementById("proy-alerta-umbral-hoy");
    if (umbralHoy) {
      const aplicado = cfg.fraccion < 1
        ? `<span class="umbral-valor">Se aplica hoy: ${escapeHtml(fmtPct(cfg.umbralPct, 1))}</span>` +
          `<span class="umbral-nota">En proporción al año transcurrido (${escapeHtml(fmtNum(cfg.fraccion * 100, 1))} % al ${escapeHtml(cutoffDmy)})</span>`
        : `<span class="umbral-valor">Se aplica: ${escapeHtml(fmtPct(cfg.umbralPct, cfg.umbralPct % 1 ? 1 : 0))}</span>` +
          `<span class="umbral-nota">Año cerrado: la meta completa</span>`;
      umbralHoy.innerHTML = aplicado;
    }


    const [projData, regRes] = await Promise.all([
      loadProyectos(depCode, anio),
      loadRegionResumen(depCode),
    ]);

    const porGob = projData.por_gobierno || {};
    const metaGob = gobId ? state.catalogoById.get(gobId) : null;
    const gobDisplay = metaGob ? gobDisplayName(metaGob) : (gobId || "Sin selección");
    const resRow = gobId
      ? regRes.resumen.find((r) => r.gob_id === gobId && Number(r.anio) === anio)
      : null;

    const noExistia = Boolean(
      metaGob &&
        !resRow &&
        isNum(metaGob.primer_anio) &&
        anio < Number(metaGob.primer_anio)
    );

    // Indicadores por gobierno de la región (tabla «Proyectos con canon por gobierno»)
    state.proyGobRows = computeProyGobRows(depCode, anio, porGob, regRes);
    renderProyGobTable(depCode, anio, gobId, isCurrentYear, cutoffDmy);
    const gobInd = state.proyGobRows.find((r) => r.gob_id === gobId) || null;

    const rawList = gobId ? (porGob[gobId] || []) : [];
    const govRows = rawList.map((t) => hydrateProyTuple(t, gobId, cfg));
    state.proyGovRows = govRows;

    // Aviso contextual y casos borde
    const notice = document.getElementById("proy-notice");
    if (!gobId) {
      notice.textContent = "Seleccione un gobierno (o ajuste la búsqueda) para ver sus proyectos.";
      notice.classList.remove("hidden");
    } else if (noExistia) {
      notice.textContent = `${gobDisplay}: no existía en ${anio} (primer registro presupuestal en SIAF: ${metaGob.primer_anio}).`;
      notice.classList.remove("hidden");
    } else if (!govRows.length) {
      notice.textContent = `${gobDisplay}: no registra proyectos financiados con el Rubro 18 (canon y afines) en ${anio}.`;
      notice.classList.remove("hidden");
    } else if (isCurrentYear) {
      notice.textContent =
        `Ejecución de proyectos ${anio} acumulada ${cutoffPhrase}. ` +
        "Los códigos genéricos (2000xxx–2001xxx, como 2001621 Estudios de pre-inversión) se marcan aparte y quedan fuera de la alerta por defecto.";
      notice.classList.remove("hidden");
    } else {
      notice.classList.add("hidden");
    }

    // Banda resumen del gobierno seleccionado
    const nTotal = govRows.length;
    const nGen = govRows.filter((r) => r.generico).length;
    const nEsp = nTotal - nGen;
    const nMulti = govRows.filter((r) => r.n_funciones > 1).length;
    const sumPim = govRows.reduce((acc, r) => acc + r.pim, 0);
    const sumDev = govRows.reduce((acc, r) => acc + r.devengado, 0);
    const avTotal = sumPim > 0 ? (sumDev / sumPim) * 100 : null;
    const govAlerts = govRows.filter((r) => r.alerta);
    const alertPim = govAlerts.reduce((acc, r) => acc + r.pim, 0);
    const alertPimPct = sumPim > 0 ? (alertPim / sumPim) * 100 : null;

    const emptyLabel = noExistia ? "No existía" : "Sin dato";
    const stripItems = [
      {
        label: "Proyectos con canon (CUI)",
        value: nTotal > 0 ? fmtNum(nTotal, 0) : emptyLabel,
        sub: nTotal > 0 ? `${fmtNum(nEsp, 0)} específicos · ${fmtNum(nGen, 0)} genéricos` : "",
      },
      {
        label: "PIM Rubro 18 en proyectos",
        value: nTotal > 0 ? fmtSolesM(sumPim, 2) : emptyLabel,
        sub: nTotal > 0 ? "Soles corrientes" : "",
      },
      {
        label: "Devengado Rubro 18",
        value: nTotal > 0 ? fmtSolesM(sumDev, 2) : emptyLabel,
        sub: nTotal > 0 ? `Avance: ${fmtPct(avTotal, 1)}` : "",
      },
      {
        label: isCurrentYear ? "En alerta (al corte)" : "En alerta (gobierno)",
        value: nTotal > 0 ? fmtNum(govAlerts.length, 0) : emptyLabel,
        sub:
          nTotal > 0
            ? isCurrentYear
              ? cutoffPhrase
              : `PIM ≥ S/ ${fmtNum(cfg.minPimMillones, 1)} M y av. < ${fmtNum(cfg.umbralPct, 0)} %`
            : "",
        hi: govAlerts.length > 0,
      },
      {
        label: "PIM en alerta",
        value: nTotal > 0 ? fmtSolesM(alertPim, 2) : emptyLabel,
        sub: nTotal > 0 && isNum(alertPimPct) ? `${fmtPct(alertPimPct, 1)} del PIM en proyectos` : "",
        hi: govAlerts.length > 0,
      },
      {
        label: "% del Rubro 18 en proyectos",
        value: gobInd && isNum(gobInd.pct_r18) ? fmtPct(gobInd.pct_r18, 1) : emptyLabel,
        sub: gobInd && isNum(gobInd.pct_pim) ? `${fmtPct(gobInd.pct_pim, 1)} del PIM total` : "",
      },
    ];
    document.getElementById("proy-summary").innerHTML = stripItems
      .map(
        (it) => `
      <div class="strip-item${it.hi ? " highlight" : ""}">
        <span class="strip-label">${escapeHtml(it.label)}</span>
        <span class="strip-value">${escapeHtml(it.value)}</span>
        <span class="strip-sub">${escapeHtml(it.sub)}</span>
      </div>`
      )
      .join("");

    // 1. Gráfico Top 10 proyectos por PIM
    renderProyTop10Chart(govRows, gobDisplay, anio, noExistia, isCurrentYear, cutoffPhrase);

    // 2. Tabla ordenable del gobierno
    document.getElementById("proy-table-title").textContent =
      `Cartera de proyectos con canon — ${gobDisplay} (${anio})`;
    renderProyTable(gobId, gobDisplay, anio, noExistia, isCurrentYear, cutoffDmy);

    // 3. Vista regional de alertas (todos los gobiernos de la región)
    const regName = depLabel(depCode);
    const allRegAlerts = [];
    let regTotalPim = 0;
    const gobsWithAlert = new Set();
    let regActiveGobs = 0;

    for (const [gid, tuples] of Object.entries(porGob)) {
      if (tuples && tuples.length) regActiveGobs += 1;
      for (const t of tuples || []) {
        const pim = isNum(t[4]) ? Number(t[4]) : 0;
        regTotalPim += pim;
        const dev = isNum(t[5]) ? Number(t[5]) : 0;
        const gen = Boolean(t[6]);
        if (evaluateProyAlert(pim, dev, gen, cfg)) {
          allRegAlerts.push(hydrateProyTuple(t, gid, cfg));
          gobsWithAlert.add(gid);
        }
      }
    }
    allRegAlerts.sort((a, b) => b.pim - a.pim || b.devengado - a.devengado || a.cui.localeCompare(b.cui));
    state.proyRegAlertRows = allRegAlerts;

    const regAlertPim = allRegAlerts.reduce((acc, r) => acc + r.pim, 0);
    const regAlertDev = allRegAlerts.reduce((acc, r) => acc + r.devengado, 0);
    const regAlertAv = regAlertPim > 0 ? (regAlertDev / regAlertPim) * 100 : null;
    const regAlertPimShare = regTotalPim > 0 ? (regAlertPim / regTotalPim) * 100 : null;

    document.getElementById("proy-reg-title").textContent =
      `Vista regional de alertas — ${regName} (${anio})${isCurrentYear ? ` (${cutoffPhrase})` : ""}`;
    document.getElementById("proy-reg-unit").textContent =
      `Criterio activo: PIM ≥ S/ ${fmtNum(cfg.minPimMillones, 1)} M y avance < ${fmtNum(cfg.umbralPct, 1)} %` +
      (cfg.fraccion < 1 ? ` (${fmtNum(cfg.maxAvancePct, 0)} % a fin de año, proporcional ${cutoffPhrase})` : "") +
      `, ${cfg.incluirGenericos ? "incluyendo códigos genéricos 2000xxx–2001xxx" : "excluyendo códigos genéricos 2000xxx–2001xxx"}. ` +
      `Ámbito: GR ${regName} y todas sus municipalidades.`;

    const regKpis = [
      {
        label: isCurrentYear ? "Proyectos en alerta (al corte)" : "Proyectos en alerta",
        value: fmtNum(allRegAlerts.length, 0),
        sub: `${fmtNum(allRegAlerts.filter((r) => !r.nuevo).length, 0)} con gasto previo · ${fmtNum(allRegAlerts.filter((r) => r.nuevo).length, 0)} sin gasto previo`,
        hi: allRegAlerts.length > 0,
      },
      {
        label: "Gobiernos con alertas",
        value: fmtNum(gobsWithAlert.size, 0),
        sub: `De ${fmtNum(regActiveGobs, 0)} gobiernos con proyectos`,
      },
      {
        label: "PIM en alerta (región)",
        value: fmtSolesM(regAlertPim, 1),
        sub: isNum(regAlertPimShare) ? `${fmtPct(regAlertPimShare, 1)} del PIM regional en proyectos` : "Sin dato",
        hi: allRegAlerts.length > 0,
      },
      {
        label: "Devengado en alerta (región)",
        value: fmtSolesM(regAlertDev, 1),
        sub: isNum(regAlertAv) ? `Avance conjunto: ${fmtPct(regAlertAv, 1)}` : "Sin dato",
      },
    ];
    document.getElementById("proy-reg-kpis").innerHTML = regKpis
      .map(
        (it) => `
      <div class="strip-item${it.hi ? " highlight" : ""}">
        <span class="strip-label">${escapeHtml(it.label)}</span>
        <span class="strip-value">${escapeHtml(it.value)}</span>
        <span class="strip-sub">${escapeHtml(it.sub)}</span>
      </div>`
      )
      .join("");

    renderProyRegionalTable(depCode, regName, anio, isCurrentYear, cutoffDmy);
  }

  function renderProyTop10Chart(govRows, gobDisplay, anio, noExistia, isCurrentYear, cutoffPhrase) {
    const titleEl = document.getElementById("proy-chart-top10-title");
    const unitEl = document.getElementById("proy-chart-top10-unit");
    titleEl.textContent = `10 proyectos con mayor PIM del Rubro 18 — ${gobDisplay} (${anio})`;
    unitEl.textContent =
      `Unidad: S/ millones (soles corrientes)${isCurrentYear ? `, ${cutoffPhrase}` : ""}, solo la parte financiada con el Rubro 18. ` +
      "Barra gris: PIM. Barra oscura: devengado, resaltada en rojo si el proyecto está en alerta. " +
      "Los códigos genéricos (2000xxx–2001xxx) se rotulan con [Genérico].";

    const chart = getChart("chart-proy-top10");
    if (!chart) return;
    const chartEl = document.getElementById("chart-proy-top10");
    const chartWidth = (chartEl && chartEl.clientWidth) || window.innerWidth;
    const tier = getProyTop10Tier(chartWidth);
    const isMobile = tier === "mobile";
    state.lastProyTop10Args = [govRows, gobDisplay, anio, noExistia, isCurrentYear, cutoffPhrase];
    state.lastProyTop10Tier = tier;

    const top10 = [...govRows]
      .sort((a, b) => b.pim - a.pim || b.devengado - a.devengado || a.cui.localeCompare(b.cui))
      .slice(0, 10)
      .reverse();

    if (!top10.length) {
      const msg = noExistia
        ? `${gobDisplay}: no existía en ${anio}`
        : `${gobDisplay}: sin proyectos registrados en ${anio}`;
      chart.setOption(
        {
          title: {
            text: msg,
            left: "center",
            top: "middle",
            textStyle: { color: COLORS.muted, fontSize: 13.5, fontWeight: 500 },
          },
          xAxis: { show: false },
          yAxis: { show: false },
          series: [],
        },
        true
      );
      return;
    }

    const byCui = new Map(top10.map((r) => [String(r.cui), r]));

    chart.setOption(
      {
        animationDuration: 300,
        legend: {
          top: 0,
          data: ["PIM (S/ M)", "Devengado (S/ M)"],
          textStyle: { fontSize: 11.5, color: COLORS.ink },
        },
        grid: {
          left: isMobile ? 8 : 10,
          right: isMobile ? 16 : 44,
          top: 34,
          bottom: 26,
          containLabel: true,
        },
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "shadow" },
          confine: true,
          extraCssText: "max-width: 360px; white-space: normal;",
          formatter: (params) => {
            const idx = params[0].dataIndex;
            const r = top10[idx];
            const funcExtra =
              r.n_funciones > 1
                ? ` (+${r.n_funciones - 1} ${r.n_funciones === 2 ? "función" : "funciones"} más, montos sumados)`
                : "";
            const lines = [
              `<strong>CUI ${escapeHtml(r.cui)}</strong>${r.generico ? " · <em>Código genérico</em>" : ""}`,
              `<span style="display:block;margin:2px 0 4px;">${escapeHtml(r.nombre)}</span>`,
              `Función principal: ${escapeHtml(r.funcion)}${escapeHtml(funcExtra)}`,
              `PIM: <strong>${fmtSolesM(r.pim, 2)}</strong> (${fmtSolesExact(r.pim)})`,
              `Devengado: <strong>${fmtSolesM(r.devengado, 2)}</strong> (${fmtSolesExact(r.devengado)})`,
              `Avance: <strong>${fmtPct(r.avance, 1)}</strong>`,
              isNum(r.pct_canon)
                ? `Financiado con Rubro 18: ${fmtPct(r.pct_canon, 1)} del PIM del proyecto (${fmtSolesM(r.pim_total, 2)} con todas las fuentes)`
                : "",
              r.nuevo
                ? "Ejecución previa: sin gasto en años anteriores"
                : `Ejecución previa: con gasto ${r.inicio <= 2012 ? "desde 2012 o antes" : `desde ${r.inicio}`}`,
            ];
            if (r.alerta) {
              const suffix = isCurrentYear ? ` (${cutoffPhrase})` : "";
              lines.push(
                `<span style="color:${COLORS.redDark};font-weight:700;">Alerta: PIM alto con devengado bajo${escapeHtml(suffix)}</span>`
              );
            }
            return lines.filter(Boolean).join("<br/>");
          },
        },
        xAxis: {
          type: "value",
          splitNumber: isMobile ? 3 : 5,
          axisLabel: {
            formatter: (v) => fmtNum(v, 0),
            color: COLORS.muted,
            fontSize: isMobile ? 10 : 11,
          },
          splitLine: { lineStyle: { color: "#EEF0F3" } },
        },
        yAxis: {
          type: "category",
          data: top10.map((r) => String(r.cui)),
          axisLabel: {
            interval: 0,
            color: COLORS.ink,
            fontSize: isMobile ? 10 : 11,
            formatter: (cui) => {
              const row = byCui.get(String(cui));
              return row ? formatProyAxisLabel(row, tier) : String(cui);
            },
          },
          axisLine: { lineStyle: { color: "#D5DAE0" } },
        },
        series: [
          {
            name: "PIM (S/ M)",
            type: "bar",
            barMaxWidth: 14,
            barGap: "18%",
            itemStyle: { color: "#B8BFC9", borderRadius: [0, 3, 3, 0] },
            data: top10.map((r) => Number((r.pim / 1e6).toFixed(3))),
          },
          {
            name: "Devengado (S/ M)",
            type: "bar",
            barMaxWidth: 14,
            itemStyle: { color: COLORS.ink, borderRadius: [0, 3, 3, 0] },
            data: top10.map((r) => ({
              value: Number((r.devengado / 1e6).toFixed(3)),
              itemStyle: {
                color: r.alerta ? COLORS.red : COLORS.ink,
                borderRadius: r.devengado < 0 ? [3, 0, 0, 3] : [0, 3, 3, 0],
              },
            })),
          },
        ],
      },
      true
    );
  }

  function sortProjectRows(rows, sortState) {
    const { key, dir } = sortState;
    return [...rows].sort((a, b) => {
      let va = a[key];
      let vb = b[key];
      if (typeof va === "boolean") va = va ? 1 : 0;
      if (typeof vb === "boolean") vb = vb ? 1 : 0;
      const nullA = va === null || va === undefined || va === "";
      const nullB = vb === null || vb === undefined || vb === "";
      if (nullA && nullB) return 0;
      if (nullA) return 1;
      if (nullB) return -1;
      let cmp = 0;
      if (typeof va === "number" && typeof vb === "number") {
        cmp = va - vb;
      } else {
        cmp = String(va).localeCompare(String(vb), "es");
      }
      return dir === "asc" ? cmp : -cmp;
    });
  }

  function getFilteredProyRows() {
    const q = stripAccents((document.getElementById("proy-search").value || "").trim());
    const filtro = document.getElementById("proy-filtro").value;
    let rows = state.proyGovRows.filter((r) => {
      if (filtro === "alerta" && !r.alerta) return false;
      if (filtro === "alerta_previo" && !(r.alerta && !r.nuevo)) return false;
      if (filtro === "alerta_nuevo" && !(r.alerta && r.nuevo)) return false;
      if (filtro === "especificos" && r.generico) return false;
      if (filtro === "genericos" && !r.generico) return false;
      if (q) {
        const hay = stripAccents(`${r.cui} ${r.nombre} ${r.funcion}`);
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    return sortProjectRows(rows, state.proySort);
  }

  function renderProyTable(gobId, gobDisplay, anio, noExistia, isCurrentYear, cutoffDmy) {
    const rows = getFilteredProyRows();
    const total = state.proyGovRows.length;
    document.getElementById("proy-table-count").textContent =
      total > 0
        ? `Mostrando ${fmtNum(rows.length, 0)} de ${fmtNum(total, 0)} proyectos`
        : noExistia
          ? "No existía ese año"
          : "Sin proyectos registrados";

    for (const th of document.querySelectorAll("#proy-table thead th")) {
      th.classList.remove("sort-asc", "sort-desc");
      if (th.dataset.sort === state.proySort.key) {
        th.classList.add(state.proySort.dir === "asc" ? "sort-asc" : "sort-desc");
      }
    }

    const tbody = document.getElementById("proy-tbody");
    if (!rows.length) {
      const msg =
        total === 0
          ? noExistia
            ? `${gobDisplay} no existía en ${anio}.`
            : `${gobDisplay} no registra proyectos en ${anio} (sin dato).`
          : "Ningún proyecto coincide con el filtro actual.";
      tbody.innerHTML = `<tr><td colspan="9" class="sin-dato">${escapeHtml(msg)}</td></tr>`;
    } else {
      const alertaTitle = isCurrentYear ? `Alerta a la fecha de corte ${cutoffDmy}` : "PIM alto con devengado bajo";
      tbody.innerHTML = rows
        .map((r) => {
          const funcExtra =
            r.n_funciones > 1
              ? `<span class="pill-multi" title="CUI presente en ${r.n_funciones} funciones; se muestra la de mayor PIM y se suman los montos">+${r.n_funciones - 1} func.</span>`
              : "";
          const avCell = isNum(r.avance)
            ? fmtPct(r.avance, 1)
            : `<span class="sin-dato">Sin dato</span>`;
          const genCell = r.generico
            ? `<span class="pill-generico" title="Código genérico SIAF (2000xxx–2001xxx)">Genérico</span>`
            : `<span class="sin-dato">—</span>`;
          const alertCell = r.alerta
            ? `<span class="pill-alerta" title="${escapeHtml(alertaTitle)}">Alerta</span>`
            : `<span class="sin-dato">—</span>`;
          return `
        <tr class="${r.alerta ? "row-alerta" : ""}">
          <td class="col-cui">${escapeHtml(r.cui)}</td>
          <td class="col-nombre">${escapeHtml(r.nombre)}</td>
          <td>${escapeHtml(r.funcion)}${funcExtra}</td>
          <td class="num">${fmtSolesMPlain(r.pim, 2)}</td>
          <td class="num">${fmtSolesMPlain(r.devengado, 2)}</td>
          <td class="num">${avCell}</td>
          <td>${proyInicioCell(r)}</td>
          <td>${genCell}</td>
          <td>${alertCell}</td>
        </tr>`;
        })
        .join("");
    }

    document.getElementById("btn-csv-proyectos").onclick = () => {
      const exportRows = getFilteredProyRows();
      downloadCsv(
        `proyectos_${gobId || "sin_gob"}_${anio}.csv`,
        [
          "anio",
          "fecha_corte",
          "gob_id",
          "gobierno",
          "cui",
          "proyecto_nombre",
          "funcion_cod",
          "funcion_principal",
          "n_funciones",
          "pim_rubro18_soles",
          "devengado_rubro18_soles",
          "avance_pct",
          "ejecucion_previa_desde",
          "generico",
          "alerta",
        ],
        exportRows.map((r) => [
          anio,
          isCurrentYear ? cutoffDmy : "cierre_anual",
          r.gob_id,
          gobDisplay,
          r.cui,
          r.nombre,
          r.funcion_cod,
          r.funcion,
          r.n_funciones,
          r.pim.toFixed(2),
          r.devengado.toFixed(2),
          isNum(r.avance) ? r.avance.toFixed(2) : "",
          r.nuevo ? "sin_gasto_previo" : r.inicio,
          r.generico ? "si" : "no",
          r.alerta ? "si" : "no",
        ])
      );
    };
  }

  // Por gobierno: proyectos con Rubro 18, monto, avance y peso en el Rubro 18 y en el PIM total
  function computeProyGobRows(depCode, anio, porGob, regRes) {
    const resByGob = new Map(
      (regRes.resumen || [])
        .filter((r) => Number(r.anio) === Number(anio))
        .map((r) => [r.gob_id, r])
    );
    const ids = new Set([...resByGob.keys(), ...Object.keys(porGob || {})]);
    const rows = [];
    for (const gid of ids) {
      const meta = state.catalogoById.get(gid);
      if (!meta || String(meta.dep_code).padStart(2, "0") !== depCode) continue;
      const tuples = (porGob || {})[gid] || [];
      const pim = tuples.reduce((a, t) => a + (Number(t[4]) || 0), 0);
      const dev = tuples.reduce((a, t) => a + (Number(t[5]) || 0), 0);
      const n = tuples.filter((t) => Number(t[4]) > 0).length;
      const res = resByGob.get(gid);
      const r18 = res && isNum(res.rubro18_pim) ? Number(res.rubro18_pim) : null;
      const pimGob = res && isNum(res.pim) ? Number(res.pim) : null;
      rows.push({
        gob_id: gid,
        nivel: meta.nivel,
        gobierno: gobDisplayName(meta),
        provincia: meta.nivel === "M" ? provLabel(meta.provincia) : "—",
        n,
        pim,
        dev,
        avance: pim > 0 ? (dev / pim) * 100 : null,
        r18_pim: r18,
        pim_gob: pimGob,
        pct_r18: r18 && r18 > 0 ? (pim / r18) * 100 : null,
        pct_pim: pimGob && pimGob > 0 ? (pim / pimGob) * 100 : null,
      });
    }
    return rows;
  }

  function proyGobTotal(rows, label) {
    const pim = rows.reduce((a, r) => a + r.pim, 0);
    const dev = rows.reduce((a, r) => a + r.dev, 0);
    const r18 = rows.reduce((a, r) => a + (r.r18_pim || 0), 0);
    const pg = rows.reduce((a, r) => a + (r.pim_gob || 0), 0);
    return {
      gobierno: label,
      n: rows.reduce((a, r) => a + r.n, 0),
      pim,
      dev,
      avance: pim > 0 ? (dev / pim) * 100 : null,
      pct_r18: r18 > 0 ? (pim / r18) * 100 : null,
      pct_pim: pg > 0 ? (pim / pg) * 100 : null,
    };
  }

  function renderProyGobTable(depCode, anio, gobId, isCurrentYear, cutoffDmy) {
    const regName = depLabel(depCode);
    document.getElementById("proy-gob-title").textContent =
      `Proyectos con canon (Rubro 18) por gobierno — ${regName} (${anio})`;
    document.getElementById("proy-gob-unit").textContent =
      "Unidad: S/ millones (soles corrientes) y %. Solo la parte de cada proyecto financiada con el Rubro 18 " +
      "(canon y sobrecanon, regalías, renta de aduanas y participaciones)." +
      (isCurrentYear ? ` PIM y devengado a la fecha de corte ${cutoffDmy}.` : "");

    const q = stripAccents((document.getElementById("proy-gob-filtro").value || "").trim());
    const all = state.proyGobRows;
    const rows = sortProjectRows(
      q ? all.filter((r) => stripAccents(`${r.gobierno} ${r.provincia}`).includes(q)) : all,
      state.proyGobSort
    );
    document.getElementById("proy-gob-count").textContent =
      `Mostrando ${fmtNum(rows.length, 0)} de ${fmtNum(all.length, 0)} gobiernos`;

    for (const th of document.querySelectorAll("#proy-gob-table thead th")) {
      th.classList.remove("sort-asc", "sort-desc");
      if (th.dataset.sort === state.proyGobSort.key) {
        th.classList.add(state.proyGobSort.dir === "asc" ? "sort-asc" : "sort-desc");
      }
    }

    const cell = (v, fn) => (isNum(v) ? escapeHtml(fn(v)) : `<span class="sin-dato">Sin dato</span>`);
    const tr = (r, cls, attrs) => `
        <tr class="${cls}" ${attrs || ""}>
          <td><strong>${escapeHtml(r.gobierno)}</strong></td>
          <td>${escapeHtml(r.provincia || "")}</td>
          <td class="num">${fmtNum(r.n, 0)}</td>
          <td class="num">${fmtSolesMPlain(r.pim, 2)}</td>
          <td class="num">${fmtSolesMPlain(r.dev, 2)}</td>
          <td class="num">${cell(r.avance, (v) => fmtPct(v, 1))}</td>
          <td class="num">${cell(r.pct_r18, (v) => fmtPct(v, 1))}</td>
          <td class="num">${cell(r.pct_pim, (v) => fmtPct(v, 1))}</td>
        </tr>`;
    const tbody = document.getElementById("proy-gob-tbody");
    tbody.innerHTML = rows.length
      ? rows
          .map((r) =>
            tr(r, `clickable${r.gob_id === gobId ? " row-focal" : ""}`, `data-gob="${escapeHtml(r.gob_id)}"`)
          )
          .join("")
      : `<tr><td colspan="8" class="sin-dato">Ningún gobierno coincide con la búsqueda.</td></tr>`;
    for (const el of tbody.querySelectorAll("tr[data-gob]")) {
      el.addEventListener("click", () => {
        document.getElementById("proy-gob-search").value = "";
        populateProyGobiernos(depCode, "", el.dataset.gob);
        renderProyectos();
        const strip = document.getElementById("proy-summary");
        if (strip) strip.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    }

    const munis = all.filter((r) => r.nivel === "M");
    const gr = all.filter((r) => r.nivel === "R");
    document.getElementById("proy-gob-tfoot").innerHTML = [
      tr({ ...proyGobTotal(munis, `Municipalidades de ${regName} (${munis.length})`), provincia: "" }, "row-ref"),
      tr({ ...proyGobTotal([...gr, ...munis], `Región ${regName} (GR + municipalidades)`), provincia: "" }, "row-ref"),
    ].join("");

    document.getElementById("btn-csv-proy-gob").onclick = () => {
      const slug = REGION_SLUG[depCode] || depCode;
      downloadCsv(
        `proyectos_canon_por_gobierno_${slug}_${anio}.csv`,
        [
          "anio",
          "fecha_corte",
          "gob_id",
          "gobierno",
          "provincia",
          "n_proyectos_rubro18",
          "pim_rubro18_proyectos_soles",
          "devengado_rubro18_proyectos_soles",
          "avance_pct",
          "pim_rubro18_total_soles",
          "pim_total_soles",
          "pct_rubro18_en_proyectos",
          "pct_pim_total",
        ],
        rows.map((r) => [
          anio,
          isCurrentYear ? cutoffDmy : "cierre_anual",
          r.gob_id,
          r.gobierno,
          r.provincia,
          r.n,
          r.pim.toFixed(2),
          r.dev.toFixed(2),
          isNum(r.avance) ? r.avance.toFixed(2) : "",
          isNum(r.r18_pim) ? r.r18_pim.toFixed(2) : "",
          isNum(r.pim_gob) ? r.pim_gob.toFixed(2) : "",
          isNum(r.pct_r18) ? r.pct_r18.toFixed(2) : "",
          isNum(r.pct_pim) ? r.pct_pim.toFixed(2) : "",
        ])
      );
    };
  }

  function getFilteredProyRegRows() {
    const q = stripAccents((document.getElementById("proy-reg-search").value || "").trim());
    const tipoEl = document.getElementById("proy-reg-tipo");
    const tipo = tipoEl ? tipoEl.value : "all";
    const rows = state.proyRegAlertRows.filter((r) => {
      if (tipo === "previo" && r.nuevo) return false;
      if (tipo === "nuevo" && !r.nuevo) return false;
      if (q && !stripAccents(`${r.gobierno} ${r.provincia} ${r.cui} ${r.nombre} ${r.funcion}`).includes(q)) return false;
      return true;
    });
    return sortProjectRows(rows, state.proyRegSort);
  }

  function renderProyRegionalTable(depCode, regName, anio, isCurrentYear, cutoffDmy) {
    const rows = getFilteredProyRegRows();
    const total = state.proyRegAlertRows.length;
    document.getElementById("proy-reg-count").textContent =
      `Mostrando ${fmtNum(rows.length, 0)} de ${fmtNum(total, 0)} proyectos en alerta`;

    for (const th of document.querySelectorAll("#proy-reg-table thead th")) {
      th.classList.remove("sort-asc", "sort-desc");
      if (th.dataset.sort === state.proyRegSort.key) {
        th.classList.add(state.proyRegSort.dir === "asc" ? "sort-asc" : "sort-desc");
      }
    }

    const tbody = document.getElementById("proy-reg-tbody");
    if (!rows.length) {
      const msg =
        total === 0
          ? `Ningún proyecto cumple los umbrales de alerta en ${regName} (${anio}).`
          : "Ninguna alerta regional coincide con la búsqueda.";
      tbody.innerHTML = `<tr><td colspan="9" class="sin-dato">${escapeHtml(msg)}</td></tr>`;
    } else {
      tbody.innerHTML = rows
        .map((r) => {
          const funcExtra =
            r.n_funciones > 1
              ? `<span class="pill-multi" title="CUI presente en ${r.n_funciones} funciones; se muestra la de mayor PIM y se suman los montos">+${r.n_funciones - 1} func.</span>`
              : "";
          const avCell = isNum(r.avance)
            ? fmtPct(r.avance, 1)
            : `<span class="sin-dato">Sin dato</span>`;
          const genCell = r.generico
            ? `<span class="pill-generico">Genérico</span>`
            : `<span class="sin-dato">—</span>`;
          return `
        <tr class="clickable row-alerta" data-gob="${escapeHtml(r.gob_id)}">
          <td><strong>${escapeHtml(r.gobierno)}</strong></td>
          <td class="col-cui">${escapeHtml(r.cui)}</td>
          <td class="col-nombre">${escapeHtml(r.nombre)}</td>
          <td>${escapeHtml(r.funcion)}${funcExtra}</td>
          <td class="num">${fmtSolesMPlain(r.pim, 2)}</td>
          <td class="num">${fmtSolesMPlain(r.devengado, 2)}</td>
          <td class="num">${avCell}</td>
          <td>${proyInicioCell(r)}</td>
          <td>${genCell}</td>
        </tr>`;
        })
        .join("");

      for (const tr of tbody.querySelectorAll("tr[data-gob]")) {
        tr.addEventListener("click", () => {
          const gid = tr.dataset.gob;
          document.getElementById("proy-gob-search").value = "";
          populateProyGobiernos(depCode, "", gid);
          renderProyectos();
          window.scrollTo({ top: 0, behavior: "smooth" });
        });
      }
    }

    document.getElementById("btn-csv-alertas-reg").onclick = () => {
      const exportRows = getFilteredProyRegRows();
      const slug = REGION_SLUG[depCode] || depCode;
      downloadCsv(
        `alertas_proyectos_${slug}_${anio}.csv`,
        [
          "anio",
          "fecha_corte",
          "region",
          "gob_id",
          "gobierno",
          "provincia_nivel",
          "cui",
          "proyecto_nombre",
          "funcion_cod",
          "funcion_principal",
          "n_funciones",
          "pim_rubro18_soles",
          "devengado_rubro18_soles",
          "avance_pct",
          "ejecucion_previa_desde",
          "generico",
        ],
        exportRows.map((r) => [
          anio,
          isCurrentYear ? cutoffDmy : "cierre_anual",
          regName,
          r.gob_id,
          r.gobierno,
          r.provincia,
          r.cui,
          r.nombre,
          r.funcion_cod,
          r.funcion,
          r.n_funciones,
          r.pim.toFixed(2),
          r.devengado.toFixed(2),
          isNum(r.avance) ? r.avance.toFixed(2) : "",
          r.nuevo ? "sin_gasto_previo" : r.inicio,
          r.generico ? "si" : "no",
        ])
      );
    };
  }

  // --------------------------------------------------------------------------
  // METODOLOGÍA (poblar dinámicamente conceptos y comparadores desde metadata)
  // --------------------------------------------------------------------------
  function populateMetodologia() {
    const meta = state.resumenNacional.metadata || {};
    const listEl = document.getElementById("method-concepts-list");
    const concepts = meta.conceptos_canon_regalias_focam || [];
    listEl.innerHTML = concepts
      .map((c) => `<li><code>${escapeHtml(c.codigo)}</code> – ${escapeHtml(c.nombre)}</li>`)
      .join("");

    const compNames = (state.resumenNacional.comparadores || [])
      .filter((c) => c.es_comparador)
      .map((c) => depLabel(c.dep_code, c.departamento));
    if (compNames.length) {
      const last = compNames[compNames.length - 1];
      const joined = `${compNames.slice(0, -1).join(", ")} y ${last}`;
      document.getElementById("method-comparators-text").textContent = joined;
    }
  }

  // --------------------------------------------------------------------------
  // Navegación entre pestañas y carga diferida
  // --------------------------------------------------------------------------
  async function switchTab(tabId) {
    state.activeTab = tabId;
    for (const btn of document.querySelectorAll(".tab-btn")) {
      const active = btn.dataset.tab === tabId;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    }
    for (const panel of document.querySelectorAll(".tab-panel")) {
      panel.classList.toggle("active", panel.id === `panel-${tabId}`);
    }

    try {
      if (tabId === "resumen") await renderResumen();
      else if (tabId === "gasto") await renderGasto();
      else if (tabId === "territorio") await renderTerritorio();
      else if (tabId === "comparacion") renderComparacion();
      else if (tabId === "tendencia") await renderTendencia();
      else if (tabId === "proyectos") await renderProyectos();
    } catch (err) {
      console.error(err);
      showGlobalError(`Error al cargar la sección: ${err.message}`);
    }
    setTimeout(resizeVisibleCharts, 40);
  }

  // --------------------------------------------------------------------------
  // Inicialización (solo carga inicial ligera: resumen_nacional + catalogo)
  // --------------------------------------------------------------------------
  async function init() {
    try {
      const [resNac, catalogo] = await Promise.all([
        fetchJson("data/json/resumen_nacional.json"),
        fetchJson("data/json/catalogo_gobiernos.json"),
      ]);
      state.resumenNacional = resNac;
      state.catalogo = catalogo;

      for (const g of catalogo.gobiernos || []) {
        state.catalogoById.set(g.gob_id, g);
        if (g.ubigeo_inei) {
          state.catalogoByUbigeo.set(String(g.ubigeo_inei).padStart(6, "0"), g);
        }
      }

      const meta = resNac.metadata || {};
      const years = meta.anios_disponibles || [2026];
      const latestYear = meta.anio_en_curso || Math.max(...years);

      document.getElementById("cutoff-date").textContent = fmtCutoffDate(
        meta.fecha_corte_ultimo_anio
      );

      // Selectores de año
      populateYearSelect("res-anio", years, latestYear);
      populateYearSelect("gas-anio", years, latestYear);
      populateYearSelect("ter-anio", years, latestYear);
      populateYearSelect("cmp-anio", years, latestYear);
      populateYearSelect("proy-anio", years, latestYear);

      // Selectores de Pestaña 3 (¿En qué se gasta?) y Pestaña 6
      populateGasProvincias("08");
      populateProyGobiernos("08", "");
      populateMetodologia();

      // Eventos de pestañas
      for (const btn of document.querySelectorAll(".tab-btn")) {
        btn.addEventListener("click", () => switchTab(btn.dataset.tab));
      }
      document.getElementById("footer-method-link").addEventListener("click", () => {
        switchTab("metodologia");
        window.scrollTo({ top: 0, behavior: "smooth" });
      });

      // Eventos Pestaña 1
      document.getElementById("res-anio").addEventListener("change", renderResumen);
      for (const chip of document.querySelectorAll(".region-chip")) {
        chip.addEventListener("click", () => selectResumenRegion(chip.dataset.dep));
      }

      // Eventos Pestaña 3 (¿En qué se gasta?)
      document.getElementById("gas-region").addEventListener("change", (e) => {
        populateGasProvincias(e.target.value);
        renderGasto();
      });
      document.getElementById("gas-provincia").addEventListener("change", (e) => {
        const dep = document.getElementById("gas-region").value;
        populateGasGobiernos(dep, e.target.value);
        renderGasto();
      });
      document.getElementById("gas-gobierno").addEventListener("change", renderGasto);
      document.getElementById("gas-anio").addEventListener("change", renderGasto);

      // Eventos Pestaña 4 (Territorio)
      document.getElementById("ter-region").addEventListener("change", renderTerritorio);
      document.getElementById("ter-anio").addEventListener("change", renderTerritorio);
      document.getElementById("ter-indicador").addEventListener("change", renderTerritorio);
      document.getElementById("ter-search").addEventListener("input", renderTerritoryTable);
      document.getElementById("ter-prov-filter").addEventListener("change", renderTerritoryTable);
      for (const th of document.querySelectorAll("#ter-table thead th[data-sort]")) {
        th.addEventListener("click", () => {
          const key = th.dataset.sort;
          if (state.territorySort.key === key) {
            state.territorySort.dir = state.territorySort.dir === "asc" ? "desc" : "asc";
          } else {
            state.territorySort.key = key;
            state.territorySort.dir =
              key === "distrito" || key === "provincia" || key === "tipo_gobierno"
                ? "asc"
                : "desc";
          }
          renderTerritoryTable();
        });
      }

      // Eventos Pestaña 5 (Comparación)
      document.getElementById("cmp-nivel").addEventListener("change", renderComparacion);
      document.getElementById("cmp-anio").addEventListener("change", renderComparacion);
      document.getElementById("cmp-indicador").addEventListener("change", renderComparacion);

      // Eventos Pestaña 2 (Tendencia)
      document.getElementById("ten-go-resumen").addEventListener("click", () => switchTab("resumen"));
      document.getElementById("ten-ambito").addEventListener("change", (e) => {
        selectResumenRegion(e.target.value, { render: false });
        renderTendencia();
      });
      document.getElementById("ten-muni").addEventListener("change", renderTendencia);

      // Eventos Pestaña 6 (Proyectos)
      document.getElementById("proy-region").addEventListener("change", (e) => {
        document.getElementById("proy-gob-search").value = "";
        populateProyGobiernos(e.target.value, "");
        renderProyectos();
      });
      document.getElementById("proy-gob-search").addEventListener("input", (e) => {
        const dep = document.getElementById("proy-region").value;
        populateProyGobiernos(dep, e.target.value);
        renderProyectos();
      });
      document.getElementById("proy-gobierno").addEventListener("change", renderProyectos);
      document.getElementById("proy-anio").addEventListener("change", renderProyectos);
      document.getElementById("proy-alerta-pim").addEventListener("input", renderProyectos);
      document.getElementById("proy-alerta-avance").addEventListener("input", renderProyectos);
      document.getElementById("proy-incluir-genericos").addEventListener("change", renderProyectos);
      document.getElementById("proy-alerta-reset").addEventListener("click", () => {
        document.getElementById("proy-alerta-pim").value = "5";
        document.getElementById("proy-alerta-avance").value = "50";
        document.getElementById("proy-incluir-genericos").checked = false;
        renderProyectos();
      });
      document.getElementById("proy-method-link").addEventListener("click", () => {
        switchTab("metodologia");
        const block = document.getElementById("method-proyectos");
        if (block) {
          setTimeout(() => block.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
        }
      });

      const refreshProyGovTableOnly = () => {
        const gobId = document.getElementById("proy-gobierno").value;
        const anio = Number(document.getElementById("proy-anio").value);
        const metaGob = gobId ? state.catalogoById.get(gobId) : null;
        const gobDisplay = metaGob ? gobDisplayName(metaGob) : (gobId || "Sin selección");
        const noExistia = Boolean(
          metaGob && isNum(metaGob.primer_anio) && anio < Number(metaGob.primer_anio)
        );
        const isCurrentYear = anio === Number((state.resumenNacional.metadata || {}).anio_en_curso || 2026);
        const cutoffDmy = fmtCutoffDmy((state.resumenNacional.metadata || {}).fecha_corte_ultimo_anio);
        renderProyTable(gobId, gobDisplay, anio, noExistia, isCurrentYear, cutoffDmy);
      };
      document.getElementById("proy-search").addEventListener("input", refreshProyGovTableOnly);
      document.getElementById("proy-filtro").addEventListener("change", refreshProyGovTableOnly);
      for (const th of document.querySelectorAll("#proy-table thead th[data-sort]")) {
        th.addEventListener("click", () => {
          const key = th.dataset.sort;
          if (state.proySort.key === key) {
            state.proySort.dir = state.proySort.dir === "asc" ? "desc" : "asc";
          } else {
            state.proySort.key = key;
            state.proySort.dir =
              key === "cui" || key === "nombre" || key === "funcion" ? "asc" : "desc";
          }
          refreshProyGovTableOnly();
        });
      }

      const refreshProyRegTableOnly = () => {
        const depCode = document.getElementById("proy-region").value;
        const anio = Number(document.getElementById("proy-anio").value);
        const isCurrentYear = anio === Number((state.resumenNacional.metadata || {}).anio_en_curso || 2026);
        const cutoffDmy = fmtCutoffDmy((state.resumenNacional.metadata || {}).fecha_corte_ultimo_anio);
        renderProyRegionalTable(depCode, depLabel(depCode), anio, isCurrentYear, cutoffDmy);
      };
      const refreshProyGobTableOnly = () => {
        const meta = state.resumenNacional.metadata || {};
        const anio = Number(document.getElementById("proy-anio").value);
        renderProyGobTable(
          document.getElementById("proy-region").value,
          anio,
          document.getElementById("proy-gobierno").value,
          anio === Number(meta.anio_en_curso || 2026),
          fmtCutoffDmy(meta.fecha_corte_ultimo_anio)
        );
      };
      document.getElementById("proy-gob-filtro").addEventListener("input", refreshProyGobTableOnly);
      for (const th of document.querySelectorAll("#proy-gob-table thead th[data-sort]")) {
        th.addEventListener("click", () => {
          const key = th.dataset.sort;
          if (state.proyGobSort.key === key) {
            state.proyGobSort.dir = state.proyGobSort.dir === "asc" ? "desc" : "asc";
          } else {
            state.proyGobSort.key = key;
            state.proyGobSort.dir = key === "gobierno" || key === "provincia" ? "asc" : "desc";
          }
          refreshProyGobTableOnly();
        });
      }
      document.getElementById("proy-reg-search").addEventListener("input", refreshProyRegTableOnly);
      document.getElementById("proy-reg-tipo").addEventListener("change", refreshProyRegTableOnly);
      for (const th of document.querySelectorAll("#proy-reg-table thead th[data-sort]")) {
        th.addEventListener("click", () => {
          const key = th.dataset.sort;
          if (state.proyRegSort.key === key) {
            state.proyRegSort.dir = state.proyRegSort.dir === "asc" ? "desc" : "asc";
          } else {
            state.proyRegSort.key = key;
            state.proyRegSort.dir =
              key === "gobierno" || key === "cui" || key === "nombre" || key === "funcion"
                ? "asc"
                : "desc";
          }
          refreshProyRegTableOnly();
        });
      }

      // Render inicial: Pestaña 1 (Resumen)
      await renderResumen();
    } catch (err) {
      console.error(err);
      showGlobalError(
        `No se pudieron cargar los datos iniciales del observatorio: ${err.message}. ` +
          "Si está probando en local, genere dist/ con 'python scripts/build_site.py' y sirva con 'python -m http.server'."
      );
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
