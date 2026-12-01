"""
Generador de catálogo / diccionario de datos en Markdown.
 
Uso básico (usa las rutas por defecto):
    python diccionario_datos2.py
 
Uso con argumentos:
    python diccionario_datos.py --origen "C:\\ruta\\fuentes" --destino "C:\\ruta\\salida"
    python diccionario_datos.py --muestras            # incluye muestras (las columnas sensibles siguen ocultas)
    python diccionario_datos.py --muestras --sin-enmascarar   # incluye TODO (¡cuidado con datos personales!)
 
Restringir a carpetas específicas:
    python diccionario_datos2.py --carpetas Archivos Procesados
"""
import argparse
import codecs
import csv
import io
import json
import re
import sys
import unicodedata
import warnings
import zipfile
from datetime import datetime
from pathlib import Path
 
import pandas as pd
 
# ---------------------------------------------------------
# CONFIGURACIÓN POR DEFECTO
# ---------------------------------------------------------
RUTA_ORIGEN_DEFECTO  = Path(r"C:\Users\daniel.alarcon.f\uniminuto.edu\G- Storage OEDE - VAC - FUENTES_T\PATENTES_SIC\Archivos")
RUTA_DESTINO_DEFECTO = Path(r"C:\Users\daniel.alarcon.f\uniminuto.edu\G- Storage OEDE - VAC - FUENTES_T\PATENTES_SIC\Diccionarios")
NOMBRE_SALIDA = "DICCIONARIO_DATOS_PATENTES_SIC.md"
 
# Se agregó ".txt" a las extensiones permitidas
EXTENSIONES_PERMITIDAS = {".csv", ".txt", ".xlsx", ".xls", ".xlsm", ".parquet", ".json", ".xml", ".zip"}
EXTENSIONES_INTERNAS_ZIP = EXTENSIONES_PERMITIDAS - {".zip"}
 
NULOS_DISFRAZADOS = {"", "n/a", "na", "n.a.", "null", "none", "nan", "-", "--", "s/d", "sd"}
 
PATRON_SENSIBLE = re.compile(
    r"(documento|identificaci|cedula|\bcc\b|\bti\b|\bdni\b|pasaporte|nombre|apellido|"
    r"correo|e-?mail|mail|telefono|celular|movil|direccion|domicilio|nit\b|"
    r"nacimiento|fecha_?nac|genero|sexo|etnia|discapacidad)",
    re.IGNORECASE,
)
 
FILE_ATTRIBUTE_OFFLINE = 0x1000
FILE_ATTRIBUTE_RECALL_ON_OPEN = 0x40000
FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS = 0x400000
ATRIBUTOS_SOLO_EN_LINEA = (
    FILE_ATTRIBUTE_OFFLINE | FILE_ATTRIBUTE_RECALL_ON_OPEN | FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS
)
 
# ---------------------------------------------------------
# TABLAS DE NORMALIZACIÓN PARA FECHAS
# ---------------------------------------------------------
MESES_ES = {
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
 
FECHA_MIN = pd.Timestamp("1900-01-01")
FECHA_MAX = pd.Timestamp("2100-12-31")
 
 
# ---------------------------------------------------------
# UTILIDADES
# ---------------------------------------------------------
class FuenteNoTabularError(ValueError):
    """El archivo/miembro no contiene datos tabulares interpretables."""
 
 
def sin_acentos(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )
 
 
def es_columna_sensible(nombre: str) -> bool:
    return bool(PATRON_SENSIBLE.search(sin_acentos(str(nombre))))
 
 
def esc_md(texto) -> str:
    t = str(texto).replace("\r", " ").replace("\n", " ").replace("`", "'")
    return t.replace("|", "\\|").strip()
 
 
def es_solo_en_linea(ruta: Path) -> bool:
    try:
        attrs = getattr(ruta.stat(), "st_file_attributes", 0)
        return bool(attrs & ATRIBUTOS_SOLO_EN_LINEA)
    except OSError:
        return False
 
 
def ruta_oculta(ruta: Path, base: Path) -> bool:
    try:
        partes = ruta.relative_to(base).parts
    except ValueError:
        partes = ruta.parts
    return any(p.startswith(".") for p in partes)
 
 
def deduplicar_nombres(nombres) -> list[str]:
    vistos: dict[str, int] = {}
    resultado = []
    for i, n in enumerate(nombres):
        base = "" if pd.isna(n) else str(n).strip()
        if not base or base.lower().startswith("unnamed:"):
            base = f"columna_{i + 1}"
        if base in vistos:
            vistos[base] += 1
            resultado.append(f"{base}_{vistos[base]}")
        else:
            vistos[base] = 1
            resultado.append(base)
    return resultado
 
 
def _etiqueta_incidencia(nombre_tabla: str, rel: str) -> str:
    return nombre_tabla if " :: " in nombre_tabla else f"{rel} :: {nombre_tabla}"
 
 
# ---------------------------------------------------------
# CARGA
# ---------------------------------------------------------
def detectar_codificacion_y_separador(crudo: bytes) -> tuple[str, str]:
    if crudo.startswith((b"\xff\xfe", b"\xfe\xff")):
        codificacion = "utf-16"
        texto = crudo[:65536].decode("utf-16", errors="replace")
    else:
        muestra = crudo[:65536]
        if b"\x00" in muestra:
            raise ValueError("el archivo no parece texto (contiene bytes nulos): ¿está dañado o es binario?")
        codificacion = "utf-8-sig"
        try:
            decodificador = codecs.getincrementaldecoder("utf-8-sig")()
            texto = decodificador.decode(muestra, final=False)
        except UnicodeDecodeError:
            codificacion = "latin-1"
            texto = muestra.decode("latin-1")
 
    try:
        sep = csv.Sniffer().sniff(texto, delimiters=",;\t|").delimiter
    except csv.Error:
        primera = texto.splitlines()[0] if texto else ""
        sep = max(",;\t|", key=primera.count)
    return codificacion, sep
 
 
def detectar_fila_encabezado(crudo: pd.DataFrame, max_filas: int = 15) -> int:
    ventana = crudo.head(max_filas)
    conteos = ventana.notna().sum(axis=1)
    if conteos.empty or conteos.max() == 0:
        return 0
    umbral = conteos.max() * 0.6
    for idx, c in conteos.items():
        if c >= umbral:
            return int(idx)
    return 0
 
 
def cargar_excel(fuente, nombre_archivo: str) -> list[tuple[str, pd.DataFrame, str]]:
    resultados = []
    with pd.ExcelFile(fuente) as xls:
        hojas = xls.sheet_names
        for hoja in hojas:
            nombre = f"{nombre_archivo} [Hoja: {hoja}]" if len(hojas) > 1 else nombre_archivo
            crudo = pd.read_excel(xls, sheet_name=hoja, header=None, dtype=str)
            crudo = crudo.dropna(how="all").dropna(axis=1, how="all").reset_index(drop=True)
            if crudo.empty:
                resultados.append((nombre, pd.DataFrame(), "Hoja vacía"))
                continue
            fila_enc = detectar_fila_encabezado(crudo)
            columnas = deduplicar_nombres(crudo.iloc[fila_enc].tolist())
            df = crudo.iloc[fila_enc + 1:].copy()
            df.columns = columnas
            df = df.reset_index(drop=True)
            nota = f"Encabezado detectado en la fila {fila_enc + 1} de la hoja" if fila_enc > 0 else ""
            resultados.append((nombre, df, nota))
    return resultados
 
 
def _cargar_desde_bytes(nombre: str, datos: bytes, ext: str) -> list[tuple[str, pd.DataFrame, str]]:
    if ext in (".csv", ".txt"):
        codificacion, sep = detectar_codificacion_y_separador(datos)
        bio = io.BytesIO(datos)
       
        # --- INICIO DE LA MODIFICACIÓN ---
        try:
            # on_bad_lines='skip' evita que el script se detenga si una fila tiene más/menos columnas
            df = pd.read_csv(bio, sep=sep, encoding=codificacion, dtype=str, low_memory=False, on_bad_lines='skip')
        except UnicodeDecodeError:
            bio.seek(0)
            codificacion = "latin-1"
            df = pd.read_csv(bio, sep=sep, encoding=codificacion, dtype=str, low_memory=False, on_bad_lines='skip')
        except pd.errors.ParserError:
            # Si el motor C falla incluso con skip, usamos el motor de Python que es más tolerante
            bio.seek(0)
            df = pd.read_csv(bio, sep=sep, encoding=codificacion, dtype=str, low_memory=False, engine='python', on_bad_lines='skip')
        # --- FIN DE LA MODIFICACIÓN ---
 
        df.columns = deduplicar_nombres(df.columns)
        etiqueta = "texto delimitado" if ext == ".txt" else "CSV"
       
        # Nota añadida en el reporte
        nota_extra = " (filas corruptas omitidas)" if len(df) > 0 else ""
        return [(nombre, df, f"{etiqueta} — codificación {codificacion}, separador '{sep}'{nota_extra}")]
 
    if ext in (".xlsx", ".xls", ".xlsm"):
        return cargar_excel(io.BytesIO(datos), nombre)
 
    if ext == ".parquet":
        return [(nombre, pd.read_parquet(io.BytesIO(datos)), "")]
 
    if ext == ".json":
        bio = io.BytesIO(datos)
        try:
            df = pd.read_json(bio)
        except ValueError:
            try:
                texto = datos.decode("utf-8-sig", errors="replace")
                df = pd.json_normalize(json.loads(texto))
            except (json.JSONDecodeError, ValueError) as e:
                raise FuenteNoTabularError(
                    f"JSON no interpretable como tabla: {type(e).__name__}: {e}"
                ) from e
        if df is None or (df.empty and len(df.columns) == 0):
            raise FuenteNoTabularError("El JSON no contiene una estructura tabular reconocible.")
        df.columns = deduplicar_nombres(df.columns)
        return [(nombre, df, "")]
 
    if ext == ".xml":
        bio = io.BytesIO(datos)
        try:
            df = pd.read_xml(bio)
        except Exception as e:  # noqa: BLE001
            raise FuenteNoTabularError(
                f"XML no interpretable como tabla: {type(e).__name__}: {e}"
            ) from e
        if df is None or (df.empty and len(df.columns) == 0):
            raise FuenteNoTabularError(
                "El XML no contiene una estructura tabular reconocible."
            )
        df.columns = deduplicar_nombres(df.columns)
        return [(nombre, df, "XML interpretado como tabla por pandas.read_xml")]
 
    return []
 
 
def cargar_zip(ruta: Path) -> list[tuple[str, pd.DataFrame, str]]:
    resultados: list[tuple[str, pd.DataFrame, str]] = []
    with zipfile.ZipFile(ruta) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            nombre_interno = info.filename
            partes = Path(nombre_interno).parts
            if nombre_interno.startswith(("/", "\\")) or ".." in partes:
                continue
            ext = Path(nombre_interno).suffix.lower()
            if ext not in EXTENSIONES_INTERNAS_ZIP:
                continue
 
            nombre_tabla = f"{ruta.name} :: {nombre_interno}"
            try:
                datos = z.read(info)
            except Exception as e:  # noqa: BLE001
                resultados.append((
                    nombre_tabla, pd.DataFrame(),
                    f"[ERROR] no se pudo descomprimir: {type(e).__name__}: {e}",
                ))
                continue
 
            try:
                sub = _cargar_desde_bytes(nombre_tabla, datos, ext)
            except FuenteNoTabularError as e:
                resultados.append((nombre_tabla, pd.DataFrame(), f"[OMITIDO] {e}"))
                continue
            except Exception as e:  # noqa: BLE001
                resultados.append((
                    nombre_tabla, pd.DataFrame(),
                    f"[ERROR] {type(e).__name__}: {e}",
                ))
                continue
            resultados.extend(sub)
    return resultados
 
 
def cargar_archivo(ruta: Path) -> list[tuple[str, pd.DataFrame, str]]:
    ext = ruta.suffix.lower()
    if ext == ".zip":
        return cargar_zip(ruta)
    if ext in (".xlsx", ".xls", ".xlsm"):
        return cargar_excel(ruta, ruta.name)
    if ext == ".parquet":
        return [(ruta.name, pd.read_parquet(ruta), "")]
    return _cargar_desde_bytes(ruta.name, ruta.read_bytes(), ext)
 
 
# ---------------------------------------------------------
# PERFILADO
# ---------------------------------------------------------
def _normalizar_numero(v) -> str:
    if v is None:
        return ""
    s = str(v).strip().replace(" ", "").replace("\u00a0", "")
    if s == "":
        return s
    tiene_coma = "," in s
    tiene_punto = "." in s
 
    if tiene_coma and tiene_punto:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif tiene_coma:
        partes = s.split(",")
        if all(len(p) == 3 and p.isdigit() for p in partes[1:]) and \
           partes[0].lstrip("+-").isdigit():
            s = s.replace(",", "")
        else:
            s = s.replace(",", ".")
    elif tiene_punto:
        partes = s.split(".")
        if len(partes) > 2 and all(len(p) == 3 and p.isdigit() for p in partes[1:]):
            s = s.replace(".", "")
    return s
 
 
def _limpiar_cadena_fecha(s: str) -> str:
    t = str(s).lower().strip()
    t = sin_acentos(t)
    for dia in sorted(DIAS_ES + DIAS_EN, key=len, reverse=True):
        t = re.sub(rf"\b{re.escape(dia)}\b\.?", " ", t)
    t = re.sub(r"(\d+)(st|nd|rd|th)\b", r"\1", t)
    t = re.sub(r"\bde\b", " ", t)
    for z in ZONAS_HORARIAS:
        t = re.sub(rf"\b{re.escape(z)}\b\.?", " ", t)
    for es, en in sorted(MESES_ES.items(), key=lambda kv: -len(kv[0])):
        t = re.sub(rf"\b{re.escape(es)}\.?(?=\s|\d|$)", en, t)
    t = t.replace(",", " ")
    t = re.sub(r"\s+", " ", t).strip()
    return t
 
 
def _validar_fechas(parsed: pd.Series, umbral: float) -> bool:
    if parsed is None:
        return False
    try:
        ok = parsed.notna() & (parsed >= FECHA_MIN) & (parsed <= FECHA_MAX)
        return bool(ok.mean() >= umbral)
    except Exception:
        return False
 
 
def _detectar_tipo_fecha(s: pd.Series, umbral: float = 0.95) -> tuple[bool, bool]:
    if s is None or s.empty:
        return False, False
 
    s = s.astype(str).str.strip()
    s = s[s != ""]
    if s.empty:
        return False, False
 
    if len(s) > 3000:
        s = s.sample(3000, random_state=0)
 
    tiene_hora = bool(
        s.str.contains(r"\d{1,2}:\d{2}", regex=True, na=False).mean() >= 0.5
    )
 
    s_limpio = s.map(_limpiar_cadena_fecha)
    s_norm = (
        s_limpio
        .str.replace(r"[/.]", "-", regex=True)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )
 
    solo_digitos = bool(s.str.match(r"^\d+$").all())
    long_max = int(s.str.len().max()) if solo_digitos else 0
 
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
 
        if solo_digitos and long_max == 8:
            try:
                p = pd.to_datetime(s, errors="coerce", format="%Y%m%d")
                if _validar_fechas(p, umbral):
                    return True, False
            except Exception:
                pass
 
        if s_norm.str.match(r"^\d{4}-\d{1,2}-\d{1,2}").mean() >= umbral:
            try:
                p = pd.to_datetime(s_norm, errors="coerce", format="ISO8601")
                if _validar_fechas(p, umbral):
                    return True, tiene_hora
            except Exception:
                pass
            try:
                p = pd.to_datetime(s_norm, errors="coerce")
                if _validar_fechas(p, umbral):
                    return True, tiene_hora
            except Exception:
                pass
 
        if s_norm.str.match(r"^\d{4}-\d{1,2}$").mean() >= umbral:
            try:
                p = pd.to_datetime(s_norm, errors="coerce", format="%Y-%m")
                if _validar_fechas(p, umbral):
                    return True, False
            except Exception:
                pass
 
        if s_norm.str.match(r"^\d{1,2}-\d{1,2}-\d{2,4}").mean() >= umbral:
            for kwargs in ({"dayfirst": True}, {"dayfirst": False}):
                try:
                    p = pd.to_datetime(s_norm, errors="coerce", **kwargs)
                    if _validar_fechas(p, umbral):
                        return True, tiene_hora
                except Exception:
                    continue
 
        patrones_mes = [
            r"^\d{1,2}\s+[a-z]+\s+\d{2,4}",
            r"^\d{1,2}-[a-z]+-\d{2,4}",
            r"^[a-z]+\s+\d{1,2}\s+\d{4}",
            r"^\d{1,2}\s+[a-z]+\s+\d{2,4}\s+\d{1,2}:\d{2}",
            r"^[a-z]+\s+\d{1,2}\s+\d{4}\s+\d{1,2}:\d{2}",
        ]
        if any(s_limpio.str.match(p).mean() >= umbral for p in patrones_mes):
            try:
                p = pd.to_datetime(s_limpio, errors="coerce")
                if _validar_fechas(p, umbral):
                    return True, tiene_hora
            except Exception:
                pass
 
        if not (solo_digitos and long_max <= 7):
            try:
                p = pd.to_datetime(s_limpio, errors="coerce", format="mixed")
                if _validar_fechas(p, umbral):
                    return True, tiene_hora
            except (TypeError, ValueError):
                pass
 
            for kwargs in ({"dayfirst": True}, {"dayfirst": False}, {"yearfirst": True}):
                try:
                    p = pd.to_datetime(s_limpio, errors="coerce", **kwargs)
                    if _validar_fechas(p, umbral):
                        return True, tiene_hora
                except Exception:
                    continue
 
    return False, False
 
 
def inferir_tipo(s_texto: pd.Series, umbral: float = 0.95) -> str:
    if s_texto is None or s_texto.empty:
        return "vacío"
 
    muestra = s_texto.astype(str).str.strip()
    muestra = muestra[muestra != ""]
    if muestra.empty:
        return "vacío"
 
    if len(muestra) > 5000:
        muestra = muestra.sample(5000, random_state=0)
 
    bajos = muestra.str.lower()
 
    if bajos.isin({"true", "false", "verdadero", "falso"}).mean() >= umbral:
        return "booleano"
    if bajos.isin({"si", "sí", "no", "yes"}).mean() >= umbral:
        return "booleano (si/no)"
 
    es_fecha, es_fecha_hora = _detectar_tipo_fecha(muestra, umbral)
    if es_fecha:
        return "fecha-hora" if es_fecha_hora else "fecha"
 
    nums = pd.to_numeric(muestra.map(_normalizar_numero), errors="coerce")
    if nums.notna().mean() >= umbral:
        if muestra.str.match(r"^0\d+$").mean() >= 0.5:
            return "texto (código con ceros a la izquierda)"
        validos_num = nums.dropna()
        if (validos_num % 1 == 0).all():
            return "entero"
        return "decimal"
 
    return "texto"
 
 
def perfilar_tabla(df: pd.DataFrame, incluir_muestras: bool, enmascarar: bool) -> list[dict]:
    total = len(df)
    perfil = []
 
    for i, col in enumerate(df.columns):
        s = df.iloc[:, i]
 
        anidada = False
        if s.dtype == object:
            if s.map(lambda v: isinstance(v, (list, dict, set, tuple))).any():
                anidada = True
                s = s.map(lambda v: json.dumps(v, ensure_ascii=False, default=str)
                          if isinstance(v, (list, dict, set, tuple)) else v)
 
        nulos_reales = int(s.isna().sum())
        validos = s.dropna()
 
        disfrazados = 0
        if s.dtype == object or pd.api.types.is_string_dtype(s):
            texto = validos.astype(str).str.strip()
            mascara = texto.str.lower().isin(NULOS_DISFRAZADOS)
            disfrazados = int(mascara.sum())
            validos = validos[~mascara.values]
            texto = texto[~mascara.values]
        else:
            texto = None
 
        nulos_total = nulos_reales + disfrazados
        pct_nulos = (nulos_total / total * 100) if total else 0.0
        unicos = int(validos.nunique(dropna=True))
 
        if anidada:
            tipo = "estructura anidada"
        elif pd.api.types.is_bool_dtype(s):
            tipo = "booleano"
        elif pd.api.types.is_integer_dtype(s):
            tipo = "entero"
        elif pd.api.types.is_float_dtype(s):
            tipo = "decimal"
        elif pd.api.types.is_datetime64_any_dtype(s):
            tipo = "fecha"
        elif texto is not None:
            tipo = inferir_tipo(texto)
        else:
            tipo = str(s.dtype)
 
        es_decimal = tipo in ("decimal", "float64", "float32")
        long_media = 0.0
        if texto is not None and len(texto) > 0:
            long_media = float(texto.astype(str).str.len().mean())
 
        if total >= 30 and unicos == total and nulos_total == 0 and not es_decimal:
            rol = "Posible PK"
        elif 0 < unicos <= 15 and total > 30 and long_media < 40:
            rol = "Categórico"
        else:
            rol = "Atributo"
 
        sensible = es_columna_sensible(col)
        if not incluir_muestras:
            muestra_str = "(no incluida)"
        elif sensible and enmascarar:
            muestra_str = "(oculta: columna sensible)"
        else:
            vals = validos.drop_duplicates().head(3).astype(str).tolist()
            muestra_str = ", ".join(v.replace("\n", " ").strip() for v in vals)
            if len(muestra_str) > 40:
                muestra_str = muestra_str[:37] + "..."
 
        perfil.append({
            "columna": str(col),
            "tipo": tipo,
            "total": total,
            "validos": total - nulos_total,
            "nulos": nulos_total,
            "disfrazados": disfrazados,
            "pct_nulos": pct_nulos,
            "unicos": unicos,
            "rol": rol,
            "sensible": sensible,
            "muestra": muestra_str,
        })
 
    return perfil
 
 
# ---------------------------------------------------------
# FLUJO PRINCIPAL
# ---------------------------------------------------------
def parsear_argumentos():
    p = argparse.ArgumentParser(description="Genera un catálogo de datos en Markdown.")
    p.add_argument("--origen", default=RUTA_ORIGEN_DEFECTO, help="Carpeta a escanear")
    p.add_argument("--destino", default=RUTA_DESTINO_DEFECTO, help="Carpeta de salida")
    p.add_argument("--salida", default=NOMBRE_SALIDA, help="Nombre del archivo .md")
    p.add_argument("--muestras", action="store_true", help="Incluir muestras de valores (por defecto NO)")
    p.add_argument("--sin-enmascarar", action="store_true",
                   help="No ocultar muestras de columnas sensibles (requiere --muestras)")
    p.add_argument("--incluir-en-linea", action="store_true",
                   help="Leer también archivos 'solo en línea' de OneDrive (los descarga)")
    p.add_argument("--mostrar-ruta-absoluta", action="store_true",
                   help="Mostrar la ruta absoluta de origen en el encabezado")
    return p.parse_args()
 
 
def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
 
    args = parsear_argumentos()
    origen = Path(args.origen)
    destino = Path(args.destino)
    archivo_salida = destino / args.salida
    enmascarar = not args.sin_enmascarar
 
    print(f"Iniciando escaneo en: {origen}")
    if not origen.exists():
        print(f"ERROR: la ruta de origen no existe: {origen}")
        return 1
 
    destino.mkdir(parents=True, exist_ok=True)
 
    archivos = sorted(
        p for p in origen.rglob("*")
        if p.is_file()
        and p.suffix.lower() in EXTENSIONES_PERMITIDAS
        and not p.name.startswith("~$")
        and not ruta_oculta(p, origen)
    )
    if not archivos:
        print("No se encontraron archivos tabulares soportados.")
        return 1
 
    print(f"Archivos identificados: {len(archivos)}")
 
    inventario, fichas = [], []
    errores: list[tuple[str, str]] = []
    omitidos: list[tuple[str, str]] = []
 
    for ruta in archivos:
        rel = str(ruta.relative_to(origen))
 
        if not args.incluir_en_linea and es_solo_en_linea(ruta):
            omitidos.append((rel, "Archivo solo en línea (OneDrive/SharePoint); usa --incluir-en-linea"))
            print(f"  -> Omitido (solo en línea): {rel}")
            continue
 
        print(f"  -> Procesando: {rel}")
        try:
            tablas = cargar_archivo(ruta)
        except FuenteNoTabularError as e:
            omitidos.append((rel, f"No tabulable: {e}"))
            print(f"     OMITIDO (no tabulable): {e}")
            continue
        except Exception as e:  # noqa: BLE001
            errores.append((rel, f"Lectura: {type(e).__name__}: {e}"))
            print(f"     ERROR al leer: {e}")
            continue
 
        peso_mb = ruta.stat().st_size / (1024 * 1024)
 
        for nombre_tabla, df, nota in tablas:
            titulo = nombre_tabla
            if df.empty and len(df.columns) == 0:
                if nota and nota.startswith("[ERROR]"):
                    errores.append((_etiqueta_incidencia(nombre_tabla, rel), nota[7:].strip()))
                elif nota and nota.startswith("[OMITIDO]"):
                    omitidos.append((_etiqueta_incidencia(nombre_tabla, rel), nota[9:].strip()))
                else:
                    omitidos.append((_etiqueta_incidencia(nombre_tabla, rel), nota or "Tabla vacía"))
                continue
 
            try:
                perfil = perfilar_tabla(df, args.muestras, enmascarar)
            except Exception as e:  # noqa: BLE001
                errores.append((_etiqueta_incidencia(nombre_tabla, rel),
                                f"Perfilado: {type(e).__name__}: {e}"))
                print(f"     ERROR al perfilar {nombre_tabla}: {e}")
                continue
 
            inventario.append({
                "tabla": nombre_tabla, "ruta": rel, "formato": ruta.suffix.lower(),
                "filas": len(df), "columnas": len(df.columns), "peso": f"{peso_mb:.2f} MB",
            })
            fichas.append({
                "id": len(fichas) + 1, "tabla": titulo, "ruta": rel, "nota": nota,
                "filas": len(df), "columnas": len(df.columns), "perfil": perfil,
            })
 
    # -----------------------------------------------------
    # CONSTRUCCIÓN DEL MARKDOWN
    # -----------------------------------------------------
    md = []
    md.append("# Diccionario y Catálogo de Datos")
    if args.mostrar_ruta_absoluta:
        md.append(f"**Ruta de origen inspeccionada:** `{origen}`  ")
    else:
        md.append(f"**Carpeta de origen inspeccionada:** `{origen.name}`  ")
    md.append(f"**Fecha y hora de generación:** {datetime.now():%Y-%m-%d %H:%M:%S}  ")
    md.append(f"**Tablas analizadas:** {len(fichas)} | **Con error:** {len(errores)} | **Omitidas:** {len(omitidos)}  ")
    md.append(f"**Muestras de datos:** {'incluidas' if args.muestras else 'NO incluidas'}"
              f"{' (columnas sensibles ocultas)' if args.muestras and enmascarar else ''}\n")
    md.append("---\n")
 
    md.append("## Índice de Datasets")
    for f in fichas:
        md.append(f"- [{esc_md(f['tabla'])}](#tabla-{f['id']}) (`{esc_md(f['ruta'])}`)")
    if errores or omitidos:
        md.append("- [Archivos con error u omitidos](#incidencias)")
    md.append("\n---\n")
 
    md.append("## 1. Resumen General del Inventario\n")
    md.append("| Dataset / Tabla | Ruta Relativa | Formato | Filas | Columnas | Tamaño del archivo |")
    md.append("| :--- | :--- | :---: | :---: | :---: | :---: |")
    for it in inventario:
        md.append(
            f"| `{esc_md(it['tabla'])}` | `{esc_md(it['ruta'])}` | `{it['formato']}` | "
            f"{it['filas']:,} | {it['columnas']} | {it['peso']} |"
        )
    md.append("\n---\n")
 
    md.append("## 2. Fichas Técnicas Detalladas\n")
    for f in fichas:
        md.append(f'<a id="tabla-{f["id"]}"></a>\n')
        md.append(f"### {esc_md(f['tabla'])}\n")
        md.append(f"- **Ubicación relativa:** `{esc_md(f['ruta'])}`")
        md.append(f"- **Volumetría total:** {f['filas']:,} filas | {f['columnas']} columnas")
        if f["nota"]:
            md.append(f"- **Notas de lectura:** {esc_md(f['nota'])}")
        md.append("")
        md.append("| Columna | Tipo | Total | Válidos | Nulos (% Nulos) | Únicos | Rol Sugerido | Muestra |")
        md.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |")
        for c in f["perfil"]:
            nulos_txt = f"{c['nulos']:,} ({c['pct_nulos']:.1f}%)"
            if c["disfrazados"]:
                nulos_txt += f" [{c['disfrazados']:,} disfrazados]"
            marca = " ⚠" if c["sensible"] else ""
            md.append(
                f"| `{esc_md(c['columna'])}`{marca} | {esc_md(c['tipo'])} | {c['total']:,} | "
                f"{c['validos']:,} | {nulos_txt} | {c['unicos']:,} | **{c['rol']}** | "
                f"{esc_md(c['muestra'])} |"
            )
        md.append("\n---\n")
 
    md.append('<a id="incidencias"></a>\n')
    md.append("## 3. Archivos con error u omitidos\n")
    if not errores and not omitidos:
        md.append("Ninguno: todos los archivos se procesaron correctamente.\n")
    if errores:
        md.append("### Errores\n")
        md.append("| Archivo | Detalle |")
        md.append("| :--- | :--- |")
        for ruta, detalle in errores:
            md.append(f"| `{esc_md(ruta)}` | {esc_md(detalle)} |")
        md.append("")
    if omitidos:
        md.append("### Omitidos\n")
        md.append("| Archivo | Motivo |")
        md.append("| :--- | :--- |")
        for ruta, detalle in omitidos:
            md.append(f"| `{esc_md(ruta)}` | {esc_md(detalle)} |")
        md.append("")
 
    md.append("\n> ⚠ marca columnas cuyo nombre sugiere datos personales o sensibles.")
    md.append("> Los roles (PK / Categórico / Atributo) son heurísticas y requieren validación manual.")
 
    with open(archivo_salida, "w", encoding="utf-8") as fh:
        fh.write("\n".join(md))
 
    print(f"\nDiccionario generado en: {archivo_salida}")
    if errores:
        print(f"Atención: {len(errores)} archivo(s)/hoja(s) con error (ver sección 3 del .md).")
    if omitidos:
        print(f"Archivos omitidos: {len(omitidos)} (ver sección 3 del .md).")
    return 0
 
 
if __name__ == "__main__":
    sys.exit(main())
 
