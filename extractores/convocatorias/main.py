import argparse
import getpass
import json
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://www.minciencias.gov.co"
LISTADO_URL = f"{BASE_URL}/convocatorias/todas"

MIN_CONVOCATORIAS_ESPERADAS = 570
MAX_WORKERS = 8

COLUMNAS_ESPERADAS = [
    "Número Convocatoria",
    "Nombre Convocatoria",
    "Descripción General",
    "Total Recursos",
    "Fecha Apertura",
    "URL de la convocatoria",
    "Número",
    "Objetivo",
    "Dirigida a",
    "Estado Actual",
    "Recursos Disponibles",
    "Cierra en",
    "Actividad",
    "Fecha",
    "Documento",
]

CANDIDATE_FUENTES_PATHS = [
    Path(r"C:\Users\daniel.alarcon.f\uniminuto.edu\G- Storage OEDE - VAC - FUENTES_T"),
    Path(r"C:\Users\danie\uniminuto.edu\G- Storage OEDE - VAC - FUENTES_T"),
]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)


def resolver_fuentes_base(custom_base: str | None = None) -> Path:
    if custom_base:
        return Path(custom_base)
    for p in CANDIDATE_FUENTES_PATHS:
        if p.exists():
            return p
    return Path(__file__).resolve().parent.parent.parent / "fuentes"


def crear_sesion() -> requests.Session:
    session = requests.Session()
    retries = Retry(
        total=5,
        backoff_factor=1.5,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retries, pool_connections=12, pool_maxsize=12)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update(
        {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/128.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "es-CO,es;q=0.9",
        }
    )
    return session


def limpiar_texto(texto: str) -> str:
    if not texto:
        return ""
    return re.sub(r"\s+", " ", texto).strip()


def obtener_total_paginas(soup: BeautifulSoup) -> int:
    last_link = soup.select_one("li.pager-last a, a[title*='última'], a[title*='last']")
    if last_link and last_link.get("href"):
        query = parse_qs(urlparse(last_link["href"]).query)
        if "page" in query and query["page"][0].isdigit():
            return int(query["page"][0]) + 1

    max_page = 0
    for a in soup.select("a[href*='page=']"):
        query = parse_qs(urlparse(a["href"]).query)
        if "page" in query and query["page"][0].isdigit():
            max_page = max(max_page, int(query["page"][0]))
    return max_page + 1


def parsear_pagina_listado(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    items = soup.select(".view-convocatorias table.views-table tbody tr, .view-content table.views-table tbody tr")
    if not items:
        items = soup.select(".view-convocatorias .views-row, .view-content .views-row")
    if not items:
        raise ValueError("No se encontraron filas de convocatorias en el listado.")

    registros = []
    for idx, row in enumerate(items, start=1):
        titulo_el = row.select_one("td.views-field-title a, .views-field-title a, h2 a, h3 a")
        if not titulo_el:
            continue

        num_el = row.select_one("td.views-field-field-numero, .views-field-field-numero")
        num_txt = limpiar_texto(num_el.get_text()) if num_el else ""
        num_conv = int(num_txt) if num_txt.isdigit() else idx

        nombre = limpiar_texto(titulo_el.get_text())
        href = titulo_el.get("href", "").strip()
        url_conv = urljoin(BASE_URL, href)

        desc_el = row.select_one("td.views-field-body, .views-field-body, .views-field-field-descripcion, p")
        descripcion = limpiar_texto(desc_el.get_text()) if desc_el else ""

        rec_el = row.select_one("td.views-field-field-cuantia, .views-field-field-cuantia, .views-field-field-recursos, .views-field-field-total-recursos")
        recursos = limpiar_texto(rec_el.get_text()).replace("Total Recursos:", "").strip() if rec_el else ""

        fecha_el = row.select_one("td.views-field-field-fecha-de-apertura, .views-field-field-fecha-de-apertura, .views-field-created, .views-field-field-fecha-apertura, .date-display-single")
        fecha_ap = limpiar_texto(fecha_el.get_text()).replace("Fecha de apertura:", "").strip() if fecha_el else ""

        registros.append(
            {
                "Número Convocatoria": num_conv,
                "Nombre Convocatoria": nombre,
                "Descripción General": descripcion,
                "Total Recursos": recursos,
                "Fecha Apertura": fecha_ap,
                "URL de la convocatoria": url_conv,
            }
        )
    return registros


def extraer_indice_completo(session: requests.Session, limit: int | None = None) -> tuple[list[dict], int]:
    logging.info("Consultando página inicial para detectar paginación...")
    resp = session.get(LISTADO_URL, timeout=30)
    resp.raise_for_status()

    total_paginas = obtener_total_paginas(BeautifulSoup(resp.text, "html.parser"))
    logging.info(f"Paginación detectada: {total_paginas} páginas.")

    catalogo = parsear_pagina_listado(resp.text)

    if limit is None or len(catalogo) < limit:
        for page in range(1, total_paginas):
            r = session.get(f"{LISTADO_URL}?page={page}", timeout=30)
            r.raise_for_status()
            catalogo.extend(parsear_pagina_listado(r.text))
            if limit is not None and len(catalogo) >= limit:
                break
            if page % 25 == 0 or page == total_paginas - 1:
                logging.info(f"  Índice: página {page + 1}/{total_paginas} ({len(catalogo)} registros)")
            time.sleep(0.08)

    vistos = set()
    catalogo_unico = []
    for item in catalogo:
        if item["URL de la convocatoria"] not in vistos:
            vistos.add(item["URL de la convocatoria"])
            catalogo_unico.append(item)
            if limit is not None and len(catalogo_unico) >= limit:
                break

    return catalogo_unico, total_paginas


def _extraer_bloque_label(container: BeautifulSoup | None, label_prefix: str) -> str:
    if not container:
        return ""
    for lbl in container.select(".field-label"):
        if limpiar_texto(lbl.get_text()).lower().startswith(label_prefix.lower()):
            sibling = lbl.find_next_sibling(class_="field-items")
            if sibling:
                return limpiar_texto(sibling.get_text(" ", strip=True))
    return ""


def parsear_detalle_convocatoria(session: requests.Session, item_base: dict) -> list[dict]:
    url = item_base["URL de la convocatoria"]

    if "minciencias.gov.co" not in url:
        return [
            {
                **item_base,
                "Número": None,
                "Objetivo": "",
                "Dirigida a": "",
                "Estado Actual": "",
                "Recursos Disponibles": item_base["Total Recursos"],
                "Cierra en": "",
                "Actividad": None,
                "Fecha": None,
                "Documento": None,
            }
        ]

    resp = session.get(url, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    body1 = soup.select_one(".body1-convocatorias")
    body2 = soup.select_one(".body2-convocatorias")

    numero_raw = _extraer_bloque_label(body1, "Número")
    num_match = re.search(r"\d+", numero_raw)
    numero = int(num_match.group(0)) if num_match else (
        item_base["Número Convocatoria"] if isinstance(item_base["Número Convocatoria"], int) else None
    )

    objetivo = _extraer_bloque_label(body1, "Objetivo")
    if not objetivo and body1:
        objetivo = limpiar_texto(body1.get_text(" ", strip=True))

    dirigida_a = _extraer_bloque_label(body2, "Dirigida a")

    estado_el = soup.select_one(".panel-convocatorias .panel-state-tex, .estado-convocatoria")
    estado = limpiar_texto(estado_el.get_text(" ", strip=True)) if estado_el else ""

    rec_el = soup.select_one(".panel-convocatorias .panel-resource-tex")
    recursos_disp = limpiar_texto(rec_el.get_text(" ", strip=True)) if rec_el else ""
    if recursos_disp.lower().startswith("recursos disponibles:"):
        recursos_disp = recursos_disp[len("recursos disponibles:"):].strip()
    if not recursos_disp:
        recursos_disp = item_base["Total Recursos"]

    cierra_el = soup.select_one(".panel-convocatorias .panel-time-tex, .cierra-en")
    cierra_en = limpiar_texto(cierra_el.get_text(" ", strip=True)) if cierra_el else ""

    base_detalle = {
        **item_base,
        "Número": numero,
        "Objetivo": objetivo,
        "Dirigida a": dirigida_a,
        "Estado Actual": estado,
        "Recursos Disponibles": recursos_disp,
        "Cierra en": cierra_en,
    }

    filas_resultado = []
    tablas = soup.select(".docs-convocatorias table") or soup.select("table")
    for tabla in tablas:
        headers = [limpiar_texto(th.get_text()).lower() for th in tabla.select("th")]
        if any("actividad" in h or "documento" in h or "fecha" in h for h in headers):
            for tr in tabla.select("tbody tr"):
                celdas = tr.find_all(["td", "th"])
                if len(celdas) < 2:
                    continue

                actividad = limpiar_texto(celdas[0].get_text())
                fecha = limpiar_texto(celdas[1].get_text())
                enlaces = celdas[2].select("a") if len(celdas) >= 3 else tr.select("a")

                if enlaces:
                    for a in enlaces:
                        doc_nombre = limpiar_texto(a.get_text()) or "Documento"
                        doc_href = urljoin(BASE_URL, a.get("href", "").strip())
                        filas_resultado.append(
                            {
                                **base_detalle,
                                "Actividad": actividad,
                                "Fecha": fecha,
                                "Documento": f"{doc_nombre} | {doc_href}",
                            }
                        )
                elif actividad or fecha:
                    filas_resultado.append(
                        {
                            **base_detalle,
                            "Actividad": actividad,
                            "Fecha": fecha,
                            "Documento": None,
                        }
                    )

    if not filas_resultado:
        filas_resultado.append(
            {
                **base_detalle,
                "Actividad": None,
                "Fecha": None,
                "Documento": None,
            }
        )

    return filas_resultado


def validar_esquema(df: pd.DataFrame, total_nodos: int, min_expected: int) -> None:
    if total_nodos < min_expected:
        raise RuntimeError(
            f"ABORTADO: Solo se extrajeron {total_nodos} convocatorias (mínimo esperado: {min_expected})."
        )
    if list(df.columns) != COLUMNAS_ESPERADAS:
        raise RuntimeError(f"ABORTADO: Esquema inválido -> {list(df.columns)}")
    if df["URL de la convocatoria"].isna().any() or df["Nombre Convocatoria"].isna().any():
        raise RuntimeError("ABORTADO: Existen registros con URL o Nombre nulo.")


def _escribir_documentacion_y_estado(
    fuente_dir: Path,
    estado_producto: str,
    corte_disponible: str,
    corte_descargado: str | None,
    nota: str,
    total_convocatorias: int | None = None,
    total_filas: int | None = None,
    error_verificacion: str | None = None,
) -> None:
    ahora = datetime.now(timezone.utc)
    proxima = ahora + timedelta(days=7)

    etl_dir = fuente_dir / "ETL"
    guia_dir = fuente_dir / "Guia"
    dict_dir = fuente_dir / "Diccionarios"
    etl_dir.mkdir(parents=True, exist_ok=True)
    guia_dir.mkdir(parents=True, exist_ok=True)
    dict_dir.mkdir(parents=True, exist_ok=True)

    estado_global = "fallida" if error_verificacion else estado_producto
    estado_payload = {
        "esquema_version": 1,
        "extractor": "convocatorias_minciencias",
        "fuente": "CONVOCATORIAS",
        "estado": estado_global,
        "ultima_actualizacion": ahora.isoformat(),
        "ultimo_error_verificacion": (
            {"error": error_verificacion, "fecha": ahora.isoformat()} if error_verificacion else None
        ),
        "productos": {
            "convocatorias_minciencias": {
                "clave": "convocatorias_minciencias",
                "nombre": "Convocatorias Minciencias (Portal Oficial)",
                "corte_descargado": corte_descargado,
                "corte_disponible": corte_disponible,
                "ultima_verificacion": ahora.isoformat(),
                "proxima_verificacion": proxima.isoformat(),
                "frecuencia_publicacion": "mensual",
                "estado": estado_global,
                "nota": nota,
            }
        },
    }
    (etl_dir / "estado.json").write_text(json.dumps(estado_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # Solo actualizar LEEME / Descripción / Diccionario si hubo descarga real
    if total_convocatorias is not None and total_filas is not None:
        fecha_col = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        usuario = getpass.getuser() or "CADIT - DSA"
        leeme_txt = (
            "Documento: - minciencias.csv (Archivos/minciencias.csv)\n"
            f"URL: {LISTADO_URL}\n"
            f"Periodo: Histórico completo ({corte_descargado})\n\n"
            f"Consultado por: {usuario} (DSA Automatizado)\n"
            f"Fecha: {fecha_col}\n\n"
            "Observación:\n"
            f"- Convocatorias únicas extraídas: {total_convocatorias:,}\n"
            f"- Filas totales (cronograma y documentos): {total_filas:,}\n"
            "- Codificación: UTF-8 con BOM\n"
            "- Columnas incluidas: " + ", ".join(COLUMNAS_ESPERADAS) + "\n"
        )
        (guia_dir / "LEEME.txt").write_text(leeme_txt, encoding="utf-8")

        desc_path = guia_dir / "DESCRIPCION_GENERAL_CONVOCATORIAS.md"
        if not desc_path.exists():
            desc_md = (
                "# Descripción General — CONVOCATORIAS (Minciencias)\n\n"
                "Catálogo histórico y vigente de convocatorias públicas de Ciencia, Tecnología e Innovación "
                "publicadas por **Minciencias** (`minciencias.gov.co/convocatorias/todas`).\n\n"
                "## Alcance y Uso en CADIT\n"
                "- **Cobertura:** Listado completo de convocatorias, objetivos, público objetivo, estado, recursos disponibles, fechas de cierre y documentos oficiales (TdR, anexos, resoluciones).\n"
                "- **Extractor:** `extractores/convocatorias/main.py` (ejecutable desde el tablero DSA con **Sincronizar Fuente**).\n"
                "- **Salida:** `Archivos/minciencias.csv`.\n"
            )
            desc_path.write_text(desc_md, encoding="utf-8")

        dict_path = dict_dir / "DICCIONARIO_DATOS_CONVOCATORIAS.md"
        if not dict_path.exists():
            dict_md = (
                "# Diccionario de Datos — CONVOCATORIAS (`Archivos/minciencias.csv`)\n\n"
                "| Columna | Descripción |\n"
                "|---|---|\n"
                "| `Número Convocatoria` | Número oficial de la convocatoria en el listado. |\n"
                "| `Nombre Convocatoria` | Título oficial de la convocatoria. |\n"
                "| `Descripción General` | Resumen publicado en el listado general. |\n"
                "| `Total Recursos` | Cuantía reportada en el listado (si aplica). |\n"
                "| `Fecha Apertura` | Fecha de apertura publicada en el listado. |\n"
                "| `URL de la convocatoria` | Enlace único a la ficha oficial en Minciencias. |\n"
                "| `Número` | Número extraído de la ficha de detalle. |\n"
                "| `Objetivo` | Objetivo general y líneas de la convocatoria. |\n"
                "| `Dirigida a` | Actores y requisitos de participación. |\n"
                "| `Estado Actual` | Estado reportado en el panel (ej. Abierta, En Evaluación, Cerrada). |\n"
                "| `Recursos Disponibles` | Detalle de recursos asignados en la ficha. |\n"
                "| `Cierra en` | Indicador o fecha de cierre. |\n"
                "| `Actividad` | Hito del cronograma de la convocatoria. |\n"
                "| `Fecha` | Fecha asociada a la actividad del cronograma. |\n"
                "| `Documento` | Nombre y URL del documento oficial (`Nombre | URL`). |\n"
            )
            dict_path.write_text(dict_md, encoding="utf-8")


def _registrar_ejecucion(fuente_dir: Path, inicio_dt: datetime, resultado: str, detalle: str, filas: int = 0) -> None:
    etl_dir = fuente_dir / "ETL"
    etl_dir.mkdir(parents=True, exist_ok=True)
    fin_dt = datetime.now(timezone.utc)
    entry = {
        "fecha_inicio": inicio_dt.isoformat(),
        "fecha_fin": fin_dt.isoformat(),
        "resultado": resultado,
        "registros": filas,
        "detalle": detalle,
    }
    with (etl_dir / "ejecuciones.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description="Extractor de Convocatorias Minciencias (DSA CADIT)")
    parser.add_argument("--limit", type=int, default=None, help="Limitar a N convocatorias (modo prueba)")
    parser.add_argument("--out", type=str, default=None, help="Ruta CSV de salida personalizada")
    parser.add_argument("--fuentes-base", type=str, default=None, help="Ruta base de FUENTES_T")
    parser.add_argument("--archivos-dir", type=str, default=None, help="Carpeta destino directa para los datos (Landing Zone)")
    parser.add_argument("--meta-dir", type=str, default=None, help="Carpeta destino para trazabilidad (ETL/, Guia/, Diccionarios/)")
    parser.add_argument("--verificar", action="store_true", help="Solo verifica disponibilidad en el portal y actualiza ETL/estado.json")
    args = parser.parse_args()

    inicio_dt = datetime.now(timezone.utc)
    inicio = time.time()
    fuentes_base = resolver_fuentes_base(args.fuentes_base)
    fuente_dir = Path(args.meta_dir) if args.meta_dir else (fuentes_base / "CONVOCATORIAS")
    archivos_dir = Path(args.archivos_dir) if args.archivos_dir else (fuente_dir / "Archivos")
    session = crear_sesion()

    if args.verificar:
        estado_previo_path = fuente_dir / "ETL" / "estado.json"
        corte_descargado = None
        if estado_previo_path.exists():
            try:
                prev = json.loads(estado_previo_path.read_text(encoding="utf-8"))
                corte_descargado = (
                    prev.get("productos", {})
                    .get("convocatorias_minciencias", {})
                    .get("corte_descargado")
                )
            except Exception:
                corte_descargado = None

        csv_actual = archivos_dir / "minciencias.csv"
        try:
            resp = session.get(LISTADO_URL, timeout=30)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")
            total_paginas = obtener_total_paginas(soup)
            primera_pagina = parsear_pagina_listado(resp.text)
            primera = primera_pagina[0] if primera_pagina else {}
            corte_disp = f"Pág:{total_paginas} | #{primera.get('Número Convocatoria', '?')} ({primera.get('Fecha Apertura', 's/f')})"

            if not csv_actual.exists() or not corte_descargado:
                estado_prod = "sin_descarga"
                nota = f"Listo para primera descarga ({total_paginas} páginas detectadas)."
            elif corte_disp != corte_descargado:
                estado_prod = "datos_nuevos"
                nota = f"Nuevo corte detectado en Minciencias: {corte_disp}."
            else:
                estado_prod = "al_dia"
                nota = f"Sin cambios respecto al último corte ({corte_descargado})."

            _escribir_documentacion_y_estado(
                fuente_dir=fuente_dir,
                estado_producto=estado_prod,
                corte_disponible=corte_disp,
                corte_descargado=corte_descargado,
                nota=nota,
            )
            print(json.dumps({
                "ok": True,
                "estado": estado_prod,
                "corte_disponible": corte_disp,
                "corte_descargado": corte_descargado,
                "nota": nota,
            }, ensure_ascii=False, indent=2))
        except Exception as e:
            _escribir_documentacion_y_estado(
                fuente_dir=fuente_dir,
                estado_producto="fallida",
                corte_disponible=corte_descargado or "desconocido",
                corte_descargado=corte_descargado,
                nota=f"Error al verificar Minciencias: {e}",
                error_verificacion=str(e),
            )
            raise
        return

    try:
        catalogo, total_paginas = extraer_indice_completo(session, limit=args.limit)
        logging.info(f"Convocatorias únicas a procesar: {len(catalogo)}")

        todas_las_filas = []
        errores = []

        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futuros = {
                executor.submit(parsear_detalle_convocatoria, session, item): item["URL de la convocatoria"]
                for item in catalogo
            }
            completados = 0
            for futuro in as_completed(futuros):
                url = futuros[futuro]
                completados += 1
                try:
                    todas_las_filas.extend(futuro.result())
                except Exception as e:
                    errores.append((url, str(e)))
                    logging.warning(f"Error en {url}: {e}")

                if completados % 100 == 0 or completados == len(catalogo):
                    logging.info(f"  Detalle: {completados}/{len(catalogo)} convocatorias")

        if len(errores) > 5:
            raise RuntimeError(f"ABORTADO: Demasiados errores de red/parsing ({len(errores)}).")

        df_crudo = pd.DataFrame(todas_las_filas, columns=COLUMNAS_ESPERADAS)
        min_expected = 1 if args.limit is not None else MIN_CONVOCATORIAS_ESPERADAS
        validar_esquema(df_crudo, len(catalogo), min_expected)

        if args.out:
            csv_destino = Path(args.out)
        else:
            csv_destino = archivos_dir / "minciencias.csv"

        csv_destino.parent.mkdir(parents=True, exist_ok=True)
        tmp_crudo = csv_destino.with_suffix(".tmp.csv")
        df_crudo.to_csv(tmp_crudo, index=False, encoding="utf-8-sig")
        tmp_crudo.replace(csv_destino)

        duracion = round(time.time() - inicio, 1)
        logging.info(f"Listo en {duracion}s -> {csv_destino} ({len(df_crudo):,} filas)")

        if not args.out:
            primera = catalogo[0] if catalogo else {}
            corte = f"Pág:{total_paginas} | #{primera.get('Número Convocatoria', '?')} ({primera.get('Fecha Apertura', 's/f')})"
            nota = f"{len(catalogo):,} convocatorias ({len(df_crudo):,} filas) en {duracion}s."
            _escribir_documentacion_y_estado(
                fuente_dir=fuente_dir,
                estado_producto="al_dia",
                corte_disponible=corte,
                corte_descargado=corte,
                nota=nota,
                total_convocatorias=len(catalogo),
                total_filas=len(df_crudo),
            )
            _registrar_ejecucion(fuente_dir, inicio_dt, "exitoso", nota, len(df_crudo))
    except Exception as e:
        if not args.out:
            _registrar_ejecucion(fuente_dir, inicio_dt, "fallido", str(e), 0)
        raise


if __name__ == "__main__":
    main()
