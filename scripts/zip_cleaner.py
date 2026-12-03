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


def extraer_y_limpiar_zips(target_dir: Path, max_depth: int = 5) -> dict:
    """
    Extrae recursivamente todos los .zip dentro de target_dir en su misma carpeta
    y elimina cada .zip una vez validada su extracción.
    """
    target_dir = Path(target_dir)
    if not target_dir.exists():
        return {"zips_procesados": 0, "archivos_extraidos": 0, "errores": []}

    total_zips = 0
    total_files = 0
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

    return {
        "zips_procesados": total_zips,
        "archivos_extraidos": total_files,
        "errores": errores,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Extrae .zip en sitio y elimina comprimidos (CADIT DSA)")
    parser.add_argument("carpeta", help="Carpeta raíz a limpiar")
    args = parser.parse_args()
    res = extraer_y_limpiar_zips(Path(args.carpeta))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 1 if res["errores"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
