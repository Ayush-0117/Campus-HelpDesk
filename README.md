# Campus Helpdesk | Software Developer Internship Assignment

**Campus Helpdesk on Fedora 45.** Requesters can report issues, attach private images and track ticket history. Support can resolve individual reports, review possible duplicates, and assign and prioritize incidents. See [progress](docs/PROGRESS.md), [assignment](docs/ASSIGNMENT.md), [design](docs/Campus_Helpdesk.md) and [build order](docs/BUILD.md).

## Run Campus Helpdesk locally

Use the native prerequisites below and Node 22.23.4 with npm 10.9.9. Prepare the native dependencies once per checkout. If the M0 installation already works, start with the Python and frontend install commands. The Python requirements pin scikit-learn 1.10.0 and the dependencies used for matching.

```sh
bash scripts/m0/prepare.sh
.venv/bin/python -m pip install -r backend/requirements.txt
npm ci --prefix frontend
bash scripts/m1/run.sh
```

Open **http://127.0.0.1:8080**. The startup command prints the path to a mode-0600 demo credential file. Open it locally and sign in as `student01@example.com` with the `student01` password. Use `student02@example.com` for the requester isolation check, `staff01@example.com` to see the shared requester interface, `support01@example.com` to see all Campus tickets, and `admin01@example.com` for Django Admin at `/admin/`. All five fictional accounts use `CampusDemo2026!` in the loopback-only native demo. New demo accounts receive this password. Later starts preserve existing credentials and administrator changes. Repeat startup preserves the site and accounts. Press Ctrl+C in the terminal to stop the local processes.

The native launcher uses an independent `.venv/m0/runtime-m1` volume. MariaDB stores Django accounts in `campus_auth` and Helpdesk records in the separate Frappe site database. The launcher applies the versioned Frappe custom fields, installs Campus Ops before starting Frappe, runs the Django migrations and provisions fictional accounts. Django uses the Agent token from the local site's private file. Vite forwards `/api/`, `/accounts/`, `/admin/` and `/static/` to Django at 8081 and preserves the browser host for CSRF verification. It exposes the app on 8080. Frappe serves Django on 8082. [Vite proxy options](https://vite.dev/config/server-options#server-proxy) · [Django REST Framework CSRF guide](https://www.django-rest-framework.org/topics/ajax-csrf-cors/)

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

The browser check uses Google Chrome at `/usr/bin/google-chrome` by default. Set `CAMPUS_CHROME` to the path of a compatible installed Chrome or Chromium binary if needed. The HTTP checks cover ticket and upload replay, malformed files, attachment limits, two-user isolation, CSRF, filters and paging, transition validation, rollback and concurrent updates. Chrome checks the requester and support workflows on the same origin. The last check stops Frappe on the disposable site and verifies Django's error response.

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
docker-compose --profile bootstrap config -q
bash -n scripts/bootstrap.sh
.venv/bin/python -m compileall -q scripts
.venv/bin/python -m unittest discover -s scripts -v
```

Keep .env private. The generator creates independent random values with mode 0600 and refuses replacement. Never share expanded Compose config, process listings during setup, site configs or tokens. Keep the same credentials when reusing volumes. Database setup runs on first initialization only.

## Alternative Docker procedure · unverified

Use a disposable local Docker project. Check that Docker reports a **server**, that the host ports are available and that DNS works before trying setup. Use a unique Compose project name for independent volumes on another checkout. The host port must be free before starting a second web instance.

```sh
docker version
docker-compose version
ss -ltn
git ls-remote https://github.com/frappe/helpdesk.git refs/heads/version-16
.venv/bin/python -m pip install 'Django>=5.2.8,<5.3'
.venv/bin/python -m django --version
docker-compose run --rm -T setup < scripts/bootstrap.sh
docker-compose up -d web worker scheduler
docker-compose ps
docker-compose exec web bash -c 'cd frappe-bench && bench version && bench --site campus.localhost list-apps'
docker-compose exec web bash -c 'cd frappe-bench && for app in frappe helpdesk telephony; do git -C apps/$app rev-parse HEAD; done'
docker-compose exec db mariadb --version
docker-compose exec redis redis-server --version
docker image inspect --format '{{json .RepoDigests}}' frappe/bench:latest mariadb:11.8 redis:7-alpine
curl -fsS -H 'Host: campus.localhost' http://127.0.0.1:8082/api/method/ping
```

Stop on any failure. Expect pong and all three apps. Record the actual image digests and commits here and pin them after successful verification. The [Helpdesk compatibility table](https://github.com/frappe/helpdesk#readme) and [Framework installation matrix](https://docs.frappe.io/framework/user/en/installation) guide the provisional targets. The moving Bench image must pass the Python 3.14 and Node 24 checks. Telephony currently follows its upstream default. Check compatibility before accepting it. No Django migrations until M1 defines the user model.

MariaDB 11.8 initializes campus_auth for the matching Django user. Bench provisions separate credentials for its own site. Verify each user's grants privately before accepting M0. DB and Redis stay inside Compose. Web, worker and scheduler share the Bench home volume including code, environment, site files and private storage. Only web publishes a loopback port. The site uses campus.localhost for local routing. The bootstrap sets mail mute and leaves other built-in statuses intact.

### Inspect before applying fixtures

```sh
docker-compose exec -T web bash -ec 'cd frappe-bench/sites && ../env/bin/python -' < scripts/configure_site.py
```

Check subject, description, raised_by, contact requirements, type naming and status fields against installed metadata. Stop if the installed version requires extra contact mapping. Then run the following twice, checking the same records remain after the second run.

```sh
docker-compose exec -T web bash -ec 'cd frappe-bench/sites && ../env/bin/python - --apply' < scripts/configure_site.py
```

The patch checks Open and Resolved, adds or enables In Progress in the Open category, selects Open as the creation default and creates Academic Systems and Campus Network. Check [status settings](https://docs.frappe.io/helpdesk/ticket-status) for any SLA overrides. Review unexpected schema or category differences before changing existing configuration.

### Private smoke test

In local Desk at http://campus.localhost:8082 sign in as Administrator using the generated admin password. Create campus-api@example.com without a welcome email. Assign only the built-in Agent role and verify there is no manager or ticket delete access. Generate API keys on that user's record. Enter the key and secret privately in .env as unquoted FRAPPE_API_KEY and FRAPPE_API_SECRET. Never use Administrator keys or a Vite variable.

```sh
.venv/bin/python scripts/smoke.py
.venv/bin/python scripts/smoke.py
docker-compose stop
```

Require a **created** result then **reused** with the same ID. Check the ticket in Desk before stopping services. Verify Open, Academic Systems, student01@example.com, description and contact. The script checks identity, looks up one fixed fictional subject, omits status to exercise the default, reads by ID and repeats the GET without a token or cookies. Only guest 401, 403 or 404 passes. Run serially. Subject lookup is only a disposable seed convenience. Concurrent submission protection belongs to the application. After an uncertain write inspect the site before retrying. Stop preserves volumes. Use `docker-compose up -d web worker scheduler` to resume.

## Reviewer setup — complete as commands are verified

- [ ] Record OS, resource observations, Docker/Compose versions, image digests, Framework and Helpdesk commit IDs, Django, Python, Node, Redis and MariaDB versions.
- [ ] Document clone, environment placeholders, private API credential creation, database separation, service startup, health checks, migrations, In Progress configuration and category fixtures. Never commit real credentials.
- [ ] Add exact repeatable seed, demo account access, UI URL, run, test, backup, restore and safe shutdown commands. Identify which commands run inside containers.
- [ ] Explain where validation and the atomic status/history write live. Link the implemented method and rollback test. Record known limitations and the clean-clone result.

## Manual reviewer checklist

1. Start the services, verify installed Helpdesk and sign in using the documented fictional account.
2. Create a ticket with title, description, category and valid email. Confirm Open, mapped type and ID in Frappe.
3. Find it using both category and status. Check newest-first order and details.
4. As support, attempt Open to Resolved and verify rejection. If the UI hides the action, use the documented authenticated API test. Show no extra history.
5. Move to In Progress. Try a whitespace-only resolution note and verify rejection. Resolve with a real note.
6. Refresh or sign in again. Verify timestamps, history, final note and agreement with Frappe. Inspect Network to confirm Django handled every browser ticket request.
7. Verify the same process from a fresh clone. Record revision, date, results and remaining issues.

Before submission remove all planning placeholders and include the exact negative-test commands or reproducible test steps.

## Supplemental reviewer walkthrough

1. Sign in as Student One. Report a fictional issue, choose a subtype and attach a private image. Filter **My tickets** by title, category and status. Student Two should receive 404 for the ticket and image.
2. As Support, use **Dashboard** to see live counts and one ranked row per active incident or standalone report. In **Support tickets**, verify priority contributions, start a ticket, reject a blank resolution note, then resolve. Back as Student One, create a follow-up and check that the original history is intact.
3. Confirm related reports in **Review queue**, assign an active agent, and preview the exact member set in **Incidents**. Start work before resolving. The UI polls Frappe's durable item counts and offers **Reconcile batch** after an interruption. Frappe commits each successful item with its ticket change and history event. One operation ID per item makes retries safe.
4. In **Publications**, review the audience and preview a notice or resolved incident report. Publish explicitly, then check **Notices** or **Reports** as a recipient. The report uses reviewed text and verified facts. Service restoration time stays unknown unless independently verified.
5. Sign in as the fictional administrator. Show the native user list, department and group filters and read-only requester ID.

For a 20-minute rehearsal, spend 5 minutes on setup, 3 on workflow, 3 on the transaction and rollback, 4 on the two AI examples and 5 on ranking, priority, recovery and publication. See the [recording outline](docs/Campus_Helpdesk.md#26-delivery-and-demonstration) and [AI usage](AI_USAGE.md).

With the regular runtime stopped, the following loads four fictional tickets in three states plus a draft and published notice. It uses stable keys so reruns reuse records.

~~~sh
bash scripts/m1/run.sh -- .venv/bin/python scripts/supplement/seed_demo.py
bash scripts/m1/run.sh
~~~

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

### Full Compose profile

On a host with Docker daemon access, run the Bench setup step above first. Transfer the dedicated Agent values from the site's private m0.env to the root owner-only .env without printing them. Set FRAPPE_TIME_ZONE to the Frappe site timezone, then run the application profile.

~~~sh
docker-compose --profile application up -d --build
~~~

The bootstrap checks the same upstream revisions as the native environment. The Bench image must satisfy its Python 3.14 and Node 24 checks. Compose configuration was validated. The local Docker daemon socket denied access during runtime verification.
