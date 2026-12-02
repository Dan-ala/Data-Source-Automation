# Data Sources Automation (DSA) — CADIT UNIMINUTO

Plataforma oficial de monitoreo, trazabilidad documental y descarga automatizada de fuentes externas de información de la **Unidad CADIT** (*Conocimiento, Analítica, Datos, IA y Transformación Digital*) perteneciente a la **Vicerrectoría Académica (VAC)** y la **Oficina de Estudios y Diseños Estratégicos (OEDE)** de **UNIMINUTO**.

> **Documentación técnica:**
> - Arquitectura y flujo de datos: [docs/flujo_de_datos_y_arquitectura.md](./docs/flujo_de_datos_y_arquitectura.md)
> - Manual técnico y de usuario: [MANUAL_TECNICO_Y_USUARIO.md](./MANUAL_TECNICO_Y_USUARIO.md)
> - Contexto histórico del proyecto: [CONTEXTO_PROYECTO.md](./CONTEXTO_PROYECTO.md)

---

## Arquitectura Dual: Datos Puros + Trazabilidad

El sistema separa estrictamente los datos crudos de su metadata operativa en dos repositorios espejo organizados por `<frente>/<fuente>/<subfuente>`:

- **Landing Zone (Datos Puros):** `G- Storage OEDE - VAC - LANDING_BASE_EXTERNA`  
  Almacena **únicamente** los archivos de datos descargados (`.csv`, `.parquet`, `.xls`, `.zip`, `.pdf`), listos para consumo de pipelines y BI.
- **Trazabilidad (`TRAZABILIDAD_DSA`):** `G- Storage OEDE - VAC - TRAZABILIDAD_DSA`  
  Almacena `ETL/` (`estado.json`, `ejecuciones.jsonl`, manifiestos), `Guia/` (`LEEME.txt`, `DESCRIPCION_GENERAL_*.md`) y `Diccionarios/` (`DICCIONARIO_DATOS_*.md`).
- **Detección multi-entorno (`lib/config.ts`):** resuelve automáticamente las rutas en PC institucional y laptop, con soporte opcional en `.env.local` para `EXTERNAL_LANDING_PATH`, `EXTERNAL_TRAZABILIDAD_PATH` y `EXTERNAL_FUENTES_PATH`.

---

## Los 5 Frentes Oficiales (27 Fuentes Activas)

| Frente | Color | Fuentes Incluidas |
| :--- | :--- | :--- |
| **Frente Educación** | `border-blue-600` | `SINEB`, `SPADIES`, `SNIES`, `ICETEX`, `ICFES` *(5 pruebas)*, `SENA`, `EDUCACIÓN SUPERIOR LATAM`, `OLE` |
| **Frente Territorio** | `border-pink-500` | `IDIC`, `IDC`, `RUES`, `DANE` *(6 sub-fuentes)*, `DIAN`, `ESTADÍSTICAS VITALES`, `GEOPORTAL DANE`, `TERRIDATA - DNP`, `PLANES DE DESARROLLO` |
| **Frente Innovación** | `border-emerald-500` | `SECOP`, `MINTIC`, `PATENTES - SIC`, `SGR`, `MINCIENCIAS`, `CONVOCATORIAS` |
| **Frente Empleo** | `border-orange-500` | `SERVICIO PÚBLICO DE EMPLEO`, `SIMO - CNSC` |
| **Frente Servicios** | `border-sky-400` | `REPS - SALUD`, `REGISTRO NACIONAL DE TURISMO` |

---

## Extractores y Flujo Automatizado (`check → confirm → sync → docs`)

1. **Pre-verificación (`check`):** consulta disponibilidad de cortes sin descargar archivos.
2. **Confirmación (`SyncConfirmModal`):** muestra origen, corte actual vs. nuevo corte y solicita confirmación explícita.
3. **Descarga atómica (`sync`):** descarga en staging temporal, valida esquema/integridad, mueve los datos puros a `LANDING_BASE_EXTERNA` y actualiza `ETL/estado.json`, `ETL/ejecuciones.jsonl` y `Guia/LEEME.txt` en `TRAZABILIDAD_DSA`.
4. **Documentación en 2.º plano (`docs`):** ejecuta [scripts/descripcion_general.py](./scripts/descripcion_general.py) y [scripts/generar_diccionario.py](./scripts/generar_diccionario.py) para actualizar `DESCRIPCION_GENERAL_*.md` y `DICCIONARIO_DATOS_*.md`.

### Extractores activos
- **Datos Abiertos (`datos_abiertos_downloader/`):** `SINEB`, `ICETEX`, `SENA`, `RUES`, `MINTIC`, `PATENTES_SIC`, `TURISMO` (Socrata API + DuckDB Parquet ZSTD).
- **OLE (`extractores/ole/`):** cubos OLAP de movilidad laboral y salarios (Playwright).
- **CONVOCATORIAS (`extractores/convocatorias/`):** portal Minciencias.
- **REPS (`extractores/reps/`):** 7 módulos diarios de MinSalud (librería estándar HTTP/WebForms con streaming).
- **TerriData (`extractores/terridata/`):** descarga completa TXT ZIP del DNP vía `curl.exe` + validación ZIP.

---

## Inicio Rápido

### Prerrequisitos
- **Node.js:** v18.17+ / v20+ / v22+
- **Python:** 3.10+ (entornos `.venv` en `datos_abiertos_downloader/backend/` y `extractores/convocatorias/`)

### Ejecución del Tablero Web
```powershell
npm install
npm run dev
```
Abrir en el navegador: **`http://localhost:3000`** (o en red local con `npx next dev -H 0.0.0.0 -p 3000`).

---

## Licencia y Derechos
© 2026 Corporación Universitaria Minuto de Dios — **UNIMINUTO**.  
Desarrollado para la **Unidad CADIT** (Vicerrectoría Académica / OEDE).
