@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

set "ROOT_DIR=%~dp0"
set "BACKEND_DIR=%ROOT_DIR%backend"

pushd "%BACKEND_DIR%" || goto :error

if not exist ".env" (
    if exist ".env.example" (
        echo [BACKEND] Creating .env from .env.example...
        copy /Y ".env.example" ".env" >nul || goto :error
    )
)

if not exist ".venv\Scripts\python.exe" (
    echo [BACKEND] Virtual environment missing. Running build_backend.bat...
    popd
    call "%ROOT_DIR%build_backend.bat"
    if errorlevel 1 goto :error
    pushd "%BACKEND_DIR%" || goto :error
)

echo [BACKEND] Starting Uvicorn on http://127.0.0.1:8000 ...
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
set "EXIT_CODE=%errorlevel%"

popd
endlocal
exit /b %EXIT_CODE%

:error
popd >nul 2>&1
echo [ERROR] Backend failed to start.
pause
endlocal
exit /b 1