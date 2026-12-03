"use client";

import React, { useEffect } from "react";
import { DataSource, DocType, SubSourceItem } from "@/types/source";
import { getSyncButtonMeta } from "@/lib/sourceAction";
import {
  X,
  Layers,
  CheckCircle2,
  AlertTriangle,
  Calendar,
  Files,
  FolderOpen,
  FileText,
  BookOpen,
  Info,
  RefreshCw,
  Download,
  RotateCcw,
} from "lucide-react";

interface SubSourcesModalProps {
  source: DataSource | null;
  updatingSources: Record<string, boolean>;
  onClose: () => void;
  onUpdate: (source: DataSource) => void;
  onViewDoc: (type: DocType, source: DataSource) => void;
}

export const SubSourcesModal: React.FC<SubSourcesModalProps> = ({
  source,
  updatingSources,
  onClose,
  onUpdate,
  onViewDoc,
}) => {
  useEffect(() => {
    if (!source) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [source, onClose]);

  if (!source || !source.subSources || source.subSources.length === 0) {
    return null;
  }

  const toSubDataSource = (sub: SubSourceItem): DataSource => ({
    ...source,
    id: sub.id,
    name: `${source.name} · ${sub.name}`,
    subPath: sub.subPath,
    status: sub.status,
    filesCount: sub.filesCount,
    estadoDetalle: undefined,
    productos: undefined,
    subSources: undefined,
  });

  const openSubDoc = (type: DocType, sub: SubSourceItem) => {
    onViewDoc(type, toSubDataSource(sub));
  };

  return (
    <div
      className="fixed inset-0 z-40 flex items-center justify-center bg-cadit-navy/60 backdrop-blur-xs p-4"
      onClick={onClose}
    >
      <div
        className="bg-white rounded-2xl shadow-2xl border border-slate-200 border-t-4 border-t-cadit-yellow w-full max-w-4xl max-h-[85vh] flex flex-col overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Cabecera institucional CADIT */}
        <div className="bg-cadit-blue text-white px-6 py-4 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <div className="p-2 rounded-xl bg-white/10 border border-white/15 shrink-0">
              <Layers className="w-5 h-5 text-cadit-yellow" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-bold tracking-tight truncate">
                  {source.name} — Sub-fuentes ({source.subSources.length})
                </h2>
              </div>
              <p className="text-xs text-white/80 truncate">{source.fullName}</p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-lg text-white/80 hover:text-white hover:bg-white/10 transition-colors shrink-0"
            aria-label="Cerrar modal"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Lista de sub-fuentes */}
        <div className="p-6 overflow-y-auto bg-cadit-fog space-y-3">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {source.subSources.map((sub) => (
              <div
                key={sub.id}
                className="bg-white rounded-xl border border-slate-200/90 p-4 shadow-2xs flex flex-col justify-between gap-3"
              >
                <div>
                  <div className="flex items-start justify-between gap-2 mb-1.5">
                    <h3 className="text-base font-bold text-cadit-navy">
                      {sub.name}
                    </h3>
                    {sub.status === "Al día" ? (
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-300 shrink-0">
                        <CheckCircle2 className="w-3 h-3 text-emerald-600" />
                        Al día
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-900 border border-cadit-yellow shrink-0">
                        <AlertTriangle className="w-3 h-3 text-amber-600" />
                        Desactualizado
                      </span>
                    )}
                  </div>

                  {sub.description && (
                    <p className="text-xs text-slate-600 leading-relaxed mb-3">
                      {sub.description}
                    </p>
                  )}

                  <div className="space-y-1.5 pt-2.5 border-t border-slate-100 text-xs text-slate-600">
                    <div className="flex items-center gap-1.5">
                      <FolderOpen className="w-3.5 h-3.5 text-cadit-blue shrink-0" />
                      <span className="text-slate-500">Ruta:</span>
                      <code className="text-[11px] font-mono text-cadit-navy bg-slate-100 px-1.5 py-0.5 rounded">
                        {sub.subPath}
                      </code>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Calendar className="w-3.5 h-3.5 text-cadit-blue shrink-0" />
                      <span className="text-slate-500">Última modificación:</span>
                      <span className="font-semibold text-cadit-navy">{sub.lastUpdated}</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Files className="w-3.5 h-3.5 text-cadit-blue shrink-0" />
                      <span className="text-slate-500">Archivos:</span>
                      <span className="font-semibold text-cadit-blue">{sub.filesCount} elementos</span>
                    </div>
                  </div>
                </div>

                <div className="space-y-2 pt-2 border-t border-slate-100">
                  {(() => {
                    const isSubUpdating = !!updatingSources[sub.id];
                    const btnMeta = getSyncButtonMeta(sub, isSubUpdating);
                    const BtnIcon = btnMeta.icon === "download" ? Download : btnMeta.icon === "retry" ? RotateCcw : RefreshCw;
                    return (
                      <button
                        type="button"
                        onClick={() => onUpdate(toSubDataSource(sub))}
                        disabled={isSubUpdating}
                        className="w-full bg-cadit-yellow hover:bg-cadit-ochre active:scale-[0.99] text-cadit-navy font-bold py-2 px-3 rounded-lg transition-all text-xs flex items-center justify-center gap-1.5 shadow-2xs disabled:opacity-60 cursor-pointer"
                      >
                        <BtnIcon className={`w-3.5 h-3.5 ${btnMeta.spinning ? "animate-spin" : ""}`} />
                        <span>{btnMeta.label}</span>
                      </button>
                    );
                  })()}

                  <div className="grid grid-cols-2 gap-2">
                    <button
                      type="button"
                      onClick={() => openSubDoc("LEEME", sub)}
                      className="flex items-center justify-center gap-1.5 px-2.5 py-1.5 text-xs font-semibold text-cadit-navy bg-cadit-fog hover:bg-slate-200/80 border border-slate-200 rounded-md transition-colors"
                    >
                      <FileText className="w-3.5 h-3.5 text-cadit-blue" />
                      <span>Ver LEEME</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => openSubDoc("DICCIONARIO", sub)}
                      className="flex items-center justify-center gap-1.5 px-2.5 py-1.5 text-xs font-semibold text-cadit-navy bg-cadit-fog hover:bg-slate-200/80 border border-slate-200 rounded-md transition-colors"
                    >
                      <BookOpen className="w-3.5 h-3.5 text-cadit-blue" />
                      <span>Ver Diccionario</span>
                    </button>
                  </div>
                  <button
                    type="button"
                    onClick={() => openSubDoc("DESCRIPCION", sub)}
                    className="w-full flex items-center justify-center gap-1.5 px-2.5 py-1.5 text-xs font-semibold text-cadit-navy bg-cadit-fog hover:bg-slate-200/80 border border-slate-200 rounded-md transition-colors"
                  >
                    <Info className="w-3.5 h-3.5 text-cadit-blue" />
                    <span>Ver Descripción General</span>
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
