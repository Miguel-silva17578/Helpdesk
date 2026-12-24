@echo off
cd /d "%~dp0"
set "DD=%LOCALAPPDATA%\Programs\DockerDesktop"
if not exist "%DD%\Docker Desktop.exe" set "DD=%ProgramFiles%\Docker\Docker"
set "PATH=%DD%\resources\bin;%PATH%"
if not exist .env (
  echo Falta o arquivo .env. Copie o .env.example para .env e defina a senha do banco.
  pause
  exit /b 1
)
if not exist "%DD%\Docker Desktop.exe" (
  echo O Docker Desktop nao foi encontrado. Instale-o e tente de novo.
  pause
  exit /b 1
)
docker info >nul 2>&1
if not errorlevel 1 goto pronto
echo Abrindo o Docker Desktop, aguarde...
start "" "%DD%\Docker Desktop.exe"
set /a N=0
:espera
ping -n 4 127.0.0.1 >nul
docker info >nul 2>&1
if not errorlevel 1 goto pronto
set /a N+=1
if %N% lss 40 goto espera
echo O Docker Desktop nao abriu. Abra-o pelo menu Iniciar e tente de novo.
pause
exit /b 1
:pronto
docker compose up -d --wait
if errorlevel 1 (
  echo O helpdesk nao iniciou. Veja a mensagem acima.
  pause
  exit /b 1
)
set "PORTA=8000"
for /f "tokens=2 delims=:" %%P in ('docker compose port app 8000') do set "PORTA=%%P"
start "" http://localhost:%PORTA%
