#!/usr/bin/env python3
"""
Extractor automatizado para TerriData (DNP) — Descarga completa (TXT ZIP).
Usa curl.exe (SChannel nativo en Windows) para evitar timeouts de handshake TLS
y realizar verificación ligera por HEAD (Last-Modified / Content-Length) y
descarga atómica con validación de ZIP.
"""

import argparse
import email.utils
import getpass
import json
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "scripts"))
from zip_cleaner import extraer_y_limpiar_zips  # noqa: E402

TERRIDATA_ZIP_URL = (
    "https://terridata.dnp.gov.co/shared-assets/docs/descargas/txt/dimensiones/TerriData.txt.zip"
)
PORTAL_URL = "https://terridata.dnp.gov.co/index-app.html#/descargas"
OUTPUT_FILENAME = "TerriData.txt.zip"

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


def _head_remoto(url: str) -> dict:
    proc = subprocess.run(
        ["curl.exe", "-s", "-I", "-L", "--max-time", "25", url],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    headers: dict[str, str] = {}
    for line in proc.stdout.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            headers[k.strip().lower()] = v.strip()

    last_mod_raw = headers.get("last-modified", "")
    last_mod_dt = None
    if last_mod_raw:
        try:
            last_mod_dt = email.utils.parsedate_to_datetime(last_mod_raw)
            if last_mod_dt.tzinfo is None:
                last_mod_dt = last_mod_dt.replace(tzinfo=timezone.utc)
        except Exception:
            last_mod_dt = None

    content_length = None
    if headers.get("content-length", "").isdigit():
        content_length = int(headers["content-length"])

    return {
        "last_modified_dt": last_mod_dt,
        "last_modified_raw": last_mod_raw,
        "content_length": content_length,
        "etag": headers.get("etag", "").strip('"'),
    }


def _escribir_estado_json(
    fuente_dir: Path,
    estado_prod: str,
    corte_descargado: str | None,
    corte_disponible: str,
    nota: str,
    error_verificacion: str | None = None,
) -> Path:
    ahora = datetime.now(timezone.utc)
    proxima = ahora + timedelta(days=15)
    etl_dir = fuente_dir / "ETL"
    etl_dir.mkdir(parents=True, exist_ok=True)

    estado_global = "fallida" if error_verificacion else estado_prod
    payload = {
        "esquema_version": 1,
        "extractor": "terridata_dnp",
        "fuente": "TerriData",
        "estado": estado_global,
        "ultima_actualizacion": ahora.isoformat(),
        "ultimo_error_verificacion": (
            {"error": error_verificacion, "fecha": ahora.isoformat()} if error_verificacion else None
        ),
        "productos": {
            "terridata_txt_zip": {
                "clave": "terridata_txt_zip",
                "nombre": "TerriData Completo (TerriData.txt.zip)",
                "corte_descargado": corte_descargado,
                "corte_disponible": corte_disponible,
                "ultima_verificacion": ahora.isoformat(),
                "proxima_verificacion": proxima.isoformat(),
                "frecuencia_publicacion": "trimestral",
                "estado": estado_global,
                "nota": nota,
            }
        },
    }
    estado_path = etl_dir / "estado.json"
    estado_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return estado_path


def _escribir_leeme(fuente_dir: Path, corte: str, size_bytes: int, duracion: float) -> Path:
    guia_dir = fuente_dir / "Guia"
    guia_dir.mkdir(parents=True, exist_ok=True)
    leeme_path = guia_dir / "LEEME.txt"
    fecha_col = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    usuario = getpass.getuser() or "CADIT - DSA"
    size_mb = round(size_bytes / (1024 * 1024), 1)

    leeme_txt = (
        f"Documento: - {OUTPUT_FILENAME} (Archivos/{OUTPUT_FILENAME})\n"
        f"URL: {TERRIDATA_ZIP_URL}\n"
        f"Periodo: 2000-2025 | Corte servidor: {corte}\n\n"
        f"Consultado por: {usuario} (DSA Automatizado)\n"
        f"Fecha: {fecha_col}\n\n"
        "Observación:\n"
        f"- Portal origen: {PORTAL_URL}\n"
        f"- Descarga completa (TXT) de todas las dimensiones/indicadores ({size_mb} MB) en {duracion}s\n"
    )
    leeme_path.write_text(leeme_txt, encoding="utf-8")
    return leeme_path


def _registrar_ejecucion(fuente_dir: Path, inicio_dt: datetime, resultado: str, detalle: str, bytes_dl: int = 0) -> None:
    etl_dir = fuente_dir / "ETL"
    etl_dir.mkdir(parents=True, exist_ok=True)
    fin_dt = datetime.now(timezone.utc)
    entry = {
        "fecha_inicio": inicio_dt.isoformat(),
        "fecha_fin": fin_dt.isoformat(),
        "resultado": resultado,
        "registros": bytes_dl,
        "detalle": detalle,
    }
    with (etl_dir / "ejecuciones.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Extractor TerriData DNP (DSA CADIT)")
    parser.add_argument("--fuentes-base", type=str, default=None, help="Ruta base de FUENTES_T")
    parser.add_argument("--archivos-dir", type=str, default=None, help="Carpeta destino directa para los datos (Landing Zone)")
    parser.add_argument("--meta-dir", type=str, default=None, help="Carpeta destino para trazabilidad (ETL/, Guia/)")
    parser.add_argument("--verificar", action="store_true", help="Verifica por HEAD sin descargar el ZIP")
    args = parser.parse_args()

    inicio_dt = datetime.now(timezone.utc)
    inicio = time.time()
    fuentes_base = resolver_fuentes_base(args.fuentes_base)
    fuente_dir = Path(args.meta_dir) if args.meta_dir else (fuentes_base / "TerriData")
    archivos_dir = Path(args.archivos_dir) if args.archivos_dir else (fuente_dir / "Archivos")
    archivos_dir.mkdir(parents=True, exist_ok=True)
    zip_destino = archivos_dir / OUTPUT_FILENAME

    if args.verificar:
        try:
            meta = _head_remoto(TERRIDATA_ZIP_URL)
            last_mod_dt = meta["last_modified_dt"]
            size_remoto = meta["content_length"]
            size_mb = round(size_remoto / (1024 * 1024), 1) if size_remoto else 0
            corte_disp = (
                f"{last_mod_dt.strftime('%Y-%m-%d')} ({size_mb} MB)"
                if last_mod_dt
                else f"Disponible ({size_mb} MB)"
            )

            data_files = [p for p in archivos_dir.rglob("*") if p.is_file() and not p.name.startswith(".")]
            if not data_files:
                estado_prod = "sin_descarga"
                corte_desc = None
                nota = "No hay archivos descargados en la carpeta de TerriData."
            else:
                latest_file = max(data_files, key=lambda p: p.stat().st_mtime)
                st = latest_file.stat()
                local_dt = datetime.fromtimestamp(st.st_mtime, tz=timezone.utc)
                local_mb = round(st.st_size / (1024 * 1024), 1)
                corte_desc = f"{local_dt.strftime('%Y-%m-%d')} ({local_mb} MB)"

                vigente_por_fecha = last_mod_dt is None or local_dt >= last_mod_dt
                if vigente_por_fecha:
                    estado_prod = "al_dia"
                    nota = f"Archivo local vigente ({latest_file.name}, {local_mb} MB)."
                else:
                    estado_prod = "datos_nuevos"
                    nota = f"Nuevo corte disponible en DNP ({corte_disp})."

            _escribir_estado_json(
                fuente_dir=fuente_dir,
                estado_prod=estado_prod,
                corte_descargado=corte_desc,
                corte_disponible=corte_disp,
                nota=nota,
            )
            print(json.dumps({
                "ok": True,
                "estado": estado_prod,
                "corte_descargado": corte_desc,
                "corte_disponible": corte_disp,
                "nota": nota,
            }, ensure_ascii=False, indent=2))
            return 0
        except Exception as exc:
            _escribir_estado_json(
                fuente_dir=fuente_dir,
                estado_prod="fallida",
                corte_descargado=None,
                corte_disponible="desconocido",
                nota=f"Error al verificar TerriData: {exc}",
                error_verificacion=str(exc),
            )
            raise

    # Descarga completa atómica con staging temporal
    try:
        meta = _head_remoto(TERRIDATA_ZIP_URL)
        last_mod_dt = meta["last_modified_dt"]
        size_remoto = meta["content_length"]

        with tempfile.NamedTemporaryFile(prefix="terridata_", suffix=".zip", delete=False) as tmp:
            tmp_path = Path(tmp.name)

        try:
            subprocess.run(
                ["curl.exe", "-f", "-L", "--max-time", "600", "-o", str(tmp_path), TERRIDATA_ZIP_URL],
                check=True,
            )
            if not zipfile.is_zipfile(tmp_path) or tmp_path.stat().st_size < 1_000_000:
                raise RuntimeError("El archivo descargado no es un ZIP válido de TerriData.")
            os.replace(tmp_path, zip_destino)
        finally:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)

        duracion = round(time.time() - inicio, 1)
        size_zip = zip_destino.stat().st_size
        size_mb = round(size_zip / (1024 * 1024), 1)

        # Extracción en sitio y limpieza del .zip
        zip_res = extraer_y_limpiar_zips(archivos_dir)
        if zip_res["errores"]:
            raise RuntimeError("Error descomprimiendo TerriData.txt.zip: " + "; ".join(zip_res["errores"]))

        corte = (
            f"{last_mod_dt.strftime('%Y-%m-%d')} ({size_mb} MB)"
            if last_mod_dt
            else f"{datetime.now().strftime('%Y-%m-%d')} ({size_mb} MB)"
        )
        nota = f"Descargado, extraído y limpiado {OUTPUT_FILENAME} ({zip_res['archivos_extraidos']} archivo(s)) en {duracion}s."

        _escribir_estado_json(
            fuente_dir=fuente_dir,
            estado_prod="al_dia",
            corte_descargado=corte,
            corte_disponible=corte,
            nota=nota,
        )
        _escribir_leeme(fuente_dir, corte, size_zip, duracion)
        _registrar_ejecucion(fuente_dir, inicio_dt, "exitoso", nota, size_zip)
        print(f"TerriData descargado y extraído en {duracion}s -> {archivos_dir}")
        return 0
    except Exception as exc:
        _registrar_ejecucion(fuente_dir, inicio_dt, "fallido", str(exc), 0)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
