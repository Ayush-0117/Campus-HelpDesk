# Windows Docker QA Fix Roadmap

**Source report:** `WINDOWS_DOCKER_QA_REPORT.md` (audited at commit `2701a2197ca66db387589ad9b7b7f06ba331d491`, verdict: `PASS WITH ISSUES`)
**Scope:** Deployment scripts, bootstrap, backup/restore portability, and setup docs only. Zero changes to Django business logic, React UI, `frappe_extension/`, database schemas, OpenAPI contract, or upstream Frappe/Helpdesk/Telephony/Unfold code.

> **Important:** Apply and verify one phase at a time before moving to the next. Record durable verification evidence in [TESTING.md](TESTING.md) once fixes are executed.

---

## Summary Matrix

| ID | Priority | File(s) | Status | Risk |
| --- | --- | --- | --- | --- |
| `BUG-01` | P0 | `README.md`, `docs/SETUP.md`, `scripts/start-windows-docker.bat` | Done | None (docs/help text) |
| `BUG-02` | High | `scripts/bootstrap.sh`, `scripts/start-windows-docker.bat` | Done | Low |
| `BUG-03` | High | `scripts/bootstrap.sh` | Done | Low (guarded by `site_config.json`) |
| `BUG-04` | Medium | `scripts/start-windows-docker.bat` | Done | Low |
| `BUG-05` | Medium | `scripts/start-windows-docker.bat`, `docs/SETUP.md` | Done | Low (non-fatal fallback) |
| `BUG-06` | Medium | `scripts/start-windows-docker.bat`, `scripts/start-linux-docker.sh`, `scripts/start-mac-docker.command` | Done | Low |
| `BUG-07` | Low | `scripts/start-windows-docker.bat` | Done | Low |
| `BUG-08` | Low | `scripts/start-windows-docker.bat`, `scripts/start-linux-docker.sh`, `scripts/start-mac-docker.command` | Done | Low |
| `BUG-09` | Low | `scripts/supplement/backup_compose.sh`, `scripts/supplement/check_restore_compose.sh`, `docs/SETUP.md` | Done | Low |
| `BUG-10` | Low | Upstream Django Unfold (`.mb-4` landmark) | Documented / Won't patch upstream | N/A |

---

## Phase 1 — P0 Documentation & Memory Requirement (`BUG-01`)

**Goal:** Prevent reviewers on RAM-constrained Windows laptops from hitting silent `OOMKilled` failures on their first run.

- **Root cause:** With WSL2 `.wslconfig` at `memory=2GB` / `swap=0`, `setup` peaks at `1.58 GiB` during `bench init` → `esbuild` alongside `db` (`~113 MiB`), `redis` (`~14 MiB`), and VM overhead (`>2 GiB` total), causing `OOMKilled=true` (`exit 143`, `write EPIPE`).
- **Exact changes:**
  1. [README.md](../README.md) (`## Run with Docker on Windows, macOS or Linux`): add a prominent **Prerequisites** note specifying **≥4 GB RAM (or ≥4 GB swap) allocated to Docker Desktop / WSL2** for the first-time Frappe/Helpdesk asset build (steady-state idle across all 7 containers is `~679 MiB`). Include the minimal `%UserProfile%\.wslconfig` example (`memory=4GB`, `swap=4GB`) and `wsl --shutdown` reminder for Windows.
  2. [SETUP.md](SETUP.md) (`## Container demo` and `## Troubleshooting and private phone access`): document the same minimum Docker/WSL2 RAM + swap requirement and the `OOMKilled` / `exit 143` / `write EPIPE` symptom.
  3. [start-windows-docker.bat](../scripts/start-windows-docker.bat) (`:usage`): mention the ≥4 GB RAM (or swap) requirement for first-run bootstrap.
- **Safety:** Docs/help text only; zero runtime behavior changed.
- **Verification:**
  - Read updated lines in `README.md`, `docs/SETUP.md`, and `scripts/start-windows-docker.bat --help`.
  - Confirm `git diff --check` exits `0`.

---

## Phase 2 — High Bootstrap Reliability (`BUG-02`, `BUG-03`)

**Goal:** Ensure `scripts/bootstrap.sh` never hangs waiting for interactive rollback confirmation and never traps reruns inside an incomplete `frappe-bench` directory.

- **Confirmed Bench `5.32.0` flag:** Verified against the cached `campus-helpdesk-bench:local` image (`bench init --help`):
  - `--rollback / --no-rollback` — *"Remove the bench directory if initialization fails."*
- **Exact changes in [bootstrap.sh](../scripts/bootstrap.sh) (lines 36–41, 74):**
  1. **(`BUG-03`) Guard against partial `frappe-bench` from an interrupted earlier run — NEVER touch an existing real site:**
     - Before line 36 (`if [[ ! -d frappe-bench ]]; then`), check:
       - If `frappe-bench` exists **and** `frappe-bench/sites/$site/site_config.json` does **not** exist **and** `frappe-bench/sites/assets/assets.json` does **not** exist (or `frappe-bench/apps/frappe/.git` is missing):
         - Print a clear warning: `Removing incomplete frappe-bench from an interrupted previous setup...`
         - Run `rm -rf frappe-bench`.
       - Keep the existing `test "$(git -C apps/frappe rev-parse HEAD)" = "$frappe_rev"` guard untouched.
  2. **(`BUG-02`) Prevent interactive rollback prompt hang:**
     - Update line 38–39 from:
       ```bash
       bench init --python "$(command -v python3)" --frappe-path "$staging/frappe" --frappe-branch campus-pinned \
           --skip-redis-config-generation frappe-bench
       ```
       to:
       ```bash
       bench init --rollback --python "$(command -v python3)" --frappe-path "$staging/frappe" --frappe-branch campus-pinned \
           --skip-redis-config-generation frappe-bench </dev/null
       ```
     - Passing `--rollback` automatically removes the broken partial directory on failure, and `</dev/null` guarantees no Click prompt can ever block stdin.
  3. **Asset completeness check (line 74):**
     - If `sites/assets/assets.json` is absent on a rerun where `apps/frappe` exists, run `bench build --app frappe` before `bench build --app helpdesk`.
     - Leave `bench build --app helpdesk` and every downstream idempotent check intact.
- **Exact change in [start-windows-docker.bat](../scripts/start-windows-docker.bat) (lines 243–261, 471–502):**
  - During long first-run `setup` / `build` steps, either stream output directly to the console (no silent ~22-minute buffer) or tee via PowerShell `Tee-Object -FilePath` when PowerShell is available, keeping the pure-CMD fallback.
- **Safety:**
  - Never deletes `frappe-bench` when `sites/campus.localhost/site_config.json` exists.
  - Zero changes to pinned commits, `configure_site.py`, `configure_ticket_fields.py`, `setup_workflow.py`, or `provision_m0.py`.
- **Verification:**
  - `bash -n scripts/bootstrap.sh`
  - Verify `bench init --rollback ... </dev/null` exits non-zero cleanly (without hanging) in a simulated failure test inside `campus-helpdesk-bench:local`.
  - Verify partial-directory cleanup triggers **only** when `site_config.json` and `assets.json` are absent, and **preserves** a directory containing `site_config.json`.
  - Windows re-check: simulate or run a first-time `setup` under 4 GB RAM/swap and confirm live progress streams and failure exits cleanly instead of hanging.

---

## Phase 3 — Medium Launcher Fixes (`BUG-04`, `BUG-05`, `BUG-06`)

### `BUG-04` — Fix `DOUBLE_CLICKED=1` false positive ([start-windows-docker.bat](../scripts/start-windows-docker.bat#L30-L53))
- **Root cause:** `echo %cmdcmdline% | find /i "%~f0"` matches PowerShell (`& '.\scripts\start-windows-docker.bat' --bogus`) and full-path CMD invocations, causing CLI/CI calls to hang on `pause`.
- **Fix:**
  - Only set `DOUBLE_CLICKED=1` when **both** `%~1` is empty (no CLI flags passed) **and** `%cmdcmdline%` indicates an Explorer `/c ""...start-windows-docker.bat" "` invocation (not PowerShell or a flagged CLI call).
  - Double-check [start-windows-native.bat](../scripts/start-windows-native.bat#L21-L22) for the same flag-free check (keep `pause` when double-clicked with no arguments; skip when `--help` / flags are passed).

### `BUG-05` — Harden Windows NTFS ACLs ([start-windows-docker.bat](../scripts/start-windows-docker.bat#L172-L185), [L266-L275](../scripts/start-windows-docker.bat#L266-L275))
- **Root cause:** Python `os.open(..., 0o600)` is ignored on Windows NTFS, so `.env` and `private\demo-accounts.json` inherit `BUILTIN\Users:(RX)` and `Authenticated Users:(M)`.
- **Fix:**
  - Add a `:lock_private_file` subroutine in `start-windows-docker.bat` calling:
    ```bat
    icacls "%~1" /inheritance:r /grant:r "%USERNAME%:F" >nul 2>&1
    ```
    (Wait: fall back with a non-fatal warning if `icacls` fails on a restricted domain account or unusual `%USERNAME%`, and never fail startup solely due to ACL tooling.)
  - Call `:lock_private_file` on both `%ENV_FILE%` (when newly created) and `%CREDENTIALS_DEST%` (after `cp`).
  - Document the equivalent manual `icacls` command in [SETUP.md](SETUP.md) for reviewers who run `init_env.py` directly on Windows.

### `BUG-06` — Enforce `--no-build` on ALL three Docker launchers
- **Verified defect across all 3 scripts:**
  - [start-linux-docker.sh](../scripts/start-linux-docker.sh#L552): `up -d` → change to `up -d --no-build` when `NO_BUILD == 1` (keep plain `up -d` only when `NO_BUILD == 0` and images already exist, or pass `--no-build` whenever `need_app_build == 0`).
  - [start-mac-docker.command](../scripts/start-mac-docker.command#L447): same fix.
  - [start-windows-docker.bat](../scripts/start-windows-docker.bat#L259): same fix (`if "%NO_BUILD%"=="1" ... up -d --no-build`).
- **Safety:** When `need_app_build == 1` and `NO_BUILD == 0`, `up -d --build` continues working identically. When `NO_BUILD == 1` and images are missing, Compose now fails clearly instead of silently building.
- **Verification:**
  - Mocked test on `start-linux-docker.sh` and `start-mac-docker.command`: verify `--no-build` forwards `--no-build` to `up -d`, and warm start still skips `--build`.
  - Static CRLF / label / paren checks on `start-windows-docker.bat`.
  - Windows re-check: `--bogus` from PowerShell and full-path CMD must exit `1` immediately without `pause`; `icacls .env` and `icacls private\demo-accounts.json` show only the current user; `--skip-setup --no-build` on an empty project must not build `django`/`frontend`.

---

## Phase 4 — Low Launcher Diagnostics & Polish (`BUG-07`, `BUG-08`)

### `BUG-07` — Windows port-collision wording & preflight check ([start-windows-docker.bat](../scripts/start-windows-docker.bat#L492))
- **Fix:**
  1. Add a `:check_port_free` preflight subroutine using `%PYTHON_CMD%` (matching `start-linux-docker.sh` / `start-mac-docker.command`) when `frontend` is not already running for this project.
  2. Extend `findstr` on line 492 to also match `"ports are not available"` and `"Only one usage of each socket address"`.

### `BUG-08` — OOM hint, `.env` `COMPOSE_PROJECT_NAME`, and empty log noise
- **Fix in [start-windows-docker.bat](../scripts/start-windows-docker.bat#L202-L203), [L486-L500](../scripts/start-windows-docker.bat#L486-L500):**
  1. Read `COMPOSE_PROJECT_NAME` from `.env` inside `:resolve_url` (with caller env var taking precedence, defaulting to `campus-m0`).
  2. Check `STEP_RC` for `137` or `143` (and `OOMKilled=true` via `docker inspect` if available) and print a clear hint pointing to the **≥4 GB Docker/WSL2 RAM or swap** requirement.
- **Fix in ALL 3 Docker scripts (`diagnose_docker()`):**
  - [start-linux-docker.sh](../scripts/start-linux-docker.sh#L385), [start-mac-docker.command](../scripts/start-mac-docker.command#L280), [start-windows-docker.bat](../scripts/start-windows-docker.bat#L534): when `found_problem == 0`, call `show_service_logs` **only** for services that actually have a container ID (`ps -aq "$svc"` non-empty) so failing during `setup` doesn't print empty headers for uncreated `django`/`frontend`/`web` containers.
- **Verification:**
  - `bash -n` on all `.sh`/`.command` scripts.
  - Mocked test confirming `setup` failure does **not** emit empty `django`/`frontend`/`web` headers, and exit `137`/`143` emits the ≥4 GB RAM hint.
  - Windows re-check: occupied port triggers the friendly `CAMPUS_PORT=18080` message before invoking `up -d`.

---

## Phase 5 — Low Backup/Restore Git Bash Portability (`BUG-09`)

**Files:** [backup_compose.sh](../scripts/supplement/backup_compose.sh), [check_restore_compose.sh](../scripts/supplement/check_restore_compose.sh), [SETUP.md](SETUP.md)

- **Root cause:** On Windows Git Bash, `CAMPUS_BACKUP_DIR=C:/...` breaks GNU `tar` (`Cannot connect to C:`), `python3` can hit the Microsoft Store stub, and `MSYS_NO_PATHCONV=1` prevents converting `/c/...` paths for native Windows Python.
- **Exact changes:**
  1. Add a small `detect_python()` helper checking that `python3` or `python` actually runs Python 3 (`sys.version_info[0] == 3`) before falling back.
  2. Convert Windows paths (`C:/...` or `C:\...`) via `cygpath -u` when running under `MINGW*`/`MSYS*`/`CYGWIN*` (and use `cygpath -w` only when handing a POSIX path to native Windows `python`).
  3. Leave Linux/macOS execution completely unchanged.
  4. Add a one-line note in [SETUP.md](SETUP.md) (`## Backup and restore drills`) noting POSIX paths / WSL or Git Bash on Windows.
- **Verification:**
  - `bash -n scripts/supplement/backup_compose.sh scripts/supplement/check_restore_compose.sh`
  - Verify Linux backup/restore scripts still work identically (no behavioral change outside `MINGW*`/`MSYS*`/`CYGWIN*`).
  - Re-check backup/restore drill from Windows Git Bash if Windows access is available.

---

## Deferred / Documented Only (`BUG-10`)

- **Finding:** 1 moderate axe-core `region` landmark violation on `/admin/` (`.mb-4`).
- **Confirmed source:** `grep -rn "mb-4" backend/templates/` returned **0 matches** — it originates in **upstream Django Unfold**, not repository templates.
- **Action:** Do **not** patch upstream Unfold packages (`AGENTS.md` rule). Keep documented as a known lower-severity upstream finding (already recorded in [TESTING.md](TESTING.md#L131)).

---

## Pre-Commit & Final Validation Checklist

1. `bash -n` on every modified `.sh` and `.command` script (matches CI `scripts/**/*.sh`).
2. Static CRLF, `goto`/`call` label, and paren-balance check on `scripts/start-windows-docker.bat` and `scripts/start-windows-native.bat`.
3. Mocked E2E verification for:
   - `BUG-02`/`BUG-03` (`bootstrap.sh` `--rollback` + `</dev/null`, partial `frappe-bench` cleanup vs preserved real `site_config.json`).
   - `BUG-06` (`--no-build` passed through to `up -d` on Linux, macOS, and Windows scripts).
   - `BUG-08` (OOM `137`/`143` hint + no empty service headers when `setup` fails early).
4. `git diff --check` and secret scan (never commit `WINDOWS_DOCKER_QA_REPORT.md` unredacted because it contains local reviewer paths like `C:\Users\<user>\...`).
5. Push only after explicit approval, wait for GitHub Actions CI (`checks` + `containers`) to turn green, and run one quick re-check on Windows (`--bogus` from PowerShell/full-path CMD, `icacls`, `--no-build`, collision warning, and 4 GB first-run).
6. Update [TESTING.md](TESTING.md) with observed results only.
