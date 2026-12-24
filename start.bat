@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

set "ROOT_DIR=%~dp0"
set "BACKEND_PY=%ROOT_DIR%backend\.venv\Scripts\python.exe"
set "DIST_INDEX=%ROOT_DIR%frontend\dist\index.html"

echo ============================================
echo   Meeting Summary App - Production Launch
echo ============================================

if not exist "%BACKEND_PY%" (
    echo [INFO] Backend environment not found. Running build_backend.bat...
    call "%ROOT_DIR%build_backend.bat"
    if errorlevel 1 goto :error
)

if not exist "%DIST_INDEX%" (
    echo [INFO] Frontend build not found. Running build_frontend.bat...
    call "%ROOT_DIR%build_frontend.bat"
    if errorlevel 1 goto :error
)

echo.
echo [INFO] Starting FastAPI server serving API + built frontend...
echo   App:     http://127.0.0.1:8000
echo   API Doc: http://127.0.0.1:8000/docs
echo.

call "%ROOT_DIR%start_backend.bat"
endlocal
exit /b %errorlevel%

:error
echo [ERROR] Launch aborted because build failed.
pause
endlocal
exit /b 1