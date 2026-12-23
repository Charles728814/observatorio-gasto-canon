# Metodología — Observatorio del gasto subnacional en regiones del Perú

Documento técnico de la **Unidad de Análisis Sociopolítico – Grupo Estrategia**. Describe las fuentes oficiales, las definiciones presupuestales, la construcción del indicador de transferencias de canon, regalías y FOCAM, la selección de departamentos comparadores y las limitaciones de la serie 2012–2026.

## 1. Fuentes oficiales
- **Ejecución presupuestal (fuente primaria):** Ministerio de Economía y Finanzas (MEF) – Portal de Datos Abiertos, conjunto *Presupuesto y Ejecución de Gasto – Devengado Mensual* (`presupuesto-y-ejecucion-de-gasto-devengado-mensual`, 2012–2026). Actualización diaria para el año en curso.
- **Contraste oficial:** MEF – SIAF Consulta Amigable (`Navegar_7.aspx`). Los totales de PIM y devengado se contrastan contra Consulta Amigable (coincidencia al centavo en las verificaciones realizadas).
- **Transferencias por concepto:** MEF – Portal de Datos Abiertos, conjunto *Transferencias de fondos y asignaciones financieras* (`transferencias-de-fondos-y-asignaciones-financieras`, 2012–2026).
- **Población:**
  - *Nivel distrital y provincial:* INEI, *Población total proyectada al 30 de junio de cada año según departamento, provincia y distrito, 2018–2026* (159 distritos de Cusco e Ica, y provincia de Lima `1501` para el ajuste de ámbito de Gobiernos Regionales).
  - *Nivel departamental y nacional:* INEI, *Boletín Especial N.° 25* (`proy_03_4.xlsx`, serie 2012–2026).
- **Deflactor a soles constantes de 2025:** Banco Central de Reserva del Perú (BCRP), Índice de Precios al Consumidor (IPC) de Lima Metropolitana, serie `PN38705PM` (promedio anual; base `2025 = 1,0000`).
- **Cartografía distrital:** Infraestructura de Datos Espaciales del Perú (IDEP), capa oficial *Límite Distrital* (`FeatureServer/5`), simplificada preservando topología (`shapely`, tolerancia `0,0015°`; `cusco_distritos.geojson`: 116 distritos, 257 KB; `ica_distritos.geojson`: 43 distritos, 74 KB).

## 2. Definiciones presupuestales
- **PIA (Presupuesto Institucional de Apertura):** presupuesto inicial aprobado para el año fiscal.
- **PIM (Presupuesto Institucional Modificado):** presupuesto vigente tras créditos suplementarios, transferencias de partidas y modificaciones presupuestarias.
- **Certificado:** monto del PIM con certificación de crédito presupuestario emitida.
- **Devengado:** gasto efectivamente ejecutado con obligación de pago formalmente reconocida.
- **Avance (%):** `Devengado / PIM × 100`. Cuando el PIM es igual a `0` o el gobierno no existía en el año analizado, se reporta `Sin dato` (nunca `0 %`).
- **Participación de inversión (%):** porcentaje del devengado total ejecutado en la **Genérica de Gasto 2.6 – Adquisición de Activos No Financieros**.
- **Gasto per cápita (S/ por habitante):** `Devengado / Población INEI` del mismo año, haciendo coincidir exactamente la población del denominador con la jurisdicción cubierta por el numerador:
  - *GR Lima (`PLIEGO 463`):* atiende exclusivamente a las 9 provincias de **Lima Provincias** (`1502–1510`). Por ello su denominador descuenta la población de la provincia de Lima (`1501`, Lima Metropolitana) del total departamental (`poblacion_gr = población(15) − población(1501)`).
  - *Promedio ponderado nacional de Gobiernos Regionales (25 GR):* dado que la Municipalidad Metropolitana de Lima (`PLIEGO 465`, régimen especial) se excluye del numerador, su población (`1501`) también se descuenta del denominador nacional (`poblacion_gr = población(Perú) − población(1501)`). La misma regla aplica al promedio ponderado de los 10 comparadores en nivel GR (Lima es comparador) y a `canon_regalias_focam_per_capita` / `pim_per_capita` del GR Lima.
  - *Agregado municipal de Lima (`MDEP_15`) y promedio nacional municipal:* sí incluyen en el numerador a las 43 municipalidades de Lima Metropolitana (171 municipalidades en Lima; ~1.892 en el país), por lo que mantienen la población departamental y nacional completa (`15` y `Perú`).
  - *Demás 24 Gobiernos Regionales (incluidos GR Cusco y GR Ica):* su jurisdicción coincide con todo el departamento, por lo que emplean la población departamental completa (2012–2026).
- **Soles constantes de 2025:** montos corrientes multiplicados por `IPC_2025 / IPC_año`. Desde el 17-12-2026 el sitio no los muestra: todo se presenta en soles corrientes.

## 3. Rubro 18 frente a «Canon, regalías y FOCAM (transferencias)»
En el SIAF-MEF, el **Rubro 18** tiene como denominación oficial **«Canon y sobrecanon, regalías, renta de aduanas y participaciones»**. En las cifras de ejecución del gasto, este rubro no distingue el origen específico del recurso: mezcla los distintos tipos de canon, regalías y FOCAM con la **renta de aduanas**, el **Plan de Incentivos Municipales**, el **FONCOR**, diversas participaciones y fondos especiales. Por ello, en el observatorio el Rubro 18 nunca se rotula como «canon» a secas.

De manera complementaria, se calcula el indicador separado **«Canon, regalías y FOCAM (transferencias)»** a partir de los montos acreditados del módulo oficial de transferencias del MEF, incluyendo exclusivamente los **13 conceptos** siguientes:

| Código MEF | Concepto oficial | Grupo en el dashboard |
|---:|---|---|
| `090` | Canon minero | Canon minero |
| `363` | Canon gasífero – Regalías | Canon gasífero |
| `232` | Canon gasífero – Renta | Canon gasífero |
| `353` | Canon y sobrecanon petrolero | Canon petrolero |
| `556` | Canon y sobrecanon – Impuesto a la renta | Canon petrolero |
| `230` | Canon hidroenergético | Canon hidroenergético |
| `231` | Canon pesquero – Impuesto a la renta | Canon pesquero |
| `355` | Canon pesquero – Derechos de pesca | Canon pesquero |
| `354` | Canon forestal | Canon forestal |
| `406` | Canon regional | Canon regional |
| `208` | Regalía minera | Regalías |
| `733` | Regalía contractual | Regalías |
| `209` | FOCAM – Fondo de Desarrollo de Camisea | FOCAM |

### Conceptos del Rubro 18 excluidos explícitamente
Quedan fuera de este indicador y del ranking de comparadores:
- **Renta de aduanas** (`352`);
- **Plan de Incentivos a la Mejora de la Gestión y Modernización Municipal** (`507`);
- **FONCOR – Ley 31069** (`892`);
- **Participaciones:** FONIPREL (`395`), COFIDE y otros (`292`), FIDT (`876`), FED (`667`), Ley N.° 15686 (`478`), Seguridad Ciudadana (`495`), BOI (`500`), FORSUR (`449`), Programa de Modernización Municipal (`451`), Fondo para la Igualdad (`455`), Utilidades Mineras (`009`);
- **Fondos y fideicomisos:** FONIE (`529`), Fondo Mi Riego (`524`), Fideicomiso Regional (`407`), Fondo de Intervenciones ante Desastres Naturales (`815`), Fondo APP (`695`);
- **Saldos de transferencias** (`459`).

**Nota sobre Ica:** En el departamento de Ica, las transferencias de este indicador provienen de canon minero, regalías mineras, FOCAM y canon pesquero. Ica no recibe canon gasífero.

## 4. Selección de departamentos comparadores
Los **10 departamentos comparadores** se determinan automáticamente a partir de las transferencias acreditadas acumuladas entre **2012 y 2025** (Gobierno Regional + municipalidades) de los 13 conceptos de **canon, regalías y FOCAM** listados en la sección 3, excluyendo a las regiones focales (**Cusco**, #1 con S/ 35.655,9 M, e **Ica**, #4 con S/ 8.358,2 M):

1. **Áncash** (S/ 18.375,4 M)
2. **Arequipa** (S/ 12.153,8 M)
3. **Piura** (S/ 7.467,3 M)
4. **Tacna** (S/ 6.689,8 M)
5. **Moquegua** (S/ 6.438,6 M)
6. **La Libertad** (S/ 5.231,6 M)
7. **Cajamarca** (S/ 5.122,2 M)
8. **Lima** (S/ 4.113,3 M — por canon minero, FOCAM, canon hidroenergético, regalía minera y canon pesquero)
9. **Apurímac** (S/ 3.995,6 M)
10. **Puno** (S/ 3.057,8 M)

La Provincia Constitucional del **Callao** queda en el puesto 21 (S/ 184,0 M en canon pesquero), fuera de los comparadores, al excluirse los S/ 7.567,4 M acreditados por renta de aduanas en 2012–2025. El scraper periódico y las pruebas automatizadas (`tests/test_scraper.py`) verifican esta misma regla en cada actualización.

## 4b. Pestaña 1 — Resumen: avance del GR al mismo periodo
- **Datos:** `data/json/avance_gr_mensual.json`, generado por `scraper/build_json.py` desde `devengado_mensual.csv` (nivel `R`): devengado acumulado por mes y PIM anual de los 25 Gobiernos Regionales (sin MML ni mancomunidades).
- **Año en curso (al día):** devengado acumulado a la fecha de corte MEF ÷ PIM vigente (ver sección 4c).
- **Años anteriores:** devengado acumulado al cierre del último mes cerrado ÷ PIM final de ese año. Ejemplo con datos al 17-12-2026 (último mes cerrado: noviembre): para 2025 se usa enero–noviembre de 2025.
- **Ranking:** los 25 GR ordenados de mayor a menor avance en el mismo año y fecha (al día en el año en curso); se resaltan el GR seleccionado, el de mayor y el de menor avance (entre los 25).
- **Promedio nacional:** promedio simple del avance de los 25 GR en el mismo año y periodo (cada GR pesa igual), dibujado como línea punteada.
- **Brecha por año:** avance del GR menos el promedio simple de los 25 GR, en puntos porcentuales, con los 25 GR a la misma fecha. Los años anteriores van al cierre del año (31-12) y el año en curso va al día, con la barra rayada y el rótulo «al dd-mm» porque es un resultado parcial. El puesto entre los 25 va en el tooltip.
  - **Por qué no se usa el mes cerrado (cambio del 23-12-2026, decisión del usuario):** cada año se compara consigo mismo, así que no hay que igualar fechas entre años. Además, el corte a mes cerrado se movería con el calendario: en febrero, todos los años quedarían medidos al 31 de enero, sin sentido para juzgar un año.
  - **Cautela con la barra parcial:** la brecha cambia en diciembre. Del 30-11 al 31-12, Cusco pasó de −5,1 a +8,3 p. p. en 2012 y de +0,2 a +4,5 en 2021. Ica pasó de −5,2 a −0,7 en 2023. Eje fijo de −10 a +10 p. p. (se amplía solo si un año lo supera), para leer Cusco e Ica en la misma escala. Al hacer clic en una barra, el pastel y el ranking pasan a ese año.
- **Mapa:** límites departamentales del IDEP (`FeatureServer/3`), generados con `scripts/build_geo_peru.py`. Por ahora solo se pueden seleccionar Cusco e Ica.

## 4c. Dos referencias de fecha (esquema mixto)
- **Al día:** lo del año en curso que no se compara con otros años usa la última fecha de la fuente MEF (`fecha_corte_ultimo_anio`): pastel y ranking de los 25 GR del Resumen, y las pestañas ¿En qué se gasta?, Territorio, Comparación y Proyectos. En una misma fecha todos los datos son reales, así que comparar regiones entre sí es justo.
- **Último mes cerrado:** las comparaciones entre años (años anteriores del Resumen y diferencia mensual de Tendencia, pero no la brecha por año, ver 4b) usan el mes completo anterior a la fecha de la fuente (`mes_cerrado_ultimo_anio`, `scraper/periodo.py`). El MEF publica el devengado por mes, así que la misma fecha de un año pasado (p. ej. el 17-12-2025) no se puede observar sin estimarla.
- **Estabilidad:** entre corridas diarias, casi todo el cambio cae en el mes en curso; los meses cerrados solo reciben correcciones mínimas (entre el 15 y el 17-12-2026: ±0,3 M en los 25 GR, frente a +751 M y +502 M en diciembre). Por eso las comparaciones entre años quedan fijas durante el mes.
- **Rótulos:** cada gráfico indica su fecha («al 17-12-2026» o «al 30-11 de cada año»). En los gráficos anuales de Tendencia, el año en curso se rotula «al dd-mm» y su punto va hueco.
- **Cambio de año:** el 1 de enero el último mes cerrado es diciembre del año anterior, así que se muestra ese año completo; el año nuevo aparece el 1 de febrero.
- **Disponible pero sin uso:** `extract_year_from_zip(..., mes_corte=m)` y `extract_transferencias_year(..., mes_corte=m)` pueden recortar todos los cortes a un mes cerrado (devengado = suma de `MONTO_DEVENGADO_ENERO` … hasta `m`; transferencias por `MES_PRC`). La corrida normal no los usa.

## 4d. Pestaña 2 — Tendencia: diferencia mensual frente a los cuatro años anteriores
- Para cada mes cerrado del año en curso: avance acumulado (% del PIM anual) menos el promedio simple del avance acumulado de los cuatro años anteriores en el mismo mes, en puntos porcentuales.
- **Referencia nacional (línea punteada, solo GR):** la misma diferencia calculada sobre el promedio simple de los 25 GR (`avance_gr_mensual.json`). Si la barra del GR queda cerca de la línea, su mejora es la tendencia general; si queda por encima, es propia. Al 30-11-2026: Cusco +3,4 p. p. frente a +3,8 p. p. nacional; Ica +9,2 p. p.
- **Por qué cuatro años:** el nivel de ejecución de todos los GR subió desde 2023–2024 (promedio de los 25 GR al 30-11: 72–75 % en 2017–2022, 83–84 % en 2024–2026). Una ventana más larga inflaría la ventaja del año en curso con esa mejora general (Cusco: +3,4 p. p. con 2022–2025; +8,3 p. p. con 2016–2025). Cuatro años equivalen a una gestión regional y dejan fuera 2020.
- El eje vertical va como mínimo de 0 a 10 p. p. (y hasta −5 p. p. si hay valores negativos), para no exagerar diferencias pequeñas.
- **Promedio nacional en Tendencia:** la línea discontinua del gráfico de avance anual es el promedio simple del mismo nivel (`avance_promedio_simple_pct`; en GR, los 25 GR con el mismo peso), igual que en el Resumen. El promedio ponderado (`Σ Devengado / Σ PIM`) se mantiene en la pestaña Comparación.

## 5. Ámbito, correspondencia y referencias nacionales
- **Regiones focales:** GR Cusco (`PLIEGO 446`), GR Ica (`PLIEGO 449`) y sus **159 municipalidades** vigentes en 2026: **116 en Cusco** (13 provinciales y 103 distritales) y **43 en Ica** (5 provinciales y 38 distritales). La correspondencia completa entre códigos MEF (`PLIEGO`, `SEC_EJEC`, `EJECUTORA`) y ubigeo INEI se versiona en `data/processed/correspondencia_mef_ubigeo.csv`.
- **No mezcla de niveles de gobierno:** Los Gobiernos Regionales se comparan exclusivamente con Gobiernos Regionales; las municipalidades y agregados municipales, exclusivamente con municipalidades.
- **Exclusiones documentadas:**
  - La **Municipalidad Metropolitana de Lima** (`PLIEGO 465`, régimen especial) se excluye del promedio y mediana nacional de los 25 Gobiernos Regionales regulares (`PLIEGO 440–464`). En consistencia, el denominador poblacional del **GR Lima** (`PLIEGO 463`) y del **promedio ponderado nacional de GR** descuenta a la provincia de Lima (`1501`, Lima Metropolitana).
  - Las **Mancomunidades Regionales** (`SECTOR 98`) y **Mancomunidades Municipales** (`SEC_EJEC 35xxxx`) se excluyen de conteos y agregados.
- **Promedio ponderado frente a mediana:** El promedio ponderado nacional refleja la ejecución agregada (`Σ Devengado / Σ PIM × 100`), mientras que la mediana nacional resume el desempeño típico sin verse dominada por las jurisdicciones de mayor presupuesto.

## 6. Clasificación cartográfica (pestaña Territorio)
Para evitar exagerar diferencias pequeñas en el mapa distrital:
- **Avance (%):** cortes fijos documentados (`< 50 %`, `50–65 %`, `65–75 %`, `75–85 %`, `≥ 85 %`).
- **Participación de inversión (%) y Peso del Rubro 18 (%):** cortes fijos en tramos de 20 puntos porcentuales (`< 20 %`, `20–40 %`, `40–60 %`, `60–80 %`, `≥ 80 %`).
- **Gasto per cápita y Canon, regalías y FOCAM (transferencias):** quintiles (5 cuantiles sobre los distritos con dato válido en la región y año seleccionados).
- **Sin dato:** todos los distritos sin dato válido se muestran en gris claro con rayado diagonal y leyenda explícita.

## 7. Pestaña 6 — Proyectos con canon (Rubro 18) y códigos genéricos
### Proyectos con canon (desde el 23-12-2026, decisión del usuario)
- La pestaña muestra solo proyectos financiados con el **Rubro 18** (fuente 5, Recursos Determinados), igual que Consulta Amigable: Recursos Determinados → Rubro 18 → Producto/Proyecto. De cada proyecto se toma solo la parte del Rubro 18.
- `scraper/extract_year.py` agrega al corte de proyectos `pim_r18` y `devengado_r18` (montos del Rubro 18) junto al PIM y el devengado de todas las fuentes. La serie 2012–2025 se rehízo con `scripts/backfill_proyectos_r18.py`, que solo reemplaza `proyectos_focales.csv` y registra un control de regresión por año (PIM y devengado de todas las fuentes, antes y después).
- Los JSON de `proyectos/` traen solo los CUI con Rubro 18. Columnas: `pim_r18`, `devengado_r18`, `pim_total` (PIM del proyecto con todas las fuentes) y `anio_inicio`. Este último se sigue calculando con el devengado de todas las fuentes.
- **Indicadores por gobierno** (tabla «Proyectos con canon por gobierno», con totales de municipalidades y de la región):
  - PIM y devengado del Rubro 18 en proyectos y su avance.
  - **% del Rubro 18 en proyectos** = PIM del Rubro 18 en proyectos ÷ PIM total del Rubro 18 del gobierno (`rubro18_pim` de `resumen_anual_gobiernos.csv`). Mide qué parte del canon va a obras y no a actividades.
  - **% del PIM total** = PIM del Rubro 18 en proyectos ÷ PIM del gobierno (todas las fuentes).
- Ejemplo 2026 (al 17-12): GR Cusco S/ 590,0 M de S/ 683,1 M del Rubro 18 (86,4 %), 14,5 % de su PIM. GR Ica S/ 51,2 M de S/ 209,3 M (24,5 %), porque el resto de su Rubro 18 va a bienes y servicios (S/ 83,6 M) y a otros gastos (S/ 73,2 M).
- Limitación: en el gasto, el MEF no separa el canon del resto del Rubro 18 (renta de aduanas, participaciones). Por eso se rotula «canon y afines».
- **Vista por gobierno** (23-12-2026, decisión del usuario): el selector de gobierno tiene primero «Todos los gobiernos de la región», que muestra la tabla con el GR, todas las municipalidades y los totales, más la tendencia de la región. Al elegir un gobierno, la tabla muestra solo ese gobierno y debajo salen sus 10 proyectos con mayor PIM del Rubro 18, su cartera y la tendencia 2012–2026.
- **Tendencia 2012–2026:** `proyectos_canon_tendencia.json` (generado por `build_proyectos_tendencia`) trae por gobierno y por región `[anio, n, pim_r18, devengado_r18, rubro18_pim, pim]`. El selector ofrece número de proyectos, PIM del Rubro 18 en proyectos, avance, % del Rubro 18 en proyectos y % del PIM total. Número de proyectos y PIM van en barras (cantidades desde 0). Los tres porcentajes van en línea con puntos, con el eje ajustado al rango (de 10 en 10, sin bajar de 0), y con un gobierno elegido llevan una línea gris del total de la región como referencia (decisión del usuario, 23-12-2026). El año en curso es parcial (barra rayada o punto hueco con tramo punteado) y el año elegido va en rojo. El agregado regional usa solo filas `R` y `M` del resumen (no la fila `M_DEP`, que ya suma las municipalidades).
- **Alertas retiradas del sitio** (23-12-2026, decisión del usuario): ya no hay casilleros de umbral, recuadros ni vista regional de alertas. `is_project_alert` queda en `build_json.py` con sus pruebas, sin uso en el sitio.

### Agregación por CUI y carga diferida
- A partir de `data/processed/proyectos_focales.csv` (registros SIAF con `TIPO_ACT_PROY = PROYECTO` de GR Cusco, GR Ica y sus municipalidades, 2012–2026), `scraper/build_json.py` genera una fila única por **gobierno × año × CUI** (`aggregate_proyectos`), sumando `pim` y `devengado` entre todas las funciones asociadas al mismo CUI.
- Cuando un mismo CUI aparece en más de una función dentro del mismo gobierno y año (**922** casos en 2012–2026; **100** en 2026: 62 en Cusco y 38 en Ica), se conserva el código de la función con **mayor PIM** (desempate por mayor devengado y menor código de función) y se registra el total de funciones sumadas (`n_funciones > 1`).
- Los archivos se publican en `data/processed/json/proyectos/` con carga diferida al abrir la pestaña y se particionan automáticamente por gobierno cuando una combinación región × año supera ~900 KB, garantizando que ningún JSON supere 1 MB (máximo actual: `cusco_2020.json`, 846,4 KB / 0,867 MB; índice en `proyectos/index.json`).
- El nombre del proyecto se conserva tal como proviene de la fuente MEF; los rótulos de gobiernos y funciones usan las tablas con tildes del sitio.

### Clasificación de códigos genéricos (`generico`)
- Se clasifican como **código genérico** (`generico = true`) los CUI numéricos comprendidos en el rango **`2000000–2001999`** (códigos `2000xxx–2001xxx` del catálogo SIAF-MEF), que agrupan partidas institucionales o transversales y no un proyecto individual de inversión (por ejemplo, `2001621` *Estudios de pre-inversión*, `2000634` *Fortalecimiento institucional*, `2000032` *Apoyo a la producción agropecuaria*, `2000270` *Gestión de proyectos*, `2000348` *Obras de emergencia*).
- **Verificación con los datos reales (2012–2026):** los 27 CUI únicos presentes en `2000000–2001999` son todos genuinamente genéricos (0 falsos positivos) y representan **5.603** de 100.488 filas agregadas (**5,58 %**); en 2026 corresponden a **216** de 6.865 filas (**3,15 %**, 14 CUI únicos).
- **Alcance y limitación documentada:** fuera del rango `2000xxx–2001xxx` existen códigos heredados anteriores al SNIP (`2002xxx–2017xxx`, p. ej. `2016766` *Iniciativa a la competitividad* o `2017435` *Implementación del servicio de serenazgo*; 156 filas en 2026) y el código reciente `2658446` (*Proyectos para el desarrollo local*, 22 filas en 2026). No se amplía el corte numérico a `2019999` porque en `2017xxx–2018xxx` ya aparecen proyectos individuales con localidad específica (como `2017492` *Reordenamiento y rehabilitación del Valle del Vilcanota*). Ninguno de esos códigos dispara la alerta por defecto en 2025 ni en 2026.

### Alerta «PIM alto con devengado bajo» (retirada del sitio el 23-12-2026, se conserva como referencia)
- **Umbrales por defecto (editables en pantalla):**
  - `PIM ≥ S/ 5 millones` (`5.000.000` soles);
  - `avance < 50 %` al cierre del año (`devengado / PIM × 100 < 50 × fracción del año`, estricto);
  - **códigos genéricos excluidos por defecto** (con casilla para incluirlos).
- El PIM es el presupuesto del proyecto **para ese año**, no su costo total: la alerta indica que la plata asignada al año no se está gastando, no que el proyecto esté mal en sí.
- **Umbral proporcional (desde el 18-12-2026):** en el año en curso el umbral se multiplica por la parte del año transcurrida a la fecha de corte, `(día del año de la fecha de corte) ÷ (días del año)`. Al 17-12-2026: 351 ÷ 365 = 96,2 %, umbral 48,1 %. En años cerrados la fracción es 1 (umbral pleno). Es lineal y por eso exigente a mitad de año, porque el gasto se concentra en los últimos meses; se eligió por ser simple de explicar. Referencia en Python: `is_project_alert(..., fraccion_anio=...)`. En pantalla, el casillero «Meta de avance al 31-12 (%)» es la meta de fin de año y el recuadro rojo a su lado muestra el umbral que realmente se aplica («Se aplica hoy: 48,1 %»).
- **Ejecución previa:** `anio_inicio` (8.ª columna de los JSON de proyectos) es el primer año con devengado > 0 en ese CUI, en cualquier gobierno de Cusco o Ica desde 2012, si es anterior al año de la fila; si no, queda nulo y el sitio lo muestra como *Sin gasto previo*. Un PIM sin devengado en años anteriores no cuenta como ejecución. La tabla del gobierno filtra «en alerta, con / sin gasto previo» y la vista regional tiene un selector equivalente. En 2026 (al 17-12): 45 alertas, 29 con gasto previo y 16 sin gasto previo (Cusco 18 y 5; Ica 11 y 11).
- En el año en curso (`2026`), los recuadros, el tooltip y la vista regional indican **«a la fecha de corte DD-MM-AAAA»** para señalar que la ejecución es parcial (desde el 18-12-2026 el título de la barra de alerta ya no lleva la fecha: la muestra el recuadro «Se aplica hoy»).
- La pestaña ofrece tanto el detalle del gobierno seleccionado (gráfico de los 10 proyectos con mayor PIM y tabla ordenable/exportable) como una **vista regional de alertas** que agrega conteo, PIM, devengado y listado ordenado por PIM para todos los gobiernos de la región.

### Relación entre suma de proyectos y Genérica 2.6 (inversión)
- La suma de PIM y devengado de los registros con `TIPO_ACT_PROY = PROYECTO` no coincide de forma exacta con la Genérica `2.6` (*Adquisición de Activos No Financieros*): un proyecto puede ejecutar gasto en otras genéricas (p. ej. `2.3` Bienes y Servicios), mientras que las actividades (`TIPO_ACT_PROY = ACTIVIDAD`) pueden incluir compras de activos en la genérica `2.6` fuera de proyectos.
- **Verificación en 2025:**
  - *GR Cusco 2025 (427 CUI):* proyectos PIM S/ 1.017.571.783,00 y devengado S/ 942.781.227,95 frente a Genérica 2.6 PIM S/ 1.036.093.467,00 y devengado S/ 959.858.162,85 (diferencia: −S/ 18.521.684,00 [−1,79 %] en PIM y −S/ 17.076.934,90 [−1,78 %] en devengado).
  - *M.D. Megantoni 2025 (223 CUI):* proyectos PIM S/ 332.816.060,00 y devengado S/ 285.831.321,14 frente a Genérica 2.6 PIM S/ 332.665.972,00 y devengado S/ 285.818.188,81 (diferencia: +S/ 150.088,00 [+0,05 %] en PIM y +S/ 13.132,33 [+0,00 %] en devengado).

## 8. Limitaciones y casos borde
- **Población distrital y ajuste de Lima Metropolitana en 2012–2017:** La serie provincial y distrital oficial del INEI comienza en 2018. Para 2012–2017 quedan en blanco (`Sin dato`, sin interpolación) tanto el gasto per cápita distrital como el del GR Lima (`GR_463`), el promedio ponderado nacional de GR y el promedio ponderado de los 10 comparadores en nivel GR (ya que requieren descontar la provincia de Lima `1501`). Los demás 24 GR (incluidos GR Cusco y GR Ica) y los agregados municipales conservan su serie per cápita completa 2012–2026.
- **Población 2026:** Corresponde a la proyección oficial provisional del INEI al 30 de junio de 2026, sujeta a ajuste cuando se publiquen resultados definitivos del Censo 2025.
- **Distritos creados después de 2012:** Distritos como Megantoni (primer registro SIAF en 2016), Inkawasi, Villa Virgen, Villa Kintiarina y los cuatro distritos de La Convención creados en 2021 (Kumpirushiato, Cielo Punco, Manitea y Unión Asháninka) no registran ejecución en años previos a su existencia; se presentan como `Sin dato` o `No existía` (nunca `0 %`).
- **Casos borde en proyectos:** Un proyecto con `PIM = 0` se reporta con avance `Sin dato` (nunca `0 %` y nunca dispara alerta). Un devengado superior al PIM (avance `> 100 %`, p. ej. CUI `2528108` en Vista Alegre 2022 con `105,6 %`) o un devengado negativo por reversión contable (p. ej. CUI `2713982` en Marcona 2026 con `−81,5 %`) se muestran tal cual provienen del MEF, sin recortarlos.
- **Corte del año en curso:** Los montos de 2026 corresponden al devengado acumulado a la fecha de corte publicada por el MEF (visible en el encabezado del sitio); las comparaciones entre años usan el último mes cerrado (sección 4c).
- **Alcance estrictamente técnico:** El observatorio publica únicamente datos oficiales, sin notas interpretativas ni capa política.
