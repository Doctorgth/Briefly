@echo off
setlocal

set "ROOT_DIR=%~dp0"

echo ============================================
echo   Building Backend and Frontend
echo ============================================

call "%ROOT_DIR%build_backend.bat"
if errorlevel 1 goto :error

echo.
call "%ROOT_DIR%build_frontend.bat"
if errorlevel 1 goto :error

echo.
echo [OK] Build finished successfully.
echo Run start.bat to launch the application.
endlocal
exit /b 0

:error
echo.
echo [ERROR] Build failed. Check the messages above.
endlocal
exit /b 1
