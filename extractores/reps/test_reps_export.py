#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pruebas unitarias sin red para reps_export.py."""

import json
import os
import queue
import tempfile
import unittest
from unittest import mock

import reps_app as APP
import reps_export as R


class TestFormParsing(unittest.TestCase):
    def test_filters_disabled_buttons_and_empty_selects(self):
        html = """
        <form>
          <input type="hidden" name="__VIEWSTATE" value="abc&amp;123" />
          <input type="hidden" name="__VIEWSTATE" value="duplicado" />
          <input type="text" name="disabled_in" value="x" disabled />
          <input type="submit" name="btn" value="Enviar" />
          <input type="image" name="img" value="Go" />
          <input type="checkbox" name="chk_off" value="1" />
          <input type="checkbox" name="chk_on" value="1" checked />
          <select name="empty_sel"></select>
          <select name="dept">
            <option value="05">Antioquia</option>
            <option value="11" selected>Bogota</option>
          </select>
          <select name="first_default">
            <option value="A">Alfa</option>
            <option value="B">Beta</option>
          </select>
        </form>
        """
        pairs = R.build_form(html)
        as_dict = dict(pairs)
        self.assertEqual(len(pairs), len(as_dict))
        self.assertEqual(as_dict["__VIEWSTATE"], "abc&123")
        self.assertNotIn("disabled_in", as_dict)
        self.assertNotIn("btn", as_dict)
        self.assertNotIn("img", as_dict)
        self.assertNotIn("chk_off", as_dict)
        self.assertEqual(as_dict["chk_on"], "1")
        self.assertNotIn("empty_sel", as_dict)
        self.assertEqual(as_dict["dept"], "11")
        self.assertEqual(as_dict["first_default"], "A")


class TestValidation(unittest.TestCase):
    def _write_csv(self, path, rows):
        content = "\r".join(rows) + "\r"
        with open(path, "wb") as f:
            f.write(content.encode("cp1252"))

    def test_valid_csv_passes(self):
        cols = [f"c{i}" for i in range(35)] + ["fecha_corte_REPS"]
        row1 = [f"v{i}" for i in range(35)] + ["Fecha corte REPS: Dec  2 2026  4:50PM"]
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "Prestadores.csv")
            self._write_csv(p, [";".join(cols), ";".join(row1)])
            info = R.summarize_and_validate("prestadores", p, {"Content-Type": "text/plain"})
            self.assertEqual(info["registros"], 1)
            self.assertEqual(info["columnas"], 36)
            self.assertIn("Dec  2 2026", info["fecha_corte_REPS"])

    def test_truncated_last_row_fails(self):
        cols = [f"c{i}" for i in range(35)] + ["fecha_corte_REPS"]
        row1 = [f"v{i}" for i in range(35)] + ["Fecha corte REPS: Dec  2 2026"]
        row2 = ["v0", "v1"]  # truncada
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "Prestadores.csv")
            self._write_csv(p, [";".join(cols), ";".join(row1), ";".join(row2)])
            with self.assertRaises(R.ValidationError):
                R.summarize_and_validate("prestadores", p, {})

    def test_fewer_columns_fails(self):
        cols = ["c0", "fecha_corte_REPS"]
        row1 = ["v0", "Dec 2 2026"]
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "Prestadores.csv")
            self._write_csv(p, [";".join(cols), ";".join(row1)])
            with self.assertRaises(R.ValidationError):
                R.summarize_and_validate("prestadores", p, {})

    def test_xls_html_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "Lista_Prestadores_sedes_Acreditados.xls")
            with open(p, "wb") as f:
                f.write(b"<html><table><tr><td>OK</td></tr></table></html>")
            info = R.summarize_and_validate("acreditados", p, {})
            self.assertGreater(info["bytes"], 0)

            bad = os.path.join(tmp, "bad.xls")
            with open(bad, "wb") as f:
                f.write(b"not html")
            with self.assertRaises(R.ValidationError):
                R.summarize_and_validate("acreditados", bad, {})


class FakeSession:
    def __init__(self):
        self.logins = 0
        self.calls = 0

    def login(self):
        self.logins += 1

    def open_module(self, key):
        self.calls += 1
        if self.calls == 1:
            return b"", {"Content-Type": "text/html"}, "https://host/work.aspx"
        return (
            b"<html><table><tr><td>Acreditado</td></tr></table></html>",
            {"Content-Type": "application/vnd.ms-excel"},
            "https://host/acreditados.xls",
        )


class TestSessionRetryAndStaging(unittest.TestCase):
    def test_relogin_on_session_expired(self):
        sess = FakeSession()
        with tempfile.TemporaryDirectory() as tmp:
            info = R.download(sess, "acreditados", tmp, overwrite=True)
            self.assertEqual(sess.logins, 1)
            self.assertEqual(sess.calls, 2)
            self.assertTrue(os.path.exists(os.path.join(tmp, info["archivo"])))


class TestDesktopController(unittest.TestCase):
    def test_fmt_bytes_and_controller_init(self):
        self.assertEqual(APP.fmt_bytes(None), "-")
        self.assertEqual(APP.fmt_bytes(512), "512 B")
        self.assertEqual(APP.fmt_bytes(2048), "2.0 KB")
        self.assertEqual(APP.fmt_bytes(1048576), "1.00 MB")

        q = queue.Queue()
        ctrl = APP.DownloadController(q)
        self.assertFalse(ctrl.running)


class FakeCheckSession:
    def __init__(self, retries=3):
        pass

    def login(self):
        pass

    def open_module(self, key):
        return (
            b"<form><input type='hidden' name='__VIEWSTATE' value='1'/></form>",
            {"Content-Type": "text/html"},
            f"https://host/{key}.aspx",
        )

    def request(self, url, data=None, referer=None):
        return b"(150) registros encontrados", {"Content-Type": "text/html"}, url


class TestCheckUpdates(unittest.TestCase):
    def test_detects_missing_new_data_and_updated(self):
        with tempfile.TemporaryDirectory() as tmp:
            # prestadores: sin archivo
            # sedes: archivo + manifiesto con contador distinto (100 vs 150) -> nueva_data
            # servicios: archivo + manifiesto con contador igual (150) y corte de hoy -> actualizado
            with open(os.path.join(tmp, "Sedes.csv"), "wb") as f:
                f.write(b"x")
            with open(os.path.join(tmp, "Servicios.csv"), "wb") as f:
                f.write(b"x")
            today_str = R.datetime.now().strftime("Fecha corte REPS: %b %d %Y  4:50PM")
            manifest = {
                "resultados": [
                    {"modulo": "sedes", "contador_portal": 100, "fecha_corte_REPS": today_str},
                    {"modulo": "servicios", "contador_portal": 150, "fecha_corte_REPS": today_str},
                ]
            }
            with open(os.path.join(tmp, "manifest_reps.json"), "w", encoding="utf-8") as f:
                json.dump(manifest, f)

            with mock.patch.object(R, "RepsSession", FakeCheckSession):
                checks = R.check_updates(tmp, modules=["prestadores", "sedes", "servicios"])

            by_mod = {c["modulo"]: c["estado_actualizacion"] for c in checks}
            self.assertEqual(by_mod["prestadores"], "sin_archivo")
            self.assertEqual(by_mod["sedes"], "nueva_data")
            self.assertEqual(by_mod["servicios"], "actualizado")


if __name__ == "__main__":
    unittest.main()
