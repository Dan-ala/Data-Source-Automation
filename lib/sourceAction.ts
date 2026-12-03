import { DataSource } from "@/types/source";

export interface SyncButtonMeta {
  label: string;
  icon: "download" | "retry" | "refresh";
  spinning: boolean;
}

/**
 * Devuelve la etiqueta e ícono del botón de acción según el estado real de la fuente.
 */
export function getSyncButtonMeta(
  source: Pick<DataSource, "status" | "filesCount" | "estadoDetalle" | "productos">,
  isUpdating: boolean
): SyncButtonMeta {
  if (isUpdating) {
    return { label: "Verificando...", icon: "refresh", spinning: true };
  }

  const detalle = source.estadoDetalle?.toLowerCase();

  if (detalle === "sin_descarga" || (source.filesCount ?? 0) === 0) {
    return { label: "Descargar data", icon: "download", spinning: false };
  }

  if (detalle === "fallida" || source.status === "Fallo") {
    return { label: "Reintentar", icon: "retry", spinning: false };
  }

  if (detalle === "vencida") {
    return { label: "Verificar cambios", icon: "refresh", spinning: false };
  }

  if (detalle === "datos_nuevos" || source.status === "Desactualizado") {
    return { label: "Actualizar data", icon: "refresh", spinning: false };
  }

  const isCatalogoLocal =
    detalle === "al_dia" &&
    Boolean(source.productos?.some((p) => p.clave === "catalogo_pendiente"));

  if (isCatalogoLocal) {
    return { label: "Gestión manual", icon: "refresh", spinning: false };
  }

  return { label: "Verificar fuente", icon: "refresh", spinning: false };
}
