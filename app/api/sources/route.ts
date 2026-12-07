import { NextRequest, NextResponse } from "next/server";
import fs from "fs/promises";
import path from "path";
import { DataSource, SourceStatus, ProductoEstado, UltimoErrorVerificacion, SubSourceItem, ExecutionSummary, ImpactMetrics } from "@/types/source";
import { getCustomArchivosDir, getCustomMetaDir, getFuentesBasePath, getLandingBasePath, getTrazabilidadBasePath } from "@/lib/config";
import {
  CustomSourceDefinition,
  FRENTE_COLOR_MAP,
  FrenteCategory,
  getSourcesRegistry,
  saveCustomSource,
} from "@/lib/sources-registry";

async function getDirectoryStats(dirPath: string) {
  let fileCount = 0;
  let latestMtime = new Date(0);

  async function walk(currentPath: string, depth = 0) {
    if (depth > 4) return;
    try {
      const entries = await fs.readdir(currentPath, { withFileTypes: true });
      for (const entry of entries) {
        const full = path.join(currentPath, entry.name);
        if (entry.isDirectory()) {
          await walk(full, depth + 1);
        } else if (entry.isFile()) {
          fileCount++;
          const stat = await fs.stat(full);
          if (stat.mtime > latestMtime) {
            latestMtime = stat.mtime;
          }
        }
      }
    } catch {
      // Ignora accesos no permitidos o directorios vacíos
    }
  }

  await walk(dirPath);
  return { fileCount, latestMtime };
}

async function inspectFolderMetadata(folderPath: string): Promise<{
  hasDiccionario: boolean;
  hasLeeme: boolean;
  filesCount: number;
  lastUpdated: string;
  status: SourceStatus;
}> {
  let hasDiccionario = false;
  let hasLeeme = false;
  let filesCount = 0;
  let lastUpdated = "No disponible";
  let status: SourceStatus = "Al día";

  try {
    await fs.access(folderPath);

    const dictFolder = path.join(folderPath, "Diccionarios");
    const guiaFolder = path.join(folderPath, "Guia");

    try {
      const dictFiles = await fs.readdir(dictFolder);
      hasDiccionario = dictFiles.some(
        (f) => f.toLowerCase().endsWith(".md") || f.toLowerCase().endsWith(".txt") || f.toLowerCase().endsWith(".xlsx")
      );
    } catch {
      hasDiccionario = false;
    }

    try {
      const guiaFiles = await fs.readdir(guiaFolder);
      hasLeeme = guiaFiles.some(
        (f) =>
          f.toLowerCase().includes("leeme") ||
          f.toLowerCase().includes("descripcion") ||
          f.toLowerCase().endsWith(".md") ||
          f.toLowerCase().endsWith(".txt")
      );
    } catch {
      hasLeeme = false;
    }

    const stats = await getDirectoryStats(folderPath);
    filesCount = stats.fileCount;

    if (stats.latestMtime.getTime() > 0) {
      lastUpdated = stats.latestMtime.toLocaleString("es-CO", {
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
      });

      const daysDiff = (Date.now() - stats.latestMtime.getTime()) / (1000 * 60 * 60 * 24);
      status = daysDiff > 90 ? "Desactualizado" : "Al día";
    }
  } catch {
    status = "Desactualizado";
  }

  return { hasDiccionario, hasLeeme, filesCount, lastUpdated, status };
}

async function getArchivosStats(
  folderPath: string,
  customArchivosDir?: string
): Promise<{ hasFiles: boolean; latestMtime: Date | null; fileCount: number; fileNames: Set<string> }> {
  const archivosDir = customArchivosDir || path.join(folderPath, "Archivos");
  let hasFiles = false;
  let latestMs = 0;
  let fileCount = 0;
  const fileNames = new Set<string>();

  async function walkArchivos(dir: string) {
    const entries = await fs.readdir(dir, { withFileTypes: true });
    for (const entry of entries) {
      const lowerName = entry.name.toLowerCase();
      if (
        entry.name.startsWith(".") ||
        lowerName === "desktop.ini" ||
        lowerName === "thumbs.db" ||
        lowerName.endsWith(".part")
      ) {
        continue;
      }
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

  return { hasFiles, latestMtime: latestMs > 0 ? new Date(latestMs) : null, fileCount, fileNames };
}

async function readEjecucionesSummary(folderPath: string): Promise<ExecutionSummary | undefined> {
  const jsonlPath = path.join(folderPath, "ETL", "ejecuciones.jsonl");
  try {
    const raw = await fs.readFile(jsonlPath, "utf-8");
    const lines = raw.split(/\r?\n/).filter((l) => l.trim().length > 0);
    if (lines.length === 0) return undefined;

    let exitosas = 0;
    let fallidas = 0;
    let ultimaEjecucion: string | null = null;
    let duracionSegundos: number | null = null;

    for (const line of lines) {
      try {
        const entry = JSON.parse(line);
        const res = String(entry?.resultado || "").toLowerCase();
        if (res === "exitoso") exitosas++;
        else if (res === "fallido") fallidas++;

        if (entry?.fecha_fin || entry?.fecha_inicio) {
          ultimaEjecucion = entry.fecha_fin || entry.fecha_inicio;
        }
        if (entry?.fecha_inicio && entry?.fecha_fin) {
          const diff = (new Date(entry.fecha_fin).getTime() - new Date(entry.fecha_inicio).getTime()) / 1000;
          if (!isNaN(diff) && diff >= 0) {
            duracionSegundos = Math.round(diff * 10) / 10;
          }
        }
      } catch {
        // Ignora líneas malformadas
      }
    }

    return {
      total: lines.length,
      exitosas,
      fallidas,
      ultimaEjecucion,
      duracionSegundos,
    };
  } catch {
    return undefined;
  }
}

export async function GET() {
  const basePath = getFuentesBasePath();
  const registrySources = getSourcesRegistry();

  const resultSources: DataSource[] = [];

  for (const src of registrySources) {
    const customMetaDir = getCustomMetaDir(src.id);
    const targetFolder = customMetaDir
      ? customMetaDir
      : src.subFolder
      ? path.join(basePath, src.folder, src.subFolder)
      : path.join(basePath, src.folder);

    let estadoDetalle: string | undefined;
    let productos: ProductoEstado[] | undefined;
    let ultimoErrorVerificacion: UltimoErrorVerificacion | null | undefined;
    let esquemaVersion: number | null | undefined;
    let extractor: string | null | undefined;
    let tieneEstadoJson = false;

    // 1. Leer en modo solo lectura <targetFolder>/ETL/estado.json si existe
    const estadoJsonPath = path.join(targetFolder, "ETL", "estado.json");
    try {
      const estadoContent = await fs.readFile(estadoJsonPath, "utf-8");
      const estadoData = JSON.parse(estadoContent);

      if (estadoData && typeof estadoData === "object") {
        tieneEstadoJson = true;
        esquemaVersion = estadoData.esquema_version ?? 1;
        extractor = estadoData.extractor ?? null;
        ultimoErrorVerificacion = estadoData.ultimo_error_verificacion ?? null;

        const prodsObj = estadoData.productos;
        if (prodsObj && typeof prodsObj === "object") {
          const prodsList: ProductoEstado[] = [];
          const now = new Date();

          for (const [clave, p] of Object.entries(prodsObj)) {
            if (p && typeof p === "object") {
              const pData = p as any;
              let prodEstado: string = (pData.estado || "sin_descarga").toLowerCase();

              // Regla 3: Si un producto está "al_dia" y la fecha actual ya superó su proxima_verificacion, muéstralo como "vencida"
              if (prodEstado === "al_dia" && pData.proxima_verificacion) {
                try {
                  const proxDate = new Date(pData.proxima_verificacion);
                  if (!isNaN(proxDate.getTime()) && now > proxDate) {
                    prodEstado = "vencida";
                  }
                } catch {
                  // conservar estado
                }
              }

              prodsList.push({
                clave,
                nombre: pData.nombre ?? null,
                corte_descargado: pData.corte_descargado ?? null,
                corte_disponible: pData.corte_disponible ?? null,
                ultima_verificacion: pData.ultima_verificacion ?? null,
                proxima_verificacion: pData.proxima_verificacion ?? null,
                frecuencia_publicacion: pData.frecuencia_publicacion ?? null,
                estado: prodEstado,
                nota: pData.nota ?? null,
              });
            }
          }

          productos = prodsList;

          // Regla 3: El estado global es el peor de los productos, con este orden de gravedad:
          // fallida, datos_nuevos, vencida, sin_descarga, al_dia
          const ORDEN_GRAVEDAD = ["fallida", "datos_nuevos", "vencida", "sin_descarga", "al_dia"];
          const estadosPresentes = new Set(prodsList.map(pr => pr.estado));
          for (const grav of ORDEN_GRAVEDAD) {
            if (estadosPresentes.has(grav)) {
              estadoDetalle = grav;
              break;
            }
          }
          if (!estadoDetalle) {
            estadoDetalle = "sin_descarga";
          }
          if (typeof estadoData.estado === "string" && estadoData.estado.toLowerCase() === "fallida") {
            estadoDetalle = "fallida";
          }
        } else if (typeof estadoData.estado === "string") {
          estadoDetalle = estadoData.estado.toLowerCase();
        }
      }
    } catch {
      // Si el archivo no existe o es inválido, conserva exactamente la lógica actual
      tieneEstadoJson = false;
    }

    // 2. Inspeccionar carpeta principal (trazabilidad) y carpeta de datos en LANDING_BASE_EXTERNA
    const customArchivosDir = getCustomArchivosDir(src.id);
    const meta = await inspectFolderMetadata(targetFolder);
    const hasDiccionario = meta.hasDiccionario;
    const hasLeeme = meta.hasLeeme;
    let filesCount = meta.filesCount;
    let lastUpdatedFormatted = meta.lastUpdated;
    let status: SourceStatus = meta.status;

    const archivosStats = await getArchivosStats(targetFolder, customArchivosDir);
    if (customArchivosDir) {
      filesCount = archivosStats.fileCount;
    }

    // 3. Regla 4: Compatibilidad con status actual ("Al día" | "Desactualizado" | "Fallo"):
    // - Si Archivos/ (o Landing Zone) está vacía (ej. descarga eliminada), forzar sin_descarga -> Desactualizado
    // - Si estado.json dice sin_descarga pero ya hay archivos locales con fecha >= corte_disponible, conciliar a al_dia
    if (tieneEstadoJson) {
      if (!archivosStats.hasFiles && (estadoDetalle === "al_dia" || !estadoDetalle)) {
        estadoDetalle = "sin_descarga";
        if (productos) {
          productos = productos.map((pr) =>
            pr.estado === "al_dia"
              ? { ...pr, estado: "sin_descarga", nota: "No se encontraron archivos en Archivos/ (descarga eliminada o pendiente)." }
              : pr
          );
        }
      } else if (archivosStats.hasFiles && archivosStats.latestMtime && productos && productos.length > 0) {
        const localDateLabel = `${archivosStats.latestMtime.toISOString().slice(0, 10)} (local)`;
        let changed = false;
        const socrataIdRegex = /^[a-z0-9]{4}-[a-z0-9]{4}$/i;
        const hasLocalFileForProduct = (prId?: string) => {
          if (!prId || !socrataIdRegex.test(prId)) return true;
          const token = prId.toLowerCase();
          return Array.from(archivosStats.fileNames).some((fname) => fname.includes(token));
        };

        productos = productos.map((pr) => {
          if (pr.estado === "al_dia" && !hasLocalFileForProduct(pr.clave)) {
            changed = true;
            return {
              ...pr,
              estado: "sin_descarga",
              nota: "Archivo local no encontrado en Archivos/ (descarga eliminada o incompleta).",
            };
          }
          if (pr.estado === "sin_descarga" && !pr.corte_descargado) {
            if (!hasLocalFileForProduct(pr.clave)) {
              return pr;
            }
            if (pr.nota && pr.nota.toLowerCase().startsWith("falta ")) {
              return pr;
            }
            const fileMatch = pr.nombre?.match(/\(([^()]+\.[a-z0-9]+)\)\s*$/i);
            if (fileMatch && !archivosStats.fileNames.has(fileMatch[1].toLowerCase())) {
              return pr;
            }
            if (pr.corte_disponible) {
              const dispDate = new Date(pr.corte_disponible);
              if (!isNaN(dispDate.getTime())) {
                changed = true;
                if (archivosStats.latestMtime! >= dispDate) {
                  return {
                    ...pr,
                    estado: "al_dia",
                    corte_descargado: localDateLabel,
                    nota: "Conciliado automáticamente con archivos locales en Archivos/.",
                  };
                }
                return {
                  ...pr,
                  estado: "datos_nuevos",
                  corte_descargado: localDateLabel,
                  nota: "Existen archivos locales previos, pero hay un corte más reciente disponible.",
                };
              }
            } else {
              // Fuentes sin corte remoto configurado (ej. catalogo_pendiente con datos locales en Archivos/)
              changed = true;
              return {
                ...pr,
                estado: "al_dia",
                corte_descargado: localDateLabel,
                nota: "Archivos locales presentes en Archivos/ (sin corte remoto 4x4 configurado).",
              };
            }
          }
          return pr;
        });

        if (changed && estadoDetalle !== "fallida") {
          const ORDEN_GRAVEDAD = ["fallida", "datos_nuevos", "vencida", "sin_descarga", "al_dia"];
          const estadosPresentes = new Set(productos.map((pr) => pr.estado));
          for (const grav of ORDEN_GRAVEDAD) {
            if (estadosPresentes.has(grav)) {
              estadoDetalle = grav;
              break;
            }
          }
        }
      }
    }

    if (tieneEstadoJson && estadoDetalle) {
      if (estadoDetalle === "al_dia") {
        status = "Al día";
      } else if (estadoDetalle === "fallida") {
        status = "Fallo";
      } else {
        status = "Desactualizado";
      }
    } else if (customArchivosDir) {
      if (!archivosStats.hasFiles) {
        status = "Desactualizado";
        estadoDetalle = "sin_descarga";
      } else if (archivosStats.latestMtime) {
        lastUpdatedFormatted = archivosStats.latestMtime.toLocaleString("es-CO", {
          year: "numeric",
          month: "2-digit",
          day: "2-digit",
          hour: "2-digit",
          minute: "2-digit",
        });
        const daysDiff = (Date.now() - archivosStats.latestMtime.getTime()) / (1000 * 60 * 60 * 24);
        status = daysDiff > 90 ? "Desactualizado" : "Al día";
      }
    }

    // 4. Inspeccionar sub-fuentes configuradas (ej. DANE / ICFES) en modo solo lectura
    let subSources: SubSourceItem[] | undefined;
    if ("subSourcesConfig" in src && Array.isArray(src.subSourcesConfig)) {
      subSources = await Promise.all(
        src.subSourcesConfig.map(async (sub) => {
          const subFolderPath = getCustomMetaDir(sub.id) || path.join(basePath, src.folder, sub.subFolder);
          const subArchivosDir = getCustomArchivosDir(sub.id);
          const subMeta = await inspectFolderMetadata(subFolderPath);
          const subArchivosStats = await getArchivosStats(subFolderPath, subArchivosDir);

          let subStatus: SourceStatus = subMeta.status;
          let subLastUpdated = subMeta.lastUpdated;
          const subFilesCount = subArchivosDir ? subArchivosStats.fileCount : subMeta.filesCount;

          if (subArchivosDir) {
            if (!subArchivosStats.hasFiles) {
              subStatus = "Desactualizado";
            } else if (subArchivosStats.latestMtime) {
              subLastUpdated = subArchivosStats.latestMtime.toLocaleString("es-CO", {
                year: "numeric",
                month: "2-digit",
                day: "2-digit",
                hour: "2-digit",
                minute: "2-digit",
              });
              const daysDiff = (Date.now() - subArchivosStats.latestMtime.getTime()) / (1000 * 60 * 60 * 24);
              subStatus = daysDiff > 90 ? "Desactualizado" : "Al día";
            }
          }

          return {
            id: sub.id,
            name: sub.name,
            description: sub.description,
            subPath: `${src.folder}/${sub.subFolder}`,
            status: subStatus,
            lastUpdated: subLastUpdated,
            filesCount: subFilesCount,
            hasDiccionario: subMeta.hasDiccionario,
            hasLeeme: subMeta.hasLeeme,
          };
        })
      );
    }

    const executionSummary = await readEjecucionesSummary(targetFolder);

    resultSources.push({
      id: src.id,
      name: src.name,
      fullName: src.fullName,
      category: src.category,
      categoryColor: src.categoryColor,
      status,
      lastUpdated: lastUpdatedFormatted,
      periodicity: src.periodicity,
      description: src.description,
      recordsCount: src.recordsCount,
      filesCount,
      hasDiccionario,
      hasLeeme,
      subPath: src.subFolder ? `${src.folder}/${src.subFolder}` : src.folder,
      landingRelPath: src.landingRelPath.replace(/\\/g, "/"),
      estadoDetalle,
      productos,
      ultimoErrorVerificacion,
      esquemaVersion,
      tieneEstadoJson,
      extractor,
      datosPersonales: Boolean((src as any).datosPersonales),
      executionSummary,
      subSources,
    });
  }

  // Indicadores de impacto (Sección 6.3 del proyecto)
  const totalFuentes = resultSources.length;
  const automatizadas = resultSources.filter((s) => s.tieneEstadoJson || Boolean(s.extractor));
  const fuentesAutomatizadas = automatizadas.length;
  const fuentesConLeeme = resultSources.filter((s) => s.hasLeeme).length;
  const automatizadasConLeeme = automatizadas.filter((s) => s.hasLeeme).length;
  const automatizadasAlDia = automatizadas.filter((s) => s.status === "Al día").length;

  const totalEjecuciones = resultSources.reduce((acc, s) => acc + (s.executionSummary?.total || 0), 0);
  const ejecucionesFallidas = resultSources.reduce((acc, s) => acc + (s.executionSummary?.fallidas || 0), 0);

  const impactMetrics: ImpactMetrics = {
    totalFuentes,
    fuentesAutomatizadas,
    fuentesConLeeme,
    coberturaDocumentalPct: fuentesAutomatizadas > 0 ? Math.round((automatizadasConLeeme / fuentesAutomatizadas) * 100) : 0,
    oportunidadPct: fuentesAutomatizadas > 0 ? Math.round((automatizadasAlDia / fuentesAutomatizadas) * 100) : 0,
    totalEjecuciones,
    ejecucionesFallidas,
    tasaFallosPct: totalEjecuciones > 0 ? Math.round((ejecucionesFallidas / totalEjecuciones) * 1000) / 10 : 0,
  };

  return NextResponse.json({
    basePath: getLandingBasePath(),
    trazabilidadPath: getTrazabilidadBasePath(),
    mode: "read-only",
    timestamp: new Date().toISOString(),
    totalSources: resultSources.length,
    impactMetrics,
    sources: resultSources,
  });
}

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const name = String(body?.name || "").trim();
    const fullName = String(body?.fullName || "").trim() || name;
    const category = String(body?.category || "") as FrenteCategory;
    const periodicity = String(body?.periodicity || "Corte Anual").trim();
    const description = String(body?.description || "").trim();
    const strategy = String(body?.strategy || "manual") as CustomSourceDefinition["strategy"];
    const rawId = String(body?.id || name)
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/[^a-z0-9]+/g, "_")
      .replace(/^_|_$/g, "");

    if (!name || !description) {
      return NextResponse.json(
        { status: "error", message: "El nombre corto y la descripción son obligatorios." },
        { status: 400 }
      );
    }
    if (!FRENTE_COLOR_MAP[category]) {
      return NextResponse.json(
        { status: "error", message: "Frente inválido. Selecciona uno de los 5 Frentes oficiales." },
        { status: 400 }
      );
    }
    if (!rawId) {
      return NextResponse.json(
        { status: "error", message: "No se pudo generar un identificador válido a partir del nombre." },
        { status: 400 }
      );
    }
    if (strategy === "socrata" && !String(body?.catalogKey || "").trim()) {
      return NextResponse.json(
        { status: "error", message: "Para estrategia Datos Abiertos (Socrata) debes indicar la catalogKey." },
        { status: 400 }
      );
    }
    if (strategy === "python_cli" && !String(body?.extractorFolder || "").trim()) {
      return NextResponse.json(
        { status: "error", message: "Para estrategia Extractor Python CLI debes indicar la carpeta en extractores/." },
        { status: 400 }
      );
    }

    const customDef: CustomSourceDefinition = {
      id: rawId,
      folder: String(body?.folder || name.toUpperCase()).trim(),
      name: name.toUpperCase(),
      fullName,
      category,
      periodicity,
      description,
      datosPersonales: Boolean(body?.datosPersonales),
      csvOnlyZip: Boolean(body?.csvOnlyZip),
      strategy,
      catalogKey: strategy === "socrata" ? String(body.catalogKey).trim().toUpperCase() : undefined,
      extractorFolder: strategy === "python_cli" ? String(body.extractorFolder).trim() : undefined,
      pythonEnv: strategy === "python_cli" && body?.pythonEnv === "conv_venv" ? "conv_venv" : "system",
    };

    const created = saveCustomSource(customDef);

    // Crear estructura espejo en LANDING_BASE_EXTERNA y TRAZABILIDAD_DSA
    const archivosDir = getCustomArchivosDir(created.id);
    const metaDir = getCustomMetaDir(created.id);
    if (archivosDir) {
      await fs.mkdir(archivosDir, { recursive: true });
    }
    if (metaDir) {
      await fs.mkdir(path.join(metaDir, "ETL"), { recursive: true });
      await fs.mkdir(path.join(metaDir, "Guia"), { recursive: true });
      await fs.mkdir(path.join(metaDir, "Diccionarios"), { recursive: true });
      const leemePath = path.join(metaDir, "Guia", "LEEME.txt");
      try {
        await fs.access(leemePath);
      } catch {
        const today = new Date().toISOString().slice(0, 10);
        const leeme = [
          `Fuente: ${created.name} (${created.fullName})`,
          `Frente: ${created.category}`,
          `Periodicidad: ${created.periodicity}`,
          `Estrategia: ${strategy}`,
          `Creado desde DSA UI: ${today}`,
          "",
          `Descripción:`,
          created.description,
          "",
        ].join("\n");
        await fs.writeFile(leemePath, leeme, "utf-8");
      }
    }

    return NextResponse.json(
      {
        status: "success",
        message: `Fuente ${created.name} registrada correctamente en ${created.category}.`,
        source: created,
      },
      { status: 201 }
    );
  } catch (error: any) {
    return NextResponse.json(
      {
        status: "error",
        message: error?.message || "No se pudo registrar la nueva fuente.",
      },
      { status: 400 }
    );
  }
}
