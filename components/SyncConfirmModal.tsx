"use client";

import React, { useEffect, useState } from "react";
import { DataSource } from "@/types/source";
import {
  X,
  Download,
  AlertCircle,
  ExternalLink,
  RefreshCw,
  FolderSync,
} from "lucide-react";

export interface PendingSyncItem {
  clave: string;
  nombre: string;
  estado: string;
  corte_descargado: string | null;
  corte_disponible: string | null;
  nota?: string | null;
}

export interface SyncConfirmData {
  source: DataSource;
  originLabel: string;
  pendingItems: PendingSyncItem[];
}

interface SyncConfirmModalProps {
  data: SyncConfirmData | null;
  isDownloading: boolean;
  isCompleted?: boolean;
  onCancel: () => void;
  onConfirm: (source: DataSource) => void;
}

const ESTADO_LABELS: Record<string, { label: string; badge: string }> = {
  datos_nuevos: {
    label: "Datos nuevos disponibles",
    badge: "bg-blue-50 text-blue-700 border-blue-200",
  },
  sin_descarga: {
    label: "Sin descarga previa",
    badge: "bg-slate-100 text-slate-700 border-slate-300",
  },
  vencida: {
    label: "Verificación vencida",
    badge: "bg-amber-50 text-amber-800 border-amber-300",
  },
};

export const SyncConfirmModal: React.FC<SyncConfirmModalProps> = ({
  data,
  isDownloading,
  isCompleted = false,
  onCancel,
  onConfirm,
}) => {
  const [elapsedSeconds, setElapsedSeconds] = useState(0);

  useEffect(() => {
    if (!isDownloading || isCompleted) {
      if (!isDownloading && !isCompleted) setElapsedSeconds(0);
      return;
    }
    const timer = setInterval(() => {
      setElapsedSeconds((prev) => prev + 1);
    }, 1000);
    return () => clearInterval(timer);
  }, [isDownloading, isCompleted]);

  useEffect(() => {
    if (!data) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !isDownloading) onCancel();
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [data, isDownloading, onCancel]);

  if (!data) return null;

  const { source, originLabel, pendingItems } = data;
  const isDatosGov = originLabel.includes("datos.gov.co");

  const progressPct = isCompleted
    ? 100
    : isDownloading
    ? Math.min(95, Math.round(10 + 85 * (1 - Math.exp(-elapsedSeconds / 22))))
    : 0;
  const stageText = isCompleted
    ? "¡Descarga y documentación completadas!"
    : elapsedSeconds < 4
    ? "Conectando con el origen oficial..."
    : elapsedSeconds < 18
    ? "Descargando y procesando registros..."
    : "Consolidando archivos, estado, LEEME y diccionarios...";
  const mins = String(Math.floor(elapsedSeconds / 60)).padStart(2, "0");
  const secs = String(elapsedSeconds % 60).padStart(2, "0");

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-cadit-navy/60 backdrop-blur-xs p-4"
      onClick={() => !isDownloading && onCancel()}
    >
      <div
        className="bg-white rounded-2xl shadow-2xl border border-slate-200 border-t-4 border-t-cadit-yellow w-full max-w-2xl max-h-[85vh] flex flex-col overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Cabecera */}
        <div className="bg-cadit-blue text-white px-6 py-4 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <div className="p-2 rounded-xl bg-white/10 border border-white/15 shrink-0">
              <AlertCircle className="w-5 h-5 text-cadit-yellow" />
            </div>
            <div className="min-w-0">
              <h2 className="text-base font-bold tracking-tight truncate">
                Confirmar descarga de nueva data — {source.name}
              </h2>
              <p className="text-xs text-white/80 truncate">
                Origen: {originLabel || "Repositorio institucional"} • Categoría: {source.category}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onCancel}
            disabled={isDownloading}
            className="p-2 rounded-lg text-white/80 hover:text-white hover:bg-white/10 transition-colors disabled:opacity-50"
            aria-label="Cerrar confirmación"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Cuerpo */}
        <div className="p-6 overflow-y-auto bg-cadit-fog space-y-4">
          {(isDownloading || isCompleted) && (
            <div
              className="bg-white rounded-xl border border-cadit-blue/30 p-4 shadow-xs space-y-2.5"
              role="status"
              aria-live="polite"
            >
              <div className="flex items-center justify-between gap-2 text-xs">
                <div className="flex items-center gap-2 font-bold text-cadit-blue">
                  <RefreshCw className={`w-4 h-4 shrink-0 ${isCompleted ? "" : "animate-spin"}`} />
                  <span>{stageText}</span>
                </div>
                <span className="font-mono text-[11px] font-semibold text-cadit-navy bg-cadit-fog px-2 py-0.5 rounded border border-slate-200">
                  {mins}:{secs} • {progressPct}%
                </span>
              </div>

              <div className="w-full h-3 bg-slate-200 rounded-full overflow-hidden">
                <div
                  className="h-full bg-gradient-to-r from-[#004A93] via-blue-600 to-sky-500 rounded-full transition-all duration-500 ease-out"
                  style={{ width: `${progressPct}%` }}
                />
              </div>

              <p className="text-[11px] text-slate-500">
                {isCompleted
                  ? "Actualización finalizada al 100%."
                  : "La extracción está corriendo en segundo plano. No cierres esta ventana hasta que finalice."}
              </p>
            </div>
          )}

          <div className="bg-white rounded-xl border border-slate-200 p-4 text-xs text-slate-700 space-y-1.5">
            <p className="font-semibold text-cadit-navy">
              Se detectaron actualizaciones o descargas pendientes para{" "}
              <span className="text-cadit-blue">{source.fullName}</span>.
            </p>
            <p className="text-slate-600">
              Al confirmar, se descargarán los archivos en{" "}
              <code className="bg-slate-100 px-1.5 py-0.5 rounded font-mono text-[11px]">
                LANDING_BASE_EXTERNA/{source.landingRelPath || source.subPath || source.name}
              </code>{" "}
              y se actualizarán{" "}
              <code className="bg-slate-100 px-1.5 py-0.5 rounded font-mono text-[11px]">
                ETL/estado.json
              </code>{" "}
              y{" "}
              <code className="bg-slate-100 px-1.5 py-0.5 rounded font-mono text-[11px]">
                Guia/LEEME.txt
              </code>
              .
            </p>
          </div>

          {pendingItems.length > 0 && (
            <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
              {pendingItems.map((item) => {
                const st = ESTADO_LABELS[item.estado] || ESTADO_LABELS.sin_descarga;
                const isSocrataId = /^[a-z0-9]{4}-[a-z0-9]{4}$/i.test(item.clave);
                return (
                  <div
                    key={item.clave}
                    className="bg-white rounded-xl border border-slate-200/90 p-3.5 text-xs space-y-1.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-cadit-navy">{item.nombre}</span>
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold border ${st.badge}`}>
                        {st.label}
                      </span>
                    </div>

                    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-slate-600">
                      <span>
                        <strong>Corte actual:</strong> {item.corte_descargado || "Ninguno"}
                      </span>
                      <span>→</span>
                      <span>
                        <strong>Nuevo corte:</strong>{" "}
                        <span className="font-semibold text-cadit-blue">
                          {item.corte_disponible || "Por descargar"}
                        </span>
                      </span>
                    </div>

                    {isDatosGov && isSocrataId && (
                      <div className="pt-0.5">
                        <a
                          href={`https://www.datos.gov.co/d/${item.clave}`}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 text-[11px] text-cadit-blue hover:underline font-medium"
                        >
                          <ExternalLink className="w-3 h-3" />
                          https://www.datos.gov.co/d/{item.clave}
                        </a>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="bg-white border-t border-slate-200 px-6 py-4 flex items-center justify-end gap-3">
          <button
            type="button"
            onClick={onCancel}
            disabled={isDownloading}
            className="px-4 py-2 rounded-lg text-xs font-semibold text-slate-700 bg-slate-100 hover:bg-slate-200 transition-colors disabled:opacity-50 cursor-pointer"
          >
            Cancelar
          </button>
          <button
            type="button"
            onClick={() => onConfirm(source)}
            disabled={isDownloading}
            className="px-4 py-2 rounded-lg text-xs font-bold bg-cadit-yellow hover:bg-cadit-ochre text-cadit-navy shadow-xs flex items-center gap-2 transition-all disabled:opacity-60 cursor-pointer"
          >
            {isDownloading ? (
              <>
                <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                <span>Descargando y actualizando...</span>
              </>
            ) : (
              <>
                <Download className="w-3.5 h-3.5" />
                <span>Sí, descargar nueva data</span>
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
};
