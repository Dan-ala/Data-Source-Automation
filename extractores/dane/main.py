#!/usr/bin/env python3
"""
Extractor unificado DANE / SEN para CADIT DSA.
Soporta las sub-fuentes:
  - aranceleria: Tabla Correlativa TOTPART (.xlsx) desde sen.gov.co
  - pib: Anexos PIB Departamental (.xlsx) desde dane.gov.co
  - geih: Microdatos GEIH 2017-2026 (.zip) desde microdatos.dane.gov.co
  - micronegocios: Microdatos EMICRON 2019-2025 (.zip) desde microdatos.dane.gov.co
"""

import argparse
import getpass
import json
import os
import re
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "scripts"))
from zip_cleaner import extraer_y_limpiar_zips  # noqa: E402

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "es-CO,es;q=0.9",
}

SEN_URL = "https://www.sen.gov.co/normatividad/clasificaciones-estadisticas"
PIB_URL = "https://www.dane.gov.co/index.php/estadisticas-por-tema/cuentas-nacionales/cuentas-nacionales-departamentales"
NADA_SEARCH_URL = "https://microdatos.dane.gov.co/index.php/api/catalog/search"

SUBFUENTES_META = {
    "aranceleria": {
        "nombre": "DANE - Arancelería (SEN TOTPART)",
        "frecuencia": "trimestral",
        "dias_verif": 15,
        "origen_url": SEN_URL,
    },
    "pib": {
        "nombre": "DANE - PIB Departamental",
        "frecuencia": "anual",
        "dias_verif": 15,
        "origen_url": PIB_URL,
    },
    "geih": {
        "nombre": "DANE - GEIH (Microdatos 2017+)",
        "frecuencia": "mensual",
        "dias_verif": 7,
        "origen_url": "https://microdatos.dane.gov.co/index.php/catalog/",
    },
    "micronegocios": {
        "nombre": "DANE - Micronegocios EMICRON (2019+)",
        "frecuencia": "anual",
        "dias_verif": 15,
        "origen_url": "https://microdatos.dane.gov.co/index.php/catalog/",
    },
    "pobreza": {
        "nombre": "DANE - Pobreza (IPM y MPMD 2025+)",
        "frecuencia": "anual",
        "dias_verif": 15,
        "origen_url": "https://microdatos.dane.gov.co/index.php/catalog/",
    },
}

CANDIDATE_FUENTES_PATHS = [
    Path(r"C:\Users\daniel.alarcon.f\uniminuto.edu\G- Storage OEDE - VAC - FUENTES_T"),
    Path(r"C:\Users\danie\uniminuto.edu\G- Storage OEDE - VAC - FUENTES_T"),
]


def resolver_fuentes_base(custom_base: str | None = None) -> Path:
    if custom_base:
        return Path(custom_base)
    for p in CANDIDATE_FUENTES_PATHS:
        if p.exists():
            return p
    return Path(__file__).resolve().parent.parent.parent / "fuentes"


def _get_with_retry(client: httpx.Client, url: str, retries: int = 3) -> httpx.Response:
    last_exc: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            resp = client.get(url)
            if resp.status_code in (502, 503, 504, 429) and attempt < retries:
                time.sleep(2 * attempt)
                continue
            resp.raise_for_status()
            return resp
        except Exception as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(2 * attempt)
    raise last_exc  # type: ignore[misc]


def _sanitize_filename(name: str) -> str:
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name.strip())
    return re.sub(r"\s+", " ", clean).strip()


def _descargar_archivo_atomico(client: httpx.Client, url: str, destino: Path, retries: int = 3) -> int:
    destino.parent.mkdir(parents=True, exist_ok=True)
    last_exc: Exception | None = None
    for attempt in range(1, retries + 1):
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(prefix="dane_dl_", suffix=destino.suffix or ".tmp", delete=False) as tmp:
                tmp_path = Path(tmp.name)

            with client.stream("GET", url, timeout=300) as resp:
                if resp.status_code in (502, 503, 504, 429) and attempt < retries:
                    time.sleep(2 * attempt)
                    continue
                resp.raise_for_status()
                total = 0
                with open(tmp_path, "wb") as fh:
                    for chunk in resp.iter_bytes(chunk_size=1024 * 512):
                        if chunk:
                            fh.write(chunk)
                            total += len(chunk)

            if total == 0:
                raise RuntimeError(f"Descarga vacía desde {url}")
            os.replace(tmp_path, destino)
            return total
        except Exception as exc:
            last_exc = exc
            if tmp_path and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            if attempt < retries:
                time.sleep(2 * attempt)
    raise last_exc  # type: ignore[misc]


def _descubrir_aranceleria(client: httpx.Client) -> list[dict]:
    resp = _get_with_retry(client, SEN_URL)
    links = re.findall(r'href="([^"]*TOTPART[^"]*\.xlsx[^"]*)"', resp.text, re.I)
    if not links:
        raise RuntimeError("No se encontró enlace TOTPART (.xlsx) en sen.gov.co.")
    # Usar el primer/más reciente enlace único
    seen = set()
    items = []
    for href in links:
        full_url = urljoin("https://www.sen.gov.co", href.strip())
        if full_url not in seen:
            seen.add(full_url)
            fname = _sanitize_filename(Path(full_url.split("?")[0]).name)
            items.append({"rel_path": fname, "url": full_url, "periodo": "1993-2026"})
            break  # La tabla correlativa principal más reciente
    return items


def _descubrir_pib(client: httpx.Client) -> list[dict]:
    resp = _get_with_retry(client, PIB_URL)
    links = re.findall(r'href="([^"]*anex-PIBDep-[^"]*\.xlsx[^"]*)"', resp.text, re.I)
    if not links:
        raise RuntimeError("No se encontraron anexos anex-PIBDep-*.xlsx en dane.gov.co.")
    seen = set()
    items = []
    for href in links:
        full_url = urljoin("https://www.dane.gov.co", href.strip())
        if full_url not in seen:
            seen.add(full_url)
            fname = _sanitize_filename(Path(full_url.split("?")[0]).name)
            items.append({"rel_path": fname, "url": full_url, "periodo": "2011-2025"})
    return items


def _descubrir_catalogos_nada(client: httpx.Client, subfuente: str) -> list[tuple[str, str]]:
    """Descubre dinámicamente todos los años publicados en microdatos.dane.gov.co vía API NADA."""
    resp = _get_with_retry(client, f"{NADA_SEARCH_URL}?ps=1000")
    rows = resp.json().get("result", {}).get("rows", [])
    catalogs: list[tuple[str, str]] = []
    seen_ids: set[str] = set()

    for row in rows:
        title = str(row.get("title") or "")
        t_low = title.lower()
        cat_id = str(row.get("id") or "").strip()
        if not cat_id or cat_id in seen_ids:
            continue

        m_year = re.search(r"(20\d{2})", title)
        year = int(m_year.group(1)) if m_year else int(row.get("year_start") or 0)

        if subfuente == "geih":
            if (
                "gran encuesta integrada de hogares" in t_low
                and year >= 2017
                and "san andr" not in t_low
                and "empalme" not in t_low
                and "factores de expans" not in t_low
            ):
                seen_ids.add(cat_id)
                catalogs.append((str(year), cat_id))
        elif subfuente == "micronegocios":
            if "encuesta de micronegocios" in t_low and year >= 2019:
                seen_ids.add(cat_id)
                catalogs.append((f"Emicron{year}", cat_id))
        elif subfuente == "pobreza":
            if "pobreza multidimensional" in t_low and "ipm" in t_low and year >= 2025:
                seen_ids.add(cat_id)
                catalogs.append((f"IPM/{year}", cat_id))
            elif (
                "medición de pobreza monetaria y desigualdad" in t_low
                and year >= 2025
                and "san andr" not in t_low
                and "empalme" not in t_low
                and "movil" not in t_low
            ):
                seen_ids.add(cat_id)
                catalogs.append((f"MPMD/{year}", cat_id))

    if not catalogs:
        raise RuntimeError(f"No se encontraron catálogos dinámicos en NADA para {subfuente}.")

    return sorted(catalogs, key=lambda kv: (kv[0], kv[1]))


def _descubrir_nada(client: httpx.Client, subfuente: str) -> list[dict]:
    catalogs = _descubrir_catalogos_nada(client, subfuente)
    items = []
    seen_urls = set()
    pattern = re.compile(
        r"""mostrarModal\(\s*['"]([^'"]+)['"]\s*,\s*['"](https?://[^'"]+/download/\d+)\s*['"]\s*\)""",
        re.I,
    )
    for folder_label, cat_id in catalogs:
        cat_url = f"https://microdatos.dane.gov.co/index.php/catalog/{cat_id}/get-microdata"
        resp = _get_with_retry(client, cat_url)
        matches = pattern.findall(resp.text)
        for raw_name, dl_url in matches:
            clean_url = dl_url.strip()
            if clean_url in seen_urls:
                continue
            seen_urls.add(clean_url)
            fname = _sanitize_filename(raw_name)
            if not fname.lower().endswith((".zip", ".csv", ".xlsx", ".sav", ".dta")):
                fname += ".zip"
            items.append({
                "rel_path": f"{folder_label}/{fname}",
                "url": clean_url,
                "periodo": folder_label,
                "catalog_url": cat_url,
            })
    if not items:
        raise RuntimeError("No se encontraron enlaces de descarga en microdatos.dane.gov.co.")
    return items


def descubrir_recursos(client: httpx.Client, subfuente: str) -> list[dict]:
    if subfuente == "aranceleria":
        return _descubrir_aranceleria(client)
    if subfuente == "pib":
        return _descubrir_pib(client)
    if subfuente in ("geih", "micronegocios", "pobreza"):
        return _descubrir_nada(client, subfuente)
    raise ValueError(f"Sub-fuente no soportada: {subfuente}")


def _corte_desde_items(items: list[dict]) -> str:
    if not items:
        return "N/D"
    if len(items) == 1:
        return items[0]["rel_path"]
    return f"{len(items)} archivos ({items[-1]['periodo']})"


def _cargar_procesados(meta_dir: Path) -> set[str]:
    estado_path = meta_dir / "ETL" / "estado.json"
    if not estado_path.exists():
        return set()
    try:
        data = json.loads(estado_path.read_text(encoding="utf-8"))
        items = data.get("archivos_procesados")
        return set(items) if isinstance(items, list) else set()
    except Exception:
        return set()


def _hay_archivos_datos(archivos_dir: Path) -> bool:
    if not archivos_dir.exists():
        return False
    for p in archivos_dir.rglob("*"):
        if p.is_file() and not p.name.startswith("."):
            return True
    return False


def _item_ya_descargado(archivos_dir: Path, rel_path: str, procesados: set[str], tiene_datos: bool) -> bool:
    if (archivos_dir / rel_path).exists():
        return True
    if tiene_datos and rel_path in procesados:
        # Verificar que exista la carpeta de periodo/entrega con archivos descomprimidos
        parent_dir = (archivos_dir / rel_path).parent
        if parent_dir.exists() and any(f.is_file() for f in parent_dir.rglob("*")):
            return True
    return False


def _escribir_estado_json(
    meta_dir: Path,
    subfuente: str,
    estado_prod: str,
    corte_descargado: str | None,
    corte_disponible: str,
    nota: str,
    error_verificacion: str | None = None,
    archivos_procesados: list[str] | None = None,
) -> Path:
    cfg = SUBFUENTES_META[subfuente]
    ahora = datetime.now(timezone.utc)
    proxima = ahora + timedelta(days=cfg["dias_verif"])
    etl_dir = meta_dir / "ETL"
    etl_dir.mkdir(parents=True, exist_ok=True)

    estado_global = "fallida" if error_verificacion else estado_prod
    clave = f"dane_{subfuente}"
    payload = {
        "esquema_version": 1,
        "extractor": f"dane_{subfuente}",
        "fuente": f"DANE/{subfuente.upper()}",
        "estado": estado_global,
        "ultima_actualizacion": ahora.isoformat(),
        "ultimo_error_verificacion": (
            {"error": error_verificacion, "fecha": ahora.isoformat()} if error_verificacion else None
        ),
        "archivos_procesados": archivos_procesados if archivos_procesados is not None else sorted(_cargar_procesados(meta_dir)),
        "productos": {
            clave: {
                "clave": clave,
                "nombre": cfg["nombre"],
                "corte_descargado": corte_descargado,
                "corte_disponible": corte_disponible,
                "ultima_verificacion": ahora.isoformat(),
                "proxima_verificacion": proxima.isoformat(),
                "frecuencia_publicacion": cfg["frecuencia"],
                "estado": estado_global,
                "nota": nota,
            }
        },
    }
    estado_path = etl_dir / "estado.json"
    estado_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return estado_path


def _escribir_leeme(
    meta_dir: Path,
    subfuente: str,
    items_descargados: list[dict],
    total_bytes: int,
    duracion: float,
) -> Path:
    cfg = SUBFUENTES_META[subfuente]
    guia_dir = meta_dir / "Guia"
    guia_dir.mkdir(parents=True, exist_ok=True)
    leeme_path = guia_dir / "LEEME.txt"

    fecha_col = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    usuario = getpass.getuser() or "CADIT - DSA"
    size_mb = round(total_bytes / (1024 * 1024), 1)
    doc_names = ", ".join(Path(it["rel_path"]).name for it in items_descargados[:8])
    if len(items_descargados) > 8:
        doc_names += f" (+{len(items_descargados) - 8} más)"

    leeme_txt = (
        f"Documento: - {doc_names or cfg['nombre']}\n"
        f"URL: {cfg['origen_url']}\n"
        f"Periodo: {items_descargados[0].get('periodo', 'N/D')} .. {items_descargados[-1].get('periodo', 'N/D')}\n\n"
        f"Consultado por: {usuario} (DSA Automatizado)\n"
        f"Fecha: {fecha_col}\n\n"
        "Observación:\n"
        f"- {cfg['nombre']}: {len(items_descargados)} archivo(s) procesados ({size_mb} MB) en {duracion}s\n"
    )
    leeme_path.write_text(leeme_txt, encoding="utf-8")
    return leeme_path


def _registrar_ejecucion(meta_dir: Path, inicio_dt: datetime, resultado: str, detalle: str, count: int = 0) -> None:
    etl_dir = meta_dir / "ETL"
    etl_dir.mkdir(parents=True, exist_ok=True)
    fin_dt = datetime.now(timezone.utc)
    entry = {
        "fecha_inicio": inicio_dt.isoformat(),
        "fecha_fin": fin_dt.isoformat(),
        "resultado": resultado,
        "registros": count,
        "detalle": detalle,
    }
    with (etl_dir / "ejecuciones.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _organizar_ipm_pobreza(archivos_dir: Path) -> None:
    """Organiza los CSV de pobreza/IPM/<año>/ en IPM/<año>/{DEPARTAMENTAL,NACIONAL,PDET,Victimas_ECV}/."""
    ipm_dir = archivos_dir / "IPM"
    if not ipm_dir.exists():
        return
    for year_dir in sorted(ipm_dir.iterdir()):
        if not year_dir.is_dir() or not year_dir.name.isdigit():
            continue
        for csv_path in sorted(year_dir.glob("*.csv")):
            name_upper = csv_path.name.upper()
            if "DEPARTAMENTAL" in name_upper:
                categoria = "DEPARTAMENTAL"
            elif "NACIONAL" in name_upper:
                categoria = "NACIONAL"
            elif "PDET" in name_upper:
                categoria = "PDET"
            elif "VICTIMA" in name_upper:
                categoria = "Victimas_ECV"
            else:
                continue
            dest_dir = year_dir / categoria
            dest_dir.mkdir(parents=True, exist_ok=True)
            csv_path.replace(dest_dir / csv_path.name)


def main() -> int:
    parser = argparse.ArgumentParser(description="Extractor DANE (Arancelería, PIB, GEIH, Micronegocios)")
    parser.add_argument("--subfuente", required=True, choices=list(SUBFUENTES_META.keys()))
    parser.add_argument("--fuentes-base", type=str, default=None)
    parser.add_argument("--archivos-dir", type=str, default=None)
    parser.add_argument("--meta-dir", type=str, default=None)
    parser.add_argument("--verificar", action="store_true", help="Verifica archivos disponibles sin descargar")
    parser.add_argument("--force", action="store_true", help="Re-descarga todos los archivos aunque ya existan")
    args = parser.parse_args()

    sub = args.subfuente
    inicio_dt = datetime.now(timezone.utc)
    inicio = time.time()
    fuentes_base = resolver_fuentes_base(args.fuentes_base)
    meta_dir = Path(args.meta_dir) if args.meta_dir else (fuentes_base / "DANE" / sub.upper())
    archivos_dir = Path(args.archivos_dir) if args.archivos_dir else (meta_dir / "Archivos")
    archivos_dir.mkdir(parents=True, exist_ok=True)

    with httpx.Client(headers=HEADERS, timeout=30, follow_redirects=True) as client:
        if args.verificar:
            try:
                items = descubrir_recursos(client, sub)
                procesados = _cargar_procesados(meta_dir)
                tiene_datos = _hay_archivos_datos(archivos_dir)
                faltantes = [
                    it for it in items
                    if not _item_ya_descargado(archivos_dir, it["rel_path"], procesados, tiene_datos)
                ]
                existentes = len(items) - len(faltantes)
                corte_disp = _corte_desde_items(items)

                if existentes == 0:
                    estado_prod = "sin_descarga"
                    corte_desc = None
                    nota = f"Listo para descargar {len(items)} archivo(s) oficial(es)."
                elif faltantes:
                    estado_prod = "datos_nuevos"
                    corte_desc = f"{existentes}/{len(items)} archivos"
                    nota = f"Faltan {len(faltantes)} archivo(s) nuevos/pendientes (ej. {faltantes[-1]['rel_path']})."
                else:
                    estado_prod = "al_dia"
                    corte_desc = corte_disp
                    nota = f"Todos los {len(items)} archivos están descargados y vigentes."

                _escribir_estado_json(
                    meta_dir=meta_dir,
                    subfuente=sub,
                    estado_prod=estado_prod,
                    corte_descargado=corte_desc,
                    corte_disponible=corte_disp,
                    nota=nota,
                )
                print(json.dumps({
                    "ok": True,
                    "subfuente": sub,
                    "estado": estado_prod,
                    "total_remoto": len(items),
                    "existentes": existentes,
                    "faltantes": len(faltantes),
                    "nota": nota,
                }, ensure_ascii=False, indent=2))
                return 0
            except Exception as exc:
                _escribir_estado_json(
                    meta_dir=meta_dir,
                    subfuente=sub,
                    estado_prod="fallida",
                    corte_descargado=None,
                    corte_disponible="desconocido",
                    nota=f"Error verificando {sub}: {exc}",
                    error_verificacion=str(exc),
                )
                raise

        # Descarga incremental (solo faltantes, o todo si --force / aranceleria / pib)
        try:
            items = descubrir_recursos(client, sub)
            procesados = _cargar_procesados(meta_dir)
            tiene_datos = _hay_archivos_datos(archivos_dir)
            # Para aranceleria y pib (archivos livianos/versionados) descargamos siempre; para microdatos solo faltantes salvo --force
            if sub in ("aranceleria", "pib") or args.force:
                pendientes = items
            else:
                pendientes = [
                    it for it in items
                    if not _item_ya_descargado(archivos_dir, it["rel_path"], procesados, tiene_datos)
                ]

            total_bytes = 0
            for idx, it in enumerate(pendientes, 1):
                dest = archivos_dir / it["rel_path"]
                print(f"[{idx}/{len(pendientes)}] Descargando {it['rel_path']} ...", flush=True)
                total_bytes += _descargar_archivo_atomico(client, it["url"], dest)

            # Extracción en sitio y limpieza de .zip (incluidos .zip anidados); en microdatos conservar solo .csv
            only_ext = {".csv"} if sub in ("geih", "micronegocios", "pobreza") else None
            zip_res = extraer_y_limpiar_zips(
                archivos_dir,
                allowed_extensions=only_ext,
                flatten_depth=2 if sub == "pobreza" else 0,
            )
            if zip_res["errores"]:
                raise RuntimeError("Errores al descomprimir .zip: " + "; ".join(zip_res["errores"]))
            if sub == "pobreza":
                _organizar_ipm_pobreza(archivos_dir)

            nuevos_procesados = sorted(procesados | {it["rel_path"] for it in items})
            duracion = round(time.time() - inicio, 1)
            corte = _corte_desde_items(items)
            extra_zip = (
                f" ({zip_res['zips_procesados']} .zip extraídos y limpiados)"
                if zip_res["zips_procesados"] > 0
                else ""
            )
            nota = f"{len(pendientes)} descargado(s) / {len(items)} totales en {duracion}s{extra_zip}."

            _escribir_estado_json(
                meta_dir=meta_dir,
                subfuente=sub,
                estado_prod="al_dia",
                corte_descargado=corte,
                corte_disponible=corte,
                nota=nota,
                archivos_procesados=nuevos_procesados,
            )
            _escribir_leeme(meta_dir, sub, items, total_bytes, duracion)
            _registrar_ejecucion(meta_dir, inicio_dt, "exitoso", nota, len(pendientes))
            print(f"DANE/{sub} completado en {duracion}s -> {archivos_dir} ({nota})")
            return 0
        except Exception as exc:
            _registrar_ejecucion(meta_dir, inicio_dt, "fallido", str(exc), 0)
            raise


if __name__ == "__main__":
    raise SystemExit(main())
