#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Programa de escritorio local (Tkinter nativo) para automatizacion REPS.
Usa solo libreria estandar de Python (sin navegador ni dependencias externas).

Uso:
    python reps_app.py
    python reps_app.py --out ./datos
"""

import argparse
import os
import queue
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import reps_export as R

PALETTE = {
    "bg": "#0f172a",
    "card": "#1e293b",
    "card_alt": "#172033",
    "input": "#0b1120",
    "border": "#334155",
    "text": "#f1f5f9",
    "muted": "#94a3b8",
    "accent": "#38bdf8",
    "accent_hover": "#0ea5e9",
    "ok": "#4ade80",
    "warn": "#fbbf24",
    "err": "#f87171",
}


def fmt_bytes(n):
    if n is None:
        return "-"
    if n < 1024:
        return f"{n} B"
    if n < 1048576:
        return f"{n / 1024:.1f} KB"
    return f"{n / 1048576:.2f} MB"


class DownloadController:
    """Orquestador en segundo plano que comunica eventos mediante Queue."""

    def __init__(self, event_queue):
        self.queue = event_queue
        self.running = False
        self._lock = threading.Lock()

    def start(self, out_dir, modules, overwrite):
        return self._launch(self._worker, out_dir, modules, overwrite)

    def start_check(self, out_dir, modules):
        return self._launch(self._check_worker, out_dir, modules)

    def _launch(self, target, out_dir, modules, *extra):
        with self._lock:
            if self.running:
                return False
            self.running = True
        t = threading.Thread(
            target=target,
            args=(os.path.abspath(out_dir), list(modules), *extra),
            daemon=True,
        )
        t.start()
        return True

    def _worker(self, out_dir, modules, overwrite):
        try:
            R.run_export(
                outdir=out_dir,
                modules=modules,
                overwrite=overwrite,
                on_progress=self.queue.put,
            )
        except Exception as exc:  # noqa: BLE001
            self.queue.put({"event": "fatal_error", "error": str(exc)})
        finally:
            with self._lock:
                self.running = False
            self.queue.put({"event": "worker_exit"})

    def _check_worker(self, out_dir, modules):
        try:
            R.check_updates(
                outdir=out_dir,
                modules=modules,
                on_progress=self.queue.put,
            )
        except Exception as exc:  # noqa: BLE001
            self.queue.put({"event": "fatal_error", "error": str(exc)})
        finally:
            with self._lock:
                self.running = False
            self.queue.put({"event": "worker_exit"})


class RepsDesktopApp(tk.Tk):
    """Ventana principal de la aplicacion local REPS."""

    def __init__(self, default_out="./datos"):
        super().__init__()
        self.title("REPS Automatizacion — Programa Local")
        self.geometry("1100x740")
        self.minsize(920, 600)
        self.configure(bg=PALETTE["bg"])

        self.events = queue.Queue()
        self.controller = DownloadController(self.events)

        self.out_var = tk.StringVar(value=os.path.abspath(default_out))
        self.overwrite_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="Listo")
        self.progress_var = tk.DoubleVar(value=0.0)
        self.mod_vars = {k: tk.BooleanVar(value=True) for k in R.ORDER}
        self._total_selected = len(R.ORDER)
        self._completed_count = 0

        self._setup_styles()
        self._build_ui()
        self.after(120, self._poll_events)

    def _setup_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure(".", background=PALETTE["bg"], foreground=PALETTE["text"],
                        font=("Segoe UI", 9))
        style.configure("Card.TFrame", background=PALETTE["card"],
                        relief="solid", borderwidth=1)
        style.configure("Inner.TFrame", background=PALETTE["card"])
        style.configure("Header.TFrame", background=PALETTE["bg"])

        style.configure("Title.TLabel", background=PALETTE["bg"],
                        foreground=PALETTE["text"], font=("Segoe UI", 15, "bold"))
        style.configure("Sub.TLabel", background=PALETTE["bg"],
                        foreground=PALETTE["muted"], font=("Segoe UI", 9))
        style.configure("CardTitle.TLabel", background=PALETTE["card"],
                        foreground=PALETTE["text"], font=("Segoe UI", 10, "bold"))
        style.configure("CardMuted.TLabel", background=PALETTE["card"],
                        foreground=PALETTE["muted"], font=("Segoe UI", 8))

        style.configure("TEntry", fieldbackground=PALETTE["input"],
                        foreground=PALETTE["text"], insertcolor=PALETTE["text"],
                        bordercolor=PALETTE["border"], lightcolor=PALETTE["border"],
                        darkcolor=PALETTE["border"], padding=6)

        style.configure("TCheckbutton", background=PALETTE["card"],
                        foreground=PALETTE["text"], font=("Segoe UI", 9))
        style.map("TCheckbutton",
                  background=[("active", PALETTE["card"])],
                  foreground=[("active", PALETTE["accent"])])

        style.configure("Sec.TButton", background=PALETTE["card_alt"],
                        foreground=PALETTE["text"], bordercolor=PALETTE["border"],
                        padding=(10, 6), font=("Segoe UI", 9))
        style.map("Sec.TButton",
                  background=[("active", PALETTE["border"])])

        style.configure("Primary.TButton", background=PALETTE["accent"],
                        foreground="#082f49", bordercolor=PALETTE["accent"],
                        padding=(16, 7), font=("Segoe UI", 9, "bold"))
        style.map("Primary.TButton",
                  background=[("active", PALETTE["accent_hover"]),
                              ("disabled", PALETTE["border"])],
                  foreground=[("disabled", PALETTE["muted"])])

        style.configure("Horizontal.TProgressbar",
                        troughcolor=PALETTE["input"],
                        background=PALETTE["accent"],
                        bordercolor=PALETTE["border"],
                        lightcolor=PALETTE["accent"],
                        darkcolor=PALETTE["accent"],
                        thickness=8)

        style.configure("Treeview",
                        background=PALETTE["card"],
                        fieldbackground=PALETTE["card"],
                        foreground=PALETTE["text"],
                        bordercolor=PALETTE["border"],
                        rowheight=28,
                        font=("Segoe UI", 9))
        style.configure("Treeview.Heading",
                        background=PALETTE["input"],
                        foreground=PALETTE["muted"],
                        bordercolor=PALETTE["border"],
                        font=("Segoe UI", 8, "bold"),
                        padding=(6, 6))
        style.map("Treeview",
                  background=[("selected", "#0369a1")],
                  foreground=[("selected", "#ffffff")])

    def _card(self, parent, title=None):
        outer = tk.Frame(parent, bg=PALETTE["card"], highlightbackground=PALETTE["border"],
                         highlightthickness=1, bd=0)
        if title:
            lbl = tk.Label(outer, text=title, bg=PALETTE["card"], fg=PALETTE["text"],
                           font=("Segoe UI", 10, "bold"), anchor="w")
            lbl.pack(fill="x", padx=14, pady=(10, 4))
        return outer

    def _build_ui(self):
        root = tk.Frame(self, bg=PALETTE["bg"])
        root.pack(fill="both", expand=True, padx=18, pady=14)

        # Header
        hdr = tk.Frame(root, bg=PALETTE["bg"])
        hdr.pack(fill="x", pady=(0, 12))
        left_h = tk.Frame(hdr, bg=PALETTE["bg"])
        left_h.pack(side="left")
        ttk.Label(left_h, text="REPS Automatizacion", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            left_h,
            text="Descarga y validacion HTTP estandar · Portal MinSalud (7 conjuntos)",
            style="Sub.TLabel",
        ).pack(anchor="w")

        self.badge = tk.Label(
            hdr, textvariable=self.status_var, bg=PALETTE["card"], fg=PALETTE["accent"],
            font=("Segoe UI", 9, "bold"), padx=12, pady=5,
            highlightbackground=PALETTE["border"], highlightthickness=1,
        )
        self.badge.pack(side="right", pady=4)

        # Card: Destino
        dest_card = self._card(root, "Carpeta de destino")
        dest_card.pack(fill="x", pady=(0, 10))
        dest_row = ttk.Frame(dest_card, style="Inner.TFrame")
        dest_row.pack(fill="x", padx=14, pady=(2, 12))
        dest_row.columnconfigure(0, weight=1)

        ttk.Entry(dest_row, textvariable=self.out_var).grid(
            row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(dest_row, text="Examinar...", style="Sec.TButton",
                   command=self._browse_dir).grid(row=0, column=1, padx=(0, 6))
        ttk.Button(dest_row, text="Abrir carpeta", style="Sec.TButton",
                   command=self._open_dir).grid(row=0, column=2)

        # Card: Modulos y ejecucion
        mod_card = self._card(root, "Modulos REPS y opciones")
        mod_card.pack(fill="x", pady=(0, 10))

        chk_grid = ttk.Frame(mod_card, style="Inner.TFrame")
        chk_grid.pack(fill="x", padx=14, pady=(2, 6))
        for idx, k in enumerate(R.ORDER):
            r, c = divmod(idx, 4)
            ttk.Checkbutton(
                chk_grid,
                text=f"{R.MODULES[k][3]}",
                variable=self.mod_vars[k],
            ).grid(row=r, column=c, sticky="w", padx=(0, 18), pady=3)

        actions = ttk.Frame(mod_card, style="Inner.TFrame")
        actions.pack(fill="x", padx=14, pady=(4, 10))
        ttk.Button(actions, text="Todos", style="Sec.TButton",
                   command=lambda: self._set_all(True)).pack(side="left", padx=(0, 6))
        ttk.Button(actions, text="Ninguno", style="Sec.TButton",
                   command=lambda: self._set_all(False)).pack(side="left", padx=(0, 14))
        ttk.Checkbutton(
            actions, text="Sobrescribir archivos existentes",
            variable=self.overwrite_var,
        ).pack(side="left")
        self.btn_run = ttk.Button(
            actions, text="Iniciar descarga", style="Primary.TButton", command=self._start
        )
        self.btn_run.pack(side="right")
        self.btn_check = ttk.Button(
            actions, text="Verificar actualizaciones", style="Sec.TButton", command=self._check
        )
        self.btn_check.pack(side="right", padx=(0, 8))

        self.pbar = ttk.Progressbar(
            mod_card, variable=self.progress_var, maximum=100,
            mode="determinate", style="Horizontal.TProgressbar",
        )
        self.pbar.pack(fill="x", padx=14, pady=(0, 12))

        # Card: Tabla
        tbl_card = self._card(root, "Estado por modulo")
        tbl_card.pack(fill="both", expand=True, pady=(0, 10))

        tbl_wrap = ttk.Frame(tbl_card, style="Inner.TFrame")
        tbl_wrap.pack(fill="both", expand=True, padx=14, pady=(2, 12))

        cols = ("modulo", "archivo", "estado", "registros", "columnas", "tamano", "corte", "detalle")
        self.tree = ttk.Treeview(tbl_wrap, columns=cols, show="headings", height=8)
        headers = {
            "modulo": ("Modulo", 135),
            "archivo": ("Archivo", 205),
            "estado": ("Estado", 95),
            "registros": ("Registros", 85),
            "columnas": ("Columnas", 75),
            "tamano": ("Tamano", 85),
            "corte": ("Corte REPS", 175),
            "detalle": ("Detalle", 185),
        }
        for c, (title, width) in headers.items():
            self.tree.heading(c, text=title)
            anchor = "e" if c in ("registros", "columnas", "tamano") else "w"
            self.tree.column(c, width=width, anchor=anchor)

        self.tree.tag_configure("pendiente", foreground=PALETTE["muted"])
        self.tree.tag_configure("descargando", foreground=PALETTE["accent"])
        self.tree.tag_configure("ok", foreground=PALETTE["ok"])
        self.tree.tag_configure("actualizado", foreground=PALETTE["ok"])
        self.tree.tag_configure("omitido", foreground=PALETTE["warn"])
        self.tree.tag_configure("nueva_data", foreground=PALETTE["warn"])
        self.tree.tag_configure("sin_archivo", foreground=PALETTE["warn"])
        self.tree.tag_configure("corte_anterior", foreground=PALETTE["warn"])
        self.tree.tag_configure("sin_manifiesto", foreground=PALETTE["warn"])
        self.tree.tag_configure("error", foreground=PALETTE["err"])

        ysb = ttk.Scrollbar(tbl_wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=ysb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        ysb.pack(side="right", fill="y")

        for k in R.ORDER:
            self.tree.insert(
                "", "end", iid=k, tags=("pendiente",),
                values=(R.MODULES[k][3], R.MODULES[k][2], "pendiente", "-", "-", "-", "-", "-"),
            )

        # Card: Registro
        log_card = self._card(root, "Registro de ejecucion")
        log_card.pack(fill="both", expand=True)

        log_wrap = ttk.Frame(log_card, style="Inner.TFrame")
        log_wrap.pack(fill="both", expand=True, padx=14, pady=(2, 12))

        self.log_box = tk.Text(
            log_wrap, height=7, state="disabled", wrap="word",
            bg=PALETTE["input"], fg=PALETTE["text"], relief="flat",
            font=("Consolas", 9), padx=8, pady=6, insertbackground=PALETTE["text"],
        )
        self.log_box.tag_configure("ok", foreground=PALETTE["ok"])
        self.log_box.tag_configure("err", foreground=PALETTE["err"])
        self.log_box.tag_configure("info", foreground=PALETTE["accent"])

        log_sb = ttk.Scrollbar(log_wrap, orient="vertical", command=self.log_box.yview)
        self.log_box.configure(yscrollcommand=log_sb.set)
        self.log_box.pack(side="left", fill="both", expand=True)
        log_sb.pack(side="right", fill="y")

    def _browse_dir(self):
        current = self.out_var.get().strip() or os.getcwd()
        chosen = filedialog.askdirectory(
            title="Seleccionar carpeta de destino",
            initialdir=current if os.path.isdir(current) else os.getcwd(),
        )
        if chosen:
            self.out_var.set(os.path.abspath(chosen))

    def _open_dir(self):
        path = os.path.abspath(self.out_var.get().strip() or ".")
        if not os.path.isdir(path):
            messagebox.showinfo("Carpeta no existe", f"La carpeta aun no existe:\n{path}")
            return
        if hasattr(os, "startfile"):
            os.startfile(path)

    def _set_all(self, value):
        for var in self.mod_vars.values():
            var.set(value)

    def _append_log(self, msg, tag=None):
        ts = time.strftime("%H:%M:%S")
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"[{ts}] {msg}\n", tag or ())
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _set_badge(self, text, color):
        self.status_var.set(text)
        self.badge.configure(fg=color)

    def _start(self):
        out_dir = self.out_var.get().strip()
        if not out_dir:
            messagebox.showwarning("Destino requerido", "Selecciona una carpeta de destino.")
            return
        selected = [k for k in R.ORDER if self.mod_vars[k].get()]
        if not selected:
            messagebox.showwarning("Sin modulos", "Selecciona al menos un modulo.")
            return

        self._total_selected = len(selected)
        self._completed_count = 0
        self.progress_var.set(0)

        for k in R.ORDER:
            st = "pendiente" if k in selected else "omitido"
            self.tree.item(k, tags=(st,), values=(
                R.MODULES[k][3], R.MODULES[k][2], st, "-", "-", "-", "-", "-"
            ))

        if self.controller.start(out_dir, selected, self.overwrite_var.get()):
            self.btn_run.configure(state="disabled")
            self.btn_check.configure(state="disabled")
            self._set_badge("Iniciando...", PALETTE["accent"])
            self._append_log(f"Iniciando descarga en {os.path.abspath(out_dir)}", "info")

    def _check(self):
        out_dir = self.out_var.get().strip()
        if not out_dir:
            messagebox.showwarning("Destino requerido", "Selecciona una carpeta de destino.")
            return
        selected = [k for k in R.ORDER if self.mod_vars[k].get()]
        if not selected:
            messagebox.showwarning("Sin modulos", "Selecciona al menos un modulo.")
            return

        self._total_selected = len(selected)
        self._completed_count = 0
        self.progress_var.set(0)

        for k in R.ORDER:
            st = "verificando" if k in selected else "omitido"
            self.tree.item(k, tags=("pendiente",), values=(
                R.MODULES[k][3], R.MODULES[k][2], st, "-", "-", "-", "-", "-"
            ))

        if self.controller.start_check(out_dir, selected):
            self.btn_run.configure(state="disabled")
            self.btn_check.configure(state="disabled")
            self._set_badge("Verificando...", PALETTE["accent"])
            self._append_log(f"Consultando portal para {os.path.abspath(out_dir)}...", "info")

    def _poll_events(self):
        while True:
            try:
                ev = self.events.get_nowait()
            except queue.Empty:
                break
            self._handle_event(ev)
        self.after(120, self._poll_events)

    def _handle_event(self, ev):
        kind = ev["event"]
        if kind == "login_start":
            self._set_badge("Autenticando...", PALETTE["accent"])
            self._append_log("Autenticando sesion invitado en MinSalud...", "info")
        elif kind == "login_ok":
            self._set_badge("Descargando...", PALETTE["accent"])
            self._append_log("Login invitado OK", "ok")
        elif kind == "module_start":
            k = ev["modulo"]
            self._set_badge(f"Modulo {ev['index']}/{ev['total']}: {k}", PALETTE["accent"])
            self.tree.item(k, tags=("descargando",))
            self.tree.set(k, "estado", "descargando")
            self._append_log(f"({ev['index']}/{ev['total']}) Procesando {k}...")
        elif kind == "module_done":
            k = ev["modulo"]
            info = ev["info"]
            st = "omitido" if info.get("estado") else "ok"
            warns = "; ".join(info.get("validaciones") or [])
            detail = warns or (
                f"Portal: {info['contador_portal']:,}" if info.get("contador_portal") is not None else "-"
            )
            self.tree.item(k, tags=(st,), values=(
                R.MODULES[k][3],
                info.get("archivo", R.MODULES[k][2]),
                st,
                f"{info['registros']:,}" if info.get("registros") is not None else "-",
                info.get("columnas", "-"),
                fmt_bytes(info.get("bytes")),
                info.get("fecha_corte_REPS", "-"),
                detail,
            ))
            self._completed_count += 1
            self.progress_var.set((self._completed_count / max(self._total_selected, 1)) * 100)
            self._append_log(f"{k}: {st.upper()} ({fmt_bytes(info.get('bytes'))})",
                             "ok" if st == "ok" else None)
        elif kind == "module_error":
            k = ev["modulo"]
            self.tree.item(k, tags=("error",))
            self.tree.set(k, "estado", "error")
            self.tree.set(k, "detalle", ev["error"])
            self._completed_count += 1
            self.progress_var.set((self._completed_count / max(self._total_selected, 1)) * 100)
            self._append_log(f"{k}: ERROR - {ev['error']}", "err")
        elif kind == "check_start":
            k = ev["modulo"]
            self._set_badge(f"Verificando {ev['index']}/{ev['total']}: {k}", PALETTE["accent"])
            self.tree.item(k, tags=("descargando",))
            self.tree.set(k, "estado", "verificando")
        elif kind == "check_done":
            k = ev["modulo"]
            info = ev["info"]
            st = info["estado_actualizacion"]
            loc = info.get("contador_local")
            por = info.get("contador_portal")
            detail = (f"Local: {loc:,} | Portal: {por:,}"
                      if loc is not None and por is not None
                      else (f"Portal: {por:,}" if por is not None else "Descarga directa (.xls)"))
            self.tree.item(k, tags=(st,), values=(
                R.MODULES[k][3],
                info.get("archivo", R.MODULES[k][2]),
                st,
                f"{por:,}" if por is not None else "-",
                "-",
                "-",
                info.get("fecha_corte_local") or "-",
                detail,
            ))
            self._completed_count += 1
            self.progress_var.set((self._completed_count / max(self._total_selected, 1)) * 100)
            tag = "ok" if st == "actualizado" else "info"
            self._append_log(f"{k}: {st} ({detail})", tag)
        elif kind == "check_error":
            k = ev["modulo"]
            self.tree.item(k, tags=("error",))
            self.tree.set(k, "estado", "error")
            self.tree.set(k, "detalle", ev["error"])
            self._completed_count += 1
            self.progress_var.set((self._completed_count / max(self._total_selected, 1)) * 100)
            self._append_log(f"{k}: ERROR - {ev['error']}", "err")
        elif kind == "check_finished":
            checks = ev["checks"]
            outdated = [c["modulo"] for c in checks
                        if c.get("estado_actualizacion") in ("nueva_data", "sin_archivo", "corte_anterior", "sin_manifiesto")]
            if outdated:
                self._set_badge(f"{len(outdated)} por actualizar", PALETTE["warn"])
                self._append_log(
                    f"Verificacion lista: {len(outdated)} modulo(s) requieren descarga/actualizacion.",
                    "info",
                )
            else:
                self._set_badge("Todo actualizado", PALETTE["ok"])
                self._append_log("Todos los modulos verificados estan actualizados.", "ok")
            self.progress_var.set(100)
        elif kind == "finished":
            self._set_badge("Completado", PALETTE["ok"])
            self.progress_var.set(100)
            self._append_log(f"Manifiesto guardado: {ev['manifest']}", "ok")
        elif kind == "fatal_error":
            self._set_badge("Error", PALETTE["err"])
            self._append_log(f"Error fatal: {ev['error']}", "err")
            messagebox.showerror("Error", ev["error"])
        elif kind == "worker_exit":
            self.btn_run.configure(state="normal")
            self.btn_check.configure(state="normal")


def main():
    ap = argparse.ArgumentParser(description="Programa local REPS (Tkinter)")
    ap.add_argument("--out", default="./datos", help="carpeta de destino por defecto")
    args = ap.parse_args()

    app = RepsDesktopApp(default_out=args.out)
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
