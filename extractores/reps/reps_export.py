#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Descarga automatizada de los 7 conjuntos de datos del REPS (MinSalud)
desde el portal de consulta "Registro Actual".

Uso:
    python reps_export.py --out .                # los 7 archivos
    python reps_export.py --out . --modules prestadores,sedes
    python reps_export.py --out . --overwrite

Solo usa la librería estándar de Python (no requiere requests/bs4).
"""

import argparse
from datetime import datetime
import html as H
import http.cookiejar
import json
import os
import re
import shutil
import socket
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

QUERY = ("https://prestadores.minsalud.gov.co/habilitacion/consultas/"
         "habilitados_reps.aspx?pageTitle=Registro+Actual")
LOGIN = "https://prestadores.minsalud.gov.co/Habilitacion/work.aspx?tOut=true"

# clave -> (boton del modulo, valor, nombre de archivo final, titulo)
MODULES = {
    "prestadores": ("_ctl0:ContentPlaceHolder1:btn_prestadores_reps",
                    "PRESTADORES", "Prestadores.csv", "Prestadores"),
    "sedes": ("_ctl0:ContentPlaceHolder1:btn_sedes_reps",
              "SEDES", "Sedes.csv", "Sedes"),
    "servicios": ("_ctl0:ContentPlaceHolder1:btn_servicios_reps",
                  "SERVICIOS", "Servicios.csv", "Servicios"),
    "capacidad": ("_ctl0:ContentPlaceHolder1:btn_capacidad_reps",
                  "CAPACIDAD", "CapacidadInstalada.csv", "Capacidad instalada"),
    "medidas": ("_ctl0:ContentPlaceHolder1:btn_medidas_reps",
                "MEDIDAS DE SEGURIDAD", "MedidasSeguridad.csv", "Medidas de seguridad"),
    "sanciones": ("_ctl0:ContentPlaceHolder1:btn_sanciones_reps",
                  "SANCIONES", "Sanciones.csv", "Sanciones"),
}
ORDER = ["prestadores", "sedes", "servicios", "capacidad",
         "medidas", "sanciones"]

# Columnas minimas de referencia por modulo CSV (corte 01/12/2026)
EXPECTED_COLS = {
    "prestadores": 36,
    "sedes": 47,
    "servicios": 101,
    "capacidad": 31,
    "medidas": 40,
    "sanciones": 41,
}


def decode(b):
    return b.decode("iso-8859-15", "replace")


def parse_fields(html):
    """Extrae inputs y selects enviables de un formulario ASP.NET."""
    out = []
    for m in re.finditer(r"<input\b[^>]*>", html, re.I):
        tag = m.group(0)
        n = re.search(r'\bname="([^"]*)"', tag, re.I)
        if not n or re.search(r'\bdisabled\b', tag, re.I):
            continue
        ty_m = re.search(r'\btype="([^"]*)"', tag, re.I)
        ty = ty_m.group(1).lower() if ty_m else "text"
        if ty in ("checkbox", "radio") and not re.search(r'\bchecked\b', tag, re.I):
            continue
        v = re.search(r'\bvalue="([^"]*)"', tag, re.I)
        out.append([n.group(1), ty, H.unescape(v.group(1)) if v else ""])

    for m in re.finditer(r"<select\b([^>]*)>(.*?)</select>", html, re.I | re.S):
        attrs = m.group(1)
        n = re.search(r'\bname="([^"]*)"', attrs, re.I)
        if not n or re.search(r'\bdisabled\b', attrs, re.I):
            continue
        options = list(re.finditer(r"<option\b([^>]*)>(.*?)</option>", m.group(2), re.I | re.S))
        if not options:          # select sin opciones: no se envia
            continue
        chosen = None
        for om in options:
            if re.search(r'\bselected\b', om.group(1), re.I):
                vm = re.search(r'\bvalue="([^"]*)"', om.group(1), re.I)
                chosen = vm.group(1) if vm else om.group(2).strip()
                break
        if chosen is None:
            vm = re.search(r'\bvalue="([^"]*)"', options[0].group(1), re.I)
            chosen = vm.group(1) if vm else options[0].group(2).strip()
        out.append([n.group(1), "select", H.unescape(chosen)])
    return out


def build_form(html):
    """Devuelve los pares (name, value) unicos que el navegador enviaria."""
    skip = ("submit", "image", "button", "reset")
    seen = set()
    fields = []
    for n, ty, v in parse_fields(html):
        if ty in skip or n in seen:
            continue
        seen.add(n)
        fields.append((n, v))
    return fields


class SessionExpiredError(RuntimeError):
    """Error lanzado cuando la sesion del portal REPS expira."""


_ORIG_GETADDRINFO = socket.getaddrinfo


def _prefer_ipv4_getaddrinfo(*args, **kwargs):
    res = _ORIG_GETADDRINFO(*args, **kwargs)
    return sorted(res, key=lambda item: 0 if item[0] == socket.AF_INET else 1)


def _enable_ipv4_preference():
    """Prioriza IPv4 sobre IPv6 para evitar timeouts de 20s por cada request en redes residenciales."""
    if socket.getaddrinfo is not _prefer_ipv4_getaddrinfo:
        socket.getaddrinfo = _prefer_ipv4_getaddrinfo


class ValidationError(RuntimeError):
    """Error lanzado cuando un archivo descargado no pasa validaciones."""


class RepsSession:
    def __init__(self, retries=3, timeout=900):
        _enable_ipv4_preference()
        self.retries = retries
        self.timeout = timeout
        self.cj = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cj))
        self.opener.addheaders = [
            ("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"),
            ("Accept-Language", "es-CO,es;q=0.9"),
        ]
        self.logged = False

    def _open(self, url, data=None, referer=None, stream_to=None):
        body = (urllib.parse.urlencode(data).encode("iso-8859-15", "replace")
                if data is not None else None)
        req = urllib.request.Request(url, data=body)
        if body is not None:
            req.add_header("Content-Type", "application/x-www-form-urlencoded")
        req.add_header("Referer", referer or url)
        resp = self.opener.open(req, timeout=self.timeout)
        headers = resp.headers
        final = resp.geturl()
        if stream_to:
            n = 0
            with open(stream_to, "wb") as f:
                while True:
                    chunk = resp.read(1024 * 1024)
                    if not chunk:
                        break
                    f.write(chunk)
                    n += len(chunk)
            resp.close()
            return n, headers, final
        try:
            out = resp.read()
        finally:
            resp.close()
        return out, headers, final

    def request(self, url, data=None, referer=None, stream_to=None):
        last = None
        for attempt in range(1, self.retries + 1):
            try:
                return self._open(url, data, referer, stream_to)
            except (urllib.error.URLError, urllib.error.HTTPError,
                    TimeoutError, ConnectionError) as exc:
                last = exc
                if attempt < self.retries:
                    time.sleep(3 * attempt)
        raise last

    def login(self):
        html, _, _ = self.request(LOGIN)
        data = [(k, v) for k, v in build_form(decode(html))
                if k not in ("tbid_usuario", "tbcontrasena")]
        data += [("tbid_usuario", "invitado"),
                 ("tbcontrasena", "invitado"),
                 ("Button1", "Ingresar")]
        html, _, _ = self.request(LOGIN, data, referer=LOGIN)
        if "Usuario: invitado" not in decode(html):
            raise RuntimeError("No se pudo iniciar sesion como invitado")
        self.logged = True

    def open_module(self, key):
        """Abre la pagina del modulo (o descarga directa si es Excel)."""
        btn, val, _fname, _title = MODULES[key]
        html, _, _ = self.request(QUERY)
        out, headers, url = self.request(
            QUERY, build_form(decode(html)) + [(btn, val)], referer=QUERY)
        return out, headers, url


def _iter_cr_rows(path, chunk_size=1024 * 1024):
    """Itera filas separadas por CR (\\r) en streaming sin cargar todo el archivo."""
    buf = b""
    with open(path, "rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            buf += chunk
            parts = buf.split(b"\r")
            buf = parts.pop()
            for part in parts:
                row = part.strip(b"\n")
                if row:
                    yield row
    tail = buf.strip(b"\n")
    if tail:
        yield tail


def _parse_corte_date(text):
    """Extrae fecha desde 'Fecha corte REPS: Dec  1 2026  4:50PM' si es posible."""
    m = re.search(r"([A-Za-z]{3}\s+\d{1,2}\s+\d{4})", text or "")
    if not m:
        return None
    normalized = " ".join(m.group(1).split())
    try:
        return datetime.strptime(normalized, "%b %d %Y").date()
    except ValueError:
        return None


def summarize_and_validate(key, path, headers):
    """Resume metricas y ejecuta validaciones obligatorias (§7) en streaming."""
    size = os.path.getsize(path)
    if size <= 0:
        raise ValidationError(f"{os.path.basename(path)} esta vacio (0 bytes)")

    info = {
        "modulo": key,
        "titulo": MODULES[key][3],
        "archivo": os.path.basename(path),
        "bytes": size,
        "content_type": headers.get("Content-Type"),
        "content_disposition": headers.get("Content-Disposition"),
        "validaciones": [],
    }

    if path.lower().endswith(".csv"):
        header_bytes = None
        first_data = None
        last_row = None
        total_rows = 0

        for row in _iter_cr_rows(path):
            if total_rows == 0:
                header_bytes = row
            elif total_rows == 1:
                first_data = row
            last_row = row
            total_rows += 1

        registros = max(total_rows - 1, 0)
        if registros <= 0 or header_bytes is None:
            raise ValidationError(f"{info['archivo']} no contiene registros")

        header = header_bytes.decode("cp1252", "replace")
        columnas = header.count(";") + 1
        info["registros"] = registros
        info["columnas"] = columnas

        expected = EXPECTED_COLS.get(key)
        if expected is not None:
            if columnas < expected:
                raise ValidationError(
                    f"{info['archivo']}: {columnas} columnas (esperadas >= {expected})")
            if columnas > expected:
                info["validaciones"].append(
                    f"esquema_evolucionado: {columnas} columnas (referencia {expected})")

        last_cols = last_row.decode("cp1252", "replace").count(";") + 1
        if last_cols < columnas:
            raise ValidationError(
                f"{info['archivo']}: posible truncamiento en ultima fila "
                f"({last_cols} vs {columnas} columnas)")

        parts = header.split(";")
        if "fecha_corte_REPS" not in parts:
            raise ValidationError(f"{info['archivo']}: falta columna fecha_corte_REPS")
        idx = parts.index("fecha_corte_REPS")
        cells = first_data.decode("cp1252", "replace").split(";") if first_data else []
        corte_val = cells[idx].strip() if idx < len(cells) else ""
        if not corte_val:
            raise ValidationError(f"{info['archivo']}: fecha_corte_REPS vacia")
        info["fecha_corte_REPS"] = corte_val

        corte_date = _parse_corte_date(corte_val)
        if corte_date and corte_date != datetime.now().date():
            info["validaciones"].append(
                f"corte_fecha_distinta: {corte_date.isoformat()}")
    else:
        with open(path, "rb") as f:
            head = f.read(4096).lower()
        if b"<table" not in head and b"<html" not in head:
            raise ValidationError(f"{info['archivo']}: no parece tabla HTML-Excel valida")

    return info


def _download_once(session, key, staging_dir, final_dest):
    """Ejecuta descarga de un modulo hacia staging_dir y valida antes de publicar."""
    btn, val, fname, _title = MODULES[key]
    out, headers, url = session.open_module(key)
    ctype = (headers.get("Content-Type") or "").lower()

    if "work.aspx" in url:
        raise SessionExpiredError("La sesion expiro y redirigio al login")

    stage_part = os.path.join(staging_dir, fname + ".part")
    stage_ready = os.path.join(staging_dir, fname)

    if "text/html" not in ctype:
        with open(stage_part, "wb") as f:
            f.write(out)
        os.replace(stage_part, stage_ready)
        info = summarize_and_validate(key, stage_ready, headers)
        shutil.move(stage_ready, final_dest)
        return info

    page_url = url
    page_html = decode(out)
    res, headers, url = session.request(
        page_url,
        build_form(page_html) + [("_ctl0:ibBuscarFtr.x", "10"),
                                 ("_ctl0:ibBuscarFtr.y", "10")],
        referer=page_url)
    if "work.aspx" in url:
        raise SessionExpiredError("La sesion expiro durante la busqueda")
    page_html = decode(res)
    m = re.search(r"\((\d+)\)\s*registros encontrados", page_html)
    if m is None:
        raise SessionExpiredError(
            "La busqueda no devolvio resultados (posible sesion expirada)")
    counter = int(m.group(1))

    rec = [(k, v) for k, v in build_form(page_html)
           if k != "_ctl0:ContentPlaceHolder1:tbSeparator"]
    rec += [("_ctl0:ContentPlaceHolder1:tbSeparator", ";"),
            ("_ctl0:ContentPlaceHolder1:ibText.x", "10"),
            ("_ctl0:ContentPlaceHolder1:ibText.y", "10")]
    _n, headers, url = session.request(
        page_url, rec, referer=page_url, stream_to=stage_part)
    if "work.aspx" in url:
        raise SessionExpiredError("La sesion expiro al exportar")

    os.replace(stage_part, stage_ready)
    info = summarize_and_validate(key, stage_ready, headers)
    info["contador_portal"] = counter
    shutil.move(stage_ready, final_dest)
    return info


def download(session, key, outdir, overwrite, staging_dir=None):
    """Descarga, valida y publica un modulo, re-logueando si expira la sesion."""
    _btn, _val, fname, _title = MODULES[key]
    dest = os.path.join(outdir, fname)
    if os.path.exists(dest) and not overwrite:
        return {"modulo": key, "archivo": fname, "estado": "omitido (existe)"}

    own_staging = staging_dir is None
    work_dir = tempfile.mkdtemp(prefix=f"reps_{key}_") if own_staging else staging_dir
    os.makedirs(work_dir, exist_ok=True)
    try:
        for attempt in range(2):
            try:
                return _download_once(session, key, work_dir, dest)
            except SessionExpiredError:
                if attempt == 0:
                    session.login()
                    continue
                raise
    finally:
        if own_staging:
            shutil.rmtree(work_dir, ignore_errors=True)


def _read_local_manifest(outdir, manifest_path=None):
    """Lee manifest_reps.json si existe y devuelve mapa por modulo."""
    mpath = manifest_path or os.path.join(outdir, "manifest_reps.json")
    if not os.path.isfile(mpath):
        return {}
    try:
        with open(mpath, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {
            r["modulo"]: r
            for r in data.get("resultados", [])
            if isinstance(r, dict) and "modulo" in r
        }
    except (OSError, ValueError):
        return {}


def check_updates(outdir, modules=None, retries=3, on_progress=None, manifest_path=None):
    """Consulta el portal (solo Busqueda, sin descargar CSV) y compara con local."""
    keys = list(ORDER) if not modules else list(modules)
    outdir = os.path.abspath(outdir)
    local_map = _read_local_manifest(outdir, manifest_path=manifest_path)
    today = datetime.now().date()

    def emit(event, **payload):
        if on_progress:
            on_progress({"event": event, **payload})

    session = RepsSession(retries=retries)
    session.timeout = 60
    emit("login_start")
    session.login()
    emit("login_ok")

    checks = []
    for idx, key in enumerate(keys, 1):
        emit("check_start", modulo=key, index=idx, total=len(keys))
        fname = MODULES[key][2]
        local_path = os.path.join(outdir, fname)
        exists = os.path.isfile(local_path)
        prev = local_map.get(key, {})
        local_counter = prev.get("contador_portal")
        local_corte = prev.get("fecha_corte_REPS")

        try:
            out, headers, url = session.open_module(key)
            if "work.aspx" in url:
                session.login()
                out, headers, url = session.open_module(key)
            ctype = (headers.get("Content-Type") or "").lower()

            portal_counter = None
            if "text/html" in ctype:
                res, _h, _u = session.request(
                    url,
                    build_form(decode(out)) + [("_ctl0:ibBuscarFtr.x", "10"),
                                               ("_ctl0:ibBuscarFtr.y", "10")],
                    referer=url,
                )
                m = re.search(r"\((\d+)\)\s*registros encontrados", decode(res))
                if m:
                    portal_counter = int(m.group(1))

            corte_date = _parse_corte_date(local_corte)
            if not exists:
                estado = "sin_archivo"
            elif portal_counter is not None and local_counter is not None and portal_counter != local_counter:
                estado = "nueva_data"
            elif corte_date is not None and corte_date < today:
                estado = "corte_anterior"
            elif portal_counter is not None and local_counter is None:
                estado = "sin_manifiesto"
            else:
                estado = "actualizado"

            item = {
                "modulo": key,
                "titulo": MODULES[key][3],
                "archivo": fname,
                "estado_actualizacion": estado,
                "existe_local": exists,
                "contador_local": local_counter,
                "contador_portal": portal_counter,
                "fecha_corte_local": local_corte,
            }
            checks.append(item)
            emit("check_done", modulo=key, info=item)
        except Exception as exc:  # noqa: BLE001
            err = {"modulo": key, "archivo": fname,
                   "estado_actualizacion": "error", "detalle": str(exc)}
            checks.append(err)
            emit("check_error", modulo=key, error=str(exc), info=err)

    emit("check_finished", checks=checks)
    return checks


def run_export(outdir, modules=None, overwrite=False, retries=3,
               staging_dir=None, on_progress=None, manifest_path=None):
    """Ejecuta la descarga completa y devuelve el diccionario de manifiesto."""
    keys = list(ORDER) if not modules else list(modules)
    outdir = os.path.abspath(outdir)
    os.makedirs(outdir, exist_ok=True)

    def emit(event, **payload):
        if on_progress:
            on_progress({"event": event, **payload})

    session = RepsSession(retries=retries)
    emit("login_start")
    session.login()
    emit("login_ok")

    results = []
    for idx, key in enumerate(keys, 1):
        emit("module_start", modulo=key, index=idx, total=len(keys))
        try:
            info = download(session, key, outdir, overwrite, staging_dir=staging_dir)
            results.append(info)
            emit("module_done", modulo=key, info=info)
        except Exception as exc:  # noqa: BLE001
            err_info = {"modulo": key, "estado": "error", "detalle": str(exc)}
            results.append(err_info)
            emit("module_error", modulo=key, error=str(exc), info=err_info)

    manifest_data = {
        "generado": time.strftime("%Y-%m-%d %H:%M:%S"),
        "fuente": QUERY,
        "destino": outdir,
        "resultados": results,
    }
    manifest = manifest_path or os.path.join(outdir, "manifest_reps.json")
    os.makedirs(os.path.dirname(os.path.abspath(manifest)), exist_ok=True)
    with open(manifest, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, ensure_ascii=False, indent=2)
    emit("finished", manifest=manifest, data=manifest_data)
    return manifest_data


def main():
    ap = argparse.ArgumentParser(description="Descarga los datos del portal REPS.")
    ap.add_argument("--out", default=".", help="carpeta de destino")
    ap.add_argument("--staging", default=None, help="carpeta temporal de staging")
    ap.add_argument("--modules", default="all",
                    help="lista separada por comas o 'all'")
    ap.add_argument("--overwrite", action="store_true",
                    help="sobrescribir archivos existentes")
    ap.add_argument("--retries", type=int, default=3)
    ap.add_argument("--check-updates", action="store_true",
                    help="verificar si hay nueva data en el portal sin descargar")
    ap.add_argument("--list", action="store_true", help="listar modulos y salir")
    args = ap.parse_args()

    if args.list:
        for k in ORDER:
            print(f"{k:12} -> {MODULES[k][2]}")
        return 0

    keys = ORDER if args.modules.strip().lower() == "all" else [
        k.strip() for k in args.modules.split(",") if k.strip()]
    unknown = [k for k in keys if k not in MODULES]
    if unknown:
        print("Modulos desconocidos:", ", ".join(unknown), file=sys.stderr)
        return 2

    if args.check_updates:
        def cli_check(ev):
            if ev["event"] == "login_ok":
                print("Login invitado OK (verificando portal...)")
            elif ev["event"] == "check_done":
                it = ev["info"]
                loc = it.get("contador_local")
                por = it.get("contador_portal")
                diff = f" | local={loc} portal={por}" if por is not None else ""
                print(f"   {it['modulo']:12} -> {it['estado_actualizacion']}{diff}")
            elif ev["event"] == "check_error":
                print(f"   {ev['modulo']:12} -> ERROR: {ev['error']}", file=sys.stderr)

        checks = check_updates(args.out, modules=keys, retries=args.retries, on_progress=cli_check)
        errs = [c for c in checks if c.get("estado_actualizacion") == "error"]
        return 1 if errs else 0

    def cli_progress(ev):
        kind = ev["event"]
        if kind == "login_ok":
            print("Login invitado OK")
        elif kind == "module_start":
            print(f"-> {ev['modulo']} ...", flush=True)
        elif kind == "module_done":
            info = ev["info"]
            if info.get("estado"):
                print("   omitido:", info["archivo"])
            else:
                extra = ""
                if info.get("registros") is not None:
                    extra = (f" | {info['registros']:,} registros"
                             f" | {info['columnas']} columnas")
                print(f"   ok: {info['archivo']} ({info['bytes']:,} bytes){extra}")
                if info.get("fecha_corte_REPS"):
                    print("   corte:", info["fecha_corte_REPS"])
        elif kind == "module_error":
            print(f"   ERROR: {ev['error']}", file=sys.stderr)

    data = run_export(
        outdir=args.out,
        modules=keys,
        overwrite=args.overwrite,
        retries=args.retries,
        staging_dir=args.staging,
        on_progress=cli_progress,
    )
    print("Manifiesto:", os.path.join(os.path.abspath(args.out), "manifest_reps.json"))

    results = data["resultados"]
    ok = [r for r in results if r.get("estado") != "error"]
    fail = [r for r in results if r.get("estado") == "error"]
    print(f"Resumen: {len(ok)} ok, {len(fail)} con error")
    return 1 if fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
