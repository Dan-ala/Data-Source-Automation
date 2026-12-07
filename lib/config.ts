import os from "os";
import fs from "fs";
import path from "path";
import { getLandingDataMap } from "@/lib/sources-registry";

function resolveStoragePath(envVarName: string, storageFolderName: string): string {
  const envPath = process.env[envVarName];
  if (envPath && fs.existsSync(envPath)) {
    return envPath;
  }

  const userHomePath = path.join(os.homedir(), "uniminuto.edu", storageFolderName);
  if (fs.existsSync(userHomePath)) {
    return userHomePath;
  }

  const candidatePaths = [
    path.join("C:\\Users\\daniel.alarcon.f\\uniminuto.edu", storageFolderName),
    path.join("C:\\Users\\danie\\uniminuto.edu", storageFolderName),
  ];

  for (const candidate of candidatePaths) {
    if (fs.existsSync(candidate)) {
      return candidate;
    }
  }

  return envPath || userHomePath;
}

/**
 * Ruta del repositorio institucional heredado (FUENTES_T).
 */
export function getFuentesBasePath(): string {
  return resolveStoragePath("EXTERNAL_FUENTES_PATH", "G- Storage OEDE - VAC - FUENTES_T");
}

/**
 * Ruta del Landing Zone institucional (LANDING_BASE_EXTERNA) organizado por <frente>/<fuente>/<subfuente>.
 */
export function getLandingBasePath(): string {
  return resolveStoragePath("EXTERNAL_LANDING_PATH", "G- Storage OEDE - VAC - LANDING_BASE_EXTERNA");
}

/**
 * Ruta institucional de trazabilidad (TRAZABILIDAD_DSA) con estructura espejo <frente>/<fuente>/<subfuente>.
 */
export function getTrazabilidadBasePath(): string {
  return resolveStoragePath("EXTERNAL_TRAZABILIDAD_PATH", "G- Storage OEDE - VAC - TRAZABILIDAD_DSA");
}

/**
 * Mapeo completo de fuentes y sub-fuentes al modelo Landing Zone + Trazabilidad_DSA (<frente>/<fuente>/<subfuente>).
 * Derivado automáticamente desde lib/sources-registry.ts.
 */
export const LANDING_DATA_MAP: Record<string, string> = getLandingDataMap();

export function getCustomArchivosDir(sourceId: string): string | undefined {
  const rel = getLandingDataMap()[sourceId.toLowerCase()];
  if (!rel) return undefined;
  return path.join(getLandingBasePath(), rel);
}

export function getCustomMetaDir(sourceId: string): string | undefined {
  const rel = getLandingDataMap()[sourceId.toLowerCase()];
  if (!rel) return undefined;
  return path.join(getTrazabilidadBasePath(), rel);
}
