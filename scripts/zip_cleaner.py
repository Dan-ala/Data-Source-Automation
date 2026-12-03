#!/usr/bin/env python3
"""
Utilidad compartida CADIT DSA para extracción en sitio y limpieza de archivos .zip:
- Descomprime cada .zip (incluidos .zip anidados) directamente dentro de su misma carpeta.
- Valida seguridad contra Path Traversal (Zip-Slip) y que la extracción sea exitosa.
- Elimina los .zip originales tras validar la extracción para no duplicar peso.
"""

from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path


def _extraer_un_zip(zip_path: Path) -> int:
    dest_dir = zip_path.parent.resolve()
    if not zipfile.is_zipfile(zip_path):
        raise RuntimeError(f"Archivo corrupto o no es un ZIP válido: {zip_path}")

    extraidos = 0
    with zipfile.ZipFile(zip_path, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise RuntimeError(f"ZIP dañado ({zip_path.name}), entrada corrupta: {bad}")

        for member in zf.infolist():
            if member.is_dir():
                continue
            target_path = (dest_dir / member.filename).resolve()
            if not target_path.is_relative_to(dest_dir):
                raise RuntimeError(f"Ruta insegura en ZIP ({zip_path.name}): {member.filename}")
            target_path.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(member, "r") as src, open(target_path, "wb") as dst:
                while True:
                    chunk = src.read(1024 * 512)
                    if not chunk:
                        break
                    dst.write(chunk)
            extraidos += 1

    return extraidos


def _aplanar_subcarpetas(base_dir: Path) -> None:
    """Mueve todos los archivos de subcarpetas directamente a base_dir sin sobrescribir colisiones."""
    for p in sorted(base_dir.rglob("*")):
        if not p.is_file() or p.parent == base_dir:
            continue
        dest = base_dir / p.name
        if dest.exists():
            dest = base_dir / f"{p.parent.name}_{p.name}"
        p.replace(dest)
    for d in sorted((x for x in base_dir.rglob("*") if x.is_dir()), reverse=True):
        try:
            if not any(d.iterdir()):
                d.rmdir()
        except OSError:
            pass


def extraer_y_limpiar_zips(
    target_dir: Path,
    max_depth: int = 5,
    allowed_extensions: set[str] | None = None,
    flatten_depth: int = 0,
) -> dict:
    """
    Extrae recursivamente todos los .zip dentro de target_dir en su misma carpeta
    y elimina cada .zip una vez validada su extracción.
    Si allowed_extensions está definido (ej. {'.csv'}), conserva únicamente esas
    extensiones tras extraer (siempre que exista al menos un archivo válido).
    """
    target_dir = Path(target_dir)
    if not target_dir.exists():
        return {"zips_procesados": 0, "archivos_extraidos": 0, "eliminados_por_filtro": 0, "errores": []}

    total_zips = 0
    total_files = 0
    eliminados_por_filtro = 0
    errores: list[str] = []
    fallidos: set[Path] = set()

    for _ in range(max_depth):
        zips = [p for p in sorted(target_dir.rglob("*.zip")) if p not in fallidos]
        if not zips:
            break
        for zp in zips:
            try:
                n = _extraer_un_zip(zp)
                zp.unlink()
                total_zips += 1
                total_files += n
            except Exception as exc:
                fallidos.add(zp)
                errores.append(f"{zp.name}: {exc}")

    if allowed_extensions and not errores:
        allowed_lower = {e.lower() if e.startswith(".") else f".{e.lower()}" for e in allowed_extensions}
        all_files = [p for p in target_dir.rglob("*") if p.is_file() and not p.name.startswith(".")]
        valid_files = [p for p in all_files if p.suffix.lower() in allowed_lower]
        if valid_files:
            for p in all_files:
                if p.suffix.lower() not in allowed_lower:
                    p.unlink()
                    eliminados_por_filtro += 1
            # Limpiar subcarpetas que hayan quedado vacías
            for d in sorted((p for p in target_dir.rglob("*") if p.is_dir()), reverse=True):
                try:
                    if not any(d.iterdir()):
                        d.rmdir()
                except OSError:
                    pass

    if flatten_depth > 0 and not errores:
        targets = [
            d for d in sorted(target_dir.rglob("*"))
            if d.is_dir() and len(d.relative_to(target_dir).parts) == flatten_depth
        ]
        for sub in targets:
            _aplanar_subcarpetas(sub)

    return {
        "zips_procesados": total_zips,
        "archivos_extraidos": total_files,
        "eliminados_por_filtro": eliminados_por_filtro,
        "errores": errores,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Extrae .zip en sitio y elimina comprimidos (CADIT DSA)")
    parser.add_argument("carpeta", help="Carpeta raíz a limpiar")
    parser.add_argument("--only-ext", nargs="*", default=None, help="Extensiones permitidas tras extraer (ej. .csv)")
    args = parser.parse_args()
    allowed = set(args.only_ext) if args.only_ext else None
    res = extraer_y_limpiar_zips(Path(args.carpeta), allowed_extensions=allowed)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 1 if res["errores"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
