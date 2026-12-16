# Metodología — Observatorio del gasto subnacional en regiones con canon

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
- **Soles constantes de 2025:** montos corrientes multiplicados por `IPC_2025 / IPC_año`.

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

## 7. Limitaciones y casos borde
- **Población distrital y ajuste de Lima Metropolitana en 2012–2017:** La serie provincial y distrital oficial del INEI comienza en 2018. Para 2012–2017 quedan en blanco (`Sin dato`, sin interpolación) tanto el gasto per cápita distrital como el del GR Lima (`GR_463`), el promedio ponderado nacional de GR y el promedio ponderado de los 10 comparadores en nivel GR (ya que requieren descontar la provincia de Lima `1501`). Los demás 24 GR (incluidos GR Cusco y GR Ica) y los agregados municipales conservan su serie per cápita completa 2012–2026.
- **Población 2026:** Corresponde a la proyección oficial provisional del INEI al 30 de junio de 2026, sujeta a ajuste cuando se publiquen resultados definitivos del Censo 2025.
- **Distritos creados después de 2012:** Distritos como Megantoni (primer registro SIAF en 2016), Inkawasi, Villa Virgen, Villa Kintiarina y los cuatro distritos de La Convención creados en 2021 (Kumpirushiato, Cielo Punco, Manitea y Unión Asháninka) no registran ejecución en años previos a su existencia; se presentan como `Sin dato`.
- **Corte del año en curso:** Los montos de 2026 corresponden al devengado acumulado a la fecha de corte publicada por el MEF (visible en el encabezado del sitio).
- **Alcance estrictamente técnico:** El observatorio publica únicamente datos oficiales, sin notas interpretativas ni capa política.
