@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" studio.py --open
    goto done
)
where py >nul 2>&1
if not errorlevel 1 (
    py -3 studio.py --open
    goto done
)
where python >nul 2>&1
if not errorlevel 1 (
    python studio.py --open
    goto done
)
echo Python 3.10 ou superior nao encontrado. Consulte ABRIR-PRIMEIRO.md.
:done
if errorlevel 1 pause
endlocal
