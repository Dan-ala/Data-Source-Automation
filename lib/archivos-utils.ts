import fsSync from "fs";
import fs from "fs/promises";
import path from "path";

export interface ArchivosStats {
  hasFiles: boolean;
  latestMtime: Date | null;
  fileCount: number;
  fileNames: Set<string>;
}

const SOCRATA_ID_REGEX = /^[a-z0-9]{4}-[a-z0-9]{4}$/i;

/**
 * Determina si una entrada en Archivos/ debe ignorarse al evaluar datos descargados.
 */
export function isIgnoredArchivoEntry(entryName: string): boolean {
  const lower = entryName.toLowerCase();
  return (
    entryName.startsWith(".") ||
    lower === "desktop.ini" ||
    lower === "thumbs.db" ||
    lower.endsWith(".part")
  );
}

/**
 * Verifica si existe un archivo local correspondiente a un producto Socrata (xxxx-xxxx).
 * Para claves no-Socrata retorna true, delegando la validación específica a reglas por nombre.
 */
export function hasLocalFileForProduct(
  productId: string | undefined,
  fileNames: Set<string>
): boolean {
  if (!productId || !SOCRATA_ID_REGEX.test(productId)) return true;
  const token = productId.toLowerCase();
  for (const fname of Array.from(fileNames)) {
    if (fname.includes(token)) return true;
  }
  return false;
}

/**
 * Escanea de forma asíncrona el directorio Archivos/ (o customArchivosDir) de una fuente.
 */
export async function getArchivosStats(
  folderPath: string,
  customArchivosDir?: string
): Promise<ArchivosStats> {
  const archivosDir = customArchivosDir || path.join(folderPath, "Archivos");
  let hasFiles = false;
  let latestMs = 0;
  let fileCount = 0;
  const fileNames = new Set<string>();

  async function walkArchivos(dir: string) {
    const entries = await fs.readdir(dir, { withFileTypes: true });
    for (const entry of entries) {
      if (isIgnoredArchivoEntry(entry.name)) continue;
      const fullPath = path.join(dir, entry.name);
      if (entry.isFile()) {
        hasFiles = true;
        fileCount++;
        fileNames.add(entry.name.toLowerCase());
        const st = await fs.stat(fullPath);
        if (st.mtimeMs > latestMs) latestMs = st.mtimeMs;
      } else if (entry.isDirectory()) {
        await walkArchivos(fullPath);
      }
    }
  }

  try {
    await walkArchivos(archivosDir);
  } catch {
    return { hasFiles: false, latestMtime: null, fileCount: 0, fileNames };
  }

  return {
    hasFiles,
    latestMtime: latestMs > 0 ? new Date(latestMs) : null,
    fileCount,
    fileNames,
  };
}

/**
 * Versión síncrona de getArchivosStats para rutas que leen estado.json síncronamente.
 */
export function getArchivosStatsSync(
  folderDir: string,
  customArchivosDir?: string
): ArchivosStats {
  const archivosDir = customArchivosDir || path.join(folderDir, "Archivos");
  const fileNames = new Set<string>();
  if (!fsSync.existsSync(archivosDir)) {
    return { hasFiles: false, latestMtime: null, fileCount: 0, fileNames };
  }
  let hasFiles = false;
  let latestMs = 0;
  let fileCount = 0;

  function walk(dir: string) {
    const entries = fsSync.readdirSync(dir, { withFileTypes: true });
    for (const entry of entries) {
      if (isIgnoredArchivoEntry(entry.name)) continue;
      const fullPath = path.join(dir, entry.name);
      if (entry.isFile()) {
        hasFiles = true;
        fileCount++;
        fileNames.add(entry.name.toLowerCase());
        const st = fsSync.statSync(fullPath);
        if (st.mtimeMs > latestMs) latestMs = st.mtimeMs;
      } else if (entry.isDirectory()) {
        walk(fullPath);
      }
    }
  }

  try {
    walk(archivosDir);
  } catch {
    return { hasFiles: false, latestMtime: null, fileCount: 0, fileNames };
  }

  return {
    hasFiles,
    latestMtime: latestMs > 0 ? new Date(latestMs) : null,
    fileCount,
    fileNames,
  };
}
