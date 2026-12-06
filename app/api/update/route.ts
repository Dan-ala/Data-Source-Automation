import { NextRequest, NextResponse } from "next/server";
import { execFile } from "child_process";
import path from "path";
import fs from "fs";
import util from "util";
import { getCustomArchivosDir, getCustomMetaDir, getFuentesBasePath, getLandingBasePath, getTrazabilidadBasePath } from "@/lib/config";

const execFileAsync = util.promisify(execFile);

/**
 * Endpoint de actualización de fuentes de datos (DSA - CADIT UNIMINUTO)
 * 
 * Flujo de ejecución:
 * 1. Recibe el nombre de la fuente (ej. "ICETEX", "DANE").
 * 2. Si la fuente cuenta con estado.json o es OLE, responde 400 sin ejecutar orquestador.py.
 * 3. Para las demás fuentes, invoca `orquestador.py` mediante child_process.
 * 4. Retorna el resultado con timestamp actualizado y estado al Dashboard.
 */
const DATOS_ABIERTOS_MAP: Record<string, string> = {
  sineb: "SINEB",
  patentes_sic: "PATENTES_SIC",
  icetex: "ICETEX",
  educacion_latam: "LATAM",
  sena: "SENA",
  mintic: "MINTIC",
  rnt: "TURISMO",
  planes_desarrollo: "PLANESDESARROLLO",
  rues: "RUES",
};

const SOURCE_FOLDER_MAP: Record<string, string> = {
  ole: "OLE",
  convocatorias: "CONVOCATORIAS",
  reps: "REPS",
  terridata: "TerriData",
  dane_aranceleria: "DANE/ARANCELERIA",
  dane_pib: "DANE/PIB",
  dane_geih: "DANE/GEIH",
  dane_micronegocios: "DANE/MICRONEGOCIOS",
  dane_pobreza: "DANE/POBREZA",
  sineb: "SINEB",
  patentes_sic: "PATENTES_SIC",
  icetex: "ICETEX",
  educacion_latam: "EducacionSuperiorLatam",
  sena: "SENA",
  mintic: "MINTIC",
  rnt: "Registro Nacional Turismo",
  planes_desarrollo: "PlanesDesarrollo",
  rues: "RUES",
};

function resolvePythonWithPandas(): string {
  const candidates = [
    path.join(process.cwd(), "extractores", "convocatorias", ".venv", "Scripts", "python.exe"),
    path.join(process.cwd(), "extractores", "ole", ".venv", "Scripts", "python.exe"),
    path.join(process.cwd(), "datos_abiertos_downloader", "backend", ".venv", "Scripts", "python.exe"),
  ];
  for (const cand of candidates) {
    if (fs.existsSync(cand)) return cand;
  }
  return "python";
}

const CSV_ONLY_ZIP_SOURCES = new Set([
  "dane_geih",
  "dane_micronegocios",
  "dane_pobreza",
  "dane_censo",
  "estadisticas_vitales",
  "saber_pro",
  "saber_11",
  "saber_tyt",
  "pre_saber",
  "saber_3_5_9",
]);

async function runPostSyncDocGenerators(
  basePath: string,
  folderName: string,
  customArchivosDir?: string,
  customMetaDir?: string,
  sourceId?: string
): Promise<string> {
  const sourceDir = customMetaDir || path.join(basePath, ...folderName.split("/"));
  const archivosDir = customArchivosDir || path.join(sourceDir, "Archivos");
  const descInputDir = customArchivosDir || sourceDir;
  const guiaDir = path.join(sourceDir, "Guia");
  const dictDir = path.join(sourceDir, "Diccionarios");
  const tag = folderName.replace(/[^A-Za-z0-9]+/g, "_").replace(/^_|_$/g, "").toUpperCase();

  const descScript = path.join(process.cwd(), "scripts", "descripcion_general.py");
  const dictScript = path.join(process.cwd(), "scripts", "generar_diccionario.py");
  const zipScript = path.join(process.cwd(), "scripts", "zip_cleaner.py");
  const pythonBin = resolvePythonWithPandas();
  const logs: string[] = [];

  // Extracción en sitio y limpieza de .zip para cualquier fuente antes de documentar/perfilar
  if (fs.existsSync(zipScript) && fs.existsSync(archivosDir)) {
    try {
      const zipArgs = [zipScript, archivosDir];
      if (sourceId && CSV_ONLY_ZIP_SOURCES.has(sourceId.toLowerCase())) {
        zipArgs.push("--only-ext", ".csv");
      }
      const res = await execFileAsync(pythonBin, zipArgs, {
        cwd: process.cwd(),
        timeout: 300000,
      });
      if (res.stdout) logs.push(res.stdout.trim());
    } catch (err: any) {
      logs.push(`[zip_cleaner.py warning]: ${err.stderr || err.message}`);
    }
  }

  if (fs.existsSync(descScript)) {
    try {
      const res = await execFileAsync(
        pythonBin,
        [
          descScript,
          descInputDir,
          "-o",
          path.join(guiaDir, `DESCRIPCION_GENERAL_${tag}.md`),
          "--skip-larger",
          "100",
          "--no-hashes",
        ],
        { cwd: process.cwd(), timeout: 120000 }
      );
      if (res.stdout) logs.push(res.stdout.trim());
    } catch (err: any) {
      logs.push(`[descripcion_general.py warning]: ${err.stderr || err.message}`);
    }
  }

  if (fs.existsSync(dictScript) && fs.existsSync(archivosDir)) {
    try {
      const res = await execFileAsync(
        pythonBin,
        [
          dictScript,
          "--origen",
          archivosDir,
          "--destino",
          dictDir,
          "--salida",
          `DICCIONARIO_DATOS_${tag}.md`,
          "--muestras",
        ],
        { cwd: process.cwd(), timeout: 300000 }
      );
      if (res.stdout) logs.push(res.stdout.trim());
    } catch (err: any) {
      logs.push(`[generar_diccionario.py warning]: ${err.stderr || err.message}`);
    }
  }

  return logs.join("\n");
}

function getArchivosStatsSync(
  folderDir: string,
  customArchivosDir?: string
): { hasFiles: boolean; latestMtime: Date | null } {
  const archivosDir = customArchivosDir || path.join(folderDir, "Archivos");
  if (!fs.existsSync(archivosDir)) return { hasFiles: false, latestMtime: null };
  let hasFiles = false;
  let latestMs = 0;

  function walk(dir: string) {
    const entries = fs.readdirSync(dir, { withFileTypes: true });
    for (const entry of entries) {
      if (entry.name.startsWith(".") || entry.name.toLowerCase() === "desktop.ini" || entry.name.toLowerCase() === "thumbs.db") {
        continue;
      }
      const fullPath = path.join(dir, entry.name);
      if (entry.isFile()) {
        hasFiles = true;
        const st = fs.statSync(fullPath);
        if (st.mtimeMs > latestMs) latestMs = st.mtimeMs;
      } else if (entry.isDirectory()) {
        walk(fullPath);
      }
    }
  }

  try {
    walk(archivosDir);
  } catch {
    return { hasFiles: false, latestMtime: null };
  }
  return { hasFiles, latestMtime: latestMs > 0 ? new Date(latestMs) : null };
}

function readPendingFromEstadoJson(
  basePath: string,
  folderName: string,
  customArchivosDir?: string,
  customMetaDir?: string
) {
  const folderDir = customMetaDir || path.join(basePath, folderName);
  const estadoPath = path.join(folderDir, "ETL", "estado.json");
  const { hasFiles: hasArchivosData, latestMtime } = getArchivosStatsSync(folderDir, customArchivosDir);
  if (!fs.existsSync(estadoPath)) {
    return { hasPendingUpdates: true, estadoDetalle: "sin_descarga", pendingItems: [], originLabel: "" };
  }
  try {
    const raw = JSON.parse(fs.readFileSync(estadoPath, "utf-8"));
    const productosObj = raw?.productos && typeof raw.productos === "object" ? raw.productos : {};
    const pendingItems: any[] = [];
    let hasPendingUpdates = false;

    for (const [clave, p] of Object.entries(productosObj)) {
      const prod = p as any;
      let st = String(prod?.estado || "sin_descarga").toLowerCase();
      let corteDesc = prod?.corte_descargado ?? null;
      let nota = prod?.nota ?? null;

      if (!hasArchivosData && st === "al_dia") {
        st = "sin_descarga";
        corteDesc = null;
        nota = "No se encontraron archivos en Archivos/ (descarga eliminada o pendiente).";
      } else if (hasArchivosData && latestMtime && st === "sin_descarga" && !corteDesc) {
        corteDesc = `${latestMtime.toISOString().slice(0, 10)} (local)`;
        if (prod?.corte_disponible) {
          const dispDate = new Date(prod.corte_disponible);
          if (!isNaN(dispDate.getTime())) {
            if (latestMtime >= dispDate) {
              st = "al_dia";
              nota = "Conciliado automáticamente con archivos locales en Archivos/.";
            } else {
              st = "datos_nuevos";
              nota = "Existen archivos locales previos, pero hay un corte más reciente disponible.";
            }
          }
        } else {
          st = "al_dia";
          nota = "Archivos locales presentes en Archivos/ (sin corte remoto 4x4 configurado).";
        }
      }

      if (st === "datos_nuevos" || st === "sin_descarga" || st === "vencida") {
        hasPendingUpdates = true;
        pendingItems.push({
          clave,
          nombre: prod?.nombre || clave,
          estado: st,
          corte_descargado: hasArchivosData ? corteDesc : null,
          corte_disponible: prod?.corte_disponible ?? null,
          nota,
        });
      }
    }

    if (!hasArchivosData && !hasPendingUpdates) {
      hasPendingUpdates = true;
    }

    return {
      hasPendingUpdates,
      estadoDetalle: !hasArchivosData ? "sin_descarga" : (hasPendingUpdates ? String(raw?.estado || "datos_nuevos") : "al_dia"),
      pendingItems,
      originLabel:
        raw?.extractor === "datos_abiertos_downloader"
          ? "datos.gov.co (Socrata)"
          : raw?.extractor === "convocatorias_minciencias"
          ? "Minciencias · minciencias.gov.co/convocatorias/todas"
          : raw?.extractor === "reps_minsalud"
          ? "REPS · MinSalud (Registro Actual)"
          : raw?.extractor === "terridata_dnp"
          ? "TerriData · DNP (Descarga completa TXT)"
          : String(raw?.extractor || "").startsWith("dane_")
          ? "DANE / SEN · Portal Oficial"
          : "OLE · Mineducación (O3 Web)",
    };
  } catch {
    return { hasPendingUpdates: true, estadoDetalle: "sin_descarga", pendingItems: [], originLabel: "" };
  }
}

function summarizeCliError(err: any, stdout: string, stderr: string): string {
  if (err?.killed || err?.signal === "SIGTERM" || /timed out/i.test(String(err?.message || ""))) {
    return "Tiempo de espera agotado (timeout) al ejecutar el extractor.";
  }
  const raw = (stderr || stdout || err?.message || "Error desconocido en el extractor").trim();
  const lines = raw.split(/\r?\n/).map((l: string) => l.trim()).filter(Boolean);
  const picked = lines.length > 0 ? lines[lines.length - 1] : raw;
  return picked.length > 240 ? `${picked.slice(0, 237)}...` : picked;
}

function persistSourceFailure(
  metaDir: string,
  sourceLabel: string,
  actionLabel: string,
  errorSummary: string
): void {
  try {
    const etlDir = path.join(metaDir, "ETL");
    fs.mkdirSync(etlDir, { recursive: true });
    const estadoPath = path.join(etlDir, "estado.json");
    const nowIso = new Date().toISOString();

    let payload: Record<string, any> = {
      esquema_version: 1,
      fuente: sourceLabel,
      productos: {},
    };
    if (fs.existsSync(estadoPath)) {
      try {
        const parsed = JSON.parse(fs.readFileSync(estadoPath, "utf-8"));
        if (parsed && typeof parsed === "object") {
          payload = parsed;
        }
      } catch {
        // conservar estructura base si estado.json estaba corrupto
      }
    }

    payload.estado = "fallida";
    payload.ultima_actualizacion = nowIso;
    payload.ultimo_error_verificacion = {
      error: `[${actionLabel}] ${errorSummary}`,
      fecha: nowIso,
    };
    fs.writeFileSync(estadoPath, JSON.stringify(payload, null, 2), "utf-8");

    const jsonlPath = path.join(etlDir, "ejecuciones.jsonl");
    let alreadyLogged = false;
    if (fs.existsSync(jsonlPath)) {
      const lines = fs.readFileSync(jsonlPath, "utf-8").split(/\r?\n/).filter((l: string) => l.trim());
      const lastLine = lines[lines.length - 1];
      if (lastLine) {
        try {
          const lastEntry = JSON.parse(lastLine);
          const lastEnd = Date.parse(lastEntry?.fecha_fin || "");
          if (lastEntry?.resultado === "fallido" && !isNaN(lastEnd) && Date.now() - lastEnd < 15000) {
            alreadyLogged = true;
          }
        } catch {
          // ignorar línea malformada
        }
      }
    }
    if (!alreadyLogged) {
      const entry = {
        fecha_inicio: nowIso,
        fecha_fin: nowIso,
        resultado: "fallido",
        registros: 0,
        detalle: `[${actionLabel}] ${errorSummary}`,
      };
      fs.appendFileSync(jsonlPath, JSON.stringify(entry) + "\n", "utf-8");
    }
  } catch {
    // no bloquear la respuesta HTTP si falla la escritura en trazabilidad
  }
}

async function runExtractorCli(opts: {
  pythonBin: string;
  cliArgs: string[];
  cwd: string;
  timeout: number;
  metaDir?: string;
  sourceLabel: string;
  isCheck: boolean;
}): Promise<{ stdout: string; stderr: string; hadError: boolean }> {
  try {
    const res = await execFileAsync(opts.pythonBin, opts.cliArgs, {
      cwd: opts.cwd,
      timeout: opts.timeout,
    });
    return { stdout: res.stdout, stderr: res.stderr, hadError: false };
  } catch (err: any) {
    const stdout = err.stdout || "";
    const stderr = err.stderr || err.message || "";
    if (opts.metaDir) {
      const summary = summarizeCliError(err, stdout, stderr);
      persistSourceFailure(
        opts.metaDir,
        opts.sourceLabel,
        opts.isCheck ? "Verificación" : "Descarga",
        summary
      );
    }
    return { stdout, stderr, hadError: true };
  }
}

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const { sourceId, sourceName, action } = body;

    if (!sourceName && !sourceId) {
      return NextResponse.json(
        {
          status: "error",
          message: "El identificador o nombre de la fuente es requerido.",
        },
        { status: 400 }
      );
    }

    const label = String(sourceName || sourceId);
    const normalizedId = String(sourceId || "").toLowerCase();
    const isOle = normalizedId === "ole" || label.toLowerCase().includes("ole");
    const isConvocatorias = normalizedId === "convocatorias";
    const isReps = normalizedId === "reps";
    const isTerridata = normalizedId === "terridata";
    const DANE_SUB_MAP: Record<string, string> = {
      dane_aranceleria: "aranceleria",
      dane_pib: "pib",
      dane_geih: "geih",
      dane_micronegocios: "micronegocios",
      dane_pobreza: "pobreza",
    };
    const daneSubKey = DANE_SUB_MAP[normalizedId];
    const isCheckAllDatosAbiertos = normalizedId === "datos_abiertos_all" || sourceName === "DATOS_ABIERTOS_ALL";
    const catalogKey = DATOS_ABIERTOS_MAP[normalizedId];
    const basePath = getFuentesBasePath();

    // Fase 2 (asíncrona desde UI): Generar Descripción General y Diccionario de Datos
    if (action === "docs") {
      const folderName = SOURCE_FOLDER_MAP[normalizedId] || label;
      const customArchivosDir = getCustomArchivosDir(normalizedId);
      const customMetaDir = getCustomMetaDir(normalizedId);
      const docsOutput = await runPostSyncDocGenerators(basePath, folderName, customArchivosDir, customMetaDir, normalizedId);
      return NextResponse.json({
        status: "success",
        message: `Descripción General y Diccionario de ${label} actualizados.`,
        output: docsOutput,
      });
    }

    // Flujo OLE en background usando su CLI existente (extractores/ole/main.py)
    if (isOle) {
      const oleDir = path.join(process.cwd(), "extractores", "ole");
      const oleOutDir = getCustomArchivosDir("ole") || path.join(basePath, "OLE", "Archivos");
      const oleMetaDir = getCustomMetaDir("ole") || path.join(basePath, "OLE");
      const venvPython = path.join(oleDir, ".venv", "Scripts", "python.exe");
      const pythonBin = fs.existsSync(venvPython) ? venvPython : "python";

      const isCheck = action === "check";
      const cliArgs = isCheck
        ? ["main.py", "--verificar", "--output-dir", oleOutDir, "--meta-dir", oleMetaDir]
        : ["main.py", "--cli", "--departamento", "Colombia", "--output-dir", oleOutDir, "--meta-dir", oleMetaDir];

      const { stdout, stderr, hadError } = await runExtractorCli({
        pythonBin,
        cliArgs,
        cwd: oleDir,
        timeout: 180000,
        metaDir: oleMetaDir,
        sourceLabel: "OLE",
        isCheck,
      });

      const preview = isCheck ? readPendingFromEstadoJson(basePath, "OLE", oleOutDir, oleMetaDir) : null;

      return NextResponse.json({
        status: hadError ? "warning" : "success",
        message: isCheck
          ? "Verificación de OLE completada."
          : "Sincronización de OLE completada.",
        output: stdout || stderr,
        hadError,
        docsPending: !isCheck && !hadError,
        requiresConfirmation: isCheck && preview ? preview.hasPendingUpdates : false,
        checkSummary: preview,
        fecha: new Date().toLocaleString("es-CO", {
          year: "numeric",
          month: "2-digit",
          day: "2-digit",
          hour: "2-digit",
          minute: "2-digit",
          hour12: false,
        }),
      });
    }

    // Flujo CONVOCATORIAS (Minciencias) usando extractores/convocatorias/main.py
    if (isConvocatorias) {
      const convDir = path.join(process.cwd(), "extractores", "convocatorias");
      const customArchivosDir = getCustomArchivosDir("convocatorias");
      const metaDir = getCustomMetaDir("convocatorias") || path.join(basePath, "CONVOCATORIAS");
      const venvPython = path.join(convDir, ".venv", "Scripts", "python.exe");
      const pythonBin = fs.existsSync(venvPython) ? venvPython : "python";

      const isCheck = action === "check";
      const cliArgs = isCheck
        ? ["main.py", "--verificar", "--fuentes-base", basePath]
        : ["main.py", "--fuentes-base", basePath];
      if (customArchivosDir) {
        cliArgs.push("--archivos-dir", customArchivosDir, "--meta-dir", metaDir);
      }

      const { stdout, stderr, hadError } = await runExtractorCli({
        pythonBin,
        cliArgs,
        cwd: convDir,
        timeout: 300000,
        metaDir,
        sourceLabel: "CONVOCATORIAS",
        isCheck,
      });

      const preview = isCheck ? readPendingFromEstadoJson(basePath, "CONVOCATORIAS", customArchivosDir, metaDir) : null;

      return NextResponse.json({
        status: hadError ? "warning" : "success",
        message: isCheck
          ? "Verificación de CONVOCATORIAS completada."
          : "Sincronización de CONVOCATORIAS completada.",
        output: stdout || stderr,
        hadError,
        docsPending: !isCheck && !hadError,
        requiresConfirmation: isCheck && preview ? preview.hasPendingUpdates : false,
        checkSummary: preview,
        fecha: new Date().toLocaleString("es-CO", {
          year: "numeric",
          month: "2-digit",
          day: "2-digit",
          hour: "2-digit",
          minute: "2-digit",
          hour12: false,
        }),
      });
    }

    // Flujo REPS (MinSalud) usando extractores/reps/main.py (librería estándar, 7 archivos diarios)
    if (isReps) {
      const repsDir = path.join(process.cwd(), "extractores", "reps");
      const customArchivosDir = getCustomArchivosDir("reps");
      const metaDir = getCustomMetaDir("reps") || path.join(basePath, "REPS");
      const isCheck = action === "check";
      const cliArgs = isCheck
        ? ["main.py", "--verificar", "--fuentes-base", basePath]
        : ["main.py", "--fuentes-base", basePath];
      if (customArchivosDir) {
        cliArgs.push("--archivos-dir", customArchivosDir, "--meta-dir", metaDir);
      }

      const { stdout, stderr, hadError } = await runExtractorCli({
        pythonBin: "python",
        cliArgs,
        cwd: repsDir,
        timeout: isCheck ? 180000 : 1200000,
        metaDir,
        sourceLabel: "REPS",
        isCheck,
      });

      const preview = isCheck ? readPendingFromEstadoJson(basePath, "REPS", customArchivosDir, metaDir) : null;

      return NextResponse.json({
        status: hadError ? "warning" : "success",
        message: isCheck
          ? "Verificación de REPS completada."
          : "Sincronización de REPS completada.",
        output: stdout || stderr,
        hadError,
        docsPending: !isCheck && !hadError,
        requiresConfirmation: isCheck && preview ? preview.hasPendingUpdates : false,
        checkSummary: preview,
        fecha: new Date().toLocaleString("es-CO", {
          year: "numeric",
          month: "2-digit",
          day: "2-digit",
          hour: "2-digit",
          minute: "2-digit",
          hour12: false,
        }),
      });
    }

    // Flujo TerriData (DNP) usando extractores/terridata/main.py
    if (isTerridata) {
      const tdDir = path.join(process.cwd(), "extractores", "terridata");
      const customArchivosDir = getCustomArchivosDir("terridata");
      const metaDir = getCustomMetaDir("terridata") || path.join(basePath, "TerriData");
      const isCheck = action === "check";
      const cliArgs = isCheck
        ? ["main.py", "--verificar", "--fuentes-base", basePath]
        : ["main.py", "--fuentes-base", basePath];
      if (customArchivosDir) {
        cliArgs.push("--archivos-dir", customArchivosDir, "--meta-dir", metaDir);
      }

      const { stdout, stderr, hadError } = await runExtractorCli({
        pythonBin: "python",
        cliArgs,
        cwd: tdDir,
        timeout: isCheck ? 60000 : 600000,
        metaDir,
        sourceLabel: "TerriData",
        isCheck,
      });

      const preview = isCheck ? readPendingFromEstadoJson(basePath, "TerriData", customArchivosDir, metaDir) : null;

      return NextResponse.json({
        status: hadError ? "warning" : "success",
        message: isCheck
          ? "Verificación de TerriData completada."
          : "Sincronización de TerriData completada.",
        output: stdout || stderr,
        hadError,
        docsPending: !isCheck && !hadError,
        requiresConfirmation: isCheck && preview ? preview.hasPendingUpdates : false,
        checkSummary: preview,
        fecha: new Date().toLocaleString("es-CO", {
          year: "numeric",
          month: "2-digit",
          day: "2-digit",
          hour: "2-digit",
          minute: "2-digit",
          hour12: false,
        }),
      });
    }

    // Flujo DANE sub-fuentes (aranceleria, pib, geih, micronegocios) usando extractores/dane/main.py
    if (daneSubKey) {
      const daneDir = path.join(process.cwd(), "extractores", "dane");
      const venvPython = path.join(process.cwd(), "datos_abiertos_downloader", "backend", ".venv", "Scripts", "python.exe");
      const pythonBin = fs.existsSync(venvPython) ? venvPython : "python";
      const customArchivosDir = getCustomArchivosDir(normalizedId);
      const metaDir = getCustomMetaDir(normalizedId) || path.join(basePath, "DANE", daneSubKey.toUpperCase());
      const isCheck = action === "check";
      const cliArgs = isCheck
        ? ["main.py", "--subfuente", daneSubKey, "--verificar", "--fuentes-base", basePath]
        : ["main.py", "--subfuente", daneSubKey, "--fuentes-base", basePath];
      if (customArchivosDir) {
        cliArgs.push("--archivos-dir", customArchivosDir, "--meta-dir", metaDir);
      }

      const { stdout, stderr, hadError } = await runExtractorCli({
        pythonBin,
        cliArgs,
        cwd: daneDir,
        timeout: isCheck ? 180000 : 600000,
        metaDir,
        sourceLabel: label,
        isCheck,
      });

      const folderName = SOURCE_FOLDER_MAP[normalizedId];
      const preview = isCheck ? readPendingFromEstadoJson(basePath, folderName, customArchivosDir, metaDir) : null;

      return NextResponse.json({
        status: hadError ? "warning" : "success",
        message: isCheck
          ? `Verificación de ${label} completada.`
          : `Sincronización de ${label} completada.`,
        output: stdout || stderr,
        hadError,
        docsPending: !isCheck && !hadError,
        requiresConfirmation: isCheck && preview ? preview.hasPendingUpdates : false,
        checkSummary: preview,
        fecha: new Date().toLocaleString("es-CO", {
          year: "numeric",
          month: "2-digit",
          day: "2-digit",
          hour: "2-digit",
          minute: "2-digit",
          hour12: false,
        }),
      });
    }

    // Flujo real de Datos Abiertos (individual o verificación global de las 9 fuentes)
    if (isCheckAllDatosAbiertos || catalogKey) {
      const backendDir = path.join(process.cwd(), "datos_abiertos_downloader", "backend");
      const venvPython = path.join(backendDir, ".venv", "Scripts", "python.exe");
      const pythonBin = fs.existsSync(venvPython) ? venvPython : "python";
      const isCheck = action === "check" || (isCheckAllDatosAbiertos && action !== "sync");

      const customArchivosDir = !isCheckAllDatosAbiertos ? getCustomArchivosDir(normalizedId) : undefined;
      const customMetaDir = !isCheckAllDatosAbiertos ? getCustomMetaDir(normalizedId) : undefined;

      const cliArgs = ["-m", "app.cli", "--cadit-sync", "--fuentes-base", basePath];
      if (isCheckAllDatosAbiertos) {
        cliArgs.push(
          "--all",
          "--landing-base",
          getLandingBasePath(),
          "--trazabilidad-base",
          getTrazabilidadBasePath()
        );
        if (isCheck) cliArgs.push("--check-only");
      } else {
        cliArgs.push("--source", catalogKey);
        if (customArchivosDir) cliArgs.push("--archivos-dir", customArchivosDir);
        if (customMetaDir) cliArgs.push("--meta-dir", customMetaDir);
        if (isCheck) cliArgs.push("--check-only");
      }

      const folderName = SOURCE_FOLDER_MAP[normalizedId];
      const fallbackMetaDir = !isCheckAllDatosAbiertos && folderName ? path.join(basePath, ...folderName.split("/")) : undefined;
      const { stdout, stderr, hadError } = await runExtractorCli({
        pythonBin,
        cliArgs,
        cwd: backendDir,
        timeout: 180000,
        metaDir: !isCheckAllDatosAbiertos ? (customMetaDir || fallbackMetaDir) : undefined,
        sourceLabel: label,
        isCheck,
      });
      const preview = !isCheckAllDatosAbiertos && isCheck && folderName
        ? readPendingFromEstadoJson(basePath, folderName, customArchivosDir, customMetaDir)
        : null;

      return NextResponse.json({
        status: hadError ? "warning" : "success",
        message: isCheckAllDatosAbiertos
          ? "Evaluación de las 9 fuentes de Datos Abiertos completada."
          : isCheck
            ? `Verificación de ${label} completada.`
            : `Sincronización de ${label} completada.`,
        output: stdout || stderr,
        hadError,
        docsPending: !isCheckAllDatosAbiertos && !isCheck && !hadError && Boolean(folderName),
        requiresConfirmation: isCheck && preview ? preview.hasPendingUpdates : false,
        checkSummary: preview,
        fecha: new Date().toLocaleString("es-CO", {
          year: "numeric",
          month: "2-digit",
          day: "2-digit",
          hour: "2-digit",
          minute: "2-digit",
          hour12: false,
        }),
      });
    }

    // Bloqueo para otras fuentes con estado.json que no sean Datos Abiertos
    let hasEstadoJson = false;
    try {
      const basePath = getFuentesBasePath();
      const candidatePaths = [
        path.join(basePath, label, "ETL", "estado.json"),
        path.join(basePath, label.toUpperCase(), "ETL", "estado.json"),
      ];
      for (const cand of candidatePaths) {
        if (fs.existsSync(cand)) {
          hasEstadoJson = true;
          break;
        }
      }
    } catch {
      hasEstadoJson = false;
    }

    if (hasEstadoJson) {
      return NextResponse.json(
        {
          status: "error",
          message: "Esta fuente cuenta con un extractor dedicado y su estado se gestiona automáticamente en ETL/estado.json.",
        },
        { status: 400 }
      );
    }

    // Fuentes sin extractor automatizado conectado aún (evitar falso positivo "al día")
    return NextResponse.json({
      status: "not_automated",
      message: `${label} aún no tiene un extractor automatizado conectado. Puedes gestionarla manualmente o priorizar su automatización.`,
      requiresConfirmation: false,
    });

    /* =========================================================================
       ARQUITECTURA DE INTEGRACIÓN CON PYTHON: OPCIONES RECOMENDADAS
       =========================================================================
       
       OPCIÓN 1: Ejecución local por proceso hijo (child_process.execFile)
       Esta es la opción activa por defecto abajo. Ejecuta `python orquestador.py <fuente>`.
       
       OPCIÓN 2: Microservicio desacoplado con FastAPI / Celery (Recomendado para Producción en la nube)
       Si Next.js se despliega en Vercel o Docker separado del backend de datos:
       ```typescript
       const response = await fetch("http://localhost:8000/api/orquestar", {
         method: "POST",
         headers: { "Content-Type": "application/json" },
         body: JSON.stringify({ source: sourceName, user: "cadit_admin" })
       });
       const data = await response.json();
       ```
    ========================================================================= */

    let executionOutput = "";
    const scriptPath = path.join(process.cwd(), "orquestador.py");

    try {
      // Intentar ejecutar el script real de Python
      const { stdout } = await execFileAsync("python", [scriptPath, sourceName], {
        timeout: 15000,
      });
      executionOutput = stdout;
      console.log(`[Python Output]:\n${executionOutput}`);
    } catch (pythonError: any) {
      console.warn(`[Python Exec Warning]: No se pudo ejecutar python directamente (${pythonError.message}). Continuando en modo simulación...`);
      // Simular retraso de procesamiento si no hay intérprete directo
      await new Promise((resolve) => setTimeout(resolve, 1500));
    }

    // Generamos la fecha y hora actual en formato estándar
    const ahora = new Date();
    const fechaFormateada = ahora.toLocaleString("es-CO", {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
    });

    return NextResponse.json({
      status: "success",
      message: `Fuente ${sourceName} actualizada exitosamente.`,
      fecha: fechaFormateada,
      detalles: [
        "1. Descarga de archivo bruto completada en carpeta Archivos/",
        "2. Proceso ETL de limpieza ejecutado en Procesados/",
        "3. Diccionario de datos actualizado en Diccionarios/",
        "4. Archivo LEEME.txt actualizado con nueva versión en Guia/",
        `5. Descripción general de ${sourceName} generada.`
      ]
    });
  } catch (error: any) {
    console.error("[DSA Backend Error]:", error);
    return NextResponse.json(
      {
        status: "error",
        message: "Ocurrió un fallo al ejecutar la orquestación de la fuente.",
        error: error.message || "Error desconocido",
      },
      { status: 500 }
    );
  }
}
