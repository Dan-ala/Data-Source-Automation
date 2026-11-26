@echo off
REM ============================================================================
REM Programador de Verificacion Periodica CADIT - UNIMINUTO (DSA)
REM Ejecutar desde Windows Task Scheduler (ej. semanal o diario).
REM Verifica fuentes de Datos Abiertos y OLE en modo solo lectura/check-only.
REM ============================================================================

setlocal
set "ROOT_DIR=%~dp0.."

echo [CADIT DSA] Iniciando verificacion de Datos Abiertos (9 fuentes)...
pushd "%ROOT_DIR%\datos_abiertos_downloader\backend"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m app.cli --cadit-sync --all --check-only
) else (
    python -m app.cli --cadit-sync --all --check-only
)
popd

echo.
echo [CADIT DSA] Iniciando verificacion de OLE...
pushd "%ROOT_DIR%\extractores\ole"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" main.py --verificar
) else (
    python main.py --verificar
)
popd

echo.
echo [CADIT DSA] Verificacion completada. Revisa el tablero web para ver alertas.
endlocal
