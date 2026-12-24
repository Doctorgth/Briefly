@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

set "BACKEND_DIR=%~dp0backend"
pushd "%BACKEND_DIR%" || goto :error

echo [BACKEND] Checking Python...
where python >nul 2>&1 || goto :no_python

if not exist ".env" (
    if exist ".env.example" (
        echo [BACKEND] Creating .env from .env.example...
        copy /Y ".env.example" ".env" >nul || goto :error
    )
)

if not exist ".venv\Scripts\python.exe" (
    echo [BACKEND] Creating virtual environment in backend\.venv...
    python -m venv ".venv" || goto :error
)

echo [BACKEND] Upgrading pip...
".venv\Scripts\python.exe" -m pip install --upgrade pip || goto :error

echo [BACKEND] Installing requirements from requirements.txt...
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :error

echo [BACKEND] Verifying Python syntax...
".venv\Scripts\python.exe" -m compileall -q app || goto :error

echo [BACKEND] Verifying critical imports...
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, pydantic, pydantic_settings, httpx, tiktoken, dotenv" || goto :error

popd
echo [BACKEND] Build completed successfully.
endlocal
exit /b 0

:no_python
echo [ERROR] Python not found in PATH. Install Python 3.10+.
:error
popd >nul 2>&1
echo [ERROR] Backend build failed.
endlocal
exit /b 1
