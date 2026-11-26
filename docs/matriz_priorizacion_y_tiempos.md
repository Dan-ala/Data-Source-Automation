# Matriz de Priorización (Sección 4.4) y Medición de Tiempos (Sección 6.3)

## 1. Matriz de Priorización de Fuentes (Criterios 1 a 3)

Criterios definidos en el proyecto:
- **Valor para CADIT** (1 bajo – 3 alto)
- **Facilidad de acceso** (1 difícil – 3 fácil)
- **Frecuencia de actualización** (1 anual – 3 mensual o menor)
- **Condiciones de uso** (1 inciertas – 3 claras)
- **Estabilidad del formato** (1 inestable – 3 estable)

| Fuente | Grupo Acceso | Valor | Facilidad | Frecuencia | Condiciones | Estabilidad | Puntaje (/15) | Estado en DSA |
|---|---|---:|---:|---:|---:|---:|---:|---|
| **MINTIC** | A (API Socrata) | 3 | 3 | 2 | 3 | 3 | **14** | Automatizada (`datos_abiertos_downloader`) |
| **TURISMO (RNT)** | A (API Socrata) | 3 | 3 | 3 | 3 | 3 | **15** | Automatizada (`datos_abiertos_downloader`) |
| **RUES** | A (API Socrata) | 3 | 3 | 3 | 2 | 3 | **14** | Automatizada (`datos_abiertos_downloader`) |
| **SINEB** | A (API Socrata) | 3 | 3 | 1 | 3 | 3 | **13** | Automatizada (`datos_abiertos_downloader`) |
| **ICETEX** | A (API Socrata) | 3 | 3 | 2 | 3 | 3 | **14** | Automatizada (`datos_abiertos_downloader`) |
| **SENA** | A (API Socrata) | 3 | 3 | 2 | 3 | 3 | **14** | Automatizada (`datos_abiertos_downloader`) |
| **PATENTES_SIC** | A (API Socrata) | 2 | 3 | 2 | 3 | 3 | **13** | Automatizada (`datos_abiertos_downloader`) |
| **OLE** | C (Sitio dinámico O3) | 3 | 1 | 1 | 3 | 2 | **10** | Automatizada (`extractores/ole`) |
| **PlanesDesarrollo** | C (PDF → Markdown) | 3 | 1 | 1 | 3 | 2 | **10** | Procesada (`pdf-md` + `compare-pdf-md`) |
| **DANE (6 sub-fuentes)** | B / C | 3 | 2 | 3 | 3 | 2 | **13** | Inventariada + Modal 6 sub-fuentes |
| **ICFES (5 pruebas)** | B / C | 3 | 2 | 2 | 2 | 2 | **11** | Inventariada + Modal 5 sub-fuentes |
| **IDC / IDIC / TerriData** | B (Descarga web) | 3 | 2 | 1 | 3 | 3 | **12** | Inventariada (candidata Grupo B) |

---

## 2. Registro Comparativo de Tiempos (Sección 6.3 — Meta: Reducción ≥ 70%)

> **Fórmula:** `Reducción (%) = (1 - (Tiempo con sistema / Tiempo manual)) × 100`

| Fuente | Tiempo Manual Estimado | Tiempo con DSA (Verif. / Descarga) | Reducción |
|---|---:|---:|---:|
| **OLE (Consolidado Nacional)** | ~45–60 min (descarga por 33 partes + limpieza codificación) | ~1.5–2 min (`extractores/ole`) | **> 95%** |
| **SINEB (17 datasets)** | ~40 min | ~20 seg (`--cadit-sync`) | **> 98%** |
| **PATENTES_SIC (3 datasets)** | ~15 min | ~5 seg (`--cadit-sync`) | **> 98%** |
| **ICETEX (3 datasets)** | ~15 min | ~5 seg (`--cadit-sync`) | **> 98%** |
| **SENA (2 datasets)** | ~10 min | ~4 seg (`--cadit-sync`) | **> 98%** |
| **MINTIC (1 dataset)** | ~10 min | ~3 seg (`--cadit-sync`) | **> 98%** |
| **TURISMO / RNT (1 dataset)** | ~10 min | ~3 seg (`--cadit-sync`) | **> 98%** |
| **RUES (2 datasets)** | ~20 min (archivos grandes → Parquet ZSTD) | ~15–30 seg (`--cadit-sync`) | **> 95%** |

*(Ajustar los tiempos manuales con la medición exacta tomada en la Semana 2 antes de entregar el Informe Final).*

---

## 3. Nota de Aclaración sobre Sección 6.4 del Formato Inicial

En la página 13 (`6.4. Cronograma`) del documento `Formato presentacion de proyecto de prácticas.pdf`, las filas *"Diseño e implementación del modelo de incentivos"* y *"Publicación oficial de la app en Google Play"* corresponden a un residuo de plantilla de un proyecto móvil previo.  
Conforme a las secciones **1.5 (Alcance)**, **3.1/3.2 (Objetivos)**, **4.3 (Arquitectura Next.js + Python local-first)** y **6.1 (Detalle semanal)** del mismo documento, el entregable oficial de **DSA CADIT** es un **tablero web local en Next.js y extractores en Python**, sin publicación en Google Play. Se recomienda dejar esta aclaración explícita en la sección de *Ajustes al proyecto* del Informe Final.
