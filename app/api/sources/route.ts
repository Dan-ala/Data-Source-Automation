import { NextResponse } from "next/server";
import fs from "fs/promises";
import path from "path";
import { DataSource, SourceStatus, ProductoEstado, UltimoErrorVerificacion, SubSourceItem, ExecutionSummary, ImpactMetrics } from "@/types/source";
import { getCustomArchivosDir, getCustomMetaDir, getFuentesBasePath, getLandingBasePath, getTrazabilidadBasePath } from "@/lib/config";

// Fuentes institucionales organizadas por las 6 categorías definidas por OEDE - CADIT
const TARGET_SOURCES = [
  // ==========================================
  // 1. Categoría: Blue (8 fuentes priorizadas)
  // ==========================================
  {
    id: "sineb",
    folder: "SINEB",
    name: "SINEB",
    fullName: "Sistema Nacional de Información de Educación Básica y Media",
    category: "Frente Educación",
    categoryColor: "border-blue-600",
    periodicity: "Corte Anual",
    description: "Matrícula escolar, deserción escolar, transición a educación superior y caracterización estudiantil.",
    recordsCount: 182300,
  },
  {
    id: "spadies",
    folder: "SNIES",
    subFolder: "SPADIES",
    name: "SPADIES",
    fullName: "Sistema para la Prevención de la Deserción en la Educación Superior",
    category: "Frente Educación",
    categoryColor: "border-blue-600",
    periodicity: "Corte Semestral / Anual",
    description: "Tasas de deserción y retención estudiantil por cohorte, determinantes socioeconómicos e institucionales.",
    recordsCount: 1347000,
  },
  {
    id: "snies",
    folder: "SNIES",
    subFolder: "SNIES",
    name: "SNIES",
    fullName: "Sistema Nacional de Información de la Educación Superior y CNA (Acreditación)",
    category: "Frente Educación",
    categoryColor: "border-blue-600",
    periodicity: "Corte Anual / Resoluciones",
    description: "Estadísticas de matrícula, oferta de programas aprobados, graduados, indicadores institucionales y acreditación de alta calidad CNA.",
    recordsCount: 352400,
  },
  {
    id: "icetex",
    folder: "ICETEX",
    name: "ICETEX",
    fullName: "Instituto Colombiano de Crédito Educativo y Estudios Técnicos en el Exterior",
    category: "Frente Educación",
    categoryColor: "border-blue-600",
    periodicity: "Corte Semestral / Anual",
    description: "Ingesta y consolidación de créditos activos, condonaciones y cartera estudiantil.",
    recordsCount: 42890,
  },
  {
    id: "icfes",
    folder: "ICFES",
    name: "ICFES",
    fullName: "Instituto Colombiano para la Evaluación de la Educación (Saber Pro, Saber 11, TyT, Pre Saber y 3° 5° y 9°)",
    category: "Frente Educación",
    categoryColor: "border-blue-600",
    periodicity: "Corte Semestral / Anual",
    description: "Resultados consolidados de pruebas de Estado: Saber Pro, Saber 11, Saber TyT, Pre Saber y Saber 3°, 5° y 9°.",
    recordsCount: 1027400,
    datosPersonales: true,
    subSourcesConfig: [
      { id: "saber_pro", subFolder: "Saber_Pro", name: "Saber Pro", description: "Competencias genéricas y específicas de educación superior." },
      { id: "saber_11", subFolder: "Saber_11", name: "Saber 11", description: "Examen de Estado de la Educación Media para perfilamiento de ingreso." },
      { id: "saber_tyt", subFolder: "Saber_TyT", name: "Saber TyT", description: "Evaluación de la educación técnica profesional y tecnológica." },
      { id: "pre_saber", subFolder: "Pre_Saber", name: "Pre Saber", description: "Pruebas de ensayo y diagnóstico vocacional para grados 10° y 11°." },
      { id: "saber_3_5_9", subFolder: "Saber_3_5_y_9", name: "Saber 3°, 5° y 9°", description: "Evaluación de competencias básicas en educación básica." },
    ],
  },
  {
    id: "sena",
    folder: "SENA",
    name: "SENA",
    fullName: "Servicio Nacional de Aprendizaje",
    category: "Frente Educación",
    categoryColor: "border-blue-600",
    periodicity: "Corte Semestral",
    description: "Georreferenciación de centros de formación y programación de oferta académica técnica.",
    recordsCount: 15420,
  },
  {
    id: "educacion_latam",
    folder: "EducacionSuperiorLatam",
    name: "EDUCACIÓN SUPERIOR LATAM",
    fullName: "Benchmarking de Sistemas Universitarios en América Latina",
    category: "Frente Educación",
    categoryColor: "border-blue-600",
    periodicity: "Corte Anual",
    description: "Estadísticas y anuarios universitarios de Argentina, Brasil, Chile, México, Perú y Uruguay.",
    recordsCount: 654000,
  },
  {
    id: "ole",
    folder: "OLE",
    name: "OLE - OBSERVATORIO LABORAL",
    fullName: "Observatorio Laboral para la Educación (Graduados e Inserción)",
    category: "Frente Educación",
    categoryColor: "border-blue-600",
    periodicity: "Corte Anual",
    description: "Seguimiento a la vinculación formal de graduados de educación superior, tasas de cotización e ingreso base.",
    recordsCount: 490000,
  },

  // ==========================================
  // 2. Categoría: Pink (7 fuentes)
  // ==========================================
  {
    id: "idic",
    folder: "IDIC",
    name: "IDIC",
    fullName: "Índice Departamental de Innovación para Colombia",
    category: "Frente Territorio",
    categoryColor: "border-pink-500",
    periodicity: "Corte Anual",
    description: "Capacidades, insumos y resultados del sistema de ciencia, tecnología e innovación departamental.",
    recordsCount: 12400,
  },
  {
    id: "idc",
    folder: "IDC",
    name: "IDC",
    fullName: "Índice Departamental de Competitividad",
    category: "Frente Territorio",
    categoryColor: "border-pink-500",
    periodicity: "Corte Anual (2019-2026)",
    description: "Métricas de competitividad subnacional, educación superior, innovación y dinamismo empresarial.",
    recordsCount: 85200,
  },
  {
    id: "rues",
    folder: "RUES",
    name: "RUES - CONFECÁMARAS",
    fullName: "Registro Único Empresarial y Social de las Cámaras de Comercio",
    category: "Frente Territorio",
    categoryColor: "border-pink-500",
    periodicity: "Corte Mensual / Trimestral",
    description: "Empresas activas, creación y disolución de sociedades, tejido empresarial territorial y formalidad económica.",
    recordsCount: 1850000,
    datosPersonales: true,
  },
  {
    id: "dane",
    folder: "DANE",
    name: "DANE",
    fullName: "Departamento Administrativo Nacional de Estadística (Arancelería, Censo, GEIH, Micronegocios, PIB y Pobreza)",
    category: "Frente Territorio",
    categoryColor: "border-pink-500",
    periodicity: "Corte Mensual / Trimestral / Anual",
    description: "Consolidado DANE de 6 fuentes: Arancelería, Censo Poblacional, GEIH, Micronegocios, PIB Departamental y Pobreza.",
    recordsCount: 50893494,
    datosPersonales: true,
    subSourcesConfig: [
      { id: "dane_aranceleria", subFolder: "ARANCELERIA", name: "Arancelería", description: "Estadísticas arancelarias y comercio exterior." },
      { id: "dane_censo", subFolder: "CENSO", name: "Censo Poblacional", description: "Censo Nacional de Población y Vivienda (CNPV) y proyecciones." },
      { id: "dane_geih", subFolder: "GEIH", name: "GEIH", description: "Gran Encuesta Integrada de Hogares y mercado laboral." },
      { id: "dane_micronegocios", subFolder: "MICRONEGOCIOS", name: "Micronegocios", description: "Encuesta de Micronegocios (EMICRON) y economía popular." },
      { id: "dane_pib", subFolder: "PIB", name: "PIB Departamental", description: "Cuentas nacionales y Producto Interno Bruto subnacional." },
      { id: "dane_pobreza", subFolder: "POBREZA", name: "Pobreza y Condiciones de Vida", description: "Pobreza monetaria, Gini y Pobreza Multidimensional (IPM)." },
    ],
  },
  {
    id: "dian",
    folder: "DIAN",
    name: "DIAN",
    fullName: "Dirección de Impuestos y Aduanas Nacionales",
    category: "Frente Territorio",
    categoryColor: "border-pink-500",
    periodicity: "Corte Mensual / Anual",
    description: "Recaudo tributario municipal y departamental, operaciones aduaneras, balanza comercial y formalización tributaria.",
    recordsCount: 520000,
  },
  {
    id: "estadisticas_vitales",
    folder: "Estadísticas Vitales",
    name: "ESTADÍSTICAS VITALES",
    fullName: "DANE - Estadísticas Vitales (Nacimientos y Defunciones)",
    category: "Frente Territorio",
    categoryColor: "border-pink-500",
    periodicity: "Corte Anual",
    description: "Dinámica demográfica, tasas de natalidad, fecundidad y proyecciones de cohorte de población infantil y juvenil.",
    recordsCount: 890000,
  },
  {
    id: "geoportal_dane",
    folder: "GeoportalDANE",
    name: "GEOPORTAL DANE",
    fullName: "DANE - Infraestructura de Datos Espaciales y Cartografía Geoestadística",
    category: "Frente Territorio",
    categoryColor: "border-pink-500",
    periodicity: "Corte Anual",
    description: "Cartografía censal, límites político-administrativos, manzanas urbanas y distribución espacial de la población.",
    recordsCount: 112000,
  },

  // ==========================================
  // 3. Categoría: Green (6 fuentes)
  // ==========================================
  {
    id: "secop",
    folder: "SECOP",
    name: "SECOP - CONTRATACIÓN PÚBLICA",
    fullName: "Sistema Electrónico de Contratación Pública (Colombia Compra Eficiente)",
    category: "Frente Innovación",
    categoryColor: "border-emerald-500",
    periodicity: "Diario / Tiempo Real",
    description: "Licitaciones estatales, convenios interinstitucionales y contratación pública de entidades territoriales.",
    recordsCount: 154000,
  },
  {
    id: "mintic",
    folder: "MINTIC",
    name: "MINTIC",
    fullName: "Ministerio de Tecnologías de la Información y las Comunicaciones",
    category: "Frente Innovación",
    categoryColor: "border-emerald-500",
    periodicity: "Corte Trimestral",
    description: "Accesos a internet fijo municipal, penetración tecnológica y viabilidad de modalidad virtual.",
    recordsCount: 973335,
  },
  {
    id: "patentes_sic",
    folder: "PATENTES_SIC",
    name: "PATENTES - SIC",
    fullName: "Superintendencia de Industria y Comercio (Propiedad Industrial)",
    category: "Frente Innovación",
    categoryColor: "border-emerald-500",
    periodicity: "Corte Trimestral / Anual",
    description: "Solicitudes y concesiones de patentes de invención, modelos de utilidad y registro de marcas por departamento.",
    recordsCount: 16500,
  },
  {
    id: "sgr",
    folder: "SGR",
    name: "SGR - REGALÍAS",
    fullName: "Sistema General de Regalías (Departamento Nacional de Planeación)",
    category: "Frente Innovación",
    categoryColor: "border-emerald-500",
    periodicity: "Corte Trimestral",
    description: "Proyectos de inversión regional aprobados, asignación presupuestal y regalías territoriales para infraestructura y educación.",
    recordsCount: 48900,
  },
  {
    id: "minciencias",
    folder: "MINCIENCIAS",
    name: "MINCIENCIAS",
    fullName: "Ministerio de Ciencia, Tecnología e Innovación",
    category: "Frente Innovación",
    categoryColor: "border-emerald-500",
    periodicity: "Convocatorias Anuales",
    description: "Reconocimiento y clasificación de grupos de investigación, investigadores y escalafón científico.",
    recordsCount: 9570,
  },
  {
    id: "convocatorias",
    folder: "CONVOCATORIAS",
    name: "CONVOCATORIAS",
    fullName: "Convocatorias Públicas, Ciencia, Tecnología e Innovación",
    category: "Frente Innovación",
    categoryColor: "border-emerald-500",
    periodicity: "Por Convocatoria",
    description: "Seguimiento a convocatorias públicas de financiamiento, investigación, innovación y desarrollo territorial.",
    recordsCount: 0,
  },

  // ==========================================
  // 4. Categoría: Red (Planeación y Desarrollo Territorial)
  // ==========================================
  {
    id: "terridata",
    folder: "TerriData",
    name: "TERRIDATA - DNP",
    fullName: "Sistema de Estadísticas Territoriales del DNP",
    category: "Frente Territorio",
    categoryColor: "border-pink-500",
    periodicity: "Corte Semestral / Anual",
    description: "Fichas territoriales comparadas, finanzas públicas, cobertura educativa y calidad de vida municipal.",
    recordsCount: 98000,
  },
  {
    id: "planes_desarrollo",
    folder: "PlanesDesarrollo",
    name: "PLANES DE DESARROLLO",
    fullName: "Planes de Desarrollo Departamentales y Municipales de Colombia",
    category: "Frente Territorio",
    categoryColor: "border-pink-500",
    periodicity: "Periodo Cuatrienal",
    description: "Documentos e instrumentos estratégicos de desarrollo regional para pertinencia académica institucional.",
    recordsCount: 2410,
  },

  // ==========================================
  // 5. Categoría: Orange (Empleo, Talento y Tendencias)
  // ==========================================
  {
    id: "servicio_empleo",
    folder: "ServicioEmpleo",
    name: "SERVICIO PÚBLICO DE EMPLEO",
    fullName: "Unidad Administrativa Especial del Servicio Público de Empleo (SPE)",
    category: "Frente Empleo",
    categoryColor: "border-orange-500",
    periodicity: "Corte Mensual",
    description: "Vacantes laborales registradas, demanda de ocupaciones, perfiles requeridos y brechas de capital humano.",
    recordsCount: 420000,
  },
  {
    id: "simo",
    folder: "SIMO",
    name: "SIMO - CNSC",
    fullName: "Sistema de Apoyo para la Igualdad, el Mérito y la Oportunidad (CNSC)",
    category: "Frente Empleo",
    categoryColor: "border-orange-500",
    periodicity: "Por Convocatoria",
    description: "Oferta de empleo público de carrera administrativa, perfiles requeridos por entidades territoriales y requisitos.",
    recordsCount: 31000,
  },
  // Oculta temporalmente por solicitud del equipo
  // {
  //   id: "google_trends",
  //   folder: "Google Trends",
  //   name: "GOOGLE TRENDS",
  //   fullName: "Google Trends - Análisis de Tendencias de Búsqueda Vocacional",
  //   category: "Orange",
  //   categoryColor: "border-orange-500",
  //   periodicity: "Monitoreo Continuo",
  //   description: "Índices de interés de búsqueda y demanda digital de programas académicos, carreras universitarias y habilidades.",
  //   recordsCount: 350000,
  // },

  // ==========================================
  // 6. Categoría: Sky Blue (Salud y Turismo)
  // ==========================================
  {
    id: "reps",
    folder: "REPS",
    name: "REPS - SALUD",
    fullName: "Registro Especial de Prestadores de Servicios de Salud (Minsalud)",
    category: "Frente Servicios",
    categoryColor: "border-sky-400",
    periodicity: "Corte Diario",
    description: "Prestadores de salud habilitados, sedes, capacidad instalada y demanda de talento en ciencias de la salud.",
    recordsCount: 78000,
  },
  {
    id: "rnt",
    folder: "Registro Nacional Turismo",
    name: "REGISTRO NACIONAL DE TURISMO",
    fullName: "Ministerio de Comercio, Industria y Turismo (RNT)",
    category: "Frente Servicios",
    categoryColor: "border-sky-400",
    periodicity: "Corte Mensual",
    description: "Prestadores de servicios turísticos activos, agencias, hospedajes y dinamismo comercial territorial.",
    recordsCount: 68400,
  },
];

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
      if (entry.name.startsWith(".") || entry.name.toLowerCase() === "desktop.ini" || entry.name.toLowerCase() === "thumbs.db") {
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

  const resultSources: DataSource[] = [];

  for (const src of TARGET_SOURCES) {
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
        productos = productos.map((pr) => {
          if (pr.estado === "sin_descarga" && !pr.corte_descargado) {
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
