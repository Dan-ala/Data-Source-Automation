# Flujo de Datos y Arquitectura — DSA CADIT UNIMINUTO

Documento técnico de referencia para Ingeniería de Sistemas y Datos sobre el funcionamiento integral de **Data Sources Automation (DSA)**.

---

## 1. Arquitectura por Capas (Local-First)

1. **Capa de Presentación (`app/page.tsx`, `components/`):**
   - SPA en **Next.js 14 + TypeScript + Tailwind CSS** (puerto `3000`).
   - Consume únicamente tres endpoints internos: `GET /api/sources`, `GET /api/doc` y `POST /api/update`.
2. **Capa BFF / Orquestación (`app/api/`, `lib/config.ts`):**
   - **Lectura:** `GET /api/sources` y `GET /api/doc` operan en **modo solo-lectura** sobre el sistema de archivos.
   - **Ejecución:** `POST /api/update` actúa como despachador de procesos hijo (`child_process.execFile`) hacia los workers Python según `sourceId` y `action` (`check | sync | docs`).
   - **Resolución de rutas (`lib/config.ts`):** desacopla datos crudos de trazabilidad mediante `LANDING_DATA_MAP` (`<frente>/<fuente>/<subfuente>`).
3. **Capa de Extracción y Perfilado (Workers Python desacoplados):**
   - **Grupo A (`datos_abiertos_downloader/backend`):** `httpx` + `DuckDB` (API Socrata de `datos.gov.co`, conversión automática a `.parquet` ZSTD si el CSV supera 50 MB).
   - **Grupo B/C (`extractores/{ole,convocatorias,reps,terridata}`):** Playwright (`ole`), BeautifulSoup (`convocatorias`), stdlib HTTP/ASP.NET WebForms (`reps`), `curl.exe` SChannel + validación ZIP (`terridata`).
   - **Post-procesadores (`scripts/descripcion_general.py`, `scripts/generar_diccionario.py`):** generan ficha técnica y perfilado estadístico de columnas en Markdown (enmascarando columnas sensibles).
4. **Capa de Persistencia Dual (OneDrive / SharePoint):**
   - **Data Plane (`LANDING_BASE_EXTERNA/<frente>/<fuente>/<subfuente>/`):** contiene **exclusivamente archivos de datos puros** (`.csv`, `.parquet`, `.xls`, `.zip`, `.pdf`) para consumo limpio de pipelines/BI.
   - **Control/Metadata Plane (`TRAZABILIDAD_DSA/<frente>/<fuente>/<subfuente>/`):** contiene `ETL/` (`estado.json`, `ejecuciones.jsonl`, manifiestos internos), `Guia/` (`LEEME.txt`, `DESCRIPCION_GENERAL_*.md`) y `Diccionarios/` (`DICCIONARIO_DATOS_*.md`).

---

## 2. Diagrama de Secuencia (`check → confirm → sync → docs`)

![Flujo de Secuencia DSA](./flujo_secuencia_dsa.jpg)

```mermaid
sequenceDiagram
  autonumber
  actor User as "Usuario / Ingeniero"
  participant UI as "Next.js UI (app/page.tsx)"
  participant API as "BFF API (/api/sources, /api/update)"
  participant PY as "Extractor Python (CLI)"
  participant LAND as "LANDING_BASE_EXTERNA (Datos)"
  participant TRAZ as "TRAZABILIDAD_DSA (Meta)"

  User->>UI: Abre tablero
  UI->>API: GET /api/sources
  API->>TRAZ: Lee ETL/estado.json y ejecuciones.jsonl
  API->>LAND: Verifica existencia y mtime en carpeta de datos
  API-->>UI: Estado conciliado + KPIs

  User->>UI: Clic en botón de acción (según estado)
  UI->>API: POST /api/update {action: "check"}
  API->>PY: Ejecuta --verificar / --check-only (--archivos-dir, --meta-dir)
  PY->>TRAZ: Actualiza ETL/estado.json (corte_disponible vs corte_descargado)
  API-->>UI: {requiresConfirmation, checkSummary}

  alt Hay datos nuevos o falta archivo
    UI-->>User: Abre SyncConfirmModal
    User->>UI: Confirma descarga
    UI->>API: POST /api/update {action: "sync"}
    API->>PY: Ejecuta descarga completa a staging temporal
    PY->>LAND: Move atómico de archivos puros validados
    PY->>TRAZ: Escribe estado.json (al_dia), ejecuciones.jsonl y Guia/LEEME.txt
    API-->>UI: {status: "success", docsPending: true}
    UI-->>User: Barra al 100% + Alerta azul (docs en 2do plano)

    UI->>API: POST /api/update {action: "docs"}
    API->>PY: scripts/descripcion_general.py + generar_diccionario.py
    PY->>LAND: Lee esquema/muestras (solo lectura)
    PY->>TRAZ: Escribe DESCRIPCION_GENERAL_*.md y DICCIONARIO_DATOS_*.md
    API-->>UI: {status: "success"}
    UI->>API: GET /api/sources (refresco)
    UI-->>User: Alerta verde: ¡Todo al día!
  end
```

### Flujo de Secuencia Paso a Paso (Cronológico)

1. **Carga inicial (`GET /api/sources`):** La UI solicita el catálogo; el BFF lee `ETL/estado.json` y `ETL/ejecuciones.jsonl` en `TRAZABILIDAD_DSA`, cruza contra los archivos reales en `LANDING_BASE_EXTERNA` (conciliación por existencia y `mtime`) y responde con el estado y los KPIs.
2. **Pre-verificación (`POST /api/update` con `action: "check"`):** Al pulsar el botón amarillo, el BFF ejecuta el extractor en modo solo-lectura (`--verificar` / `--check-only`), actualiza `ETL/estado.json` en `TRAZABILIDAD_DSA` y devuelve si existen novedades (`requiresConfirmation`).
3. **Confirmación explícita (`SyncConfirmModal`):** Si no hay cambios pendientes, notifica al usuario sin descargar nada. Si hay actualización o falta algún archivo, muestra origen, corte actual vs. nuevo corte y espera confirmación.
4. **Fase 1 — Descarga atómica (`POST /api/update` con `action: "sync"`):** El extractor descarga en staging temporal, valida esquema/integridad y mueve los archivos puros a `LANDING_BASE_EXTERNA/<frente>/<fuente>/<subfuente>/`. Luego sella `ETL/estado.json`, `ETL/ejecuciones.jsonl` y `Guia/LEEME.txt` en `TRAZABILIDAD_DSA`. La barra azul llega al `100%`, cierra el modal y muestra una alerta azul indicando que la documentación se está generando en segundo plano.
5. **Fase 2 — Documentación en segundo plano (`POST /api/update` con `action: "docs"`):** La UI dispara la generación de `DESCRIPCION_GENERAL_*.md` (`scripts/descripcion_general.py`) y `DICCIONARIO_DATOS_*.md` (`scripts/generar_diccionario.py`) leyendo los datos desde `LANDING_BASE_EXTERNA` y escribiendo en `TRAZABILIDAD_DSA`.
6. **Cierre y refresco (`GET /api/sources`):** Al finalizar la Fase 2, la UI refresca el tablero y muestra la alerta verde *"¡Todo al día!"*.

---

## 3. Diagrama de Flujo Detallado (Estados y Decisiones)

```mermaid
flowchart TD
  U(["Usuario abre Tablero DSA"]) --> API_S["GET /api/sources"]
  API_S --> READ_META["Lee ETL/estado.json y ejecuciones.jsonl desde TRAZABILIDAD_DSA"]
  READ_META --> CHECK_LAND["Inspecciona archivos reales en LANDING_BASE_EXTERNA"]
  CHECK_LAND --> RECON{"Conciliación de estado"}

  RECON -->|"Carpeta de datos vacía"| ST_SIN["Estado: Sin descarga / Botón: Descargar data"]
  RECON -->|"mtime >= corte_disponible"| ST_OK["Estado: Al día / Botón: Verificar fuente"]
  RECON -->|"Corte remoto más reciente"| ST_ACT["Estado: Datos nuevos / Botón: Actualizar data"]

  ST_SIN --> CLICK["Usuario pulsa botón amarillo"]
  ST_OK --> CLICK
  ST_ACT --> CLICK

  CLICK --> CHK["POST /api/update (action: check)"]
  CHK --> EXT_CHK["Extractor en modo --verificar / --check-only"]
  EXT_CHK --> UPD_EST["Actualiza ETL/estado.json en TRAZABILIDAD_DSA"]
  UPD_EST --> PEND{"¿Hay datos nuevos o faltan archivos?"}

  PEND -->|"No"| TOAST_OK["Toast: La fuente ya está al día"]
  PEND -->|"Sí"| MODAL["Abre SyncConfirmModal (Origen + Corte actual vs nuevo)"]

  MODAL -->|"Cancelar"| FIN(["Fin"])
  MODAL -->|"Confirmar descarga"| SYNC["POST /api/update (action: sync) + Barra de progreso azul"]

  SYNC --> STAGE["Descarga en Staging temporal y valida integridad/esquema"]
  STAGE --> WRITE_LAND["Mueve archivos puros a LANDING_BASE_EXTERNA/<frente>/<fuente>/<subfuente>"]
  WRITE_LAND --> WRITE_TRAZ["Actualiza ETL/estado.json, ejecuciones.jsonl y Guia/LEEME.txt en TRAZABILIDAD_DSA"]

  WRITE_TRAZ --> BAR100["Barra llega al 100% y cierra modal"]
  BAR100 --> TOAST_INFO["Alerta azul: Generando Descripción General y Diccionario..."]
  TOAST_INFO --> DOCS["POST /api/update (action: docs) en 2do plano"]

  DOCS --> PY_DESC["scripts/descripcion_general.py -> Guia/DESCRIPCION_GENERAL_*.md"]
  DOCS --> PY_DICT["scripts/generar_diccionario.py -> Diccionarios/DICCIONARIO_DATOS_*.md"]

  PY_DESC --> REFRESH["Refresca GET /api/sources"]
  PY_DICT --> REFRESH
  REFRESH --> TOAST_DONE(["Alerta verde: ¡Todo al día!"])
```

---

## 4. Contratos e Invariantes de Ingeniería

- **Contrato único de estado (`ETL/estado.json`, `esquema_version: 1`):**
  - Precedencia de severidad en `GET /api/sources`: `fallida > datos_nuevos > vencida > sin_descarga > al_dia`.
  - **Conciliación cruzada:** si `estado.json` indica `al_dia` pero `LANDING_BASE_EXTERNA` está vacía, el BFF fuerza `sin_descarga`. Si existen archivos locales con `mtime >= corte_disponible`, concilia a `al_dia`.
- **Escritura atómica y staging:** ningún archivo parcial llega al Landing Zone; se descarga a archivo temporal / `.tmp`, se valida integridad (ZIP, columnas mínimas o filas) y luego se ejecuta `os.replace`.
- **Desacoplamiento 2-fases (`sync` vs `docs`):** evita timeouts HTTP en datasets grandes (ej. `REPS Servicios.csv` de ~162 MB) y mantiene la UI responsiva.
- **Extensibilidad:** para incorporar una nueva fuente:
  1. Registrar `<frente>/<fuente>/<subfuente>` en `LANDING_DATA_MAP` (`lib/config.ts`).
  2. Implementar el extractor con `--verificar`, `--archivos-dir` y `--meta-dir` escribiendo `ETL/estado.json`, `ETL/ejecuciones.jsonl` y `Guia/LEEME.txt`.
  3. Conectar el flujo en `app/api/update/route.ts`.
