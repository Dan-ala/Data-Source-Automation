import fs from "fs";
import path from "path";

export type FrenteCategory =
  | "Frente Educación"
  | "Frente Territorio"
  | "Frente Innovación"
  | "Frente Empleo"
  | "Frente Servicios";

export const FRENTE_COLOR_MAP: Record<FrenteCategory, string> = {
  "Frente Educación": "border-blue-600",
  "Frente Territorio": "border-pink-500",
  "Frente Innovación": "border-emerald-500",
  "Frente Empleo": "border-orange-500",
  "Frente Servicios": "border-sky-400",
};

export const FRENTE_SLUG_MAP: Record<FrenteCategory, string> = {
  "Frente Educación": "educacion",
  "Frente Territorio": "territorio",
  "Frente Innovación": "innovacion",
  "Frente Empleo": "empleo",
  "Frente Servicios": "servicios",
};

export interface CustomSourceDefinition {
  id: string;
  folder: string;
  name: string;
  fullName: string;
  category: FrenteCategory;
  periodicity: string;
  description: string;
  datosPersonales?: boolean;
  csvOnlyZip?: boolean;
  strategy: "manual" | "socrata" | "python_cli";
  catalogKey?: string;
  extractorFolder?: string;
  pythonEnv?: "system" | "backend_venv" | "ole_venv" | "conv_venv";
  checkTimeoutMs?: number;
  syncTimeoutMs?: number;
}

export interface CliContext {
  basePath: string;
  archivosDir?: string;
  metaDir: string;
}

export type ExtractionConfig =
  | {
      strategy: "socrata";
      catalogKey: string;
      timeoutMs?: number;
      checkTimeoutMs?: number;
      syncTimeoutMs?: number;
    }
  | {
      strategy: "python_cli";
      /** Segmentos relativos desde process.cwd(), ej. ["extractores", "reps"] */
      cwdSegments: string[];
      pythonEnv: "system" | "backend_venv" | "ole_venv" | "conv_venv";
      checkTimeoutMs: number;
      syncTimeoutMs: number;
      buildArgs: (ctx: CliContext, isCheck: boolean) => string[];
    }
  | {
      strategy: "manual";
    };

export interface SubSourceRegistryEntry {
  id: string;
  subFolder: string;
  name: string;
  description: string;
  /** Ruta relativa en LANDING_BASE_EXTERNA y TRAZABILIDAD_DSA: <frente>/<fuente>/<subfuente> */
  landingRelPath: string;
  csvOnlyZip?: boolean;
  extraction: ExtractionConfig;
}

export interface SourceRegistryEntry {
  id: string;
  folder: string;
  subFolder?: string;
  name: string;
  fullName: string;
  category: FrenteCategory;
  categoryColor: string;
  periodicity: string;
  description: string;
  recordsCount: number;
  datosPersonales?: boolean;
  landingRelPath: string;
  csvOnlyZip?: boolean;
  extraction: ExtractionConfig;
  subSourcesConfig?: SubSourceRegistryEntry[];
}

function buildDabStrategy(catalogKey: string): ExtractionConfig {
  return { strategy: "socrata", catalogKey, checkTimeoutMs: 180000, syncTimeoutMs: 900000 };
}

function buildDaneStrategy(subKey: string): ExtractionConfig {
  return {
    strategy: "python_cli",
    cwdSegments: ["extractores", "dane"],
    pythonEnv: "backend_venv",
    checkTimeoutMs: 180000,
    syncTimeoutMs: 600000,
    buildArgs: (ctx, isCheck) => {
      const args = ["main.py", "--subfuente", subKey];
      if (isCheck) args.push("--verificar");
      args.push("--fuentes-base", ctx.basePath);
      if (ctx.archivosDir) args.push("--archivos-dir", ctx.archivosDir, "--meta-dir", ctx.metaDir);
      return args;
    },
  };
}

function buildStandardExtractorStrategy(
  cwdSegments: string[],
  pythonEnv: "system" | "conv_venv",
  checkTimeoutMs: number,
  syncTimeoutMs: number
): ExtractionConfig {
  return {
    strategy: "python_cli",
    cwdSegments,
    pythonEnv,
    checkTimeoutMs,
    syncTimeoutMs,
    buildArgs: (ctx, isCheck) => {
      const args = ["main.py"];
      if (isCheck) args.push("--verificar");
      args.push("--fuentes-base", ctx.basePath);
      if (ctx.archivosDir) args.push("--archivos-dir", ctx.archivosDir, "--meta-dir", ctx.metaDir);
      return args;
    },
  };
}

/**
 * Registro único de fuentes DSA CADIT UNIMINUTO.
 * Centraliza catálogo UI, rutas espejo (Landing Zone + Trazabilidad) y estrategia de extracción.
 */
export const SOURCES_REGISTRY: SourceRegistryEntry[] = [
  // ==========================================
  // 1. Frente Educación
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
    landingRelPath: path.join("educacion", "sineb", "sineb"),
    extraction: buildDabStrategy("SINEB"),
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
    landingRelPath: path.join("educacion", "snies", "spadies"),
    extraction: { strategy: "manual" },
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
    landingRelPath: path.join("educacion", "snies", "snies"),
    extraction: { strategy: "manual" },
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
    landingRelPath: path.join("educacion", "icetex", "icetex"),
    extraction: buildDabStrategy("ICETEX"),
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
    landingRelPath: path.join("educacion", "icfes", "saber_pro"),
    extraction: { strategy: "manual" },
    subSourcesConfig: [
      {
        id: "saber_pro",
        subFolder: "Saber_Pro",
        name: "Saber Pro",
        description: "Competencias genéricas y específicas de educación superior.",
        landingRelPath: path.join("educacion", "icfes", "saber_pro"),
        csvOnlyZip: true,
        extraction: { strategy: "manual" },
      },
      {
        id: "saber_11",
        subFolder: "Saber_11",
        name: "Saber 11",
        description: "Examen de Estado de la Educación Media para perfilamiento de ingreso.",
        landingRelPath: path.join("educacion", "icfes", "saber_11"),
        csvOnlyZip: true,
        extraction: { strategy: "manual" },
      },
      {
        id: "saber_tyt",
        subFolder: "Saber_TyT",
        name: "Saber TyT",
        description: "Evaluación de la educación técnica profesional y tecnológica.",
        landingRelPath: path.join("educacion", "icfes", "saber_tyt"),
        csvOnlyZip: true,
        extraction: { strategy: "manual" },
      },
      {
        id: "pre_saber",
        subFolder: "Pre_Saber",
        name: "Pre Saber",
        description: "Pruebas de ensayo y diagnóstico vocacional para grados 10° y 11°.",
        landingRelPath: path.join("educacion", "icfes", "pre_saber"),
        csvOnlyZip: true,
        extraction: { strategy: "manual" },
      },
      {
        id: "saber_3_5_9",
        subFolder: "Saber_3_5_y_9",
        name: "Saber 3°, 5° y 9°",
        description: "Evaluación de competencias básicas en educación básica.",
        landingRelPath: path.join("educacion", "icfes", "saber_3_5_y_9"),
        csvOnlyZip: true,
        extraction: { strategy: "manual" },
      },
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
    landingRelPath: path.join("educacion", "sena", "sena"),
    extraction: buildDabStrategy("SENA"),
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
    landingRelPath: path.join("educacion", "latam", "latam"),
    extraction: buildDabStrategy("LATAM"),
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
    landingRelPath: path.join("educacion", "ole", "ole"),
    extraction: {
      strategy: "python_cli",
      cwdSegments: ["extractores", "ole"],
      pythonEnv: "ole_venv",
      checkTimeoutMs: 180000,
      syncTimeoutMs: 180000,
      buildArgs: (ctx, isCheck) => {
        const outDir = ctx.archivosDir || path.join(ctx.basePath, "OLE", "Archivos");
        return isCheck
          ? ["main.py", "--verificar", "--output-dir", outDir, "--meta-dir", ctx.metaDir]
          : ["main.py", "--cli", "--departamento", "Colombia", "--output-dir", outDir, "--meta-dir", ctx.metaDir];
      },
    },
  },

  // ==========================================
  // 2. Frente Territorio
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
    landingRelPath: path.join("territorio", "idic", "idic"),
    extraction: { strategy: "manual" },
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
    landingRelPath: path.join("territorio", "idc", "idc"),
    extraction: { strategy: "manual" },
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
    landingRelPath: path.join("territorio", "rues", "rues"),
    extraction: buildDabStrategy("RUES"),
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
    landingRelPath: path.join("territorio", "dane", "dane"),
    extraction: { strategy: "manual" },
    subSourcesConfig: [
      {
        id: "dane_aranceleria",
        subFolder: "ARANCELERIA",
        name: "Arancelería",
        description: "Estadísticas arancelarias y comercio exterior.",
        landingRelPath: path.join("territorio", "dane", "aranceleria"),
        extraction: buildDaneStrategy("aranceleria"),
      },
      {
        id: "dane_censo",
        subFolder: "CENSO",
        name: "Censo Poblacional",
        description: "Censo Nacional de Población y Vivienda (CNPV) y proyecciones.",
        landingRelPath: path.join("territorio", "dane", "censo"),
        csvOnlyZip: true,
        extraction: { strategy: "manual" },
      },
      {
        id: "dane_geih",
        subFolder: "GEIH",
        name: "GEIH",
        description: "Gran Encuesta Integrada de Hogares y mercado laboral.",
        landingRelPath: path.join("territorio", "dane", "geih"),
        csvOnlyZip: true,
        extraction: buildDaneStrategy("geih"),
      },
      {
        id: "dane_micronegocios",
        subFolder: "MICRONEGOCIOS",
        name: "Micronegocios",
        description: "Encuesta de Micronegocios (EMICRON) y economía popular.",
        landingRelPath: path.join("territorio", "dane", "micronegocios"),
        csvOnlyZip: true,
        extraction: buildDaneStrategy("micronegocios"),
      },
      {
        id: "dane_pib",
        subFolder: "PIB",
        name: "PIB Departamental",
        description: "Cuentas nacionales y Producto Interno Bruto subnacional.",
        landingRelPath: path.join("territorio", "dane", "pib"),
        extraction: buildDaneStrategy("pib"),
      },
      {
        id: "dane_pobreza",
        subFolder: "POBREZA",
        name: "Pobreza y Condiciones de Vida",
        description: "Pobreza monetaria, Gini y Pobreza Multidimensional (IPM).",
        landingRelPath: path.join("territorio", "dane", "pobreza"),
        csvOnlyZip: true,
        extraction: buildDaneStrategy("pobreza"),
      },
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
    landingRelPath: path.join("territorio", "dian", "dian"),
    extraction: { strategy: "manual" },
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
    landingRelPath: path.join("territorio", "estadisticas_vitales", "estadisticas_vitales"),
    csvOnlyZip: true,
    extraction: { strategy: "manual" },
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
    landingRelPath: path.join("territorio", "geoportal_dane", "geoportal_dane"),
    extraction: { strategy: "manual" },
  },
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
    landingRelPath: path.join("territorio", "terridata", "terridata"),
    extraction: buildStandardExtractorStrategy(["extractores", "terridata"], "system", 60000, 600000),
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
    landingRelPath: path.join("territorio", "planes_desarrollo", "planes_desarrollo"),
    extraction: buildDabStrategy("PLANESDESARROLLO"),
  },

  // ==========================================
  // 3. Frente Innovación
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
    landingRelPath: path.join("innovacion", "secop", "secop"),
    extraction: { strategy: "manual" },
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
    landingRelPath: path.join("innovacion", "mintic", "mintic"),
    extraction: buildDabStrategy("MINTIC"),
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
    landingRelPath: path.join("innovacion", "patentes", "patentes"),
    extraction: buildDabStrategy("PATENTES_SIC"),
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
    landingRelPath: path.join("innovacion", "sgr", "sgr"),
    extraction: { strategy: "manual" },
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
    landingRelPath: path.join("innovacion", "minciencias", "minciencias"),
    extraction: { strategy: "manual" },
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
    landingRelPath: path.join("innovacion", "convocatorias", "convocatorias"),
    extraction: buildStandardExtractorStrategy(["extractores", "convocatorias"], "conv_venv", 120000, 300000),
  },

  // ==========================================
  // 4. Frente Empleo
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
    landingRelPath: path.join("empleo", "servicio_empleo", "servicio_empleo"),
    extraction: { strategy: "manual" },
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
    landingRelPath: path.join("empleo", "simo", "simo"),
    extraction: { strategy: "manual" },
  },

  // ==========================================
  // 5. Frente Servicios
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
    landingRelPath: path.join("servicios", "reps", "reps"),
    extraction: buildStandardExtractorStrategy(["extractores", "reps"], "system", 360000, 1200000),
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
    landingRelPath: path.join("servicios", "registro_nacional_turismo", "registro_nacional_turismo"),
    extraction: buildDabStrategy("TURISMO"),
  },
];

// Rutas heredadas adicionales sin tarjeta propia en UI (ej. acreditación SNIES)
const EXTRA_LANDING_PATHS: Record<string, string> = {
  snies_acreditacion: path.join("educacion", "snies", "acreditacion"),
};

export type ResolvedRegistryItem = {
  id: string;
  label: string;
  folderName: string;
  landingRelPath: string;
  csvOnlyZip: boolean;
  extraction: ExtractionConfig;
};

const CUSTOM_SOURCES_FILE = path.join(process.cwd(), "config", "custom-sources.json");

function toSourceRegistryEntry(def: CustomSourceDefinition): SourceRegistryEntry {
  const frenteSlug = FRENTE_SLUG_MAP[def.category] || "territorio";
  const safeSlug = def.id.toLowerCase().replace(/[^a-z0-9_]+/g, "_");
  const landingRelPath = path.join(frenteSlug, safeSlug, safeSlug);

  let extraction: ExtractionConfig = { strategy: "manual" };
  if (def.strategy === "socrata" && def.catalogKey) {
    extraction = buildDabStrategy(def.catalogKey.trim().toUpperCase());
  } else if (def.strategy === "python_cli" && def.extractorFolder) {
    const cleanFolder = def.extractorFolder.replace(/[^a-zA-Z0-9_-]/g, "");
    extraction = buildStandardExtractorStrategy(
      ["extractores", cleanFolder],
      def.pythonEnv === "conv_venv" ? "conv_venv" : "system",
      def.checkTimeoutMs || 180000,
      def.syncTimeoutMs || 600000
    );
  }

  return {
    id: safeSlug,
    folder: def.folder,
    name: def.name,
    fullName: def.fullName,
    category: def.category,
    categoryColor: FRENTE_COLOR_MAP[def.category] || "border-blue-600",
    periodicity: def.periodicity,
    description: def.description,
    recordsCount: 0,
    datosPersonales: Boolean(def.datosPersonales),
    landingRelPath,
    csvOnlyZip: Boolean(def.csvOnlyZip),
    extraction,
  };
}

export function loadCustomSources(): CustomSourceDefinition[] {
  try {
    if (!fs.existsSync(CUSTOM_SOURCES_FILE)) return [];
    const raw = fs.readFileSync(CUSTOM_SOURCES_FILE, "utf-8");
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function getSourcesRegistry(): SourceRegistryEntry[] {
  const custom = loadCustomSources().map(toSourceRegistryEntry);
  return [...SOURCES_REGISTRY, ...custom];
}

function buildRegistryIndex(): Map<string, ResolvedRegistryItem> {
  const index = new Map<string, ResolvedRegistryItem>();
  for (const src of getSourcesRegistry()) {
    const folderName = src.subFolder ? `${src.folder}/${src.subFolder}` : src.folder;
    index.set(src.id.toLowerCase(), {
      id: src.id,
      label: src.name,
      folderName,
      landingRelPath: src.landingRelPath,
      csvOnlyZip: Boolean(src.csvOnlyZip),
      extraction: src.extraction,
    });

    for (const sub of src.subSourcesConfig || []) {
      index.set(sub.id.toLowerCase(), {
        id: sub.id,
        label: `${src.name} · ${sub.name}`,
        folderName: `${src.folder}/${sub.subFolder}`,
        landingRelPath: sub.landingRelPath,
        csvOnlyZip: Boolean(sub.csvOnlyZip),
        extraction: sub.extraction,
      });
    }
  }
  return index;
}

export function getRegistryEntry(sourceId: string): ResolvedRegistryItem | undefined {
  return buildRegistryIndex().get(sourceId.toLowerCase());
}

export function saveCustomSource(def: CustomSourceDefinition): SourceRegistryEntry {
  const index = buildRegistryIndex();
  const safeId = def.id.toLowerCase().replace(/[^a-z0-9_]+/g, "_");
  if (!safeId || index.has(safeId)) {
    throw new Error(`El identificador "${safeId}" ya existe o es inválido.`);
  }

  const normalized: CustomSourceDefinition = {
    ...def,
    id: safeId,
    folder: def.folder.trim() || safeId.toUpperCase(),
    name: def.name.trim(),
    fullName: def.fullName.trim(),
    periodicity: def.periodicity.trim() || "Corte Anual",
    description: def.description.trim(),
  };

  const existing = loadCustomSources();
  const dir = path.dirname(CUSTOM_SOURCES_FILE);
  if (!fs.existsSync(dir)) {
    fs.mkdirSync(dir, { recursive: true });
  }
  fs.writeFileSync(CUSTOM_SOURCES_FILE, JSON.stringify([...existing, normalized], null, 2), "utf-8");
  return toSourceRegistryEntry(normalized);
}

export function getLandingDataMap(): Record<string, string> {
  const map: Record<string, string> = { ...EXTRA_LANDING_PATHS };
  for (const [id, item] of Array.from(buildRegistryIndex().entries())) {
    map[id] = item.landingRelPath;
  }
  return map;
}

export function getSourceFolderMap(): Record<string, string> {
  const map: Record<string, string> = {};
  for (const [id, item] of Array.from(buildRegistryIndex().entries())) {
    map[id] = item.folderName;
  }
  return map;
}

export function getCsvOnlyZipSources(): Set<string> {
  const set = new Set<string>();
  for (const [id, item] of Array.from(buildRegistryIndex().entries())) {
    if (item.csvOnlyZip) set.add(id);
  }
  return set;
}
