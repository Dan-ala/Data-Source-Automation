"""
Orquestador CADIT para fuentes de Datos Abiertos (Socrata / datos.gov.co).

Verifica actualizaciones en datos.gov.co, descarga datasets nuevos en
<FUENTES_T>/<FUENTE>/Archivos/, y mantiene sincronizados:
  - ETL/estado.json (compatible con el Dashboard CADIT / esquema OLE)
  - ETL/ejecuciones.jsonl (auditoría JSONL)
  - Guia/LEEME.txt (ficha de control actualizada)
"""

from __future__ import annotations

import asyncio
import csv
import getpass
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import duckdb

from app.models.schemas import DownloadFormat, DownloadStatus
from app.services.downloader import DownloadManager
from app.services.socrata import SocrataClient

try:
    BOGOTA_TZ = ZoneInfo("America/Bogota")
except Exception:
    BOGOTA_TZ = timezone(timedelta(hours=-5))
ORDEN_GRAVEDAD = ["fallida", "datos_nuevos", "vencida", "sin_descarga", "al_dia"]
CATALOG_PATH = Path(__file__).resolve().parents[1] / "core" / "sources_catalog.json"

DEFAULT_FUENTES_CANDIDATES = [
    Path(r"C:\Users\daniel.alarcon.f\uniminuto.edu\G- Storage OEDE - VAC - FUENTES_T"),
    Path(r"C:\Users\danie\uniminuto.edu\G- Storage OEDE - VAC - FUENTES_T"),
]

BLOCK_START = "=== REGISTRO AUTOMÁTICO DATOS ABIERTOS (CADIT) ==="
BLOCK_END = "=== FIN REGISTRO AUTOMÁTICO DATOS ABIERTOS ==="


def load_catalog(catalog_path: Path | None = None) -> dict[str, dict[str, Any]]:
    """Carga el catálogo declarativo de fuentes de Datos Abiertos."""
    path = catalog_path or CATALOG_PATH
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload.get("sources", {})


def resolve_fuentes_base_path(explicit_base: str | Path | None = None) -> Path:
    """Resuelve la ruta raíz de FUENTES_T siguiendo la política multi-entorno CADIT."""
    if explicit_base:
        return Path(explicit_base).expanduser().resolve()

    env_path = os.environ.get("EXTERNAL_FUENTES_PATH")
    if env_path and env_path.strip():
        return Path(env_path.strip()).expanduser().resolve()

    for candidate in DEFAULT_FUENTES_CANDIDATES:
        if candidate.exists():
            return candidate

    return DEFAULT_FUENTES_CANDIDATES[-1]


def _parse_iso_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=BOGOTA_TZ)
    except ValueError:
        return None


def _to_bogota_iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(BOGOTA_TZ).isoformat()


def _is_newer_cut(corte_disp: str | None, corte_desc: str | None) -> bool:
    """Retorna True si el corte disponible en Socrata es más reciente que el descargado."""
    if not corte_disp or not corte_desc:
        return False
    dt_disp = _parse_iso_dt(corte_disp)
    dt_desc = _parse_iso_dt(corte_desc)
    if dt_disp and dt_desc:
        return dt_disp > dt_desc
    return corte_disp.strip() > corte_desc.strip()


def calcular_estado_global(productos: dict[str, dict[str, Any]]) -> str:
    """Calcula el estado global según la peor gravedad de sus datasets."""
    if not productos:
        return "sin_descarga"
    presentes = {p.get("estado") for p in productos.values() if isinstance(p, dict) and p.get("estado")}
    for estado in ORDEN_GRAVEDAD:
        if estado in presentes:
            return estado
    return "al_dia"


def evaluar_estado_dataset(
    corte_descargado: str | None,
    corte_disponible: str | None,
    proxima_verificacion: str | None,
    tuvo_error: bool = False,
    now: datetime | None = None,
) -> str:
    """Evalúa el estado CADIT de un dataset individual."""
    if tuvo_error:
        return "fallida"
    if not corte_descargado:
        return "sin_descarga"
    if corte_disponible and _is_newer_cut(corte_disponible, corte_descargado):
        return "datos_nuevos"
    dt_prox = _parse_iso_dt(proxima_verificacion)
    ref_now = now or datetime.now(BOGOTA_TZ)
    if dt_prox and ref_now > dt_prox:
        return "vencida"
    return "al_dia"


def validate_downloaded_file(
    file_path: Path,
    expected_columns: list[str] | None = None,
) -> tuple[bool, int, list[str], str | None]:
    """
    Validación de calidad (Sección 4.6):
    - Comprueba que el archivo existe y no está vacío (> 0 bytes).
    - Verifica que abre, tiene columnas y al menos 1 fila de datos.
    - Compara las columnas contra la versión anterior si expected_columns existe.
    """
    if not file_path.exists() or not file_path.is_file():
        return False, 0, [], f"Archivo no encontrado: {file_path.name}"
    if file_path.stat().st_size == 0:
        return False, 0, [], f"El archivo {file_path.name} está vacío (0 bytes)."

    suffix = file_path.suffix.lower()
    columns: list[str] = []
    row_count = 0

    if suffix == ".parquet":
        conn = duckdb.connect(":memory:")
        try:
            row_count = int(conn.execute("SELECT COUNT(*) FROM read_parquet(?)", [str(file_path)]).fetchone()[0])
            desc = conn.execute("DESCRIBE SELECT * FROM read_parquet(?)", [str(file_path)]).fetchall()
            columns = [str(r[0]) for r in desc]
        except Exception as exc:
            return False, 0, [], f"No se pudo leer Parquet {file_path.name}: {exc}"
        finally:
            conn.close()
    else:
        for enc in ("utf-8-sig", "latin-1"):
            try:
                with file_path.open("r", encoding=enc, errors="strict", newline="") as fh:
                    reader = csv.reader(fh)
                    header = next(reader, None)
                    if not header:
                        return False, 0, [], f"El archivo {file_path.name} no tiene cabecera."
                    columns = [c.strip() for c in header if c.strip()]
                    row_count = sum(1 for row in reader if any(cell.strip() for cell in row))
                break
            except UnicodeDecodeError:
                continue
            except Exception as exc:
                return False, 0, [], f"Error leyendo CSV {file_path.name}: {exc}"

    if not columns:
        return False, row_count, [], f"El archivo {file_path.name} no tiene columnas válidas."
    if row_count <= 0:
        return False, 0, columns, f"El archivo {file_path.name} no contiene filas de datos."

    if expected_columns:
        prev_set = set(expected_columns)
        curr_set = set(columns)
        if prev_set != curr_set:
            faltantes = sorted(prev_set - curr_set)
            nuevas = sorted(curr_set - prev_set)
            return (
                False,
                row_count,
                columns,
                f"Cambio de estructura en {file_path.name}: faltan={faltantes}, nuevas={nuevas}",
            )

    return True, row_count, columns, None


def _find_local_dataset_file(
    archivos_dir: Path,
    ds_id: str,
    expected_filename: str | None = None,
) -> Path | None:
    """Busca en archivos_dir un archivo completo (no .part) perteneciente a ds_id."""
    if not archivos_dir.exists():
        return None
    if expected_filename:
        cand = archivos_dir / expected_filename
        if cand.is_file() and not cand.name.lower().endswith(".part") and cand.stat().st_size > 0:
            return cand
    ds_token = ds_id.lower()
    for p in archivos_dir.iterdir():
        if p.is_file() and not p.name.lower().endswith(".part") and ds_token in p.name.lower():
            if p.stat().st_size > 0:
                return p
    return None


def _read_existing_estado(estado_path: Path) -> dict[str, Any]:
    if not estado_path.exists():
        return {}
    try:
        data = json.loads(estado_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _append_ejecucion(etl_dir: Path, entry: dict[str, Any]) -> None:
    etl_dir.mkdir(parents=True, exist_ok=True)
    log_path = etl_dir / "ejecuciones.jsonl"
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def update_leeme_file(
    source_dir: Path,
    source_key: str,
    cfg: dict[str, Any],
    estado_global: str,
    productos: dict[str, dict[str, Any]],
    downloaded_files: list[dict[str, Any]],
) -> Path:
    """
    Actualiza Guia/LEEME.txt manteniendo un bloque estructurado CADIT sin borrar
    notas manuales previas fuera del bloque.
    """
    guia_dir = source_dir / "Guia"
    guia_dir.mkdir(parents=True, exist_ok=True)
    leeme_path = guia_dir / "LEEME.txt"

    now_str = datetime.now(BOGOTA_TZ).strftime("%Y-%m-%d %H:%M:%S %Z")
    domain = cfg.get("domain", "www.datos.gov.co")
    responsable = getpass.getuser()

    doc_names = [f["nombre"] for f in downloaded_files] if downloaded_files else [
        f"{(p.get('nombre') or ds_id)} ({ds_id})" for ds_id, p in productos.items()
    ]
    doc_line = ", ".join(doc_names) if doc_names else cfg.get("display_name", source_key)
    urls_line = ", ".join(f"https://{domain}/d/{ds_id}" for ds_id in productos.keys()) or f"https://{domain}"
    cortes = [p.get("corte_descargado") or p.get("corte_disponible") for p in productos.values() if (p.get("corte_descargado") or p.get("corte_disponible"))]
    periodo_line = f"{cfg.get('frecuencia_publicacion', 'N/D')} | Cortes: {', '.join(cortes) if cortes else 'N/D'}"

    lines = [
        BLOCK_START,
        f"Documento: - {doc_line}",
        f"URL: {urls_line}",
        f"Periodo: {periodo_line}",
        "",
        f"Consultado por: {responsable}",
        f"Fecha: {now_str}",
        "",
        "Observación:",
        f"- Fuente: {cfg.get('display_name', source_key)} ({source_key})",
        "- Extractor: datos_abiertos_downloader (CADIT UNIMINUTO)",
        f"- Estado global: {estado_global}",
        "",
        "Datasets configurados (datos.gov.co):",
    ]
    if not productos:
        lines.append("  - Sin datasets 4x4 configurados en sources_catalog.json")
    else:
        for ds_id, p in productos.items():
            nombre = p.get("nombre") or ds_id
            lines.append(
                f"  - [{p.get('estado', 'sin_descarga')}] {nombre} ({ds_id}) | "
                f"URL: https://{domain}/d/{ds_id} | "
                f"Descargado: {p.get('corte_descargado') or 'Ninguno'} | "
                f"Disponible: {p.get('corte_disponible') or 'N/D'}"
            )

    if downloaded_files:
        lines.append("")
        lines.append("Archivos descargados en esta ejecución:")
        for f in downloaded_files:
            lines.append(f"  - {f['nombre']} ({f.get('filas', 0)} filas)")

    lines.append(BLOCK_END)
    block_text = "\n".join(lines)

    if leeme_path.exists():
        existing = leeme_path.read_text(encoding="utf-8", errors="replace")
        if BLOCK_START in existing and BLOCK_END in existing:
            before = existing.split(BLOCK_START, 1)[0].rstrip()
            after = existing.split(BLOCK_END, 1)[1].lstrip()
            parts = [p for p in (before, block_text, after) if p]
            new_content = "\n\n".join(parts) + "\n"
        else:
            new_content = existing.rstrip() + "\n\n" + block_text + "\n"
    else:
        new_content = block_text + "\n"

    leeme_path.write_text(new_content, encoding="utf-8")
    return leeme_path


LANDING_REL_MAP: dict[str, str] = {
    "SINEB": "educacion/sineb/sineb",
    "PATENTES_SIC": "innovacion/patentes/patentes",
    "ICETEX": "educacion/icetex/icetex",
    "LATAM": "educacion/latam/latam",
    "SENA": "educacion/sena/sena",
    "MINTIC": "innovacion/mintic/mintic",
    "TURISMO": "servicios/registro_nacional_turismo/registro_nacional_turismo",
    "PLANESDESARROLLO": "territorio/planes_desarrollo/planes_desarrollo",
    "RUES": "territorio/rues/rues",
}


async def sync_cadit_source(
    source_key: str,
    cfg: dict[str, Any],
    base_path: Path,
    check_only: bool = False,
    force: bool = False,
    socrata_client: SocrataClient | None = None,
    download_manager: DownloadManager | None = None,
    archivos_dir_override: Path | None = None,
    meta_dir_override: Path | None = None,
) -> dict[str, Any]:
    """
    Sincroniza o verifica una fuente institucional de Datos Abiertos:
    consulta metadata en Socrata, descarga si corresponde, actualiza estado.json,
    ejecuciones.jsonl y Guia/LEEME.txt.
    """
    source_dir = meta_dir_override or (base_path / cfg["folder"])
    archivos_dir = archivos_dir_override or (source_dir / "Archivos")
    etl_dir = source_dir / "ETL"
    archivos_dir.mkdir(parents=True, exist_ok=True)
    etl_dir.mkdir(parents=True, exist_ok=True)

    if not check_only:
        # Limpiar descargas parciales huérfanas de ejecuciones interrumpidas
        for stale_part in archivos_dir.glob("*.part"):
            stale_part.unlink(missing_ok=True)

    estado_path = etl_dir / "estado.json"
    prev_estado = _read_existing_estado(estado_path)
    prev_productos: dict[str, Any] = prev_estado.get("productos", {}) if isinstance(prev_estado.get("productos"), dict) else {}

    client = socrata_client or SocrataClient()
    domain = cfg.get("domain", "www.datos.gov.co")
    freq_dias = int(cfg.get("frecuencia_verificacion_dias", 7))
    frecuencia_pub = cfg.get("frecuencia_publicacion")
    datasets = cfg.get("datasets", [])

    now = datetime.now(BOGOTA_TZ)
    now_iso = now.isoformat()
    prox_iso = (now + timedelta(days=freq_dias)).isoformat()

    new_productos: dict[str, dict[str, Any]] = {}
    downloaded_files: list[dict[str, Any]] = []
    ultimo_error: dict[str, str] | None = None
    to_download: list[dict[str, Any]] = []

    if not datasets:
        new_productos["catalogo_pendiente"] = {
            "nombre": "Catálogo pendiente de IDs 4x4",
            "corte_descargado": None,
            "corte_disponible": None,
            "ultima_verificacion": now_iso,
            "proxima_verificacion": prox_iso,
            "frecuencia_publicacion": frecuencia_pub,
            "estado": "sin_descarga",
            "nota": "Agrega los IDs 4x4 de datos.gov.co en sources_catalog.json.",
        }

    for ds in datasets:
        ds_id = ds["id"]
        ds_name = ds.get("nombre", ds_id)
        prev_p = prev_productos.get(ds_id, {}) if isinstance(prev_productos.get(ds_id), dict) else {}
        corte_descargado = prev_p.get("corte_descargado")
        corte_disponible = prev_p.get("corte_disponible")
        expected_archivo = prev_p.get("archivo") if isinstance(prev_p.get("archivo"), str) else None
        local_file = _find_local_dataset_file(archivos_dir, ds_id, expected_archivo)
        tuvo_error = False
        nota = prev_p.get("nota")

        if corte_descargado and local_file is None:
            corte_descargado = None
            nota = f"Archivo local de {ds_id} no encontrado en Archivos/."

        try:
            meta = await client.get_metadata(domain, ds_id, include_preview=False)
            corte_disponible = _to_bogota_iso(meta.rows_updated_at) or corte_disponible
            if local_file is not None:
                nota = None
        except Exception as exc:
            tuvo_error = True
            nota = f"Error consultando Socrata: {exc}"
            ultimo_error = {"error": nota, "fecha": now_iso}

        estado_ds = evaluar_estado_dataset(
            corte_descargado=corte_descargado,
            corte_disponible=corte_disponible,
            proxima_verificacion=prox_iso,
            tuvo_error=tuvo_error,
            now=now,
        )

        new_productos[ds_id] = {
            "nombre": ds_name,
            "corte_descargado": corte_descargado,
            "corte_disponible": corte_disponible,
            "ultima_verificacion": now_iso,
            "proxima_verificacion": prox_iso,
            "frecuencia_publicacion": frecuencia_pub,
            "estado": estado_ds,
            "nota": nota,
            "columnas": prev_p.get("columnas"),
            "archivo": local_file.name if local_file is not None else expected_archivo,
        }

        if not check_only and not tuvo_error and (force or estado_ds in ("sin_descarga", "datos_nuevos")):
            to_download.append(ds)

    if to_download:
        manager = download_manager or DownloadManager(downloads_dir=archivos_dir)
        fmt = DownloadFormat(cfg.get("format", "csv"))
        auto_mb = cfg.get("auto_parquet_mb", 50)
        fecha_inicio = datetime.now(BOGOTA_TZ).isoformat()

        tasks = manager.enqueue_batch(
            items=[d["id"] for d in to_download],
            fmt=fmt,
            default_domain=domain,
            auto_parquet_mb=auto_mb,
            output_dir=str(archivos_dir),
        )
        pending = {t.task_id: d for t, d in zip(tasks, to_download)}
        while pending:
            await asyncio.sleep(0.3)
            for tid in list(pending.keys()):
                task = manager.get_task(tid)
                if task and task.status in (DownloadStatus.COMPLETED, DownloadStatus.FAILED, DownloadStatus.CANCELLED):
                    ds_info = pending.pop(tid)
                    ds_id = ds_info["id"]
                    if task.status == DownloadStatus.COMPLETED and task.file_path:
                        downloaded_path = Path(task.file_path)
                        prev_cols = new_productos[ds_id].get("columnas")
                        ok_calidad, valid_rows, cols, err_calidad = validate_downloaded_file(
                            downloaded_path,
                            expected_columns=prev_cols if isinstance(prev_cols, list) else None,
                        )
                        if ok_calidad:
                            corte_actual = new_productos[ds_id]["corte_disponible"] or now_iso
                            new_productos[ds_id]["corte_descargado"] = corte_actual
                            new_productos[ds_id]["estado"] = "al_dia"
                            new_productos[ds_id]["nota"] = None
                            new_productos[ds_id]["columnas"] = cols
                            new_productos[ds_id]["archivo"] = downloaded_path.name
                            downloaded_files.append({
                                "nombre": downloaded_path.name,
                                "filas": valid_rows,
                                "columnas": len(cols),
                                "dataset_id": ds_id,
                            })
                        else:
                            new_productos[ds_id]["estado"] = "fallida"
                            new_productos[ds_id]["nota"] = err_calidad
                            ultimo_error = {
                                "error": err_calidad or "Fallo de validación de calidad",
                                "fecha": datetime.now(BOGOTA_TZ).isoformat(),
                            }
                    else:
                        err_msg = task.error or "Fallo en descarga"
                        new_productos[ds_id]["estado"] = "fallida"
                        new_productos[ds_id]["nota"] = err_msg
                        ultimo_error = {"error": f"{ds_id}: {err_msg}", "fecha": datetime.now(BOGOTA_TZ).isoformat()}

        _append_ejecucion(
            etl_dir,
            {
                "fuente": source_key,
                "fecha_inicio": fecha_inicio,
                "fecha_fin": datetime.now(BOGOTA_TZ).isoformat(),
                "resultado": "fallido" if ultimo_error else "exitoso",
                "responsable": getpass.getuser(),
                "parametros": {"modo": "cadit_sync", "datasets": [d["id"] for d in to_download]},
                "archivos": downloaded_files,
                "error": ultimo_error["error"] if ultimo_error else "",
                "tipo_error": "fuente" if ultimo_error else "",
            },
        )

    estado_global = calcular_estado_global(new_productos)
    estado_payload = {
        "esquema_version": 1,
        "fuente": source_key,
        "extractor": "datos_abiertos_downloader",
        "estado": estado_global,
        "ultima_actualizacion": now_iso,
        "ultimo_error_verificacion": ultimo_error,
        "productos": new_productos,
    }
    estado_path.write_text(json.dumps(estado_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    leeme_path = update_leeme_file(
        source_dir=source_dir,
        source_key=source_key,
        cfg=cfg,
        estado_global=estado_global,
        productos=new_productos,
        downloaded_files=downloaded_files,
    )

    return {
        "source": source_key,
        "folder": str(source_dir),
        "estado": estado_global,
        "datasets_total": len(datasets),
        "downloaded": len(downloaded_files),
        "estado_path": str(estado_path),
        "leeme_path": str(leeme_path),
    }
