# Testing and verification

This record separates the checks rerun during documentation cleanup from earlier release evidence. Live write tests use fictional data and disposable Frappe and Django runtimes. The usual demo uses `runtime-m1`. Stop another native stack before testing because the runtimes share listener ports.

## Assignment traceability

| Requirement | Verification | Observed |
| --- | --- | --- |
| R01 Create | [M1 HTTP suite](../scripts/m1/check_live.py) and [Frappe smoke probe](../scripts/smoke.py) | Required fields and requester validation, authentic Open HD Ticket with mapped type, independent persistence read, same-key replay and one ticket under concurrent submission. |
| R02 Browse | [M1 HTTP suite](../scripts/m1/check_live.py) and [browser flow](../frontend/tests/live.mjs) | Combined category/status filters and newest-first paging across 21 new tickets. Owner detail and persisted events remained visible after refresh. Another requester was denied. |
| R03 Resolve | [M2 HTTP suite](../scripts/m2/check_live.py) | Valid start and resolution, wrong-role and CSRF rejection, skipped/reversed/repeated transitions rejected, trimmed note persisted and blank note rejected. |
| R04 Integrity | [Rollback probe](../scripts/m2/prove_rollback.py) and [M2 HTTP suite](../scripts/m2/check_live.py) | Failed event insert rolled back status; competing changes at one revision wrote one event; a replay recovered the first result. An altered earlier event blocked a write. |
| R05 Integration | [Browser flow](../frontend/tests/live.mjs), [access suite](../scripts/supplement/check_access.py) and [M2 outage check](../scripts/m2/check_live.py) | Real HTTP and Frappe with a single browser origin, separate database credentials and application-scoped access. Earlier forced outage returned a bounded 503 without ticket data. |
| R06 Delivery | [README](../README.md), [Setup](SETUP.md), [environment template](../.env.example), [seed](../scripts/supplement/seed_demo.py), [Campus Ops](../frappe_extension/) and [AI usage](../AI_USAGE.md) | Repository artifacts are present. Verify the exact delivery revision with fresh data and confirm reviewer access before submission. |

## Supplemental traceability

The original supplemental IDs are grouped by capability below. Dates and limits appear in the verification sections.

| IDs | Evidence |
| --- | --- |
| ENV-01–04, OPS-01 | [Native bootstrap](../scripts/m0/run.sh), [Setup](SETUP.md#versions-and-platforms), and the [container, backup and recovery record](#browser-container-and-clean-clone-evidence). |
| AUTH-01–03, ADM-01–02 | [Access](../scripts/supplement/check_access.py), [enrollment](../scripts/supplement/check_enrollment.py), and the [browser suite](../frontend/tests/live.mjs). |
| CAT-01–03, TKT-01–06, IMG-01–02 | [M1](../scripts/m1/check_live.py), [M2](../scripts/m2/check_live.py), [M3](../scripts/m3/check_live.py), [access](../scripts/supplement/check_access.py) and [workflow](../scripts/supplement/check_workflow.py). |
| DUP-01–04, PRI-01–05 | [M3](../scripts/m3/check_live.py), [scoring](../scripts/m3/check_scoring.py), [dashboard](../scripts/supplement/check_dashboard.py) and [workflow](../scripts/supplement/check_workflow.py). |
| INC-01–05 | [M3](../scripts/m3/check_live.py), [workflow](../scripts/supplement/check_workflow.py), [batch recovery](../scripts/supplement/check_batch_recovery.py), [interrupted worker](../scripts/supplement/check_recovery.py) and [scale](../scripts/supplement/check_scale.py). |
| PUB-01–03 | [Publication API suite](../scripts/supplement/check_publications.py) and [preview regressions](../frontend/tests/unit/Publications.test.jsx). |
| API-01–02, AUD-01, UI-01–03 | [Contract parity](../scripts/test_openapi_parity.py), [M2](../scripts/m2/check_live.py), [M3](../scripts/m3/check_live.py), [dashboard](../scripts/supplement/check_dashboard.py), [browser flow](../frontend/tests/live.mjs) and [browser findings](#browser-container-and-clean-clone-evidence). |
| DOC-01–03 | [Setup](SETUP.md), [AI usage](../AI_USAGE.md), [Research log](RESEARCH_LOG.md) and the [remaining delivery checks](#remaining-delivery-checks). |

## Reproducible checks

Run from the repository root. [Setup](SETUP.md) covers installing dependencies and preparing the native site.

```sh
npm run lint --prefix frontend -- --max-warnings=0
npm test --prefix frontend
npm run build --prefix frontend
.venv/bin/python -m unittest discover -s scripts -v
.venv/bin/python scripts/m3/check_scoring.py
.venv/bin/python -m compileall -q backend frappe_extension scripts
bash -c 'shopt -s globstar && for f in scripts/**/*.sh; do bash -n "$f" || exit "$?"; done'
git diff --check
```

The script tests include mock adapter and middleware checks as well as [OpenAPI route, method and selected schema parity](../scripts/test_openapi_parity.py). The seven scoring checks run pure functions on fictional fixtures. Vitest includes report recovery, incident preview, failure paging and publication review regressions. These tests complement the real backend suite.

Build the frontend with the command above, then start a compiled disposable native site with two Frappe workers. Both commands below import the fictional roster because the browser suite checks the populated Campus Roster table in Admin. The lower-level M1 runner creates demo accounts and applies migrations. Run the imports inside the named disposable site.

```sh
CAMPUS_RUNTIME=runtime-fix-verify CAMPUS_COMPILED=1 CAMPUS_WEB_WORKERS=2 \
  bash scripts/m1/run.sh -- bash -ec '
    .venv/bin/python backend/manage.py check
    .venv/bin/python backend/manage.py makemigrations --check --dry-run
    .venv/bin/python backend/manage.py import_campus_roster scripts/fixtures/demo-campus-roster.csv
    .venv/bin/python scripts/m1/check_live.py
    .venv/bin/python scripts/supplement/check_batch_recovery.py
    npm run test:browser --prefix frontend
    .venv/bin/python scripts/m2/check_live.py
  '
```

Run the extended suite on the disposable site. The optional outage test stops its Frappe web process, so run it last.

```sh
CAMPUS_RUNTIME=runtime-fix-verify CAMPUS_COMPILED=1 CAMPUS_WEB_WORKERS=2 \
  bash scripts/m1/run.sh -- bash -ec '
    .venv/bin/python backend/manage.py import_campus_roster scripts/fixtures/demo-campus-roster.csv
    .venv/bin/python scripts/m3/check_live.py
    for name in access workflow recovery publications dashboard; do
      .venv/bin/python "scripts/supplement/check_$name.py"
    done
    CAMPUS_TEST_DEVICE="Pixel 7" npm run test:browser --prefix frontend
    CAMPUS_VERIFY_OUTAGE=1 .venv/bin/python scripts/m2/check_live.py
  '
```

The [browser suite](../frontend/tests/live.mjs) uses system Chrome if installed in its default Linux location, or accepts `CAMPUS_CHROME`. It reads the fictional account file from `CAMPUS_DEMO_CREDENTIAL_FILE`, set by the native runner. It accepts `CAMPUS_TEST_BROWSER` with an installed Playwright Chromium, Firefox or WebKit engine and a compatible `CAMPUS_TEST_DEVICE`. Set `CAMPUS_TEST_ORIGIN` when the browser origin differs. The M1–M3 and several supplemental probes also expect native Frappe and the disposable runtime directory. Dashboard, publications and seed scripts can run against an HTTP origin with the demo credential file.

To run signup and the interruption drill separately, use their dedicated runtimes.

```sh
CAMPUS_RUNTIME=runtime-enrollment-verify bash scripts/m1/run.sh -- \
  .venv/bin/python scripts/supplement/check_enrollment.py
CAMPUS_RUNTIME=runtime-m3-verify CAMPUS_WEB_WORKERS=2 bash scripts/m1/run.sh -- \
  .venv/bin/python scripts/supplement/check_scale.py --interrupt
```

The enrollment check needs a fresh eligible roster and account state. Run the demo seeder in a separate launch if it would hit the enrollment run's login rate limit. The scale drill creates 300 fictional, non-login reporters and stops the disposable worker partway through.

## Current verification

On **1 January 2027 IST**, Codex checked application source at `a856e9e` during the documentation cleanup. Frontend lint passed without warnings, **37 Vitest tests** across **10 files** passed, Vite built both compiled entry paths, **33 Python script tests** and **7 scoring tests** passed, and syntax checks covered the Bash and macOS scripts. The four Bash-based OS launcher help commands also exited 0. The Vite build leaves Django's font and theme URLs for runtime resolution.

The native compiled `runtime-fix-verify` launch reported Frappe 16.68.0, Helpdesk 16.4.0 and Telephony 0.0.1, Campus Ops installed, two cross-database attempts denied and a working Redis worker and scheduler. M1, batch recovery, desktop Chromium and M2 passed in one launch. A second launch passed M3, access, workflow, recovery, publications and dashboard, plus Pixel 7 Chromium emulation and M2 with the forced outage enabled. Django returned a bounded 503 with no ticket data after Frappe stopped. Both runs wrote fictional records only in the disposable runtime.

### Documentation audit follow-up

On **1 January 2027 IST**, Codex checked the documentation and test changes on a local clone of `a856e9e` with the working changes applied.

- The old M1 check failed when a previous fictional Campus Network ticket was already Resolved. The corrected check passed with that older ticket present and found exactly the 21 reports created for the run across both pages. [M1 filter check](../scripts/m1/check_live.py)
- With fresh disposable databases, the documented roster import loaded four eligible identities before the browser suite. M1, batch recovery, desktop Chromium and M2 with the forced outage passed. A backup of the earlier failure-injection runtime was rejected for altered history, as intended. A backup taken from the clean run before injecting those failures restored five identities, 25 owned ticket histories and five private image links. [Restore drill](../scripts/supplement/check_restore.sh)
- The pinned OpenAPI validator, 33 Python script tests and four request examples passed. All 56 sampled live JSON responses validated against the contract, including standalone tickets, incident rows and the review queue through both Support and Admin. [OpenAPI contract](openapi.yaml)

## Live failure and recovery evidence

| Scenario | Observed evidence |
| --- | --- |
| Creation and file retry | The current M1 run confirmed that concurrent identical creates produced one ticket and one replay. It verified changed-content conflicts, private image upload replay, concurrent upload of the same data, invalid images and the five-file cap. An independent Frappe read matched the persisted ticket. |
| Lost create response | On 31 December, a compiled Chromium probe held one POST response, dropped a later response and delivered the older one. Reload recovered the later ticket. Identical replay returned its ID, changed content returned 409 and a different requester got 404 on lookup. The abandoned form had zero attachments. [Component regressions](../frontend/tests/unit/NewTicket.test.jsx) |
| Forced rollback and concurrency | In the current M2 run, Frappe failed the event insert after saving Resolved at revision 3 within the request. A separate read saw In Progress at revision 2 and no new event. Retry succeeded. Two requests from revision 1 yielded one success, one stale conflict and one event. |
| Committed status response discarded | M2 recovered the committed result after discarding the response and also after Django lost the live upstream result. It checked the authoritative lookup and blocked changes after native status or an older event had been artificially altered. |
| Requester isolation | Live coverage includes ownership-scoped listing and another requester's denied ticket, histories, follow-ups and evidence, plus Support/Admin permission differences. The 31 December enrollment rehearsal imported 1,005 fictional roster entries, exercised both signup roles and checked that concurrent redemption yielded one account. [Access suite](../scripts/supplement/check_access.py) · [Enrollment suite](../scripts/supplement/check_enrollment.py) |

## Incident, priority and publication checks

| Area | Observed evidence and reproduction |
| --- | --- |
| Duplicate ranking and assignment | The [live M3 suite](../scripts/m3/check_live.py) covers classification, match rejection, confirmation, replay, unlink, ownership and priority audits. The [labeled fixtures](../scripts/m3/match_fixtures.json) yielded 3 of 4 held-out related pairs above threshold, precision 1.00, recall 0.75 and a top-five hit in all three held-out families. The missed cross-category report scored 56.20. This sample uses fictional labels. |
| Priority and refresh | The [scoring suite](../scripts/m3/check_scoring.py) checks overrides, age floors and the live-exam floor. A 1 January live API/Chromium probe verified consistent saved board ordering, current detail scores and 7 → 2 → 0 due rows for both UTC and IST fixtures. The earlier review caught an offset stripped by Django; the corrected path sends explicit UTC and the test now checks time zone awareness. [Dashboard check](../scripts/supplement/check_dashboard.py) · [API regression](../scripts/test_api_limits.py) |
| Interrupted batch and individual retry | The current [batch recovery suite](../scripts/supplement/check_batch_recovery.py) verified audit rollback before queueing, duplicate reconciliation producing one job, abort preserving history, a three-attempt transient limit, failure paging and audited same-ID item retry. It resumed only the remaining Open member after a partial start. The historical [scale drill](../scripts/supplement/check_scale.py) verified recovery of 115 pending items after 185 commits and checked exactly three events per ticket across 300 tickets. The 31 December repeat took 85.3 seconds on that host. |
| Incident closeout and failure paging | The 31 December Chromium probes covered Support and Admin closing an all-resolved incident with zero new ticket transitions and resuming only the Open member. A separate 101-failure fixture reached the third page, canceled a simulated revision lookup 503 and retried the final row. The UI returned to the last available page. Independent Frappe reads showed one success, 100 remaining failures and preserved earlier ticket state. [Batch component checks](../frontend/tests/unit/BatchWork.test.jsx) |
| Reviewed reports and audience | The 31 December and 1 January live API/Chromium checks changed a draft's incident, compared reviewed facts with the published reader view and rejected stale preview tokens after an edit or concurrent fact change. They verified requester denial, Admin namespace gating, a correction and idempotent replay. [Publication API suite](../scripts/supplement/check_publications.py) · [Publication component tests](../frontend/tests/unit/Publications.test.jsx) |

The earlier whole-project audit tested pending Phase 6 changes on top of `a345b3c`. Its fixes covered the CI shell exit code, submission recovery, closeout/resume, failure paging, reviewed publication facts, saved priority ordering and due-work accounting. The 1 January pre-commit working-tree regression across those changes reported 37 frontend, 33 script and 7 scoring passes, real Frappe M1–M3 and supplemental checks, and desktop and Pixel 7 Chromium passes. The two subsequent commits `972c9bb` and `a856e9e` changed launchers, documentation and line-ending attributes. [CI workflow](../.github/workflows/checks.yml)

## Browser, container and clean-clone evidence

| Scope | Evidence |
| --- | --- |
| Current browser | Chromium 159.0.8154.112 verified reporting, image retry, stored history, incidents, priority, role navigation and same-origin access. The suite covers 1440, 390 and 320 px layouts. Axe sampled My Tickets, Support Dashboard and Admin Overview with zero serious or critical findings. Admin Overview had one lower-severity Unfold header landmark finding. These are sampled checks. |
| Earlier browser matrix | On 29 December, Chrome desktop and Pixel 7, Firefox 162 desktop, and WebKit 27.2 desktop, iPhone 13 and iPad emulation passed from Linux. Private HTTP cases asserted a non-secure context. These runs predate the final audit changes and do not establish physical device compatibility. |
| Linux containers | The 29 December rehearsal built the images with Linux Podman x86-64, bootstrapped fresh data, ran the application on the normal bridge, seeded twice, verified Frappe ping and passed the browser suite on port 18080. Docker daemon execution and ARM64 were outside that run. Phase 5 exercised image builds, Gunicorn with shared Redis rate limits and isolated Compose restore. |
| Windows Docker (`2701a21`) | On **1 January 2027 IST**, an independent Windows 11 Home x86-64 run (Docker Desktop `4.102.0`, Engine `29.10.1`, Compose `v5.8.1`, WSL2; private report kept outside Git) hit `OOMKilled=true` (`exit 143`, `write EPIPE`) under `memory=2GB` / `swap=0` and blocked on Bench's rollback prompt. Raising WSL2 `.wslconfig` to **`4 GB` RAM and `4 GB` swap** completed a fresh cold deployment in `22m 0s` (`setup` peak `1.58 GiB`, idle across all seven containers `679.1 MiB`, loopback `127.0.0.1:8080` only) with pinned Frappe `16.68.0`, Helpdesk `16.4.0`, Telephony `0.0.1`, Campus Ops `0.1.0`, MariaDB `11.8.10` and Redis `7.4.12`. Stop took `9.85s` and repeat startup took `32.98s` with unchanged `.env`/`demo-accounts.json` hashes and record counts. That run passed R01–R05 HTTP checks, atomic rollback (`prove_rollback.py`), concurrent create/transition races, bounded `503` outage recovery, 5-role RBAC/isolation, roster signup, private images (direct Frappe `403`), 6-ticket Redis batching, dashboard/publication checks, isolated Compose backup/restore (`7` identities, `48` histories, `8` private files), frontend CI checks (`37/37` Vitest), and Chrome 159, Edge 159 and Pixel 7 emulation (`0` serious/critical axe; 1 moderate Unfold landmark on `/admin/`). |
| Launcher hardening (`c26f6df`) | On **1 January 2027 IST**, the follow-up launcher, `bootstrap.sh`, backup/restore portability and docs changes addressing those findings passed `bash -n`, `.bat` CRLF/label/helper checks, Compose demo/staging validation, `33` Python script tests, `7` scoring tests, Django `check` and `makemigrations --check --dry-run`, ESLint, `37/37` Vitest, Vite build, mocked Linux/macOS/bootstrap/Git Bash checks, and GitHub Actions run `53181947882` (`checks` `1m17s`, `containers` `1m44s`). |
| Backup and restore | Native and isolated Compose drills for the 31 December audit matched the fictional backup's 5 identities, 58 ticket histories and 13 private-file links. [Native drill](../scripts/supplement/check_restore.sh) · [Compose drill](../scripts/supplement/check_restore_compose.sh) |
| Historical clean clone | On 29 December, a `git clone --no-local` of `6cbcdcf` built fresh Python and Node environments, reused checksum-verified download caches, initialized new site and account databases, seeded twice, passed M1 and Chromium and verified rollback and the bounded outage check. The later fresh-data rehearsal reused installed dependencies. |
| CI and staging | The [workflow](../.github/workflows/checks.yml) defines frontend, Python, dependency audit, OpenAPI validator, Compose/Caddy and image checks. It uses a fail-fast shell scan. The 1 January working-tree run validated the demo and merged staging Compose config and Caddy 2.10, plus Django checks and migration drift. This records local results. Confirm hosted CI separately for the delivery revision. |

## Remaining delivery checks

- Repeat the rehearsal on the exact revision reviewers will receive and verify reviewer-account access. Seed twice, run the core live suite and check hosted CI on that revision. The local contract validator and live sample passed on the working changes.
- Windows 11 Docker Desktop with `4 GB` RAM and `4 GB` swap passed at `2701a21`, but the newer launcher, bootstrap and Git Bash backup changes from `c26f6df` still need a real Windows rerun (including `DOUBLE_CLICKED`, `icacls`, `--no-build`, port-collision preflight, PowerShell 5.1 `Tee-Object` log encoding vs `findstr`, Git Bash `CAMPUS_ENV_FILE` conversion under `MSYS_NO_PATHCONV=1`, Explorer double-click and a cold first-run under `4 GB` RAM and `4 GB` swap). macOS Docker Desktop, ARM64, physical phones and a current Playwright Firefox/WebKit rerun also remain open. Earlier browser and container evidence remains scoped to the revisions above.
- Full private HTTPS Compose staging startup remains open. Configuration and components were exercised. An abrupt disk-write interruption in private evidence storage has not been simulated.
- Confirm the real deadline, reviewer-account access and live discussion or recording format. Review the two AI examples and walkthrough before submitting. [Delivery requirements](ASSIGNMENT.md#review-and-submission)
