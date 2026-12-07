"use client";

import React, { useState } from "react";
import { X, PlusCircle, Loader2, FolderPlus, Terminal, Database } from "lucide-react";

interface AddSourceModalProps {
  isOpen: boolean;
  onClose: () => void;
  onCreated: (message: string) => void;
}

const FRENTES = [
  "Frente Educación",
  "Frente Territorio",
  "Frente Innovación",
  "Frente Empleo",
  "Frente Servicios",
] as const;

type Strategy = "manual" | "python_cli" | "socrata";

export function AddSourceModal({ isOpen, onClose, onCreated }: AddSourceModalProps) {
  const [name, setName] = useState("");
  const [fullName, setFullName] = useState("");
  const [category, setCategory] = useState<(typeof FRENTES)[number]>("Frente Innovación");
  const [periodicity, setPeriodicity] = useState("Corte Mensual");
  const [description, setDescription] = useState("");
  const [strategy, setStrategy] = useState<Strategy>("manual");
  const [extractorFolder, setExtractorFolder] = useState("");
  const [pythonEnv, setPythonEnv] = useState<"system" | "conv_venv">("system");
  const [catalogKey, setCatalogKey] = useState("");
  const [datosPersonales, setDatosPersonales] = useState(false);
  const [csvOnlyZip, setCsvOnlyZip] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  if (!isOpen) return null;

  const slugPreview = name
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_|_$/g, "");

  const resetForm = () => {
    setName("");
    setFullName("");
    setCategory("Frente Innovación");
    setPeriodicity("Corte Mensual");
    setDescription("");
    setStrategy("manual");
    setExtractorFolder("");
    setPythonEnv("system");
    setCatalogKey("");
    setDatosPersonales(false);
    setCsvOnlyZip(false);
    setErrorMsg(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setSubmitting(true);

    try {
      const res = await fetch("/api/sources", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name,
          fullName: fullName || name,
          category,
          periodicity,
          description,
          strategy,
          extractorFolder: strategy === "python_cli" ? extractorFolder : undefined,
          pythonEnv: strategy === "python_cli" ? pythonEnv : undefined,
          catalogKey: strategy === "socrata" ? catalogKey : undefined,
          datosPersonales,
          csvOnlyZip,
        }),
      });

      const data = await res.json();
      if (!res.ok) {
        setErrorMsg(data.message || "Error al registrar la fuente.");
        return;
      }

      resetForm();
      onCreated(data.message || "Fuente registrada correctamente.");
      onClose();
    } catch (err: any) {
      setErrorMsg(err?.message || "Error de red al registrar la fuente.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-cadit-navy/60 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-xl max-h-[90vh] flex flex-col overflow-hidden">
        <div className="bg-cadit-blue text-white px-5 py-4 flex items-center justify-between border-b-2 border-cadit-yellow">
          <div className="flex items-center gap-2.5">
            <PlusCircle className="w-5 h-5 text-cadit-yellow" />
            <div>
              <h2 className="text-sm font-bold tracking-tight">Registrar Nueva Fuente de Datos</h2>
              <p className="text-[11px] text-white/75">
                Se agrega al registro dinámico y crea carpetas en Landing Zone y Trazabilidad
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-white/80 hover:text-white p-1 rounded-lg hover:bg-white/10 transition cursor-pointer"
            aria-label="Cerrar modal"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4 overflow-y-auto text-xs">
          {errorMsg && (
            <div className="bg-red-50 border border-red-200 text-red-700 px-3 py-2 rounded-lg font-medium">
              {errorMsg}
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block font-semibold text-cadit-navy mb-1">
                Nombre corto *
              </label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Ej. OPENALEX"
                className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-cadit-blue/30"
              />
              {slugPreview && (
                <p className="text-[10px] text-slate-500 mt-1 font-mono">
                  ID: {slugPreview}
                </p>
              )}
            </div>

            <div>
              <label className="block font-semibold text-cadit-navy mb-1">
                Frente institucional *
              </label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value as (typeof FRENTES)[number])}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-cadit-blue/30"
              >
                {FRENTES.map((f) => (
                  <option key={f} value={f}>
                    {f}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block font-semibold text-cadit-navy mb-1">
                Nombre completo
              </label>
              <input
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Ej. OpenAlex - Producción Científica y ODS"
                className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-cadit-blue/30"
              />
            </div>

            <div>
              <label className="block font-semibold text-cadit-navy mb-1">
                Periodicidad
              </label>
              <input
                type="text"
                value={periodicity}
                onChange={(e) => setPeriodicity(e.target.value)}
                placeholder="Ej. Corte Mensual"
                className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-cadit-blue/30"
              />
            </div>
          </div>

          <div>
            <label className="block font-semibold text-cadit-navy mb-1">
              Descripción y propósito analítico *
            </label>
            <textarea
              required
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Qué indicadores aporta y cómo apoya a Antena / UNIMINUTO..."
              className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-cadit-blue/30"
            />
          </div>

          <div>
            <label className="block font-semibold text-cadit-navy mb-1.5">
              Nivel de extracción / Estrategia
            </label>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
              <button
                type="button"
                onClick={() => setStrategy("manual")}
                className={`p-2.5 rounded-xl border text-left transition cursor-pointer ${
                  strategy === "manual"
                    ? "border-cadit-blue bg-blue-50/70 text-cadit-navy ring-1 ring-cadit-blue/30"
                    : "border-slate-200 hover:border-slate-300 text-slate-600"
                }`}
              >
                <FolderPlus className="w-4 h-4 mb-1 text-cadit-blue" />
                <div className="font-bold text-[11px]">Manual / Carpetas</div>
                <div className="text-[10px] opacity-80">Monitoreo y docs</div>
              </button>

              <button
                type="button"
                onClick={() => setStrategy("python_cli")}
                className={`p-2.5 rounded-xl border text-left transition cursor-pointer ${
                  strategy === "python_cli"
                    ? "border-cadit-blue bg-blue-50/70 text-cadit-navy ring-1 ring-cadit-blue/30"
                    : "border-slate-200 hover:border-slate-300 text-slate-600"
                }`}
              >
                <Terminal className="w-4 h-4 mb-1 text-cadit-blue" />
                <div className="font-bold text-[11px]">Extractor Python</div>
                <div className="text-[10px] opacity-80">extractores/&lt;dir&gt;/main.py</div>
              </button>

              <button
                type="button"
                onClick={() => setStrategy("socrata")}
                className={`p-2.5 rounded-xl border text-left transition cursor-pointer ${
                  strategy === "socrata"
                    ? "border-cadit-blue bg-blue-50/70 text-cadit-navy ring-1 ring-cadit-blue/30"
                    : "border-slate-200 hover:border-slate-300 text-slate-600"
                }`}
              >
                <Database className="w-4 h-4 mb-1 text-cadit-blue" />
                <div className="font-bold text-[11px]">Datos Abiertos</div>
                <div className="text-[10px] opacity-80">Socrata catalogKey</div>
              </button>
            </div>
          </div>

          {strategy === "python_cli" && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 bg-slate-50 p-3 rounded-xl border border-slate-200">
              <div>
                <label className="block font-semibold text-cadit-navy mb-1">
                  Carpeta en extractores/ *
                </label>
                <input
                  type="text"
                  required
                  value={extractorFolder}
                  onChange={(e) => setExtractorFolder(e.target.value)}
                  placeholder="Ej. openalex"
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white font-mono"
                />
              </div>
              <div>
                <label className="block font-semibold text-cadit-navy mb-1">
                  Entorno Python
                </label>
                <select
                  value={pythonEnv}
                  onChange={(e) => setPythonEnv(e.target.value as "system" | "conv_venv")}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white"
                >
                  <option value="system">Python del sistema</option>
                  <option value="conv_venv">venv scraping (convocatorias)</option>
                </select>
              </div>
            </div>
          )}

          {strategy === "socrata" && (
            <div className="bg-slate-50 p-3 rounded-xl border border-slate-200">
              <label className="block font-semibold text-cadit-navy mb-1">
                Clave en sources_catalog.json (catalogKey) *
              </label>
              <input
                type="text"
                required
                value={catalogKey}
                onChange={(e) => setCatalogKey(e.target.value)}
                placeholder="Ej. SISBEN"
                className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white font-mono uppercase"
              />
            </div>
          )}

          <div className="flex flex-wrap items-center gap-4 pt-1">
            <label className="inline-flex items-center gap-2 cursor-pointer text-slate-700">
              <input
                type="checkbox"
                checked={datosPersonales}
                onChange={(e) => setDatosPersonales(e.target.checked)}
                className="rounded border-slate-300"
              />
              <span>Contiene datos personales</span>
            </label>

            <label className="inline-flex items-center gap-2 cursor-pointer text-slate-700">
              <input
                type="checkbox"
                checked={csvOnlyZip}
                onChange={(e) => setCsvOnlyZip(e.target.checked)}
                className="rounded border-slate-300"
              />
              <span>Limpiar .zip conservando solo .csv</span>
            </label>
          </div>

          <div className="flex items-center justify-end gap-2 pt-3 border-t border-slate-200">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-lg border border-slate-300 text-slate-700 font-semibold hover:bg-slate-50 cursor-pointer"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-4 py-2 rounded-lg bg-cadit-blue hover:bg-cadit-navy text-white font-bold flex items-center gap-2 disabled:opacity-60 cursor-pointer"
            >
              {submitting && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              <span>{submitting ? "Registrando..." : "Guardar Fuente"}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
