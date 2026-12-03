"use client";

import React, { useState } from "react";
import { DataSource, DocType } from "@/types/source";
import { getSyncButtonMeta } from "@/lib/sourceAction";
import {
  ChevronDown,
  RefreshCw,
  Download,
  RotateCcw,
  FileText,
  BookOpen,
  Info,
  Calendar,
  FolderOpen,
  Files,
  Layers,
  CheckCircle2,
  AlertTriangle,
  XCircle,
} from "lucide-react";

interface MobileSourceAccordionProps {
  sources: DataSource[];
  updatingSources: Record<string, boolean>;
  onUpdate: (source: DataSource) => void;
  onViewDoc: (type: DocType, source: DataSource) => void;
  onViewSubSources: (source: DataSource) => void;
}

export const MobileSourceAccordion: React.FC<MobileSourceAccordionProps> = ({
  sources,
  updatingSources,
  onUpdate,
  onViewDoc,
  onViewSubSources,
}) => {
  const [openId, setOpenId] = useState<string | null>(null);

  const renderStatusDotAndLabel = (source: DataSource) => {
    if (source.status === "Al día") {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200 shrink-0">
          <CheckCircle2 className="w-3 h-3 text-emerald-600" />
          Al día
        </span>
      );
    }
    if (source.status === "Fallo") {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-red-50 text-red-700 border border-red-200 shrink-0">
          <XCircle className="w-3 h-3 text-red-600" />
          Fallo
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-amber-50 text-amber-900 border border-cadit-yellow shrink-0">
        <AlertTriangle className="w-3 h-3 text-amber-600" />
        Desact.
      </span>
    );
  };

  return (
    <div className="bg-white rounded-2xl border border-slate-200/90 shadow-xs divide-y divide-slate-100 overflow-hidden">
      {sources.map((source) => {
        const isOpen = openId === source.id;
        const isUpdating = !!updatingSources[source.id];
        const hasSubs = Boolean(source.subSources && source.subSources.length > 0);

        return (
          <div
            key={source.id}
            className={`border-l-4 ${source.categoryColor || "border-cadit-blue"} transition-colors ${
              isOpen ? "bg-cadit-fog/40" : "bg-white"
            }`}
          >
            {/* Fila compacta táctil (~56px) */}
            <button
              type="button"
              onClick={() => setOpenId(isOpen ? null : source.id)}
              className="w-full min-h-[56px] px-3.5 py-2.5 flex items-center justify-between gap-2 text-left active:bg-slate-50 cursor-pointer"
              aria-expanded={isOpen}
            >
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-bold text-cadit-navy truncate">
                    {source.name}
                  </span>
                  {hasSubs && (
                    <span className="text-[10px] font-semibold text-cadit-blue bg-cadit-blue/10 px-1.5 py-0.2 rounded shrink-0">
                      {source.subSources!.length} sub
                    </span>
                  )}
                </div>
                <p className="text-[11px] text-slate-500 truncate mt-0.5">
                  {source.lastUpdated}
                  {source.filesCount ? ` • ${source.filesCount} archivos` : ""}
                </p>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                {renderStatusDotAndLabel(source)}
                <ChevronDown
                  className={`w-4 h-4 text-slate-400 transition-transform duration-200 ${
                    isOpen ? "rotate-180 text-cadit-blue" : ""
                  }`}
                />
              </div>
            </button>

            {/* Contenido desplegable */}
            {isOpen && (
              <div className="px-3.5 pb-4 pt-1 space-y-3 border-t border-slate-100 bg-white">
                <div>
                  <p className="text-xs font-medium text-slate-700">{source.fullName}</p>
                  {source.description && (
                    <p className="text-[11px] text-slate-500 mt-1 leading-relaxed">
                      {source.description}
                    </p>
                  )}
                </div>

                <div className="flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-slate-600 bg-cadit-fog/70 px-3 py-2 rounded-lg">
                  <span className="inline-flex items-center gap-1">
                    <Calendar className="w-3 h-3 text-cadit-blue" />
                    {source.lastUpdated}
                  </span>
                  {source.periodicity && (
                    <span className="inline-flex items-center gap-1">
                      <FolderOpen className="w-3 h-3 text-cadit-blue" />
                      {source.periodicity}
                    </span>
                  )}
                  {source.filesCount !== undefined && source.filesCount > 0 && (
                    <span className="inline-flex items-center gap-1 font-semibold text-cadit-blue">
                      <Files className="w-3 h-3" />
                      {source.filesCount} elem.
                    </span>
                  )}
                </div>

                {source.ultimoErrorVerificacion && (
                  <div className="p-2.5 bg-red-50 border border-red-200 rounded-lg text-[11px] text-red-800 flex items-start gap-2">
                    <AlertTriangle className="w-3.5 h-3.5 text-red-600 shrink-0 mt-0.5" />
                    <span>{source.ultimoErrorVerificacion.error}</span>
                  </div>
                )}

                {hasSubs && (
                  <button
                    type="button"
                    onClick={() => onViewSubSources(source)}
                    className="w-full min-h-[42px] bg-cadit-blue/5 hover:bg-cadit-blue/10 text-cadit-blue border border-cadit-blue/25 font-semibold py-2 px-3 rounded-lg text-xs flex items-center justify-center gap-2 cursor-pointer"
                  >
                    <Layers className="w-3.5 h-3.5" />
                    <span>Ver {source.subSources!.length} sub-fuentes de {source.name}</span>
                  </button>
                )}

                {!hasSubs && (() => {
                  const btnMeta = getSyncButtonMeta(source, isUpdating);
                  const BtnIcon = btnMeta.icon === "download" ? Download : btnMeta.icon === "retry" ? RotateCcw : RefreshCw;
                  return (
                    <button
                      type="button"
                      onClick={() => onUpdate(source)}
                      disabled={isUpdating}
                      className="w-full min-h-[44px] bg-cadit-yellow hover:bg-cadit-ochre text-cadit-navy font-bold py-2.5 px-4 rounded-lg text-xs flex items-center justify-center gap-2 shadow-2xs disabled:opacity-60 cursor-pointer"
                    >
                      <BtnIcon className={`w-3.5 h-3.5 ${btnMeta.spinning ? "animate-spin" : ""}`} />
                      <span>{btnMeta.label}</span>
                    </button>
                  );
                })()}

                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => onViewDoc("LEEME", source)}
                    className="min-h-[42px] flex items-center justify-center gap-1.5 px-3 py-2 text-xs font-semibold text-cadit-navy bg-cadit-fog hover:bg-slate-200/80 border border-slate-200 rounded-lg cursor-pointer"
                  >
                    <FileText className="w-3.5 h-3.5 text-cadit-blue" />
                    <span>Ver LEEME</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => onViewDoc("DICCIONARIO", source)}
                    className="min-h-[42px] flex items-center justify-center gap-1.5 px-3 py-2 text-xs font-semibold text-cadit-navy bg-cadit-fog hover:bg-slate-200/80 border border-slate-200 rounded-lg cursor-pointer"
                  >
                    <BookOpen className="w-3.5 h-3.5 text-cadit-blue" />
                    <span>Diccionario</span>
                  </button>
                </div>

                <button
                  type="button"
                  onClick={() => onViewDoc("DESCRIPCION", source)}
                  className="w-full min-h-[42px] flex items-center justify-center gap-1.5 px-3 py-2 text-xs font-semibold text-cadit-navy bg-cadit-fog hover:bg-slate-200/80 border border-slate-200 rounded-lg cursor-pointer"
                >
                  <Info className="w-3.5 h-3.5 text-cadit-blue" />
                  <span>Ver Descripción General</span>
                </button>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
};
