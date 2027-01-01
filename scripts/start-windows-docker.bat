@echo off
setlocal EnableExtensions EnableDelayedExpansion

rem Campus Helpdesk Docker launcher for Windows (CMD / PowerShell / Explorer double-click).
rem Uses Docker Desktop with Linux containers. Auto-skips bootstrap/rebuild on repeat runs.
rem Never prints .env values or API tokens. Displays fictional local demo passwords from demo-accounts.json.

set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "ROOT=%%~fI"
cd /d "%ROOT%" || goto :fail_cd

set "ENV_FILE=%ROOT%\.env"
set "ROSTER_CSV=%ROOT%\scripts\fixtures\demo-campus-roster.csv"
set "CREDENTIALS_DEST=%ROOT%\private\demo-accounts.json"

set "ACTION=start"
set "FORCE_SETUP=0"
set "FORCE_REBUILD=0"
set "SKIP_SETUP=0"
set "NO_BUILD=0"
set "NO_ROSTER=0"
set "NO_SEED=0"
set "CALLER_BIND_IP=%CAMPUS_BIND_IP%"
set "CALLER_PORT=%CAMPUS_PORT%"
set "CALLER_PROJ=%COMPOSE_PROJECT_NAME%"
set "BIND_IP="
set "APP_PORT="
set "APP_URL="
set "PYTHON_CMD="
set "COMPOSE="
set "DOUBLE_CLICKED=0"
set "C_RESET="
set "C_BOLD="
set "C_DIM="
set "C_RED="
set "C_GREEN="
set "C_YELLOW="
set "C_CYAN="
if "%NO_COLOR%"=="" (
    for /f "tokens=1,2 delims=#" %%A in ('"prompt #$H#$E# & echo on & for %%B in (1) do rem"') do set "ESC=%%B"
    if defined ESC (
        set "C_RESET=!ESC![0m"
        set "C_BOLD=!ESC![1m"
        set "C_DIM=!ESC![2m"
        set "C_RED=!ESC![1;31m"
        set "C_GREEN=!ESC![1;32m"
        set "C_YELLOW=!ESC![1;33m"
        set "C_CYAN=!ESC![1;36m"
    )
)


if "%~1"=="" (
    echo !cmdcmdline! | findstr /i /c:"/c \"\"%~f0\"" >nul 2>&1
    if not errorlevel 1 set "DOUBLE_CLICKED=1"
)

:parse_args
if "%~1"=="" goto :args_done
if /i "%~1"=="--setup" (
    set "FORCE_SETUP=1"
    shift
    goto :parse_args
)
if /i "%~1"=="--rebuild" (
    set "FORCE_REBUILD=1"
    set "FORCE_SETUP=1"
    shift
    goto :parse_args
)
if /i "%~1"=="--skip-setup" (
    set "SKIP_SETUP=1"
    shift
    goto :parse_args
)
if /i "%~1"=="--no-build" (
    set "NO_BUILD=1"
    shift
    goto :parse_args
)
if /i "%~1"=="--no-roster" (
    set "NO_ROSTER=1"
    shift
    goto :parse_args
)
if /i "%~1"=="--no-seed" (
    set "NO_SEED=1"
    shift
    goto :parse_args
)
if /i "%~1"=="--stop" (
    if "%ACTION%"=="status" (
        set "ERR_MSG=Cannot use --stop and --status together."
        goto :fail
    )
    set "ACTION=stop"
    shift
    goto :parse_args
)
if /i "%~1"=="--status" (
    if "%ACTION%"=="stop" (
        set "ERR_MSG=Cannot use --stop and --status together."
        goto :fail
    )
    set "ACTION=status"
    shift
    goto :parse_args
)
if /i "%~1"=="-h" goto :usage
if /i "%~1"=="--help" goto :usage
if /i "%~1"=="/?" goto :usage
set "ERR_MSG=Unknown option: %~1. Run scripts\start-windows-docker.bat --help to see supported options."
goto :fail

:usage
echo Usage: scripts\start-windows-docker.bat [options]
echo.
echo Start Campus Helpdesk on Windows using Docker Desktop (Linux containers).
echo You can also double-click start-windows-docker.bat in File Explorer.
echo.
echo Requires at least 4 GB RAM (or 4 GB swap) allocated to Docker Desktop / WSL2.
echo First run builds pinned Frappe/Helpdesk assets (several minutes).
echo Repeat runs skip bootstrap and rebuilds automatically and start quickly.
echo.
echo Options:
echo   --setup       Force re-running the idempotent Frappe/Helpdesk bootstrap.
echo   --rebuild     Force rebuilding all container images and re-running setup.
echo   --skip-setup  Never run the setup bootstrap.
echo   --no-build    Never rebuild container images.
echo   --no-roster   Skip loading the fictional demo roster when empty.
echo   --no-seed     Skip loading the repeatable fictional reviewer scenario.
echo   --status      Show Docker Compose container status.
echo   --stop        Stop containers (keeps databases and private files).
echo   -h, --help    Show this help message.
exit /b 0

:args_done
if "%FORCE_SETUP%"=="1" if "%SKIP_SETUP%"=="1" (
    set "ERR_MSG=Cannot use --setup/--rebuild and --skip-setup together."
    goto :fail
)
if "%FORCE_REBUILD%"=="1" if "%NO_BUILD%"=="1" (
    set "ERR_MSG=Cannot use --rebuild and --no-build together."
    goto :fail
)

call :detect_docker
if errorlevel 1 goto :fail

if "%ACTION%"=="stop" (
    echo Stopping Campus Helpdesk containers (databases and private files preserved^)...
    %COMPOSE% --profile application stop
    if errorlevel 1 (
        set "ERR_MSG=Failed to stop containers."
        goto :fail
    )
    goto :done_ok
)

if "%ACTION%"=="status" (
    %COMPOSE% --profile application ps -a
    if errorlevel 1 (
        set "ERR_MSG=Failed to query container status."
        goto :fail
    )
    goto :done_ok
)

if not exist "%ROOT%\compose.yaml" (
    set "ERR_MSG=compose.yaml was not found in %ROOT%."
    goto :fail
)

call :detect_python

if not exist "%ENV_FILE%" (
    if "%PYTHON_CMD%"=="" (
        set "ERR_MSG=Python 3 is required once to generate .env via scripts\init_env.py. Install Python 3 or copy .env.example to .env and fill in random secrets."
        goto :fail
    )
    echo %C_CYAN%==^>%C_RESET% Generating private .env configuration...
    %PYTHON_CMD% "%ROOT%\scripts\init_env.py"
    if errorlevel 1 (
        set "ERR_MSG=Failed to generate .env using scripts\init_env.py."
        goto :fail
    )
    call :lock_private_file "%ENV_FILE%"
) else (
    echo %C_CYAN%==^>%C_RESET% Preserving existing .env configuration.
)

call :resolve_url
if errorlevel 1 goto :fail

set "TMP_ERR=%TEMP%\campus-compose-err-%RANDOM%.log"
%COMPOSE% --profile bootstrap --profile application config -q 2>"%TMP_ERR%"
if errorlevel 1 (
    echo.
    echo %C_RED%[ERROR]%C_RESET% compose.yaml or .env validation failed.
    type "%TMP_ERR%" 1>&2
    del /q "%TMP_ERR%" >nul 2>&1
    set "ERR_MSG=Check .env against .env.example. Keep existing database passwords if volumes already exist."
    goto :fail
)
del /q "%TMP_ERR%" >nul 2>&1

rem PROJ is resolved from caller env or .env in :resolve_url.

set "FE_STATE="
for /f "delims=" %%C in ('%COMPOSE% --profile application ps -q frontend 2^>nul') do (
    if "!FE_STATE!"=="" (
        for /f "delims=" %%X in ('docker inspect --format "{{.State.Status}}" "%%C" 2^>nul') do set "FE_STATE=%%X"
    )
)
if not "%FE_STATE%"=="running" (
    call :check_port_free
    if errorlevel 1 goto :fail
)

set "NEED_SETUP=0"
set "NEED_BENCH_BUILD=0"
set "NEED_APP_BUILD=0"

if "%SKIP_SETUP%"=="0" (
    if "%FORCE_SETUP%"=="1" (
        set "NEED_SETUP=1"
    ) else (
        call :check_handoff_ready
        if errorlevel 1 (
            set "NEED_SETUP=1"
        ) else (
            echo %C_GREEN%[OK]%C_RESET% Existing Frappe/Helpdesk bootstrap found (skipping setup; pass --setup to re-run^).
        )
    )
)

if "%NO_BUILD%"=="0" (
    if "%NEED_SETUP%"=="1" (
        if "%FORCE_REBUILD%"=="1" (
            set "NEED_BENCH_BUILD=1"
        ) else (
            docker image inspect campus-helpdesk-bench:local >nul 2>&1
            if errorlevel 1 set "NEED_BENCH_BUILD=1"
        )
    )
    if "%FORCE_REBUILD%"=="1" (
        set "NEED_APP_BUILD=1"
    ) else (
        call :check_app_images_exist
        if errorlevel 1 (
            set "NEED_APP_BUILD=1"
        ) else (
            echo %C_GREEN%[OK]%C_RESET% Existing application images found (skipping rebuild; pass --rebuild to rebuild^).
        )
    )
)

if "%NEED_BENCH_BUILD%"=="1" (
    echo %C_CYAN%==^>%C_RESET% Building Frappe/Helpdesk base image (first run only; takes several minutes^)...
    call :run_step "build setup image" %COMPOSE% --profile bootstrap build setup
    if errorlevel 1 goto :fail_diagnosed
)

if "%NEED_SETUP%"=="1" (
    echo %C_CYAN%==^>%C_RESET% Running Frappe/Helpdesk site bootstrap (first run clones pinned sources and builds UI assets^)...
    call :run_step "bootstrap Frappe/Helpdesk site" %COMPOSE% --profile bootstrap run --rm -T setup
    if errorlevel 1 goto :fail_diagnosed
)

echo %C_CYAN%==^>%C_RESET% Starting Campus Helpdesk services...
if "%NEED_APP_BUILD%"=="1" (
    call :run_step "start application containers" %COMPOSE% --profile application up -d --build
) else if "%NO_BUILD%"=="1" (
    call :run_step "start application containers" %COMPOSE% --profile application up -d --no-build
) else (
    call :run_step "start application containers" %COMPOSE% --profile application up -d
)
if errorlevel 1 goto :fail_diagnosed

call :wait_for_login
if errorlevel 1 goto :fail_diagnosed

if not exist "%ROOT%\private" mkdir "%ROOT%\private" >nul 2>&1
%COMPOSE% --profile application cp django:/var/lib/campus/demo-accounts.json private\demo-accounts.json
if errorlevel 1 (
    echo.
    echo --- Last 40 lines from service "django" --- 1>&2
    %COMPOSE% --profile application logs --no-color --tail=40 django 1>&2
    set "ERR_MSG=Could not copy demo credentials from the django container."
    goto :fail
)
call :lock_private_file "%CREDENTIALS_DEST%"

if "%NO_ROSTER%"=="0" (
    %COMPOSE% --profile application exec -T django python backend/manage.py shell -c "import sys; from accounts.models import CampusEnrollment; sys.exit(0 if CampusEnrollment.objects.exists() else 1)" >nul 2>&1
    if not errorlevel 1 (
        echo %C_GREEN%[OK]%C_RESET% Existing campus roster preserved.
    ) else (
        echo %C_CYAN%==^>%C_RESET% Loading fictional demo campus roster...
        %COMPOSE% --profile application exec -T django python backend/manage.py import_campus_roster /dev/stdin < "%ROSTER_CSV%"
        if errorlevel 1 (
            echo.
            echo --- Last 30 lines from service "django" --- 1>&2
            %COMPOSE% --profile application logs --no-color --tail=30 django 1>&2
            set "ERR_MSG=Failed to import scripts\fixtures\demo-campus-roster.csv."
            goto :fail
        )
    )
)

if "%NO_SEED%"=="0" (
    echo %C_CYAN%==^>%C_RESET% Loading repeatable fictional reviewer scenario...
    %COMPOSE% --profile application exec -T -e CAMPUS_TEST_ORIGIN=http://127.0.0.1:8081 -e CAMPUS_DEMO_CREDENTIAL_FILE=/var/lib/campus/demo-accounts.json django python scripts/supplement/seed_demo.py
    if errorlevel 1 (
        echo.
        echo --- Last 30 lines from service "django" --- 1>&2
        %COMPOSE% --profile application logs --no-color --tail=30 django 1>&2
        echo --- Last 30 lines from service "web" --- 1>&2
        %COMPOSE% --profile application logs --no-color --tail=30 web 1>&2
        set "ERR_MSG=Failed to load the fictional reviewer scenario via scripts\supplement\seed_demo.py."
        goto :fail
    )
)

echo.
echo %C_GREEN%Campus Helpdesk is ready at %APP_URL%%C_RESET%
echo %C_DIM%Fictional demo credentials (private file^):%C_RESET% %CREDENTIALS_DEST%
echo %C_BOLD%Accounts (fictional local demo only^):%C_RESET%
call :print_accounts
echo %C_YELLOW%Stop:%C_RESET% scripts\start-windows-docker.bat --stop

:done_ok
if "%DOUBLE_CLICKED%"=="1" (
    echo.
    pause
)
exit /b 0

rem ---------------------------------------------------------------------------
rem Helper subroutines
rem ---------------------------------------------------------------------------

:lock_private_file
if not exist "%~1" exit /b 0
if "%USERNAME%"=="" exit /b 0
set "ACL_USER=%USERNAME%"
if not "%USERDOMAIN%"=="" set "ACL_USER=%USERDOMAIN%\%USERNAME%"
icacls "%~1" /inheritance:r /grant:r "%ACL_USER%:F" >nul 2>&1
if errorlevel 1 echo %C_YELLOW%Warning:%C_RESET% Could not tighten Windows permissions on %~1. Verify access with icacls. 1>&2
exit /b 0

:print_accounts
if "%PYTHON_CMD%"=="" goto :print_accounts_fallback
if not exist "%CREDENTIALS_DEST%" goto :print_accounts_fallback
%PYTHON_CMD% -c "import json, pathlib, sys; c = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8')); [print('  - ' + sys.argv[2] + k + '@example.com' + sys.argv[5] + '  |  password: ' + sys.argv[3] + str(c.get(k, '<missing>')) + sys.argv[5] + '  ' + sys.argv[4] + '(' + lbl + ')' + sys.argv[5]) for k, lbl in [('student01', 'Student'), ('student02', 'Student - isolation check'), ('staff01', 'Staff - shared requester UI'), ('support01', 'Support'), ('admin01', 'Admin at /admin/')]]" "%CREDENTIALS_DEST%" "%C_CYAN%" "%C_GREEN%" "%C_DIM%" "%C_RESET%"
if not errorlevel 1 exit /b 0
:print_accounts_fallback
echo   - student01@example.com (Student^)
echo   - student02@example.com (Student - isolation check^)
echo   - staff01@example.com   (Staff - shared requester UI^)
echo   - support01@example.com (Support^)
echo   - admin01@example.com   (Admin at /admin/^)
echo   (Open private\demo-accounts.json to view passwords.^)
exit /b 0

:check_port_free
if "%PYTHON_CMD%"=="" exit /b 0
set "TMP_PORT=%TEMP%\campus-port-%RANDOM%.log"
%PYTHON_CMD% -c "import socket, sys; h=sys.argv[1].strip('[]'); p=int(sys.argv[2]); f=socket.AF_INET6 if ':' in h else socket.AF_INET; s=socket.socket(f, socket.SOCK_STREAM); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind((h, p)); s.close()" "%BIND_IP%" "%APP_PORT%" >nul 2>"%TMP_PORT%"
if errorlevel 1 (
    del /q "%TMP_PORT%" >nul 2>&1
    set "ERR_MSG=Port %APP_PORT% on %BIND_IP% is already in use or unavailable. Stop the other process or set CAMPUS_PORT=18080 in .env."
    exit /b 1
)
del /q "%TMP_PORT%" >nul 2>&1
exit /b 0

:show_if_exists
set "ESVC=%~1"
set "ECID="
for /f "delims=" %%C in ('%COMPOSE% --profile application ps -aq "%ESVC%" 2^>nul') do (
    if "!ECID!"=="" set "ECID=%%C"
)
if "%ECID%"=="" exit /b 0
echo. 1>&2
echo --- Last 25 lines from service "%ESVC%" --- 1>&2
%COMPOSE% --profile application logs --no-color --tail=25 "%ESVC%" 1>&2
exit /b 0

:detect_docker
where docker >nul 2>&1
if errorlevel 1 (
    set "ERR_MSG=Docker CLI was not found. Install Docker Desktop for Windows with Linux containers: https://docs.docker.com/desktop/setup/install/windows-install/"
    exit /b 1
)
set "TMP_DOCKER=%TEMP%\campus-docker-ver-%RANDOM%.log"
docker version >nul 2>"%TMP_DOCKER%"
if errorlevel 1 (
    echo. 1>&2
    type "%TMP_DOCKER%" 1>&2
    del /q "%TMP_DOCKER%" >nul 2>&1
    set "ERR_MSG=Docker Desktop is not running or Linux containers are unavailable. Start Docker Desktop, wait until Engine running appears, and retry."
    exit /b 1
)
del /q "%TMP_DOCKER%" >nul 2>&1
docker compose version >nul 2>&1
if not errorlevel 1 (
    set "COMPOSE=docker compose"
    exit /b 0
)
where docker-compose >nul 2>&1
if not errorlevel 1 (
    docker-compose version >nul 2>&1
    if not errorlevel 1 (
        set "COMPOSE=docker-compose"
        exit /b 0
    )
)
set "ERR_MSG=Docker Compose v2 was not found. Update Docker Desktop for Windows and retry."
exit /b 1

:detect_python
py -3 -c "import sys; sys.exit(0 if sys.version_info[0]==3 else 1)" >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_CMD=py -3"
    exit /b 0
)
python -c "import sys; sys.exit(0 if sys.version_info[0]==3 else 1)" >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_CMD=python"
    exit /b 0
)
python3 -c "import sys; sys.exit(0 if sys.version_info[0]==3 else 1)" >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_CMD=python3"
    exit /b 0
)
exit /b 0

:resolve_url
set "ENV_BIND="
set "ENV_PORT="
set "ENV_PROJ="
if exist "%ENV_FILE%" (
    for /f "usebackq tokens=1,* delims==" %%A in ("%ENV_FILE%") do (
        set "K=%%A"
        set "V=%%B"
        set "K=!K: =!"
        if "!K!"=="CAMPUS_BIND_IP" set "ENV_BIND=!V!"
        if "!K!"=="CAMPUS_PORT" set "ENV_PORT=!V!"
        if "!K!"=="COMPOSE_PROJECT_NAME" set "ENV_PROJ=!V!"
    )
)
if not "%CALLER_BIND_IP%"=="" (
    set "BIND_IP=%CALLER_BIND_IP%"
) else if not "%ENV_BIND%"=="" (
    set "BIND_IP=%ENV_BIND%"
) else (
    set "BIND_IP=127.0.0.1"
)
if not "%CALLER_PORT%"=="" (
    set "APP_PORT=%CALLER_PORT%"
) else if not "%ENV_PORT%"=="" (
    set "APP_PORT=%ENV_PORT%"
) else (
    set "APP_PORT=8080"
)
set "BIND_IP=%BIND_IP:"=%"
set "APP_PORT=%APP_PORT:"=%"
set "BIND_IP=%BIND_IP:'=%"
set "APP_PORT=%APP_PORT:'=%"
set "BIND_IP=%BIND_IP: =%"
set "APP_PORT=%APP_PORT: =%"
if "%APP_PORT%"=="" set "APP_PORT=8080"
for /f "delims=0123456789" %%X in ("%APP_PORT%") do (
    set "ERR_MSG=Invalid CAMPUS_PORT value: %APP_PORT%. Set a port number such as 8080 or 18080 in .env."
    exit /b 1
)
if %APP_PORT% LSS 1 (
    set "ERR_MSG=CAMPUS_PORT %APP_PORT% is out of range 1-65535."
    exit /b 1
)
if %APP_PORT% GTR 65535 (
    set "ERR_MSG=CAMPUS_PORT %APP_PORT% is out of range 1-65535."
    exit /b 1
)
set "APP_HOST=%BIND_IP%"
echo %BIND_IP% | find ":" >nul 2>&1
if not errorlevel 1 (
    echo %BIND_IP% | find "[" >nul 2>&1
    if errorlevel 1 set "APP_HOST=[%BIND_IP%]"
)
if not "%CALLER_PROJ%"=="" (
    set "PROJ=%CALLER_PROJ%"
) else if not "%ENV_PROJ%"=="" (
    set "PROJ=%ENV_PROJ%"
) else (
    set "PROJ=campus-m0"
)
set "PROJ=%PROJ:"=%"
set "PROJ=%PROJ:'=%"
set "PROJ=%PROJ: =%"
if "%PROJ%"=="" set "PROJ=campus-m0"
set "APP_URL=http://%APP_HOST%:%APP_PORT%"
exit /b 0

:check_handoff_ready
docker volume inspect "%PROJ%_frappe-integration" >nul 2>&1
if errorlevel 1 exit /b 1
docker image inspect campus-helpdesk-bench:local >nul 2>&1
if errorlevel 1 exit /b 1
docker run --rm --entrypoint test -v "%PROJ%_frappe-integration:/v:ro" campus-helpdesk-bench:local -r /v/m0.env >nul 2>&1
if errorlevel 1 exit /b 1
exit /b 0

:check_app_images_exist
set "TMP_IMGS=%TEMP%\campus-imgs-%RANDOM%.log"
%COMPOSE% --profile application config --images >"%TMP_IMGS%" 2>nul
if errorlevel 1 (
    del /q "%TMP_IMGS%" >nul 2>&1
    exit /b 1
)
set "IMG_COUNT=0"
set "IMG_MISSING=0"
for /f "usebackq delims=" %%I in ("%TMP_IMGS%") do (
    set /a IMG_COUNT+=1
    docker image inspect "%%I" >nul 2>&1
    if errorlevel 1 set "IMG_MISSING=1"
)
del /q "%TMP_IMGS%" >nul 2>&1
if "%IMG_COUNT%"=="0" exit /b 1
if "%IMG_MISSING%"=="1" exit /b 1
exit /b 0

:run_step
set "STEP_LABEL=%~1"
shift
set "CMD_STR="
:build_step_cmd
if "%~1"=="" goto :exec_step_cmd
set "CMD_STR=!CMD_STR! %1"
shift
goto :build_step_cmd
:exec_step_cmd
set "STEP_LOG=%TEMP%\campus-step-%RANDOM%.log"
set "CAMPUS_STEP_CMD=%CMD_STR%"
set "CAMPUS_STEP_LOG=%STEP_LOG%"
where powershell.exe >nul 2>&1
if not errorlevel 1 (
    powershell.exe -NoProfile -Command "$ErrorActionPreference='Continue'; cmd.exe /c $env:CAMPUS_STEP_CMD 2>&1 | Tee-Object -FilePath $env:CAMPUS_STEP_LOG; exit $LASTEXITCODE"
    set "STEP_RC=!ERRORLEVEL!"
) else (
    %CMD_STR% >"%STEP_LOG%" 2>&1
    set "STEP_RC=!ERRORLEVEL!"
    type "%STEP_LOG%"
)
set "CAMPUS_STEP_CMD="
set "CAMPUS_STEP_LOG="
if not "%STEP_RC%"=="0" (
    echo. 1>&2
    echo %C_RED%[ERROR]%C_RESET% Step failed: %STEP_LABEL% (exit %STEP_RC%^) 1>&2
    if "%STEP_RC%"=="124" (
        findstr /i /c:"Fetching pinned" "%STEP_LOG%" >nul 2>&1
        if not errorlevel 1 echo %C_YELLOW%Warning:%C_RESET% Timed out downloading pinned Frappe/Helpdesk/Telephony sources from github.com. Try another network or VPN and retry. 1>&2
    )
    if "%STEP_RC%"=="137" echo %C_YELLOW%Warning:%C_RESET% Process terminated with exit 137 - likely out-of-memory. Raise Docker Desktop / WSL2 memory to at least 4 GB RAM or 4 GB swap. 1>&2
    if "%STEP_RC%"=="143" echo %C_YELLOW%Warning:%C_RESET% Process terminated with exit 143 - often out-of-memory during asset build. Raise Docker Desktop / WSL2 memory to at least 4 GB RAM or 4 GB swap. 1>&2
    findstr /i /c:"OOMKilled" /c:"write EPIPE" "%STEP_LOG%" >nul 2>&1
    if not errorlevel 1 echo %C_YELLOW%Warning:%C_RESET% Out-of-memory indicator detected. Raise Docker Desktop / WSL2 memory to at least 4 GB RAM or 4 GB swap (see docs\SETUP.md^). 1>&2
    findstr /i /c:"port is already allocated" /c:"address already in use" /c:"Bind for" /c:"ports are not available" /c:"Only one usage of each socket address" "%STEP_LOG%" >nul 2>&1
    if not errorlevel 1 echo %C_YELLOW%Warning:%C_RESET% Host port %APP_PORT% is occupied. Stop that process or set CAMPUS_PORT=18080 in .env. 1>&2
    findstr /i /c:"no space left" "%STEP_LOG%" >nul 2>&1
    if not errorlevel 1 echo %C_YELLOW%Warning:%C_RESET% Disk is full or Docker Desktop storage limit reached. Free space and retry. 1>&2
    findstr /i /c:"Cannot assign requested address" "%STEP_LOG%" >nul 2>&1
    if not errorlevel 1 echo %C_YELLOW%Warning:%C_RESET% CAMPUS_BIND_IP (%BIND_IP%^) is not assigned to this PC. Set CAMPUS_BIND_IP=127.0.0.1 in .env. 1>&2
    findstr /i /c:"TLS handshake" /c:"Could not resolve" /c:"Connection timed out" /c:"pull access denied" /c:"failed to fetch" "%STEP_LOG%" >nul 2>&1
    if not errorlevel 1 echo %C_YELLOW%Warning:%C_RESET% Network or registry error while downloading images or pinned sources. 1>&2
    del /q "%STEP_LOG%" >nul 2>&1
    call :diagnose_docker
    set "ERR_MSG=Startup stopped because %STEP_LABEL% failed."
    exit /b 1
)
del /q "%STEP_LOG%" >nul 2>&1
exit /b 0

:wait_for_login
set "TARGET=%APP_URL%/accounts/login/"
echo %C_CYAN%==^>%C_RESET% Waiting for %TARGET% ...
set /a ELAPSED=0
set "CODE=000"
:wait_loop
if %ELAPSED% GEQ 120 (
    call :diagnose_docker
    set "ERR_MSG=Timed out after 120s waiting for %TARGET% (last HTTP status: %CODE%)."
    exit /b 1
)
set "CODE=000"
call :probe_http
if "%CODE%"=="200" exit /b 0
if "%CODE%"=="301" exit /b 0
if "%CODE%"=="302" exit /b 0
ping -n 3 127.0.0.1 >nul 2>&1
set /a ELAPSED+=2
goto :wait_loop

:probe_http
where curl.exe >nul 2>&1
if not errorlevel 1 (
    for /f "delims=" %%C in ('curl.exe --noproxy "*" -sS -o NUL -w "%%{http_code}" --max-time 5 "%TARGET%" 2^>nul') do set "CODE=%%C"
    exit /b 0
)
if "%PYTHON_CMD%"=="" exit /b 0
set "TMP_CODE=%TEMP%\campus-http-%RANDOM%.tmp"
%PYTHON_CMD% -c "import sys, urllib.error, urllib.request; o = urllib.request.build_opener(urllib.request.ProxyHandler({})); sys.stdout.write(str(o.open(sys.argv[1], timeout=5).status))" "%TARGET%" >"%TMP_CODE%" 2>nul
if not errorlevel 1 set /p CODE=<"%TMP_CODE%"
del /q "%TMP_CODE%" >nul 2>&1
exit /b 0

:diagnose_docker
echo. 1>&2
echo --- Docker Compose container status --- 1>&2
%COMPOSE% --profile application ps -a 1>&2
set "FOUND_PROB=0"
for %%S in (db redis web worker scheduler django frontend) do (
    call :check_one_service %%S
)
if "%FOUND_PROB%"=="0" (
    for %%S in (django frontend web) do call :show_if_exists %%S
)
exit /b 0

:check_one_service
set "SVC=%~1"
set "CID="
for /f "delims=" %%C in ('%COMPOSE% --profile application ps -aq "%SVC%" 2^>nul') do (
    if "!CID!"=="" set "CID=%%C"
)
if "%CID%"=="" exit /b 0
set "STATE=unknown"
set "HEALTH=none"
set "EXIT_CODE=?"
for /f "delims=" %%X in ('docker inspect --format "{{.State.Status}}" "%CID%" 2^>nul') do set "STATE=%%X"
for /f "delims=" %%X in ('docker inspect --format "{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}" "%CID%" 2^>nul') do set "HEALTH=%%X"
for /f "delims=" %%X in ('docker inspect --format "{{.State.ExitCode}}" "%CID%" 2^>nul') do set "EXIT_CODE=%%X"
set "BAD=0"
if not "%STATE%"=="running" set "BAD=1"
if "%HEALTH%"=="unhealthy" set "BAD=1"
if "%HEALTH%"=="starting" set "BAD=1"
if "%BAD%"=="1" (
    set "FOUND_PROB=1"
    echo. 1>&2
    echo %C_YELLOW%[DIAGNOSIS]%C_RESET% Service "%SVC%" is %STATE% (health: %HEALTH%, exit code: %EXIT_CODE%^). 1>&2
    echo --- Last 40 lines from service "%SVC%" --- 1>&2
    %COMPOSE% --profile application logs --no-color --tail=40 "%SVC%" 1>&2
)
exit /b 0

:fail_cd
echo %C_RED%[ERROR]%C_RESET% Could not switch to repository root directory. 1>&2
if "%DOUBLE_CLICKED%"=="1" pause
exit /b 1

:fail_diagnosed
echo. 1>&2
echo %C_RED%[ERROR]%C_RESET% %ERR_MSG% 1>&2
echo   Inspect logs with: %COMPOSE% --profile application logs --tail=100 1>&2
if "%DOUBLE_CLICKED%"=="1" pause
exit /b 1

:fail
echo. 1>&2
echo %C_RED%[ERROR]%C_RESET% %ERR_MSG% 1>&2
if "%DOUBLE_CLICKED%"=="1" pause
exit /b 1
