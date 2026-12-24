@echo off
setlocal

set "FRONTEND_DIR=%~dp0frontend"
pushd "%FRONTEND_DIR%" || goto :error

echo [FRONTEND] Checking npm...
where npm >nul 2>&1 || goto :no_npm

if not exist "node_modules" (
    echo [FRONTEND] Installing npm dependencies...
    call npm install || goto :error
)

echo [FRONTEND] Running type-check and Vite production build...
call npm run build || goto :error

if not exist "dist\index.html" (
    echo [ERROR] Build finished but dist\index.html was not generated.
    goto :error
)

popd
echo [FRONTEND] Build completed successfully. Output: frontend\dist
endlocal
exit /b 0

:no_npm
echo [ERROR] Node.js / npm not found in PATH. Install Node.js 18+.
:error
popd >nul 2>&1
echo [ERROR] Frontend build failed.
endlocal
exit /b 1
