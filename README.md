# Observatorio del gasto subnacional en regiones del Perú

Herramienta pública de datos desarrollada por la **Unidad de Análisis Sociopolítico – Grupo Estrategia** para dar seguimiento a la ejecución presupuestal (2012–2026) del Gobierno Regional de Cusco, el Gobierno Regional de Ica y sus 159 municipalidades provinciales y distritales (116 en Cusco y 43 en Ica), en comparación con los 10 departamentos con mayores transferencias acreditadas de **canon, regalías y FOCAM** (Áncash, Arequipa, Piura, Tacna, Moquegua, La Libertad, Cajamarca, Lima, Apurímac y Puno) y con los promedios y medianas nacionales por nivel de gobierno.

La metodología detallada, definiciones y lista exacta de conceptos incluidos y excluidos se encuentran en [`docs/METODOLOGIA.md`](docs/METODOLOGIA.md).

## Fuentes de datos
- **Ejecución del gasto (primaria):** Portal de Datos Abiertos del MEF — *Presupuesto y Ejecución de Gasto – Devengado Mensual* (`{anio}-Gasto-Devengado[-Diario].zip`), descubierto vía `POST https://datosabiertos.mef.gob.pe/Rest/PortalWebDatasetDetalle/v1.0/getDatasetDetalle`. Actualización diaria para el año en curso.
- **Contraste oficial:** SIAF – Consulta Amigable (`https://apps5.mineco.gob.pe/transparencia/Navegador/Navegar_7.aspx`).
- **Transferencias por concepto:** Portal de Datos Abiertos del MEF — *Transferencias de fondos y asignaciones financieras* (`{anio}-Transferencias.zip`). Permite construir el indicador **«Canon, regalías y FOCAM (transferencias)»** (13 conceptos) excluyendo renta de aduanas, participaciones, fondos y Plan de Incentivos.
- **Población:** INEI — *Población total proyectada al 30 de junio por departamento, provincia y distrito, 2018–2026* (distrital) y *Boletín Especial N.° 25* (`proy_03_4.xlsx`, departamental 2012–2026).
- **Deflactor a soles constantes de 2025:** BCRP — IPC de Lima Metropolitana (`PN38705PM`). Se sigue calculando en los datos, pero desde el 17-12-2026 el sitio muestra todo en soles corrientes.
- **Límites distritales:** IDEP (`FeatureServer/5`, capa *Límite Distrital*), simplificados preservando topología (< 3 MB por región).
- **Límites departamentales (mapa del Perú de la pestaña Resumen):** IDEP (`FeatureServer/3`, capa *Límite Departamental*); se generan con `python scripts/build_geo_peru.py` en `data/processed/geo/peru_departamentos.geojson`.

## Estructura del repositorio
- `scraper/`: paquete Python de descarga, agregación, validación, generación de JSON particionados y contraste contra Consulta Amigable.
- `scripts/build_site.py`: arma la carpeta `dist/` (ignorada por git) combinando `site/` + `data/processed/` → `dist/data/` exactamente igual que el workflow de GitHub Pages. En la copia de `index.html` agrega `?v=<huella>` a `styles.css`, `app.js` y `assets/echarts.min.js`: la huella cambia solo si cambia el archivo, así el navegador baja el diseño nuevo tras cada publicación sin necesidad de Ctrl+Shift+R.
- `data/raw/`: caché local de archivos crudos descargados (ignorado por git).
- `data/processed/`: tablas agregadas UTF-8 (`.csv`), JSON compactos y particionados para carga diferida (`json/`, incluidos `json/cortes/` y `json/proyectos/` con archivos < 1 MB), límites distritales simplificados (`geo/`) y metadatos de corte (`metadata.json`).
- `site/`: dashboard estático de 6 pestañas (*Resumen*, *¿En qué se gasta?*, *Territorio*, *Comparación*, *Tendencia 2012–2026*, *Proyectos* y *Metodología*) y activos vendorizados de marca y visualización en `site/assets/` (sin CDN en tiempo de ejecución; incluye Apache ECharts `5.6.0`).
- `docs/METODOLOGIA.md`: documentación metodológica completa (incluye agregación de proyectos por CUI, clasificación de códigos genéricos `2000xxx–2001xxx` y alerta «PIM alto con devengado bajo»).
- `.github/workflows/actualizar.yml`: actualización automática diaria y despliegue en GitHub Pages.
- `tests/`: pruebas automatizadas de extracción, casos borde, exclusión de renta de aduanas, agregación de proyectos, regla de genéricos, regla de alerta, validaciones e integridad.

## Cómo ver el sitio en local
No requiere Node ni servidor de aplicaciones, solo Python 3.11+:

```powershell
# 1. Construir la carpeta dist/ (reproduce la estructura exacta de GitHub Pages)
python scripts/build_site.py

# 2. Servir dist/ en local
python -m http.server 8000 --directory dist --bind 127.0.0.1
```

Abrir luego `http://127.0.0.1:8000` en el navegador. Para detener el servidor, presionar `Ctrl + C`.

## Qué archivo tocar para cambiar textos, colores o marca
- **Colores generales y tipografía:** [`site/styles.css`](site/styles.css), bloque `:root` al inicio del archivo (`--ge-red: #F23F39`, `--ge-ink: #282828`, grises de fondo y borde).
- **Colores de gráficos, paleta del mapa y etiquetas de departamentos:** [`site/app.js`](site/app.js), constante `COLORS` y `DEP_LABELS` al inicio del archivo.
- **Títulos de página, nombres de pestañas, pie de página y texto de Metodología:** [`site/index.html`](site/index.html).
- **Logotipo y favicon de Grupo Estrategia:** `site/assets/logo_ge.svg` y `site/assets/favicon_ge_192.png`.
- **Conceptos incluidos en «Canon, regalías y FOCAM (transferencias)»:** [`scraper/config.py`](scraper/config.py), diccionario `CANON_REGALIAS_FOCAM_RECURSOS` (tras modificarlo, correr `python -m scraper.run --rebuild-derived`).
- **Regla de CUI genéricos y umbrales por defecto de alertas de proyectos:** [`scraper/config.py`](scraper/config.py) (`GENERIC_CUI_MIN`/`GENERIC_CUI_MAX`, `DEFAULT_ALERT_MIN_PIM_MILLONES`, `DEFAULT_ALERT_MAX_AVANCE_PCT`; tras modificarlos, correr `python -m scraper.run --build-json`).

## Requisitos e instalación (scraper)
Requiere Python 3.11 o superior.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Operación manual del scraper

### 1. Insumos estáticos (población INEI, IPC BCRP y límites IDEP)
Solo es necesario ejecutarlo una vez o cuando INEI/IDEP publiquen nuevas series:
```powershell
python -m scraper.run --build-static
```

### 2. Backfill inicial de años cerrados (2012–2025)
Los años cerrados se descargan y procesan una sola vez; el scraper incremental no vuelve a descargarlos:
```powershell
python -m scraper.run --backfill 2012-2025
```

### 3. Corrida incremental del año en curso
Descarga únicamente el año en curso (o el año indicado), ejecuta todas las validaciones y actualiza `data/processed/` y `data/processed/json/` solo si pasan las comprobaciones:
```powershell
python -m scraper.run --year 2026 --force
```
Con `--year auto` el script detecta automáticamente el año vigente y, al pasar a enero de un año nuevo, ejecuta un corte final de cierre del año anterior antes de empezar a refrescar el año nuevo.

### 4. Reconstruir tablas derivadas o solo JSONs (sin descargar del MEF)
```powershell
# Recalcula comparadores, promedios de comparadores, indicador canon y JSONs desde los CSV existentes
python -m scraper.run --rebuild-derived

# Solo regenera los JSON compactos
python -m scraper.run --build-json
```

### 5. Contraste contra Consulta Amigable y pruebas
```powershell
python -m scraper.run --verify-ca
python -m unittest discover -s tests -v
```

## Automatización en GitHub Actions
El workflow `.github/workflows/actualizar.yml` se ejecuta automáticamente todos los días a las 06:00 hora de Lima (`0 11 * * *`) y puede lanzarse manualmente desde la pestaña **Actions** (*Run workflow*). Esquema mixto de fechas (`scraper/periodo.py`; detalle en `docs/METODOLOGIA.md`, sección 4c): las cifras del año en curso van al día y las comparaciones entre años usan el último mes cerrado, que `metadata.json` declara en `mes_cerrado_ultimo_anio`.

Validaciones obligatorias antes de sobrescribir `data/processed/`:
1. Tablas no vacías y columnas esperadas presentes.
2. Presencia de los 25 Gobiernos Regionales regulares (excl. MML y Mancomunidades) y de las municipalidades focales de Cusco e Ica (159 en 2026; mínimo 155).
3. El PIM total focal del año en curso no cae más de 20 % respecto a la corrida anterior.
4. El devengado acumulado focal del año en curso no disminuye respecto a la corrida anterior.
5. Comparadores calculados estrictamente con transferencias acreditadas de canon, regalías y FOCAM (sin renta de aduanas).
6. Ningún archivo versionado supera los 50 MB.

Si alguna validación falla, el proceso termina con código de error `2`, **no sobrescribe los datos publicados** y GitHub notifica por correo al propietario del repositorio.

## Qué hacer si falla una corrida
1. **Revisar el log del workflow** en GitHub Actions (paso *Ejecutar scraper incremental y validaciones*).
2. **Error temporal de red o caída del portal MEF (5xx / timeout):** esperar unas horas y relanzar manualmente con *Run workflow* (`year: auto`). El scraper ya reintenta con backoff exponencial.
3. **Cambio de nombre de archivo o catálogo MEF:** revisar `scraper/mef_client.py` y confirmar el `resource_title` en `https://datosabiertos.mef.gob.pe/dataset/presupuesto-y-ejecucion-de-gasto-devengado-mensual`.
4. **Fallo de validación (caída de PIM > 20 %, devengado menor o municipalidades faltantes):** verificar en Consulta Amigable si el MEF publicó un corte incompleto ese día. No forzar la sobrescritura hasta confirmar que la fuente se normalizó.
5. **Plan B si el MEF bloquea las IP de GitHub Actions (HTTP 403 persistente):** programar una tarea local diaria en el Programador de tareas de Windows a las 06:00 que ejecute en la raíz del repositorio:
   ```powershell
   .\.venv\Scripts\python.exe -m scraper.run --year auto --force --log-file run_local.log
   .\.venv\Scripts\python.exe -m unittest discover -s tests -v
   git add data/processed/
   git diff --cached --quiet; if ($LASTEXITCODE -ne 0) { git commit -m "Actualizar datos SIAF-MEF (corrida local)"; git push }
   ```
   y desactivar temporalmente el disparador `schedule:` en `.github/workflows/actualizar.yml` manteniendo `workflow_dispatch` para el despliegue en GitHub Pages.
