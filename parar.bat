@echo off
cd /d "%~dp0"
set "DD=%LOCALAPPDATA%\Programs\DockerDesktop"
if not exist "%DD%\Docker Desktop.exe" set "DD=%ProgramFiles%\Docker\Docker"
set "PATH=%DD%\resources\bin;%PATH%"
docker compose down
echo.
echo Helpdesk parado. Os dados continuam salvos.
pause
