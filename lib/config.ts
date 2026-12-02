import os from "os";
import fs from "fs";
import path from "path";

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
 */
export const LANDING_DATA_MAP: Record<string, string> = {
  // Frente Educación
  sineb: path.join("educacion", "sineb", "sineb"),
  spadies: path.join("educacion", "snies", "spadies"),
  snies: path.join("educacion", "snies", "snies"),
  snies_acreditacion: path.join("educacion", "snies", "acreditacion"),
  icetex: path.join("educacion", "icetex", "icetex"),
  icfes: path.join("educacion", "icfes", "saber_pro"),
  saber_pro: path.join("educacion", "icfes", "saber_pro"),
  saber_11: path.join("educacion", "icfes", "saber_11"),
  saber_tyt: path.join("educacion", "icfes", "saber_tyt"),
  pre_saber: path.join("educacion", "icfes", "pre_saber"),
  saber_3_5_9: path.join("educacion", "icfes", "saber_3_5_y_9"),
  sena: path.join("educacion", "sena", "sena"),
  educacion_latam: path.join("educacion", "latam", "latam"),
  ole: path.join("educacion", "ole", "ole"),

  // Frente Territorio
  idic: path.join("territorio", "idic", "idic"),
  idc: path.join("territorio", "idc", "idc"),
  rues: path.join("territorio", "rues", "rues"),
  dane: path.join("territorio", "dane", "dane"),
  dane_aranceleria: path.join("territorio", "dane", "aranceleria"),
  dane_censo: path.join("territorio", "dane", "censo"),
  dane_geih: path.join("territorio", "dane", "geih"),
  dane_micronegocios: path.join("territorio", "dane", "micronegocios"),
  dane_pib: path.join("territorio", "dane", "pib"),
  dane_pobreza: path.join("territorio", "dane", "pobreza"),
  dian: path.join("territorio", "dian", "dian"),
  estadisticas_vitales: path.join("territorio", "estadisticas_vitales", "estadisticas_vitales"),
  geoportal_dane: path.join("territorio", "geoportal_dane", "geoportal_dane"),
  terridata: path.join("territorio", "terridata", "terridata"),
  planes_desarrollo: path.join("territorio", "planes_desarrollo", "planes_desarrollo"),

  // Frente Innovación
  secop: path.join("innovacion", "secop", "secop"),
  mintic: path.join("innovacion", "mintic", "mintic"),
  patentes_sic: path.join("innovacion", "patentes", "patentes"),
  sgr: path.join("innovacion", "sgr", "sgr"),
  minciencias: path.join("innovacion", "minciencias", "minciencias"),
  convocatorias: path.join("innovacion", "convocatorias", "convocatorias"),

  // Frente Empleo
  servicio_empleo: path.join("empleo", "servicio_empleo", "servicio_empleo"),
  simo: path.join("empleo", "simo", "simo"),

  // Frente Servicios
  reps: path.join("servicios", "reps", "reps"),
  rnt: path.join("servicios", "registro_nacional_turismo", "registro_nacional_turismo"),
};

export function getCustomArchivosDir(sourceId: string): string | undefined {
  const rel = LANDING_DATA_MAP[sourceId.toLowerCase()];
  if (!rel) return undefined;
  return path.join(getLandingBasePath(), rel);
}

export function getCustomMetaDir(sourceId: string): string | undefined {
  const rel = LANDING_DATA_MAP[sourceId.toLowerCase()];
  if (!rel) return undefined;
  return path.join(getTrazabilidadBasePath(), rel);
}
