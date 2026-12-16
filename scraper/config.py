"""Configuración central del Observatorio del gasto subnacional en regiones con canon."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = REPO_ROOT / "data" / "raw"
DATA_PROCESSED_DIR = REPO_ROOT / "data" / "processed"
DATA_JSON_DIR = DATA_PROCESSED_DIR / "json"
DATA_GEO_DIR = DATA_PROCESSED_DIR / "geo"
DATA_YEARS_DIR = DATA_PROCESSED_DIR / "anios"

USER_AGENT = (
    "Mozilla/5.0 (compatible; ObservatorioGastoCanon/1.0; "
    "+https://github.com/Charles728814/observatorio-gasto-canon)"
)

HTTP_TIMEOUT = 60
DOWNLOAD_TIMEOUT = 180
MAX_RETRIES = 4
BACKOFF_SECONDS = 2.0
POLITE_PAUSE_SECONDS = 0.5

# Endpoints MEF Datos Abiertos
MEF_REST_BASE = "https://datosabiertos.mef.gob.pe/Rest"
MEF_FILES_BASE = "https://fs.datosabiertos.mef.gob.pe/datastorefiles"
MEF_DATASET_GASTO_DEV = "presupuesto-y-ejecucion-de-gasto-devengado-mensual"
MEF_DATASET_TRANSFERENCIAS = "transferencias-de-fondos-y-asignaciones-financieras"

# Consulta Amigable (fuente de contraste)
CONSULTA_AMIGABLE_URL = (
    "https://apps5.mineco.gob.pe/transparencia/Navegador/Navegar_7.aspx"
)

# IDEP Límites Distritales (FeatureServer/5)
IDEP_LIMITES_URL = (
    "https://www.idep.gob.pe/geoportal/rest/services/"
    "DATOS_GEOESPACIALES/L%C3%8DMITES/FeatureServer/5/query"
)

# INEI Población oficial
INEI_POB_DISTRITAL_URL = (
    "https://cdn.www.gob.pe/uploads/document/file/8261096/"
    "6894980-peru-poblacion-total-proyectada-al-30-de-junio-de-cada-ano-"
    "segun-departamento-provincia-y-distrito-2018-2026.xlsx?v=1768402069"
)
INEI_POB_DEPARTAMENTAL_URL = (
    "https://www.inei.gob.pe/media/MenuRecursivo/indices_tematicos/proy_03_4.xlsx"
)

# BCRP IPC Lima Metropolitana (Dic. 2021 = 100)
BCRP_IPC_SERIES = "PN38705PM"
BCRP_IPC_URL_TEMPLATE = (
    "https://estadisticas.bcrp.gob.pe/estadisticas/series/api/"
    "{series}/json/{start_year}-1/{end_year}-12"
)

# Ámbito geográfico y fiscal
FOCAL_DEPARTMENTS = {"08": "CUSCO", "11": "ICA"}

# Departamentos oficiales del Perú (ubigeo 2 dígitos)
DEPARTMENTS = {
    "01": "AMAZONAS",
    "02": "ANCASH",
    "03": "APURIMAC",
    "04": "AREQUIPA",
    "05": "AYACUCHO",
    "06": "CAJAMARCA",
    "07": "CALLAO",
    "08": "CUSCO",
    "09": "HUANCAVELICA",
    "10": "HUANUCO",
    "11": "ICA",
    "12": "JUNIN",
    "13": "LA LIBERTAD",
    "14": "LAMBAYEQUE",
    "15": "LIMA",
    "16": "LORETO",
    "17": "MADRE DE DIOS",
    "18": "MOQUEGUA",
    "19": "PASCO",
    "20": "PIURA",
    "21": "PUNO",
    "22": "SAN MARTIN",
    "23": "TACNA",
    "24": "TUMBES",
    "25": "UCAYALI",
}

# Pliego MEF -> código de departamento (25 Gobiernos Regionales regulares).
# Se excluyen explícitamente Mancomunidades Regionales (pliegos 001-003, sector 98)
# y la Municipalidad Metropolitana de Lima (pliego 465, régimen especial).
GR_PLIEGO_TO_DEP = {
    "440": "01",
    "441": "02",
    "442": "03",
    "443": "04",
    "444": "05",
    "445": "06",
    "446": "08",
    "447": "09",
    "448": "10",
    "449": "11",
    "450": "12",
    "451": "13",
    "452": "14",
    "453": "16",
    "454": "17",
    "455": "18",
    "456": "19",
    "457": "20",
    "458": "21",
    "459": "22",
    "460": "23",
    "461": "24",
    "462": "25",
    "463": "15",
    "464": "07",
}
MML_PLIEGO = "465"

# Mínimo de municipalidades focales esperadas en el año en curso (Cusco 116 + Ica 43 = 159;
# el plan fija al menos 155 y confirmar contra MEF del año en curso).
EXPECTED_FOCAL_MUNIS_CURRENT = 159
MIN_FOCAL_MUNIS_CURRENT = 155

SERIES_START_YEAR = 2012
COMPARATORS_START_YEAR = 2012
COMPARATORS_END_YEAR = 2025
NUM_COMPARATORS = 10
BASE_IPC_YEAR = 2025

# Nombre oficial del Rubro 18 en SIAF-MEF (nunca rotular como "canon" a secas).
RUBRO18_NOMBRE_OFICIAL = (
    "Canon y sobrecanon, regalías, renta de aduanas y participaciones"
)

# Conceptos de transferencias acreditadas (Rubro 18) que conforman el indicador
# "Canon, regalías y FOCAM (transferencias)" y el ranking de departamentos comparadores.
# Mapeo: codigo_recurso (3 dígitos) -> (nombre_legible, grupo_concepto).
# Quedan fuera explícitamente: Renta de Aduanas (352), Plan de Incentivos (507),
# FONCOR (892), Participaciones (FONIPREL 395, COFIDE 292, FIDT 876, FED 667,
# Ley 15686 478, Seguridad Ciudadana 495, BOI 500, FORSUR 449, PMM 451,
# Fondo Igualdad 455, Utilidades Mineras 009), Fondos (FONIE 529, Mi Riego 524,
# Desastres 815, APP 695), Fideicomiso Regional (407) y Saldos (459).
CANON_REGALIAS_FOCAM_RECURSOS: dict[str, tuple[str, str]] = {
    "090": ("Canon minero", "Canon minero"),
    "363": ("Canon gasífero – Regalías", "Canon gasífero"),
    "232": ("Canon gasífero – Renta", "Canon gasífero"),
    "353": ("Canon y sobrecanon petrolero", "Canon petrolero"),
    "556": ("Canon y sobrecanon – Impuesto a la renta", "Canon petrolero"),
    "230": ("Canon hidroenergético", "Canon hidroenergético"),
    "231": ("Canon pesquero – Impuesto a la renta", "Canon pesquero"),
    "355": ("Canon pesquero – Derechos de pesca", "Canon pesquero"),
    "354": ("Canon forestal", "Canon forestal"),
    "406": ("Canon regional", "Canon regional"),
    "208": ("Regalía minera", "Regalías"),
    "733": ("Regalía contractual", "Regalías"),
    "209": ("FOCAM – Fondo de Desarrollo de Camisea", "FOCAM"),
}

MONTH_COLUMNS = [
    ("MONTO_DEVENGADO_ENERO", 1),
    ("MONTO_DEVENGADO_FEBRERO", 2),
    ("MONTO_DEVENGADO_MARZO", 3),
    ("MONTO_DEVENGADO_ABRIL", 4),
    ("MONTO_DEVENGADO_MAYO", 5),
    ("MONTO_DEVENGADO_JUNIO", 6),
    ("MONTO_DEVENGADO_JULIO", 7),
    ("MONTO_DEVENGADO_AGOSTO", 8),
    ("MONTO_DEVENGADO_SEPTIEMBRE", 9),
    ("MONTO_DEVENGADO_OCTUBRE", 10),
    ("MONTO_DEVENGADO_NOVIEMBRE", 11),
    ("MONTO_DEVENGADO_DICIEMBRE", 12),
]

# Clasificación de CUI genéricos (catálogo SIAF-MEF 2000xxx-2001xxx, p. ej. 2001621 Estudios de pre-inversión)
GENERIC_CUI_MIN = 2_000_000
GENERIC_CUI_MAX = 2_001_999

# Umbrales por defecto para la alerta "PIM alto con devengado bajo"
DEFAULT_ALERT_MIN_PIM_MILLONES = 5.0
DEFAULT_ALERT_MAX_AVANCE_PCT = 50.0

# Límite máximo por archivo JSON particionado de proyectos (< 1 MB)
MAX_PROYECTOS_JSON_BYTES = 900_000

