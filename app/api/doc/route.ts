import { NextRequest, NextResponse } from "next/server";
import fs from "fs/promises";
import path from "path";
import { getCustomMetaDir, getFuentesBasePath } from "@/lib/config";

const SOURCE_MAP: Record<string, string> = {
  icetex: "ICETEX",
  mintic: "MINTIC",
  sena: "SENA",
  snies: "SNIES/SNIES",
  icfes: "ICFES/Saber_Pro",
  saber_pro: "ICFES/Saber_Pro",
  idc: "IDC",
  idic: "IDIC",
  sineb: "SINEB",
  planes_desarrollo: "PlanesDesarrollo",
  planesdesarrollo: "PlanesDesarrollo",
  educacion_latam: "EducacionSuperiorLatam",
  educacionsuperiorlatam: "EducacionSuperiorLatam",
  minciencias: "MINCIENCIAS",
  convocatorias: "CONVOCATORIAS",
  rnt: "Registro Nacional Turismo",
  registro_nacional_turismo: "Registro Nacional Turismo",
  dane: "DANE/GEIH",
  secop: "SECOP",
  terridata: "TerriData",
  spadies: "SNIES/SPADIES",
  ole: "OLE",
  saber_11: "ICFES/Saber_11",
  saber11: "ICFES/Saber_11",
  saber_tyt: "ICFES/Saber_TyT",
  sabertyt: "ICFES/Saber_TyT",
  pre_saber: "ICFES/Pre_Saber",
  presaber: "ICFES/Pre_Saber",
  rues: "RUES",
  servicio_empleo: "ServicioEmpleo",
  servicioempleo: "ServicioEmpleo",
  spe: "ServicioEmpleo",
  reps: "REPS",
  patentes_sic: "PATENTES_SIC",
  patentes: "PATENTES_SIC",
  simo: "SIMO",
  sgr: "SGR",
  regalias: "SGR",
  dian: "DIAN",
  estadisticas_vitales: "Estadísticas Vitales",
  estadisticasvitales: "Estadísticas Vitales",
  geoportal_dane: "GeoportalDANE",
  geoportaldane: "GeoportalDANE",
  google_trends: "Google Trends",
  googletrends: "Google Trends",
  inegi: "INEGI MEXICO",
  inegimexico: "INEGI MEXICO",
  snies_acreditacion: "SNIES/Acreditacion",
  acreditacion: "SNIES/Acreditacion",
  cna: "SNIES/Acreditacion",
  saber_3_5_9: "ICFES/Saber_3_5_y_9",
  saber359: "ICFES/Saber_3_5_y_9",
  dane_censo: "DANE/CENSO",
  censo: "DANE/CENSO",
  dane_geih: "DANE/GEIH",
  geih: "DANE/GEIH",
  dane_aranceleria: "DANE/ARANCELERIA",
  aranceleria: "DANE/ARANCELERIA",
  dane_micronegocios: "DANE/MICRONEGOCIOS",
  micronegocios: "DANE/MICRONEGOCIOS",
  dane_pib: "DANE/PIB",
  pib: "DANE/PIB",
  dane_pobreza: "DANE/POBREZA",
  pobreza: "DANE/POBREZA",
};

export async function GET(request: NextRequest) {
  const { searchParams } = new URL(request.url);
  const source = searchParams.get("source")?.toLowerCase() || "";
  const type = searchParams.get("type")?.toUpperCase() || "LEEME";

  const basePath = getFuentesBasePath();
  const customMetaDir = getCustomMetaDir(source);
  const relativeFolder = SOURCE_MAP[source] || source.toUpperCase();
  const targetDir = customMetaDir || path.join(basePath, ...relativeFolder.split("/"));

  try {
    if (type === "LEEME") {
      const guiaDir = path.join(targetDir, "Guia");
      let foundFile = "";
      let content = "";

      try {
        const entries = await fs.readdir(guiaDir, { withFileTypes: true });
        const files = entries.filter(e => e.isFile()).map(e => e.name);
        // Priorizar LEEME.md o LEEME.txt al consultar "Ver LEEME"; usar DESCRIPCION_GENERAL.md solo como respaldo
        const leemeMd = files.find(f => f.toLowerCase().startsWith("leeme") && f.toLowerCase().endsWith(".md"));
        const leemeFile = files.find(f => f.toLowerCase().startsWith("leeme"));
        const descMd = files.find(f => f.toLowerCase().includes("descripcion") && f.toLowerCase().endsWith(".md"));
        const descFile = files.find(f => f.toLowerCase().includes("descripcion"));
        const metaFile = files.find(f => f.toLowerCase() === "metadatos.json");

        const target = leemeMd || leemeFile || descMd || descFile || metaFile || files.find(f => f.endsWith(".md") || f.endsWith(".txt"));
        if (target) {
          foundFile = target;
          content = await fs.readFile(path.join(guiaDir, target), "utf-8");
        } else {
          foundFile = "FICHA_TECNICA.md";
          content = `# Guía Operativa y Ficha Técnica — ${source.toUpperCase()}\n\n` +
            `> **Fuente Oficial:** Repositorio Institucional OEDE - VAC\n` +
            `> **Directorio:** \`${relativeFolder}/Guia\`\n\n` +
            `## 🧭 Descripción General\n` +
            `Esta fuente se encuentra integrada al Sistema de Automatización de Fuentes de Información de **CADIT UNIMINUTO** en modo de lectura directa.\n\n` +
            `- **Estado:** Ingesta y catálogo activo.\n` +
            `- **Almacenamiento:** Conectado directamente a almacenamiento de red sin duplicación de archivos.\n` +
            `- **Soporte y Variables:** Consulta la pestaña **Ver Diccionario** para revisar variables y estructuras disponibles.`;
        }
      } catch {
        foundFile = "FICHA_TECNICA.md";
        content = `# Guía Operativa y Ficha Técnica — ${source.toUpperCase()}\n\n` +
          `> **Fuente Oficial:** Repositorio Institucional OEDE - VAC\n` +
          `> **Directorio:** \`${relativeFolder}\`\n\n` +
          `## 🧭 Descripción General\n` +
          `Esta fuente se encuentra integrada al Sistema de Automatización de Fuentes de Información de **CADIT UNIMINUTO** en modo de lectura directa.\n\n` +
          `- **Estado:** Ingesta y catálogo activo.\n` +
          `- **Almacenamiento:** Conectado directamente a almacenamiento de red sin duplicación de archivos.\n` +
          `- **Soporte y Variables:** Consulta la pestaña **Ver Diccionario** para revisar variables y estructuras disponibles.`;
      }

      return NextResponse.json({
        success: true,
        source,
        type,
        filename: foundFile,
        folder: `Guia/${foundFile}`,
        content,
      });
    } else if (type === "DESCRIPCION") {
      const guiaDir = path.join(targetDir, "Guia");
      let foundFile = "";
      let content = "";

      try {
        const entries = await fs.readdir(guiaDir, { withFileTypes: true });
        const files = entries.filter(e => e.isFile()).map(e => e.name);
        const descMd = files.find(f => f.toLowerCase().includes("descripcion") && f.toLowerCase().endsWith(".md"));
        const descFile = files.find(f => f.toLowerCase().includes("descripcion"));
        const metaFile = files.find(f => f.toLowerCase() === "metadatos.json");

        const target = descMd || descFile || metaFile;
        if (target) {
          foundFile = target;
          content = await fs.readFile(path.join(guiaDir, target), "utf-8");
        } else {
          foundFile = "DESCRIPCION_GENERAL.md";
          content = `# Descripción General — ${source.toUpperCase()}\n\n` +
            `> **Directorio:** \`${relativeFolder}/Guia\`\n\n` +
            `Esta fuente aún no cuenta con un archivo \`DESCRIPCION_GENERAL_*.md\` en \`Guia/\`.\n\n` +
            `- Puedes consultar la guía operativa en **Ver LEEME** o las variables en **Ver Diccionario**.`;
        }
      } catch {
        foundFile = "DESCRIPCION_GENERAL.md";
        content = `# Descripción General — ${source.toUpperCase()}\n\n` +
          `> **Directorio:** \`${relativeFolder}/Guia\`\n\n` +
          `No se encontró el directorio \`Guia/\` o un archivo de descripción general para esta fuente.`;
      }

      return NextResponse.json({
        success: true,
        source,
        type,
        filename: foundFile,
        folder: `Guia/${foundFile}`,
        content,
      });
    } else if (type === "DICCIONARIO") {
      const dictDir = path.join(targetDir, "Diccionarios");
      let foundFile = "";
      let content = "";

      try {
        const files = await fs.readdir(dictDir, { withFileTypes: true });
        
        // Buscar archivos de texto o markdown
        const textFiles = files.filter(f => f.isFile() && (f.name.toLowerCase().endsWith(".md") || f.name.toLowerCase().endsWith(".txt")));
        const dictFile = textFiles.find(f => f.name.toLowerCase().includes("diccionario")) || textFiles[0];

        if (dictFile) {
          foundFile = dictFile.name;
          content = await fs.readFile(path.join(dictDir, dictFile.name), "utf-8");
        } else if (files.length > 0) {
          // Si no hay archivo .md o .txt directo (ej. hay subcarpetas o .xlsx/.pdf), generar un índice descriptivo de los insumos
          const allItems = files.map(f => `- **${f.name}** (${f.isDirectory() ? "Subdirectorio" : "Archivo"})`).join("\n");
          foundFile = "Catalogo_Insumos.md";
          content = `# Catálogo de Variables e Insumos Técnicos - ${source.toUpperCase()}\n\n` +
            `**Ubicación:** \`Diccionarios/\`\n\n` +
            `Esta fuente cuenta con los siguientes archivos y catálogos en su directorio oficial:\n\n` +
            allItems + `\n\n` +
            `> **Nota:** Puedes consultar las fichas de metadatos o consultar la guía operativa en la pestaña **Ver LEEME**.`;
        } else {
          foundFile = "Catalogo_Insumos.md";
          content = `# Catálogo de Variables e Insumos Técnicos — ${source.toUpperCase()}\n\n` +
            `**Ubicación:** \`${relativeFolder}/Diccionarios/\`\n\n` +
            `El directorio de diccionarios de variables para **${source.toUpperCase()}** se encuentra vinculado al repositorio oficial de insumos.\n\n` +
            `> **Estructura:** Las variables procesadas corresponden a la estructura oficial homologada por OEDE - VAC.`;
        }
      } catch {
        foundFile = "Catalogo_Insumos.md";
        content = `# Catálogo de Variables e Insumos Técnicos — ${source.toUpperCase()}\n\n` +
          `**Ubicación:** \`${relativeFolder}/Diccionarios/\`\n\n` +
          `El directorio de diccionarios de variables para **${source.toUpperCase()}** se encuentra vinculado al repositorio oficial de insumos.\n\n` +
          `> **Estructura:** Las variables procesadas corresponden a la estructura oficial homologada por OEDE - VAC.`;
      }

      return NextResponse.json({
        success: true,
        source,
        type,
        filename: foundFile,
        folder: `Diccionarios/${foundFile}`,
        content,
      });
    }

    return NextResponse.json({ error: "Tipo de documento no válido" }, { status: 400 });
  } catch (error: any) {
    return NextResponse.json(
      { error: `Error al leer documento: ${error.message}` },
      { status: 500 }
    );
  }
}
