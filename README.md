# Observatorio del gasto subnacional en regiones con canon

Herramienta pública de datos desarrollada por la **Unidad de Análisis Sociopolítico – Grupo Estrategia** para dar seguimiento a la ejecución presupuestal (2012–2026) del Gobierno Regional de Cusco, el Gobierno Regional de Ica y sus 159 municipalidades provinciales y distritales (116 en Cusco y 43 en Ica), en comparación con los 10 departamentos con mayores recursos de canon, sobrecanon y regalías (rubro 18) y con los promedios nacionales por nivel de gobierno.

## Fuentes de datos
- **Ejecución del gasto (primaria):** Portal de Datos Abiertos del MEF — conjunto *Presupuesto y Ejecución de Gasto – Devengado Mensual* (`https://fs.datosabiertos.mef.gob.pe/datastorefiles/{anio}-Gasto-Devengado[-Diario].zip`), descubierto vía `POST https://datosabiertos.mef.gob.pe/Rest/PortalWebDatasetDetalle/v1.0/getDatasetDetalle`. Actualización diaria para el año en curso.
- **Contraste oficial:** SIAF – Consulta Amigable (`https://apps5.mineco.gob.pe/transparencia/Navegador/Navegar_7.aspx`).
- **Transferencias por concepto (desglose del rubro 18):** Portal de Datos Abiertos del MEF — *Transferencias de fondos y asignaciones financieras* (`{anio}-Transferencias.zip`). Permite distinguir canon gasífero, FOCAM, canon minero, regalías mineras, entre otros.
- **Población:** INEI — *Población total proyectada al 30 de junio por departamento, provincia y distrito, 2018–2026* (distrital) y *Boletín Especial N.° 25* (`proy_03_4.xlsx`, departamental 2012–2026).
- **Deflactor a soles constantes de 2025:** BCRP — IPC de Lima Metropolitana (`PN38705PM`, promedio anual, base 2025 = 1,0000).
- **Límites distritales:** IDEP (`FeatureServer/5`, capa *Límite Distrital*), simplificados con preservación de topología (< 3 MB por región).

## Estructura del repositorio
- `scraper/`: paquete Python de descarga, agregación, validación, generación de JSON y contraste contra Consulta Amigable.
- `data/raw/`: caché local de archivos crudos descargados (ignorado por git).
- `data/processed/`: tablas agregadas UTF-8 (`.csv`), JSON compactos para el sitio (`json/`), límites distritales simplificados (`geo/`) y metadatos de corte (`metadata.json`).
- `site/`: sitio estático y activos de marca de Grupo Estrategia (`site/assets/`).
- `.github/workflows/actualizar.yml`: actualización automática cada 3 días y despliegue en GitHub Pages.
- `tests/`: pruebas automatizadas de extracción, casos borde, validaciones e integridad.

## Requisitos e instalación
Requiere Python 3.11 o superior.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Operación manual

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

### 4. Reconstruir solo los JSON del sitio (sin descargar del MEF)
```powershell
python -m scraper.run --build-json
```

### 5. Contraste contra Consulta Amigable y pruebas
```powershell
python -m scraper.run --verify-ca
python -m unittest discover -s tests -v
```

## Automatización en GitHub Actions
El workflow `.github/workflows/actualizar.yml` se ejecuta automáticamente cada 3 días a las 06:00 hora de Lima (`0 11 */3 * *`) y puede lanzarse manualmente desde la pestaña **Actions** (*Run workflow*).

Validaciones obligatorias antes de sobrescribir `data/processed/`:
1. Tablas no vacías y columnas esperadas presentes.
2. Presencia de los 25 Gobiernos Regionales regulares (excl. MML y Mancomunidades) y de las municipalidades focales de Cusco e Ica (159 en 2026; mínimo 155).
3. El PIM total focal del año en curso no cae más de 20 % respecto a la corrida anterior.
4. El devengado acumulado focal del año en curso no disminuye respecto a la corrida anterior.
5. Ningún archivo versionado supera los 50 MB.

Si alguna validación falla, el proceso termina con código de error `2`, **no sobrescribe los datos publicados** y GitHub notifica por correo al propietario del repositorio.

## Qué hacer si falla una corrida
1. **Revisar el log del workflow** en GitHub Actions (paso *Ejecutar scraper incremental y validaciones*).
2. **Error temporal de red o caída del portal MEF (5xx / timeout):** esperar unas horas y relanzar manualmente con *Run workflow* (`year: auto`). El scraper ya reintenta con backoff exponencial.
3. **Cambio de nombre de archivo o catálogo MEF:** revisar `scraper/mef_client.py` y confirmar el `resource_title` en `https://datosabiertos.mef.gob.pe/dataset/presupuesto-y-ejecucion-de-gasto-devengado-mensual`.
4. **Fallo de validación (caída de PIM > 20 %, devengado menor o municipalidades faltantes):** verificar en Consulta Amigable si el MEF publicó un corte incompleto ese día. No forzar la sobrescritura hasta confirmar que la fuente se normalizó.
5. **Plan B si el MEF bloquea las IP de GitHub Actions (HTTP 403 persistente):** programar una tarea local en el Programador de tareas de Windows cada 3 días a las 06:00 que ejecute en la raíz del repositorio:
   ```powershell
   .\.venv\Scripts\python.exe -m scraper.run --year auto --force --log-file run_local.log
   .\.venv\Scripts\python.exe -m unittest discover -s tests -v
   git add data/processed/
   git diff --cached --quiet; if ($LASTEXITCODE -ne 0) { git commit -m "Actualizar datos SIAF-MEF (corrida local)"; git push }
   ```
   y desactivar temporalmente el disparador `schedule:` en `.github/workflows/actualizar.yml` manteniendo `workflow_dispatch` para el despliegue en GitHub Pages.
