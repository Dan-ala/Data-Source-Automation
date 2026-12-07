export type SourceStatus = "Al día" | "Desactualizado" | "Fallo";

export type DocType = "LEEME" | "DESCRIPCION" | "DICCIONARIO";

export interface ProductoEstado {
  clave: string;
  nombre?: string | null;
  corte_descargado: string | null;
  corte_disponible: string | null;
  ultima_verificacion: string | null;
  proxima_verificacion: string | null;
  frecuencia_publicacion?: string | null;
  estado: string; // "al_dia" | "datos_nuevos" | "vencida" | "fallida" | "sin_descarga"
  nota?: string | null;
}

export interface UltimoErrorVerificacion {
  error: string;
  fecha: string;
}

export interface ExecutionSummary {
  total: number;
  exitosas: number;
  fallidas: number;
  ultimaEjecucion?: string | null;
  duracionSegundos?: number | null;
}

export interface ImpactMetrics {
  totalFuentes: number;
  fuentesAutomatizadas: number;
  fuentesConLeeme: number;
  coberturaDocumentalPct: number;
  oportunidadPct: number;
  totalEjecuciones: number;
  ejecucionesFallidas: number;
  tasaFallosPct: number;
}

export interface SubSourceItem {
  id: string;
  name: string;
  description?: string;
  subPath: string;
  status: SourceStatus;
  lastUpdated: string;
  filesCount: number;
  hasDiccionario?: boolean;
  hasLeeme?: boolean;
}

export interface DataSource {
  id: string;
  name: string;
  fullName: string;
  category: string;
  categoryColor: string; // Color Tailwind para el acento de tarjeta
  status: SourceStatus;
  lastUpdated: string;
  periodicity?: string;
  description?: string;
  recordsCount?: number;
  filesCount?: number;
  hasDiccionario?: boolean;
  hasLeeme?: boolean;
  subPath?: string;
  landingRelPath?: string;
  estadoDetalle?: string;
  productos?: ProductoEstado[];
  ultimoErrorVerificacion?: UltimoErrorVerificacion | null;
  esquemaVersion?: number | null;
  tieneEstadoJson?: boolean;
  extractor?: string | null;
  datosPersonales?: boolean;
  executionSummary?: ExecutionSummary;
  subSources?: SubSourceItem[];
}

