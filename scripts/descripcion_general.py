#!/usr/bin/env python3
"""
Generador de la Descripción General de FUENTES (ICETEX).

Recorre recursivamente la carpeta FUENTES, detecta cada fuente (archivo o
carpeta que representa una base de datos) y genera un catálogo Markdown con
las columnas estándar:

    fuente | carpeta | publica | contenido | url_descarga | frecuencia |
    fecha_corte | fecha_disponible | ultimo_archivo | cobertura |
    desagregacion | llaves_cruce | formato | datos_personales |
    uso_actual | estado_fuente | calidad

Los valores se infieren del contenido real (encabezados, fechas, patrones)
y se pueden sobrescribir con `_catalog.yaml`, `_catalog.json` o
`catalogo_fuentes.csv` ubicados en la raíz de FUENTES.

El campo `frecuencia` se deja INTENCIONALMENTE VACÍO en cada ejecución para
llenarlo a mano con el equipo. Ningún override lo toca.

Además lee todos los `LEEME.txt` (o `README.txt` / `LEEME.md`) que encuentre en
la carpeta analizada, en `RUTA_DESTINO_DEFECTO` y en la carpeta de salida.

Soporta DOS formatos de LEEME:

  1) Formato histórico (línea a línea):
         datos.csv https://.../datos.csv
         URL general: https://.../portal

  2) Formato de bloques etiquetados (NUEVO):
         Documento: Establecimientos_Sedes_Pub_2025.xlsx
         URL: https://.../Establecimientos_Sedes_Pub_2025.xlsx
         Periodo: 2015 hasta 2025

El campo `Periodo` se normaliza automáticamente:

    '2015 hasta 2025'            → cobertura = '2015 - 2025'
    '2020 hasta el 2022'         → cobertura = '2020 - 2022'
    '2015 - 2025' / '2015–2025'  → cobertura = '2015 - 2025'
    '2020'                        → cobertura = '2020'
    '18 de mayo de 2026'          → fecha_corte = '2026-05-18'
    '30 de septiembre de 2026'    → fecha_corte = '2026-09-30'
    '18/05/2026' / '2026-05-18'   → fecha_corte = '2026-05-18'

Uso:
    python catalogo_fuentes.py
    python catalogo_fuentes.py "C:\\...\\ICETEX" -o guia.md
    python catalogo_fuentes.py --skip-larger 100 --no-hashes
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import mimetypes
import re
import sys
from collections import Counter
from datetime import datetime
from os import walk
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Rutas por defecto
# ---------------------------------------------------------------------------
RUTA_ORIGEN_DEFECTO  = Path(r"C:\Users\daniel.alarcon.f\uniminuto.edu\G- Storage OEDE - VAC - FUENTES_T\PATENTES_SIC")
RUTA_DESTINO_DEFECTO = Path(r"C:\Users\daniel.alarcon.f\uniminuto.edu\G- Storage OEDE - VAC - FUENTES_T\PATENTES_SIC\Guia")
NOMBRE_SALIDA        = "DESCRIPCION_GENERAL_PATENTES_SIC.md"


# ---------------------------------------------------------------------------
# Configuración
# ---------------------------------------------------------------------------
CARPETAS_IGNORADAS = {
    '.git', '__pycache__', 'node_modules', 'venv', 'env', '.venv',
    '.idea', '.vscode', '.mypy_cache', '.pytest_cache', '.ruff_cache',
    'dist', 'build', 'target', '.next', '.cache', 'coverage',
}
IGNORADAS_LOWER = {c.lower() for c in CARPETAS_IGNORADAS}

# Nombres de archivo LEEME/README reconocidos
NOMBRES_LEEME = {
    'leeme.txt', 'leeme.md', 'leeme.rst',
    'readme.txt', 'readme.md', 'readme.rst',
}


def es_leeme(nombre: str) -> bool:
    """Acepta LEEME.txt y variantes como LEEME.txt.txt o README_v2.md."""
    low = nombre.lower()
    if low in NOMBRES_LEEME:
        return True
    return low.startswith(('leeme.', 'leeme_', 'readme.', 'readme_'))

EXT_FORMATO = {
    '.csv': 'CSV', '.tsv': 'TSV', '.xlsx': 'Excel', '.xls': 'Excel',
    '.xlsm': 'Excel (macros)', '.xlsb': 'Excel (binario)',
    '.parquet': 'Parquet', '.json': 'JSON', '.xml': 'XML',
    '.pdf': 'PDF', '.zip': 'ZIP', '.7z': '7z', '.rar': 'RAR',
    '.txt': 'TXT', '.md': 'MD', '.sql': 'SQL', '.py': 'Python',
    '.api': 'API',
}

EXT_DATOS = {'.csv', '.tsv', '.txt', '.xlsx', '.xls', '.xlsm', '.xlsb',
            '.parquet', '.json', '.xml', '.zip', '.7z', '.rar', '.pdf'}

# Clave reservada para una URL de descarga que aplica a todas las fuentes
CLAVE_URL_GENERAL = '__general__'

_RE_EXT_DATOS_LEEME = r'(?:csv|tsv|xlsx?|xlsm|xlsb|parquet|json|xml|pdf|zip|7z|rar)'
RE_NOMBRE_ARCHIVO = re.compile(
    rf"[\"'`](?P<q>[^\"'`\n]+?\.{_RE_EXT_DATOS_LEEME})[\"'`]"
    rf"|(?P<n>[\w\-.]+\.{_RE_EXT_DATOS_LEEME})\b",
    re.IGNORECASE)
RE_URL_GENERAL = re.compile(
    r'\b(general|generales|todos|todas|cualquier\s+archivo|aplica(?:ble)?\s+a)\b',
    re.IGNORECASE)

# NUEVO: nombre con extensión dentro de un texto libre (para 'Documento: ...')
RE_NOMBRE_CON_EXT = re.compile(
    rf"(?P<n>[\w\-. ]+?\.{_RE_EXT_DATOS_LEEME})\b",
    re.IGNORECASE)

EXT_SENSIBLES = {'.env', '.pem', '.key', '.crt', '.p12', '.pfx'}
NOMBRES_SENSIBLES = {'.env', 'id_rsa', 'id_dsa', 'credentials', 'secrets', 'passwords'}

# Patrones para inferir campos
RE_ANIO = re.compile(r'(20\d{2})')
RE_MES = re.compile(r'(0?[1-9]|1[0-2])')
RE_FECHA_EN_NOMBRE = re.compile(r'(20\d{2})[-_]?(0[1-9]|1[0-2])[-_]?(0[1-9]|[12]\d|3[01])')
RE_ENTIDAD_PUBLICA = re.compile(
    r'\b(ICETEX|ICFES|DANE|MinTIC|MinEducaci[oó]n|MinHacienda|MinSalud|MinTrabajo|'
    r'DNP|SNIES|SECOP|DIAN|UGPP|Banrep|Minciencias|SENA|DPS|Prosperidad|'
    r'(?:Departamento Administrativo|Ministerio|Instituto|Superintendencia|'
    r'Secretar[ií]a|Alcald[ií]a|Gobernaci[oó]n|Universidad|Fundaci[oó]n)'
    r'[^\\/|,;._\d]*)\b',
    re.IGNORECASE)
RE_URL = re.compile(r'https?://[^\s,;)\]]+')
# En LEEME también se aceptan rutas locales tipo file:///
RE_URL_LEEME = re.compile(r'(?:https?|file)://[^\s,;)\]<>"\']+', re.IGNORECASE)

# Dominios conocidos → entidad que publica (se evalúan en orden: más específico primero)
DOMINIO_ENTIDAD = (
    ('snies.mineducacion.gov.co', 'MinEducación (SNIES)'),
    ('icfes.gov.co', 'ICFES'),
    ('mineducacion.gov.co', 'MinEducación'),
    ('dane.gov.co', 'DANE'),
    ('datos.gov.co', 'datos.gov.co'),
    ('mintic.gov.co', 'MinTIC'),
    ('dnp.gov.co', 'DNP'),
)

# Contenedor típico de una biblioteca de fuentes: ...\FUENTES\ENTIDAD\...
RE_CARPETA_FUENTES = re.compile(r'fuentes?([-_ ].*)?$', re.IGNORECASE)

# Carpetas que describen el tipo de contenido, no al publicador
CARPETAS_NO_ENTIDAD = {
    'archivos', 'archivo', 'datos', 'data', 'fuentes', 'procesados',
    'procesado', 'processed', 'raw', 'crudo', 'limpios', 'diccionarios',
    'diccionario', 'guia', 'guias', 'etl', 'salidas', 'output', 'outputs',
    'descargas', 'downloads', 'tmp', 'temp', 'docs', 'documentos',
}

# Nombres de columna que sugieren llaves de cruce
COLUMNAS_LLAVE = {
    'divipola': 'DIVIPOLA', 'codigo_departamento': 'DIVIPOLA',
    'codigo_municipio': 'DIVIPOLA', 'cod_departamento': 'DIVIPOLA',
    'cod_municipio': 'DIVIPOLA', 'departamento_codigo': 'DIVIPOLA',
    'snies': 'SNIES', 'codigo_snies': 'SNIES', 'cod_snies': 'SNIES',
    'ies': 'SNIES', 'institucion': 'SNIES',
    'ciiu': 'CIIU', 'codigo_ciiu': 'CIIU',
    'cuoc': 'CUOC', 'codigo_cuoc': 'CUOC',
    'nit': 'NIT', 'documento': 'DOCUMENTO', 'cedula': 'DOCUMENTO',
}

COLUMNAS_DESAGREGACION = {
    'departamento': 'departamento', 'municipio': 'municipio',
    'ciudad': 'municipio', 'region': 'regional',
    'programa': 'programa', 'modalidad': 'programa',
    'ies': 'IES', 'institucion': 'IES',
    'empresa': 'empresa', 'sector': 'empresa',
}

COLUMNAS_PERSONALES = {
    'documento': 'número de documento', 'cedula': 'número de documento',
    'nombre': 'nombre', 'nombres': 'nombre', 'apellido': 'apellido',
    'apellidos': 'apellido', 'correo': 'correo electrónico',
    'email': 'correo electrónico', 'telefono': 'teléfono', 'celular': 'teléfono',
    'direccion': 'dirección', 'fecha_nacimiento': 'fecha de nacimiento',
    'genero': 'género', 'sexo': 'sexo', 'eps': 'EPS',
}

USO_ACTUAL_CATALOGO = {
    'icetex': 'Motor — eje de financiamiento educativo; indicador de desembolsos.',
    'desembolso': 'Motor — eje de financiamiento; indicador de desembolsos.',
    'beneficiario': 'Motor — eje de cobertura; indicador de beneficiarios.',
    'matricula': 'Motor — eje de acceso; indicador de matrícula.',
    'snies': 'Antena — eje de educación superior; indicador de matrícula.',
    'dane': 'Antena — eje demográfico; indicador de población.',
    'divipola': 'Antena — eje territorial; indicador de cobertura.',
    'empleo': 'Motor — eje laboral; indicador de empleabilidad.',
    'ciiu': 'Antena — eje económico; indicador de sector.',
}

# Campos que un override SÍ puede tocar.
# `frecuencia` está EXCLUIDA a propósito: se deja siempre vacía para llenarla a mano.
CAMPOS_OVERRIDEABLES = (
    'fuente', 'carpeta', 'publica', 'contenido', 'url_descarga',
    'fecha_corte', 'fecha_disponible', 'ultimo_archivo',
    'cobertura', 'desagregacion', 'llaves_cruce', 'formato',
    'datos_personales', 'uso_actual', 'estado_fuente', 'calidad',
)


# ===========================================================================
# Configuración del parser de LEEME con bloques etiquetados
# ===========================================================================
CLAVES_INICIO_BLOQUE = {
    'documento', 'document', 'archivo', 'file', 'fuente', 'nombre',
}

ETIQUETAS_LEEME = {
    'url': 'url', 'enlace': 'url', 'link': 'url', 'descarga': 'url',
    'periodo': 'periodo', 'período': 'periodo', 'cobertura': 'periodo',
    'anio': 'periodo', 'año': 'periodo',
    'fecha_corte': 'fecha_corte', 'fecha corte': 'fecha_corte',
    'publica': 'publica', 'entidad': 'publica', 'fuente': 'publica',
    'observacion': 'observacion', 'observación': 'observacion',
    'nota': 'observacion', 'comentario': 'observacion',
    'frecuencia': 'frecuencia', 'formato': 'formato',
    'desagregacion': 'desagregacion', 'desagregación': 'desagregacion',
    'nivel': 'desagregacion',
    'llave': 'llaves_cruce', 'llaves': 'llaves_cruce',
    'codigo': 'llaves_cruce', 'código': 'llaves_cruce',
    'datos personales': 'datos_personales',
    'licencia': 'licencia', 'contacto': 'contacto',
}

METADATOS_LEEME = {
    'fecha', 'consultado por', 'consultadopor', 'autor', 'responsable',
}


# ===========================================================================
# NUEVO: Normalización de "Periodo" (rango de años o fecha exacta)
# ===========================================================================
MESES_ES = {
    'enero': 1, 'febrero': 2, 'marzo': 3, 'abril': 4, 'mayo': 5, 'junio': 6,
    'julio': 7, 'agosto': 8, 'septiembre': 9, 'setiembre': 9, 'octubre': 10,
    'noviembre': 11, 'diciembre': 12,
}

RE_RANGO_ANIOS = re.compile(
    r'(20\d{2})\s*(?:hasta(?:\s+el)?|al|a|-|–|—)\s*(20\d{2})',
    re.IGNORECASE)

RE_FECHA_LARGA_ES = re.compile(
    r'(?P<d>\d{1,2})\s*(?:de\s+)?'
    r'(?P<m>enero|febrero|marzo|abril|mayo|junio|julio|agosto|'
    r'septiembre|setiembre|octubre|noviembre|diciembre)'
    r'\s*(?:de\s+|del\s+)?(?P<y>20\d{2})',
    re.IGNORECASE)
RE_FECHA_SLASH = re.compile(r'\b(?P<d>\d{1,2})[/-](?P<m>\d{1,2})[/-](?P<y>20\d{2})\b')
RE_FECHA_ISO = re.compile(r'\b(?P<y>20\d{2})-(?P<m>0[1-9]|1[0-2])-(?P<d>0[1-9]|[12]\d|3[01])\b')

RE_ANIO_SUELTO = re.compile(r'\b(20\d{2})\b')


def normalizar_periodo(valor: str) -> tuple[str, str]:
    """Convierte un 'Periodo' del LEEME en (cobertura_normalizada, fecha_corte)."""
    if not valor:
        return '', ''
    v = valor.strip()

    m = RE_FECHA_LARGA_ES.search(v)
    if m:
        d = int(m.group('d'))
        mes = MESES_ES.get(m.group('m').lower(), 0)
        y = int(m.group('y'))
        if mes and 1 <= d <= 31:
            return '', f"{y:04d}-{mes:02d}-{d:02d}"

    m = RE_FECHA_SLASH.search(v)
    if m:
        d, mes, y = int(m.group('d')), int(m.group('m')), int(m.group('y'))
        if 1 <= mes <= 12 and 1 <= d <= 31:
            return '', f"{y:04d}-{mes:02d}-{d:02d}"

    m = RE_FECHA_ISO.search(v)
    if m:
        return '', f"{m.group('y')}-{m.group('m')}-{m.group('d')}"

    m = RE_RANGO_ANIOS.search(v)
    if m:
        y1, y2 = int(m.group(1)), int(m.group(2))
        if y1 > y2:
            y1, y2 = y2, y1
        return f"{y1} - {y2}", ''

    anios = RE_ANIO_SUELTO.findall(v)
    if len(anios) == 1:
        return anios[0], ''

    return v, ''


# ===========================================================================
# Helpers
# ===========================================================================
def formatear_tamano(b: float) -> str:
    for unidad in ('B', 'KB', 'MB', 'GB', 'TB'):
        if b < 1024:
            return f"{b:.0f} B" if unidad == 'B' else f"{b:.1f} {unidad}"
        b /= 1024
    return f"{b:.1f} PB"


def formatear_numero(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def es_sensible(nombre: str) -> bool:
    low = nombre.lower()
    if low in NOMBRES_SENSIBLES:
        return True
    return any(low.endswith(ext) for ext in EXT_SENSIBLES)


def detectar_encoding(ruta: Path, muestra_bytes: int = 65536) -> str:
    try:
        raw = ruta.open('rb').read(muestra_bytes)
    except OSError:
        return 'desconocido'
    if raw.startswith(b'\xef\xbb\xbf'):
        return 'utf-8-sig'
    if raw.startswith(b'\xff\xfe') or raw.startswith(b'\xfe\xff'):
        return 'utf-16'
    for enc in ('utf-8', 'latin-1', 'cp1252'):
        try:
            raw.decode(enc)
            return enc
        except UnicodeDecodeError:
            continue
    return 'binario'


def leer_texto(ruta: Path, max_bytes: int = 20_000_000) -> str | None:
    enc = detectar_encoding(ruta)
    if enc == 'binario':
        return None
    try:
        with ruta.open('rb') as fh:
            raw = fh.read(max_bytes)
        return raw.decode(enc, errors='replace')
    except OSError:
        return None


def contar_lineas(ruta: Path) -> int:
    try:
        with ruta.open('rb') as fh:
            return sum(1 for _ in fh)
    except OSError:
        return 0


def hash_archivo(ruta: Path, algoritmo: str = 'md5', bloque: int = 1 << 20) -> str:
    h = hashlib.new(algoritmo)
    try:
        with ruta.open('rb') as fh:
            for chunk in iter(lambda: fh.read(bloque), b''):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return '—'


def fecha_mtime(ruta: Path) -> str:
    try:
        return datetime.fromtimestamp(ruta.stat().st_mtime).strftime('%Y-%m-%d')
    except OSError:
        return '—'


# ===========================================================================
# NUEVO: Utilidades para detectar periodos/fechas DENTRO de los datos
# ===========================================================================
# Igual que en diccionario_datos2.py: normaliza cadenas de fecha en español
MESES_ES_MAP = {
    "enero": "january", "febrero": "february", "marzo": "march", "abril": "april",
    "mayo": "may", "junio": "june", "julio": "july", "agosto": "august",
    "septiembre": "september", "setiembre": "september", "octubre": "october",
    "noviembre": "november", "diciembre": "december",
    "ene": "jan", "feb": "feb", "abr": "apr", "jun": "jun", "jul": "jul",
    "ago": "aug", "sep": "sep", "sept": "sep", "oct": "oct", "nov": "nov", "dic": "dec",
}
DIAS_ES = [
    "lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo",
    "lun", "mie", "jue", "vie", "sab", "dom",
]
DIAS_EN = [
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "mon", "tue", "tues", "wed", "thu", "thur", "thurs", "fri", "sat", "sun",
]
ZONAS_HORARIAS = ["gmt", "utc", "cet", "cest", "est", "edt", "pst", "pdt",
                "cst", "cdt", "mst", "mdt", "bst", "ist"]
FECHA_MIN = datetime(1900, 1, 1)
FECHA_MAX = datetime(2100, 12, 31)


def _sin_acentos(texto: str) -> str:
    import unicodedata
    return "".join(
        c for c in unicodedata.normalize("NFD", texto)
        if unicodedata.category(c) != "Mn"
    )


def _limpiar_cadena_fecha(s: str) -> str:
    t = str(s).lower().strip()
    t = _sin_acentos(t)
    for dia in sorted(DIAS_ES + DIAS_EN, key=len, reverse=True):
        t = re.sub(rf"\b{re.escape(dia)}\b\.?", " ", t)
    t = re.sub(r"(\d+)(st|nd|rd|th)\b", r"\1", t)
    t = re.sub(r"\bde\b", " ", t)
    for z in ZONAS_HORARIAS:
        t = re.sub(rf"\b{re.escape(z)}\b\.?", " ", t)
    for es, en in sorted(MESES_ES_MAP.items(), key=lambda kv: -len(kv[0])):
        t = re.sub(rf"\b{re.escape(es)}\.?(?=\s|\d|$)", en, t)
    t = t.replace(",", " ")
    t = re.sub(r"\s+", " ", t).strip()
    return t


# Patrones baratos (sin pandas) para reconocer fechas en una muestra de valores
_RE_ISO = re.compile(r'^\d{4}-\d{1,2}(-\d{1,2})?$')
_RE_DMY = re.compile(r'^\d{1,2}[/-]\d{1,2}[/-]\d{2,4}$')
_RE_YMD_COMPACT = re.compile(r'^\d{8}$')
_RE_ANIO_SOLO = re.compile(r'^(19|20)\d{2}$')


def _parse_fecha_valor(s: str) -> datetime | None:
    """Intenta convertir un único valor a datetime usando los patrones conocidos."""
    if s is None:
        return None
    t = str(s).strip()
    if not t:
        return None

    # ISO yyyy-mm-dd / yyyy-mm
    m = re.match(r'^(\d{4})-(\d{1,2})(?:-(\d{1,2}))?$', t)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3) or 1)
        try:
            return datetime(y, mo, d)
        except ValueError:
            return None

    # d/m/yyyy o d-m-yyyy
    m = re.match(r'^(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})$', t)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 100:
            y += 2000 if y < 70 else 1900
        # Heurística: si el primer número > 12, es día; si el segundo > 12, es mes
        if d > 12 and mo <= 12:
            pass
        elif mo > 12 and d <= 12:
            d, mo = mo, d
        try:
            return datetime(y, mo, d)
        except ValueError:
            return None

    # yyyymmdd
    m = re.match(r'^(\d{4})(\d{2})(\d{2})$', t)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            return datetime(y, mo, d)
        except ValueError:
            return None

    # Fecha en español con mes textual
    t_limpio = _limpiar_cadena_fecha(t)
    m = re.match(
        r'^(\d{1,2})[ -]([a-z]+)[ -](\d{2,4})(?:[ T](\d{1,2}):(\d{2}))?$',
        t_limpio)
    if m:
        d = int(m.group(1))
        mes_txt = m.group(2)[:3]
        meses_abrev = {
            'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6,
            'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12,
        }
        mo = meses_abrev.get(mes_txt)
        y = int(m.group(3))
        if y < 100:
            y += 2000
        if mo:
            try:
                return datetime(y, mo, d)
            except ValueError:
                return None

    return None


def _parse_anio_valor(s: str) -> int | None:
    """Devuelve el año si el valor es un año suelto (1900-2100)."""
    if s is None:
        return None
    t = str(s).strip()
    if re.match(r'^(19|20)\d{2}$', t):
        y = int(t)
        if 1900 <= y <= 2100:
            return y
    return None


# Nombres de columna que sugieren año
COLUMNAS_ANIO = re.compile(
    r'\b(anio|año|year|vigencia|periodo|período|ano)\b', re.IGNORECASE)
# Nombres de columna que sugieren fecha completa
COLUMNAS_FECHA = re.compile(
    r'\b(fecha|date|fec_|fec\b|fch|f_nac|fec_nac)', re.IGNORECASE)


# ===========================================================================
# Lectura de estructura (encabezados + muestra de valores) por tipo
# ===========================================================================
MAX_FILAS_MUESTRA = 500      # filas a muestrear por tabla
MAX_VALORES_COL = 50         # valores por columna para test de tipo


def leer_encabezado_csv(ruta: Path, muestra_filas: int = MAX_FILAS_MUESTRA
                        ) -> tuple[list[str], int, str, dict[str, list[str]]]:
    enc = detectar_encoding(ruta)
    if enc == 'binario':
        return [], 0, ',', {}
    muestra = leer_texto(ruta, max_bytes=65536) or ''
    if not muestra:
        return [], 0, ',', {}
    try:
        dialect = csv.Sniffer().sniff(muestra[:4096], delimiters=",;\t|")
        delim = dialect.delimiter
    except csv.Error:
        delim = ',' if muestra.count(',') >= muestra.count(';') else ';'
    try:
        with ruta.open('r', encoding=enc, errors='replace', newline='') as fh:
            reader = csv.reader(fh, delimiter=delim)
            encabezado = next(reader, [])
            filas = 0
            muestras: dict[str, list[str]] = {c: [] for c in encabezado}
            for row in reader:
                filas += 1
                if filas <= muestra_filas:
                    for i, c in enumerate(encabezado):
                        if i < len(row) and row[i]:
                            if len(muestras[c]) < MAX_VALORES_COL:
                                muestras[c].append(row[i])
    except OSError:
        return [], 0, delim, {}
    return [c.strip() for c in encabezado], filas, delim, muestras


def leer_encabezado_excel(ruta: Path, muestra_filas: int = MAX_FILAS_MUESTRA
                        ) -> tuple[list[str], int, int, dict[str, list[str]]]:
    try:
        import openpyxl  # type: ignore
    except ImportError:
        return [], 0, 0, {}
    try:
        wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
        ws = wb[wb.sheetnames[0]]
        encabezado = next(ws.iter_rows(min_row=1, max_row=1, values_only=True), ())
        cols = [str(c).strip() for c in encabezado if c is not None]
        filas = (ws.max_row or 1) - 1
        n_hojas = len(wb.sheetnames)
        muestras: dict[str, list[str]] = {c: [] for c in cols}
        contador = 0
        for row in ws.iter_rows(min_row=2, max_row=1 + muestra_filas,
                                values_only=True):
            contador += 1
            for i, c in enumerate(cols):
                if i < len(row) and row[i] is not None:
                    if len(muestras[c]) < MAX_VALORES_COL:
                        muestras[c].append(str(row[i]))
        wb.close()
        return cols, filas, n_hojas, muestras
    except Exception:
        return [], 0, 0, {}


def leer_encabezado_parquet(ruta: Path) -> tuple[list[str], int, dict[str, list[str]]]:
    try:
        import pyarrow.parquet as pq  # type: ignore
        pf = pq.ParquetFile(ruta)
        cols = list(pf.schema_arrow.names)
        # Muestrear la primera fila para no cargar todo el archivo
        tabla = pf.read_row_group(0, columns=cols)
        muestras: dict[str, list[str]] = {c: [] for c in cols}
        if tabla.num_rows:
            for c in cols:
                col = tabla.column(c).to_pylist()
                for v in col[:MAX_VALORES_COL]:
                    if v is not None:
                        muestras[c].append(str(v))
        return cols, pf.metadata.num_rows, muestras
    except Exception:
        return [], 0, {}


def extraer_columnas_y_filas(ruta: Path
                            ) -> tuple[list[str], int, int, dict[str, list[str]]]:
    """Devuelve (columnas, filas, n_hojas, muestras_por_columna)."""
    ext = ruta.suffix.lower()
    if ext in {'.csv', '.tsv', '.txt'}:
        cols, filas, _, muestras = leer_encabezado_csv(ruta)
        return cols, filas, 0, muestras
    if ext in {'.xlsx', '.xlsm', '.xlsb', '.xls'}:
        return leer_encabezado_excel(ruta)
    if ext == '.parquet':
        cols, filas, muestras = leer_encabezado_parquet(ruta)
        return cols, filas, 0, muestras
    return [], 0, 0, {}


# ===========================================================================
# Parser genérico de LEEME con bloques etiquetados ("Campo: valor")
# ===========================================================================
def _normalizar_etiqueta(s: str) -> str:
    s = s.strip().lower()
    s = re.sub(r'\s+', ' ', s)
    return s


def _normalizar_nombre_archivo(n: str) -> str:
    n = n.lower()
    n = re.sub(r'\.[a-z0-9]{1,6}$', '', n)
    n = re.sub(r'[^\w]+', '', n)
    return n


def _parsear_etiquetas(texto: str) -> dict[str, str]:
    m = re.match(r'^\s*([^:]{1,40}?)\s*[:=]\s*(.*?)\s*$', texto)
    if not m:
        return {}
    clave = _normalizar_etiqueta(m.group(1))
    valor = m.group(2).strip()
    return {clave: valor}


def extraer_bloques_etiquetados(texto: str) -> tuple[list[dict], dict]:
    bloques: list[dict] = []
    globales: dict[str, str] = {}
    actual: dict[str, str] | None = None

    texto_norm = texto.replace('\r\n', '\n').replace('\r', '\n')
    for raw in texto_norm.split('\n'):
        linea = raw.strip()
        if not linea:
            continue

        pares = _parsear_etiquetas(linea)
        if not pares:
            if actual is not None and linea:
                actual['observacion'] = (
                    actual.get('observacion', '') + ' ' + linea
                ).strip()
            continue

        for clave, valor in pares.items():
            if clave in METADATOS_LEEME:
                globales[clave] = valor
                continue

            if clave in CLAVES_INICIO_BLOQUE:
                if actual and (actual.get('documento') or actual.get('url')):
                    bloques.append(actual)
                actual = {'documento': valor} if valor else {}
                continue

            campo = ETIQUETAS_LEEME.get(clave)
            if campo and actual is not None:
                actual[campo] = valor

    if actual and (actual.get('documento') or actual.get('url')):
        bloques.append(actual)

    return bloques, globales


def bloques_a_pistas(bloques: list[dict],
                        globales: dict[str, str],
                        archivos_reales: set[str]) -> dict[str, dict]:
    pistas: dict[str, dict] = {}
    general: dict = {}

    if globales.get('fecha'):
        general.setdefault('fecha_corte', globales['fecha'])

    indice_reales = {_normalizar_nombre_archivo(a): a for a in archivos_reales}

    for bloque in bloques:
        url = bloque.get('url', '').strip()
        publica = bloque.get('publica', '').strip()
        periodo = bloque.get('periodo', '').strip()
        observacion = bloque.get('observacion', '').strip()
        fecha_corte = bloque.get('fecha_corte', '').strip()
        doc = bloque.get('documento', '').strip()

        datos: dict[str, str] = {}
        if url:
            datos['url'] = url
        if publica:
            datos['publica'] = publica
        if observacion:
            datos['observacion'] = observacion
        if fecha_corte:
            datos['fecha_corte'] = fecha_corte

        if periodo:
            cobertura_norm, fecha_corte_periodo = normalizar_periodo(periodo)
            if cobertura_norm:
                datos['cobertura'] = cobertura_norm
            if fecha_corte_periodo:
                datos.setdefault('fecha_corte', fecha_corte_periodo)

        if not datos:
            continue

        m = RE_NOMBRE_CON_EXT.search(doc)
        if m:
            nombre = m.group('n').strip().lower()
            if nombre in archivos_reales:
                entrada = pistas.setdefault(nombre, {})
                for k, v in datos.items():
                    entrada.setdefault(k, v)
                continue

        candidato = indice_reales.get(_normalizar_nombre_archivo(doc))
        if candidato:
            entrada = pistas.setdefault(candidato.lower(), {})
            for k, v in datos.items():
                entrada.setdefault(k, v)
            continue

        for k, v in datos.items():
            general.setdefault(k, v)

    if general:
        pistas[CLAVE_URL_GENERAL] = general
    return pistas


# ===========================================================================
# LEEME / README → pistas {nombre_archivo: {url, publica, ...}}
# ===========================================================================
def _extraer_pares_leeme(texto: str,
                            archivos_reales: set[str] | None = None) -> dict[str, dict]:
    if re.search(r'^\s*(documento|document|archivo|file|fuente|nombre)\s*[:=]',
                texto, re.IGNORECASE | re.MULTILINE):
        bloques, globales = extraer_bloques_etiquetados(texto)
        if bloques:
            return bloques_a_pistas(bloques, globales, archivos_reales or set())

    resultado: dict[str, dict] = {}
    general: dict = {}

    def _publica(linea: str) -> str | None:
        m = RE_ENTIDAD_PUBLICA.search(linea)
        return m.group(1).strip() if m else None

    texto_norm = texto.replace('\r\n', '\n').replace('\r', '\n')
    ultimo_nombre: str | None = None

    for linea in texto_norm.split('\n'):
        urls = [u.rstrip('.,;') for u in RE_URL_LEEME.findall(linea)]
        sin_urls = RE_URL_LEEME.sub(' ', linea)
        nombres: list[str] = []
        for m in RE_NOMBRE_ARCHIVO.finditer(sin_urls):
            nombre = (m.group('q') or m.group('n')).strip().lower()
            if nombre and nombre not in nombres:
                nombres.append(nombre)

        if not urls:
            if nombres:
                ultimo_nombre = nombres[0]
            continue

        url = urls[0]
        datos: dict[str, str] = {'url': url}
        publica = _publica(linea)
        if publica:
            datos['publica'] = publica

        if RE_URL_GENERAL.search(sin_urls):
            for k, v in datos.items():
                general.setdefault(k, v)
            ultimo_nombre = None
            continue

        if nombres:
            for nombre in nombres:
                entrada = resultado.setdefault(nombre, {})
                for k, v in datos.items():
                    entrada.setdefault(k, v)
            ultimo_nombre = None
        elif ultimo_nombre:
            entrada = resultado.setdefault(ultimo_nombre, {})
            for k, v in datos.items():
                entrada.setdefault(k, v)
            ultimo_nombre = None
        else:
            remoto = url.split('/')[-1].split('?')[0].split('#')[0].lower()
            ext = f".{remoto.rsplit('.', 1)[-1]}" if '.' in remoto else ''
            if ext in EXT_DATOS:
                entrada = resultado.setdefault(remoto, {})
                for k, v in datos.items():
                    entrada.setdefault(k, v)
                entrada['_implicita'] = True
            else:
                for k, v in datos.items():
                    general.setdefault(k, v)

    if general:
        resultado[CLAVE_URL_GENERAL] = general
    return resultado


def recolectar_pistas_leeme(*rutas_base: Path) -> dict[str, dict]:
    raices: list[Path] = []
    for r in rutas_base:
        try:
            rr = r.expanduser().resolve()
        except OSError:
            continue
        if rr.is_dir() and rr not in raices:
            raices.append(rr)

    archivos: set[str] = set()
    leemes: list[Path] = []
    for raiz in raices:
        for root, dirs, files in walk(raiz, topdown=True, followlinks=False):
            dirs[:] = [d for d in dirs if d.lower() not in IGNORADAS_LOWER]
            for nombre in files:
                archivos.add(nombre.lower())
                if es_leeme(nombre):
                    p = Path(root) / nombre
                    if p not in leemes:
                        leemes.append(p)

    pistas: dict[str, dict] = {}
    general: dict = {}

    for p in leemes:
        texto = leer_texto(p, max_bytes=2_000_000)
        if not texto:
            continue
        for clave, valor in _extraer_pares_leeme(texto, archivos).items():
            valor = dict(valor)
            if clave == CLAVE_URL_GENERAL:
                for k, v in valor.items():
                    general.setdefault(k, v)
                continue
            if valor.pop('_implicita', False) and clave not in archivos:
                for k, v in valor.items():
                    general.setdefault(k, v)
                continue
            entrada = pistas.setdefault(clave, {})
            for k, v in valor.items():
                entrada.setdefault(k, v)

    if general:
        pistas[CLAVE_URL_GENERAL] = general
    return pistas


# ===========================================================================
# NUEVO: Inferencia de periodo/fecha desde los DATOS (no solo nombres)
# ===========================================================================
def extraer_fechas_de_muestras(muestras: dict[str, list[str]]
                                ) -> tuple[datetime | None, datetime | None]:
    """
    A partir de las muestras de valores por columna, devuelve:
        (min_fecha, max_fecha) encontradas en TODA la tabla.
    Prioriza columnas cuyo nombre sugiere fecha/año, pero también
    escanea todas si las específicas no arrojan nada.
    """
    if not muestras:
        return None, None

    columnas_fecha = [c for c in muestras if COLUMNAS_FECHA.search(c) or COLUMNAS_ANIO.search(c)]
    columnas_a_usar = columnas_fecha or list(muestras.keys())

    minimo: datetime | None = None
    maximo: datetime | None = None

    for col in columnas_a_usar:
        es_col_anio = bool(COLUMNAS_ANIO.search(col))
        for v in muestras.get(col, []):
            f = _parse_fecha_valor(v)
            if f is None and es_col_anio:
                anio = _parse_anio_valor(v)
                if anio is not None:
                    f = datetime(anio, 1, 1)
            if f is None or f < FECHA_MIN or f > FECHA_MAX:
                continue
            if minimo is None or f < minimo:
                minimo = f
            if maximo is None or f > maximo:
                maximo = f

    return minimo, maximo


def inferir_cobertura_desde_datos(muestras: dict[str, list[str]]) -> str | None:
    """Devuelve 'YYYY - YYYY' (o 'YYYY') si encuentra fechas; si no, None."""
    if not muestras:
        return None
    minimo, maximo = extraer_fechas_de_muestras(muestras)
    if minimo is None or maximo is None:
        return None
    y_min, y_max = minimo.year, maximo.year
    if y_min == y_max:
        return str(y_min)
    return f"{y_min} - {y_max}"


def inferir_fecha_corte_desde_datos(muestras: dict[str, list[str]]) -> str | None:
    """Devuelve la fecha máxima 'YYYY-MM-DD' si es fecha completa; None si no."""
    if not muestras:
        return None
    _, maximo = extraer_fechas_de_muestras(muestras)
    if maximo is None:
        return None
    # Solo devolvemos fecha_corte si al menos un valor era fecha completa
    # (no un año suelto) → comprobamos que exista un valor que se parsee como fecha
    tiene_fecha_completa = False
    for col, vals in muestras.items():
        for v in vals:
            f = _parse_fecha_valor(v)
            if f is not None:
                tiene_fecha_completa = True
                break
        if tiene_fecha_completa:
            break
    if not tiene_fecha_completa:
        return None
    return maximo.strftime('%Y-%m-%d')


# ===========================================================================
# Inferencia de cada columna del catálogo
# ===========================================================================
def inferir_fuente(ruta: Path, ruta_base: Path) -> str:
    base = ruta.stem if ruta.is_file() else ruta.name
    base = RE_FECHA_EN_NOMBRE.sub('', base)
    base = re.sub(r'[-_ ](v\d+|version\d*|\d{6,8})$', '', base, flags=re.IGNORECASE)
    base = re.sub(r'[_-]+', ' ', base).strip()
    return base or ruta.name


def inferir_carpeta(ruta: Path, ruta_base: Path) -> str:
    try:
        if ruta.is_file():
            return ruta.parent.relative_to(ruta_base).as_posix() or '.'
        return ruta.relative_to(ruta_base).as_posix() or '.'
    except ValueError:
        return '.'


def _parece_entidad(nombre: str) -> bool:
    if not nombre or nombre.lower() in CARPETAS_NO_ENTIDAD:
        return False
    if RE_FECHA_EN_NOMBRE.search(nombre):
        return False
    palabras = [p for p in re.split(r'[\s_-]+', nombre) if p]
    return any(p.isupper() or p[0].isupper() for p in palabras)


def _segmentos_ruta(ruta: Path, ruta_base: Path | None) -> list[str]:
    base = ruta_base or ruta.parent
    segmentos: list[str] = []
    try:
        segmentos.extend(ruta.relative_to(base).parts[:-1])
    except ValueError:
        pass
    actual = base
    for _ in range(4):
        if actual.name and actual.name not in segmentos:
            segmentos.append(actual.name)
        if actual.parent == actual:
            break
        actual = actual.parent
    return segmentos


def inferir_publica(ruta: Path, contenido: str | None,
                    pista: dict | None = None,
                    ruta_base: Path | None = None) -> str:
    if pista and pista.get('publica'):
        return pista['publica']

    texto = f"{ruta} {contenido[:4000] if contenido else ''}"

    m_url = RE_URL.search(texto)
    if m_url:
        url = m_url.group(0).lower()
        for dominio, entidad in DOMINIO_ENTIDAD:
            if dominio in url:
                return entidad
        dominio = re.sub(r'^https?://', '', url).split('/')[0].split(':')[0]
        return dominio[4:] if dominio.startswith('www.') else dominio

    for segmento in _segmentos_ruta(ruta, ruta_base):
        m = RE_ENTIDAD_PUBLICA.search(segmento)
        if m:
            return m.group(1).strip()
    m = RE_ENTIDAD_PUBLICA.search(ruta.name)
    if m:
        return m.group(1).strip()

    partes = ruta.parts
    for i in range(len(partes) - 2, -1, -1):
        if not RE_CARPETA_FUENTES.search(partes[i]):
            continue
        entidad = partes[i + 1]
        if _parece_entidad(entidad):
            return entidad
        break

    return '—'


def inferir_contenido(ruta: Path, columnas: list[str], n_hojas: int) -> str:
    ext = ruta.suffix.lower()
    if ext in {'.csv', '.tsv', '.txt', '.xlsx', '.xlsm', '.xlsb', '.xls', '.parquet'}:
        if columnas:
            muestra = ", ".join(f"`{c}`" for c in columnas[:5])
            extra = f" y {len(columnas) - 5} más" if len(columnas) > 5 else ""
            if n_hojas > 1:
                return f"Base de datos con {len(columnas)} columnas en {n_hojas} hojas ({muestra}{extra})."
            return f"Base de datos tabular con {len(columnas)} columnas ({muestra}{extra})."
    if ext == '.pdf':
        return "Documento PDF publicado."
    if ext == '.json':
        return "Archivo JSON de configuración o datos estructurados."
    if ext in {'.zip', '.7z', '.rar'}:
        return "Empaquetado con una o varias bases de datos."
    return f"Archivo {EXT_FORMATO.get(ext, ext)}."


def inferir_url_descarga(contenido: str | None) -> str:
    if not contenido:
        return '—'
    m = RE_URL.search(contenido)
    return m.group(0).rstrip('.,;') if m else '—'


def inferir_fecha_corte(columnas: list[str], contenido: str | None,
                        nombre: str,
                        muestras: dict[str, list[str]] | None = None) -> str:
    """
    Prioridad:
      1) Fecha completa encontrada DENTRO de los datos (fecha máxima).
      2) Fecha en el nombre del archivo o en el contenido textual.
      3) Año máximo en el nombre/contenido → se asume 31-dic.
      4) Columna con nombre de fecha → "según columna X".
    """
    # 1) Datos reales
    if muestras:
        fecha_datos = inferir_fecha_corte_desde_datos(muestras)
        if fecha_datos:
            return fecha_datos

    texto = f"{nombre} {(contenido or '')[:4000]}"
    fechas = RE_FECHA_EN_NOMBRE.findall(texto)
    if fechas:
        y, m, d = fechas[0]
        return f"{y}-{int(m):02d}-{int(d):02d}"
    anios = RE_ANIO.findall(texto)
    if anios:
        return f"{max(anios)}-12-31"
    for c in columnas:
        if 'fecha' in c.lower():
            return f"según columna `{c}`"
    return '—'


def inferir_fecha_disponible(ruta: Path) -> str:
    return fecha_mtime(ruta)


def inferir_ultimo_archivo(ruta: Path) -> str:
    if ruta.is_file():
        return f"`{ruta.name}` (descargado {fecha_mtime(ruta)})"
    return '—'


def inferir_cobertura(ruta: Path, columnas: list[str],
                        contenido: str | None,
                        muestras: dict[str, list[str]] | None = None) -> str:
    """
    Prioridad:
      1) Rango de años encontrado DENTRO de los datos.
      2) Años en el nombre del archivo.
      3) Años en el contenido textual.
      4) Columna con nombre de año → "según columna X".
    """
    # 1) Datos reales
    if muestras:
        cobertura_datos = inferir_cobertura_desde_datos(muestras)
        if cobertura_datos:
            return cobertura_datos

    # 2) Nombre del archivo
    anios = {int(a) for a in RE_ANIO.findall(ruta.name)}
    # 3) Contenido
    if not anios and contenido:
        anios = {int(a) for a in RE_ANIO.findall(contenido[:4000])}
    if anios:
        ordenados = sorted(anios)
        if len(ordenados) == 1:
            return str(ordenados[0])
        return f"{ordenados[0]} - {ordenados[-1]}"
    # 4) Nombre de columna
    for c in columnas:
        if 'anio' in c.lower() or 'año' in c.lower() or 'year' in c.lower():
            return f"según columna `{c}`"
    return '—'


def inferir_frecuencia(anios: set[int]) -> str:
    if len(anios) < 3:
        return '—'
    ordenados = sorted(anios)
    esperados = set(range(ordenados[0], ordenados[-1] + 1))
    if esperados - anios:
        return 'Anual (con interrupciones)'
    return 'Anual'


def inferir_desagregacion(columnas: list[str]) -> str:
    niveles = set()
    for c in columnas:
        cl = c.lower()
        for clave, nivel in COLUMNAS_DESAGREGACION.items():
            if clave in cl:
                niveles.add(nivel)
    if not niveles:
        return 'Nacional'
    return ', '.join(sorted(niveles))


def inferir_llaves_cruce(columnas: list[str]) -> str:
    llaves = set()
    for c in columnas:
        cl = c.lower()
        for clave, nombre in COLUMNAS_LLAVE.items():
            if clave in cl:
                llaves.add(f"{nombre} (`{c}`)")
    return ', '.join(sorted(llaves)) if llaves else '—'


def inferir_formato(ruta: Path) -> str:
    ext = ruta.suffix.lower()
    if ext in EXT_FORMATO:
        return EXT_FORMATO[ext]
    mt, _ = mimetypes.guess_type(ruta.name)
    return mt or ext or 'desconocido'


def inferir_datos_personales(columnas: list[str]) -> str:
    encontrados = set()
    for c in columnas:
        cl = c.lower()
        for clave, tipo in COLUMNAS_PERSONALES.items():
            if clave in cl:
                encontrados.add(tipo)
    if encontrados:
        return f"Sí ({', '.join(sorted(encontrados))})"
    return 'No'


def inferir_uso_actual(nombre: str, contenido: str | None) -> str:
    texto = f"{nombre} {(contenido or '')[:4000]}".lower()
    for clave, uso in USO_ACTUAL_CATALOGO.items():
        if clave in texto:
            return uso
    return '—'


def inferir_estado_fuente(nombre: str, contenido: str | None) -> str:
    texto = f"{nombre} {(contenido or '')[:2000]}".lower()
    if re.search(r'\b(descartad[ao]|obsolet[ao]|deprecad[ao])\b', texto):
        return 'descartada'
    if re.search(r'\b(candidat[ao]|por validar|a validar|pendiente)\b', texto):
        return 'candidata'
    return 'en FUENTES'


def inferir_calidad(columnas: list[str], filas: int) -> str:
    notas = []
    if filas == 0:
        notas.append('vacío (0 filas)')
    if columnas and len(set(columnas)) < len(columnas):
        notas.append('columnas duplicadas en encabezado')
    if columnas and any(not c.strip() for c in columnas):
        notas.append('columnas sin nombre')
    if not notas:
        return 'Sin observaciones automáticas'
    return '; '.join(notas)


# ===========================================================================
# Construcción del catálogo por fuente
# ===========================================================================
def construir_fila(ruta: Path, ruta_base: Path,
                contenido: str | None,
                skip_larger_mb: int,
                pistas_leeme: dict[str, dict],
                anios_carpeta: set[int] | None = None) -> dict:
    columnas, filas, n_hojas, muestras = (
        extraer_columnas_y_filas(ruta) if ruta.is_file() else ([], 0, 0, {})
    )

    nombre = ruta.name
    pista = dict(pistas_leeme.get(CLAVE_URL_GENERAL, {}))
    pista.update(pistas_leeme.get(nombre.lower())
                or pistas_leeme.get(ruta.stem.lower())
                or {})

    cobertura_pista = pista.get('cobertura')
    fecha_corte_pista = pista.get('fecha_corte')

    fila = {
        'fuente':           inferir_fuente(ruta, ruta_base),
        'carpeta':          inferir_carpeta(ruta, ruta_base),
        'publica':          inferir_publica(ruta, contenido, pista, ruta_base),
        'contenido':        inferir_contenido(ruta, columnas, n_hojas),
        'url_descarga':     pista.get('url', ''),
        'frecuencia':       inferir_frecuencia(anios_carpeta or set()),
        # NUEVO: ahora pasa 'muestras' a ambas funciones
        'fecha_corte':      fecha_corte_pista or inferir_fecha_corte(
                                columnas, contenido, nombre, muestras),
        'fecha_disponible': inferir_fecha_disponible(ruta),
        'ultimo_archivo':   inferir_ultimo_archivo(ruta),
        # NUEVO: idem
        'cobertura':        cobertura_pista or inferir_cobertura(
                                ruta, columnas, contenido, muestras),
        'desagregacion':    inferir_desagregacion(columnas),
        'llaves_cruce':     inferir_llaves_cruce(columnas),
        'formato':          inferir_formato(ruta),
        'datos_personales': inferir_datos_personales(columnas),
        'uso_actual':       inferir_uso_actual(nombre, contenido),
        'estado_fuente':    inferir_estado_fuente(nombre, contenido),
        'calidad':          inferir_calidad(columnas, filas),
        '_ruta':            ruta,
        '_tamano':          ruta.stat().st_size if ruta.is_file() else 0,
        '_filas':           filas,
        '_n_hojas':         n_hojas,
        '_hash':            hash_archivo(ruta) if ruta.is_file() else '—',
        '_columnas':        columnas,
    }

    obs = pista.get('observacion')
    if obs:
        base_calidad = fila['calidad']
        if base_calidad.startswith('Sin observaciones'):
            fila['calidad'] = f"LEEME: {obs}"
        else:
            fila['calidad'] = f"{base_calidad}; LEEME: {obs}"

    return fila


def es_fuente(ruta: Path) -> bool:
    if ruta.is_file() and not es_leeme(ruta.name):
        return ruta.suffix.lower() in EXT_DATOS
    return False


# ===========================================================================
# Carga de overrides del equipo
# ===========================================================================
def cargar_overrides(raiz: Path) -> dict:
    overrides: dict[str, dict] = {}
    p = raiz / '_catalog.json'
    if p.is_file():
        try:
            data = json.loads(p.read_text(encoding='utf-8'))
            for k, v in (data.get('sources') or {}).items():
                overrides[k] = v
        except Exception:
            pass
    for nombre in ('_catalog.yaml', '_catalog.yml'):
        p = raiz / nombre
        if p.is_file():
            try:
                import yaml  # type: ignore
                data = yaml.safe_load(p.read_text(encoding='utf-8')) or {}
                for k, v in (data.get('sources') or {}).items():
                    overrides[k] = v
            except ImportError:
                pass
            except Exception:
                pass
    for nombre in ('catalogo_fuentes.csv', '_catalog.csv'):
        p = raiz / nombre
        if p.is_file():
            try:
                with p.open('r', encoding='utf-8', errors='replace', newline='') as fh:
                    try:
                        dialect = csv.Sniffer().sniff(fh.read(4096), delimiters=',;')
                        fh.seek(0)
                        reader = csv.DictReader(fh, dialect=dialect)
                    except csv.Error:
                        fh.seek(0)
                        reader = csv.DictReader(fh)
                    for row in reader:
                        r = {(k or '').strip().lower(): (v or '').strip() for k, v in row.items()}
                        clave = r.get('fuente') or r.get('nombre') or ''
                        if clave:
                            overrides[clave] = r
            except Exception:
                pass
    return overrides


def aplicar_overrides(fila: dict, overrides: dict) -> dict:
    clave_fuente = fila['fuente']
    clave_ruta = str(fila.get('_ruta', ''))
    for clave in (clave_fuente, clave_ruta):
        ov = overrides.get(clave)
        if ov:
            for k in CAMPOS_OVERRIDEABLES:
                if k in ov and ov[k]:
                    fila[k] = ov[k]
            break
    return fila


# ===========================================================================
# Descubrimiento
# ===========================================================================
def descubrir_fuentes(ruta_base: Path) -> list[Path]:
    fuentes = []
    for root, dirs, files in walk(ruta_base, topdown=True, followlinks=False):
        dirs[:] = [d for d in dirs if d.lower() not in IGNORADAS_LOWER]
        raiz = Path(root)
        for nombre in files:
            p = raiz / nombre
            try:
                if es_fuente(p):
                    fuentes.append(p)
            except OSError:
                continue
    return fuentes


# ===========================================================================
# Renderizado del Markdown
# ===========================================================================
COLUMNAS_CATALOGO = [
    'fuente', 'carpeta', 'publica', 'contenido', 'url_descarga', 'frecuencia',
    'fecha_corte', 'fecha_disponible', 'ultimo_archivo', 'cobertura',
    'desagregacion', 'llaves_cruce', 'formato', 'datos_personales',
    'uso_actual', 'estado_fuente', 'calidad',
]

COLUMNAS_SIEMPRE = {'publica', 'frecuencia', 'url_descarga', 'cobertura'}

HEADERS_ES = {
    'fuente': 'Fuente',
    'carpeta': 'Carpeta',
    'publica': 'Publica',
    'contenido': 'Contenido',
    'url_descarga': 'URL descarga',
    'frecuencia': 'Frecuencia',
    'fecha_corte': 'Fecha de corte',
    'fecha_disponible': 'Fecha disponible',
    'ultimo_archivo': 'Último archivo',
    'cobertura': 'Cobertura',
    'desagregacion': 'Desagregación',
    'llaves_cruce': 'Llaves de cruce',
    'formato': 'Formato',
    'datos_personales': 'Datos personales',
    'uso_actual': 'Uso actual',
    'estado_fuente': 'Estado fuente',
    'calidad': 'Calidad',
}


def _escapar_celda(v: str) -> str:
    if v is None:
        return ''
    if v == '':
        return ''
    if v == '—':
        return '—'
    return str(v).replace('|', '\\|').replace('\n', ' ').strip()


def renderizar_catalogo_completo(filas: list[dict]) -> list[str]:
    out = []
    for f in filas:
        out.append(f"### `{f['fuente']}`\n")
        out.append("| Campo | Valor |")
        out.append("|---|---|")
        for c in COLUMNAS_CATALOGO:
            valor = f.get(c, '')
            if c in COLUMNAS_SIEMPRE or (valor not in ('', '—', None)):
                out.append(f"| `{c}` | {_escapar_celda(valor)} |")
        extras = []
        if f.get('_filas'):
            extras.append(('registros', formatear_numero(f['_filas'])))
        if f.get('_n_hojas'):
            extras.append(('hojas', str(f['_n_hojas'])))
        if f.get('_columnas'):
            extras.append(('columnas', str(len(f['_columnas']))))
        if f.get('_tamano'):
            extras.append(('tamaño', formatear_tamano(f['_tamano'])))
        if f.get('_hash') and f['_hash'] != '—':
            extras.append(('hash_md5', f['_hash'][:12] + '…'))
        for k, v in extras:
            out.append(f"| `{k}` | {_escapar_celda(v)} |")
        out.append("")
    return out


# ===========================================================================
# Generación del Markdown
# ===========================================================================
def generar_catalogo(ruta_input: str, salida: str | None,
                    profundidad: int = 0,
                    max_archivos: int = 0,
                    skip_larger_mb: int = 0,
                    con_hashes: bool = True) -> Path | None:
    ruta_base = Path(ruta_input).expanduser().resolve()
    if not ruta_base.is_dir():
        print(f"❌ La ruta '{ruta_base}' no es un directorio válido.")
        return None

    destino = (Path(salida).expanduser() if salida else RUTA_DESTINO_DEFECTO / NOMBRE_SALIDA)
    if not destino.is_absolute():
        destino = Path.cwd() / destino

    print(f"🔍 Analizando FUENTES: {ruta_base}")
    overrides = cargar_overrides(ruta_base)
    pistas_leeme = recolectar_pistas_leeme(
        ruta_base, RUTA_DESTINO_DEFECTO, destino.parent)
    if pistas_leeme:
        n_pistas = len([k for k in pistas_leeme if k != CLAVE_URL_GENERAL])
        extra = " + 1 URL general" if CLAVE_URL_GENERAL in pistas_leeme else ""
        print(f"📖 LEEME/README: {n_pistas} pista(s) archivo→URL{extra}.")

    rutas = descubrir_fuentes(ruta_base)
    if max_archivos > 0:
        rutas = rutas[:max_archivos]
    print(f"📄 {len(rutas)} fuentes detectadas. Construyendo catálogo…")

    anios_por_carpeta: dict[Path, set[int]] = {}
    for r in rutas:
        anios_por_carpeta.setdefault(r.parent, set()).update(
            int(a) for a in RE_ANIO.findall(r.name))

    filas = []
    for i, ruta in enumerate(rutas, 1):
        try:
            contenido = leer_texto(ruta, max_bytes=400_000) if ruta.suffix.lower() in {'.csv', '.tsv', '.json', '.txt', '.md', '.xml'} else None
            if skip_larger_mb > 0 and ruta.stat().st_size > skip_larger_mb * 1024 * 1024:
                contenido = None
            fila = construir_fila(ruta, ruta_base, contenido, skip_larger_mb,
                                pistas_leeme, anios_por_carpeta.get(ruta.parent))
            fila = aplicar_overrides(fila, overrides)
            filas.append(fila)
        except Exception as e:
            print(f"  ⚠️  Error en {ruta.name}: {e.__class__.__name__}")
        if i % 20 == 0:
            print(f"   … {i}/{len(rutas)} procesadas")

    orden_estado = {'en FUENTES': 0, 'candidata': 1, 'descartada': 2}
    filas.sort(key=lambda f: (orden_estado.get(f['estado_fuente'], 3),
                            f['carpeta'].lower(), f['fuente'].lower()))

    total = len(filas)
    estados = Counter(f['estado_fuente'] for f in filas)
    formatos = Counter(f['formato'] for f in filas)
    con_personales = sum(1 for f in filas if f['datos_personales'].startswith('Sí'))

    md: list[str] = []
    nombre = ruta_base.name or str(ruta_base.anchor)
    md.append(f"# 🗂️ Descripción General — `{nombre}`\n")
    md.append(f"> Generado automáticamente el **{datetime.now():%Y-%m-%d %H:%M}** "
            f"analizando `{ruta_base}`.\n")

    md.append("## 🧭 Resumen ejecutivo\n")
    md.append(f"- **Ruta analizada:** `{ruta_base}`")
    md.append(f"- **Fuentes detectadas:** {formatear_numero(total)}")
    if estados:
        md.append(f"- **Estados:** " + " · ".join(f"{k}: {v}" for k, v in estados.items()))
    if formatos:
        md.append(f"- **Formatos:** " + ", ".join(f"`{k}` ({v})" for k, v in formatos.most_common(8)))
    md.append(f"- **Con datos personales:** {con_personales} de {total}")
    if pistas_leeme:
        n_pistas = len([k for k in pistas_leeme if k != CLAVE_URL_GENERAL])
        extra = " + 1 URL general" if CLAVE_URL_GENERAL in pistas_leeme else ""
        md.append(f"- **LEEME/README leídos:** {n_pistas} pista(s) archivo→URL{extra} aplicadas.")
    if overrides:
        md.append(f"- **Overrides aplicados:** {len(overrides)} (desde `_catalog.*` o `catalogo_fuentes.csv`)")
    md.append("")

    md.append("## 📊 Tabla resumen del catálogo\n")
    md.append("Columnas estándar del catálogo de fuentes:\n")
    md.append("| Columna | Qué se registra |")
    md.append("|---|---|")
    descripciones = {
        'fuente': 'Nombre de la base',
        'carpeta': 'Carpeta en FUENTES',
        'publica': 'Entidad que la publica',
        'contenido': 'Qué contiene, en una frase',
        'url_descarga': 'Dirección exacta de descarga',
        'frecuencia': 'Cada cuánto se actualiza (heurística anual; ajustar a mano)',
        'fecha_corte': 'Fecha de corte de la última versión publicada',
        'fecha_disponible': 'Fecha en que esa versión quedó disponible',
        'ultimo_archivo': 'Último archivo en FUENTES y su fecha de descarga',
        'cobertura': 'Periodo que cubre',
        'desagregacion': 'Nacional, departamento, municipio, IES, programa, empresa',
        'llaves_cruce': 'DIVIPOLA, código SNIES, CIIU, CUOC, NIT u otra',
        'formato': 'CSV, Excel, PDF, API, parquet',
        'datos_personales': 'Sí o no, y cuáles',
        'uso_actual': 'Eje e indicador del Motor, Antena u otro proyecto',
        'estado_fuente': '`en FUENTES`, `candidata` o `descartada`',
        'calidad': 'Vacíos, cambios de definición, rezagos',
    }
    for c in COLUMNAS_CATALOGO:
        md.append(f"| `{c}` | {descripciones.get(c, '—')} |")
    md.append("")

    md.append("## 📋 Catálogo completo (detalle por fuente)\n")
    md.extend(renderizar_catalogo_completo(filas))

    md.append("---")
    contenido_md = "\n".join(md) + "\n"

    destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        destino.write_text(contenido_md, encoding="utf-8")
    except OSError as e:
        print(f"❌ No se pudo escribir '{destino}': {e}")
        return None
    print(f"✅ Descripción generada en: {destino.resolve()}")
    return destino


# ===========================================================================
# CLI
# ===========================================================================
def main() -> None:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')

    parser = argparse.ArgumentParser(
        description="Genera la Descripción General de FUENTES (ICETEX) "
                    "con las 17 columnas estándar del catálogo de fuentes.")
    parser.add_argument("ruta", nargs="?",
                        help=f"Carpeta FUENTES a analizar (por defecto: {RUTA_ORIGEN_DEFECTO})")
    parser.add_argument("-o", "--output",
                        help=f"Archivo .md de salida (por defecto: {RUTA_DESTINO_DEFECTO / NOMBRE_SALIDA})")
    parser.add_argument("-d", "--depth", type=int, default=0,
                        help="Profundidad máx. (0 = sin límite)")
    parser.add_argument("--max-files", type=int, default=0,
                        help="Máximo de archivos a catalogar (0 = sin límite)")
    parser.add_argument("--skip-larger", type=int, default=0,
                        help="No leer archivos mayores a N MB para inferencia (0 = sin límite)")
    parser.add_argument("--no-hashes", action="store_true",
                        help="No calcular MD5")
    args = parser.parse_args()

    ruta = args.ruta or str(RUTA_ORIGEN_DEFECTO)
    if not Path(ruta).expanduser().is_dir():
        print(f"⚠️  La ruta no existe:\n   {ruta}")
        ruta = input("Ingresa la carpeta FUENTES:\n> ").strip()
        if not ruta:
            print("❌ Debes indicar una ruta.")
            sys.exit(1)

    salida = args.output or str(RUTA_DESTINO_DEFECTO / NOMBRE_SALIDA)
    generar_catalogo(
        ruta, salida,
        profundidad=args.depth,
        max_archivos=args.max_files,
        skip_larger_mb=args.skip_larger,
        con_hashes=not args.no_hashes,
    )


if __name__ == "__main__":
    main()