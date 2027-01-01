@echo off
setlocal EnableExtensions

rem Campus Helpdesk native runtime check for Windows.
rem Checks every required native runtime software on this PC, lists what is missing
rem or incompatible, and directs the user to scripts\start-windows-docker.bat.

set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "ROOT=%%~fI"

set "DOUBLE_CLICKED=0"
set "C_RESET="
set "C_RED="
set "C_YELLOW="
set "ESC="
if "%NO_COLOR%"=="" for /f "tokens=1,2 delims=#" %%A in ('"prompt #$H#$E# & echo on & for %%B in (1) do rem"') do set "ESC=%%B"
if defined ESC set "C_RESET=%ESC%[0m"
if defined ESC set "C_RED=%ESC%[1;31m"
if defined ESC set "C_YELLOW=%ESC%[1;33m"

if not "%~1"=="" goto :after_dc_check
echo %cmdcmdline% | findstr /i /c:"/c \"\"%~f0\"" >nul 2>&1
if not errorlevel 1 set "DOUBLE_CLICKED=1"
:after_dc_check

if /i "%~1"=="-h" goto :usage
if /i "%~1"=="--help" goto :usage
if /i "%~1"=="/?" goto :usage

set "MISSING_COUNT=0"
set "MISSING_LIST=%TEMP%\campus-missing-runtimes-%RANDOM%.txt"
type nul >"%MISSING_LIST%"

call :add_missing "Operating system: native installer requires Linux x86_64 (Fedora 45) - detected Windows"

set "HAS_PY314=0"
py -3.14 -c "import sys; sys.exit(0 if sys.version_info[:2]==(3,14) else 1)" >nul 2>&1
if not errorlevel 1 set "HAS_PY314=1"
if "%HAS_PY314%"=="0" (
    python -c "import sys; sys.exit(0 if sys.version_info[:2]==(3,14) else 1)" >nul 2>&1
    if not errorlevel 1 set "HAS_PY314=1"
)
if "%HAS_PY314%"=="0" (
    python3.14 -c "import sys; sys.exit(0 if sys.version_info[:2]==(3,14) else 1)" >nul 2>&1
    if not errorlevel 1 set "HAS_PY314=1"
)
if "%HAS_PY314%"=="0" call :add_missing "Python 3.14"

call :check_cmd node "Node.js (node; version 22 recommended)"
call :check_cmd npm "npm (comes with Node.js 22)"
call :check_cmd curl.exe "curl"
call :check_cmd bash "bash shell"
call :check_cmd git "git"
call :check_cmd gcc "gcc compiler"
call :check_cmd make "make"
call :check_cmd ar "ar (GNU binutils)"
call :check_cmd tar "tar"
call :check_cmd xz "xz"
call :check_cmd rpm "rpm (Fedora package tool)"
call :check_cmd rpm2cpio "rpm2cpio (Fedora package tool)"
call :check_cmd cpio "cpio"
call :check_cmd sha256sum "sha256sum (GNU coreutils)"
call :check_cmd flock "flock (Linux util-linux)"

call :add_missing "Linux MariaDB shared library (libmariadb.so.3)"
if not exist "%ROOT%\.venv\m0\db\usr\sbin\mariadbd" call :add_missing "MariaDB 11.8.9 native Linux x86_64 runtime (.venv\m0\db)"
if not exist "%ROOT%\.venv\m0\redis-7.4.2\src\redis-server" call :add_missing "Redis 7.4.2 native Linux runtime (.venv\m0\redis-7.4.2)"
if not exist "%ROOT%\.venv\m0\bench\env\bin\python" call :add_missing "Frappe 16.68.0 / Helpdesk 16.4.0 native Bench environment (.venv\m0\bench)"

echo. 1>&2
echo %C_RED%[ERROR] You do not have the required runtime software to start the application natively on this device.%C_RESET% 1>&2
echo. 1>&2
echo %C_YELLOW%Missing or incompatible runtimes (%MISSING_COUNT% found^):%C_RESET% 1>&2
type "%MISSING_LIST%" 1>&2
del /q "%MISSING_LIST%" >nul 2>&1
echo. 1>&2
echo %C_YELLOW%Choose an option:%C_RESET% 1>&2
echo   1^) See how to install the required runtimes (requires Fedora 45 Linux x86_64 or WSL2^) 1>&2
echo   2^) Run the Docker launcher instead (scripts\start-windows-docker.bat^) 1>&2
echo   3^) Exit 1>&2
set "CHOICE=3"
set /p "CHOICE=Enter choice [1/2/3]: "
if "%CHOICE%"=="1" goto :show_install_notes
if "%CHOICE%"=="2" goto :run_docker
exit /b 1

:show_install_notes
echo. 1>&2
echo Native non-container setup fetches Fedora 45 Linux x86_64 RPMs and Debian x86_64 MariaDB binaries. 1>&2
echo It cannot run directly on Windows. On a Fedora 45 Linux x86_64 host or WSL2 distro, run: 1>&2
echo   sudo dnf install -y python3 python3.14 nodejs nodejs-npm curl util-linux-core mariadb-connector-c git gcc make binutils tar xz rpm cpio coreutils 1>&2
echo Or run Docker Desktop right here on Windows: 1>&2
echo   scripts\start-windows-docker.bat 1>&2
if "%DOUBLE_CLICKED%"=="1" (
    echo.
    pause
)
exit /b 1

:run_docker
echo Switching to Docker launcher (scripts\start-windows-docker.bat^)... 1>&2
call "%SCRIPT_DIR%start-windows-docker.bat"
set "DOCKER_RC=%ERRORLEVEL%"
if "%DOUBLE_CLICKED%"=="1" (
    echo.
    pause
)
exit /b %DOCKER_RC%

:check_cmd
where %~1 >nul 2>&1
if errorlevel 1 call :add_missing "%~2"
exit /b 0

:add_missing
set /a MISSING_COUNT+=1
>>"%MISSING_LIST%" echo   %C_RED%-%C_RESET% %~1
exit /b 0

:usage
echo Usage: scripts\start-windows-native.bat
echo.
echo Checks whether this Windows PC has the required runtimes to start Campus
echo Helpdesk natively (without Docker). Because native setup requires Fedora 45
echo Linux x86_64 binaries, every missing or incompatible runtime is listed and
echo you are directed to scripts\start-windows-docker.bat instead.
exit /b 0
