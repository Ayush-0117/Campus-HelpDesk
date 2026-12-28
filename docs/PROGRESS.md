# Implementation status

Ayush approved the M0 review and authorized M1. The native M1 stack connects React, Django and real Frappe Helpdesk. Earlier results and failures remain in the session history.
Official receipt date and deadline remain unconfirmed. Day 4 stays reserved for delivery.

|Milestone|Status|Evidence or blocker|
|---|---|---|
|M0 Live Frappe|Independently passed via native setup|Fresh create, restart read, guest 403, DB isolation, worker job. Docker blocked.|
|M1 Private API and React path|Verified locally|T01–T02, two-user isolation, idempotent creation, Chrome requests.|
|M2 Transactional lifecycle|Verified locally|T03–T05, Chrome workflow, live Frappe rollback, concurrency, retry and outage.|
|M3 Matching and priority|Verified locally|T07 formulas and labeled fixtures, live Support review, membership, assignment and scoring.|
|M4 Bulk work and publications|Verified locally|Private image validation, worker interruption at 185/300, native history verification and audience-scoped publication. |
|M5 Integrated demo|Verified core and main supplemental flows|API/Chrome regression, Admin, queue, priority, evidence retry and publication preview. Remaining edge checks appear below. |
|M6 Reproduction and delivery|Native T10 passed and source available in private GitHub repository|Authenticated GitHub clone and local reviewer rehearsal passed. Reviewer access, recording and submission remain pending.|

## 27 December 2026 · M0 · R01, R05, R06 and T01 infrastructure only

**Original recovery plan before the native check:** `docker version`. Require both Client and Server, then follow [README](../README.md) from the live M0 procedure. Check host Git status before initializing anything. If this is a new folder without Git metadata, run `git init -b main` in the writable project root. No push or submission.

### Inspection and installation

- Read AGENTS.md, START_HERE.md, README.md, AI_USAGE.md, all five docs and the original assignment. Only root AGENTS.md found. No previous runtime evidence. Added the original form target to docs/ASSIGNMENT.md.
- `pwd`, `ls -la`, `git --version`, `nproc`, `free -h`, `df -h .`, `python3 --version`, `python3.14 -V`, `node --version` succeeded. Fedora 45 x86_64, 4 logical CPUs available, 11 GiB RAM (7.0 GiB available), 76 GiB disk free. Git 2.98.0, Python 3.15.3 and 3.14.11, Node 22.23.4.
- `git status -sb` and `git log -3 --oneline` failed (128, “not a git repository”). `git init -b main` failed creating .git/hooks/ (“Read-only file system”). Workspace changes are uncommitted. Ignore rules checked separately with git check-ignore in a temporary repository.
- `docker version` showed client 29.10.2 then “permission denied while trying to connect to the docker API at unix:///var/run/docker.sock”. `docker compose version` unknown command. `docker-compose version` succeeded (v2.29.1). `docker-compose ls` denied. `podman version` failed with “mkdir /run/user/1000/libpod: read-only file system”.
- `ss -ltn` reported “Cannot open netlink socket: Operation not permitted”. Python loopback bind probes on 8080, 8081 and 8082 all failed with EPERM. Host availability unknown.
- `python3.14 -m venv .venv` succeeded. `.venv/bin/python -m pip install --retries 0 'Django>=5.2.8,<5.3' requests` failed, no matching distribution. Explicit PyPI retry for Django failed with “Failed to resolve 'pypi.org'”. `git ls-remote https://github.com/frappe/helpdesk.git refs/heads/version-16` failed (128, “Could not resolve host: github.com”). Web documentation was accessible separately. No application dependencies installed.

### Preparation and evidence

- Added .gitignore, .env.example, scripts/init_env.py, compose.yaml and scripts/bootstrap.sh. `python3 scripts/init_env.py` succeeded, mode 600. Repeat refused as intended. Local .env and .venv are private and ignored.
- `docker-compose --profile bootstrap config -q` and `bash -n scripts/bootstrap.sh` exited 0. Parsed Compose JSON in memory to check common image and volume, loopback web port only and absence of setup credentials in web, worker and scheduler environments. Passed. Avoid logging expanded config.
- `docker-compose run --rm -T setup < scripts/bootstrap.sh` exited 1, “dial unix /var/run/docker.sock: connect: operation not permitted”. No site created. Framework and Helpdesk version-16, Telephony default, Bench latest, Redis 7 and MariaDB 11.8 are candidates only. No downloaded revisions, image digests or live version evidence. The upstream example's older branches were not copied.
- Added scripts/configure_site.py, scripts/smoke.py and scripts/test_smoke.py. `.venv/bin/python -m compileall -q scripts` exited 0. `.venv/bin/python -m unittest discover -s scripts -v` exited 0, five offline client tests passed. `.venv/bin/python scripts/smoke.py` exited 1 with “Configure the restricted Frappe API credentials first” before HTTP. Updated README.md and AI_USAGE.md. Programming judgment pending candidate review.
- Still required: run setup, confirm routing, installed apps, database grants, actual fields and contact behavior, reapply status/type fixtures, inspect overrides, provision restricted credentials and verify first write, fresh read, anonymous denial and repeat seed against a disposable site. Record actual pins and sanitized results. No T01–T10 acceptance test has passed yet. No approved design changes.

## 27 December 2026 · M0 retry · local services

- Network retry succeeded for GitHub and PyPI. Loopback bind probes succeeded for 8080–8082 in this session only. Host `ss -ltn` still denied. `git status -sb` still exited 128. `docker version` still denied access to the Unix socket. The automatic approval policy rejected an escalated Docker version check. No sudo credential was used. The project .git directory remains read-only.
- Installed .venv packages with `.venv/bin/python -m pip install --no-cache-dir --index-url https://pypi.org/simple 'Django>=5.2.8,<5.3' requests` and mysqlclient 2.2.7 using local MariaDB and Python headers. `.venv/bin/python -m django --version` returned 5.2.20. Requests 2.34.2. Python 3.14.11. No Django migration or M1 app.
- Separate disposable diagnostic environment in ignored .venv/m0. Extracted Debian MariaDB 11.8.9 locally and built Redis 7.4.2 from source. MariaDB required libaio and libedit. Default Unix socket startup failed with “Operation not permitted”. Used TCP only with --socket=, 127.0.0.1:13306 and Redis on 127.0.0.1:16379. Different tool invocations have isolated loopback namespaces. Ran both processes in one shell and stopped them after each test.
- From .venv/m0, `bash services.sh python3 create_auth.py` then `bash services.sh "$PWD/../bin/python" check_auth.py` succeeded. SQL returned 1, Redis PONG, Django connected to campus_auth. USE mysql as campus_auth denied (1044). This does not yet establish two-way Frappe separation. Local diagnostics are not the Compose reproduction procedure.
- Helpdesk upstream HD Ticket Type uses Prompt naming. Corrected scripts/configure_site.py to supply the name. HD Ticket raised_by and ticket_type use permission level 7. Added scripts/provision_m0.py to configure a dedicated account on the disposable site. README updated for permissions. Pending live tests.

### Live result · M0 exit evidence

The Docker socket stayed unavailable, so the live check used isolated user-space servers, the same upstream apps and one MariaDB with two restricted database identities. No upstream application source was modified. This is a local verification path. Compose, Docker image digests, browser assets and the complete reviewer installation remain unverified.

- GitHub shallow clones of Framework and Helpdesk failed with HTTP/2 resets and early EOF. Downloaded exact-revision source archives over HTTPS. See [README](../README.md) for commit IDs and [checksums](../scripts/m0/SHA256SUMS). Verified Framework 16.68.0, Helpdesk 16.4.0 and Telephony 0.0.1 by importing the installed apps and checking the actual site list. uv 0.14.0 checked 193 packages including pip. Django remains in a separate environment.
- Initial restricted role authenticated and listed tickets but POST returned 403. A diagnostic insert rolled back after tracing the write permission check in HD Ticket.on_communication_update. Helpdesk's customer insert rules also replace raised_by with the session email. Replaced that approach with the native Agent role on a dedicated fictional account. Agent has cross-ticket access. Checked read/create/write, no HD Ticket deletion and no manager role. Only the private site directory contains the generated token for this run. Do not publish it.
- Added scripts/m0/prepare.sh, run.sh, site_setup.py, common_site_config.json, requirements.txt, django.txt and SHA256SUMS. Updated scripts/configure_site.py, scripts/provision_m0.py, scripts/smoke.py, scripts/test_smoke.py, README.md and AI_USAGE.md. The native installer uses the version-specific Frappe installer directly, with a local setup account. Django never reads Frappe tables.
- `bash scripts/m0/run.sh` exited 0. MariaDB 11.8.9, Redis 7.4.2 PONG, native app list and campus.localhost ping verified. Both DB accounts were denied access to the opposite database (1044). The shared worker processed a job. Scheduler process startup was checked, periodic execution was not tested. Fixed an initial Redis shutdown race by waiting for workers before stopping Redis. Clean shutdown verified.
- Live metadata confirmed optional Contact, raised_by Email, ticket_type Link and status Link. Applied configuration twice. Verified Open default, In Progress under Open, Resolved under Resolved. Retained built-ins. Python POST created 0002. Separate GET matched the submitted fields and Open. Guest GET returned 403. Second invocation and service restart reused 0002. Repeated after adding a description check. This tests the infrastructure part of T01, not Django validation, React or application idempotency.
- `.venv/bin/python -m unittest discover -s scripts -v` passed 5/5. `.venv/bin/python -m pip check --no-cache-dir`, `.venv/bin/python -m compileall -q scripts` and `docker-compose --profile bootstrap config -q` passed. Git status still fails (128). No commit, push, share or submission.
- Separate temporary project rehearsal passed with fresh credentials, new virtual environments, database and site. Reused verified source archives and a uv download cache. `bash scripts/m0/prepare.sh` and `bash scripts/m0/run.sh` exited 0. The first probe created 0002 and the second reused it. The final shutdown and ping checks were rerun in the main workspace. This was not a Git clean-clone test.

**Next command** — `bash scripts/m0/run.sh` from the root to recheck the saved M0 site. Expect reuse and guest 403. M1 remains untouched. Define the Django user before any migrations when M1 begins.

## 27 December 2026 · Independent M0 review · R01, R05, R06 and the infrastructure portion of T01

Read the assignment, instructions, build plan, full synopsis, research log, README and AI record. Only the root AGENTS.md applied to project source. Reviewed the native and Compose setup, fixtures, account provisioning and HTTP probe. The verified native path keeps Django's account database separate, and the Python smoke test reaches Frappe through HTTP. This is M0 evidence. The application acceptance tests T01–T10 remain pending.

### Findings and changes

- `scripts/m0/run.sh` now refuses an occupied loopback port and serializes runs of the same runtime. Cleanup runs on exit or interruption. A queued Frappe site read now verifies the worker can execute a job, and the scheduler's lock confirms startup. Periodic scheduling remains unverified.
- `scripts/m0/site_setup.py` verifies the effective Frappe configuration, including environment overrides, before provisioning. It requires the local MariaDB and Redis endpoints and verifies the expected installed app set and versions. The MariaDB readiness client uses an explicit loopback host and port.
- `scripts/configure_site.py` verifies field types, optional Contact, the two ticket types and built-in status categories. It rejects an enabled SLA with a conflicting creation default before applying fixtures. SLA settings are left for the operator to review. [Helpdesk status settings](https://docs.frappe.io/helpdesk/ticket-status)
- `scripts/provision_m0.py` verifies an enabled Agent account, the expected roles, ticket permissions and owner-only credential storage. It commits the account before exporting its keys and refuses to replace an existing credential file. The built-in Agent is a trusted local service identity with access across requesters. Django must enforce requester ownership before calling it.
- `scripts/smoke.py` now requires the exact stored description. `scripts/test_smoke.py` covers the case where unexpected text is appended to the expected description. Updated README.md, AI_USAGE.md and this log. No upstream source or existing configuration or credentials were changed. No dependencies were reinstalled.

### Commands and results

|Check|Observed result|
|---|---|
|`bash scripts/m0/run.sh` before changes|The existing site reused 0002 twice. Guest HTTP 403 and two-way MariaDB isolation passed.|
|`bash scripts/m0/run.sh` after changes|The existing site reused 0002. A separate disposable project initialized a new database, site and credentials using the installed dependencies. It created its own ticket 0002 through Frappe REST and matched the exact subject, description, type, requester and Open by a separate GET. The same ID was returned on repeat and after a full service restart. Every guest GET returned HTTP 403.|
|Database, Redis, worker and cleanup|MariaDB 11.8.9, Redis 7.4.2 PONG, Framework 16.68.0, Helpdesk 16.4.0 and Telephony 0.0.1. Both database users were denied the other's database with error 1044. Django 5.2.20 with mysqlclient 2.2.7 returned campus_auth and 1. The worker completed the queued site read. The scheduler acquired its lock. All three local listeners stopped on exit.|
|Negative checks|A listener on 8082 was detected before startup. The fresh site rejected a conflicting SLA default in a transaction that was rolled back. A conflicting FRAPPE_DB_HOST value was rejected during setup. File contents and modes for .env, native.cnf, both site config files and the API credential file were identical before and after checks on the existing site.|
|Git ignore rules and Markdown links|A temporary Git repository confirmed that private credentials, runtime data, uploads and backups are ignored. .env.example remains trackable. Local links in the edited documentation resolve.|
|`sha256sum -c ../../scripts/m0/SHA256SUMS` from .venv/m0|All 11 archives matched. All 6,248 Framework, 1,347 Helpdesk and 77 Telephony archived source files matched the extracted trees. The installed distributions matched all 9 Django and 190 Frappe requirement entries, including Git dependency commits.|
|`bash -n` on the three shell scripts, `.venv/bin/python -m compileall -q scripts`, `.venv/bin/python -m unittest discover -s scripts -v`|Passed. Six offline tests ran.|
|`.venv/bin/python -m pip check --no-cache-dir` and `.venv/m0/tools/bin/uv --no-cache pip check --python .venv/m0/bench/env/bin/python`|Passed in both environments. uv checked 193 packages. Its default cache path initially failed on the read-only home mount.|
|`docker-compose --profile bootstrap config -q`|Passed. A separate in-memory check confirmed a shared Bench image and volume, loopback-only web publication, and no setup credentials in web, worker or scheduler environments.|
|`docker version` and `git status --short --branch`|Docker client 29.10.2, standalone Compose v2.29.1. Docker still denied daemon socket access on the read-only version check outside the sandbox. Git exited 128 because the active workspace exposes an empty read-only .git mount.|

The default sandbox denied socket creation with EPERM. The native checks succeeded with local loopback access outside the sandbox. Docker execution, browser assets, periodic scheduler execution and clean-clone delivery remain unverified. This review reused dependencies rather than repeating the prior installer rehearsal. Native Redis is loopback-only and intended for a trusted development host.

**Next action** — Ayush reviews this M0 record and approves before any M1 work. To repeat the native check from the existing workspace, run `bash scripts/m0/run.sh`. To verify the remaining Docker path, first run `docker version` in a host shell with access to the Docker daemon.

## 27 December 2026 · M1 · R01, R02, R05 and E01

Ayush approved moving past M0. M1 delivers account management and the create/list/filter/detail path. M2 owns the transactional status and history application workflow. T01 and the browse portion of T02 now exercise the running stack.

### Files and decisions

- `backend/accounts/` defines the email-based user model, immutable owner UUID, Django Groups, account administration, and the private fictional account loader. The initial custom user migration applied before Django Admin and session migrations. Campus Staff and Support accounts do not receive Django's `is_staff` flag. The fictional Admin uses Django's superuser to demonstrate account administration.
- `backend/config/`, `backend/core/`, and `backend/tickets/` provide Django sessions and CSRF, ticket validation, allowlisted Frappe operations, scoped paging and typed error responses. UUID ownership is enforced in the Frappe query before pagination or detail retrieval. Existing M0 tickets have no Campus owner UUID and are outside Campus lists.
- `scripts/m1/configure_ticket_fields.py` applies supported Frappe Custom Fields and verifies the physical MariaDB unique index. The Frappe HD Ticket stores the scoped operation key and digest in the same insert as the ticket. Concurrent attempts with the same account and key can persist only one ticket. A retry reads the winner and compares the payload. Frappe's own insert also creates the timestamped first Communication. The explicit status event schema and rollback check remain M2 work.
- `frontend/` adds the minimal React routes, Vite proxy, Axios CSRF handling, Tailwind styling and a Chrome test. The standard Django login is served on the browser origin alongside React. Added the native M1 launcher and live checks, updated .env.example, README.md, AI_USAGE.md and ignore rules. The original M0 site and credential files were preserved by using an independent M1 runtime.

### Verification and recovery

|Check|Observed result|
|---|---|
|Versions and installation|Python 3.14.11, Django 5.2.20, DRF 3.18.3, mysqlclient 2.2.7, Node 22.23.4, npm 10.9.9, React 19.3.1, React Router 7.18.8, Axios 1.23.0, Vite 8.4.6, Tailwind 4.3.5, Playwright Core 1.66.1 and Chrome 159.0.8154.112. Only the missing DRF and frontend packages were installed. The verified M0 binaries and app versions were reused.|
|Native setup|The disposable site created both restricted database identities and reported MariaDB 1044 in both isolation checks. Fresh migrations applied and the catalog and unique key fixtures passed. Repeated startup reused the site and the generated demo credentials. All five project listeners stopped after the final verification.|
|T01 and replay|Missing, invalid and impersonated fields returned 400 without adding a ticket. Missing CSRF or an untrusted Origin returned 403. A valid request returned 201 and the independent Frappe read matched Open, category, email and UUID. An identical retry returned 200 with the same result. A different payload using the same key returned 409. Two concurrent identical requests returned 201 and 200 for one ticket ID. A second requester could use the same UUID key for an independent ticket.|
|T02 and roles|Created 21 Campus Network tickets for one requester. Open and category filters paged newest first with no overlap or drift across repeated reads. Resolved filter and the second requester returned no matching rows. The owner, Support and Admin could open the ticket. Other requesters, including Campus Staff, got 404 by ID. Django Admin admitted the administrator and redirected Support to its admin login.|
|Chrome via Playwright Core|The browser signed in, submitted with a CSRF header through Django, opened detail, restored category and status filters, denied a second requester by ID, and signed out. Ticket requests used port 8080 throughout. At 390 px the ticket detail did not overflow horizontally.|
|Offline and static checks|`npm run build --prefix frontend`, `npm ci --dry-run --offline` with the local npm cache, `.venv/bin/python backend/manage.py check`, live `makemigrations --check --dry-run`, shell syntax and Python compile checks passed. Six M0 smoke unit tests passed. Pip and Compose configuration checks passed.|

The first launcher rehearsal passed migration and readiness, then treated the caller's `--` as a command. The launcher now consumes that delimiter. The first valid login POST returned 403 because Vite's shorthand proxy rewrote the host to port 8081. The explicit proxy configuration now preserves the original host, and Django continues to enforce CSRF. The Agent REST read did not establish the first Communication record. A read-only check inside Bench verified one timestamped incoming Communication without changing Agent permissions. Chrome also surfaced a temporarily blank category when returning to the list before the catalog reloaded. The list now renders the active URL value while the catalog loads, and the full test passed on rerun.

The closing `git status --short --branch` recognized the repository. It showed an uncommitted main branch on a read-only .git mount, with project files present in the working tree. `git check-ignore` confirmed the private environment, generated demo credentials, frontend dependencies and build output are ignored.

**Next action** — Run `bash scripts/m1/run.sh` to walk through M1 on the regular local runtime. The next implementation step is M2. Add the Frappe transactional creation and transition methods, history UI, revisions and forced-rollback tests for T03–T05. Docker daemon access remains blocked. A clean-clone check requires a committed project snapshot.

## 28 December 2026 · Local demo passwords

Ayush requested simpler demo passwords. The native launcher now opts into one shared password for the five fictional accounts. The seed command updates an existing account only after checking its role and verifying its previous saved password. The regular seed command still generates random passwords for new accounts. Updated the launcher, seed command and README.

Updated the running local stack using `seed_demo_accounts --simple-passwords`. Django checks, shell syntax and Python compilation passed. The Chrome test passed with the updated passwords for both fictional student accounts. The next milestone remains M2.

## 28 December 2026 · Report form and private images · R01, R05, E02

Ayush requested a richer reporting form, at least nine categories, at least six subtype choices, a custom category name when choosing Other, and image attachments. The form now offers 11 categories with at least six subtype options each and gives guidance for describing symptoms, timing, and reproduction. The custom name is stored on the ticket while the native Helpdesk type remains Other. Earlier ticket digests remain valid for replays that omit the custom name.

Updated the React form, detail and Chrome check, Django catalog, serializers, scoped ticket/file endpoints, Frappe HTTP client and startup fixtures, the Django dependency list, and README. The upload path accepts single-frame JPEG, PNG and WebP up to 5 MiB and 20 megapixels. Django re-encodes the content, checks ticket ownership and uses its own MariaDB connection to serialize uploads per ticket before calling Frappe's private File API. The ticket is saved before attachments are uploaded. A failed attachment can be retried using the same upload ID without creating another ticket. Frappe remains the store for the ticket and files.

Restarted the project-local stack with the additive Frappe fields on the existing site. The first Chrome run uploaded and displayed a private image, then stopped on an overly strict test locator for the Other category step. Corrected the locator. The full `npm run test:browser --prefix frontend` passed at mobile width, including file display, custom category and subtype, filters and a second user's 404. `.venv/bin/python scripts/m1/check_live.py` passed T01–T02 and the image checks for replay, malformed content, the sixth-file rejection, owner/support reads and cross-ticket denial. The updated app is available on loopback. This brings forward the report-side image flow from M4 at Ayush's request. Next implementation milestone remains M2.

## 28 December 2026 · M2 · R03–R05 · T03–T05

Implemented the standalone Open → In Progress → Resolved workflow. The regular demo is running. M1 ticket 0004 opened with its original timestamp, its backfilled Open event at revision 1, and its existing private image.

- `frappe_extension/campus_ops/` adds the Campus Ticket Event DocType, the revision field, two unique event indexes, and the transactional creation and transition methods. Frappe locks the ticket row, checks for an identical replay before comparing revisions, and saves the status, revision and event inside one request transaction. A history mismatch blocks further application changes. Resolution notes are stored safely and read back as plain text.
- `backend/tickets/workflow.py`, serializers, URLs, and the Frappe client enforce support access, requester history ownership, expected revision and note validation. Django translates conflicts to 409 and attempts a read by operation ID after an uncertain write. Event responses exclude internal actor and operation IDs.
- `frontend/src/TicketWorkflow.jsx`, `Tickets.jsx`, and `App.jsx` add Support's Start work and Resolve ticket controls and the requester-visible timeline. The UI keeps the same operation key when retrying the same update.
- `scripts/m2/` and the native launcher install the extension before the web and worker processes start. The upgrade restores creation events only for verifiable Open M1 tickets. Existing data with a mismatched status stays flagged for review. Updated README.md, the API description in the synopsis, AI_USAGE.md, and the browser tests.

|Check|Observed result|
|---|---|
|T01–T02 and image regression|The real Django and Frappe flow passed validation, ownership, paging, creation replay, attachment access, malformed-file rejection and the five-file limit.|
|T03 status rules|The API rejected skipped, reversed and repeated transitions, a blank note, unauthorized writes and writes without CSRF. The owner saw three ordered events and the trimmed resolution note.|
|T04 forced rollback|The Frappe WSGI test ran the real handler against MariaDB. An intentionally invalid event insert raised MandatoryError after the handler had saved Resolved at revision 3. A separate HTTP read still found In Progress at revision 2 with no new event. Retrying succeeded.|
|T04 concurrency and mismatch|With two Gunicorn workers, two requests at revision 1 produced one 200 and one stale 409, with one new event. A native status edit on a disposable ticket produced a history mismatch and a blocked update.|
|T05 retry and outage|Discarded a live browser-facing response. Retrying with the same key recovered the original result with no duplicate event. An independent Frappe read by operation ID matched the saved note. Stopping Frappe on the disposable site produced a bounded Django 503 with no ticket data.|
|Chrome and static checks|Chrome passed the two support actions, blank-note feedback, requester history after reload, ownership, private images and one-origin requests. Django checks, migration drift, Vite build, Python compile, shell syntax and six M0 smoke tests passed.|

Repeat the full check with the `runtime-m2-verify` command in README.md. The suite stops only the disposable Frappe instance during its outage check. To start the regular demo, run `bash scripts/m1/run.sh`. Docker execution and Git clean-clone verification remain pending. Next milestone M3 adds duplicate ranking, review and explainable priority scoring with T07 fixtures.

## M2 review gate · R01–R05 and attachment regression

Reviewed the Django permission and CSRF boundary, the React status controls, the Frappe transaction, the event schema, and the native setup. M3 is on hold for Ayush's review.

- Frappe now verifies the full sequence, including the creation event, status order and resolution note, under the ticket lock before a new update. Previously a matching final event could hide an altered earlier event. The history endpoint uses the same check, and the React detail screen asks for a refresh if its separately loaded ticket and history came from different revisions. Updated `frappe_extension/campus_ops/tickets.py` and `frontend/src/Tickets.jsx`.
- The private lookup after an uncertain update uses a JSON POST body and performs only a read. Previously the resolution note was sent in a query string. Updated `backend/core/frappe_client.py`, the Frappe method and README.md.
- Extended `scripts/m2/check_live.py` to verify real Django recovery when the adapter discards a committed Frappe response, and to reject a status change after an older event was deliberately altered on a synthetic ticket. The first expanded run stopped because Django's test client requires cookies to be assigned individually. Corrected the harness and reran the full suite.

The README's disposable two-worker command passed T01–T05 and the private-image regression. Chrome verified role-bound status actions, history after reload, and requester isolation. The API checks reverified real rollback after a failed event insert, one winner under concurrency, replay after a lost response, automatic recovery after a lost upstream result, and a bounded Django 503 when disposable Frappe stopped. Django and migration checks, Python compilation, shell syntax, six M0 unit tests, `pip check`, the Vite build and static Compose validation passed. A locally built Campus Ops wheel includes its event schema, hooks, and module registration. Git ignore rules cover the private runtime and credentials.

Docker daemon access is still denied, and the Git branch has no commits for a clean-clone check. The next milestone is M3 after Ayush reviews this record.

## 28 December 2026 · M3 · E03–E05 and T07

Ayush approved moving past the M2 review. Implemented Support-only duplicate ranking and review, manual classification, incident membership and assignment, and explainable priority. Linked tickets keep their existing owners, attachments, status and history. Starting or resolving an entire incident remains M4 work.

### Implementation

- `backend/incidents/` contains the pure TF-IDF and cosine scorer, versioned policy, priority formula, input validation and Support API. Candidate scans cover active incidents and standalone reports in pages, capped independently at 525 for each source. The response flags an incomplete snapshot. Review scores show the five components, flag closely ranked and conflicting-service candidates for individual review, and support manual search. Rejected pairs are suppressed while the relevant evidence fingerprints match. Classification checks the ticket revision and the last displayed edit time.
- `frappe_extension/campus_ops/` adds Campus Incident, Campus Review Decision, and Campus Incident Audit records and the incident link on HD Ticket. Django derives the actor from the session and computes scores. Frappe locks the incident and selected tickets, checks the revision and membership, and writes the decisions, score snapshots, and audit record in one request. Operation IDs prevent duplicate confirmations. Requester endpoints omit incident membership and reviewer data.
- `frontend/src/TicketReview.jsx` and `Incidents.jsx` add the review queue, private candidate previews, explicit linking and unlinking, classification, assignments, and a priority board. Queue reads compute current scores with one UTC timestamp and order by effective band then score. Mutations and explicit saved-priority refreshes persist scores using the expected revision. Overrides have a reason, actor, and expiry. The blocked live exam floor is applied last.
- Added pinned scikit-learn 1.10.0 and companion packages to `backend/requirements.txt`. Updated native setup to synchronize versioned DocTypes on existing sites. Added fictional development and held-out labels and the test scripts under `scripts/m3/`.

### Evidence

- `scripts/m3/check_scoring.py` passed five formula and edge-case tests. The design example remains 87 for matching and about 70.24 for priority before the live-exam Urgent floor with 12 distinct reporters. Verified the 65/85 match boundaries, 35/60/80 priority boundaries, 48/96-hour floors, saturation, duplicate reporter removal, override expiry and unavailable scoring behavior.
- Development fixtures covered two incident families with 2 true suggestions out of 2 labeled related pairs. Held-out fixtures covered three other families, 12 candidate pairs, and 4 labeled related pairs. Three suggested pairs were related, yielding precision 1.00, recall 0.75 and family top-five hit rate 1.00. The cross-category exam report scored 56.20 and stayed in the top five below the 65 suggestion threshold. No threshold tuning followed the held-out result. These small fictional samples do not establish real-world accuracy.
- `scripts/m3/check_live.py` exercised role gating, rejection and reverse-pair suppression, reclassification, human confirmation, replay and conflict, one candidate per incident, unlinking, distinct reporter counts, preserved private history, assignment audit and manual override. Verified saved score breakdowns and reviewer UUIDs inside the disposable Frappe site.
- The combined disposable run passed the M1 ticket and image checks, M2 rollback, concurrency and recovery checks, M3 live scenarios, and Chrome. Chrome verified incident confirmation and the live-exam floor on the same browser origin as the existing requester workflow. Django and migration checks, build, compilation, pip compatibility, offline smoke tests and static Compose validation passed. The M2 outage check has its own previously passing isolated run.

Review M3 through Support's **Review queue** and **Incidents**. Repeat T07 and the live checks using the M3 commands in README.md. Docker and clean-clone checks remain outstanding. Next milestone M4 adds recoverable collective incident transitions and publication rules.

The final T07 live and Chrome rerun passed after adding priority ordering and checking stale classification submissions. The regular runtime synchronized the new DocTypes and returned to service on port 8080.

## Supplemental reconciliation • 28 December 2026, IST

The supplied root-level document was moved intact to its specified location, docs/CODEX_PROJECT_UPDATE.md. Initial review found M3 was the last demonstrated baseline. Earlier exits remain evidence for their original scope. The new acceptance groups extend those exits. Before editing application source, the running login returned 200 on 8080, ports 8080–8082, 13306 and 16379 were listening on loopback. Native metadata showed frappe, telephony, helpdesk and campus_ops, 15 ticket types, 56 tickets, 55 campus events, 5 Django users and 20 applied migrations. Six smoke and five scoring tests passed, held-out recall 0.75, frontend build and pip check passed. Docker CLI lacked the Compose subcommand on this host. Main has no commit. No additional editor activity was evident in the available sandbox process view.

Before schema changes, Bench backup --with-files succeeded against runtime-m1. The standalone mariadb-dump executable was absent. Host mysqldump --column-statistics=0 --no-tablespaces --single-transaction produced a private 20,373-byte campus_auth dump. The compressed Frappe dump and private tar passed archive checks. Backups and site configuration are under ignored .venv/m0/before-supplement-Ivw65o5c, outside the live site. Isolated restore is a separate U12 check.

Dependency order: accounts/admin + filtered browse and catalogue, resolved-parent follow-ups, standalone priority and linked presentation, durable incident start/resolve and recovery, publications, mixed dashboard/browser and finally restore/clean clone. Extend existing serializers, campus_ops transactions, the shared scorer and existing React screens. Add fields without changing original event keys, ticket IDs or credentials. Main risks are stale member previews, locally persistent private files, queue loss and override-vs-age precedence. Historical checks below refer to the named scripts and recorded milestone runs above. A partial row needs the stated next check.

|ID|State at audit|Existing implementation and evidence|Open acceptance work at audit|
|---|---|---|---|
|ENV-01|PARTIAL | compose.yaml, scripts/m0/run.sh, M0 and live port probe | Compose runtime and resource measurements|
|ENV-02|VERIFIED | scripts/m0/prepare.sh, README.md, M0 native app revisions and bootstrap | Retain pins|
|ENV-03|PARTIAL | scripts/m0/site_setup.py, M0 database isolation and native restart | Private file restore and container persistence|
|ENV-04|VERIFIED | scripts/smoke.py, scripts/m2/check_live.py, M0 read/write and M2 outage recovery | Repeat release regression|
|AUTH-01|PARTIAL | backend/accounts/views.py, frontend/src/App.jsx, M1 login/CSRF | Support redirect and expired-session navigation|
|AUTH-02|PARTIAL | backend/accounts/permissions.py, scripts/m1/check_live.py | Multiple groups and inactive-account tests|
|AUTH-03|PARTIAL | backend/tickets/views.py and evidence.py, M1–M2 ownership tests | Follow-up and publication probes|
|ADM-01|PARTIAL | backend/accounts/admin.py, Django UserAdmin | Department, group list and native Admin browser tests|
|ADM-02|PARTIAL | backend/accounts/models.py, migrations, seed_demo_accounts | Deactivation preservation and identity administration boundary|
|CAT-01|PARTIAL | backend/tickets/catalog.py, scripts/m1/configure_ticket_fields.py | Reconcile proposed catalogue aliases and live type IDs|
|CAT-02|PARTIAL | frontend/src/NewTicket.jsx, backend/tickets/serializers.py, M1 report checks | Default omitted subtype to Other compatibly|
|CAT-03|PARTIAL | backend/incidents/views.py, campus_ops/incidents.py, M3 classification tests | Linked conflict and ticket priority refresh|
|TKT-01|VERIFIED | backend/tickets/views.py, campus_ops/tickets.py, scripts/m1/check_live.py and M2 | Repeat regression|
|TKT-02|VERIFIED | backend/tickets/views.py, scripts/m1/check_live.py and M2 concurrency evidence | Keep old digests replayable|
|TKT-03|PARTIAL | backend/tickets/views.py, M1 paging and filter tests | Title search and support own view|
|TKT-04|VERIFIED | backend/tickets/workflow.py, campus_ops/tickets.py, scripts/m2/check_live.py | Repeat illegal-transition regression|
|TKT-05|VERIFIED | campus_ops/tickets.py, scripts/m2/prove_rollback.py and M2 race | Repeat after batch integration|
|TKT-06|MISSING | backend/tickets/serializers.py and campus_ops/tickets.py have no parent | Scoped atomic parent validation and UI|
|IMG-01|PARTIAL | backend/tickets/evidence.py and frontend/src/NewTicket.jsx, M1 uploads | Drop input, dimension/animation and metadata checks|
|IMG-02|PARTIAL | backend/tickets/evidence.py, scripts/m1/check_live.py | Restart persistence and interrupted storage checks|
|DUP-01|VERIFIED | backend/incidents/views.py and matching.py, M3 candidate/filter evidence | Keep bounded snapshot visible|
|DUP-02|VERIFIED | backend/incidents/matching.py, scripts/m3/check_scoring.py passed at baseline | Retain measured limitations|
|DUP-03|PARTIAL | frontend/src/TicketReview.jsx, campus_ops/incidents.py, scripts/m3/check_live.py | Compare against displayed preview revision on confirmation|
|DUP-04|PARTIAL | campus_ops/incidents.py and backend/incidents/matching.py, M3 fixtures | Verify changed classification and evaluator failure end to end|
|PRI-01|VERIFIED | backend/incidents/priority.py and policy.py, five scoring checks passed | Reuse this scorer|
|PRI-02|MISSING | backend/incidents/views.py scores incidents | Standalone triage, persistence and urgent exam|
|PRI-03|PARTIAL | backend/incidents/views.py, scripts/m3/check_live.py | Show inherited and local priority on linked detail|
|PRI-04|PARTIAL | backend/incidents/priority.py, scripts/m3/check_scoring.py | Confirm precedence of age floors and overrides, expiry audit|
|PRI-05|PARTIAL | campus_ops/incidents.py persists incident snapshot | Global mixed queue, stale/refresh state|
|INC-01|VERIFIED | campus_ops/incidents.py, scripts/m3/check_live.py assignment and revision | Retain private membership|
|INC-02|MISSING | campus_ops/incidents.py has membership only | Durable start and late-join transition|
|INC-03|MISSING | campus_ops/doctype has no batch model | Snapshot, freeze, commit then enqueue|
|INC-04|MISSING | campus_ops/tickets.py has per-ticket helper only | Durable item outcome/retry/finalizer and interruption|
|INC-05|MISSING | scripts/m3/match_fixtures.json is small | Optional 300-user fixture and measured run|
|PUB-01|MISSING | backend/config/urls.py has no publication API | Scoped publication schema/commands|
|PUB-02|MISSING | campus_ops has no report schema | Resolved-only reviewed report|
|PUB-03|MISSING | frontend/src/App.jsx has no reader routes | Reader scope and safe fields|
|API-01|PARTIAL | backend/core/frappe_client.py, frontend/src/api.js, M2 outage | Readiness and expanded contracts|
|API-02|MISSING | backend/config/urls.py | Global work queue/counts/filtering|
|AUD-01|PARTIAL | campus_ops/tickets.py and incidents.py, M2/M3 audit tests | Remaining triage, batch and publication events|
|UI-01|PARTIAL | frontend/src/App.jsx, styles.css and tests/live.mjs | Complete route/accessibility tests|
|UI-02|PARTIAL | frontend/src/NewTicket.jsx and Tickets.jsx, browser M1–M3 | Follow-up and publications|
|UI-03|PARTIAL | frontend/src/TicketReview.jsx and Incidents.jsx, browser M3 | Dashboard, standalone triage, batch and publication UI|
|OPS-01|PARTIAL | scripts/m0/run.sh, recorded outage and protected dumps | Restore drill, interrupted queue and resource checks|
|DOC-01|PARTIAL | README.md, .env.example, docs/PROGRESS.md | Extend actual setup and fixture evidence|
|DOC-02|PARTIAL | AI_USAGE.md and docs/RESEARCH_LOG.md | Final two concise examples and candidate review|
|DOC-03|BLOCKED | README.md, docs/Campus_Helpdesk.md §26, git log reports no commits | Clean clone needs source commit, reviewer access/recording under candidate control|

Supplemental checkpoint, 28 December, 18:55 IST. Applied additive account department, HD Ticket parent/triage/snapshot fields and Campus Batch, Batch Item and Publication on the disposable site. Original M1/M2/M3 live scripts passed, including forced rollback and two-client race. Ayush confirmed that neither the 48/96-hour age floors nor a blocked live exam may be lowered by an override. The shared scorer now emits priority-v2. Six pure checks passed, including an independent urgent exam and protected age thresholds. The first supplemental live run returned 503 on the batch progress query. Replaced its aggregate expression with bounded counts over the durable outcomes. The repeat of `CAMPUS_RUNTIME=runtime-m3-verify CAMPUS_WEB_WORKERS=2 bash scripts/m1/run.sh -- .venv/bin/python scripts/supplement/check_workflow.py` passed with a real worker, one late join, two resolved tickets, three ordered events, a private follow-up and identical replay. Historical records and credentials were preserved.

29 December 2026 IST, M4–M6 supplemental review. Live integration on the disposable native runtime passed T01–T09 core checks, including source-backed publication, dashboard and Admin. The worker recovery test verified 1 committed and 2 pending after a worker-process exit and exactly three ordered ticket events after recovery. The optional 300-reporter drill with interruption verified 185 committed, 115 pending, then 300/300 resolved with three native events per ticket. Fixture setup, starting and resolving took 51.8 seconds in that run. The uninterrupted run completed in 60.4 seconds. The isolated restore verified 5 identities, 54 owned histories and 13 private file links. The reviewer fixture ran twice using stable operation IDs. Docker daemon access returned permission denied. Ayush authorized the first local source-only commit and clean-clone check. The previous escalation was auto-rejected because the usage limit prevented review. Verification resumed after the reset.

### Current supplemental traceability

All rows use the native disposable Frappe site unless otherwise stated. Commands in the table are relative to the repository and use the launcher and exact suite in README. The prior table preserves the initial audit. The newest integrated run exited 0 on 29 December.

|ID|Current state|Source and observed evidence|Remaining acceptance|
|---|---|---|---|
|ENV-01|PARTIAL|compose.yaml, scripts/m0/run.sh. Local ports, Fedora host and both Compose profiles checked with docker-compose config -q.|Docker socket denied runtime verification.|
|ENV-02|VERIFIED|scripts/m0/prepare.sh and README. Tested Frappe 16.68.0, Helpdesk 16.4.0, MariaDB 11.8.9 and Redis 7.4.2. Source pins checked by native setup.|Container image digests remain part of ENV-01.|
|ENV-03|VERIFIED|scripts/m0/site_setup.py, check_restore.sh. Both cross-DB attempts denied, worker processed a Redis job, persisted records survived restarts and private bytes restored.|Compose volume behavior covered by ENV-01.|
|ENV-04|VERIFIED|scripts/smoke.py, core/health.py, m2/check_live.py. Real write/read, guest denial, authenticated readiness and bounded outage on the native clean clone.|None.|
|AUTH-01|VERIFIED|accounts/views.py, App.jsx, api.js, m1/check_live.py and Chrome. CSRF, login, logout and /me.|Standalone browser session-expiry case remains UI-01.|
|AUTH-02|VERIFIED|accounts/permissions.py and check_access.py. Four real roles, immutable UUID, union and inactive session denial.|None.|
|AUTH-03|VERIFIED|tickets/views.py, evidence.py, check_workflow.py and check_publications.py. Foreign detail/history/files/follow-ups denied, owner scoped filtering, Support authorized.|None.|
|ADM-01|VERIFIED|accounts/admin.py and check_access.py. Native search, departments, branding and staff denial.|None.|
|ADM-02|VERIFIED|accounts/models.py, admin.py and check_access.py. Immutable UUID, deactivation and protected Admin.|None.|
|CAT-01|VERIFIED|tickets/catalog.py, campus_ops/tickets.py and native launcher. Stable labels/keys and native active type query. Repeated startup reused fixtures.|None.|
|CAT-02|VERIFIED|NewTicket.jsx and tickets/serializers.py. Chrome dependent subtype and Other, native creation, missing/invalid values from m1/check_live.py.|None.|
|CAT-03|VERIFIED|incidents/views.py and campus_ops/incidents.py. M3 live reclassification audit, stale rejection and restored match after classification change.|None.|
|TKT-01|VERIFIED|m1/check_live.py. Open HD Ticket, required fields, email validation and independent event read.|None.|
|TKT-02|VERIFIED|tickets/views.py and m1/check_live.py. Concurrent identical submissions and replay.|None.|
|TKT-03|VERIFIED|m1/check_live.py and check_workflow.py. 21 records, combined filters, paging and scoped title search.|None.|
|TKT-04|VERIFIED|tickets/workflow.py and m2/check_live.py. Skip, reverse, repeat, blank note and successful path.|None.|
|TKT-05|VERIFIED|campus_ops/tickets.py and m2/prove_rollback.py. Independent rollback read, one winning revision and replay/history consistency.|None.|
|TKT-06|VERIFIED|tickets/views.py and check_workflow.py. Private, replayable child of resolved parent with preserved history. Chrome follow-up link.|None.|
|IMG-01|VERIFIED|tickets/evidence.py and check_access.py. Decoded dimensions/pixels/animation/size and metadata stripping. Browser report/upload.|None.|
|IMG-02|VERIFIED|campus_ops/files.py, check_restore.sh, m1/check_live.py and Chrome. Native locked upload, lost/failed upload replay, cross-ticket denial, five-file limit and private persistence.|No simulated abrupt disk-write kill. Frappe native rollback callback handles ordinary failures.|
|DUP-01|VERIFIED|incidents/views.py and matching.py, m3/check_live.py. Deterministic active corpus, one incident row, cross-category text and manual search.|Documented corpus cap.|
|DUP-02|VERIFIED|m3/check_scoring.py. Six pure tests, exact 87 example, thresholds and ambiguity. Holdout precision 1.00, recall 0.75 across four related pairs.|Fictional calibration only.|
|DUP-03|VERIFIED|TicketReview.jsx, incidents/views.py, campus_ops/incidents.py and Chrome. Human confirmation, rejection and stale membership. API accepts explicit preview evidence tokens.|None.|
|DUP-04|VERIFIED|m3/check_live.py and check_scoring.py. Durable decision, unlink, meaningful change invalidates rejection, unavailable scorer test and measured holdout.|None.|
|PRI-01|VERIFIED|priority.py and check_scoring.py. Shared five weights, 62.04 and 70.24, thresholds and separate floors.|None.|
|PRI-02|VERIFIED|ticket_priority.py, check_workflow.py. Single blocked exam Urgent, stale/replay handling, persists after reload.|None.|
|PRI-03|VERIFIED|incident views, check_workflow.py, m3/check_live.py and check_scale.py. Unique membership impact and linked inheritance with own priority.|None.|
|PRI-04|VERIFIED|priority.py, check_scoring.py and check_workflow.py. Approved age and critical floors, exact expiry, refresh and independent read of the standalone expiry audit.|None.|
|PRI-05|VERIFIED|dashboard.py and check_dashboard.py. Saved explanation, stale flag and total order across two pages.|Foreground refresh is bounded.|
|INC-01|VERIFIED|m3/check_live.py. Active agent, reassignment with reason, durable audit and private membership.|None.|
|INC-02|VERIFIED|check_workflow.py. Start and synchronous late join through the same Frappe transition path.|None.|
|INC-03|VERIFIED|campus_ops/batches.py and check_recovery.py. Preview/revision, durable item snapshot, 202, freeze and after-commit queue.|None.|
|INC-04|VERIFIED|check_recovery.py. Independent 1/2 partial record and replay to 3/3, no duplicate events.|An exhausted/invalid item requires support investigation.|
|INC-05|VERIFIED|check_scale.py --interrupt. 185 completed/115 pending, then 300/300 and 900 native events.|Timing is host-specific.|
|PUB-01|VERIFIED|campus_ops/publications.py, check_publications.py and Chrome. Draft/preview/publish, correction, expiry, archive, group and department visibility.|None.|
|PUB-02|VERIFIED|check_publications.py. Active incident rejected, resolved facts and allowlist checked.|Verified service restoration date may be unknown.|
|PUB-03|VERIFIED|publication views and check_publications.py. Scoped details, no actor, incident ID, attachments or raw resolution note.|None.|
|API-01|VERIFIED|core/frappe_client.py, core/health.py, api.js and m2/check_live.py. One origin, bounded reads, sanitized request ID/error, stable replay.|None.|
|API-02|VERIFIED|dashboard views and check_dashboard.py. Operational SQL within Frappe, IST counts, global priority order and filters before page.|None.|
|AUD-01|VERIFIED|Campus Ticket Event and Campus Incident Audit. M2/M3 live audit, checked operations in workflow and publications suites.|Standalone expiry independently read in check_workflow.py.|
|UI-01|VERIFIED|App.jsx, auth.js, styles.css and Chrome. Shared account context, reduced motion, narrow viewport, keyboard skip link and redirect after session expiry.|None.|
|UI-02|VERIFIED|NewTicket.jsx, Tickets.jsx, Publications.jsx and Chrome. Reporting, partial image retry, history, follow-up and reader routes.|Report edit/publish verified at API.|
|UI-03|VERIFIED|Dashboard, Triage, Incidents, BatchWork, Publications and suite above. Chrome navigated queue and created/published a notice, backend checked batch/retry and score controls.|No separate browser interruption proof.|
|OPS-01|PARTIAL|backup.sh, check_restore.sh and check_scale.py. Safe offline restore, Django readiness, worker recovery and measured scale runtime.|Docker resource measurements unavailable.|
|DOC-01|VERIFIED|README, .env.example, AGENTS and PROGRESS. Native versions, command logs and repeatable seed documented.|Compose runtime provisional.|
|DOC-02|VERIFIED|AI_USAGE and RESEARCH_LOG. Preserved research and actual coding evidence, including approved priority floor decision.|Candidate to present in review.|
|DOC-03|PARTIAL|README and synopsis §26. Native T10 and Chrome rehearsal passed. The authorized private `main` push and authenticated GitHub clone succeeded.|Reviewer-account access, recording and submission remain under Ayush's control.|

### M6 native clean-clone rehearsal

29 December 2026 IST. Source-only local commit 6cbcdcf was verified in a separate directory with `git clone --no-local`. Checked that .env, .venv and node_modules were absent at checkout. Cancelled the first archive download because it was slow and reused only existing dependency archives and the package download cache. `bash scripts/m0/prepare.sh` verified all hashes and rebuilt Redis and both isolated Python environments. `.venv/bin/python -m pip install -r backend/requirements.txt`, `npm ci --prefix frontend` and `npm run build --prefix frontend` succeeded. The isolated runtime installed all four apps, initialized separate databases and credentials, started its Redis worker, applied all Django migrations, and produced a new native Open ticket followed by a replay. Ran seed_demo.py twice, then m1/check_live.py, Chrome and `CAMPUS_VERIFY_OUTAGE=1 .venv/bin/python scripts/m2/check_live.py`. All exited 0. Verified the forced rollback through an independent read and the bounded 503 after the disposable Frappe web service stopped. The native T10 rehearsal passed with the verified archive cache. Docker runtime, reviewer access and recording remain distinct checks.

The source snapshot uses Frappe file persistence and checks duplicate upload IDs and the count limit under the ticket row lock. Post-clone tests verified concurrent Support and requester uploads. One returned 201 and the other 200 with the same File ID. Changed bytes with the same upload ID returned 409. The final workflow check observed an expired standalone override taking no effect, then refreshed it and read its durable audit from Frappe. Cloudpickle 3.1.3 was pinned to the version observed in the clean and working environments. Chrome passed the final shared account context, narrow viewport, reduced-motion, keyboard skip link and browser session expiration checks.

Regular demo restarted on 8080, Django 8081 and Frappe 8082. The fictional reviewer seeder succeeded on its existing runtime. Login returned HTTP 200 on the second startup. `bash scripts/supplement/backup.sh` passed for the current runtime, and an idle native process sample showed 732.4 MiB summed RSS, including shared pages. This sample is neither Docker RSS nor a minimum memory requirement. The §10 matrices account for 47 IDs. The remaining partial rows are ENV-01, OPS-01 and DOC-03. Docker runtime and Docker resource measurements require access to the local daemon. Reviewer sharing, recording and submission remain candidate-controlled. No publication or push occurred.

The current demo backup also passed the isolated restore drill, with 5 identities, 58 owned histories and 13 private file links. The Demo fixture accounts retained their original identities and passwords.

### M6 reviewer rehearsal and GitHub delivery preparation

29 December 2026 IST. The runtime and browser were checked on the existing native demo data. `curl` returned React HTTP 200 and native Frappe ping `pong`. The first readiness probe used `/api/health/ready/` and returned 404. Using the implemented `/api/health/` returned 403 as a guest and `{"state":"ready"}` with a fictional requester session. `node /tmp/campus-reviewer-rehearsal-efd0b72.mjs` passed in Chrome after correcting the temporary Category selector. The rehearsal opened the resolved seed and counted three persisted events, opened its follow-up form, checked the Other subtype choices and read the published notice. A second student received history 404. Campus Staff saw their ticket list and were redirected to Admin login on `/admin/`. Support opened the live queue, exam review and draft notice. Admin opened the native user list. The rehearsal used existing tickets and publications.

`.venv/bin/python -m unittest discover -s scripts -v` and `.venv/bin/python scripts/m3/check_scoring.py` passed six tests each. `npm run build --prefix frontend` built 94 transformed modules. `docker-compose --profile bootstrap --profile application config -q` passed. `docker version` again reached only the client and reported daemon socket permission denied. No Docker runtime or resource evidence was added.

GitHub metadata confirmed the configured repository was private and empty. Ayush explicitly authorized the push to `Ayush-0117/Campus-HelpDesk`. Both source commits were checked for tracked private paths, key signatures and current private environment and Agent values. The push to `main` succeeded. `git clone --single-branch --branch main` over authenticated HTTPS produced a clean checkout of `efd0b72` without `.env`, `.venv` or `frontend/node_modules`. GitHub confirmed the repository stayed private with `main` as its default branch. That clone verified source access with the repository administrator's identity. The earlier native T10 run is the isolated setup and workflow evidence.

README.md now puts repeatable seeding in the startup path and points reviewers to the exact negative-transition and rollback test. AI_USAGE.md presents Ayush's protected-floor decision with test references. The remaining delivery gate is reviewer-account access before Ayush records and submits. After granting the intended reviewers access, verify a clone from an authorized reviewer account with `git clone --single-branch --branch main https://github.com/Ayush-0117/Campus-HelpDesk.git`.
