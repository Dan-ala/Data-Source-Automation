import json
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.models.schemas import DownloadStatus
from app.services.cadit_sync import (
    BOGOTA_TZ,
    calcular_estado_global,
    evaluar_estado_dataset,
    load_catalog,
    sync_cadit_source,
    validate_downloaded_file,
)


def test_catalog_contains_all_9_sources():
    catalog = load_catalog()
    expected = {
        "SINEB",
        "PATENTES_SIC",
        "ICETEX",
        "LATAM",
        "SENA",
        "MINTIC",
        "TURISMO",
        "PLANESDESARROLLO",
        "RUES",
    }
    assert expected.issubset(set(catalog.keys()))
    assert len(catalog["SINEB"]["datasets"]) == 17
    assert catalog["MINTIC"]["datasets"][0]["id"] == "hwrp-3su3"


def test_evaluar_estado_dataset_rules():
    now = datetime(2026, 11, 26, 10, 0, tzinfo=BOGOTA_TZ)
    future = (now + timedelta(days=5)).isoformat()
    past = (now - timedelta(days=1)).isoformat()

    assert evaluar_estado_dataset(None, "2026-11-20T00:00:00-05:00", future, now=now) == "sin_descarga"
    assert evaluar_estado_dataset("2026-11-01T00:00:00-05:00", "2026-11-20T00:00:00-05:00", future, now=now) == "datos_nuevos"
    assert evaluar_estado_dataset("2026-11-20T00:00:00-05:00", "2026-11-20T00:00:00-05:00", past, now=now) == "vencida"
    assert evaluar_estado_dataset("2026-11-20T00:00:00-05:00", "2026-11-20T00:00:00-05:00", future, now=now) == "al_dia"
    assert evaluar_estado_dataset("2026-11-20T00:00:00-05:00", None, future, tuvo_error=True, now=now) == "fallida"


def test_calcular_estado_global_severity():
    assert calcular_estado_global({"a": {"estado": "al_dia"}, "b": {"estado": "datos_nuevos"}}) == "datos_nuevos"
    assert calcular_estado_global({"a": {"estado": "vencida"}, "b": {"estado": "fallida"}}) == "fallida"


@pytest.mark.asyncio
async def test_sync_cadit_source_updates_estado_leeme_and_ejecuciones(tmp_path: Path):
    source_dir = tmp_path / "MINTIC"
    guia_dir = source_dir / "Guia"
    guia_dir.mkdir(parents=True)
    (guia_dir / "LEEME.txt").write_text("Nota manual institucional.\n", encoding="utf-8")

    class FakeSocrataClient:
        async def get_metadata(self, domain: str, dataset_id: str, include_preview: bool = False):
            return SimpleNamespace(rows_updated_at=datetime(2026, 11, 25, 12, 0, tzinfo=BOGOTA_TZ))

    class FakeDownloadManager:
        def __init__(self):
            self._tasks = {}

        def enqueue_batch(self, items, fmt, default_domain=None, auto_parquet_mb=None, output_dir=None):
            out = Path(output_dir) / f"{items[0]}.csv"
            out.write_text("a,b\n1,2\n", encoding="utf-8")
            task = SimpleNamespace(
                task_id="t1",
                status=DownloadStatus.COMPLETED,
                file_path=str(out),
                row_count=1,
                error=None,
            )
            self._tasks["t1"] = task
            return [task]

        def get_task(self, tid):
            return self._tasks.get(tid)

    cfg = {
        "folder": "MINTIC",
        "display_name": "MINTIC",
        "domain": "www.datos.gov.co",
        "frecuencia_publicacion": "trimestral",
        "frecuencia_verificacion_dias": 7,
        "format": "csv",
        "auto_parquet_mb": 50,
        "datasets": [{"id": "hwrp-3su3", "nombre": "Accesos Fijos a Internet"}],
    }

    result = await sync_cadit_source(
        source_key="MINTIC",
        cfg=cfg,
        base_path=tmp_path,
        check_only=False,
        socrata_client=FakeSocrataClient(),
        download_manager=FakeDownloadManager(),
    )

    assert result["estado"] == "al_dia"
    assert result["downloaded"] == 1

    estado = json.loads((source_dir / "ETL" / "estado.json").read_text(encoding="utf-8"))
    assert estado["estado"] == "al_dia"
    assert estado["extractor"] == "datos_abiertos_downloader"
    assert estado["productos"]["hwrp-3su3"]["estado"] == "al_dia"

    ejecuciones = (source_dir / "ETL" / "ejecuciones.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(ejecuciones) == 1
    assert json.loads(ejecuciones[0])["resultado"] == "exitoso"

    leeme = (guia_dir / "LEEME.txt").read_text(encoding="utf-8")
    assert "Nota manual institucional." in leeme
    assert "hwrp-3su3" in leeme
    assert "Estado global: al_dia" in leeme


def test_validate_downloaded_file_quality_checks(tmp_path: Path):
    empty_file = tmp_path / "empty.csv"
    empty_file.write_text("", encoding="utf-8")
    ok, _, _, err = validate_downloaded_file(empty_file)
    assert not ok
    assert "vacío" in (err or "").lower()

    header_only = tmp_path / "no_rows.csv"
    header_only.write_text("col_a,col_b\n", encoding="utf-8")
    ok, _, _, err = validate_downloaded_file(header_only)
    assert not ok
    assert "filas" in (err or "").lower()

    valid_csv = tmp_path / "valid.csv"
    valid_csv.write_text("col_a,col_b\n1,2\n3,4\n", encoding="utf-8")
    ok, rows, cols, err = validate_downloaded_file(valid_csv, expected_columns=["col_a", "col_b"])
    assert ok
    assert rows == 2
    assert cols == ["col_a", "col_b"]
    assert err is None

    ok_diff, _, _, err_diff = validate_downloaded_file(valid_csv, expected_columns=["col_a", "col_c"])
    assert not ok_diff
    assert "estructura" in (err_diff or "").lower()
