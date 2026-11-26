"""
Genera docs/inventario_fuentes_cadit.csv con los campos del Anexo B
leyendo en modo solo lectura las carpetas reales de FUENTES_T.
"""

import csv
import json
import os
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
INVENTARIO_PATH = ROOT_DIR / "docs" / "inventario_fuentes_cadit.csv"

FUENTES_CANDIDATES = [
    Path(r"C:\Users\daniel.alarcon.f\uniminuto.edu\G- Storage OEDE - VAC - FUENTES_T"),
    Path(r"C:\Users\danie\uniminuto.edu\G- Storage OEDE - VAC - FUENTES_T"),
]


def resolve_fuentes_base() -> Path:
    env_val = os.environ.get("EXTERNAL_FUENTES_PATH")
    if env_val and env_val.strip():
        return Path(env_val.strip()).expanduser().resolve()
    for c in FUENTES_CANDIDATES:
        if c.exists():
            return c
    return FUENTES_CANDIDATES[-1]


def inspect_latest_file(folder: Path) -> tuple[str, str]:
    """Retorna (fecha_corte, ultimo_archivo) reales dentro de Archivos/ o Procesados/."""
    if not folder.exists():
        return ("Carpeta no encontrada", "N/A")

    estado_json = folder / "ETL" / "estado.json"
    corte_estado = None
    if estado_json.exists():
        try:
            data = json.loads(estado_json.read_text(encoding="utf-8"))
            prods = data.get("productos", {})
            cortes = [p.get("corte_descargado") for p in prods.values() if isinstance(p, dict) and p.get("corte_descargado")]
            if cortes:
                corte_estado = max(str(c) for c in cortes)
        except Exception:
            pass

    latest_file = None
    latest_mtime = 0.0
    for sub_name in ("Archivos", "Procesados"):
        sub = folder / sub_name
        if not sub.exists():
            continue
        for f in sub.rglob("*"):
            if f.is_file():
                mt = f.stat().st_mtime
                if mt > latest_mtime:
                    latest_mtime = mt
                    latest_file = f

    fecha_real = corte_estado or (
        datetime.fromtimestamp(latest_mtime).strftime("%Y-%m-%d %H:%M") if latest_mtime > 0 else "Sin archivos"
    )
    nombre_real = latest_file.name if latest_file else "Sin archivos"
    return (fecha_real, nombre_real)


def main() -> None:
    base = resolve_fuentes_base()
    if not INVENTARIO_PATH.exists():
        raise FileNotFoundError(f"No existe {INVENTARIO_PATH}")

    with INVENTARIO_PATH.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
        fieldnames = list(rows[0].keys()) if rows else []

    for row in rows:
        rel = row.get("fuente_carpeta", "").strip()
        if not rel:
            continue
        folder = base / Path(rel)
        fecha_real, archivo_real = inspect_latest_file(folder)
        row["fecha_corte"] = fecha_real
        row["ultimo_archivo"] = archivo_real

    with INVENTARIO_PATH.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"[OK] Inventario actualizado con datos reales desde {base}: {len(rows)} fuentes -> {INVENTARIO_PATH}")


if __name__ == "__main__":
    main()
