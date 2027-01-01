# Setup and operations

Run commands from the repository root. For review, use a clone you can access with your authorized GitHub account and keep the demo on loopback. The launchers install a real Frappe site and load fictional records. The exact verification scope is in [Testing](TESTING.md).

## Container demo

Install Docker Desktop with Linux containers on Windows or macOS, or Docker Engine with the Compose v2 plugin on Linux. The tested Windows Docker Desktop / WSL2 configuration allocates **4 GB RAM and 4 GB swap** for the first-time Frappe/Helpdesk asset build (the `setup` container peaked at `1.58 GiB` alongside `db`/`redis`; steady-state idle across all seven containers is `~679 MiB`). Install Python 3 on the host for the environment generator, and allow registry and source downloads during the first run.

| Host | Start |
| --- | --- |
| Windows | `scripts\start-windows-docker.bat` |
| macOS | `bash scripts/start-mac-docker.command` |
| Linux | `bash scripts/start-linux-docker.sh` |

The launcher preserves an existing `.env`, checks the Compose config and port, initializes the site if needed and waits for the login page. It generates or copies the fictional account file to `private/demo-accounts.json`, imports the demo roster into an empty roster and seeds the reviewer scenario. Use `--status` to inspect containers and `--stop` to stop without removing volumes. Use `--setup` for a deliberate bootstrap rerun and `--rebuild` to rebuild. The flags `--no-seed` and `--no-roster` disable the relevant fictional fixtures. `--help` lists options.

Open [http://127.0.0.1:8080](http://127.0.0.1:8080). The default publishes only the frontend. Django and Frappe remain within the Compose network. If 8080 is occupied, set `CAMPUS_PORT` in `.env` and use that port for both the browser and any HTTP suite origin.

### Manual Compose commands

Use the first command only when `.env` is absent. The generator uses [.env.example](../.env.example), sets private random values and declines to overwrite a file. Keep it owner-readable only (on Windows NTFS, restrict inherited ACLs with `icacls .env /inheritance:r /grant:r "%USERDOMAIN%\%USERNAME%:F"` and the same for `private\demo-accounts.json`; `scripts\start-windows-docker.bat` applies this automatically) and preserve the associated secrets when reusing volumes. The bootstrapped Agent file resides in a dedicated volume mounted read-only into Django. The browser never needs it.

```sh
python3 scripts/init_env.py
docker compose --profile bootstrap config -q
docker compose --profile bootstrap build setup
docker compose --profile bootstrap run --rm -T setup
docker compose --profile application up -d --build
docker compose --profile application ps
docker compose exec -T web curl -fsS -H 'Host: campus.localhost' http://127.0.0.1:8000/api/method/ping
docker compose exec -T web bash -ec 'cd frappe-bench && bench --site campus.localhost list-apps'
```

With the application up, copy the generated fictional accounts and load the fixtures. The shell example below uses POSIX syntax.

```sh
mkdir -p private
docker compose --profile application cp django:/var/lib/campus/demo-accounts.json private/demo-accounts.json
chmod 600 private/demo-accounts.json
docker compose --profile application exec -T django python backend/manage.py import_campus_roster /dev/stdin < scripts/fixtures/demo-campus-roster.csv
docker compose --profile application exec -T \
  -e CAMPUS_TEST_ORIGIN=http://127.0.0.1:8081 \
  -e CAMPUS_DEMO_CREDENTIAL_FILE=/var/lib/campus/demo-accounts.json \
  django python scripts/supplement/seed_demo.py
docker compose --profile application stop
```

Use the final line when you want to stop. The tested Linux x86-64 container rehearsal used Podman via a private Podman socket and Compose 2.29.1. Initial source and asset downloads needed temporary host networking in that run. Bootstrap and the serving topology were subsequently exercised on the regular Compose network. See the recorded [container evidence](TESTING.md#browser-container-and-clean-clone-evidence) for the scope.

## Native Fedora demo

The native installer targets Fedora 45 x86-64. It uses Python 3.14, Node 22 and npm, plus Git, curl, Bash, gcc, make, ar, tar, xz, rpm, rpm2cpio, cpio, sha256sum, flock and the `libmariadb.so.3` client library. The launcher reports missing tools and offers installation guidance or the Docker route. The macOS and Windows native scripts diagnose prerequisites and can open their Docker launcher. Fedora Linux binaries are required for the native runtime.

```sh
bash scripts/start-linux-native.sh
# Serve the compiled React entries in an independent native data directory.
bash scripts/start-linux-native.sh --compiled --runtime runtime-demo-clean
```

Run one of these at a time. The native launcher uses port 8080 for the browser, 8081 for Django behind Vite in development, 8082 for Frappe, 13306 for MariaDB and 16379 for Redis. Django serves compiled React directly on 8080 in compiled mode. The usual native database and files live under `.venv/m0/runtime-m1`. Separate runtimes still need free ports. Ctrl+C stops the foreground launcher and its local processes. Keep `.venv/m0` private and retain it when preserving the native demo.

The lower-level commands are useful for setup verification and disposable tests.

```sh
bash scripts/m0/prepare.sh
.venv/bin/python -m pip install -r backend/requirements.txt
npm ci --prefix frontend
bash scripts/m1/run.sh -- .venv/bin/python scripts/supplement/seed_demo.py
bash scripts/m1/run.sh
```

Preparation checks the [download manifest](../scripts/m0/SHA256SUMS), builds local Redis and creates separate Django and Bench Python environments. The standalone `bash scripts/m0/run.sh` uses the M0 runtime to verify native Frappe connectivity, permissions, worker readiness and creation/reuse. The full M1 launcher additionally applies Campus Ops and Django migrations. `In Progress` must be enabled with Helpdesk status category Open. Open is the creation default. Configuration checks for an enabled SLA that would override that default. Inspect local logs if provisioning stops. [Frappe fixtures](../scripts/configure_site.py) · [Campus workflow setup](../scripts/m2/setup_workflow.py) · [Agent provisioning](../scripts/provision_m0.py)

## Fictional accounts and seed data

The native launcher prints the credential path. Docker stores the file at `private/demo-accounts.json`. The JSON maps the account key to its password. Use the full email address in the sign-in form. A loopback native demo may use a shared fictional password. Repeated startup preserves existing accounts and passwords.

| Password key | Sign-in email | Purpose |
| --- | --- | --- |
| `student01` | `student01@example.com` | Report an issue and check owner access. |
| `student02` | `student02@example.com` | Confirm that a second requester cannot open the first student's ticket. |
| `staff01` | `staff01@example.com` | Use the shared requester screens as Campus Staff. |
| `support01` | `support01@example.com` | Triage, start and resolve ticket work. |
| `admin01` | `admin01@example.com` | Use Unfold at `/admin/login/` for operations, accounts and roster. |

The [idempotent seed](../scripts/supplement/seed_demo.py) supplies four private tickets across the three states, a draft and a published notice. Use the two exam reports for duplicate review and **Fictional campus account cannot sign in** for a saved resolution timeline. The [fictional roster](../scripts/fixtures/demo-campus-roster.csv) includes sign-up identities `ST-26001` / `newstudent@example.com` and `EMP-26001` / `newstaff@example.com`. The signup form requires the exact pair and a confirmed password with at least eight characters, an uppercase letter, a number and a symbol.

The [roster importer](../backend/accounts/management/commands/import_campus_roster.py) accepts a complete UTF-8 CSV with `role,campus_id,email`, replacing signup eligibility while preserving existing accounts and ticket ownership. The Docker import is shown above. With the native app stopped, use the runner so the command receives the native database settings.

```sh
bash scripts/m1/run.sh -- .venv/bin/python backend/manage.py import_campus_roster scripts/fixtures/demo-campus-roster.csv
```

## Troubleshooting and private phone access

- If first-run Docker bootstrap exits during `bench init` / `esbuild` with `OOMKilled=true`, `exit code 143`, or `write EPIPE`, configure Docker Desktop / WSL2 with the tested **4 GB RAM and 4 GB swap** allocation (a `memory=2GB` / `swap=0` limit hit OOM during first run). On Windows, create or update `%UserProfile%\.wslconfig` with:

  ```ini
  [wsl2]
  memory=4GB
  swap=4GB
  ```

  Then run `wsl --shutdown`, restart Docker Desktop, and re-run `scripts\start-windows-docker.bat`.
- If startup reports a port conflict, stop the stack using that port. Native shared ports require sequential test runs. For Docker, `--status` and `docker compose --profile application logs --tail=100` show service state. Check the stopped service before rerunning bootstrap. Preserve existing named volumes and credentials.
- If Python packages or Frappe archives fail to download, rerun after connectivity is restored. The native download manifest must match before installing archived sources. Keep local site configs, database details and expanded Compose output private.
- For a fictional phone demo, use the same trusted Wi-Fi network and set Docker's `CAMPUS_BIND_IP` to the host's private IPv4 address, such as `192.168.1.25`. Restart and open `http://192.168.1.25:8080` on both devices. For native Fedora, set `CAMPUS_BIND_IP=192.168.1.25` when invoking the launcher. Verify local firewall and Wi-Fi peer access if the phone cannot connect. Restore loopback after the demo and leave router port forwarding off.
- Use current browsers. The UI uses Tailwind 4. Phone-sized Chrome and WebKit checks were run under Linux emulation. [Platform results](TESTING.md#browser-container-and-clean-clone-evidence)

## Private HTTPS staging

The [staging override](../compose.staging.yaml) and [Caddy config](../deploy/Caddyfile) provide a separate, loopback-only staging profile for local technical checks. Use Docker Compose 2.24.4 or later for the override tags, a separate Compose project and an owner-only environment file based on [.env.example](../.env.example) with fresh independent secrets. Set `CAMPUS_TLS_DIR` to an absolute directory containing the browser-trusted `cert.pem` and `key.pem` for `CAMPUS_STAGING_HOST` (default `localhost`). A local trusted CA can issue these. Keep the certificate private key outside the repository.

```bash
staging=(docker compose --env-file /private/campus-staging.env -p campus-staging -f compose.yaml -f compose.staging.yaml)
"${staging[@]}" --profile bootstrap build setup
"${staging[@]}" --profile bootstrap run --rm -T setup
"${staging[@]}" --profile staging build migrate django edge
"${staging[@]}" --profile staging up -d
"${staging[@]}" --profile staging exec django python manage.py createsuperuser
```

Open [https://localhost:8443/admin/](https://localhost:8443/admin/) or the configured host. Leave the initialized database running in that project between setup and service startup. The one-shot migrate service runs before Django. Only Caddy publishes a port. It serves static assets and forwards same-origin requests on a dedicated bridge to Django. Keep trusted proxy settings scoped to the actual edge. Gunicorn serves Django and Frappe, and the rate-limit cache supports shared counters across Django workers. Staging skips demo seeding and disables roster self-signup. Django-to-Frappe traffic on the single-host internal network uses HTTP. Full staging startup is still an open verification item. [Staging test status](TESTING.md#remaining-delivery-checks)

## Backup and restore drills

Run native backup against the active native demo. The script invokes `mysqldump` by name, so install a client that provides that command. Set `CAMPUS_RUNTIME` when backing up a native runtime other than `runtime-m1`. Before backing up for the restore drill, attach at least one private image to a fictional ticket through the app. The seed creates tickets without images, and the native drill requires a private image to verify evidence restoration. Use a demo with consistent ticket histories. The M2 failure-injection suite deliberately leaves altered histories that the restore verifier will reject. The backup produces a protected Bench archive with private files and a separate Django dump. Pass the printed directory to the drill, which restores to isolated socket-only MariaDB and verifies ownership, event chains and evidence links.

```sh
bash scripts/supplement/backup.sh
bash scripts/supplement/check_restore.sh "/path/to/protected-native-backup"
```

For Compose, the backup runs against the selected project and the drill uses a disposable container with `--network none`. On staging, set `CAMPUS_STAGING_BACKUP=1`, `COMPOSE_PROJECT_NAME` and `CAMPUS_ENV_FILE` for the backup. On Windows, run these drills in WSL or Git Bash (the scripts handle `python3`/`python` fallback and `cygpath` path conversion in Git Bash). Keep backup archives private. Expected data loss after a failure depends on the time since the last successful backup. Recovery time depends on the archive size and host.

```sh
bash scripts/supplement/backup_compose.sh
bash scripts/supplement/check_restore_compose.sh "/path/to/protected-compose-backup"
```

## Versions and platforms

| Component | Observed or pinned version |
| --- | --- |
| Frappe Framework | 16.68.0, `1e59ebb8121933131de8bea83d58e8e6c80ac43b` |
| Frappe Helpdesk | 16.4.0, `251c77ee432d943c5bba371a517c7b3c858e8346` |
| Frappe Telephony | 0.0.1, `ce3eed5283b4145c4d9fd9e79f3fc24aff0a5896` |
| Campus Ops | 0.1.0, in this repository |
| Native Python and database services | Python 3.14.11, MariaDB 11.8.9, Redis 7.4.2 |
| Recorded Podman demo | MariaDB 11.8.10, Redis 7.4.12, Bench 5.32.0 |
| Django stack | Django 5.2.20, DRF 3.18.3, mysqlclient 2.2.7, Django Unfold 0.111.0 |
| Frontend | Node 22.23.4 and npm 10.9.9 on native, React 19.3.1, React Router 7.18.8, Axios 1.23.0, Vite 8.4.6, Tailwind 4.3.5 |

The native and Compose setups use the same Frappe app revisions. Compose images are pinned by digest in the source. Linux Podman runtime evidence is for x86-64. Windows 11 x86-64 Docker Desktop (WSL2 with `4 GB` RAM and `4 GB` swap) was exercised at `2701a21`; the newer launcher changes from `c26f6df` still need a real Windows rerun. macOS Docker Desktop, execution on ARM64, and physical phone checks remain unverified. [Native pins](../scripts/m0/prepare.sh) · [Container bootstrap](../scripts/bootstrap.sh) · [Python dependencies](../backend/requirements.txt) · [Frontend dependencies](../frontend/package.json)
