import argparse
import asyncio
from pathlib import Path

from app.models.schemas import DownloadFormat, DownloadStatus
from app.services.cadit_sync import LANDING_REL_MAP, load_catalog, resolve_fuentes_base_path, sync_cadit_source
from app.services.downloader import DownloadManager


def _collect_items(items: list[str], file_path: str | None) -> list[str]:
    collected = list(items)
    if file_path:
        text = Path(file_path).read_text(encoding="utf-8")
        for line in text.splitlines():
            clean = line.strip()
            if clean and not clean.startswith("#"):
                collected.append(clean)
    return collected


async def run_cadit_sync(args: argparse.Namespace) -> int:
    catalog = load_catalog()
    base_path = resolve_fuentes_base_path(args.fuentes_base)
    landing_base = Path(args.landing_base) if getattr(args, "landing_base", None) else None
    traz_base = Path(args.trazabilidad_base) if getattr(args, "trazabilidad_base", None) else None

    if args.all:
        targets = list(catalog.keys())
    elif args.source:
        key = args.source.strip().upper()
        if key not in catalog:
            print(f"Error: fuente '{args.source}' no existe en el catálogo. Disponibles: {', '.join(catalog.keys())}")
            return 1
        targets = [key]
    else:
        print("Error: con --cadit-sync debes indicar --source <NOMBRE> o --all.")
        return 1

    print(f"[CADIT] Ruta base FUENTES_T: {base_path}")
    has_failure = False
    for key in targets:
        archivos_override = Path(args.archivos_dir) if getattr(args, "archivos_dir", None) else None
        meta_override = Path(args.meta_dir) if getattr(args, "meta_dir", None) else None
        if not archivos_override and landing_base and key in LANDING_REL_MAP:
            archivos_override = landing_base / LANDING_REL_MAP[key]
        if not meta_override and traz_base and key in LANDING_REL_MAP:
            meta_override = traz_base / LANDING_REL_MAP[key]

        res = await sync_cadit_source(
            source_key=key,
            cfg=catalog[key],
            base_path=base_path,
            check_only=args.check_only,
            force=args.force,
            archivos_dir_override=archivos_override,
            meta_dir_override=meta_override,
        )
        print(
            f"[{res['estado'].upper()}] {res['source']} | "
            f"datasets={res['datasets_total']} | descargados={res['downloaded']} | "
            f"estado={res['estado_path']}"
        )
        if res["estado"] == "fallida":
            has_failure = True
    return 1 if has_failure else 0


async def run_cli(args: argparse.Namespace) -> int:
    if args.cadit_sync:
        return await run_cadit_sync(args)

    items = _collect_items(args.items, args.file)
    if not items:
        print("Error: proporciona al menos una URL/ID con --items o --file.")
        return 1

    manager = DownloadManager()
    tasks = manager.enqueue_batch(
        items=items,
        fmt=DownloadFormat(args.format),
        auto_parquet_mb=args.auto_parquet_mb,
        output_dir=args.out,
    )

    pending_ids = {t.task_id for t in tasks}
    while pending_ids:
        await asyncio.sleep(0.5)
        for tid in list(pending_ids):
            t = manager.get_task(tid)
            if t and t.status in (
                DownloadStatus.COMPLETED,
                DownloadStatus.FAILED,
                DownloadStatus.CANCELLED,
            ):
                pending_ids.discard(tid)
                rows = f" | {t.row_count:,} filas" if t.row_count is not None else ""
                if t.status == DownloadStatus.COMPLETED:
                    print(f"[OK] {t.dataset_id} -> {t.file_path} ({t.bytes_downloaded:,} bytes{rows})")
                else:
                    print(f"[{t.status.value.upper()}] {t.dataset_id}: {t.error}")

    failed = sum(1 for t in tasks if t.status != DownloadStatus.COMPLETED)
    return 1 if failed else 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="CLI para descargar en lote datasets de Datos Abiertos (datos.gov.co)."
    )
    parser.add_argument("--items", nargs="*", default=[], help="URLs o IDs 4x4 (ej. hwrp-3su3)")
    parser.add_argument("--file", help="Archivo .txt con una URL o ID por línea")
    parser.add_argument("--format", choices=["csv", "parquet"], default="csv")
    parser.add_argument(
        "--auto-parquet-mb",
        type=int,
        default=50,
        help="Si --format csv supera este tamaño en MB, convertir a .parquet (default: 50, 0 para desactivar)",
    )
    parser.add_argument("--out", help="Carpeta de destino")
    parser.add_argument("--cadit-sync", action="store_true", help="Sincroniza fuentes institucionales CADIT en FUENTES_T")
    parser.add_argument("--source", help="Clave de fuente CADIT (ej. SINEB, MINTIC, RUES)")
    parser.add_argument("--all", action="store_true", help="Procesar las 9 fuentes CADIT de Datos Abiertos")
    parser.add_argument("--check-only", action="store_true", help="Solo verificar si hay datos nuevos sin descargar")
    parser.add_argument("--force", action="store_true", help="Forzar descarga aunque el corte esté al día")
    parser.add_argument("--fuentes-base", help="Ruta raíz alternativa a FUENTES_T")
    parser.add_argument("--archivos-dir", help="Carpeta destino directa para datos (Landing Zone)")
    parser.add_argument("--meta-dir", help="Carpeta destino para trazabilidad (ETL/, Guia/)")
    parser.add_argument("--landing-base", help="Ruta raíz de LANDING_BASE_EXTERNA (para --all)")
    parser.add_argument("--trazabilidad-base", help="Ruta raíz de TRAZABILIDAD_DSA (para --all)")
    args = parser.parse_args()
    if args.auto_parquet_mb <= 0:
        args.auto_parquet_mb = None

    raise SystemExit(asyncio.run(run_cli(args)))


if __name__ == "__main__":
    main()
