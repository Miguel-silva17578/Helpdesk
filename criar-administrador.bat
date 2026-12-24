@echo off
cd /d "%~dp0"
set "DD=%LOCALAPPDATA%\Programs\DockerDesktop"
if not exist "%DD%\Docker Desktop.exe" set "DD=%ProgramFiles%\Docker\Docker"
set "PATH=%DD%\resources\bin;%PATH%"
echo Crie o administrador do helpdesk.
echo A senha precisa ter pelo menos 12 caracteres e nao aparece enquanto voce digita.
echo.
docker compose exec app python -m app.cli create-admin
echo.
pause
