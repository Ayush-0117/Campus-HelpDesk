# Campus Helpdesk | Software Developer Internship Assignment

Campus Helpdesk is a browser app for reporting campus issues and tracking resolution. Requesters can attach private images and follow their ticket history. Support can resolve individual reports, review possible duplicates, and assign and prioritize incidents. See the [assignment](docs/ASSIGNMENT.md), [design](docs/Campus_Helpdesk.md) and [verification record](docs/PROGRESS.md).

## Run with Docker on Windows, macOS or Linux

Install Docker Desktop with Linux containers (or Docker Engine with the Compose v2 plugin on Linux) and Python 3. Run the Docker launcher for your operating system from the repository root:

| Operating system | Docker launcher | Native launcher |
|---|---|---|
| **Windows** (CMD / PowerShell / double-click) | `scripts\start-windows-docker.bat` | `scripts\start-windows-native.bat` |
| **macOS** (Terminal / Finder double-click) | `bash scripts/start-mac-docker.command` | `bash scripts/start-mac-native.command` |
| **Linux** (prompts for `sudo` only if needed) | `bash scripts/start-linux-docker.sh` | `bash scripts/start-linux-native.sh` |

Each Docker launcher preserves any existing `.env` (otherwise generating one with `0600` permissions via [scripts/init_env.py](scripts/init_env.py)), validates `compose.yaml` and `.env`, checks host port availability, runs the Frappe/Helpdesk bootstrap on first run, waits until the login page responds, copies the fictional account file to gitignored `private/demo-accounts.json` (`0600`), imports the fictional demo roster when empty, and loads the repeatable reviewer scenario. **First run** downloads images and builds pinned Frappe/Helpdesk assets (several minutes). **Repeat runs** automatically skip bootstrap and image rebuilds when they are already present and start quickly. Pass `--setup` or `--rebuild` to force them again. If any step fails, the script prints the failing container or log tail and explains the likely cause.

Open **http://127.0.0.1:8080** (or your configured `CAMPUS_PORT`) and sign in with `student01@example.com` using the `student01` entry in `private/demo-accounts.json`. Only the frontend publishes a port; it proxies API, login, Admin, and static requests to Django on the same browser origin.

Useful Docker launcher flags (supported by all three `start-*-docker.*` scripts):

- `--status` — show container status.
- `--stop` — stop containers while keeping databases and private files.
- `--setup` / `--rebuild` — re-run bootstrap / rebuild all images.
- `--no-seed` / `--no-roster` — start without demo fixtures or the demo roster.

<details>
<summary>Manual Docker Compose commands</summary>

```sh
python3 scripts/init_env.py
docker compose --profile bootstrap build setup
docker compose --profile bootstrap run --rm -T setup
docker compose --profile application up -d --build
docker compose --profile application ps
docker compose --profile application cp django:/var/lib/campus/demo-accounts.json private/demo-accounts.json
docker compose --profile application exec -T -e CAMPUS_TEST_ORIGIN=http://127.0.0.1:8081 -e CAMPUS_DEMO_CREDENTIAL_FILE=/var/lib/campus/demo-accounts.json django python scripts/supplement/seed_demo.py
docker compose --profile application exec -T django python backend/manage.py import_campus_roster /dev/stdin < scripts/fixtures/demo-campus-roster.csv
```

Verify the live Helpdesk site or stop the app manually:

```sh
docker compose exec -T web curl -fsS -H "Host: campus.localhost" http://127.0.0.1:8000/api/method/ping
docker compose exec -T web bash -ec "cd frappe-bench && bench --site campus.localhost list-apps"
docker compose --profile application stop
```

</details>

The container workflow was exercised with Podman on Linux x86-64. The test used temporary host networking for the initial source and asset downloads, then ran the app on the normal Compose network. See the [test results](docs/PROGRESS.md#m6-desktop-hosting-and-phone-browser-portability).

### Open on Android or iPhone over Wi‑Fi

1. Connect the phone and the desktop host to the same trusted private Wi‑Fi network. Find the desktop's IPv4 address in its network settings.
2. Set `CAMPUS_BIND_IP` in `.env` to that address, for example `192.168.1.25`. Restart with your OS Docker launcher (e.g. `bash scripts/start-linux-docker.sh --skip-setup --no-build`) or `docker compose --profile application up -d`. If host port 8080 is occupied, also set `CAMPUS_PORT` to an available port.
3. Open `http://192.168.1.25:8080` in Chrome on Android or Safari on iPhone, using the host's address and selected port. Use that same URL on the desktop during the demo. Select a JPEG, PNG or WebP when attaching evidence. A screenshot is a convenient option on iPhone.

If the desktop opens the address and the phone cannot, check that the host firewall permits the app port on the private network and that Wi‑Fi allows devices to reach each other. Use only fictional records in this HTTP mode. Keep router port forwarding off. Restore `CAMPUS_BIND_IP=127.0.0.1` and restart when finished. The UI uses Tailwind 4, whose core browser baseline is Chrome 111, Safari 16.4 and Firefox 128. [Browser baseline](https://tailwindcss.com/docs/compatibility) · [Docker Desktop port networking](https://docs.docker.com/desktop/features/networking/)

## Run Campus Helpdesk locally

The non-container native stack targets **Fedora 45 Linux x86_64** with Node 22.23.4 and npm 10.9.9. Every `start-*-native.*` launcher checks all required native runtimes upfront; if any are missing or incompatible on that device, it lists every missing item and directs you to the matching `start-*-docker.*` launcher. On Fedora 45:

```sh
bash scripts/start-linux-native.sh
```

Add `--compiled` to serve the built `frontend/dist` bundle instead of the Vite dev server, or `--runtime runtime-name` to isolate a separate local database. For phone access with the native launcher, run `CAMPUS_BIND_IP=192.168.1.25 bash scripts/start-linux-native.sh` with the desktop host's private address.

<details>
<summary>Manual native commands</summary>

```sh
bash scripts/m0/prepare.sh
.venv/bin/python -m pip install -r backend/requirements.txt
npm ci --prefix frontend
bash scripts/m1/run.sh -- .venv/bin/python scripts/supplement/seed_demo.py
bash scripts/m1/run.sh
```

</details>

Open **http://127.0.0.1:8080**. The startup command prints the path to a mode-0600 demo credential file. Open it locally and sign in as `student01@example.com` with the `student01` password. Use `student02@example.com` for the requester isolation check, `staff01@example.com` to see the shared requester interface, `support01@example.com` to see all Campus tickets, and `admin01@example.com` for Django Admin at `/admin/`. The loopback-only native launcher initializes the five fictional accounts with a shared demo password. Later starts preserve existing credentials and administrator changes. Repeat startup preserves the site and accounts. Press Ctrl+C in the terminal to stop the local processes.

The native launcher uses an independent `.venv/m0/runtime-m1` volume. MariaDB stores Django accounts in `campus_auth` and Helpdesk records in the separate Frappe site database. The launcher applies the versioned Frappe custom fields, installs Campus Ops before starting Frappe, runs the Django migrations and provisions fictional accounts. Django uses the Agent token from the local site's private file. Vite forwards `/api/`, `/accounts/`, `/admin/` and `/static/` to Django at 8081 and preserves the browser host for CSRF verification. It exposes the app on 8080. Frappe serves Django on 8082. [Vite proxy options](https://vite.dev/config/server-options#server-proxy) · [Django REST Framework CSRF guide](https://www.django-rest-framework.org/topics/ajax-csrf-cors/)

### Demo signup and Django Unfold Admin

Open **Create a Student or Staff account** on the sign-in page. Enter a matching demo ID and campus email, then choose and confirm a password with eight or more characters, an uppercase letter, a number and a symbol.

|Role|Campus ID|Campus email|
|---|---|---|
|Student|`ST-26001`|`newstudent@example.com`|
|Staff|`EMP-26001`|`newstaff@example.com`|

The OS launcher scripts import the fictional roster automatically when the roster table is empty. To re-import it manually into a running native or Docker demo:

```sh
# Native
DB_HOST=127.0.0.1 DB_PORT=13306 .venv/bin/python backend/manage.py import_campus_roster scripts/fixtures/demo-campus-roster.csv
# Docker
docker compose --profile application exec -T django python backend/manage.py import_campus_roster /dev/stdin < scripts/fixtures/demo-campus-roster.csv
```

The MariaDB roster represents the college records in this template. The command takes a complete UTF-8 CSV with the columns `role,campus_id,email`. Each ID and email must be unique. A successful import replaces signup eligibility. Existing accounts and ticket ownership stay intact, including for IDs omitted from a later roster. An existing ID with conflicting identity details rejects the import. Reimporting the demo CSV does not let someone register an ID a second time.

Django matches both the ID and assigned email, locks the eligible row, and creates the hashed-password account and its requester group in one transaction. Use fictional identities for the demo. The sign-in page also links to **Admin login** at `/admin/login/`. Admin accounts must use that link. Django Unfold shows four operational counts, recent incidents, seven days of resolution activity (IST), and account and roster tools. [Django Unfold quickstart](https://unfoldadmin.com/docs/installation/quickstart/)

Overview and the operational pages under `/admin/support/` share the Django Unfold header and horizontal workspace menu. The signed-in account, change-password link, and Sign out are in the footer. React updates the content area as you move among Tickets, Duplicates, Incidents, Notices and Reports. These pages read data through `/admin/api/`. Every Admin API also runs the existing endpoint permissions and validation. For example, `/admin/support/tickets` reads `/admin/api/support/tickets/`. Requester and Support pages keep their existing routes and `/api/` endpoints. The development runner loads the React workspace from Vite on the same origin. The compiled build resolves the workspace JavaScript and stylesheet through the Vite manifest.

### Verify reporting and the status workflow

The report form offers 13 categories with at least six subtype choices per category. Choose Other to type the actual category name. It stays under the Other filter and appears by name in ticket detail. You can attach up to five still JPEG, PNG or WebP images, each up to 5 MB. Django checks and re-encodes images before storing them privately in Frappe. If an upload fails, retry the remaining images from the form after the ticket is saved.

Stop the regular app first so the test stack can bind the same ports. The following command uses a dedicated disposable database and creates fictional test tickets. A repeat uses the same test runtime and adds new test tickets.

```sh
CAMPUS_RUNTIME=runtime-m2-verify CAMPUS_WEB_WORKERS=2 bash scripts/m1/run.sh -- bash -ec '
    .venv/bin/python backend/manage.py makemigrations --check --dry-run
    .venv/bin/python scripts/m1/check_live.py
    npm run test:browser --prefix frontend
    CAMPUS_VERIFY_OUTAGE=1 .venv/bin/python scripts/m2/check_live.py
'
npm run build --prefix frontend
```

The browser check uses Google Chrome at `/usr/bin/google-chrome` when present and Playwright's Chromium otherwise. Set `CAMPUS_CHROME` to the path of another installed Chrome or Chromium binary if needed. The HTTP checks cover ticket and upload replay, malformed files, attachment limits, two-user isolation, CSRF, filters and paging, transition validation, rollback and concurrent updates. The last check stops Frappe on the disposable site and verifies Django's error response.

Run the same browser workflow against a disposable site with `CAMPUS_TEST_BROWSER` set to `chromium`, `firefox` or `webkit`. Optional `CAMPUS_TEST_DEVICE` names include `Pixel 7`, `Desktop Firefox`, `iPhone 13` and `iPad (gen 7)`. Keep the browser and device profile matched. Set `CAMPUS_DEMO_CREDENTIAL_FILE` to the disposable account file and `CAMPUS_TEST_ORIGIN` to the disposable app URL if the launcher has not supplied them. Use `CAMPUS_TEST_INSECURE=1` when checking the private HTTP setup. Install the required Playwright browsers with `node frontend/node_modules/playwright-core/cli.js install chromium firefox webkit`. [Playwright browser setup](https://playwright.dev/docs/browsers)

### Follow one ticket through the code

- [Django's user model](backend/accounts/models.py) gives each account a stable UUID and unique normalized email. Session authentication and Django Groups determine access before ticket queries. Campus Staff accounts use the requester screens. Django's `is_staff` flag governs account administration separately.
- [Ticket views](backend/tickets/views.py) validate submission fields, derive owner and email from the session, and scope Frappe queries by requester UUID before paging. A foreign ticket ID yields 404. Responses contain explicit fields. The [Frappe client](backend/core/frappe_client.py) calls a fixed resource with a server-side token and bounded timeouts.
- [Frappe custom fields](scripts/m1/configure_ticket_fields.py) store the owner, submission key and payload digest on the HD Ticket. The key combines the account UUID and the request UUID, and MariaDB enforces uniqueness. A replay returns the original creation response. A key reused with different content returns 409. After an uncertain write Django looks for the committed ticket before returning an error.
- [The React form](frontend/src/NewTicket.jsx) keeps the key in a ref, so rendering the form again keeps the same key for the same submission. Axios sends the Django CSRF cookie as a header for same-origin requests.
- [Campus Ops](frappe_extension/campus_ops/tickets.py) inserts the ticket and its creation event in one Frappe request. Each status update locks the ticket row, checks for a replay, verifies the current revision and allowed status change, then saves the ticket and appends its event in one transaction. The event stores the actor UUID, operation key, timestamp and resolution note. A database constraint protects each ticket's event sequence and operation IDs. Django sends the browser only the event fields it needs. [Frappe transaction model](https://docs.frappe.io/framework/user/en/api/database#database-transaction-model)

To walk through status changes, submit a ticket as a student, then open it as Support. Use **Start work**, enter a resolution note, then use **Resolve ticket**. Reopen the student view to see the saved history and the note. Use the Campus Support screen for these changes. Before each new update, Frappe checks the full event sequence against the ticket's current status and revision. A mismatch blocks further changes for review. After an uncertain write, Django looks for the committed result using a private request body so notes stay out of URLs. On upgrade, existing Open Campus tickets receive an initial event using their original creation time.

### Review and prioritize incidents

Open **Review queue** as Support and select an unresolved standalone report. Review the five score components and open a related ticket or incident. You can reject a suggestion with a reason. If the relevant text or classification changes, the pair can appear again. Use **Create an incident** to confirm selected reports and assign an active Support agent. On an existing incident, you can confirm another link or unlink a ticket with a reason. The tickets keep their separate statuses, owners, and history.

The incident board orders by effective band and then score. Open an incident to see severity, criticality, distinct reporter impact, urgency and age. The queue calculates current priority with a shared timestamp. Changes to membership or severity save the new breakdown in Frappe. Use **Refresh saved priority** to persist a newly calculated result at the current revision. An override needs a reason and expiry, and cannot lower the 48-hour Medium, 96-hour High or blocked live-exam Urgent floor.

The [ranking policy](backend/incidents/policy.py) uses 85 for strong suggestions and 65 for review. The thresholds are provisional. The held-out fictional fixture found three of four labeled pairs at the suggestion threshold, and every incident family had a labeled match in the top five. One report filed under the wrong category scored 56.20 and could still be found by manual search. [TF-IDF vectorizer](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html) · [Fixture labels](scripts/m3/match_fixtures.json)

```sh
.venv/bin/python scripts/m3/check_scoring.py
CAMPUS_RUNTIME=runtime-m3-verify CAMPUS_WEB_WORKERS=2 bash scripts/m1/run.sh -- bash -ec '
    .venv/bin/python scripts/m1/check_live.py
    .venv/bin/python scripts/m2/check_live.py
    .venv/bin/python scripts/m3/check_live.py
    npm run test:browser --prefix frontend
'
```

## Run the live M0 check

Use Fedora 45 x86_64 with Python 3.14.11, Git, curl, Bash, gcc, make, ar, tar, xz, rpm, rpm2cpio, cpio, sha256sum, flock and libmariadb.so.3. Run as your regular user on a trusted development host. Use a dedicated disposable checkout and free loopback ports 13306, 16379 and 8082. This procedure exercises the backend HTTP API. The native Redis service uses loopback without a password, so other local users on the same host can reach it. Browser asset build and Desk UI checks belong to the full setup.

```sh
bash scripts/m0/prepare.sh
bash scripts/m0/run.sh
```

Run preparation once per checkout. If the dependencies are already installed, run only the second command. Preparation checks downloaded archives against [SHA256SUMS](scripts/m0/SHA256SUMS) and installs separate [Django](scripts/m0/django.txt) and [Frappe](scripts/m0/requirements.txt) environments. The earlier progress log records a rehearsal that built fresh environments from cached archives and packages. The independent review reused the verified dependencies and created a fresh database, site and credentials. The exact Fedora RPM or Debian archives may move. If an archive is missing or its checksum differs, stop and verify its replacement before updating the manifest.

Run the second command again to check persistence. It reserves the runtime for one run, checks for occupied ports, starts MariaDB and Redis on loopback, and initializes a disposable site with the installer Bench uses. It inspects metadata, applies fixtures twice, checks the M0 Agent and starts the worker, scheduler and Gunicorn. A queued site read proves the worker can process a job, and the scheduler lock confirms startup. The final Python probe checks authenticated persistence and guest denial. It stops its processes on exit. Keep the ignored .venv/m0/runtime directory private. It contains database files, server logs, site configuration and generated credentials. If setup fails, inspect .venv/m0/runtime/site.log locally. Deleting the virtual environment also deletes the test site.

| Component | Tested version | Source revision |
|---|---|---|
| Framework | 16.68.0 | `1e59ebb8121933131de8bea83d58e8e6c80ac43b` |
| Helpdesk | 16.4.0 | `251c77ee432d943c5bba371a517c7b3c858e8346` |
| Telephony | 0.0.1 | `ce3eed5283b4145c4d9fd9e79f3fc24aff0a5896` |
| MariaDB / Redis | 11.8.9 / 7.4.2 | Local binaries and source checksums in manifest |
| Django / mysqlclient | 5.2.20 / 2.2.7 | Python 3.14.11 |

**Independent result on 27 December 2026.** The existing site returned ticket 0002. A separate fresh site created its own ticket 0002 and returned it after restart. The identifier may differ on another site. The probe matches the exact saved subject, description, Academic Systems, student01@example.com and Open. A separate guest GET returned HTTP 403. Both database accounts were denied access to each other's database with MariaDB error 1044. Django's own driver connected to campus_auth. The setup account handles provisioning and a local database readiness check.

**Private access.** [provision_m0.py](scripts/provision_m0.py) creates campus-api@example.com with the built-in Agent role. A create-only role failed when the Helpdesk communication hook saved the ticket again. Non-agent inserts also replace raised_by with the session email. Agent can read and update tickets across requesters. Keep the token server-side. The script verifies that the account is enabled and has ticket read, create and write rights with no manager role or ticket delete permission. It commits the account before writing keys to an owner-only site file and refuses to replace existing credentials.

**Fixtures.** [configure_site.py](scripts/configure_site.py) validates the installed field mappings. Contact is optional. HD Ticket Type uses Prompt naming. The patch creates Academic Systems and Campus Network, enables In Progress with category Open, sets Open as the creation default and checks all four built-in statuses. It stops if an enabled SLA supplies a conflicting creation default so the operator can review that SLA. The probe omits status when creating a ticket to exercise the real default. [Helpdesk status settings](https://docs.frappe.io/helpdesk/ticket-status)

## Offline checks and Docker prerequisites

Run from the project root. The host has Git 2.98.0, Docker client 29.10.2, standalone Compose v2.29.1, Python 3.15.3 and Node 22.23.4. Use Python 3.14.11 for the isolated environment. The smoke script needs only the standard library. On a fresh checkout run the first two commands once. This workspace already has both files/directories.

```sh
python3.14 -m venv .venv
python3 scripts/init_env.py
docker compose --profile bootstrap config -q
bash -n scripts/bootstrap.sh
.venv/bin/python -m compileall -q scripts
.venv/bin/python -m unittest discover -s scripts -v
```

Keep .env private. The generator creates independent random values with mode 0600 and refuses replacement. Never share expanded Compose config, process listings during setup, site configs or tokens. Keep the same credentials when reusing volumes. Database setup runs on first initialization only.

## Reviewer setup

Clone the private repository with your authorized GitHub account, then follow the [Docker setup](#run-with-docker-on-windows-macos-or-linux) or the [native Fedora setup](#run-campus-helpdesk-locally).

```sh
git clone https://github.com/Ayush-0117/Campus-HelpDesk.git
cd Campus-HelpDesk
```

The native clean-clone rehearsal used checksum-verified cached archives and fresh databases, site credentials and package environments. The seeded workflow, Chrome check, rollback and bounded Frappe outage passed. See the [commands and observed results](docs/PROGRESS.md#m6-native-clean-clone-rehearsal).

## Manual reviewer checklist

1. Start the services, verify installed Helpdesk and sign in using the documented fictional account.
2. Create a ticket with title, description, category and subtype. The signed-in account supplies the requester email. Confirm Open and record the ticket ID. The live M1 check independently reads the type, owner and state from Frappe.
3. Find it using both category and status. Check newest-first order and details.
4. As Support, open the ticket and check that **Start work** is available. The [authenticated M2 test](scripts/m2/check_live.py) in the disposable run above attempts Open → Resolved and expects HTTP 409 with no new history.
5. Move to In Progress. Try a whitespace-only resolution note and verify rejection. Resolve with a real note.
6. Refresh or sign in again. Verify timestamps, history, final note and agreement with Frappe. Inspect Network to confirm Django handled every browser ticket request.
7. Use the [disposable verification command](#verify-reporting-and-the-status-workflow) to demonstrate the backend rejection, forced rollback, concurrency and replay. Run it separately from the main demo because both stacks use the same ports.

## Supplemental reviewer walkthrough

1. Sign in as Student One. Report a fictional issue, choose a subtype and attach a private image. Filter **My tickets** by title, category and status. Student Two should receive 404 for the ticket and image.
2. As Support, use **Dashboard** to see live counts and one ranked row per active incident or standalone report. In **Support tickets**, verify priority contributions, start a ticket, reject a blank resolution note, then resolve. Back as Student One, create a follow-up and check that the original history is intact.
3. Confirm related reports in **Review queue**, assign an active agent, and preview the exact member set in **Incidents**. Start work before resolving. The UI polls Frappe's durable item counts and offers **Reconcile batch** after an interruption. Frappe commits each successful item with its ticket change and history event. One operation ID per item makes retries safe.
4. In **Publications**, review the audience and preview a notice or resolved incident report. Publish explicitly, then check **Notices** or **Reports** as a recipient. The report uses reviewed text and verified facts. Service restoration time stays unknown unless independently verified.
5. Sign in as the fictional administrator. Show the native user list, department and group filters and read-only requester ID.

The setup's repeatable seed supplies four private tickets in three states, a draft and a published notice. Use the two exam reports for duplicate review and the resolved **Fictional campus account cannot sign in** ticket for the saved timeline. See the [recording outline](docs/Campus_Helpdesk.md#twenty-minute-recording-plan) and [AI usage](AI_USAGE.md).

Run supplemental acceptance on the same disposable runtime used for M3. The scale fixture creates 300 fictional, non-login reporter accounts.

~~~sh
CAMPUS_RUNTIME=runtime-m3-verify CAMPUS_WEB_WORKERS=2 bash scripts/m1/run.sh -- bash -ec '
    .venv/bin/python scripts/m1/check_live.py
    .venv/bin/python scripts/m2/check_live.py
    .venv/bin/python scripts/m3/check_live.py
    .venv/bin/python scripts/supplement/check_access.py
    .venv/bin/python scripts/supplement/check_workflow.py
    .venv/bin/python scripts/supplement/check_recovery.py
    .venv/bin/python scripts/supplement/check_publications.py
    .venv/bin/python scripts/supplement/check_dashboard.py
    npm run test:browser --prefix frontend
'
CAMPUS_RUNTIME=runtime-m3-verify CAMPUS_WEB_WORKERS=2 bash scripts/m1/run.sh -- .venv/bin/python scripts/supplement/check_scale.py --interrupt
~~~

The dashboard uses saved priority snapshots and displays when they were evaluated. **Refresh priority** refreshes up to five active rows per request and reevaluates their pending match status. A capped candidate snapshot is explicitly marked.

### Native backup and restore

While the regular demo is running, run the backup command. It requires the host mysqldump client and creates a private Bench backup with files and a separate Django dump. Pass that directory to the isolated drill, which imports both databases into a new socket-only MariaDB instance and checks ownership references, ticket history and private files.

~~~sh
bash scripts/supplement/backup.sh
bash scripts/supplement/check_restore.sh <protected-backup-directory>
~~~

### Compose backup, retention and base-image digests

For the Docker Compose demo or staging stack (set `CAMPUS_STAGING_BACKUP=1`, `COMPOSE_PROJECT_NAME`, and `CAMPUS_ENV_FILE` for staging), use the containerized backup and isolated `--network none` restore drill:

~~~sh
bash scripts/supplement/backup_compose.sh
bash scripts/supplement/check_restore_compose.sh <protected-compose-backup-directory>
~~~

- **RPO / RTO note (staging template):** Without scheduled off-host backups, RPO equals the interval since the last manual backup (`backup.sh` / `backup_compose.sh`). Keep encrypted off-host copies in a real campus deployment. RTO for single-host MariaDB + site archive restore is typically under 30 minutes for demo-sized datasets.
- **Data-retention policy:** Only fictional data belongs in this repository and reviewer demo. For a campus pilot, define institution-approved retention limits for tickets, audit events, private evidence images, and backup archives before onboarding real users.
- **Out-of-scope auth features:** Roster-gated Student/Staff signup is the assignment boundary. Email OTP, password recovery, and institutional SSO are deferred to a future campus-pilot phase.
- **Internal network transport:** Inside a single-host Docker Compose bridge network, internal Django-to-Frappe traffic (`http://web:8000`) is unencrypted. Any split-host deployment must add TLS/mTLS between Django and Frappe.
- **Digest pinning:** Base images in `compose.yaml`, `compose.staging.yaml`, `backend/Dockerfile`, `frontend/Dockerfile`, and `scripts/bench.Dockerfile` are pinned by `@sha256:<digest>`. Refresh a digest deliberately with `docker buildx imagetools inspect <image>:<tag>` (or `podman image inspect --format '{{index .RepoDigests 0}}' <image>:<tag>`), update the pinned references, rebuild, and rerun verification.
- **Script portability:** `scripts/m0/prepare.sh` targets Fedora 45 Linux `x86_64`; macOS, Windows, and ARM64 hosts should use Docker Compose. Only `check_dashboard.py`, `check_publications.py`, and `seed_demo.py` are pure-HTTP `CAMPUS_TEST_ORIGIN` scripts; the remaining live checks (`scripts/m1/check_live.py`, `m2/check_live.py`, `m3/check_live.py`, `check_access.py`, `check_workflow.py`, `check_recovery.py`, `check_batch_recovery.py`, `check_scale.py`) also expect the local native bench/runtime directory and `127.0.0.1:8082`. `scripts/supplement/backup.sh` sets `LD_LIBRARY_PATH` to the Debian MariaDB libraries bundled under `.venv/m0/db/usr/lib/x86_64-linux-gnu` while invoking `mysqldump`/`mariadb-dump`. `scripts/m0/django.txt` and `scripts/m0/requirements.txt` are installed into separate virtual environments (`requests` versions are pinned independently for Django vs Frappe 16.68.0).

## Private HTTPS staging

Use the staging override with a **separate Compose project**, a separate private environment file with generated credentials, and a loopback-only TLS certificate trusted by your browser. Set `CAMPUS_TLS_DIR` in that environment file to an absolute directory containing `cert.pem` and `key.pem` for `CAMPUS_STAGING_HOST` (default `localhost`). The certificate may be signed by your organization's internal CA. The `!override` tags require Docker Compose 2.24.4 or later. [Docker Compose documentation](https://docs.docker.com/desktop/features/vmm/performance-checks/compose-startup/)

Keep `db` running in the same staging project after the `setup` command. The one-shot `migrate` service runs automatically before `django` starts on `up -d`.

```sh
docker compose --env-file /private/campus-staging.env -p campus-staging -f compose.yaml -f compose.staging.yaml --profile bootstrap build setup
docker compose --env-file /private/campus-staging.env -p campus-staging -f compose.yaml -f compose.staging.yaml --profile bootstrap run --rm -T setup
docker compose --env-file /private/campus-staging.env -p campus-staging -f compose.yaml -f compose.staging.yaml --profile staging build migrate django edge
docker compose --env-file /private/campus-staging.env -p campus-staging -f compose.yaml -f compose.staging.yaml --profile staging up -d
```

With the dependencies bootstrapped, create the staging administrator explicitly with `docker compose ... --profile staging exec django python manage.py createsuperuser`, using the same environment, project and Compose files. Open `https://localhost:8443/admin/` or the configured staging host. The staging web command skips demo seeding. Roster self-signup is disabled in this profile until a campus-approved way to verify identity is selected. The original local demo still uses roster signup with fictional data.

Caddy is the only published service. It shares an isolated `edge-net` bridge network with Django only, serves collected static assets, and forwards browser requests to Django using the same origin. It supplies the trusted HTTPS scheme and overwrites the client-address header (`DJANGO_TRUSTED_PROXIES` defaults to RFC 1918 CIDRs inside `compose.staging.yaml`; narrow it to Caddy's exact IP/CIDR for split-host deployments). Gunicorn serves Django and Frappe. The rate limits share Redis across Django workers (when `REDIS_RATE_PASSWORD` is set and `CAMPUS_RATE_CACHE` is unset, the staging container derives the URL-encoded Redis URL automatically). The Django health probe checks MariaDB and makes an authenticated Frappe read using the private Agent file. `check --deploy` is run with the staging settings. HSTS subdomain and preload options depend on campus domain policy.

[OpenAPI browser contract](docs/openapi.yaml) covers both API namespaces, session/CSRF headers, replay and common errors. The previous-submission lookup is scoped to the signed-in creator. The report form saves only the pending operation UUID under its signed-in account in browser session storage. Reloading preserves the lookup key in the same tab. The form can recover the ticket ID, and pending image files must be reselected after reload. Search inputs wait 300 ms before applying text to the URL.

Run the complete browser suite against the compiled entries using the disposable native stack below. This tests compiled assets with the existing native test server. Use the HTTPS staging profile to validate the production edge and runtime separately.

```sh
npm run build --prefix frontend
CAMPUS_COMPILED=1 CAMPUS_RUNTIME=runtime-m2-verify CAMPUS_WEB_WORKERS=2 bash scripts/m1/run.sh -- bash -ec '
    .venv/bin/python backend/manage.py import_campus_roster scripts/fixtures/demo-campus-roster.csv
    .venv/bin/python scripts/m1/check_live.py
    npm run test:browser --prefix frontend
    CAMPUS_VERIFY_OUTAGE=1 .venv/bin/python scripts/m2/check_live.py
'
```
