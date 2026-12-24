@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

set "ROOT_DIR=%~dp0"
set "EXIT_CODE=0"

echo ============================================
echo   [1/2] Backend tests (pytest)
echo ============================================
if not exist "%ROOT_DIR%backend\.venv\Scripts\python.exe" (
    call "%ROOT_DIR%build_backend.bat"
    if errorlevel 1 (
        set "EXIT_CODE=1"
        goto :frontend_tests
    )
)

pushd "%ROOT_DIR%"
"%ROOT_DIR%backend\.venv\Scripts\python.exe" -m pytest tests/backend -v
if errorlevel 1 set "EXIT_CODE=1"
popd

:frontend_tests
echo.
echo ============================================
echo   [2/2] Frontend tests (vitest)
echo ============================================
pushd "%ROOT_DIR%frontend"
if not exist "node_modules" (
    call npm install || (
        set "EXIT_CODE=1"
        popd
        goto :summary
    )
)
call npm test
if errorlevel 1 set "EXIT_CODE=1"
popd

:summary
echo.
if "%EXIT_CODE%"=="0" (
    echo [OK] All tests passed!
) else (
    echo [FAIL] Some tests failed.
)

pause
endlocal
exit /b %EXIT_CODE%