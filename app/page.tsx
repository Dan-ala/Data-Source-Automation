"use client";

import React, { useState, useEffect } from "react";
import { DataSource, DocType, ImpactMetrics } from "@/types/source";
import { SourceCard } from "@/components/SourceCard";
import { MobileSourceAccordion } from "@/components/MobileSourceAccordion";
import { DocumentModal } from "@/components/DocumentModal";
import { SubSourcesModal } from "@/components/SubSourcesModal";
import { SyncConfirmModal, SyncConfirmData } from "@/components/SyncConfirmModal";
import { AddSourceModal } from "@/components/AddSourceModal";
import {
  CheckCircle2,
  AlertTriangle,
  Clock,
  Search,
  Filter,
  Layers,
  Sparkles,
  RefreshCw,
  FolderSync,
  Info,
  Loader2,
  ListFilter,
  Plus,
  Bell,
  BellRing,
  X,
} from "lucide-react";

interface CategoryMeta {
  key: string;
  name: string;
  semanticTitle: string;
  borderColor: string;
  badgeBg: string;
  badgeText: string;
  badgeBorder: string;
  dotColor: string;
  accentBg: string;
  description: string;
}

// Metadatos visuales de las 6 categorías definidas por OEDE - CADIT
const CATEGORY_CONFIG: CategoryMeta[] = [
  {
    key: "Frente Educación",
    name: "Frente Educación",
    semanticTitle: "Educación & Trayectoria",
    borderColor: "border-blue-600",
    badgeBg: "bg-blue-50",
    badgeText: "text-blue-700",
    badgeBorder: "border-blue-200",
    dotColor: "bg-blue-600",
    accentBg: "bg-blue-600/5",
    description: "SINEB, SPADIES, SNIES, ICETEX, ICFES, SENA, LATAM y OLE.",
  },
  {
    key: "Frente Territorio",
    name: "Frente Territorio",
    semanticTitle: "Competitividad, Economía & Territorio",
    borderColor: "border-pink-500",
    badgeBg: "bg-pink-50",
    badgeText: "text-pink-700",
    badgeBorder: "border-pink-200",
    dotColor: "bg-pink-500",
    accentBg: "bg-pink-500/5",
    description: "IDIC, IDC, RUES, DANE (6 fuentes), DIAN, Estadísticas Vitales, Geoportal, TerriData DNP y Planes de Desarrollo.",
  },
  {
    key: "Frente Innovación",
    name: "Frente Innovación",
    semanticTitle: "Ciencia, Contratación & TIC",
    borderColor: "border-emerald-500",
    badgeBg: "bg-emerald-50",
    badgeText: "text-emerald-700",
    badgeBorder: "border-emerald-200",
    dotColor: "bg-emerald-500",
    accentBg: "bg-emerald-500/5",
    description: "SECOP, MINTIC, Patentes SIC, SGR, Minciencias y Convocatorias.",
  },
  {
    key: "Frente Empleo",
    name: "Frente Empleo",
    semanticTitle: "Empleo & Mercado Laboral",
    borderColor: "border-orange-500",
    badgeBg: "bg-orange-50",
    badgeText: "text-orange-700",
    badgeBorder: "border-orange-200",
    dotColor: "bg-orange-500",
    accentBg: "bg-orange-500/5",
    description: "Servicio Público de Empleo y SIMO CNSC.",
  },
  {
    key: "Frente Servicios",
    name: "Frente Servicios",
    semanticTitle: "Salud & Turismo",
    borderColor: "border-sky-400",
    badgeBg: "bg-sky-50",
    badgeText: "text-sky-700",
    badgeBorder: "border-sky-200",
    dotColor: "bg-sky-400",
    accentBg: "bg-sky-400/5",
    description: "Prestadores de servicios de salud habilitados REPS y Registro Nacional de Turismo.",
  },
];

// Fuentes institucionales organizadas en las 6 categorías oficiales
const FALLBACK_SOURCES: DataSource[] = [
  // ==========================================
  // 1. Blue (8 fuentes)
  // ==========================================
  {
    id: "sineb",
    name: "SINEB",
    fullName: "Sistema Nacional de Información de Educación Básica y Media",
    category: "Frente Educación",
    categoryColor: "border-blue-600",
    status: "Al día",
    lastUpdated: "2026-10-25 09:30",
    periodicity: "Corte Anual",
    description: "Matrícula escolar, deserción escolar, transición a educación superior y caracterización estudiantil.",
    recordsCount: 182300,
    filesCount: 53,
    subPath: "SINEB",
  },
  {
    id: "spadies",
    name: "SPADIES",
    fullName: "Sistema para la Prevención de la Deserción en la Educación Superior",
    category: "Frente Educación",
    categoryColor: "border-blue-600",
    status: "Al día",
    lastUpdated: "2026-10-21 16:44",
    periodicity: "Corte Semestral / Anual",
    description: "Tasas de deserción y retención estudiantil por cohorte, determinantes socioeconómicos e institucionales.",
    recordsCount: 1347000,
    filesCount: 1366,
    subPath: "SNIES/SPADIES",
  },
  {
    id: "snies",
    name: "SNIES",
    fullName: "Sistema Nacional de Información de la Educación Superior y CNA (Acreditación)",
    category: "Frente Educación",
    categoryColor: "border-blue-600",
    status: "Al día",
    lastUpdated: "2026-10-26 09:57",
    periodicity: "Corte Anual / Resoluciones",
    description: "Estadísticas de matrícula, oferta de programas aprobados, graduados, indicadores institucionales y acreditación de alta calidad CNA.",
    recordsCount: 352400,
    filesCount: 80,
    subPath: "SNIES/SNIES",
  },
  {
    id: "icetex",
    name: "ICETEX",
    fullName: "Instituto Colombiano de Crédito Educativo y Estudios Técnicos en el Exterior",
    category: "Frente Educación",
    categoryColor: "border-blue-600",
    status: "Al día",
    lastUpdated: "2026-10-28 14:11",
    periodicity: "Corte Semestral / Anual",
    description: "Ingesta y consolidación de créditos activos, condonaciones y cartera estudiantil.",
    recordsCount: 42890,
    filesCount: 7,
    subPath: "ICETEX",
  },
  {
    id: "icfes",
    name: "ICFES",
    fullName: "Instituto Colombiano para la Evaluación de la Educación (Saber Pro, Saber 11, TyT, Pre Saber y 3° 5° y 9°)",
    category: "Frente Educación",
    categoryColor: "border-blue-600",
    status: "Al día",
    lastUpdated: "2026-10-22 12:34",
    periodicity: "Corte Semestral / Anual",
    description: "Resultados consolidados de pruebas de Estado: Saber Pro, Saber 11, Saber TyT, Pre Saber y Saber 3°, 5° y 9°.",
    recordsCount: 1027400,
    filesCount: 539,
    subPath: "ICFES",
    subSources: [
      { id: "saber_pro", name: "Saber Pro", description: "Competencias genéricas y específicas de educación superior.", subPath: "ICFES/Saber_Pro", status: "Al día", lastUpdated: "2026-10-22 12:34", filesCount: 52 },
      { id: "saber_11", name: "Saber 11", description: "Examen de Estado de la Educación Media para perfilamiento de ingreso.", subPath: "ICFES/Saber_11", status: "Al día", lastUpdated: "2026-10-22 11:38", filesCount: 55 },
      { id: "saber_tyt", name: "Saber TyT", description: "Evaluación de la educación técnica profesional y tecnológica.", subPath: "ICFES/Saber_TyT", status: "Al día", lastUpdated: "2026-10-22 10:55", filesCount: 21 },
      { id: "pre_saber", name: "Pre Saber", description: "Pruebas de ensayo y diagnóstico vocacional para grados 10° y 11°.", subPath: "ICFES/Pre_Saber", status: "Al día", lastUpdated: "2026-10-22 11:04", filesCount: 20 },
      { id: "saber_3_5_9", name: "Saber 3°, 5° y 9°", description: "Evaluación de competencias básicas en educación básica.", subPath: "ICFES/Saber_3_5_y_9", status: "Al día", lastUpdated: "2026-10-22 11:00", filesCount: 391 },
    ],
  },
  {
    id: "sena",
    name: "SENA",
    fullName: "Servicio Nacional de Aprendizaje",
    category: "Frente Educación",
    categoryColor: "border-blue-600",
    status: "Al día",
    lastUpdated: "2026-10-26 15:58",
    periodicity: "Corte Semestral",
    description: "Georreferenciación de centros de formación y programación de oferta académica técnica.",
    recordsCount: 15420,
    filesCount: 6,
    subPath: "SENA",
  },
  {
    id: "educacion_latam",
    name: "EDUCACIÓN SUPERIOR LATAM",
    fullName: "Benchmarking de Sistemas Universitarios en América Latina",
    category: "Frente Educación",
    categoryColor: "border-blue-600",
    status: "Al día",
    lastUpdated: "2026-10-28 13:56",
    periodicity: "Corte Anual",
    description: "Estadísticas y anuarios universitarios de Argentina, Brasil, Chile, México, Perú y Uruguay.",
    recordsCount: 654000,
    filesCount: 613,
    subPath: "EducacionSuperiorLatam",
  },
  {
    id: "ole",
    name: "OLE - OBSERVATORIO LABORAL",
    fullName: "Observatorio Laboral para la Educación (Graduados e Inserción)",
    category: "Frente Educación",
    categoryColor: "border-blue-600",
    status: "Al día",
    lastUpdated: "2026-10-20 14:49",
    periodicity: "Corte Anual",
    description: "Seguimiento a la vinculación formal de graduados de educación superior, tasas de cotización e ingreso base.",
    recordsCount: 490000,
    filesCount: 4,
    subPath: "OLE",
  },

  // ==========================================
  // 2. Pink (7 fuentes)
  // ==========================================
  {
    id: "idic",
    name: "IDIC",
    fullName: "Índice Departamental de Innovación para Colombia",
    category: "Frente Territorio",
    categoryColor: "border-pink-500",
    status: "Al día",
    lastUpdated: "2026-10-26 11:20",
    periodicity: "Corte Anual",
    description: "Capacidades, insumos y resultados del sistema de ciencia, tecnología e innovación departamental.",
    recordsCount: 12400,
    filesCount: 7,
    subPath: "IDIC",
  },
  {
    id: "idc",
    name: "IDC",
    fullName: "Índice Departamental de Competitividad",
    category: "Frente Territorio",
    categoryColor: "border-pink-500",
    status: "Al día",
    lastUpdated: "2026-10-28 15:00",
    periodicity: "Corte Anual (2019-2026)",
    description: "Métricas de competitividad subnacional, educación superior, innovación y dinamismo empresarial.",
    recordsCount: 85200,
    filesCount: 81,
    subPath: "IDC",
  },
  {
    id: "rues",
    name: "RUES - CONFECÁMARAS",
    fullName: "Registro Único Empresarial y Social de las Cámaras de Comercio",
    category: "Frente Territorio",
    categoryColor: "border-pink-500",
    status: "Al día",
    lastUpdated: "2026-10-28 12:00",
    periodicity: "Corte Mensual / Trimestral",
    description: "Empresas activas, creación y disolución de sociedades, tejido empresarial territorial y formalidad económica.",
    recordsCount: 1850000,
    filesCount: 1,
    subPath: "RUES",
  },
  {
    id: "dane",
    name: "DANE",
    fullName: "Departamento Administrativo Nacional de Estadística (Arancelería, Censo, GEIH, Micronegocios, PIB y Pobreza)",
    category: "Frente Territorio",
    categoryColor: "border-pink-500",
    status: "Al día",
    lastUpdated: "2026-10-27 16:50",
    periodicity: "Corte Mensual / Trimestral / Anual",
    description: "Consolidado DANE de 6 fuentes: Arancelería, Censo Poblacional, GEIH, Micronegocios, PIB Departamental y Pobreza.",
    recordsCount: 50893494,
    filesCount: 10,
    subPath: "DANE",
    subSources: [
      { id: "dane_aranceleria", name: "Arancelería", description: "Estadísticas arancelarias y comercio exterior.", subPath: "DANE/ARANCELERIA", status: "Al día", lastUpdated: "2026-10-27 15:00", filesCount: 1 },
      { id: "dane_censo", name: "Censo Poblacional", description: "Censo Nacional de Población y Vivienda (CNPV) y proyecciones.", subPath: "DANE/CENSO", status: "Al día", lastUpdated: "2026-10-27 15:00", filesCount: 1 },
      { id: "dane_geih", name: "GEIH", description: "Gran Encuesta Integrada de Hogares y mercado laboral.", subPath: "DANE/GEIH", status: "Al día", lastUpdated: "2026-10-27 16:50", filesCount: 7 },
      { id: "dane_micronegocios", name: "Micronegocios", description: "Encuesta de Micronegocios (EMICRON) y economía popular.", subPath: "DANE/MICRONEGOCIOS", status: "Al día", lastUpdated: "2026-10-27 15:00", filesCount: 1 },
      { id: "dane_pib", name: "PIB Departamental", description: "Cuentas nacionales y Producto Interno Bruto subnacional.", subPath: "DANE/PIB", status: "Al día", lastUpdated: "2026-10-27 15:00", filesCount: 1 },
      { id: "dane_pobreza", name: "Pobreza y Condiciones de Vida", description: "Pobreza monetaria, Gini y Pobreza Multidimensional (IPM).", subPath: "DANE/POBREZA", status: "Al día", lastUpdated: "2026-10-27 15:00", filesCount: 1 },
    ],
  },
  {
    id: "dian",
    name: "DIAN",
    fullName: "Dirección de Impuestos y Aduanas Nacionales",
    category: "Frente Territorio",
    categoryColor: "border-pink-500",
    status: "Al día",
    lastUpdated: "2026-10-28 12:00",
    periodicity: "Corte Mensual / Anual",
    description: "Recaudo tributario municipal y departamental, operaciones aduaneras, balanza comercial y formalización tributaria.",
    recordsCount: 520000,
    filesCount: 1,
    subPath: "DIAN",
  },
  {
    id: "estadisticas_vitales",
    name: "ESTADÍSTICAS VITALES",
    fullName: "DANE - Estadísticas Vitales (Nacimientos y Defunciones)",
    category: "Frente Territorio",
    categoryColor: "border-pink-500",
    status: "Al día",
    lastUpdated: "2026-10-28 12:00",
    periodicity: "Corte Anual",
    description: "Dinámica demográfica, tasas de natalidad, fecundidad y proyecciones de cohorte de población infantil y juvenil.",
    recordsCount: 890000,
    filesCount: 1,
    subPath: "Estadísticas Vitales",
  },
  {
    id: "geoportal_dane",
    name: "GEOPORTAL DANE",
    fullName: "DANE - Infraestructura de Datos Espaciales y Cartografía Geoestadística",
    category: "Frente Territorio",
    categoryColor: "border-pink-500",
    status: "Al día",
    lastUpdated: "2026-10-28 12:00",
    periodicity: "Corte Anual",
    description: "Cartografía censal, límites político-administrativos, manzanas urbanas y distribución espacial de la población.",
    recordsCount: 112000,
    filesCount: 1,
    subPath: "GeoportalDANE",
  },

  // ==========================================
  // 3. Green (6 fuentes)
  // ==========================================
  {
    id: "secop",
    name: "SECOP - CONTRATACIÓN PÚBLICA",
    fullName: "Sistema Electrónico de Contratación Pública (Colombia Compra Eficiente)",
    category: "Frente Innovación",
    categoryColor: "border-emerald-500",
    status: "Al día",
    lastUpdated: "2026-10-25 14:00",
    periodicity: "Diario / Tiempo Real",
    description: "Licitaciones estatales, convenios interinstitucionales y contratación pública de entidades territoriales.",
    recordsCount: 154000,
    filesCount: 6,
    subPath: "SECOP",
  },
  {
    id: "mintic",
    name: "MINTIC",
    fullName: "Ministerio de Tecnologías de la Información y las Comunicaciones",
    category: "Frente Innovación",
    categoryColor: "border-emerald-500",
    status: "Al día",
    lastUpdated: "2026-10-19 14:40",
    periodicity: "Corte Trimestral",
    description: "Accesos a internet fijo municipal, penetración tecnológica y viabilidad de modalidad virtual.",
    recordsCount: 973335,
    filesCount: 3,
    subPath: "MINTIC",
  },
  {
    id: "patentes_sic",
    name: "PATENTES - SIC",
    fullName: "Superintendencia de Industria y Comercio (Propiedad Industrial)",
    category: "Frente Innovación",
    categoryColor: "border-emerald-500",
    status: "Al día",
    lastUpdated: "2026-10-28 12:00",
    periodicity: "Corte Trimestral / Anual",
    description: "Solicitudes y concesiones de patentes de invención, modelos de utilidad y registro de marcas por departamento.",
    recordsCount: 16500,
    filesCount: 1,
    subPath: "PATENTES_SIC",
  },
  {
    id: "sgr",
    name: "SGR - REGALÍAS",
    fullName: "Sistema General de Regalías (Departamento Nacional de Planeación)",
    category: "Frente Innovación",
    categoryColor: "border-emerald-500",
    status: "Al día",
    lastUpdated: "2026-10-28 12:00",
    periodicity: "Corte Trimestral",
    description: "Proyectos de inversión regional aprobados, asignación presupuestal y regalías territoriales para infraestructura y educación.",
    recordsCount: 48900,
    filesCount: 1,
    subPath: "SGR",
  },
  {
    id: "minciencias",
    name: "MINCIENCIAS",
    fullName: "Ministerio de Ciencia, Tecnología e Innovación",
    category: "Frente Innovación",
    categoryColor: "border-emerald-500",
    status: "Al día",
    lastUpdated: "2026-10-19 15:30",
    periodicity: "Convocatorias Anuales",
    description: "Reconocimiento y clasificación de grupos de investigación, investigadores y escalafón científico.",
    recordsCount: 9570,
    filesCount: 3,
    subPath: "MINCIENCIAS",
  },
  {
    id: "convocatorias",
    name: "CONVOCATORIAS",
    fullName: "Convocatorias Públicas, Ciencia, Tecnología e Innovación",
    category: "Frente Innovación",
    categoryColor: "border-emerald-500",
    status: "Al día",
    lastUpdated: "No disponible",
    periodicity: "Por Convocatoria",
    description: "Seguimiento a convocatorias públicas de financiamiento, investigación, innovación y desarrollo territorial.",
    recordsCount: 0,
    filesCount: 0,
    subPath: "CONVOCATORIAS",
  },

  // ==========================================
  // 4. Red (2 fuentes)
  // ==========================================
  {
    id: "terridata",
    name: "TERRIDATA - DNP",
    fullName: "Sistema de Estadísticas Territoriales del DNP",
    category: "Frente Territorio",
    categoryColor: "border-pink-500",
    status: "Al día",
    lastUpdated: "2026-10-26 17:30",
    periodicity: "Corte Semestral / Anual",
    description: "Fichas territoriales comparadas, finanzas públicas, cobertura educativa y calidad de vida municipal.",
    recordsCount: 98000,
    filesCount: 5,
    subPath: "TerriData",
  },
  {
    id: "planes_desarrollo",
    name: "PLANES DE DESARROLLO",
    fullName: "Planes de Desarrollo Departamentales y Municipales de Colombia",
    category: "Frente Territorio",
    categoryColor: "border-pink-500",
    status: "Al día",
    lastUpdated: "2026-10-27 16:45",
    periodicity: "Periodo Cuatrienal",
    description: "Documentos e instrumentos estratégicos de desarrollo regional para pertinencia académica institucional.",
    recordsCount: 2410,
    filesCount: 241,
    subPath: "PlanesDesarrollo",
  },

  // ==========================================
  // 5. Orange (3 fuentes)
  // ==========================================
  {
    id: "servicio_empleo",
    name: "SERVICIO PÚBLICO DE EMPLEO",
    fullName: "Unidad Administrativa Especial del Servicio Público de Empleo (SPE)",
    category: "Frente Empleo",
    categoryColor: "border-orange-500",
    status: "Al día",
    lastUpdated: "2026-10-28 12:00",
    periodicity: "Corte Mensual",
    description: "Vacantes laborales registradas, demanda de ocupaciones, perfiles requeridos y brechas de capital humano.",
    recordsCount: 420000,
    filesCount: 1,
    subPath: "ServicioEmpleo",
  },
  {
    id: "simo",
    name: "SIMO - CNSC",
    fullName: "Sistema de Apoyo para la Igualdad, el Mérito y la Oportunidad (CNSC)",
    category: "Frente Empleo",
    categoryColor: "border-orange-500",
    status: "Al día",
    lastUpdated: "2026-10-28 12:00",
    periodicity: "Por Convocatoria",
    description: "Oferta de empleo público de carrera administrativa, perfiles requeridos por entidades territoriales y requisitos.",
    recordsCount: 31000,
    filesCount: 2,
    subPath: "SIMO",
  },
  // Oculta temporalmente por solicitud del equipo
  // {
  //   id: "google_trends",
  //   name: "GOOGLE TRENDS",
  //   fullName: "Google Trends - Análisis de Tendencias de Búsqueda Vocacional",
  //   category: "Orange",
  //   categoryColor: "border-orange-500",
  //   status: "Al día",
  //   lastUpdated: "2026-10-28 12:00",
  //   periodicity: "Monitoreo Continuo",
  //   description: "Índices de interés de búsqueda y demanda digital de programas académicos, carreras universitarias y habilidades.",
  //   recordsCount: 350000,
  //   filesCount: 1,
  //   subPath: "Google Trends",
  // },

  // ==========================================
  // 6. Sky Blue (2 fuentes)
  // ==========================================
  {
    id: "reps",
    name: "REPS - SALUD",
    fullName: "Registro Especial de Prestadores de Servicios de Salud (Minsalud)",
    category: "Frente Servicios",
    categoryColor: "border-sky-400",
    status: "Al día",
    lastUpdated: "2026-10-28 12:00",
    periodicity: "Corte Mensual",
    description: "Prestadores de salud habilitados, sedes, capacidad instalada y demanda de talento en ciencias de la salud.",
    recordsCount: 78000,
    filesCount: 1,
    subPath: "REPS",
  },
  {
    id: "rnt",
    name: "REGISTRO NACIONAL DE TURISMO",
    fullName: "Ministerio de Comercio, Industria y Turismo (RNT)",
    category: "Frente Servicios",
    categoryColor: "border-sky-400",
    status: "Al día",
    lastUpdated: "2026-10-09 11:15",
    periodicity: "Corte Mensual",
    description: "Prestadores de servicios turísticos activos, agencias, hospedajes y dinamismo comercial territorial.",
    recordsCount: 68400,
    filesCount: 3,
    subPath: "Registro Nacional Turismo",
  },
];

export default function DashboardPage() {
  const [sources, setSources] = useState<DataSource[]>(FALLBACK_SOURCES);
  const [impactMetrics, setImpactMetrics] = useState<ImpactMetrics | null>(null);
  const [loadingSources, setLoadingSources] = useState<boolean>(true);
  const [repoPath, setRepoPath] = useState<string>("");
  const [updatingSources, setUpdatingSources] = useState<Record<string, boolean>>({});
  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("TODOS");
  // Por defecto inicia en "Frente Educación" para evitar un scroll largo de todas las fuentes
  const [categoryFilter, setCategoryFilter] = useState<string>("Frente Educación");
  
  // Estado para la notificación flotante
  const [toast, setToast] = useState<{ message: string; type: "success" | "info" | "error" } | null>(null);

  // Estado para el modal de visualización de LEEME / Descripción General / Diccionario
  const [modalConfig, setModalConfig] = useState<{
    isOpen: boolean;
    type: DocType | null;
    source: DataSource | null;
  }>({
    isOpen: false,
    type: null,
    source: null,
  });

  // Estado para el modal de sub-fuentes (ej. DANE)
  const [subSourcesModalSource, setSubSourcesModalSource] = useState<DataSource | null>(null);
  const [addSourceModalOpen, setAddSourceModalOpen] = useState(false);
  const [pushEnabled, setPushEnabled] = useState(false);
  const [pushBusy, setPushBusy] = useState(false);
  const [checkingDatosAbiertos, setCheckingDatosAbiertos] = useState(false);
  const [syncConfirmData, setSyncConfirmData] = useState<SyncConfirmData | null>(null);
  const [confirmDownloading, setConfirmDownloading] = useState(false);
  const [confirmCompleted, setConfirmCompleted] = useState(false);

  // Carga inicial dinámica desde el repositorio institucional externo en modo solo lectura
  const fetchSources = async () => {
    setLoadingSources(true);
    try {
      const res = await fetch("/api/sources");
      if (res.ok) {
        const data = await res.json();
        if (data.sources && Array.isArray(data.sources) && data.sources.length > 0) {
          setSources(data.sources);
        }
        if (data.impactMetrics) {
          setImpactMetrics(data.impactMetrics);
        }
        if (data.basePath) {
          setRepoPath(data.basePath);
        }
      }
    } catch (err) {
      console.warn("Cargando fuentes de respaldo:", err);
    } finally {
      setLoadingSources(false);
    }
  };

  const pollBackgroundJob = (jobId: string): Promise<any> => {
    return new Promise((resolve, reject) => {
      let stopped = false;
      let timer: ReturnType<typeof setTimeout> | null = null;

      const cleanup = () => {
        stopped = true;
        if (timer) clearTimeout(timer);
        document.removeEventListener("visibilitychange", onVisibilityChange);
      };

      const checkOnce = async () => {
        if (stopped) return;
        try {
          const res = await fetch(`/api/update?jobId=${encodeURIComponent(jobId)}`, {
            cache: "no-store",
          });
          if (res.status === 404) {
            cleanup();
            reject(new Error("El proceso en segundo plano expiró o el servidor fue reiniciado."));
            return;
          }
          if (res.ok) {
            const payload = await res.json();
            const job = payload?.job;
            if (job?.phase === "done") {
              cleanup();
              resolve(job.resultPayload || { status: "warning", hadError: true, message: "Proceso finalizado sin respuesta." });
              return;
            }
          }
        } catch {
          // Si el celular acaba de despertar o cambió de app, reintenta en el próximo ciclo
        }
        if (!stopped) {
          timer = setTimeout(checkOnce, 2500);
        }
      };

      const onVisibilityChange = () => {
        if (document.visibilityState === "visible" && !stopped) {
          if (timer) clearTimeout(timer);
          void checkOnce();
        }
      };

      document.addEventListener("visibilitychange", onVisibilityChange);
      timer = setTimeout(checkOnce, 1500);
    });
  };

  useEffect(() => {
    fetchSources();

    // Registrar Service Worker para PWA y Web Push
    if (typeof window !== "undefined" && "serviceWorker" in navigator) {
      navigator.serviceWorker
        .register("/sw.js")
        .then(async (reg) => {
          if ("PushManager" in window) {
            const existingSub = await reg.pushManager.getSubscription();
            setPushEnabled(Boolean(existingSub));
          }
        })
        .catch(() => {});
    }

    // Reanudar seguimiento si hay procesos corriendo en el servidor (ej. tras cerrar Safari o cambiar de app)
    fetch("/api/update", { cache: "no-store" })
      .then((res) => (res.ok ? res.json() : null))
      .then((payload) => {
        const activeJobs = Array.isArray(payload?.activeJobs) ? payload.activeJobs : [];
        for (const job of activeJobs) {
          if (job.sourceId === "datos_abiertos_all") {
            setCheckingDatosAbiertos(true);
            pollBackgroundJob(job.jobId)
              .then(async (resData) => {
                await fetchSources();
                setToast({
                  message:
                    resData?.status === "warning"
                      ? "Verificación completada con algunos fallos. Revisa el indicador de Fallos."
                      : "Las 9 fuentes de Datos Abiertos fueron evaluadas en tiempo real.",
                  type: resData?.status === "warning" ? "error" : "success",
                });
              })
              .catch(() => {})
              .finally(() => {
                setCheckingDatosAbiertos(false);
                setTimeout(() => setToast(null), 4500);
              });
          } else if (job.sourceId) {
            setUpdatingSources((prev) => ({ ...prev, [job.sourceId]: true }));
            pollBackgroundJob(job.jobId)
              .then(async (resData) => {
                await fetchSources();
                setToast({
                  message:
                    resData?.status === "warning"
                      ? `${job.sourceName} finalizó con alertas/fallos. Revisa la sección de Fallos.`
                      : `¡${job.sourceName} actualizado en segundo plano!`,
                  type: resData?.status === "warning" ? "error" : "success",
                });
              })
              .catch(() => {})
              .finally(() => {
                setUpdatingSources((prev) => ({ ...prev, [job.sourceId]: false }));
                setTimeout(() => setToast(null), 4500);
              });
          }
        }
      })
      .catch(() => {});
  }, []);

  const urlBase64ToUint8Array = (base64String: string) => {
    const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
    const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
    const rawData = window.atob(base64);
    const outputArray = new Uint8Array(rawData.length);
    for (let i = 0; i < rawData.length; ++i) {
      outputArray[i] = rawData.charCodeAt(i);
    }
    return outputArray;
  };

  const handleTogglePush = async () => {
    if (typeof window === "undefined") return;
    if (!window.isSecureContext) {
      setToast({
        message:
          "Web Push en móvil requiere HTTPS (túnel o certificado). En localhost ya funciona directo.",
        type: "error",
      });
      setTimeout(() => setToast(null), 5000);
      return;
    }
    if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) {
      setToast({
        message: "Este navegador no soporta notificaciones Web Push (en iPhone agrégala primero a pantalla de inicio).",
        type: "error",
      });
      setTimeout(() => setToast(null), 5000);
      return;
    }

    setPushBusy(true);
    try {
      const reg = await navigator.serviceWorker.ready;
      const existing = await reg.pushManager.getSubscription();

      if (existing) {
        await fetch("/api/push", {
          method: "DELETE",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ endpoint: existing.endpoint }),
        });
        await existing.unsubscribe();
        setPushEnabled(false);
        setToast({ message: "Notificaciones push desactivadas.", type: "info" });
        return;
      }

      const permission = await Notification.requestPermission();
      if (permission !== "granted") {
        setToast({
          message: "Permiso de notificaciones denegado en el navegador.",
          type: "error",
        });
        return;
      }

      const keyRes = await fetch("/api/push", { cache: "no-store" });
      const { publicKey } = await keyRes.json();
      const subscription = await reg.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: urlBase64ToUint8Array(publicKey),
      });

      const saveRes = await fetch("/api/push", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ subscription }),
      });

      if (!saveRes.ok) {
        throw new Error("No se pudo registrar la suscripción en el servidor.");
      }

      setPushEnabled(true);
      setToast({
        message: "¡Notificaciones activadas! Recibirás avisos de verificación, descarga y errores.",
        type: "success",
      });
    } catch (err: any) {
      setToast({
        message: err?.message || "Error al configurar notificaciones push.",
        type: "error",
      });
    } finally {
      setPushBusy(false);
      setTimeout(() => setToast(null), 4500);
    }
  };

  // Manejador del flujo de verificación previa -> confirmación -> descarga
  const handleUpdateSource = async (source: DataSource) => {
    setUpdatingSources((prev) => ({ ...prev, [source.id]: true }));

    try {
      const response = await fetch("/api/update", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sourceId: source.id,
          sourceName: source.name,
          action: "check",
        }),
      });

      let data = await response.json();

      if (response.ok && data.status === "running" && data.jobId) {
        data = await pollBackgroundJob(data.jobId);
      }

      if (response.ok && data.status === "not_automated") {
        setToast({
          message: data.message || `${source.name} aún no tiene extractor automatizado conectado.`,
          type: "error",
        });
      } else if (response.ok && (data.status === "success" || data.status === "warning")) {
        await fetchSources();

        if (data.requiresConfirmation && data.checkSummary) {
          setSyncConfirmData({
            source,
            originLabel: data.checkSummary.originLabel || "Fuente externa",
            pendingItems: data.checkSummary.pendingItems || [],
          });
          return;
        }

        setToast({
          message:
            data.status === "warning"
              ? `${source.name} verificado con alertas/fallos. Revisa la sección de Fallos o la tarjeta.`
              : `¡${source.name} ya está al día! No hay nueva data pendiente por descargar.`,
          type: data.status === "warning" ? "error" : "success",
        });
      } else {
        throw new Error(data.message || "Error en el servidor");
      }
    } catch (error: any) {
      console.error("Error al verificar fuente:", error);
      setToast({
        message: `Fallo al verificar ${source.name}: ${error.message || "Error de conexión"}`,
        type: "error",
      });
    } finally {
      setUpdatingSources((prev) => ({ ...prev, [source.id]: false }));
      setTimeout(() => setToast(null), 4000);
    }
  };

  // Ejecuta la descarga real después de que el usuario confirma en el modal
  const handleConfirmSyncDownload = async (source: DataSource) => {
    setConfirmCompleted(false);
    setConfirmDownloading(true);
    try {
      const response = await fetch("/api/update", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sourceId: source.id,
          sourceName: source.name,
          action: "sync",
        }),
      });
      let data = await response.json();
      if (response.ok && data.status === "running" && data.jobId) {
        data = await pollBackgroundJob(data.jobId);
      }
      await fetchSources();

      if (response.ok && data.status === "not_automated") {
        setToast({
          message: data.message || `${source.name} aún no tiene extractor automatizado conectado.`,
          type: "error",
        });
      } else if (response.ok && (data.status === "success" || data.status === "warning")) {
        setConfirmCompleted(true);
        await new Promise((resolve) => setTimeout(resolve, 650));
        setSyncConfirmData(null);
        setConfirmCompleted(false);

        if (data.docsCompleted && data.status === "success") {
          setToast({
            message: `¡${source.name} todo al día! Descarga, Descripción General y Diccionario actualizados.`,
            type: "success",
          });
          setTimeout(() => setToast(null), 5000);
        } else if (data.docsPending && data.status === "success") {
          setToast({
            message: `${source.name} descargado. Generando Descripción General y Diccionario de Datos en segundo plano...`,
            type: "info",
          });

          // Fase 2 en segundo plano: generar Descripción General y Diccionario
          fetch("/api/update", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              sourceId: source.id,
              sourceName: source.name,
              action: "docs",
            }),
          })
            .then(async (docsRes) => {
              await fetchSources();
              setToast({
                message: docsRes.ok
                  ? `¡${source.name} todo al día! Descripción General y Diccionario de Datos actualizados.`
                  : `${source.name} descargado, pero hubo una alerta al generar la documentación.`,
                type: docsRes.ok ? "success" : "error",
              });
              setTimeout(() => setToast(null), 5000);
            })
            .catch(() => {
              setToast({
                message: `${source.name} descargado, pero falló la generación automática de documentación.`,
                type: "error",
              });
              setTimeout(() => setToast(null), 5000);
            });
        } else {
          setToast({
            message:
              data.status === "warning"
                ? `${source.name} finalizó con alertas/fallos. Revisa la sección de Fallos.`
                : `¡${source.name} descargado y actualizado! Estado y LEEME al día.`,
            type: data.status === "warning" ? "error" : "success",
          });
          setTimeout(() => setToast(null), 4500);
        }
      } else {
        setSyncConfirmData(null);
        throw new Error(data.message || "Error en la descarga");
      }
    } catch (error: any) {
      setSyncConfirmData(null);
      setConfirmCompleted(false);
      setToast({
        message: `Error al descargar ${source.name}: ${error.message || "Error de conexión"}`,
        type: "error",
      });
      setTimeout(() => setToast(null), 4500);
    } finally {
      setConfirmDownloading(false);
    }
  };

  // Evaluar las 9 fuentes de Datos Abiertos contra datos.gov.co y refrescar el tablero
  const handleVerifyDatosAbiertos = async () => {
    setCheckingDatosAbiertos(true);
    try {
      const response = await fetch("/api/update", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sourceId: "DATOS_ABIERTOS_ALL",
          sourceName: "DATOS_ABIERTOS_ALL",
          action: "check",
        }),
      });
      let data = await response.json();
      if (response.ok && data.status === "running" && data.jobId) {
        data = await pollBackgroundJob(data.jobId);
      }
      await fetchSources();
      if (response.ok) {
        setToast({
          message:
            data.status === "warning"
              ? "Verificación completada con algunos fallos. Revisa el indicador de Fallos."
              : "Las 9 fuentes de Datos Abiertos fueron evaluadas en tiempo real.",
          type: data.status === "warning" ? "error" : "success",
        });
      } else {
        throw new Error(data.message || "Error al verificar Datos Abiertos");
      }
    } catch (error: any) {
      setToast({
        message: `Error al verificar Datos Abiertos: ${error.message || "Error de conexión"}`,
        type: "error",
      });
    } finally {
      setCheckingDatosAbiertos(false);
      setTimeout(() => setToast(null), 4500);
    }
  };

  // Abrir modal de LEEME, Descripción General o Diccionario
  const handleOpenDocModal = (type: DocType, source: DataSource) => {
    setModalConfig({
      isOpen: true,
      type,
      source,
    });
  };

  // Métricas para los KPIs superiores
  const totalSources = sources.length;
  const upToDateCount = sources.filter((s) => s.status === "Al día").length;
  const outdatedCount = sources.filter((s) => s.status === "Desactualizado").length;
  const failureCount = sources.filter((s) => s.status === "Fallo").length;

  // Filtrado de fuentes: si hay búsqueda o filtro de estado activo, busca en las 28 fuentes; si no, respeta la pestaña activa
  const isGlobalSearchOrStatus = searchTerm.trim() !== "" || statusFilter !== "TODOS";
  const filteredSources = sources.filter((src) => {
    const matchesSearch =
      src.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      src.fullName.toLowerCase().includes(searchTerm.toLowerCase()) ||
      src.category.toLowerCase().includes(searchTerm.toLowerCase());
    const matchesStatus =
      statusFilter === "TODOS" || src.status === statusFilter;
    const matchesCategory =
      isGlobalSearchOrStatus ||
      categoryFilter === "TODAS" ||
      src.category.toLowerCase() === categoryFilter.toLowerCase();
    return matchesSearch && matchesStatus && matchesCategory;
  });

  // Conteo de fuentes por categoría
  const countByCategory = (catName: string) => {
    return sources.filter((s) => s.category.toLowerCase() === catName.toLowerCase()).length;
  };

  return (
    <div className="min-h-screen flex flex-col bg-cadit-fog">
      {/* Toast Notification Flotante */}
      {toast && (
        <div className="fixed bottom-6 right-6 z-50 animate-in slide-in-from-bottom-5 duration-300">
          <div
            className={`px-5 py-3.5 rounded-xl shadow-xl border flex items-center gap-3 text-sm font-medium ${
              toast.type === "success"
                ? "bg-cadit-navy text-white border-emerald-500/50"
                : toast.type === "info"
                ? "bg-cadit-blue text-white border-cadit-yellow/60"
                : "bg-red-900 text-white border-red-500"
            }`}
          >
            {toast.type === "success" ? (
              <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0" />
            ) : toast.type === "info" ? (
              <Loader2 className="w-5 h-5 text-cadit-yellow animate-spin shrink-0" />
            ) : (
              <AlertTriangle className="w-5 h-5 text-cadit-yellow shrink-0" />
            )}
            <span>{toast.message}</span>
          </div>
        </div>
      )}

      {/* Header Oficial CADIT - UNIMINUTO (Azul #004A93 + Búho en Pixel Art + Acento Amarillo #FFD300) */}
      <header className="bg-cadit-blue text-white shadow-lg border-b-4 border-cadit-yellow">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
            {/* Logo de Marca CADIT y Titular */}
            <div className="flex items-center gap-4">
              <div className="p-1.5 bg-cadit-navy/40 rounded-xl border border-white/10 shrink-0">
                <img
                  src="/brand/CADIT-logo-horizontal-negativo.svg"
                  alt="CADIT UNIMINUTO"
                  className="h-9 w-auto object-contain"
                />
              </div>

              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[10px] uppercase tracking-widest font-extrabold text-cadit-navy bg-cadit-yellow px-2 py-0.5 rounded">
                    UNIMINUTO
                  </span>
                  <span className="text-xs text-white/90 font-medium">
                    Vicerrectoría Académica • OEDE
                  </span>
                  <span className="text-xs text-emerald-300 flex items-center gap-1 ml-1">
                    <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
                    Solo Lectura
                  </span>
                </div>
                <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-white mt-0.5">
                  Data Sources Automation <span className="text-cadit-yellow font-normal">(DSA)</span>
                </h1>
              </div>
            </div>

            {/* Acciones Rápidas */}
            <div className="flex flex-wrap items-center gap-2.5">
              <button
                type="button"
                onClick={handleTogglePush}
                disabled={pushBusy}
                className={`font-semibold px-3 py-2 rounded-lg text-xs flex items-center gap-1.5 transition-all border active:scale-95 cursor-pointer ${
                  pushEnabled
                    ? "bg-emerald-500/20 hover:bg-emerald-500/30 text-white border-emerald-300/40"
                    : "bg-white/10 hover:bg-white/20 text-white border-white/20"
                }`}
                title={pushEnabled ? "Notificaciones push activas (clic para desactivar)" : "Activar notificaciones push en este dispositivo"}
              >
                {pushEnabled ? (
                  <BellRing className="w-3.5 h-3.5 text-cadit-yellow" />
                ) : (
                  <Bell className="w-3.5 h-3.5 text-white/90" />
                )}
                <span>{pushEnabled ? "Avisos activos" : "Notificaciones"}</span>
              </button>

              <button
                type="button"
                onClick={() => setAddSourceModalOpen(true)}
                className="bg-white/10 hover:bg-white/20 text-white font-semibold px-3 py-2 rounded-lg text-xs flex items-center gap-1.5 transition-all border border-white/20 active:scale-95 cursor-pointer"
                title="Registrar una nueva fuente de datos desde la interfaz"
              >
                <Plus className="w-3.5 h-3.5 text-cadit-yellow" />
                <span>Nueva Fuente</span>
              </button>

              <button
                type="button"
                onClick={fetchSources}
                disabled={loadingSources}
                className="bg-white/10 hover:bg-white/20 text-white font-semibold px-3 py-2 rounded-lg text-xs flex items-center gap-2 transition-all border border-white/20 active:scale-95 cursor-pointer"
                title="Recargar metadatos desde el repositorio de red"
              >
                <FolderSync className={`w-3.5 h-3.5 ${loadingSources ? "animate-spin" : ""}`} />
                <span>Refrescar</span>
              </button>

              <button
                type="button"
                onClick={handleVerifyDatosAbiertos}
                disabled={checkingDatosAbiertos}
                className="bg-cadit-yellow hover:bg-cadit-ochre text-cadit-navy font-bold px-4 py-2 rounded-lg text-xs flex items-center gap-2 transition-all shadow-md active:scale-95 disabled:opacity-60 cursor-pointer"
                title="Evalúa en datos.gov.co el estado real (Al día, Desactualizado o Fallo) de las 9 fuentes de Datos Abiertos"
              >
                <RefreshCw className={`w-3.5 h-3.5 text-cadit-navy ${checkingDatosAbiertos ? "animate-spin" : ""}`} />
                <span>{checkingDatosAbiertos ? "Evaluando Datos Abiertos..." : "Evaluar Datos Abiertos"}</span>
              </button>
            </div>
          </div>

          {/* Barra Informativa de Ruta de Repositorio de Red (oculta en móvil para ahorrar espacio) */}
          <div className="hidden sm:flex mt-3 pt-2.5 border-t border-white/15 flex-wrap items-center justify-between text-[11px] text-white/80 gap-2">
            <div className="flex items-center gap-2 min-w-0">
              <Info className="w-3.5 h-3.5 text-cadit-yellow shrink-0" />
              <span>Repositorio activo:</span>
              <code className="bg-cadit-navy/60 px-2 py-0.5 rounded text-cadit-yellow font-mono text-[10px] truncate">
                {repoPath || "Detectando repositorio LANDING_BASE_EXTERNA..."}
              </code>
            </div>
            <span className="text-white/60">
              Conexión directa en modo lectura sin duplicación de archivos
            </span>
          </div>
        </div>
      </header>

      {/* Main Content Area */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 flex-1 w-full space-y-5">
        {/* KPI Summary: 4 chips en 1 fila en móvil (< md) y 4 tarjetas completas en escritorio (>= md) */}
        <div className="grid grid-cols-4 gap-1.5 md:hidden">
          {([
            { key: "TODOS", label: "Total", count: totalSources, color: "text-cadit-navy" },
            { key: "Al día", label: "Al día", count: upToDateCount, color: "text-emerald-600" },
            { key: "Desactualizado", label: "Desact.", count: outdatedCount, color: "text-amber-700" },
            { key: "Fallo", label: "Fallos", count: failureCount, color: "text-[#E30613]" },
          ] as const).map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={() => setStatusFilter(statusFilter === item.key && item.key !== "TODOS" ? "TODOS" : item.key)}
              className={`bg-white rounded-xl py-2 px-1.5 border text-center shadow-2xs cursor-pointer ${
                statusFilter === item.key ? "border-cadit-blue ring-1 ring-cadit-blue/30" : "border-slate-200/80"
              }`}
            >
              <span className={`text-base font-black block leading-tight ${item.color}`}>{item.count}</span>
              <span className="text-[10px] font-semibold text-slate-500">{item.label}</span>
            </button>
          ))}
        </div>

        <div className="hidden md:grid md:grid-cols-4 gap-4">
          <button
            type="button"
            onClick={() => setStatusFilter("TODOS")}
            className={`text-left bg-white rounded-xl p-3.5 sm:p-4 shadow-xs border flex items-center justify-between transition-all cursor-pointer ${
              statusFilter === "TODOS" ? "border-cadit-blue ring-1 ring-cadit-blue/30" : "border-slate-200/80 hover:border-slate-300"
            }`}
          >
            <div>
              <p className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Total Fuentes</p>
              <p className="text-2xl font-black text-cadit-navy mt-0.5">{totalSources}</p>
            </div>
            <div className="p-2.5 bg-cadit-fog rounded-lg text-cadit-blue">
              <Layers className="w-5 h-5" />
            </div>
          </button>

          <button
            type="button"
            onClick={() => setStatusFilter(statusFilter === "Al día" ? "TODOS" : "Al día")}
            className={`text-left bg-white rounded-xl p-3.5 sm:p-4 shadow-xs border flex items-center justify-between transition-all cursor-pointer ${
              statusFilter === "Al día" ? "border-emerald-500 ring-1 ring-emerald-500/30" : "border-slate-200/80 hover:border-slate-300"
            }`}
          >
            <div>
              <p className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Al Día</p>
              <p className="text-2xl font-black text-emerald-600 mt-0.5">{upToDateCount}</p>
            </div>
            <div className="p-2.5 bg-emerald-50 text-emerald-600 rounded-lg border border-emerald-100">
              <CheckCircle2 className="w-5 h-5" />
            </div>
          </button>

          <button
            type="button"
            onClick={() => setStatusFilter(statusFilter === "Desactualizado" ? "TODOS" : "Desactualizado")}
            className={`text-left bg-white rounded-xl p-3.5 sm:p-4 shadow-xs border flex items-center justify-between transition-all cursor-pointer ${
              statusFilter === "Desactualizado" ? "border-amber-500 ring-1 ring-amber-500/30" : "border-slate-200/80 hover:border-slate-300"
            }`}
          >
            <div>
              <p className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Desactualizadas</p>
              <p className="text-2xl font-black text-amber-700 mt-0.5">{outdatedCount}</p>
            </div>
            <div className="p-2.5 bg-amber-50 text-amber-600 rounded-lg border border-cadit-yellow">
              <Clock className="w-5 h-5" />
            </div>
          </button>

          <button
            type="button"
            onClick={() => setStatusFilter(statusFilter === "Fallo" ? "TODOS" : "Fallo")}
            className={`text-left bg-white rounded-xl p-3.5 sm:p-4 shadow-xs border flex items-center justify-between transition-all cursor-pointer ${
              statusFilter === "Fallo" ? "border-red-500 ring-1 ring-red-500/30" : "border-slate-200/80 hover:border-slate-300"
            }`}
          >
            <div>
              <p className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Con Fallo</p>
              <p className="text-2xl font-black text-[#E30613] mt-0.5">{failureCount}</p>
            </div>
            <div className="p-2.5 bg-red-50 text-[#E30613] rounded-lg border border-red-100">
              <AlertTriangle className="w-5 h-5" />
            </div>
          </button>
        </div>

        {/* Barra compacta de Indicadores de Impacto (Sección 6.3 del proyecto) */}
        {impactMetrics && (
          <div className="hidden md:grid md:grid-cols-4 gap-3 bg-white/90 rounded-xl px-4 py-2.5 border border-slate-200/80 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-slate-500">Automatizadas (meta 8–15):</span>
              <span className="font-bold text-cadit-navy">
                {impactMetrics.fuentesAutomatizadas} / {impactMetrics.totalFuentes}
              </span>
            </div>
            <div className="flex items-center justify-between border-l border-slate-200 pl-3">
              <span className="text-slate-500">Cobertura LEEME (meta 100%):</span>
              <span className="font-bold text-emerald-700">{impactMetrics.coberturaDocumentalPct}%</span>
            </div>
            <div className="flex items-center justify-between border-l border-slate-200 pl-3">
              <span className="text-slate-500">Oportunidad (meta ≥90%):</span>
              <span className="font-bold text-cadit-blue">{impactMetrics.oportunidadPct}%</span>
            </div>
            <div className="flex items-center justify-between border-l border-slate-200 pl-3">
              <span className="text-slate-500">Fallos ejecución (máx 10%):</span>
              <span className={`font-bold ${impactMetrics.tasaFallosPct > 10 ? "text-red-600" : "text-emerald-700"}`}>
                {impactMetrics.tasaFallosPct}% ({impactMetrics.ejecucionesFallidas}/{impactMetrics.totalEjecuciones})
              </span>
            </div>
          </div>
        )}

        {/* Barra Unificada de Pestañas de Categoría + Buscador + Filtro de Estado */}
        <div className="bg-white rounded-xl p-4 shadow-xs border border-slate-200/80 space-y-3">
          {/* Pestañas de las 6 Categorías (1 activa a la vez para evitar scroll largo) */}
          <div className="flex items-center gap-2 overflow-x-auto pb-1">
            {CATEGORY_CONFIG.map((cat) => {
              const count = countByCategory(cat.key);
              const isSelected = !isGlobalSearchOrStatus && categoryFilter.toLowerCase() === cat.key.toLowerCase();
              return (
                <button
                  key={cat.key}
                  type="button"
                  onClick={() => {
                    setCategoryFilter(cat.key);
                    setSearchTerm("");
                    setStatusFilter("TODOS");
                  }}
                  className={`px-3.5 py-2 rounded-lg text-xs font-bold transition-all whitespace-nowrap flex items-center gap-2 border cursor-pointer ${
                    isSelected
                      ? `${cat.badgeBg} ${cat.badgeText} ${cat.badgeBorder} shadow-xs ring-2 ring-offset-1 ring-slate-300 font-extrabold`
                      : "bg-white text-slate-700 hover:bg-slate-50 border-slate-200"
                  }`}
                >
                  <span className={`w-2.5 h-2.5 rounded-full ${cat.dotColor} shrink-0`}></span>
                  <span>{cat.name}</span>
                  <span className={`text-[10px] px-1.5 py-0.2 rounded-full ${isSelected ? "bg-white/80" : "bg-slate-100 text-slate-600"}`}>
                    {count}
                  </span>
                </button>
              );
            })}

            <button
              type="button"
              onClick={() => {
                setCategoryFilter("TODAS");
                setSearchTerm("");
                setStatusFilter("TODOS");
              }}
              className={`px-3.5 py-2 rounded-lg text-xs font-bold transition-all whitespace-nowrap flex items-center gap-2 cursor-pointer ${
                !isGlobalSearchOrStatus && categoryFilter === "TODAS"
                  ? "bg-cadit-navy text-white shadow-xs"
                  : "bg-cadit-fog text-cadit-navy hover:bg-slate-200/80"
              }`}
            >
              <ListFilter className="w-3.5 h-3.5" />
              <span>Ver Todas ({totalSources})</span>
            </button>
          </div>

          {/* Buscador + Filtros de Estado */}
          <div className="pt-2.5 border-t border-slate-100 flex flex-col md:flex-row items-center justify-between gap-3">
            <div className="relative w-full md:w-96">
              <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                placeholder="Buscar en las 28 fuentes (ICFES, DANE, RUES, OLE...)"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="w-full pl-10 pr-8 py-2 bg-cadit-fog border border-slate-200 rounded-lg text-xs focus:outline-hidden focus:ring-2 focus:ring-cadit-blue focus:bg-white transition-all text-cadit-navy"
              />
              {searchTerm && (
                <button
                  type="button"
                  onClick={() => setSearchTerm("")}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-cadit-navy"
                  aria-label="Limpiar búsqueda"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>

            <div className="flex items-center gap-1.5 w-full md:w-auto overflow-x-auto pb-0.5 md:pb-0">
              <span className="text-xs text-slate-500 font-medium mr-1 flex items-center gap-1 shrink-0">
                <Filter className="w-3.5 h-3.5 text-cadit-blue" /> Estado:
              </span>
              {(["TODOS", "Al día", "Desactualizado", "Fallo"] as const).map((filter) => (
                <button
                  key={filter}
                  type="button"
                  onClick={() => setStatusFilter(filter)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all whitespace-nowrap cursor-pointer ${
                    statusFilter === filter
                      ? "bg-cadit-blue text-white shadow-xs"
                      : "bg-cadit-fog text-cadit-navy hover:bg-slate-200/80"
                  }`}
                >
                  {filter === "TODOS" ? "Todos" : filter}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Encabezado contextual de la categoría activa */}
        {!loadingSources && !isGlobalSearchOrStatus && categoryFilter !== "TODAS" && (() => {
          const activeCat = CATEGORY_CONFIG.find((c) => c.key === categoryFilter);
          if (!activeCat) return null;
          return (
            <div className={`px-4 py-3 rounded-xl border ${activeCat.borderColor} ${activeCat.accentBg} flex flex-wrap items-center justify-between gap-2`}>
              <div className="flex items-center gap-2.5">
                <span className={`w-3 h-3 rounded-full ${activeCat.dotColor} shrink-0`} />
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="text-sm sm:text-base font-extrabold text-cadit-navy">
                      {activeCat.name} · {activeCat.semanticTitle}
                    </h2>
                    <span className={`text-[11px] font-bold px-2 py-0.5 rounded-full border ${activeCat.badgeBg} ${activeCat.badgeText} ${activeCat.badgeBorder}`}>
                      {filteredSources.length} {filteredSources.length === 1 ? "fuente" : "fuentes"}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600">{activeCat.description}</p>
                </div>
              </div>
            </div>
          );
        })()}

        {/* Cuadrícula de Tarjetas Originales CADIT (máx. 8 tarjetas por pestaña -> sin scroll inmenso) */}
        {loadingSources ? (
          <div className="bg-white rounded-2xl p-16 text-center border border-slate-200 shadow-xs flex flex-col items-center justify-center gap-3">
            <Loader2 className="w-8 h-8 animate-spin text-cadit-blue" />
            <p className="text-sm font-semibold text-cadit-navy">
              Inspeccionando repositorio institucional en modo solo lectura...
            </p>
            <p className="text-xs text-slate-500">
              Conectando con G- Storage OEDE - VAC - LANDING_BASE_EXTERNA y TRAZABILIDAD_DSA
            </p>
          </div>
        ) : filteredSources.length === 0 ? (
          <div className="bg-white rounded-2xl p-12 text-center border border-slate-200 shadow-xs">
            <div className="w-12 h-12 bg-cadit-fog rounded-full flex items-center justify-center mx-auto text-slate-400 mb-3">
              <Search className="w-6 h-6 text-cadit-blue" />
            </div>
            <h3 className="text-base font-bold text-cadit-navy">No se encontraron fuentes</h3>
            <p className="text-xs text-slate-500 mt-1">
              Prueba modificando el término de búsqueda o cambiando los filtros de categoría o estado.
            </p>
          </div>
        ) : (
          <>
            {/* Móvil (< md): Lista Acordeón compacta sin scroll largo */}
            <div className="md:hidden">
              <MobileSourceAccordion
                sources={filteredSources}
                updatingSources={updatingSources}
                onUpdate={handleUpdateSource}
                onViewDoc={handleOpenDocModal}
                onViewSubSources={setSubSourcesModalSource}
              />
            </div>

            {/* Escritorio (>= md): Cuadrícula de Tarjetas Originales CADIT */}
            <div className="hidden md:grid md:grid-cols-2 lg:grid-cols-3 gap-5">
              {filteredSources.map((source) => (
                <SourceCard
                  key={source.id}
                  source={source}
                  isUpdating={!!updatingSources[source.id]}
                  onUpdate={handleUpdateSource}
                  onViewDoc={handleOpenDocModal}
                  onViewSubSources={setSubSourcesModalSource}
                />
              ))}
            </div>
          </>
        )}

        {/* Sección Informativa del Flujo de Automatización CADIT (oculta en móvil para evitar scroll extra) */}
        <div className="hidden md:block bg-gradient-to-r from-cadit-blue to-cadit-navy rounded-2xl p-5 text-white shadow-md border-t-4 border-cadit-yellow">
          <div className="flex items-center gap-2 text-cadit-yellow text-xs font-bold uppercase tracking-wider mb-1.5">
            <Sparkles className="w-4 h-4" />
            Flujo Estandarizado CADIT UNIMINUTO (5 Pasos)
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-5 gap-3 text-xs mt-3">
            <div className="bg-white/10 p-3 rounded-xl border border-white/10">
              <span className="font-mono text-cadit-yellow font-bold block mb-1">1. Archivos/</span>
              <p className="text-white/80 text-[11px]">Descargas brutas e inmutables (CSV, XLSX, APIs).</p>
            </div>
            <div className="bg-white/10 p-3 rounded-xl border border-white/10">
              <span className="font-mono text-cadit-yellow font-bold block mb-1">2. ETL/</span>
              <p className="text-white/80 text-[11px]">Scripts de limpieza, reglas de negocio y logs.</p>
            </div>
            <div className="bg-white/10 p-3 rounded-xl border border-white/10">
              <span className="font-mono text-cadit-yellow font-bold block mb-1">3. Diccionarios/</span>
              <p className="text-white/80 text-[11px]">Catálogo técnico de variables homologadas.</p>
            </div>
            <div className="bg-white/10 p-3 rounded-xl border border-white/10">
              <span className="font-mono text-cadit-yellow font-bold block mb-1">4. Guia/</span>
              <p className="text-white/80 text-[11px]">Archivo LEEME.txt y descripción general.</p>
            </div>
            <div className="bg-white/10 p-3 rounded-xl border border-white/10">
              <span className="font-mono text-cadit-yellow font-bold block mb-1">5. Procesados/</span>
              <p className="text-white/80 text-[11px]">Datasets normalizados para Power BI.</p>
            </div>
          </div>
        </div>
      </main>

      {/* Footer Institucional CADIT UNIMINUTO */}
      <footer className="bg-white border-t border-slate-200 mt-auto py-5">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col md:flex-row items-center justify-between gap-4 text-xs text-slate-500">
          <div className="flex items-center gap-2">
            <img
              src="/brand/CADIT-icono-cabeza.svg"
              alt="Búho CADIT"
              className="w-5 h-5 object-contain"
            />
            <p>
              © {new Date().getFullYear()} Corporación Universitaria Minuto de Dios - <strong>UNIMINUTO</strong>. Unidad CADIT.
            </p>
          </div>
          <div className="flex items-center gap-3 text-slate-500 text-[11px]">
            <span>Conocimiento, Analítica, Datos, IA y Transformación Digital</span>
            <span>•</span>
            <span>Vicerrectoría Académica</span>
          </div>
        </div>
      </footer>

      {/* Modal de confirmación antes de descargar nueva data */}
      <SyncConfirmModal
        data={syncConfirmData}
        isDownloading={confirmDownloading}
        isCompleted={confirmCompleted}
        onCancel={() => {
          setSyncConfirmData(null);
          setConfirmCompleted(false);
        }}
        onConfirm={handleConfirmSyncDownload}
      />

      {/* Modal de sub-fuentes (ej. DANE / ICFES) */}
      <SubSourcesModal
        source={
          subSourcesModalSource
            ? sources.find((s) => s.id === subSourcesModalSource.id) || subSourcesModalSource
            : null
        }
        updatingSources={updatingSources}
        onClose={() => setSubSourcesModalSource(null)}
        onUpdate={handleUpdateSource}
        onViewDoc={handleOpenDocModal}
      />

      {/* Modal para visualizar LEEME.txt o Diccionario.md en tiempo real */}
      <DocumentModal
        isOpen={modalConfig.isOpen}
        onClose={() => setModalConfig({ isOpen: false, type: null, source: null })}
        type={modalConfig.type}
        source={modalConfig.source}
      />

      {/* Modal para registrar una nueva fuente desde la interfaz */}
      <AddSourceModal
        isOpen={addSourceModalOpen}
        onClose={() => setAddSourceModalOpen(false)}
        onCreated={(msg) => {
          setToast({ type: "success", message: msg });
          fetchSources();
        }}
      />
    </div>
  );
}
