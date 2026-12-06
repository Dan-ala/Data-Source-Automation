#!/usr/bin/env python3
"""
Wrapper CADIT DSA para el extractor REPS (MinSalud).
Orquesta la verificación (--verificar) y descarga de los 7 archivos oficiales en
FUENTES_T/REPS/Archivos, actualizando ETL/estado.json, ETL/ejecuciones.jsonl y Guia/LEEME.txt.
"""

import argparse
import getpass
import json
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reps_export  # noqa: E402

CANDIDATE_FUENTES_PATHS = [
    Path(r"C:\Users\daniel.alarcon.f\uniminuto.edu\G- Storage OEDE - VAC - FUENTES_T"),
    Path(r"C:\Users\danie\uniminuto.edu\G- Storage OEDE - VAC - FUENTES_T"),
]

ORDEN_GRAVEDAD = ["fallida", "datos_nuevos", "vencida", "sin_descarga", "al_dia"]


def resolver_fuentes_base(custom_base: str | None = None) -> Path:
    if custom_base:
        return Path(custom_base)
    for p in CANDIDATE_FUENTES_PATHS:
        if p.exists():
            return p
    return Path(__file__).resolve().parent.parent.parent / "fuentes"


def _estado_global(productos: dict) -> str:
    presentes = {p.get("estado", "sin_descarga") for p in productos.values()}
    for grav in ORDEN_GRAVEDAD:
        if grav in presentes:
            return grav
    return "sin_descarga"


def _escribir_estado_json(
    fuente_dir: Path,
    productos: dict,
    error_verificacion: str | None = None,
) -> Path:
    ahora = datetime.now(timezone.utc)
    etl_dir = fuente_dir / "ETL"
    etl_dir.mkdir(parents=True, exist_ok=True)
    estado_path = etl_dir / "estado.json"

    estado = "fallida" if error_verificacion else _estado_global(productos)
    payload = {
        "esquema_version": 1,
        "extractor": "reps_minsalud",
        "fuente": "REPS",
        "estado": estado,
        "ultima_actualizacion": ahora.isoformat(),
        "ultimo_error_verificacion": (
            {"error": error_verificacion, "fecha": ahora.isoformat()} if error_verificacion else None
        ),
        "productos": productos,
    }
    estado_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return estado_path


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


def _escribir_leeme(fuente_dir: Path, resultados: list[dict], duracion: float) -> Path:
    guia_dir = fuente_dir / "Guia"
    guia_dir.mkdir(parents=True, exist_ok=True)
    leeme_path = guia_dir / "LEEME.txt"

    fecha_col = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    usuario = getpass.getuser() or "CADIT - DSA"
    ok_items = [r for r in resultados if r.get("estado") != "error"]
    docs_line = ", ".join(r.get("archivo", r.get("modulo", "")) for r in ok_items) or "Sin archivos"

    cortes = sorted({r.get("fecha_corte_REPS") for r in ok_items if r.get("fecha_corte_REPS")})
    periodo_str = f"Diario | Corte REPS: {', '.join(cortes) if cortes else fecha_col[:10]}"

    obs_lines = []
    for r in resultados:
        if r.get("estado") == "error":
            obs_lines.append(f"- [ERROR] {r.get('modulo')}: {r.get('detalle')}")
        else:
            regs = r.get("registros")
            cols = r.get("columnas")
            extra = f"{regs:,} registros, {cols} columnas" if regs is not None else f"{r.get('bytes', 0):,} bytes"
            obs_lines.append(f"- {r.get('archivo')}: {extra}")

    leeme_txt = (
        f"Documento: - {docs_line}\n"
        f"URL: {reps_export.QUERY}\n"
        f"Periodo: {periodo_str}\n\n"
        f"Consultado por: {usuario} (DSA Automatizado)\n"
        f"Fecha: {fecha_col}\n\n"
        f"Observación:\n"
        f"- Actualización diaria automática de 6 módulos CSV REPS en {duracion}s\n"
        + "\n".join(obs_lines)
        + "\n"
    )
    leeme_path.write_text(leeme_txt, encoding="utf-8")
    return leeme_path


def _cargar_productos_previos(fuente_dir: Path) -> dict:
    estado_path = fuente_dir / "ETL" / "estado.json"
    if not estado_path.exists():
        return {}
    try:
        data = json.loads(estado_path.read_text(encoding="utf-8"))
        prods = data.get("productos")
        return prods if isinstance(prods, dict) else {}
    except Exception:
        return {}


def main() -> int:
    parser = argparse.ArgumentParser(description="Extractor REPS MinSalud (DSA CADIT)")
    parser.add_argument("--fuentes-base", type=str, default=None, help="Ruta base de FUENTES_T")
    parser.add_argument("--archivos-dir", type=str, default=None, help="Carpeta destino directa para los 7 archivos de datos")
    parser.add_argument("--meta-dir", type=str, default=None, help="Carpeta destino para trazabilidad (ETL/, Guia/)")
    parser.add_argument("--verificar", action="store_true", help="Verifica los 7 módulos sin descargar")
    parser.add_argument("--retries", type=int, default=3, help="Reintentos HTTP por petición")
    args = parser.parse_args()

    inicio_dt = datetime.now(timezone.utc)
    inicio = time.time()
    fuentes_base = resolver_fuentes_base(args.fuentes_base)
    fuente_dir = Path(args.meta_dir) if args.meta_dir else (fuentes_base / "REPS")
    archivos_dir = Path(args.archivos_dir) if args.archivos_dir else (fuentes_base / "REPS" / "Archivos")
    archivos_dir.mkdir(parents=True, exist_ok=True)

    ahora = datetime.now(timezone.utc)
    proxima = ahora + timedelta(days=1)
    manifest_etl = fuente_dir / "ETL" / "manifest_reps.json"

    # Si quedó un manifest_reps.json o Lista_Prestadores_sedes_Acreditados.xls previo en Archivos/, limpiarlo
    legacy_xls = archivos_dir / "Lista_Prestadores_sedes_Acreditados.xls"
    if legacy_xls.exists():
        legacy_xls.unlink()

    legacy_manifest = archivos_dir / "manifest_reps.json"
    if legacy_manifest.exists():
        manifest_etl.parent.mkdir(parents=True, exist_ok=True)
        if not manifest_etl.exists():
            legacy_manifest.replace(manifest_etl)
        else:
            legacy_manifest.unlink()

    if args.verificar:
        prev_prods = _cargar_productos_previos(fuente_dir)
        checks = reps_export.check_updates(
            str(archivos_dir), retries=args.retries, manifest_path=str(manifest_etl)
        )
        productos = {}
        errores = []

        map_estado = {
            "actualizado": "al_dia",
            "nueva_data": "datos_nuevos",
            "corte_anterior": "datos_nuevos",
            "sin_manifiesto": "datos_nuevos",
            "sin_archivo": "sin_descarga",
            "error": "fallida",
        }

        for item in checks:
            key = item["modulo"]
            _btn, _val, fname, titulo = reps_export.MODULES[key]
            est_raw = item.get("estado_actualizacion", "sin_archivo")
            est_cadit = map_estado.get(est_raw, "sin_descarga")
            corte_local = item.get("fecha_corte_local")
            corte_disp = None
            if item.get("contador_portal") is not None:
                corte_disp = f"{ahora.strftime('%Y-%m-%d')} ({item['contador_portal']:,} reg.)"
            elif est_raw == "actualizado":
                corte_disp = corte_local or ahora.strftime("%Y-%m-%d")
            else:
                corte_disp = ahora.strftime("%Y-%m-%d")

            nota = None
            if est_raw == "nueva_data":
                nota = f"Portal: {item.get('contador_portal'):,} reg. vs Local: {item.get('contador_local'):,} reg."
            elif est_raw == "corte_anterior":
                nota = f"Corte local ({corte_local}) anterior al corte diario de hoy."
            elif est_raw == "sin_archivo":
                nota = f"Falta {fname} en Archivos/."
            elif est_raw == "error":
                nota = item.get("detalle")
                errores.append(f"{key}: {nota}")

            productos[key] = {
                "clave": key,
                "nombre": f"{titulo} ({fname})",
                "corte_descargado": corte_local if item.get("existe_local") else None,
                "corte_disponible": corte_disp,
                "ultima_verificacion": ahora.isoformat(),
                "proxima_verificacion": proxima.isoformat(),
                "frecuencia_publicacion": "diaria",
                "estado": est_cadit,
                "nota": nota or prev_prods.get(key, {}).get("nota"),
            }

        err_msg = "; ".join(errores) if errores else None
        _escribir_estado_json(fuente_dir, productos, error_verificacion=err_msg)
        print(json.dumps({"ok": not errores, "checks": checks}, ensure_ascii=False, indent=2))
        return 1 if errores else 0

    # Descarga completa de los 6 módulos (sobrescribiendo archivos previos en Archivos/)
    prev_prods = _cargar_productos_previos(fuente_dir)
    productos_live: dict = {}
    errores_live: list[str] = []
    for key in reps_export.ORDER:
        _btn, _val, fname, titulo = reps_export.MODULES[key]
        if key in prev_prods:
            productos_live[key] = dict(prev_prods[key])
        else:
            productos_live[key] = {
                "clave": key,
                "nombre": f"{titulo} ({fname})",
                "corte_descargado": None,
                "corte_disponible": ahora.strftime("%Y-%m-%d"),
                "ultima_verificacion": ahora.isoformat(),
                "proxima_verificacion": proxima.isoformat(),
                "frecuencia_publicacion": "diaria",
                "estado": "sin_descarga" if not (archivos_dir / fname).is_file() else "datos_nuevos",
                "nota": f"Falta {fname} en Archivos/." if not (archivos_dir / fname).is_file() else None,
            }

    def _on_export_progress(ev: dict) -> None:
        evt = ev.get("event")
        if evt == "module_done":
            r = ev.get("info", {})
            key = r.get("modulo")
            if key in reps_export.MODULES:
                _btn, _val, fname, titulo = reps_export.MODULES[key]
                regs = r.get("registros") or 0
                corte = r.get("fecha_corte_REPS") or ahora.strftime("%Y-%m-%d")
                nota = (
                    f"{regs:,} registros | {r.get('columnas')} columnas"
                    if r.get("registros") is not None
                    else f"{r.get('bytes', 0):,} bytes"
                )
                productos_live[key] = {
                    "clave": key,
                    "nombre": f"{titulo} ({fname})",
                    "corte_descargado": corte,
                    "corte_disponible": corte,
                    "ultima_verificacion": ahora.isoformat(),
                    "proxima_verificacion": proxima.isoformat(),
                    "frecuencia_publicacion": "diaria",
                    "estado": "al_dia",
                    "nota": nota,
                }
                _escribir_estado_json(
                    fuente_dir,
                    productos_live,
                    error_verificacion="; ".join(errores_live) if errores_live else None,
                )
        elif evt == "module_error":
            key = ev.get("modulo")
            err_msg = ev.get("error") or "Error en descarga"
            if key in reps_export.MODULES:
                _btn, _val, fname, titulo = reps_export.MODULES[key]
                errores_live.append(f"{key}: {err_msg}")
                productos_live[key] = {
                    "clave": key,
                    "nombre": f"{titulo} ({fname})",
                    "corte_descargado": None,
                    "corte_disponible": ahora.strftime("%Y-%m-%d"),
                    "ultima_verificacion": ahora.isoformat(),
                    "proxima_verificacion": proxima.isoformat(),
                    "frecuencia_publicacion": "diaria",
                    "estado": "fallida",
                    "nota": err_msg,
                }
                _escribir_estado_json(
                    fuente_dir,
                    productos_live,
                    error_verificacion="; ".join(errores_live),
                )

    try:
        with tempfile.TemporaryDirectory(prefix="reps_stage_") as stage_dir:
            manifest = reps_export.run_export(
                outdir=str(archivos_dir),
                overwrite=True,
                retries=args.retries,
                staging_dir=stage_dir,
                on_progress=_on_export_progress,
                manifest_path=str(manifest_etl),
            )

        resultados = manifest.get("resultados", [])
        duracion = round(time.time() - inicio, 1)
        productos = {}
        total_registros = 0
        errores = []

        for r in resultados:
            key = r["modulo"]
            _btn, _val, fname, titulo = reps_export.MODULES[key]
            if r.get("estado") == "error":
                errores.append(f"{key}: {r.get('detalle')}")
                productos[key] = {
                    "clave": key,
                    "nombre": f"{titulo} ({fname})",
                    "corte_descargado": None,
                    "corte_disponible": ahora.strftime("%Y-%m-%d"),
                    "ultima_verificacion": ahora.isoformat(),
                    "proxima_verificacion": proxima.isoformat(),
                    "frecuencia_publicacion": "diaria",
                    "estado": "fallida",
                    "nota": r.get("detalle"),
                }
            else:
                regs = r.get("registros") or 0
                total_registros += regs
                corte = r.get("fecha_corte_REPS") or ahora.strftime("%Y-%m-%d")
                nota = (
                    f"{regs:,} registros | {r.get('columnas')} columnas"
                    if r.get("registros") is not None
                    else f"{r.get('bytes', 0):,} bytes"
                )
                productos[key] = {
                    "clave": key,
                    "nombre": f"{titulo} ({fname})",
                    "corte_descargado": corte,
                    "corte_disponible": corte,
                    "ultima_verificacion": ahora.isoformat(),
                    "proxima_verificacion": proxima.isoformat(),
                    "frecuencia_publicacion": "diaria",
                    "estado": "al_dia",
                    "nota": nota,
                }

        _escribir_estado_json(
            fuente_dir,
            productos,
            error_verificacion="; ".join(errores) if errores else None,
        )
        _escribir_leeme(fuente_dir, resultados, duracion)
        res_estado = "fallido" if len(errores) == len(resultados) else "exitoso"
        _registrar_ejecucion(
            fuente_dir,
            inicio_dt,
            res_estado,
            f"REPS 7 módulos en {duracion}s ({len(errores)} errores)",
            total_registros,
        )
        print(f"REPS completado en {duracion}s -> {archivos_dir} ({total_registros:,} registros)")
        return 1 if errores else 0
    except Exception as exc:
        _registrar_ejecucion(fuente_dir, inicio_dt, "fallido", str(exc), 0)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
