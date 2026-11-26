# Manual Técnico y de Usuario — Data Sources Automation (DSA) · CADIT UNIMINUTO

Sistema institucional de **adquisición, verificación, documentación automática (`LEEME.txt`) y monitoreo web** de fuentes de datos externas para el **Motor de Inteligencia de Mercado** y **Antena** de **CADIT UNIMINUTO**.

---

## 1. Arquitectura del Sistema

El repositorio unifica tres componentes desacoplados que operan en modo **local-first** sobre la carpeta institucional `FUENTES_T` (OneDrive / SharePoint):

| Componente | Ruta | Tecnología | Función |
|---|---|---|---|
| **Tablero Web (Dashboard)** | `app/`, `components/`, `types/`, `lib/` | Next.js 14 (TypeScript) + Tailwind CSS | Consulta en **solo lectura** de `FUENTES_T`, KPIs, filtros, visores de `LEEME` y `Diccionarios`, modales de sub-fuentes (**DANE** / **ICFES**) y disparador de verificación/sincronización con confirmación previa. |
| **Extractor Datos Abiertos (Grupo A)** | `datos_abiertos_downloader/backend/` | Python 3.13 + FastAPI + `httpx` + DuckDB (Parquet ZSTD) | Consulta `rows_updated_at` en portales Socrata (`datos.gov.co`), descarga datasets nuevos en `Archivos/`, escribe `ETL/estado.json`, `ETL/ejecuciones.jsonl` y actualiza `Guia/LEEME.txt`. |
| **Extractor OLE (Grupo C)** | `extractores/ole/` | Python 3.13 + Playwright + Tkinter | Extrae cubos OLAP (O3 Web) de movilidad laboral y salarios, consolida en UTF-8 con BOM, verifica cortes (`--verificar`) y genera `estado.json`, `ejecuciones.jsonl` y `Guia/LEEME.txt`. |

### Estructura estándar de cada fuente en `FUENTES_T`
```text
<FUENTE>/
├── Archivos/       # Descargas originales (CSV, XLSX, Parquet, PDF)
├── ETL/            # Scripts de transformación, estado.json y ejecuciones.jsonl
├── Diccionarios/   # DICCIONARIO_DATOS_*.md
├── Guia/           # LEEME.txt y DESCRIPCION_GENERAL_*.md
└── Procesados/     # Salidas limpias o Markdowns convertidos (pdf-md)
```

---

## 2. Instalación y Puesta en Marcha

### A. Tablero Web (Next.js)
```powershell
npm install
npm run dev
```
Abrir en el navegador: `http://localhost:3000` (también funciona en móvil con vista acordeón compacta).

> **Configuración de ruta `FUENTES_T`:** El sistema detecta automáticamente las rutas institucionales en `lib/config.ts` (`PC Universidad` o `Laptop`). Si se requiere otra ruta, definir `EXTERNAL_FUENTES_PATH` en `.env.local`.

### B. Extractor de Datos Abiertos (`datos_abiertos_downloader`)
```powershell
cd datos_abiertos_downloader\backend
.\.venv\Scripts\python.exe -m pytest tests\test_cadit_sync.py tests\test_socrata.py -v
```
Comandos CLI disponibles:
```powershell
# Verificar las 9 fuentes sin descargar
.\.venv\Scripts\python.exe -m app.cli --cadit-sync --all --check-only

# Sincronizar una fuente puntual (ej. MINTIC)
.\.venv\Scripts\python.exe -m app.cli --cadit-sync --source MINTIC
```

### C. Extractor OLE (`extractores/ole`)
```powershell
cd extractores\ole
python main.py --verificar          # Verifica cortes disponibles sin descargar
python main.py --cli --departamento Colombia --anio 2023
python main.py                      # Abre interfaz gráfica (GUI)
```

---

## 3. Manual de Usuario del Tablero Web

1. **KPIs Superiores:** Muestran **Total Fuentes (28)**, **Al Día**, **Desactualizadas** y **Con Fallo**. Hacer clic en cualquier KPI filtra inmediatamente las fuentes por ese estado.
2. **Grupos Temáticos (6 pestañas):**
   - **Blue** (8): `SINEB`, `SPADIES`, `SNIES`, `ICETEX`, `ICFES`, `SENA`, `EDUCACIÓN SUPERIOR LATAM`, `OLE`.
   - **Pink** (7): `IDIC`, `IDC`, `RUES`, `DANE`, `DIAN`, `ESTADÍSTICAS VITALES`, `GEOPORTAL DANE`.
   - **Green** (6): `SECOP`, `MINTIC`, `PATENTES - SIC`, `SGR`, `MINCIENCIAS`, `CONVOCATORIAS`.
   - **Red** (2): `TERRIDATA - DNP`, `PLANES DE DESARROLLO`.
   - **Orange** (3): `SERVICIO PÚBLICO DE EMPLEO`, `SIMO - CNSC`, `GOOGLE TRENDS`.
   - **Sky Blue** (2): `REPS - SALUD`, `REGISTRO NACIONAL DE TURISMO`.
3. **Sub-fuentes (DANE e ICFES):** Haz clic en **"Ver 6 sub-fuentes de DANE"** o **"Ver 5 sub-fuentes de ICFES"** para inspeccionar sus carpetas, fechas y abrir su `LEEME` o `Diccionario`.
4. **Evaluar Datos Abiertos:** El botón amarillo superior **"Evaluar Datos Abiertos"** verifica en vivo contra `datos.gov.co` cuáles de las 9 fuentes están al día, desactualizadas o con fallo.
5. **Sincronizar Fuente (con confirmación previa):**
   - Al pulsar **"Sincronizar Fuente"** en cualquier fuente automatizada (**OLE** o **Datos Abiertos**), el sistema primero consulta si existen datos nuevos (`check`).
   - Si hay actualizaciones pendientes, abre un **modal de confirmación** indicando el origen exacto (ej. URL de `datos.gov.co`), el corte actual vs. nuevo corte y las rutas a actualizar. Solo descarga si confirmas.
6. **Documentación en solo lectura:** Usa **Ver LEEME** y **Ver Diccionario** en cualquier tarjeta para leer la documentación directamente desde `FUENTES_T`.

---

## 4. Programador de Tareas Periódicas (Windows Task Scheduler)

Se incluye el script `scripts/verificar_fuentes.bat`, listo para ejecutarse periódicamente sin intervención humana:
1. Abrir **Programador de tareas** en Windows (`taskschd.msc`).
2. Crear tarea básica → desencadenador semanal o diario.
3. Acción: **Iniciar un programa** → seleccionar `scripts\verificar_fuentes.bat`.

---

## 5. Cómo Incorporar una Fuente Nueva (Anexo D)

1. Confirmar que la fuente es oficial, revisar sus términos de uso y marcar si contiene datos personales (**Ley 1581 de 2012**) en `docs/inventario_fuentes_cadit.csv`.
2. Crear la carpeta en `FUENTES_T` con los 5 módulos (`Archivos/`, `ETL/`, `Diccionarios/`, `Guia/`, `Procesados/`).
3. **Si es de Datos Abiertos (`datos.gov.co`):** agregar una entrada en `datos_abiertos_downloader/backend/app/core/sources_catalog.json` con su carpeta, frecuencia e IDs `xxxx-xxxx`, y mapear su `id` en `DATOS_ABIERTOS_MAP` y `SOURCE_FOLDER_MAP` dentro de `app/api/update/route.ts`.
4. **Si es un extractor personalizado (Grupo B/C):** implementar el módulo en `extractores/<nombre>/` escribiendo `ETL/estado.json` (con `esquema_version: 1`, `estado` y `productos`) y `Guia/LEEME.txt`.
5. Registrar la fuente en `TARGET_SOURCES` (`app/api/sources/route.ts`), `FALLBACK_SOURCES` (`app/page.tsx`) y `SOURCE_MAP` (`app/api/doc/route.ts`).
6. Verificar compilación con `npx tsc --noEmit` y comprobar en `http://localhost:3000` que aparece con su estado, `LEEME` y `Diccionario`.
