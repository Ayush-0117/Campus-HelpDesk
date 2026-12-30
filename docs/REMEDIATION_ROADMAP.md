# Campus Helpdesk — Detailed Step-by-Step Remediation Roadmap

This document is the complete, rule-compliant, step-by-step engineering guide to fix every verified defect found across the backend, Frappe extension (`campus_ops`), algorithms, frontend UI/UX, live screenshots, WCAG 2.2 AA accessibility, OpenAPI 3.1 contract, Docker/Caddy staging setup, CI/CD, scripts, and repository hygiene.

> [!IMPORTANT]
> **Mandatory Assignment & Project Constraints (Must Never Be Violated)**
> Every step below has been verified against `AGENTS.md`, `docs/ASSIGNMENT.md`, the original Google Doc brief (`1Wx2sUH9kY9iD32wm2a5tHspoQs5Z6GMeWVdb6O8xIyk`), `docs/Campus_Helpdesk.md`, and Ayush's recorded decisions in `docs/PROGRESS.md`:
> - **Architecture (`R05`):** Browser requests (including files) flow strictly **React JS/JSX → Django REST API → Frappe Helpdesk**. No shadow Django tickets, no direct Django SQL into Frappe's DB, no arbitrary upstream proxy, no browser-only ticket persistence, no raw Frappe credentials/errors exposed.
> - **Core lifecycle (`R01–R04`):** `Open → In Progress → Resolved` only. Reject skipped, reversed, repeated transitions and blank resolution notes in Python. Status, revision, and timestamped history event commit in **one Frappe transaction** (test forced rollback).
> - **Authentication & privacy:** Authenticate **every** operation (no unauthenticated `/api/live/`). Keep every requester's tickets, history, follow-ups, and private images isolated. Campus `Staff` never implies Django `is_staff`.
> - **Locked stack & exclusions:** React JS/JSX (no TypeScript), Vite, Tailwind, Axios, React Router; Django 5.2 + DRF + Django Unfold; one MariaDB server with isolated DBs (no SQLite/PostgreSQL); Redis for Frappe queues/cache (no extra queue platform); roster-gated Student/Staff signup only (no open signup, email/SMS, OTP/password recovery, chat, voting, WebSockets, generative AI, Kubernetes, cloud storage, SLA config, or public deployment).
> - **Algorithms (§11–§13):** Preserve the exact §11 duplicate-ranking formula (*drop unknown optional evidence from both sums; preserve error codes, negations, and building names*) and §13 dynamic priority rules (48h/96h and live-exam floors cannot be lowered by overrides). Record any approved deviation in `docs/PROGRESS.md`.
> - **Batch invariant (§14):** Never mark an incident `Resolved` while any linked member remains failed or unresolved. All items must succeed before completion.
> - **Safety & history:** Zero edits to upstream Frappe/Helpdesk/Telephony source files. Never silently rewrite historical events/snapshots. No destructive resets, commits, pushes, or submission without Ayush's explicit authorization. Always run write/migration tests against a **disposable runtime** (`CAMPUS_RUNTIME=runtime-fix-verify`).

---

## Roadmap Overview

```mermaid
flowchart LR
    P0["Phase 0 (P0)\nHygiene, Docs &\nClean Baseline"] --> P1["Phase 1 (P1)\nCorrectness, Integrity\n& Auth Safety"]
    P1 --> P2["Phase 2 (P2)\nAlgorithms, SQL\n& Indexing"]
    P2 --> P3["Phase 3 (P3)\nFrontend UI, UX,\nScreenshots & WCAG"]
    P3 --> P4["Phase 4 (P4)\nAPI Hardening, Settings\n& OpenAPI 3.1"]
    P4 --> P5["Phase 5 (P5)\nDocker, Staging, Scripts,\nCI/CD & Release Gate"]
```

| Phase | Items | Focus | Exit Gate |
|---|---|---|---|
| **Phase 0 (P0)** | `P0-01` – `P0-06` | Repo hygiene, doc accuracy, `AI_USAGE.md` clarity, demo DB hygiene, committed baseline | Clean `git status`, `.env.example` complete, baseline pushed (after approval) |
| **Phase 1 (P1)** | `P1-01` – `P1-11` | Batch recovery, `follow_up_of` owner check, matching safety, resolved floors, images, publications, Admin RBAC, health, API 404/CSRF envelopes, escaping | `m1`, `m2` (rollback + outage), and new P1 live probes pass on disposable runtime |
| **Phase 2 (P2)** | `P2-01` – `P2-03` | Matching scaling/tokenization, priority edge audits, grouped dashboard SQL & `add_index` DDL | `check_scoring`, `m3`, `check_dashboard`, `check_scale --interrupt` pass; `EXPLAIN` verified |
| **Phase 3 (P3)** | `P3-01` – `P3-08` | `ErrorBoundary`, Support nav (respecting 4-link decision), `focus` draft protection, `BatchWork` & dates, screenshot defects, font/CSS scoping, WCAG 2.2 AA, React state/URL/CSRF fixes | Production build clean, 0 console errors, axe-core clean, screenshots verified at 320–1440 px |
| **Phase 4 (P4)** | `P4-01` – `P4-05` | Chunked body caps, CIDR `X-Real-IP` & rate limits, middleware order & Alpine-safe CSP, Django/`FrappeClient` hardening, complete OpenAPI 3.1 | Staging `check --deploy` clean, `openapi-spec-validator` passes, live curl headers/413/429 verified |
| **Phase 5 (P5)** | `P5-01` – `P5-05` | Multi-stage Docker + digests, Compose staging ops + staging-only rate-limit Redis, script portability, CI/CD & E2E expansion, final release gate | CI green, backup/restore drill, clean-clone from pushed GitHub commit, reviewer checklist complete |

---

## Phase 0 (P0) — Repository Hygiene, Docs & Baseline Delivery

### P0-01 — Remove IDE telemetry hook & handle untracked workspace files
- **Severity:** Medium
- **Files:** `.github/modernize/`, `.vscode/settings.json`, `.gitignore`
- **Problem:** `.github/modernize/.runtime/agent-hooks/` sits inside `.github/` (self-ignored, but pollutes the repo layout). `.vscode/settings.json` is untracked and not listed in `.gitignore`.
- **Step-by-step fix:**
  1. Inspect `.vscode/settings.json` and ask Ayush whether it should be committed or kept local-only.
  2. If local-only, append `.vscode/` to `.gitignore`.
  3. Confirm no active IDE extension requires `.github/modernize/`, then remove it from the working tree:
     ```sh
     rm -rf .github/modernize
     ```
  4. Verify nothing secret/private can be staged:
     ```sh
     git status --ignored --short
     ```
     Confirm `.env`, `.venv/`, `frontend/node_modules/`, backups, and runtime directories remain ignored.
- **Verify:** `git status --short` shows neither `.github/modernize/` nor an unwanted `.vscode/`.
- **Approved deviation:** The IDE regenerated `.github/modernize/` after removal. Ayush approved leaving it local and explicitly ignoring the whole directory. The Git status check still applies.

### P0-02 — Remove duplicate root spec & normalize doc permissions
- **Severity:** Low
- **Files:** `/CODEX_PROJECT_UPDATE.md`, `docs/CODEX_PROJECT_UPDATE.md`
- **Problem:** Root `/CODEX_PROJECT_UPDATE.md` (93 KB, gitignored) is byte-for-byte identical to tracked `docs/CODEX_PROJECT_UPDATE.md`, and `docs/CODEX_PROJECT_UPDATE.md` has mode `0600` instead of `0644`.
- **Step-by-step fix:**
  1. Double-check both files are identical:
     ```sh
     cmp CODEX_PROJECT_UPDATE.md docs/CODEX_PROJECT_UPDATE.md && echo "IDENTICAL"
     ```
  2. Remove the ignored root copy only:
     ```sh
     rm CODEX_PROJECT_UPDATE.md
     ```
  3. Normalize permissions on the canonical copy under `docs/`:
     ```sh
     chmod 644 docs/CODEX_PROJECT_UPDATE.md
     ```
- **Verify:** `stat -c "%a %n" docs/CODEX_PROJECT_UPDATE.md` prints `644` and root `/CODEX_PROJECT_UPDATE.md` no longer exists.

### P0-03 — Complete `.env.example` placeholders
- **Severity:** Low
- **Files:** `.env.example`, `backend/config/settings.py`
- **Problem:** `.env.example` omits 6 environment variables read by `backend/config/settings.py`.
- **Step-by-step fix:**
  1. Extract every `config("...")` call in `backend/config/settings.py`:
     ```sh
     grep -n 'config("' backend/config/settings.py
     ```
  2. Add commented entries (placeholders only, zero real secrets) to `.env.example` for:
     ```dotenv
     # Optional Django / hardening overrides (see README for staging)
     # DJANGO_ALLOWED_HOSTS=helpdesk.example.edu
     # DJANGO_ROSTER_SIGNUP=1
     # DJANGO_TRUST_PROXY=0
     # CAMPUS_FRONTEND_DIST=/app/frontend/dist
     # CAMPUS_RATE_CACHE=redis://redis-rate:6379/0
     # CAMPUS_RATE_LIMITS=1
     ```
  3. Add one line per variable explaining its default and when to change it (e.g., set `DJANGO_ROSTER_SIGNUP=0` in staging; set `DJANGO_TRUST_PROXY=1` only behind a reverse proxy that overwrites `X-Forwarded-Proto` and `X-Real-IP`).
  4. Leave placeholder instructions for private Frappe API key/secret setup untouched.
- **Verify:** Re-run the `grep` above and confirm every key appears in `.env.example` (or is explicitly marked launcher-managed).

### P0-04 — Align `README.md` commands & make `AI_USAGE.md` easy to scan
- **Severity:** Low
- **Files:** `README.md` (lines 171, 246), `AI_USAGE.md`
- **Compliance note:** The Google Doc brief requests *"two short entries"* in `AI_USAGE.md` while `AGENTS.md` requires preserving the recorded research example and genuine AI evidence. **Do not delete any existing evidence** — reorganize visually so reviewers can scan §1 and §2 immediately.
- **Step-by-step fix:**
  1. In `README.md:171`, change:
     ```sh
     docker-compose --profile bootstrap config -q
     ```
     to:
     ```sh
     docker compose --profile bootstrap config -q
     ```
     Note that Compose `>= 2.24.4` is required for `!override` tags in `compose.staging.yaml`.
  2. In `README.md:246`, clarify that `--no-deps` expects `db` to already be running from step 2 (`setup`), or remove `--no-deps` if you want Compose to guarantee `db` startup automatically.
  3. In `AI_USAGE.md`:
     - Keep **§1 (Programming task — priority overrides and age floors)** and **§2 (Non-programming task — research, architecture and development planning)** right at the top under a concise `## Summary for Reviewers` heading, with **exact** prompts, judgment that changed the outcome, verification, and links.
     - Move the chronological log entries (currently between §1 and §2 on lines 13–23 and after §2 on lines 45–87) **verbatim** below a `---` divider titled `## Detailed Chronological Evidence Log` so reviewers immediately see the two requested short entries without losing any history.
  4. Verify all relative markdown links and `#heading` anchors still resolve after moving headings.
- **Verify:** Confirm `README.md` uses `docker compose` consistently and `AI_USAGE.md` retains every original excerpt verbatim while opening directly with the two concise examples.

### P0-05 — Prepare a clean fictional demo dataset (authorization required)
- **Severity:** Low
- **Files:** `runtime-m1` demo database, `scripts/supplement/seed_demo.py`, `scripts/supplement/backup.sh`
- **Compliance note:** `AGENTS.md` forbids destructive resets without authorization. Never reset `runtime-m1` unless Ayush approves and a verified backup exists first.
- **Step-by-step fix:**
  1. From now on, pass `CAMPUS_RUNTIME=runtime-fix-verify` to every test script (`m1/check_live.py`, `m2/check_live.py`, `m3/check_live.py`, `live.mjs`) so test runs never pollute the demo DB.
  2. Only with **Ayush's explicit approval** before a live demo:
     - First back up the existing demo runtime: `bash scripts/supplement/backup.sh` and confirm backup directory integrity with `ls -la`.
     - Create a fresh demo site (prefer a new runtime dir name rather than deleting the old one until verified!).
     - Run `scripts/supplement/seed_demo.py` **twice** to confirm idempotent seeding and stable counts.
- **Verify:** Student and Support page 1 show realistic fictional campus tickets (no `Campus Wi-Fi 132a329501...` or `Browser exam report 1798...` leftover rows), and old backup remains intact.

### P0-06 — Commit & push pending baseline (Critical Delivery Gate)
- **Severity:** Critical
- **Files:** Reviewed changes and untracked source in the Git working tree. Confirm the baseline and remote revision before staging.
- **Compliance note:** Do **not** commit, push, or alter GitHub sharing permissions until Ayush explicitly approves.
- **Step-by-step fix:**
  1. Review the complete diff and untracked list with Ayush:
     ```sh
     git status --short
     git diff --stat
     ```
  2. Double-check zero secrets, API keys, `.env`, `.venv`, `demo-accounts.json`, or `node_modules` are staged:
     ```sh
     git diff --cached --name-only | grep -E '\.env$|demo-accounts|private/|backups/' || echo "CLEAN"
     ```
  3. After approval, stage explicitly (avoid blind `git add -A` while `.github/modernize/` or `.vscode/` might exist), commit with a descriptive message, and push to `origin/main`.
  4. Rehearse a clean clone in a separate temp directory using only `README.md`.
- **Verify:** `git status` is clean, `git rev-parse HEAD` matches `origin/main`, and a fresh clone builds and runs cleanly.

---

## Phase 1 (P1) — Critical Correctness, Data Integrity & Auth Safety

### P1-01 — Add §14-compliant recovery for stuck batches (`attempts >= 3`)
- **Severity:** High
- **Files:** `frappe_extension/campus_ops/batches.py` (lines 58, 68–69, 80–85, 92, 116–117, 128–143), `frappe_extension/campus_ops/campus_ops/doctype/campus_batch_item/campus_batch_item.json` (lines 46–49), `frappe_extension/campus_ops/incidents.py` (lines 202, 289), `backend/incidents/batches.py`, `backend/config/urls.py`, `docs/openapi.yaml`
- **Problem:** In `batches.py:129`, **any** `result.get("error")` immediately writes `outcome="Failed", attempts=3`. Because `finalize()` (line 92) and `process()` (lines 116–117, 142) permanently ignore `attempts >= 3`, a single conflict/mismatch locks the incident (`active_batch != None`, `state="Resolving"`) with no way to recover. Also: line 134 swallows tracebacks; `reconcile()` can fan out duplicate jobs; `progress()` silently caps `failures` at 50; `enqueue_after_commit()` runs before `frappe.db.set_value(AUDIT, ...)` completes; `override_data` writes `"null"` string instead of SQL `NULL`.
- **Compliance note (§14):** Never skip an unresolved/failed ticket and mark the parent incident **`Resolved`**. `docs/Campus_Helpdesk.md` §14 explicitly requires *"Lock the batch, verify all items succeeded and finalize once. A failed batch stays visible."* Recovery must either **retry** after fixing the mismatch or **abort/cancel the batch back to `In Progress`** so Support can unlink/fix the bad ticket and launch a clean new batch.
- **Step-by-step fix:**
  1. **Schema default:** In `campus_batch_item.json`, add `"default": "0"` on the `attempts` field and sync DocTypes on the disposable site.
  2. **Classify errors accurately in `batches.py:128-133`:**
     - Transient errors (lock wait timeout, temporary connection glitch) → increment `attempts = item.attempts + 1`, leave eligible for retry until `attempts == 3`.
     - Permanent conflicts (`STALE_REVISION`, `HISTORY_MISMATCH`, `INVALID_TRANSITION`, `INCIDENT_LOCKED`) → set `outcome="Failed"`, `attempts=3`, store `failure_code=result["error"]` so workers stop spinning on them.
  3. **Log tracebacks safely in `batches.py:134-140`:**
     - Inside `except Exception:`, call `frappe.log_error(title="Campus batch item error", message=frappe.get_traceback())` (keep error message out of browser responses!).
     - Wrap the reconnect/reload (`frappe.get_doc(..., for_update=True)`) in a defensive `try ... except Exception:` that logs if the DB itself is unreachable rather than crashing the whole loop silently.
  4. **Add Support/Admin recovery endpoints (automatically mounted under `/admin/api/` via `urls.py:89-92`):**
     - `POST /api/incidents/{incident_id}/batches/{batch_id}/retry-item/` (body: `ticket_id`, `expected_revision`, `reason`):
       1. Lock `Campus Incident` → `Campus Batch` → `Campus Batch Item` → `HD Ticket` (keep existing consistent lock order!).
       2. Verify `incident.active_batch == batch.name` and `item.outcome == "Failed"`.
       3. Call `history_matches(ticket)` first — **refuse retry** with `HISTORY_MISMATCH` if ticket/event sequence is still inconsistent.
       4. Reset `item.outcome = "Pending"`, `item.attempts = 0`, `item.failure_code = ""`, update `item.expected_revision = ticket[REVISION]`, record an entry in `Campus Incident Audit` (with `actor_uuid`, `reason`, `operation_id`), and `enqueue_after_commit(batch.name)`.
     - `POST /api/incidents/{incident_id}/batches/{batch_id}/abort/` (body: `expected_incident_revision`, `reason`):
       1. Lock `Campus Incident` → `Campus Batch` → all pending/failed `Campus Batch Item` rows.
       2. Refuse if `batch.state != "Active"` or if zero items are `Failed` (wait for healthy active jobs or finish them cleanly).
       3. Keep **already-`Succeeded` tickets untouched** (their committed status & history remain intact — §10!).
       4. Mark the batch `state = "Aborted"`, `finished_at = now_datetime()`.
       5. Revert `incident.active_batch = None`, `incident.state = "In Progress"` (if `target_status == "Resolved"`) or `"Open"` (if `target_status == "In Progress"` and zero items succeeded; else `"In Progress"`), increment `incident.revision += 1`, and record full counts (`succeeded`, `failed`, `pending`) + `reason` in `Campus Incident Audit`.
       6. Support can now investigate/unlink the problematic ticket and start a fresh batch for the remaining members!
     - Register both endpoints in `docs/openapi.yaml` (`P4-05`).
  5. **Guard overlapping `reconcile()` calls (`batches.py:79-85`):**
     - Add a `reconcile_requested_at` timestamp (or short Redis cache lock `campus:batch-reconcile:{batch_id}` with 30s TTL) so repeated clicks while a worker is already queued/running return current progress without enqueuing duplicate jobs.
  6. **Paginate `progress()["failures"]` (`batches.py:62-70`):**
     - Accept `failure_start=0`, `failure_limit=50` (capped at `100`), query `failure_limit + 1`, and return `"failures": rows[:failure_limit]`, `"failures_truncated": len(rows) > failure_limit`.
  7. **Fix `enqueue_after_commit` ordering (`batches.py:58` vs `incidents.py:289`):**
     - Return `enqueue_batch_id` from `begin()` instead of calling `enqueue_after_commit()` immediately. Call `enqueue_after_commit(batch_id)` in `incidents.py` **only after** `frappe.db.set_value(AUDIT, ...)` succeeds.
     - Test with a forced error on `frappe.db.set_value(AUDIT, ...)` inside a savepoint test to prove no orphaned batch ID is enqueued.
  8. **Normalize `override_data` (`incidents.py:202`):**
     - Write `None` (SQL `NULL`) instead of `encode(None)` (`"null"`), matching line 199.
  9. **Optimize 300+ item batch creation (keep locking deadlock-free):**
     - Preserve the lock order (`Campus Incident` → sorted `HD Ticket`), batch-validate statuses in Python from `read_members(..., for_update=True)`, and keep per-item commit + unique constraints intact. If profiling shows `begin()` is slow at 300+ items, use `frappe.db.bulk_insert` for `Campus Batch Item` rows with explicit `name`, `creation`, `modified`, `owner`, `docstatus`.
- **Verify:**
  - On `runtime-fix-verify`, trigger a `HISTORY_MISMATCH` on 1 of 3 batch tickets.
  - Verify `retry-item` refuses while mismatched, `abort` leaves the 2 succeeded tickets intact and unlocks the incident to `In Progress` with an audit event, and fixing/unlinking the bad ticket allows a clean completion where **all** remaining items succeed.
  - Verify `reconcile` called twice quickly enqueues only once.

### P1-02 — Enforce owner equality on `follow_up_of` (close cross-requester leak)
- **Severity:** High
- **Files:** `backend/tickets/views.py` (lines 121–125), `frappe_extension/campus_ops/tickets.py` (lines 82–85)
- **Compliance note:** Enforces `docs/Campus_Helpdesk.md` §7 (*"Check the parent ticket for detail, history, upload, download and follow-up requests... A guessed foreign ID returns 404."*).
- **Step-by-step fix:**
  1. In `backend/tickets/views.py:121-125`, when `follow_up_of` is supplied:
     - Fetch `OWNER` alongside `status` from `scoped_ticket(client, request.user, follow_up_of, ["name", "status", OWNER])`.
     - If `parent.get(OWNER) != str(request.user.uuid)`, raise `NotFound()` (`404`, do not reveal that the foreign ticket exists — even to Support/Admin creating a personal follow-up!).
  2. In `frappe_extension/campus_ops/tickets.py:82-85`, add defense-in-depth under the Frappe lock:
     ```python
     if parent.get(OWNER) != payload.get(OWNER):
         return {"error": "NOT_FOUND"}
     ```
  3. (Optional safety check) Confirm `parent.status == "Resolved"` still runs after the owner check so foreign `Open` vs `Resolved` status cannot be probed.
- **Verify:** Add a live test in `scripts/supplement/check_workflow.py` where `support01` tries `POST /api/tickets/` with `follow_up_of` pointing to `student01`'s resolved ticket → must return `404` and create zero tickets.

### P1-03 — Make integration user email configurable (remove hardcoded `"campus-api@example.com"`)
- **Severity:** High
- **Files:** `frappe_extension/campus_ops/tickets.py` (line 26), `frappe_extension/campus_ops/batches.py` (line 111), `scripts/provision_m0.py`
- **Step-by-step fix:**
  1. Define a single helper in `frappe_extension/campus_ops/tickets.py`:
     ```python
     def integration_user():
         configured = (frappe.conf.get("campus_api_user") or "").strip()
         return configured or "campus-api@example.com"
     ```
     (Keeping fallback only for existing local sites until reprovisioned; document `campus_api_user` in `README.md`.)
  2. Replace the hardcoded string in `require_integration_user()` (`tickets.py:26`) and `frappe.set_user(integration_user())` (`batches.py:111`).
  3. In `scripts/provision_m0.py`, persist `"campus_api_user": account_email` into the site config via `frappe.installer.update_site_config(...)` (or bench `set-config`).
- **Verify:** Set `campus_api_user` to a fictional test agent email on the disposable site → `require_integration_user()` accepts that user and rejects the old string.

### P1-04 — Prevent missing-text matches from entering `bulk_confirmation` (§11-compliant)
- **Severity:** High
- **Files:** `backend/incidents/matching.py` (lines 69–120), `scripts/m3/check_scoring.py`
- **Compliance note (§11):** **Do NOT change §11's denominator formula** (`100 × Σ(w·v) / Σ(available w)`). `docs/Campus_Helpdesk.md:281` explicitly states: *"Drop unknown optional evidence from both sums. Missing text or conflicting service identity always requires human review."* Keeping `text` in the denominator with `0.0` would violate the locked §11 rule.
- **Step-by-step fix:**
  1. Keep `score_components()` (`matching.py:69-77`) **unchanged** so §11's exact formula and worked example (`87`) remain intact!
  2. Inside `rank_matches()` (`matching.py`), when determining `band` and `requires_individual_review` for each candidate:
     - Whenever `similarities[i] is None` (missing/empty/punctuation-only text on query or candidate):
       - Force `requires_individual_review = True`.
       - Cap `band`: `if band == "bulk_confirmation": band = "review"` (so a `"?!"` candidate with matching category/sub/location/time can **never** be suggested for `bulk_confirmation`, even if the metadata-only §11 score computes to `100.0`).
       - Add a clear reason flag inside the match explanation: `"reason_flags": [..., "missing_text"]`.
  3. When sorting candidates in `rank_matches()`, sort `has_text` matches above missing-text matches inside the same band so a `"?!"` ticket never pushes a real text match out of the top five!
  4. Add two regression tests in `scripts/m3/check_scoring.py`:
     - `query="wifi down"` vs `candidate="?!"` (identical category/sub/location/time) → `band != "bulk_confirmation"`, `requires_individual_review is True`, `"missing_text"` flag present.
     - Candidate with only `time=1.0` (all else `None`) → `band != "bulk_confirmation"`, `requires_individual_review is True`, ranks below real text matches.
  5. *(If Ayush later wants to change the §11 formula itself — e.g., never scoring `text is None` to `100` — treat that as a versioned `match-v2` deviation, record approval in `docs/PROGRESS.md`, and re-evaluate `match_fixtures.json`.)*
- **Verify:** `.venv/bin/python scripts/m3/check_scoring.py` passes all original worked examples (`87`, precision `1.00`, held-out recall `0.75`) plus both new edge cases.

### P1-05 — Clear active priority floors prospectively on `Resolved` tickets & incidents
- **Severity:** Medium (High visible impact)
- **Files:** `backend/tickets/workflow.py` (line 56), `backend/incidents/batches.py` (line 51), `frappe_extension/campus_ops/batches.py` (lines 98–104), `backend/incidents/priority.py`
- **Compliance note:** Directly implements `docs/Campus_Helpdesk.md` §13 line 325: *"Raise **unresolved** incidents after 48 hours to at least Medium and after 96 hours to at least High."* Verified live: `GET /admin/api/tickets/0058/` returns `status: Resolved, priority: None`, while the persisted queue snapshot displays red **`Urgent · 39.2`** beside green **`Resolved`**. **Apply prospectively only** — do not silently rewrite existing resolved records/snapshots without Ayush's explicit authorization.
- **Step-by-step fix:**
  1. In `backend/tickets/workflow.py:56`, pass a copy of `snapshot` with `"status": "Resolved"` (or explicit `state="Resolved"` argument) into `evaluate(...)` when computing `final_priority`.
  2. In `backend/incidents/batches.py:51`, pass `state="Resolved"` when evaluating `final_scores` and `incident_priority` for `action == "resolve"`.
  3. In `backend/incidents/priority.py`, verify that when `state == "Resolved"`:
     - `age_floor` is `None` (not applied).
     - `critical_floor` is `None` (not applied).
     - The base numeric score, components, rule version, and `evaluated_at` remain persisted for auditability.
  4. In the frontend queue card (`Dashboard.jsx`), when `item.state === "Resolved"`, label the priority badge subtly as `"Final priority · ..."` (neutral tone) rather than glowing red `Urgent` so resolved items never compete visually with active urgent outages.
- **Verify:** Resolve a blocked live-exam ticket on `runtime-fix-verify` → verify stored `final_priority` JSON has `age_floor: null, critical_floor: null` and renders cleanly in the queue.

### P1-06 — Fix private image 5-file cap, PNG `RGBA` inflation & rollback orphans
- **Severity:** High
- **Files:** `frappe_extension/campus_ops/files.py` (lines 16, 23–36), `backend/tickets/evidence.py` (lines 47–59, 89–105), `scripts/m2/setup_workflow.py` (if adding `Custom Field`)
- **Compliance note:** **Never edit upstream Frappe `File` DocType JSON.** Use a supported `Custom Field` fixture in `campus_ops` only if persisting `original_sha256`.
- **Step-by-step fix:**
  1. **Filter 5-file cap (`campus_ops/files.py:23-25`):**
     Add `"file_name": ["like", f"campus-{prefix}-%"]` (or `"campus-%"`) to `frappe.db.get_values("File", ...)` so unrelated native Helpdesk attachments don't consume the Campus 5-image quota while replay stem matching continues to work identically.
  2. **Preserve PNG/WebP modes (`backend/tickets/evidence.py:49`):**
     Replace:
     ```python
     mode = "RGB" if image_format == "JPEG" else "RGBA"
     ```
     with:
     ```python
     if image_format == "JPEG":
         if oriented.mode in ("RGBA", "LA") or "transparency" in oriented.info:
             rgba = oriented.convert("RGBA")
             bg = Image.new("RGB", rgba.size, (255, 255, 255))
             bg.paste(rgba, mask=rgba.split()[3])
             rgba.close()
             converted = bg
         else:
             converted = oriented.convert("RGB")
     elif oriented.mode in ("L", "LA", "P", "RGB", "RGBA"):
         converted = oriented
     else:
         has_alpha = oriented.mode in ("PA",) or "transparency" in oriented.info
         converted = oriented.convert("RGBA" if has_alpha else "RGB")
     ```
     Remember to close `oriented` (if `oriented is not original`) and `converted` (if `converted is not oriented`) cleanly in a `try ... finally` block so Pillow memory isn't leaked! Also save PNG with `optimize=True` if desired (test timing on 20 MP image first).
  3. **Clean up orphaned files on DB rollback (`campus_ops/files.py:34-36`):**
     After `doc = frappe.get_doc(...).insert(...)`, capture `file_path = doc.get_full_path()` and register:
     ```python
     def _cleanup_orphan():
         try:
             if file_path and os.path.isfile(file_path):
                 os.remove(file_path)
         except OSError:
             pass
     frappe.db.after_rollback.add(_cleanup_orphan)
     ```
     Confirm `file_path` is strictly inside `frappe.get_site_path("private", "files")` before calling `os.remove`.
  4. **Original-byte replay hash (resilient across Pillow/libwebp upgrades):**
     - Compute `original_sha256 = hashlib.sha256(raw_bytes).hexdigest()` in Django (`evidence.py`) before calling `sanitize_image()` (read in bounded chunks up to `MAX_BYTES + 1`, then rewind `file.seek(0)`).
     - Add a `Custom Field` on `File` (`custom_campus_original_sha256`, `Data`, read-only, hidden) via `campus_ops` setup fixture (zero upstream edits!).
     - Send `original_sha256` to `campus_ops.files.attach`, store it on the `File` doc, and compare it on replay (falling back to `content_hash` only for legacy pre-change rows lacking the field).
  5. **Tighten UUID regex (`campus_ops/files.py:16`):**
     Change `[0-9a-f-]{36}` to `[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}`.
- **Verify:**
  - Upload a 2–4 MB grayscale/palette PNG → returns `201` (no `413` inflation).
  - Attach a native non-`campus-` private file on a disposable ticket → all 5 Campus images still upload.
  - Force an exception after `File.insert()` → DB rolls back AND zero orphan file remains in `private/files/`.
  - Replay same `upload_id` + same bytes → `200` (`replayed: True`); changed bytes → `409 IDEMPOTENCY_CONFLICT`.

### P1-07 — Use proper UTC `Datetime` (or strict canonical check) on `Campus Publication`
- **Severity:** High
- **Files:** `frappe_extension/campus_ops/campus_ops/doctype/campus_publication/campus_publication.json` (lines 72–90), `frappe_extension/campus_ops/publications.py` (lines 24–33, 44–45, 63–70), `backend/publications/views.py`, `backend/core/errors.py` (lines 26–33)
- **Problem:** `expires_at` and `published_at` are `Data` (VARCHAR) compared lexicographically in SQL. Live `GET /api/publications/?kind=Notice` also returns a `report_fields` key on Notices (no private leak, sloppy contract). Archiving an already-archived item returns `STALE_REVISION`.
- **Step-by-step fix:**
  1. **Preferred fix:** Add a Frappe migration patch in `frappe_extension/campus_ops/patches/` (registered in `patches.txt`) that parses existing ISO-8601 strings to UTC naive `YYYY-MM-DD HH:MM:SS.ffffff`, then change `expires_at` and `published_at` to `fieldtype: "Datetime"` in `campus_publication.json` and update SQL comparisons to compare against UTC `now_datetime()`.
     - *(Lower-risk interim option before a migration: enforce canonical `datetime.strftime("%Y-%m-%dT%H:%M:%S.%f+00:00")` on every write in `publications.py` and reject any non-UTC string.)*
  2. In `backend/publications/views.py` (`Content` serializer + `safe_row`) and `campus_ops/publications.py:63-70`:
     - Reject non-empty `report_fields` on `Notice` writes (`400 INVALID_INPUT`).
     - Omit `report_fields` from `Notice` responses in `safe_row()` (include it only when `kind == "Report"`).
  3. Register `"INVALID_STATE": "This item cannot be modified in its current state."` in **`WorkflowConflict.messages` in `backend/core/errors.py:26-33`** *first* (otherwise `WorkflowConflict("INVALID_STATE")` raises `KeyError`!), then return `{"error": "INVALID_STATE"}` in `publications.py:44-45` when modifying/archiving an already-archived publication.
- **Verify:** Test expiry ordering across records created with/without microseconds; confirm `GET /api/publications/?kind=Notice` omits `report_fields`; confirm archiving an already-archived publication returns `409 INVALID_STATE`.

### P1-08 — Harden delegated Admin permissions & prevent `Admin`-group lockout
- **Severity:** High / Medium
- **Files:** `backend/accounts/admin.py` (lines 56–75), `backend/accounts/permissions.py` (lines 11–18), `backend/accounts/forms.py` (lines 7–11), `backend/config/urls.py` (lines 34–51)
- **Compliance note:** Enforces `docs/Campus_Helpdesk.md` §7 (*"Django `is_staff` controls Admin access. Only designated administrators receive it."*) and `AGENTS.md` (*"Campus Staff never implies Django `is_staff`."*).
- **Step-by-step fix:**
  1. **Protect `Admin`/`Support`/`is_superuser` accounts (`accounts/admin.py:62-65`):**
     ```python
     def has_change_permission(self, request, obj=None):
         if obj and not request.user.is_superuser:
             if obj.is_staff or obj.is_superuser or obj.groups.filter(name__in=("Admin", "Support")).exists():
                 return False
         return super().has_change_permission(request, obj)
     ```
     Also override `user_change_password` (inherited from `UserAdmin`) or verify it checks `has_change_permission(request, user)` so non-superusers cannot reset passwords of privileged/Support users.
  2. **Lock `CampusGroupAdmin` writes to superusers (`accounts/admin.py:73-75`):**
     ```python
     @admin.register(Group)
     class CampusGroupAdmin(GroupAdmin, ModelAdmin):
         def has_add_permission(self, request):
             return request.user.is_superuser
         def has_change_permission(self, request, obj=None):
             return request.user.is_superuser
         def has_delete_permission(self, request, obj=None):
             return request.user.is_superuser
     ```
  3. **Prevent `Admin` group + `is_staff=False` lockout:**
     In `CampusUserChangeForm.clean()` (in `accounts/admin.py`), if `"Admin"` is in `cleaned_data.get("groups")` and not `cleaned_data.get("is_staff")`, raise `ValidationError("Admin-group accounts must also have Staff status (is_staff) enabled so they can sign into /admin/.")`.
  4. **Check `is_active` inside helpers (`accounts/permissions.py:11-18`):**
     Guard both `uses_admin_workspace(user)` and `can_read_all(user)` with `if not user or not user.is_authenticated or not user.is_active: return False` so a deactivated account with a lingering session gets `401`/`403` inactive instead of `403 admin_workspace_required`.
- **Verify:** Create a disposable non-superuser `is_staff=True` user with `accounts.change_user` + `auth.change_group`: verify `403` editing a `Support` or `Admin` user or any `Group`, and verify saving `"Admin"` + `is_staff=False` fails validation.

### P1-09 — Complete readiness check (`core/health.py`) while keeping ALL endpoints authenticated
- **Severity:** High
- **Files:** `backend/core/health.py` (lines 9–16), `backend/core/errors.py`, `backend/config/urls.py` (lines 55, 87–93)
- **Compliance note:** `AGENTS.md` requires *"Authenticate every operation."* **Do NOT add an unauthenticated `/api/live/` endpoint.** Keep container healthchecks on `manage.py campus_readiness` (already used in `compose.staging.yaml`) and keep HTTP readiness authenticated!
- **Step-by-step fix:**
  1. Add two error classes in `backend/core/errors.py`:
     - `DatabaseUnavailable` (`status_code = 503`, `default_code = "DATABASE_UNAVAILABLE"`, `"Account database is temporarily unavailable."`).
     - `CacheUnavailable` (`status_code = 503`, `default_code = "CACHE_UNAVAILABLE"`, `"Rate-limit store is temporarily unavailable."`).
  2. In `backend/core/health.py`:
     - Catch `DatabaseError` on the `SELECT 1` probe and raise `DatabaseUnavailable()` instead of `FrappeUnavailable()`.
     - When `settings.RATE_LIMITS` and `config("CAMPUS_RATE_CACHE")` (Redis) are configured, execute a quick cache ping (`cache.get("__campus_health__")` or Redis client `.ping()`) and raise `CacheUnavailable()` on failure.
     - Keep the Frappe probe raising `FrappeUnavailable()`.
  3. Mount `health/` inside `admin_api_patterns` (`urls.py:87-93`) too — remove `"health/"` from the exclusion list so `/admin/api/health/` returns readiness for Admin (currently `404 "Ticket not found."`), while `/api/health/` stays authenticated for Student/Staff/Support.
- **Verify:** In disposable staging test, stop MariaDB → `503 DATABASE_UNAVAILABLE`; stop Redis → `503 CACHE_UNAVAILABLE`; stop Frappe → `503 FRAPPE_UNAVAILABLE`; Admin `GET /admin/api/health/` → `200 {"state":"ready"}`; anonymous `GET /api/health/` and `/admin/api/health/` → denied (`403`/`401`).

### P1-10 — Fix API catch-all 404/302 envelopes, `CSRF_FAILED` & error messages
- **Severity:** High / Low
- **Files:** `backend/config/urls.py`, `backend/core/errors.py`, `backend/core/http.py`, `backend/config/settings.py`
- **Verified live facts:**
  - `GET /api/nonexistent/` returns `404` JSON **`"Ticket not found."`** without `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `COOP`.
  - `GET /admin/api/nonexistent/`: **unauthenticated** returns **`302` HTML** to `/admin/login/?next=...`; **authenticated Admin** returns `404` JSON **`"Ticket not found."`**.
  - Signed-in `POST /api/tickets/` without CSRF returns generic `403` `"Sign in with an authorized account and refresh the page."`.
  - *(Note: `urls.py:106` regex `r"^admin/(?:support|tickets)(?:/.*)?$"` is **NOT** buggy — verified live `/admin/supportfoo` and `/admin/supportfoo/` both return `404` HTML.)*
- **Step-by-step fix:**
  1. In `backend/core/errors.py`:
     - Change `STATUS_ERRORS[404]` default message (`line 45`) from `"Ticket not found."` to `"Resource not found."`. (Ticket views pass `"Ticket not found."` explicitly where appropriate so foreign IDs stay uniform.)
     - Add `502`, `503`, `504` entries to `STATUS_ERRORS`:
       - `502: ("UPSTREAM_ERROR", "Upstream service returned an invalid response.")`
       - `503: ("SERVICE_UNAVAILABLE", "Service is temporarily unavailable. Try again shortly.")`
       - `504: ("UPSTREAM_TIMEOUT", "Upstream service took too long to respond.")`
     - Change line 78 so generic DRF `413` uses `REQUEST_TOO_LARGE` (`"This request exceeds the allowed size."`), while `ImageTooLarge` returns `IMAGE_TOO_LARGE` explicitly.
  2. Add terminal catch-all views in `backend/config/urls.py`:
     - `api_not_found(request, _unmatched="")` returning `error_response(request, 404, "NOT_FOUND", "Endpoint not found.")`.
     - Append `path("<path:_unmatched>", regular_api(api_not_found))` at the **end** of `api/` patterns.
     - Append `path("<path:_unmatched>", admin_api(api_not_found))` at the **end** of `admin/api/` patterns (above `path("admin/", admin.site.urls)`!) so **both** anonymous and authenticated requests to `/admin/api/*` receive JSON, never HTML `302`.
  3. Add a custom `CSRF_FAILURE_VIEW = "core.errors.csrf_failure"` in `settings.py`:
     - If `request.path_info.startswith(("/api/", "/admin/api/"))`, return `error_response(request, 403, "CSRF_FAILED", "Security token missing or expired. Refresh the page and try again.")`.
     - Otherwise delegate to Django's built-in `django.views.csrf.csrf_failure(request, reason=reason)`.
  4. Standardize unauthenticated `/admin/api/*` status code to match `/api/*` (`403` DRF `SessionAuthentication` default is consistent with `docs/Campus_Helpdesk.md:208`; update `docs/openapi.yaml` to match whatever single choice is kept).
  5. Remove redundant `never_cache(...)` calls inside `api_patterns` and `regular_api`/`admin_api` — let `ApiResponse` middleware (`add_never_cache_headers`) be the single source for all API responses (keep `@never_cache` on HTML auth views).
  6. Remove duplicate `admin.site.site_header`/`site_title` overrides in `urls.py:28-32` and keep them only inside `settings.py` `UNFOLD`.
- **Verify:**
  - `curl -i http://127.0.0.1:8080/api/nonexistent/` → `404` JSON `"Endpoint not found."` + `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `COOP`.
  - Unauthenticated and authenticated `curl -i .../admin/api/nonexistent/` → JSON (never `302` HTML).
  - Signed-in `POST /api/tickets/` without CSRF → `403 CSRF_FAILED`.
  - `/admin/supportfoo` still returns `404`.

### P1-11 — Ticket input validation, `location` escaping & workflow cleanup
- **Severity:** Medium / Low
- **Files:** `backend/tickets/views.py` (lines 28–43, 109–115, 203), `backend/tickets/serializers.py` (lines 34, 39, 45), `backend/tickets/workflow.py` (lines 51, 55), `backend/incidents/serializers.py`, `backend/incidents/views.py` (line 125), `frappe_extension/campus_ops/tickets.py` (lines 182–187)
- **Compliance note:** `docs/Campus_Helpdesk.md:217` requires: *"Treat input as plain text and escape before writing to rich text fields."* **Do NOT remove HTML escaping from `description`.** Only make `location` round-trip consistently.
- **Step-by-step fix:**
  1. In `backend/tickets/views.py:112`, HTML-escape `location` on create (`html.escape(data["location"], quote=False)` — matching `classification` in `incidents/views.py:423`, `description`, and `other_category`) so `unescape()` on read produces the exact original text and preserves the evidence fingerprint!
  2. Add a reusable `SingleLineText` field (subclassing `TextInput` in `tickets/serializers.py`) that rejects `\r` and `\n`, and apply it to `NewTicket.title`, `NewTicket.other_category`, `NewTicket.location`, `Classification.other_category`, `Classification.location`, `NewIncident.title`, and `Content.headline`.
  3. In `NewTicket.validate()` (`tickets/serializers.py:34`), compare `data["requester_email"].strip().lower() != account_email.strip().lower()`.
  4. In `TicketText` (`tickets/views.py:28-43`), emit a space or newline on `</li>`, `</td>`, `</tr>` end tags so HTML lists/tables don't smash adjacent words (`"OneTwo"`).
  5. In `backend/tickets/workflow.py:51-55`, fetch `FIELDS` once instead of calling `scoped_ticket()` twice when resolving (saves 1 Frappe HTTP round-trip).
  6. In `campus_ops/tickets.py:182-187`, validate `final_priority` parses via `json.loads(...)` as a `dict` (raise/return validation error if malformed).
- **Verify:** Create ticket with `location="Lab A &amp; B"` → detail and evidence fingerprint stay identical after round-trip; `POST` with `\n` in `location`, `headline`, or `NewIncident.title` → `400 INVALID_INPUT`.

### Phase 1 Exit Gate
Run on `CAMPUS_RUNTIME=runtime-fix-verify`:
- `.venv/bin/python -m unittest discover -s scripts -v`
- `.venv/bin/python scripts/m1/check_live.py`
- `CAMPUS_VERIFY_OUTAGE=1 .venv/bin/python scripts/m2/check_live.py` (forced rollback + outage)
- New checks for `P1-01` (retry + abort), `P1-02` (Support `follow_up_of` 404), `P1-04` (`"?!"` not `bulk_confirmation`), `P1-05` (resolved floors cleared), `P1-06` (grayscale PNG + 5-file cap + rollback cleanup), `P1-07` (`Notice` omits `report_fields` + archived `INVALID_STATE`), `P1-08` (delegated admin denial + lockout prevention), `P1-09` (DB/Redis/Frappe 503 codes), `P1-10` (404/CSRF JSON envelopes).

---

## Phase 2 (P2) — Algorithms, Performance & Database Indexing

### P2-01 — Optimize & tighten duplicate matching (preserving §11 rules)
- **Severity:** High / Medium / Low
- **Files:** `backend/incidents/matching.py` (line 95), `backend/incidents/policy.py`, `backend/incidents/views.py` (lines 31, 133, 136–154, 234, 250, 328, 385), `frappe_extension/campus_ops/incidents.py` (line 84)
- **Compliance note (§11):** `docs/Campus_Helpdesk.md:271` requires: *"Preserve error codes, negations and meaningful building names."* **Do NOT drop a generic English stop-word list into `TfidfVectorizer`**, because generic lists strip negations (`no`, `not`, `never`) and short meaningful words (`up`, `down`, `off`, `in`). If you later want filler-word suppression (`the`, `a`, `an`, `is`, `are`, `was`, `of`, `to`), version it as `match-v2`, document the explicit curated list, record approval in `docs/PROGRESS.md`, and re-evaluate `match_fixtures.json` without tuning thresholds on held-out pairs!
- **Step-by-step fix:**
  1. **Remove unnecessary 525+525 snapshot scans** on `create_incident`, `members`, and `reject` (`incidents/views.py:250, 328, 385`) — fetch only the specific ticket/incident IDs being acted upon.
  2. **Bound bigram matrix memory (`matching.py:95`):** add `max_features=10000, sublinear_tf=True` to `TfidfVectorizer` and re-run `scripts/m3/check_scoring.py` to confirm zero score regression on the `development` and `held_out` fixtures (keep `match-v1` only if fixture scores are unchanged; otherwise bump to `match-v2`!).
  3. **Fix `location_similarity` dash splitting (`matching.py:64`):** split on `-`/`–`/`—` consistently (`re.split(r"\s*[-–—,;/>\n]\s*", location)`) while checking campus building/room tokens (e.g., `"Block A-Lab 1"` vs `"Block A-Lab 2"` → `0.5` instead of `0.0`).
  4. **Fix `service_conflict` suppression (`incidents/views.py:133`):** preserve `service="ordinary"` explicitly instead of mapping it to `""` so conflicts against `live_exam` / `campus_identity` trigger `requires_individual_review=True`.
  5. **Improve Unicode tokenization (`matching.py:95`):** Python `re`'s `\w` splits combining marks (e.g., Devanagari matras). Extract tokens using `unicodedata.category(ch)[0] in ("L", "M", "N")` (preserving intra-token `-`/`.`) via a small pure-Python `tokenizer` callable passed to `TfidfVectorizer(token_pattern=None, tokenizer=...)` — zero new dependency needed!
  6. **Tie-break `review_history()` (`campus_ops/incidents.py:84`):** change `order_by="creation desc"` to `order_by="creation desc, name desc"`.
  7. **Push `GET /incidents/` filtering & pagination into Frappe SQL:** replace the 525-row in-memory Python filter (`incidents/views.py:136-154, 308-317`) with bounded SQL filters (`state`, `category`, `priority`, `assignee`, `LIMIT/OFFSET`), matching the dashboard queue pattern.
  8. **Clarify `truncated` vs `has_more` (`incidents/views.py:234`):** set `has_more = len(rows) > size` and reserve `truncated` strictly for when the underlying candidate snapshot hit `SNAPSHOT_LIMIT`.
  9. **Document `create_incident` breakdown source:** note clearly that initial member review breakdowns compare against the primary ticket (`records[0]`) and link to the created `incident.name`.
- **Verify:** `.venv/bin/python scripts/m3/check_scoring.py` passes (verify `development` P=1.00/R=1.00, `held_out` P=1.00/R=0.75, exact `87` worked example); verify `"Block A-Lab 1"` vs `"Block A-Lab 2"` gives `0.5`; verify Devanagari phrase stays intact per word; verify `create`/`reject` no longer issue 1,050-row reads.

### P2-02 — Close remaining Dynamic Priority edge cases
- **Severity:** Medium / Low
- **Files:** `backend/incidents/ticket_priority.py` (lines 82–86), `frappe_extension/campus_ops/incidents.py` (lines 278–281), `backend/incidents/views.py` (line 348)
- **Step-by-step fix:**
  1. In `ticket_priority.py:82-84`, fall back to `service_for(row["ticket_type"], row[SUBCATEGORY])` when `triage.get("service")` is unset so `service_conflict` is detected accurately.
  2. In `campus_ops/incidents.py:278-281`, check if `previous_override` was set and expired **before** checking whether `new_override` is empty — emit the `expired_override` audit record even when Support replaces an expired override directly with a new one.
  3. In `incidents/views.py:348`, compare `changes` against current values; if zero operational fields changed (e.g., payload is only `{"expected_revision": 1, "reason": "note"}`), treat as a `"refresh"` (or no-op `200`) rather than bumping `revision`.
  4. In `ticket_priority.py:85-86`, return `WorkflowConflict("INVALID_TRANSITION")` (409) instead of `STALE_REVISION` when someone attempts triage PATCH on an already-`Resolved` ticket.
- **Verify:** Extend `scripts/m3/check_live.py` and `scripts/supplement/check_workflow.py` to test all four edge cases against the disposable Frappe site.

### P2-03 — Optimize Dashboard SQL & add composite DB indexes via `campus_ops`
- **Severity:** High / Medium
- **Files:** `frappe_extension/campus_ops/dashboard.py` (lines 7–45, 67, 75, 85), `frappe_extension/campus_ops/install.py`, `backend/incidents/dashboard.py` (lines 35–67, 110–111)
- **Compliance note:** **Never edit upstream `HD Ticket` DocType JSON.** Add indexes strictly via supported Frappe DDL (`frappe.db.add_index`) inside `campus_ops/install.py` and verify `bench migrate` keeps them intact. **Avoid `CONVERT_TZ(...)` in MariaDB** (returns `NULL` if timezone tables aren't loaded in Debian/Alpine images).
- **Step-by-step fix:**
  1. **Collapse 7 activity queries (14 correlated subqueries) into 2 grouped queries** in `campus_ops/dashboard.py`:
     - Query 1: `SELECT DATE(creation) ... FROM \`tabHD Ticket\` WHERE creation >= %(min_start)s AND creation < %(max_end)s GROUP BY ...` (or bucket by shifted UTC range boundaries computed in Python by `activity_days()`).
     - Query 2: `SELECT DATE(occurred_at) ... FROM \`tabCampus Ticket Event\` WHERE to_status = 'Resolved' AND occurred_at >= %(min_start)s AND occurred_at < %(max_end)s GROUP BY ...`.
     - Map missing days to `0` in Python across the exact 7 IST day buckets returned by `activity_days()`.
  2. **Add idempotent composite indexes** in `campus_ops/install.py` using `frappe.db.add_index(doctype, fields, index_name=...)`:
     - `HD Ticket`: `["custom_campus_requester_uuid", "status", "creation"]`
     - `Campus Ticket Event`: `["to_status", "occurred_at"]`
     - `Campus Incident`: `["state", "detected_at"]`
     - `Campus Incident`: `["assignee_uuid"]`
     - `Campus Batch Item`: `["outcome"]`
     - `Campus Publication`: `["kind", "state", "pinned", "published_at"]`
  3. **DST / timezone safety (`campus_ops/dashboard.py:67, 75`):**
     - Store `detected_at` / `occurred_at` as canonical UTC `Datetime` columns and compute all IST day-start/day-end range strings in Python (matching `activity_days()` in `backend/incidents/dashboard.py:70-80`) rather than subtracting a single `now` offset or slicing `LEFT(..., 26)`.
  4. **Guard `refresh_page()` against `UPSTREAM_DEADLINE` (`backend/incidents/dashboard.py:35-67`):**
     - Check remaining deadline time before each item (`upstream_timeout()`); if `< 4s` remain, stop cleanly and return `{"refreshed": updated, "remaining": len(rows) - idx}`.
     - Batch-fetch `review_history` for the selected up-to-5 ticket IDs if adding a batch read helper is clean, otherwise keep loop bounded cleanly.
  5. **Guard `row["opened"]` and `row["evaluated_at"]` (`backend/incidents/dashboard.py:110-111`):**
     - Use a safe parser that handles `None`, already-offset timestamps, and naive datetimes (if `evaluated_at` is missing/unparseable/naive, set `stale = True`).
  6. **Clarify KPI wording:** in `Dashboard.jsx` and Admin Overview, add a concise caption under `Open tickets` / `In progress`: *"Counts all tickets (including incident members). Queue groups members by incident."*
- **Verify:** Run `EXPLAIN` on summary/queue/activity queries on a seeded 1,000+ ticket disposable DB; confirm activity drops from 7 SQL queries → 2 and composite indexes are selected; confirm `bench migrate` keeps custom indexes.

### Phase 2 Exit Gate
`check_scoring.py`, `m3/check_live.py`, `check_dashboard.py`, and `check_scale.py --interrupt` all pass on `runtime-fix-verify` with measured latency improvement.

---

## Phase 3 (P3) — Frontend UI, UX, Visual Polish & WCAG 2.2 AA

### P3-01 — Add React `ErrorBoundary` & stale lazy-chunk recovery
- **Severity:** High
- **Files:** `frontend/src/ErrorBoundary.jsx` (new), `frontend/src/main.jsx`, `frontend/src/App.jsx`
- **Step-by-step fix:**
  1. Create `frontend/src/ErrorBoundary.jsx` (plain JS/JSX class component):
     - Tracks `{ error: null, isChunkError: false }`.
     - In `getDerivedStateFromError(error)`, detect chunk mismatch via `/ChunkLoadError|Failed to fetch dynamically imported module|Importing a module script failed/i.test(error?.message || "")`.
     - Render a clean neutral light card inside `<main>`: heading `"Something went wrong"`, brief plain message (never raw stack traces or upstream payloads), `"Reload page"` primary button, and `"Go to home"` link.
     - For chunk errors, automatically trigger one `window.location.reload()` guarded by a `sessionStorage` flag (`campus-chunk-reload`) cleared on successful load — preventing infinite reload loops!
  2. Wrap `<App />` inside `main.jsx` AND wrap `<Suspense>` inside `Workspace` (`App.jsx:51`) so a route crash preserves the surrounding shell/navigation.
- **Verify:** Temporarily throw inside a route component and simulate a 404 lazy `.js` chunk in Playwright; confirm the friendly recovery card renders and reload works cleanly.

### P3-02 — Improve Support navigation while honoring the 4-link sidebar decision
- **Severity:** High
- **Files:** `frontend/src/App.jsx` (lines 172–178), `frontend/src/Dashboard.jsx` (lines 10–15, 58–59), `frontend/src/Tickets.jsx` (line 25), `frontend/tests/live.mjs` (lines 165–170)
- **Compliance note:** `docs/PROGRESS.md:419` records Ayush's explicit decision on 30 Dec 2026: *"Dashboard, Support Tickets, Publications, Review Queue and Incidents should all be removed from the regular sidebar (UI-01)."* **Do NOT restore those 5 links to the sidebar without Ayush reversing that decision and logging it in `docs/PROGRESS.md`.**
- **Step-by-step fix (Option B — preserves the 4-link sidebar):**
  1. Keep `<nav aria-label="Main navigation">` at the exact 4 requester links (`My tickets`, `Notices`, `Reports`, `Report an issue`) with Unfold icons.
  2. Inside the top of `/support/*` pages (`Dashboard.jsx`, `TicketReview.jsx`, `Incidents.jsx`, `Publications.jsx` when `editor=true`, and Support view of `TicketList.jsx`), render a shared compact horizontal `<SupportTabs />` bar (`Dashboard`, `All tickets`, `Review queue`, `Incidents`, `Publications`) with `aria-current="page"`.
  3. On `Dashboard.jsx`, keep metric links active AND always show a link to `/support/incidents` (not only when `failed_batches > 0`) plus `/support/publications`.
  4. For Support users visiting `/tickets`, `/notices`, `/reports`, or `/tickets/:id`, keep the header brand link pointing to `/support` (with clear `title`/`aria-label="Campus Helpdesk — Support dashboard"`).
  5. In `Tickets.jsx:25`, pass route state (`{ from: "/support/tickets" }`) or `?from=support` from `Dashboard.jsx` links so Support's `"Back"` link returns to `/support/tickets` instead of personal `/tickets`.
  6. *(Only if Ayush explicitly approves reversing `docs/PROGRESS.md:419`: instead add a separate `Support` section below the 4 requester links gated on `user.capabilities.read_all_tickets`, update `tests/live.mjs:165-170`, and record the deviation in `docs/PROGRESS.md`.)*
- **Verify:** As Support, visit `/support` → `Review queue` → `Incidents` → `Publications` → ticket detail → Back, all in 1 click each. As Student/Staff, zero Support tabs appear and the sidebar still has exactly 4 links.

### P3-03 — Prevent `window.focus` from wiping unsaved forms & tighten `api.js`
- **Severity:** High
- **Files:** `frontend/src/App.jsx` (lines 97–125), `frontend/src/api.js` (lines 20–24)
- **Step-by-step fix:**
  1. In `App.jsx:97-125`:
     - Store `lastCheckedRef = useRef(0)`. On `window.focus`, return immediately if `Date.now() - lastCheckedRef.current < 15_000`.
     - Create a fresh `AbortController` per focus check (cancel the prior in-flight one cleanly).
     - Inspect the response status/code in `catch`:
       - Call `setUser(null)` **only** when HTTP status is `401` OR (`403` and `error.code` is `UNAUTHENTICATED` / `INACTIVE_ACCOUNT`).
       - On network errors, timeouts, or `5xx`, keep the current `user` mounted and show a dismissible non-destructive banner: `"Unable to verify session right now. Keep this tab open and check your connection before submitting."`
  2. In `api.js:20-24`:
     - Normalize the URL check: `const isMe = /^\/?me\/?$/.test(error.config?.url || "");`
     - Emit `campus-session-check` only on `401` or on `403` with `code` in `["UNAUTHENTICATED", "INACTIVE_ACCOUNT"]` (never on `CSRF_FAILED` or role-level `FORBIDDEN`!).
- **Verify:** Type text and attach a file on `/tickets/new`; intercept `GET /api/me/` to return `503`; blur/focus the tab → draft and file stay intact! Return `401` → redirects cleanly to login.

### P3-04 — Fix `BatchWork` polling/reconcile & invalid-date crashes
- **Severity:** High
- **Files:** `frontend/src/dates.js` (new), `frontend/src/BatchWork.jsx` (lines 12–40, 60, 68), `frontend/src/Publications.jsx` (line 64), `frontend/src/Incidents.jsx` (lines 60, 63), `frontend/src/Triage.jsx` (line 23), `frontend/src/TicketList.jsx` (lines 9–11), `frontend/src/Tickets.jsx` (lines 10–12)
- **Step-by-step fix:**
  1. Create `frontend/src/dates.js`:
     ```js
     export function formatLocalDate(iso, fallback = "Unknown") {
       if (!iso) return fallback;
       const date = new Date(iso);
       return Number.isNaN(date.getTime()) ? fallback : date.toLocaleString();
     }

     export function toIsoOrNull(localValue) {
       if (!localValue) return null;
       const date = new Date(localValue);
       return Number.isNaN(date.getTime()) ? null : date.toISOString();
     }
     ```
  2. Replace duplicated `localDate()` in `TicketList.jsx` and `Tickets.jsx` with `formatLocalDate`, and replace `new Date(value).toISOString()` in `Publications.jsx:64`, `Incidents.jsx:60,63`, and `Triage.jsx:23` with `toIsoOrNull()` (returning an inline field error `"Enter a valid date and time."` instead of throwing `RangeError`).
  3. In `BatchWork.jsx`:
     - Replace one-shot polling with bounded exponential backoff on error (`2s → 4s → 8s → 15s` max), setting a `reconnecting` flag so last known counts stay visible with `"Reconnecting…"`.
     - Include `finished` cleanly in `useEffect` deps using a stable `refreshTrigger` counter instead of unstable `request.retry`.
     - Add `reconciling` state (`disabled={reconciling}`) on `Reconcile batch`, send an `Idempotency-Key` via `requestId.js`, check `mountedRef.current` before updating state, and visually emphasize `Reconcile batch` only when `counts.failed > 0` or polling stalled.
     - Wire the new `Retry item` and `Abort batch` controls from `P1-01` (with mandatory reason input and explicit confirmation).
     - Format `incident.completed_at` via `formatLocalDate()`.
     - Require opening or explicitly checking the affected member preview `<details>` before enabling Start/Resolve batch confirmation.
- **Verify:** Intercept one `GET /api/batches/<id>/` to return `503` → UI shows `"Reconnecting…"` and resumes to completion automatically. Submit invalid date strings → inline error, zero console exceptions.

### P3-05 — Fix all live-screenshot visual defects (keeping Django Unfold)
- **Severity:** Medium
- **Compliance note:** `AGENTS.md` locks in **Django Unfold** for `/admin/`. Only override Unfold's CSS color tokens — do **not** replace Unfold.
- **Files:** `frontend/src/styles.css`, `frontend/src/Badge.jsx`, `frontend/src/Dashboard.jsx`, `frontend/src/TicketList.jsx`, `frontend/src/TicketReview.jsx`, `frontend/src/BatchWork.jsx`, `frontend/src/Publications.jsx`, `frontend/src/Incidents.jsx`, `frontend/src/Triage.jsx`, `frontend/src/NewTicket.jsx`, `frontend/src/App.jsx`, `frontend/index.html`, `backend/config/admin.py`, `backend/templates/registration/base.html`, `backend/templates/registration/signup.html`, `backend/templates/admin/base_site.html`, `backend/accounts/static/accounts/overview.css`, `backend/accounts/static/accounts/overview.js`, `backend/accounts/static/accounts/admin-login.css`, `backend/accounts/static/accounts/unfold-theme.css`
- **Step-by-step fix (every item verified directly in rendered PNGs):**
  1. **Pagination vertical centering (`Dashboard` & Admin `Tickets`):** Add `items-center` to the pagination `<nav>` flex row so `Page 1` sits centered between `Previous` and `Next`.
  2. **Admin Overview chart (`overview.js`, `overview.css`):**
     - Render continuous full-width horizontal gridlines (remove per-column gaps).
     - Add Y-axis numeric labels (`0`, `Math.ceil(peak / 2)`, `peak`).
     - Render a `2px` baseline track on zero bars and readable value labels on non-zero bars (or compact accessible table toggle below the chart).
     - Make each bar group focusable (`tabIndex="0"` with `aria-label="Mon: 24 reported, 0 resolved"` and styled `:focus-visible` popover/tooltip) so touch and keyboard users can read values.
  3. **Remove Unfold purple leaks (`unfold-theme.css`, `admin-login.css`):**
     - Override Unfold's `--color-primary-*` variables to map to `--campus-accent` / neutral slate tokens so `"Manage accounts"`, `/admin/login/` heading, and `"← Return to site"` match the neutral/blue palette.
     - Style `"Campus roster"` and `"Manage accounts"` identically as clickable cards with subtle icon + hover background + chevron.
  4. **Activate `"Overview"` pill (`backend/config/admin.py:18-19`):**
     Pass `"admin_section": "overview"` inside `CampusAdminSite.index()`.
  5. **Card-list styling consistency (`TicketList`, `Dashboard`, `Incidents`, `ReviewQueue`, `Publications`/`Notices`):**
     Use clean non-underlined titles with underline-on-hover inside bordered `rounded-xl` cards (`divide-y divide-neutral-200`) across every list view.
  6. **Fix `Dashboard` filter bar wrapping:** Use a responsive grid (`grid-cols-2 md:grid-cols-3 xl:grid-cols-6 items-end gap-3`), label options `"All priorities"`, `"All categories"`, `"All statuses"`, and align `"Refresh priority"` cleanly to the end.
  7. **Fix `Incidents` filter bar layout:** Place the `State`, `Owner`, and `Priority` filter grid *below* the `<h1>Incidents</h1>` row (matching `My tickets` / `Support tickets`) instead of floating across one wide row with large empty gaps.
  8. **Fix `Publications.jsx:29-35`:**
     - Change line 29 `flex items-center gap-3` → `flex flex-wrap items-end gap-3` so `Create draft` aligns flush with the bottom of the `Kind` `<select>`.
     - Change line 33 `divide-y` → `divide-y divide-neutral-200` (fixes harsh solid black `<hr>` dividers caused by Tailwind v4 defaulting border color to `currentColor`!).
     - Ensure `Draft` badge shows a dot (step 10).
  9. **Fix `ReviewQueue` (`TicketReview.jsx`):** Add a short subtitle explaining why `In Progress` standalone tickets stay reviewable; show review state/candidate metadata when available on each row; add simple search/filter controls if helpful.
  10. **Fix 4 stacked checkboxes (`BatchWork.jsx:60`, `Publications.jsx:89,94`, `Triage.jsx:45`):**
      In `styles.css`, exempt checkboxes from full-width input rules:
      ```css
      input[type="checkbox"] {
        display: inline-block;
        width: 1.125rem;
        height: 1.125rem;
        min-height: 0;
        flex-shrink: 0;
      }
      ```
      And wrap each checkbox + label inside `<label className="flex items-center gap-2.5 min-h-[44px] cursor-pointer">`.
  11. **Complete `Badge.jsx` tone map & reuse:**
      Add tones + dots for `Outage` (urgent/red), `Announcement` (info/blue), `Draft` (attention/amber), `Archived` (neutral), and `Priority pending` (neutral). Replace duplicated badge markup at `TicketReview.jsx:150` with `<Badge />`.
  12. **Fix `/support/publications` `<title>` (`App.jsx:39-40`):**
      Replace the override so `/support/publications` with no `?kind=` shows `"Publications | Campus Helpdesk"`, `?kind=Report` shows `"Publications · Reports | Campus Helpdesk"`, and `?kind=Notice` shows `"Publications · Notices | Campus Helpdesk"`.
  13. **Fix `GET /favicon.ico` 404:**
      Add a small crisp SVG/ICO favicon under `backend/accounts/static/accounts/favicon.svg` (and copy/serve `/favicon.ico` or link `<link rel="icon" href="/static/accounts/favicon.svg" type="image/svg+xml" />` in `frontend/index.html`, `registration/base.html`, and `admin/base_site.html`).
  14. **Small UX & CSS token polish:**
      - On `NewTicket`, mark `Requester email` `readOnly` with subtle muted background + `"Matches your signed-in account"` caption.
      - On `signup.html`, constrain subtitle `max-w` / `text-wrap: balance` to eliminate orphan `"college."`.
      - On `Dashboard`, replace `"1 ticket(s) · Unknown reporter(s)"` with clean pluralization (`"1 ticket · Reporter count pending"`).
      - On `overview.js`, include timezone name on `as_of` (`"Checked at 3:04 AM IST"` or local TZ label).
      - Replace raw hex colors in `styles.css` (`.primary`, `.feedback[role="alert"]`, `.optional`) with `theme.css` variables; unify `admin-login.css` focus ring to `3px` matching `auth.css`/`styles.css`.
- **Verify:** Re-run Playwright screenshot audit at `1440 px` and `390 px` across all 16 screens and inspect every PNG visually; assert `0` console errors (including no favicon 404).

### P3-06 — Decouple fonts & scope CSS layers (portal vs `/admin/`)
- **Severity:** High
- **Files:** `frontend/src/main.jsx` (lines 11–14), `frontend/index.html`, `frontend/src/styles.css` (lines 1, 54, 67–70), `backend/templates/admin/workspace.html`
- **Step-by-step fix:**
  1. Move `<link rel="stylesheet" href="/static/accounts/theme.css" />` and icon font links out of `main.jsx` JSX into `frontend/index.html` (or add React 19 `precedence="default"`).
  2. Self-host `Inter` (`.woff2`) and `Material Symbols Outlined` (`.woff2`) under `backend/accounts/static/accounts/fonts/` (served cleanly by Django static & Caddy — zero coupling to Unfold's internal asset paths, and identical `Inter` typography across Student, Support, and Admin!).
  3. Wrap portal base rules inside `@layer base` and scope component selectors (`aside nav a`, `.primary`, `.secondary`, `.status`, `.feedback`, `.metric`) under `.campus-portal` / `.campus-workspace` so Tailwind v4 Preflight never collides with Unfold's stylesheet on `/admin/support/*`.
- **Verify:** `document.fonts` reports both `Inter` and `Material Symbols Outlined` loaded on Student, Support, and Admin pages with zero FOUC; inspect `/admin/accounts/user/` to confirm zero Unfold style regressions.

### P3-07 — WCAG 2.2 AA accessibility remediation
- **Severity:** Medium / Low
- **Files:** `backend/templates/admin/campus_layout.html`, `backend/templates/admin/index.html`, `backend/templates/admin/campus_login.html`, `backend/templates/admin/workspace.html`, `backend/accounts/static/accounts/theme.css`, `backend/accounts/static/accounts/overview.css`, `frontend/src/styles.css`, `frontend/src/Tickets.jsx`, `frontend/src/Incidents.jsx`, `frontend/src/TicketReview.jsx`, `frontend/src/Publications.jsx`, `frontend/src/BatchWork.jsx`, `frontend/src/Triage.jsx`, `frontend/src/Dashboard.jsx`
- **Step-by-step fix:**
  1. **One `<h1>` per page (including loading states):**
     - Demote Unfold header `"Welcome Campus Admin"` and `"Available shortcuts"` from `<h1>` to `<div>`/`<p>` and `<h2>` in admin template overrides.
     - Render the page's `<h1>` *above* `<RequestState />` in `Tickets.jsx:33`, `Incidents.jsx:173`, `TicketReview.jsx:121`, and `Publications.jsx:47`.
  2. **Landmarks & skip link order:**
     - Wrap content in `<main id="main-content">` on `/admin/` and `/admin/login/`.
     - Place `<a class="skip-link" href="#main-content">Skip to main content</a>` as the **very first focusable child** inside `<body>` on all templates (including `workspace.html` — move it out of `#root` so it precedes Unfold's header/nav in tab order!).
  3. **Label Unfold command input:** Add `aria-label="Search admin commands"` (or `<label class="sr-only">`) on Unfold's command/search `<input>`.
  4. **Fix contrast ratios:** In `theme.css` (and `overview.css` / `styles.css`), darken `--campus-muted` from `#737373` to **`#595959`**. Verified exact ratios:
     - `#ffffff` (white): `7.00:1` (PASS)
     - `#f7f7f7` (sidebar): `6.54:1` (PASS)
     - `#efefef` (hover): `6.09:1` (PASS)
     - `#edf4ff` (selected): `6.33:1` (PASS)
     - `#f8f8f9` (queue-hover): `6.60:1` (PASS)
  5. **Minimum target sizes (≥ 24×24 px AA, 44×44 px preferred):**
     - Add vertical padding (`py-1.5 inline-flex items-center min-h-[28px]`) to ticket title links on `/admin/support/tickets` and `/support`.
     - Add `className="secondary"` (`min-height: 44px`) to inline reload buttons (`BatchWork.jsx:62`, `Publications.jsx:100`, `Triage.jsx:49`).
     - Set `min-height: 44px` on `.overview-heading button` and `.overview-tools summary` in `overview.css`.
  6. **Semantics & live announcements:**
     - Add `<legend>` inside `Incidents.jsx:113` `<fieldset>`.
     - Wrap live timestamps (`Dashboard.jsx:58`, `BatchWork.jsx:38`) with `aria-live="polite"`.
     - Give `Publications.jsx:98` `Archive` its own explicit confirmation step (checkbox or native `<dialog>` confirmation modal) separate from the publish-review checkbox.
     - Add `onError` fallback state on image thumbnails (`Tickets.jsx:72-74`) and simplify `alt`/link text to avoid screen-reader repetition.
- **Verify:** Run `@axe-core/playwright` across Student, Support, and Admin screens → `0` serious/critical violations; complete one full keyboard-only Tab/Enter/Escape walkthrough per role.

### P3-08 — Fix React state, search, form, URL-encoding & CSRF edge bugs
- **Severity:** Medium / Low
- **Files:** `frontend/src/SearchField.jsx`, `frontend/src/Dashboard.jsx`, `frontend/src/TicketList.jsx`, `frontend/src/TicketReview.jsx`, `frontend/src/Publications.jsx`, `frontend/src/requests.js`, `frontend/src/NewTicket.jsx`, `frontend/src/Incidents.jsx`, `frontend/src/Triage.jsx`, `frontend/src/BatchWork.jsx`, `frontend/src/incidentForms.js`, `frontend/src/TicketWorkflow.jsx`, `frontend/src/App.jsx`, `frontend/src/api.js`, `backend/accounts/static/accounts/overview.js`, `backend/accounts/static/accounts/overview.css`
- **Compliance note:** On `NewTicket.jsx`, `sessionStorage` may hold **only** the pending `Idempotency-Key` UUID (`AGENTS.md`: no browser-only ticket persistence). **Never** store draft text or image bytes in `localStorage`/`sessionStorage`.
- **Step-by-step fix:**
  1. **`SearchField.jsx:8-12` debounce race:** Track `lastEmittedRef.current`; only reset `draft` from prop `value` when `value !== lastEmittedRef.current && document.activeElement !== inputRef.current`.
  2. **`Dashboard.jsx:69` `Incident ID`:** Reuse `<SearchField replace />` (300 ms debounce + `history.replaceState` semantics) instead of firing an API call and pushing history on every keystroke.
  3. **Safe pagination (`parsePage`):** Add a shared `parsePage(params)` helper:
     ```js
     export function parsePage(params) {
       const n = Number(params.get("page") || 1);
       return Number.isInteger(n) && n >= 1 ? n : 1;
     }
     ```
     Use it in `Dashboard`, `TicketList`, `TicketReview`, and `Publications`. Wrap `Dashboard.jsx:94-95` pagination in `<nav aria-label="Queue pagination">` and hide it when `page === 1 && !has_more`.
  4. **`useApi` stale-while-revalidate (`requests.js:4-19`):** Keep previous `result` visible during `refresh()`/`retry()` (only clear when the endpoint path itself changes) and return `refreshing: true`. Eliminates scroll reset, collapsed `<details>`, lost focus, and the `"Previous assignee"` flash in `Dashboard.jsx:88`.
  5. **`NewTicket.jsx` hardening:**
     - Scope `sessionStorage` key as `` `campus-submission:${user.uuid}:${followUpOf || "new"}` `` so a pending normal ticket never shows a recovery banner on a follow-up form.
     - Add `beforeunload` warning when the form is dirty or uploaded images failed.
     - On a definitive `400` validation error, clear the stale `recovery` banner so the user isn't blocked.
     - Report per-file skip reasons (`"photo.gif — only JPEG, PNG, or WebP allowed"`, `"big.png — exceeds 5 MB"`, `"extra.jpg — maximum 5 images"`).
     - Add visual drag-over border highlight on the upload dropzone, `AbortController` cleanup on unmount, Axios `onUploadProgress` percentage indicator, and `.focus()` on the partial upload failure alert.
     - Add character counters (`title.length / 140`, `description.length / 5000`) and `.trim()` checks in submit handlers across all forms (whitespace-only passes HTML `required`).
  6. **`TicketReview.jsx` stale selection & form key:**
     - Prune `selection`/`snapshots` whenever visible candidates refresh (or show a removable `"Selected candidates"` summary list so nothing hidden is submitted).
     - Include `revision`, `other_category`, and `modified_at` in `ClassificationForm`'s `key`.
  7. **Encode every dynamic path ID:** Wrap IDs with `encodeURIComponent(...)` in `Dashboard.jsx`, `Incidents.jsx`, `TicketReview.jsx`, `Triage.jsx`, `Publications.jsx`, and `BatchWork.jsx`.
  8. **Unmount safety & `overview.js`:** Add `mountedRef` guards before `navigate()`/`setState()` in `incidentForms.js:32`, `NewTicket.jsx:141`, and `TicketWorkflow.jsx:37`. Add `AbortController` + `Array.isArray()` checks in `overview.js`.
  9. **Fresh CSRF on portal Sign out (`App.jsx:181-184`):** Read `decodeURIComponent(csrfToken())` inside an `onSubmit` handler (or via Axios `POST /accounts/logout/`) at click time instead of capturing it once on render.
  10. **Empty states & 320 px grid:** Differentiate `"No tickets yet."` (+ `"Report an issue"` CTA) from `"No tickets match these filters."` (+ `"Clear filters"` button). Collapse metric grids to 1 column at `max-width: 340px` if needed. *(Note: `App.jsx:47` `groups` is already sorted server-side by `accounts/views.py:12`; sorting client-side too is optional defensive polish.)*
- **Verify:** Test fast typing in Search/`Incident ID`, `?page=abc`, invalid drag-and-drop files, tab-close `beforeunload`, Sign out after cookie rotation, and `320 px` rendering.

### Phase 3 Exit Gate
`npm run build --prefix frontend` passes, zero console errors across all 16 screens, axe-core clean, and refreshed desktop + mobile screenshots inspected visually.

---

## Phase 4 (P4) — API Security Hardening, Django Settings & OpenAPI 3.1

### P4-01 — Enforce body-size limits on chunked requests & per-path Caddy limits
- **Severity:** High
- **Files:** `backend/core/http.py` (lines 68–75), `backend/config/settings.py`, `backend/tickets/evidence.py` (lines 82–84), `deploy/Caddyfile` (lines 7–9)
- **Step-by-step fix:**
  1. Set explicit Django upload ceilings in `backend/config/settings.py`:
     ```python
     DATA_UPLOAD_MAX_MEMORY_SIZE = 262_144       # 256 KB
     FILE_UPLOAD_MAX_MEMORY_SIZE = 5_242_880     # 5 MB
     ```
  2. In `backend/core/http.py:68-75`:
     - When `is_api` and `request.method in ("POST", "PUT", "PATCH")`:
       - Keep the existing `CONTENT_LENGTH` check.
       - When `CONTENT_LENGTH` is absent (e.g., `Transfer-Encoding: chunked`), wrap `request._stream` in a tiny `_BoundedStream(stream, limit)` class that counts bytes read and raises a caught exception (converted cleanly to `error_response(request, 413)`), **or** reject chunked writes lacking `Content-Length` with `411 Length Required` when not behind a size-enforcing proxy.
  3. In `deploy/Caddyfile`, replace the single global `max_size 5308416` with per-path matchers:
     ```caddyfile
     @uploads path_regexp ^/(?:admin/)?api/tickets/[^/]+/files/$
     request_body @uploads {
         max_size 5308416
     }
     @non_uploads not path_regexp ^/(?:admin/)?api/tickets/[^/]+/files/$
     request_body @non_uploads {
         max_size 131072
     }
     ```
- **Verify:** Send a chunked `1 MB` POST to `/api/tickets/` and a `6 MB` multipart POST to `/api/tickets/<id>/files/` → both rejected with `413` (zero runaway temp spooling).

### P4-02 — Harden rate limiting, `X-Real-IP` trust & Redis isolation
- **Severity:** Medium
- **Files:** `backend/core/http.py` (lines 49–58, 81–96), `backend/config/settings.py` (lines 95–96), `deploy/Caddyfile`, `compose.staging.yaml`
- **Compliance note:** Adding a **dedicated capped Redis container** for Django throttling in **staging only** stays within *"Redis supports… caching"* (not an extra queue platform). Keep the single Redis container in the local reviewer demo stack (`compose.yaml`).
- **Step-by-step fix:**
  1. **Validate proxy peer before trusting `X-Real-IP` (`core/http.py:81-83`):**
     - Read optional `DJANGO_TRUSTED_PROXIES` (comma-separated CIDRs, e.g., Docker bridge subnet).
     - Only accept `HTTP_X_REAL_IP` if `REMOTE_ADDR` parses as an IP inside a trusted CIDR **and** `HTTP_X_REAL_IP.strip()` parses cleanly via `ipaddress.ip_address(...)`; otherwise fall back to `REMOTE_ADDR`.
  2. **Fix `cache.incr` TOCTOU race (`core/http.py:88`):**
     ```python
     try:
         count = 1 if cache.add(key, 1, timeout=61) else cache.incr(key)
     except ValueError:
         count = 1 if cache.add(key, 1, timeout=61) else cache.incr(key)
     ```
  3. **Tighten auth budget & add per-account login throttling:**
     - Lower `AUTH_FORMS` IP budget from `60/min` to `20/min` (plus sliding-window or Redis Lua counter if desired).
     - In `CampusLoginForm.clean()` / `Admin` login hook, track failed attempts per `sha256(email.lower()) + ip` (e.g., max 10 failures per 15 minutes → `429` / clear error message). Do not leak whether the email exists!
  4. **Move image downloads into `"resource"` (`core/http.py:54`):**
     Match `GET` requests containing `"/files/"` (e.g., `re.search(r"/tickets/[^/]+/files/(?:[^/]+/)?$", path)`) so image downloads share the `90/min` bucket rather than `600/min`.
  5. **Keep Redis safe:** In `compose.staging.yaml`, wire `CAMPUS_RATE_CACHE` to a **staging-only** `redis-rate` container (`--requirepass`, `--maxmemory 64mb`, `--maxmemory-policy volatile-ttl`) so an IP flood can never fill Frappe's `noeviction` queue Redis.
  6. Add `trusted_proxies` in `deploy/Caddyfile` only if deployed behind an external load balancer/CDN. Document single-IP budget sharing behind Vite proxy in demo mode.
- **Verify:** Unit tests for `ValueError` cache retry, spoofed `X-Real-IP` ignored from untrusted peer, image download returning `429` after 90/min, and per-account failed-login lockout.

### P4-03 — Fix middleware order, add Caddy headers & Alpine-safe CSP
- **Severity:** Medium
- **Files:** `backend/config/settings.py` (lines 40–50), `deploy/Caddyfile`
- **Step-by-step fix:**
  1. **Move `XFrameOptionsMiddleware` above `core.http.RequestLimits`** in `settings.py:40-50` so short-circuit `413`/`429`/`503` responses receive `X-Frame-Options: DENY`.
  2. **Add site-level baseline headers & compression in `deploy/Caddyfile`** (placed **outside** `handle` blocks so `/static/*` gets them too!):
     ```caddyfile
     encode zstd gzip
     header {
         -Server
         Strict-Transport-Security "max-age=31536000"
         X-Content-Type-Options "nosniff"
         X-Frame-Options "DENY"
         Referrer-Policy "same-origin"
         Permissions-Policy "camera=(), microphone=(), geolocation=()"
     }
     ```
  3. **Scoped CSP (Alpine.js guardrail!):**
     Live `/admin/` HTML uses **Alpine.js** (`x-data="theme('light')" x-bind="themeBindings" x-cloak`). A blind global `script-src 'self'` **will break Django Unfold's Admin UI**. Use two Caddy matchers:
     ```caddyfile
     @admin path /admin/* /admin
     header @admin Content-Security-Policy-Report-Only "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; frame-ancestors 'none'; base-uri 'self'"
     @portal not path /admin/* /admin
     header @portal Content-Security-Policy "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; frame-ancestors 'none'; base-uri 'self'"
     ```
     Test `/admin/` in `Report-Only` first; only enforce on `/admin/` after switching Unfold/Alpine to a CSP-safe build or explicitly scoping `'unsafe-eval'` to `@admin`.
- **Verify:** `curl -I` on `/`, `/static/campus/assets/...`, `/api/health/`, and a `429` response all emit `X-Frame-Options`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, CSP, and no `Server` header; Admin theme toggle & dropdowns continue working cleanly.

### P4-04 — Harden Django settings, auth forms, error pages & `FrappeClient`
- **Severity:** Medium / Low
- **Files:** `backend/config/settings.py`, `backend/config/urls.py`, `backend/core/browser.py`, `backend/core/http.py`, `backend/core/frappe_client.py`, `backend/accounts/enrollment.py`, `backend/accounts/models.py`, `backend/accounts/management/commands/import_campus_roster.py`, `backend/accounts/migrations/0004_fictional_departments.py`, `backend/templates/errors/` (new)
- **Compliance note:** Keep roster-gated Student/Staff signup only. Email OTP, password recovery, and institutional SSO remain **out of scope** for this assignment (document as future campus-pilot prerequisite only).
- **Step-by-step fix:**
  1. **`config()` empty strings (`settings.py:18-19`):**
     ```python
     def config(key, default=""):
         value = os.environ.get(key)
         if value is not None and value != "":
             return value
         return file_values.get(key) or default
     ```
  2. **Add optional `DJANGO_CSRF_TRUSTED_ORIGINS`**, DB timeouts/pooling (`CONN_MAX_AGE = 60`, `OPTIONS: {"charset": "utf8mb4", "connect_timeout": 5, "read_timeout": 20}`), and shorter session age (`SESSION_COOKIE_AGE = int(config("DJANGO_SESSION_AGE", "28800"))`, `8h`).
  3. **Add structured stdout `LOGGING`** dict emitting JSON/sanitized lines for `django.security`, `core.http`, `core.frappe_client`, failed logins, failed signups, `429`s, and `500`s with `request_id` (never passwords, cookies, CSRF tokens, or Frappe keys!).
  4. **Add branded error templates** under `backend/templates/errors/` and wire `handler400`, `handler403`, `handler404`, `handler500` in `config/urls.py` (keeping JSON envelopes on `/api/` and `/admin/api/`).
  5. **Small fixes:**
     - `core/browser.py:14`: `content_type="text/html; charset=utf-8"`.
     - `core/http.py:35`: lowercase comparison on `Content-Type` header.
     - `settings.py:26-31`: catch `AddressValueError` with clear message (optionally allow `::1`).
     - `accounts/enrollment.py:47-55`: run both custom complexity checks and Django `AUTH_PASSWORD_VALIDATORS` together (accept any non-alphanumeric symbol via `not ch.isalnum()`, not ASCII `string.punctuation` only).
     - `accounts/migrations/0004_fictional_departments.py:7`: pass `.using(schema_editor.connection.alias)`.
     - `accounts/models.py:72-74`: note `clean()` is called by forms; validate constraints in DB + `save()` only if needed.
     - `import_campus_roster.py:45-48`: emit a warning when a roster email already exists as a `User` (e.g., Support/Admin).
  6. **Harden `backend/core/frappe_client.py`:**
     - Cap JSON response size (`MAX_JSON_BYTES = 10 * 1024 * 1024`) using `stream=True` + bounded read before `json.loads()`.
     - Open credential file via `os.open(path, os.O_RDONLY | os.O_NOFOLLOW)` + `os.fstat(fd)` (`mode & 0o077 == 0`), strip whitespace/skip `#` comments, and cache by `(path, st_mtime_ns, st_size)`.
     - Reject URLs containing `base.password` as well as `base.username`.
     - Catch `(KeyError, TypeError, ValueError)` on upstream response shapes (`["active"]`, `["items"]`) and raise `FrappeUnavailable()` instead of `500`.
     - Log `(operation, status_code)` on non-200/201 responses (never log bodies or tokens!).
     - Pass the remaining `upstream_timeout()` on every `iter_content` read loop iteration so total wall time stays within `UPSTREAM_DEADLINE`.
- **Verify:** Offline unit tests for empty env var fallback, `FrappeClient` symlink rejection, `KeyError` → `503`, >10 MB JSON rejected, and structured login-failure log line containing zero secrets.

### P4-05 — Complete & synchronize `docs/openapi.yaml` (OpenAPI 3.1)
- **Severity:** High / Medium / Low
- **Files:** `docs/openapi.yaml`, `scripts/test_openapi_parity.py` (new)
- **Step-by-step fix:**
  1. Fix the 3 breaking mismatches verified live:
     - `GET /support/agents/`: change `type: object` → `type: array` of `{id, name}`.
     - `Error.error.fields`: change `type: object` → `oneOf: [{type: object}, {type: array, items: {type: string}}]`.
     - `TicketMutation`: add `event` (`revision`, `from_status`, `status`, `occurred_at`, `resolution_note`).
  2. Replace auto-generated YAML anchors (`&id001`..`&id020`) with clean `$ref: '#/components/schemas/...'` definitions.
  3. Type all **8** currently untyped mutating bodies (`NewIncident`, `UpdateIncident`, `TicketTriage`, `Reject`, `Membership`, `Classification`, `Change` create/update) and all **25** untyped 2xx responses — plus the new `P1-01` batch `retry-item` and `abort` endpoints and `P1-09` `/admin/api/health/`.
  4. Add exact constraints:
     - `StatusTransition.expected_revision`: `minimum: 1, maximum: 3`; note `resolution_note` is forbidden unless `status == "Resolved"`.
     - Batch `start`/`resolve`: document `(action == "resolve") == bool(resolution_note)`.
     - Query params: exact enums (`CATEGORIES`, `BANDS`, `state`, `sort`), `maxLength: 140`, `format: uuid`, `pattern: "^[A-Za-z0-9_-]{1,140}$"`.
     - `NewTicket`: single-line constraints, `maxLength: 254` on email matching session, `other_category` iff `Other`, `follow_up_of` owner + Resolved rules.
     - Path params: `pattern: "^[A-Za-z0-9_-]{1,140}$"`.
     - Add `405`, `500`, `operationId`, `tags`.
  5. Document `/admin/api/` differences explicitly:
     - Admin calling `/api/*` → `403 admin_workspace_required`.
     - `/admin/api/support/dashboard/` returns **`activity`** (7-day IST array; note `activity_days` is only the internal Frappe option key at `backend/incidents/dashboard.py:98`).
     - Note `GET /api/support/dashboard/` ignores query params (only `/support/queue/` accepts `sort`, `page`, filters).
  6. Add a small unittest (`scripts/test_openapi_parity.py`) verifying every route in `backend/config/urls.py` (`api_patterns` + `admin_api_patterns`) exists in `docs/openapi.yaml` with matching HTTP methods.
- **Verify:** `openapi-spec-validator docs/openapi.yaml` exits `0`, and `test_openapi_parity.py` passes.

### Phase 4 Exit Gate
`manage.py check --deploy` under staging env vars passes (only documented policy warnings, if any), `openapi-spec-validator` passes, and live `curl` verifies Caddy headers, CSP, `413` chunked reject, `429` bucket limits, and JSON error envelopes.

---

## Phase 5 (P5) — Infrastructure, Docker, Scripts, CI/CD & Release Gate

### P5-01 — Convert `backend/Dockerfile` to multi-stage & pin image digests
- **Severity:** Medium
- **Files:** `backend/Dockerfile`, `frontend/Dockerfile`, `compose.yaml`, `compose.staging.yaml`, `scripts/bench.Dockerfile`
- **Step-by-step fix:**
  1. Split `backend/Dockerfile` into:
     - `builder` stage (`python:3.14-slim-bookworm@sha256:...`): installs `build-essential`, `pkg-config`, `default-libmysqlclient-dev`, builds wheels (`pip wheel --wheel-dir /wheels -r ...`).
     - `demo` / `staging` runtime stages: install **only** `libmariadb3` (and `default-mysql-client` if needed), copy `/wheels`, run `pip install --no-index --find-links /wheels`, drop compilers/headers completely!
  2. Pin `@sha256:<digest>` on `mariadb:11.8`, `redis:7-alpine`, `node:22-bookworm-slim`, `python:3.14-slim-bookworm`, and `caddy:2.10-alpine` (matching `scripts/bench.Dockerfile`). Document the digest-update command in `README.md`.
  3. Pass explicit `ARG CAMPUS_UID=1000` / `GID=1000` in both `bench.Dockerfile` and `backend/Dockerfile`, and assert `/var/lib/campus-frappe` readability during `setup`.
- **Verify:** Build all targets; `docker run --rm <staging-img> which gcc` fails cleanly (no compiler in runtime image).

### P5-02 — Complete staging ops baseline in `compose.staging.yaml`
- **Severity:** High / Medium
- **Files:** `compose.staging.yaml`, `compose.yaml`, `backend/accounts/management/commands/seed_demo_accounts.py`, `scripts/supplement/backup_compose.sh` (new), `scripts/supplement/check_restore_compose.sh` (new)
- **Step-by-step fix:**
  1. Switch staging Gunicorn to `--worker-class gthread --workers 2 --threads 4 --timeout 30 --max-requests 1000 --max-requests-jitter 100` (prevents 2 slow uploads from starving the whole backend).
  2. Add `restart: unless-stopped`, sensible `deploy.resources.limits` (CPU/RAM), and `logging: { driver: json-file, options: { max-size: "10m", max-file: "5" } }` on all staging services.
  3. Add healthchecks for `edge` (Caddy TLS check), `worker` (Frappe worker/RQ heartbeat), and `scheduler` (lock/pid check).
  4. Configure Frappe's `redis` with `--requirepass` + `--maxmemory` + `noeviction` (required for job queues!). Add the **staging-only** `redis-rate` container (`--requirepass`, `--maxmemory 64mb`, `--maxmemory-policy volatile-ttl`) wired to `CAMPUS_RATE_CACHE` (keep `compose.yaml` single-Redis for the local demo!).
  5. Add a one-shot `migrate` service in `compose.staging.yaml` depending on `db: service_healthy`.
  6. Add `backup_compose.sh` (runs `bench backup --with-files` + Django `mysqldump --single-transaction` into an owner-only `0700` dir) and `check_restore_compose.sh` (isolated restore drill). Document RPO/RTO note and data-retention policy.
  7. In `seed_demo_accounts.py` / `compose.yaml`, print a prominent warning if `--simple-passwords` runs while `CAMPUS_BIND_IP != "127.0.0.1"`.
  8. Document that internal `http://web:8000` traffic is unencrypted (safe on single-host Docker bridge; requires TLS/mTLS if split across hosts).
- **Verify:** Bring up merged `compose.yaml` + `compose.staging.yaml` with a fresh disposable staging env file and DB; confirm every service reaches `healthy`, concurrent slow upload does not stall `/admin/api/health/`, and Compose backup/restore passes.

### P5-03 — Fix hardcoded test origins & script portability
- **Severity:** Medium / Low
- **Files:** `scripts/m1/check_live.py` (line 16), `scripts/m2/check_live.py` (lines 19, 170), `scripts/m3/check_live.py` (line 12), `scripts/supplement/check_scale.py` (lines 71–72), `scripts/m0/run.sh` (lines 179–181), `scripts/m0/prepare.sh`
- **Step-by-step fix:**
  1. Replace hardcoded `http://127.0.0.1:8080` in all 5 scripts with:
     ```python
     BASE = os.environ.get("CAMPUS_TEST_ORIGIN", "http://127.0.0.1:8080").rstrip("/")
     ```
     (Matching `scripts/supplement/live_http.py:8`.)
  2. Run `smoke.py` once on normal `scripts/m1/run.sh` startups (keep double-run only when running `scripts/m0/run.sh` standalone for M0 verification).
  3. Add an OS/arch guard at the top of `scripts/m0/prepare.sh` checking `Linux` + `x86_64` (Fedora 45) and printing a clear message directing macOS/Windows/ARM64 users to Docker Compose.
- **Verify:** Run live checks with `CAMPUS_TEST_ORIGIN` pointing at an alternate loopback/staging port without editing source.

### P5-04 — Expand CI/CD, linting, unit tests & Playwright E2E coverage
- **Severity:** Medium
- **Files:** `.github/workflows/checks.yml`, `frontend/package.json`, `frontend/eslint.config.js` (new), `frontend/tests/live.mjs`
- **Compliance note:** Keep JS/JSX only (no TypeScript!).
- **Step-by-step fix:**
  1. Add ESLint (`eslint`, `eslint-plugin-react-hooks`, `eslint-plugin-jsx-a11y`) + Vitest / React Testing Library in `frontend/` with focused unit tests for `dates.js`, `requestId.js`, `Badge.jsx`, `SearchField.jsx`, and `ErrorBoundary.jsx`.
  2. Expand `.github/workflows/checks.yml`:
     - `python backend/manage.py makemigrations --check --dry-run` *(works offline — no MariaDB container required in CI!)*
     - `python backend/manage.py check --deploy` with staging env vars
     - `bash -n scripts/**/*.sh scripts/*.sh` and `python -m compileall -q backend frappe_extension scripts`
     - `ruff check backend frappe_extension scripts`
     - `npm run lint && npm test && npm run build`
     - `pip-audit` and `npm audit --audit-level=high`
     - `docker compose config -q` + Buildx build check for `backend/Dockerfile` (`demo`, `staging`, `edge`) and `frontend/Dockerfile`
     - `openapi-spec-validator docs/openapi.yaml` + `scripts/test_openapi_parity.py`
  3. Expand `frontend/tests/live.mjs`:
     - Run at **both** desktop (`1440×900` / `1280×720`) and mobile (`390×844`) viewports, plus assert zero horizontal overflow at `320 px`.
     - Add `@axe-core/playwright` audit on core Student, Support, and Admin screens.
     - Add missing workflow assertions: `BatchWork` start/resolve + failure/abort recovery, duplicate review/reject/link/unlink, `ClassificationForm`, `Triage` override/expiry, `Incidents` filters, `Reports` draft→publish→archive→correction, `SearchField`/`?page=abc`, drag-and-drop & invalid-file rejection, portal 404, and keyboard-only Tab navigation.
- **Verify:** GitHub Actions passes green on the branch; `npm run test:browser --prefix frontend` passes across Chrome, Firefox, and WebKit profiles.

### P5-05 — Final Release Verification & Submission Gate
1. Run the full suite on `CAMPUS_RUNTIME=runtime-final-verify`: `m1/check_live.py`, `CAMPUS_VERIFY_OUTAGE=1 m2/check_live.py`, `m3/check_live.py`, `check_access.py`, `check_enrollment.py`, `check_workflow.py`, `check_publications.py`, `check_dashboard.py`, `check_recovery.py`, `check_scale.py --interrupt`.
2. Run `backup.sh` + `check_restore.sh` (and Compose equivalents).
3. Perform a **fresh `git clone`** from the pushed GitHub commit into an empty directory with zero local `.env`, `.venv`, or `node_modules`; follow only `README.md`, seed twice, and complete `T01–T05`.
4. Rehearse the 20-minute demo outline (`5 min` setup → `3 min` create/filter/resolve/history/reject → `3 min` React→Django→Frappe code trace → `4 min` 2 AI examples → `10 min` Q&A).
5. Confirm private GitHub repo reviewer access before deadline and submit via the official form link (Ayush's action).
6. Update `docs/PROGRESS.md` and `docs/LIVE_PROGRESS.md` with actual observed results only.

---

## Master Issue Traceability Checklist

- [x] **P0-01** Keep `.github/modernize/` and `.vscode/` local with explicit ignore rules (approved deviation)
- [x] **P0-02** Delete duplicate root `/CODEX_PROJECT_UPDATE.md`; `chmod 644 docs/CODEX_PROJECT_UPDATE.md`
- [x] **P0-03** Add 6 missing env vars to `.env.example`
- [x] **P0-04** Fix `README.md:171` `docker compose` & `--no-deps` note; structure `AI_USAGE.md` with 2 concise top examples (preserve all history verbatim)
- [x] **P0-05** Back up the existing demo, seed a separate clean demo site, and keep tests on the disposable runtime
- [x] **P0-06** Commit & push the reviewed baseline to `origin/main` and verify the clean clone
- [x] **P1-01** §14-compliant batch recovery (`retry-item` with `history_matches` + `abort` back to `In Progress`, never `Resolved` with failed members), traceback logging, reconcile lock, paginated failures, `after_commit` order, `override_data` `NULL`, default `"0"`
- [x] **P1-02** Enforce `parent.owner == payload.owner` on `follow_up_of` (Django + Frappe)
- [x] **P1-03** Make `"campus-api@example.com"` configurable via site config (`campus_api_user`)
- [x] **P1-04** §11-compliant missing-text guard (keep denominator formula intact; block `text is None` from `bulk_confirmation`, force `requires_individual_review=True`, rank real text higher)
- [x] **P1-05** Clear active priority floors prospectively on `Resolved` snapshots (single + batch)
- [x] **P1-06** Filter `campus-*` in 5-file cap, preserve PNG modes (no forced `RGBA`), rollback file cleanup, original-byte replay hash via `campus_ops` `Custom Field`, strict UUID regex, close `oriented` image
- [x] **P1-07** `Campus Publication` `Datetime` / strict UTC validation, `report_fields` Notice guard (request + response), `INVALID_STATE` registered in `WorkflowConflict.messages`
- [x] **P1-08** Protect `Admin`/`Support` & `is_superuser` in `CampusUserAdmin`, superuser-only `CampusGroupAdmin`, prevent `Admin`+`is_staff=False` lockout, check `is_active`
- [x] **P1-09** Add Redis ping & `DATABASE_UNAVAILABLE`/`CACHE_UNAVAILABLE` in `core/health.py`; mount `/admin/api/health/`; keep **all** endpoints authenticated (no `/api/live/`)
- [x] **P1-10** Fix `/api/nonexistent/` message/headers, `/admin/api/nonexistent/` unauth `302` HTML & auth `"Ticket not found."` → JSON, distinct `CSRF_FAILED` `403`, `STATUS_ERRORS` 404/413/502–504, triple `never_cache`, duplicate admin titles
- [x] **P1-11** Escape `location` consistently (keep `description` escaped), `SingleLineText` `\r`/`\n` checks, `account_email.lower()`, `TicketText` list/table spacing, remove double `scoped_ticket()`, validate `final_priority` JSON
- [x] **P2-01** Duplicate matching: remove unnecessary 525+525 fetches, `max_features`/`sublinear_tf` (preserve negations/error codes/building names — no blind generic stop-words), dash regex, `service="ordinary"` conflict, Unicode tokenizer, `review_history` tie-breaker, `GET /incidents/` SQL filtering, `truncated` semantics
- [x] **P2-02** Priority: derived `service_for()` check, `expired_override` audit on replace, no-op revision bump, `Resolved` triage PATCH `INVALID_TRANSITION`
- [x] **P2-03** Dashboard SQL: 2 grouped activity queries, 6 composite indexes via `campus_ops/install.py` `add_index`, UTC `Datetime` + Python range conversion (no `CONVERT_TZ`), `refresh_page` deadline guard, `opened` & `parse_datetime` guards, KPI label clarity
- [x] **P3-01** React `ErrorBoundary` + stale-chunk recovery
- [x] **P3-02** Support navigation preserving the 4-link sidebar decision (contextual `<SupportTabs />`, permanent links to Incidents/Publications, Support back button)
- [x] **P3-03** Stop `window.focus` from wiping drafts on transient errors; tighten `api.js` interceptor
- [x] **P3-04** `BatchWork` polling backoff, `reconcile` busy/idempotency/unmount/ISO formatting, wire `retry-item`/`abort`; `dates.js` invalid-date guards
- [x] **P3-05** Live screenshot fixes: `Page 1` alignment, Admin chart Y-axis/gridlines/a11y, Unfold purple overrides (keep Unfold), `Campus roster` card link, `overview` active pill, card-list consistency (`Notices`/`Publications`/`ReviewQueue`), filter bar layouts (`Dashboard` + `Incidents`), `Publications` `Create draft` `items-end`/`divide-neutral-200`/`Draft` dot, `ReviewQueue` metadata/filters, 4 stacked checkboxes, missing `Badge` tones, `/support/publications` `<title>`, favicon 404, `Signup` orphan word, read-only email hint, pluralization, CSS tokens/focus rings
- [x] **P3-06** Move `<link>` to `index.html`/React 19 `precedence`, self-host `Inter` + Material Symbols, scope CSS/Preflight in `/admin/`
- [x] **P3-07** WCAG 2.2 AA: single `<h1>` (incl. loading), `<main>` & skip link ordering, label Unfold search input, darken `--campus-muted` to `#595959`, min 24/44 px target sizes, `<fieldset><legend>`, `aria-live`, Archive confirmation dialog, image `onError`/alt polish
- [x] **P3-08** `SearchField` race, debounce `Incident ID`, `parsePage` + `<nav>` wrapper, `useApi` stale-while-revalidate, `NewTicket` UUID-only `sessionStorage` key/draft warning/400 reset/per-file errors/dropzone/focus/char counter/whitespace check, `TicketReview` stale selection + `ClassificationForm` key, `encodeURIComponent` on 6 files, unmount guards, fresh Sign out CSRF, empty-state CTAs, 320 px grid
- [x] **P4-01** Chunked body-size enforcement, `DATA_UPLOAD_MAX_MEMORY_SIZE`, Caddy per-path limits
- [x] **P4-02** `X-Real-IP` CIDR trust, `cache.incr` `ValueError` retry, tighter auth budget + per-account login throttling, image download `"resource"` bucket, staging-only dedicated `redis-rate` container
- [x] **P4-03** `XFrameOptionsMiddleware` above `RequestLimits`, Caddy site-level headers + `encode zstd gzip`, scoped CSP (Alpine.js `Report-Only` guardrail for `/admin/*`)
- [x] **P4-04** `config()` empty strings, `DJANGO_CSRF_TRUSTED_ORIGINS`, structured `LOGGING`, `CONN_MAX_AGE`/timeouts, session lifetime, custom error handlers, `charset=utf-8`, `SignupForm` validator order + Unicode symbols (no email OTP/SSO), case-insensitive `Content-Type`, `bind_ip` error/IPv6, migration `0004` `.using()`, `import_campus_roster` email warning, `FrappeClient` byte cap/`O_NOFOLLOW`/cache/`KeyError`→503/deadline clamp
- [x] **P4-05** Complete `docs/openapi.yaml` (`agents` array, `fields` list/object, `TicketMutation.event`, typed 8 bodies + 25 responses + new batch/health routes, constraints, `/admin/api/` `activity` key & ignored params, clean `$ref`s, `test_openapi_parity.py`)
- [x] **P5-01** Multi-stage `backend/Dockerfile`, pin image `@sha256` digests, explicit UID coupling
- [x] **P5-02** Staging `gthread`, `restart:`, limits, log rotation, healthchecks, `migrate` service, staging-only `redis-rate`, Compose backup/restore, `--simple-passwords` warning, internal TLS & retention docs
- [x] **P5-03** `CAMPUS_TEST_ORIGIN` in 5 hardcoded scripts, single `smoke.py` startup run, OS/arch guard in `prepare.sh`
- [x] **P5-04** ESLint + Vitest (JS/JSX only), expanded CI checks (offline `makemigrations`, `check --deploy`, `ruff`, `bash -n`, `compileall`, audits, Docker builds, OpenAPI parity), expanded `tests/live.mjs` (desktop + mobile, axe-core, missing workflows)
- [ ] **P5-05** Final full regression, backup/restore drill, fresh GitHub clone check, 20-min demo rehearsal, reviewer access, update `PROGRESS.md` & `LIVE_PROGRESS.md` *(regression, `axe-core`, Gunicorn `gthread` + `redis-rate`, and Compose restore drill passed; fresh GitHub clone after push, `Pillow 13.1.0` decision, full `compose.staging.yaml` `up`, 20-min recording/rehearsal, and reviewer submission remain)*
