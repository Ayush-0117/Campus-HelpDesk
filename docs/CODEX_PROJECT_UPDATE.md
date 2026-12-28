# Campus Helpdesk — incremental project update instructions for Codex

**Authoritative supplemental implementation brief for Ayush's existing internship assignment**  
Prepared: 28 December 2026 (IST)  
Suggested repository location: `docs/CODEX_PROJECT_UPDATE.md`  
Applies to the existing Campus Helpdesk project, irrespective of its current milestone.

## 0. Read this first: this is an update, not a new project

You (Codex) are being instructed to inspect, modify, complete and verify the **existing** Campus Helpdesk application. Do not create a new project, rename the application, invent a new release/version, reset the repository, replace working services, or restart implementation from scratch. The original `Campus_Helpdesk.md` / PDF remains the architectural baseline; this addendum makes the previously incomplete or insufficiently explicit features actionable. Existing functionality that already satisfies these requirements should be preserved and verified, not rewritten.

Ayush is a backend-oriented engineer building a Software Developer Internship Assignment 2026–27. He deliberately used AI-assisted research before implementation to reduce development uncertainty and keep the work dependency-ordered. He chose Django instead of FastAPI; React JavaScript instead of TypeScript; Axios for maintainable requests; manual classification rather than ML classification; and a single MariaDB server with separate logical databases. Duplicate complaint detection, dynamic priority, transaction safety and incident coordination must not be weakened to make the UI easier or the deadline shorter. A social feed and upvotes were considered and rejected because of free-riding, popularity bias and privacy concerns. Independent reports remain valuable.

### 0.1 Instruction precedence and scope

1. The assignment issuer's original brief is the highest project-level authority on required behavior. Use `docs/ASSIGNMENT.md` as the offline summary; check the original if a discrepancy matters. Original: https://docs.google.com/document/d/1Wx2sUH9kY9iD32wm2a5tHspoQs5Z6GMeWVdb6O8xIyk/edit
2. Read and honor applicable `AGENTS.md` (including nested instructions), `docs/Campus_Helpdesk.md`, `docs/BUILD.md`, `docs/PROGRESS.md`, `docs/RESEARCH_LOG.md`, `AI_USAGE.md`, README, and actual source/configuration. Paths may already differ; locate existing equivalents without making redundant files.
3. Treat the specific instructions below as an addendum that fills gaps and clarifies implementation. Preserve verified existing contracts where they satisfy the intent. Do not silently change an established design, API, dependency or data migration. If an actual conflict cannot be resolved without violating the brief or Ayush's decisions, record it and ask him to choose before making the conflicting change.
4. Login, email notifications, SLA configuration, public deployment and a separate PostgreSQL database are outside the assignment's requested scope according to the working summary. Login and the additional features here are Ayush's selected extensions, not issuer requirements or evidence that the issuer approved them. Preserve a simple reviewer-access path with seeded accounts. The original brief controls if an extension conflicts with it.
5. Do not add public registration, password recovery, email/SMS, chat, feeds, votes, advanced analytics, custom React WebSocket integration, gen-AI complaint analysis, Kubernetes, distributed deployment, separate cloud file storage, advanced SLA management or a separate PostgreSQL database. Do not create an extra analytics or notification dependency. Notices are in-app publications only.
6. The target remains three development days and one final documentation/demo day. The employer's one-week-from-receipt window and the proposed 20-minute recording are separate from this internal schedule. Do not assume a receipt date, remaining time, or that a video replaces live discussion. Confirm actual progress. If time is short, reduce UI polish and auxiliary automation, not baseline integrity/authorization or the two scoring algorithms. Report incomplete work honestly; ask before dropping a selected feature.

### 0.2 Required first action — audit, not blind implementation

Before any edit:

- Locate the project root, inspect working tree and current branch, `git status --short`, relevant diffs, existing docs, tests, package locks, environment configuration, running service health, installed Frappe metadata, migration history and seed data. Do not print credentials or a secret-bearing Compose rendering. Determine whether another Codex or IDE agent is actively editing; do not make conflicting concurrent changes.
- Read the original synopsis completely if not already in context. Audit the current code against **every requirement ID in §10**. Record status as VERIFIED, PARTIAL, MISSING, BLOCKED or UNVERIFIED, with source path and exact test evidence. Existing implementation without evidence is UNVERIFIED, not VERIFIED.
- Identify last genuinely completed milestone and any incomplete prerequisite. Establish a baseline regression run before changing working paths, when possible. Report environment blockers instead of substituting mock persistence.
- Produce a bounded incremental plan showing files to touch, schema/API compatibility, required tests, dependency order and likely risks. Record it in the existing progress log. Work in small reviewable steps; continue the current milestone if useful and incorporate the missing items in the earliest appropriate milestone.
- Preserve user edits, existing database records, persistent volumes, working functionality and actual test evidence. Never run destructive reset, delete/migrate data destructively, clean unrelated files, rotate secrets, force-push, publish, submit, or run system administration commands requiring user authorization without that authorization. Back up before schema changes. Never recreate an existing working app just to conform to a proposed folder name.
- Add a short reference to this addendum in the existing AGENTS.md so subsequent agents read it; do not replace the existing instructions. Update the existing BUILD and PROGRESS docs using their current milestone numbering. Do not create a parallel roadmap or versioned duplicate project.

## 1. Architecture and assignment invariants (regression requirements)

### 1.1 Service boundaries and data ownership

```mermaid
flowchart LR
    U["Student / Staff / Support browser"] -->|Axios, same origin| R["React JS / Vite :8080"]
    R -->|Proxy /api/, /accounts/, /admin/| D["Django + DRF :8081"]
    D -->|Accounts, groups, sessions| A[("MariaDB: Django logical database")]
    D -->|Private, narrow authenticated methods| F["Frappe + Helpdesk :8082"]
    F -->|HD Ticket, type, events, incident, publication, audit| B[("MariaDB: Frappe logical database")]
    F -->|Private evidence| S[("Persistent site files")]
    F -->|After commit enqueue| Q["Redis queue / cache"]
    Q --> W["Frappe worker"]
    W -->|Same transaction helper| B
```

- Browser ticket operations, status changes, review, files, incidents and publications go through explicit Django endpoints; do not expose Frappe credentials or arbitrary upstream APIs. Browser does not access a Frappe data endpoint directly.
- Django is the authentication/policy/orchestration boundary. Frappe Helpdesk is the normal backend and sole operational record for HD Tickets, history, incident membership, incident priority/metadata, notices/reports, private attachment links and audit/batch outcomes. Django uses a separate restricted MariaDB account for identity/session tables; no Django shadow storage of tickets, no direct Django SQL queries against Frappe tables, no SQLite fallback.
- Prefer existing supported framework operations plus the smallest custom Frappe app (baseline name campus_ops). Keep upstream apps unmodified. Cross-system references use stable UUIDs, not physical cross-database foreign keys. Frappe web and workers use the same code and site.
- Redis is for Frappe's existing cache/queue/realtime infrastructure and recoverable bulk jobs; it is not the durable source of tickets, history, duplicate decisions, scores or completion counters. Use polling via Django for progress. Do not add Celery, a separate Redis application queue or custom React sockets.
- React JavaScript/JSX, Vite, Tailwind, React Router, Axios. No project TypeScript source or replacement with another frontend framework. Use a shared Axios instance with relative base URL, CSRF handling, bounded timeouts, cancellation, explicit error translation and no unsafe automatic write retry. Keep account/role state in context and filters in URL.
- Preserve the exact assignment ticket lifecycle, a fully functional standalone ticket path, and the ability to demonstrate the real Frappe integration even with no incidents or publications.

### 1.2 Mandatory ticket behavior

- Validate title, nonblank description, permitted category and email in Python. Derive ownership from the session; expose account email read-only and validate syntax/equality server-side. Map selected category to actual HD Ticket Type. Create Open HD Ticket. List newest first by creation descending then stable ID descending, allow combined status/category filtering, show detail and persisted ordered history.
- Only allow Open → In Progress → Resolved. Reject skipped, reverse and repeated transitions (an identical replay of an already accepted operation returns the original result). Resolve requires trimmed nonblank resolution note. Configure the exact In Progress label in Helpdesk without deleting framework-required statuses; expose only the three allowed application states.
- Store initial creation event and each transition's actor UUID, sequence, status, UTC timestamp and note in Frappe. The ticket and event must commit atomically in one Frappe transaction. Lock ticket row; check operation ID for replay before rejecting an old revision; validate revision, permitted transition, membership/batch constraints and note; save via document path, increment revision, append event, persist replay result together. Roll back fully if any required write fails. Django transaction.atomic cannot atomically roll back a remote HTTP call. Do not implement separate status and history writes.
- Use stable operation IDs and DB uniqueness per ticket and event sequence. On an ambiguous response resolve using operation ID or reconcile committed result; never blindly repeat a write with a fresh ID. If external edits produce mismatch with history, detect, block conflicting changes and require reconciliation; never invent an event.
- Follow-up after Resolved creates a new Open ticket referencing the resolved parent and retaining original history; require owner/authorized access and validate the parent. No reopen or history rewriting.

```mermaid
stateDiagram-v2
    [*] --> Open: Valid create + first history event
    Open --> InProgress: Authorized start + event
    InProgress --> Resolved: Nonblank note + event
    Resolved --> [*]
```

The UI label for InProgress is exactly **In Progress**. A follow-up is a separate ticket, not a transition from Resolved to Open.

## 2. Accounts, authorization, and Django Admin completion

### 2.1 Roles and account management

| Capability | Student | Staff (campus) | Support | Administrator |
|---|---|---|---|---|
| Sign in/out; create own ticket; read own history/evidence | Yes | Yes | Yes | Yes |
| Read published notices/reports in permitted audience | Yes | Yes | Yes | Yes (all) |
| Read other requesters' tickets and private files | No | No | Yes | Yes |
| Classify, change status, review matches, manage incidents, adjust priority | No | No | Yes | Yes |
| Draft/review/publish/archive notices and incident reports | No | No | Yes | Yes |
| Manage system accounts, groups and account status | No | No | No | Yes |

Use groups and server-side capability checks, not a role string from React. Campus Staff is a requester group, not Django's is_staff flag. Reserve Django is_staff with model permissions for actual administrators; superuser only for authorized administration. Support is not synonymous with account administrator. Define policy for accounts with multiple groups explicitly (union of authorized capabilities; audience checks still apply). Maintain an immutable requester UUID, normalized unique email, optional department, active flag, and necessary Django account fields. Account deactivation preserves ticket/history ownership, denies access, and keeps historic assignee audit references; prevent assigning work to inactive/unauthorized users. Prefer deactivation over hard deletion. Do not swap an existing migrated user model blindly; plan additive migration or use existing equivalent stable identifier.

### 2.2 Session and security

```mermaid
sequenceDiagram
    actor User
    participant React
    participant Django
    participant Accounts as Django identity DB
    participant Frappe
    User->>React: Open login / protected route
    React->>Django: CSRF-protected login POST
    Django->>Accounts: Validate identity and active status
    Accounts-->>Django: Account, Groups, stable UUID
    Django-->>React: HttpOnly session + CSRF mechanism
    React->>Django: GET /api/me/
    Django-->>React: Safe profile and capabilities
    React->>Django: Ticket request (session, CSRF for writes)
    Django->>Django: Authorize role, ownership and input
    Django->>Frappe: Restricted private command
    Frappe-->>Django: Committed allowed fields
    Django-->>React: Sanitized response
```

- Reuse Django sessions, login/logout POST, standard CSRF protection (including login), HttpOnly session cookie, Secure cookies only when HTTPS is configured; no persistent browser token or Frappe credentials. Keep one browser origin through Vite proxy, including auth/admin/static routes as appropriate. Validate safe redirects. Clear protected client data on logout, expired session, role change, or forbidden navigation; maintain standard 401/403 behavior as already defined by the project.
- Apply authorization server-side before fetching/counting/paginating owned records, including detail, history, attachments/download, follow-up, score/internal endpoints and direct IDs. A guessed unauthorized ticket/file ID must not disclose existence (404); known prohibited operations 403. Inactive accounts denied. Use allowlisted serializers. Avoid leaking secrets or personal data in logs.
- User management through existing Django Admin only; avoid building a separate React account CRUD application. Use Django's built-in permission model, password hashing/reset-by-admin (not public password recovery), and login. Protect access to Admin with actual permissions.
- Admin usability: customize site_header, site_title and index_title; sensible user list_display (email, display name, department, active, role information), filters (active, groups, department), search (email, name), stable ordering, field grouping and read-only immutable requester ID. Optimize related role display with appropriate prefetch/select_related and avoid N+1. Use the existing user form/admin subclass so passwords are never displayed or stored in raw form. Keep role assignment restricted and confirm group permissions via tests.
- Admin URL stays at Django /admin/ (port 8081 on host) and may be linked through the approved same-origin proxy from React (port 8080) so the session is shared. Do not use an iframe or a separate frontend admin port/app. Only show the account administration link to authorized admin users. Add a safe link back to React. Keep original monochrome styling and native accessibility; no third-party Admin theme unless already approved.
- Seed fictional accounts for two students, staff, support and admin with instructions to set demo-only passwords securely; no real student data, fake claims or secret commits. Demonstrate the permissions matrix directly through API tests and live integration.

## 3. Explicit classification catalogue and workflow

### 3.1 Initial catalogue

Use a single source of truth for selectable categories, subcategory compatibility and affected service policy. The following are proposed initial seed defaults to reconcile with existing configuration. Do not rename/delete existing types or break old tickets; if data already exists, map stable IDs and preserve historical display values. If the live Frappe site lacks these HD Ticket Types, add idempotent configuration/fixtures rather than hard-coded browser lists. Avoid unnecessary schema or a separate catalogue application.

| Category key | Display / HD Ticket Type target | Allowed subcategories (examples to seed) |
|---|---|---|
| academic_systems | Academic Systems | Examination portal; LMS; Student portal; Other |
| network | Network | Wi-Fi; LAN; Internet connectivity; Other |
| authentication | Authentication | Login; Account access; Permissions; Other |
| software | Software | Installation; Application crash; Licensing; Other |
| laboratory_systems | Laboratory Systems | Lab applications; Shared services; Other |
| administrative_systems | Administrative Systems | Attendance; Fees; Staff portal; Other |
| other | Other | Other |

Use stable keys for subcategories too. Map category to the **actual existing native HD Ticket Type name/ID** and verify native metadata; maintain a consistent alias from the catalogue, not two competing lists. Where an existing project uses different names/keys, reconcile explicitly and keep API compatibility. Required fields remain title, description, category and requester email; subcategory is selected if supplied or defaults to Other for a valid category; location may be optional plain text or existing controlled field. Do not require more form fields merely to reduce matching ambiguity. The student/staff does not need to understand scoring.

### 3.2 Classification operations and integrity

- GET /api/categories/ returns active category keys/display names, mapped type IDs if appropriate, allowed subcategories. The ticket form loads it, resets invalid subcategory when category changes, and handles unavailable catalogue gracefully. Save selected values; don't rely on client validation. Unknown categories, invalid subtypes or inactive types reject with 400. Python validates mapping before Frappe write.
- Support may correct category, subcategory and location through the existing classification endpoint with expected revision and reason; audit actor, timestamp, old/new values and any service-policy change. Update Frappe fields/type transactionally. Do not rewrite status history or create a fake transition.
- If membership exists and reclassification conflicts with the incident service/category, flag for reviewer; require an explicit unlink/review to resolve contradictions, do not silently move or merge. During an active resolving batch, reject edits affecting the locked membership/revision or batch targets.
- Invalidate affected matching snapshots/rejections when meaningful evidence changes, including classification, and recompute the ticket's own priority + the incident if applicable through the same scoring service. Keep audit/event history.
- Seed catalogue twice without duplicate types. Test valid and invalid pairs, Other, changes, query filtering, unauthorized reclassification, old tickets after catalogue update, and direct Frappe representation.

## 4. Ticket creation, duplicates caused by retry, and private evidence

### 4.1 Reliable submission (not semantic matching)

```mermaid
sequenceDiagram
    actor Requester
    participant React
    participant Django
    participant Frappe
    participant DB as Frappe DB
    Requester->>React: Enter validated form + optional images
    React->>Django: POST /api/tickets/ with Idempotency-Key
    Django->>Django: Authenticate, validate, normalize, map type
    Django->>Frappe: Create command with requester UUID, key, digest
    Frappe->>DB: One transaction: ticket + creation event + replay key
    alt Identical committed retry
        DB-->>Frappe: Original ID and result
    else New accepted submission
        DB-->>Frappe: Committed Open ticket
    end
    Frappe-->>Django: ID / revision
    Django-->>React: 201 or replay 200
    React->>Django: Separate multipart uploads with stable upload IDs
    Django->>Frappe: Authorized private evidence
    Django-->>React: Per-file success / retry
```

- Reuse a submission UUID for exactly the same attempt, normalized stable payload digest (exclude attachments), DB uniqueness on requester UUID + key; same key+same payload returns original ID without new record; same key+different payload returns 409. Concurrent conflicts must roll back failed attempt and read winner in fresh transaction. A distinct submission key creates a distinct private ticket even if text duplicates an outage. UI disables accidental double clicks but DB is the real safeguard.
- Do not block ticket creation just because another ticket or campus notice exists. If matching is unavailable, keep the accepted ticket and show pending internally; never ask the user to wait to submit or submit a dummy ticket.
- If Frappe write status is ambiguous, keep form/key and reconcile before retry. Never create a fallback local ticket. Use explicit error response for unavailable backend and a safe retry action.

### 4.2 Image evidence

Allow optional image selection on creation screen, preview, removal, keyboard file input and drag/drop; maximum five files per ticket, 5 MiB per file, single-frame JPEG/PNG/WebP. Limit body, dimensions and decoded pixel count (baseline proposed max 20 megapixels), check file content not extension, reject malformed/animated formats and decompression bombs, re-encode and strip sensitive metadata. Keep these configurable server-side consistent with client. Warn against credentials or personal information in screenshots. Use native private Frappe File records/secure site storage. Never provide a direct public evidence URL or original raw Frappe resource response. Recheck owner/support permission, file belongs to ticket and file count under lock. Require bounded upload IDs per ticket so a lost response does not duplicate files. Recover orphan/failed file writes safely if framework byte storage and DB aren't one transaction. No new cloud storage.

Upload after ticket creation (per-file result). If a file fails, show confirmed ticket ID and Retry only that file with the same upload ID; do not recreate ticket. A completed upload may be streamed via Django only to owner/support/admin with safe headers and content type. Verify unauthorized guessed ticket/file combinations, limit violations, malformed image, attachment persistence after restart, successful retry and partial failure. File previews must not escape private route authorization.

## 5. Duplicate detection and human-controlled review

This is a core backend differentiator. Do not replace it with exact-title matching, a simplistic keyword heuristic, automatic merging, voting, a generative model, or a manual-only list. Use the existing TF-IDF/context algorithm, validate it independently, and preserve distinct complaints. The thresholds and feature weights are provisional engineering policy, not proven probabilities.

### 5.1 Candidate selection and reproducible ranking

- On an accepted ticket or meaningful change, make ranked matching available for support review. Use a deterministic paged snapshot of unresolved standalone tickets and active incidents (Open or In Progress). Prefer recent same service/category/location candidates; include cross-category text candidates to catch misclassification; evaluate all relevant active candidates in pages where feasible for the assignment. Never truncate silently in a way that hides candidate scope; record bounded scope when necessary. Exclude self, resolved incidents, resolving/frozen incidents, already-linked candidates where appropriate, and rejected unchanged pairs. Rank once per candidate incident, not a duplicate row per one of its members. Use the incident's verified service/title/description or deterministic representative context, reuse existing approach and document exact snapshot method. Preserve service conflict and missing-text indicators.
- Normalize Unicode and whitespace, lowercase, standardize Wi-Fi variants while preserving error codes, negations and meaningful location terms. Use scikit-learn TF-IDF word unigrams and bigrams on fixed candidate corpus, transform new query into same space, cosine similarity normalized 0–1. Empty vocabulary or absent text means no text evidence. Fit once per snapshot/query, not once per candidate; bound CPU/memory and do not build an unbounded pair matrix or unnecessarily call Frappe per candidate. Do not introduce external models, vector DBs or paid APIs.

| Signal | Weight | Definition |
|---|---:|---|
| Text | 0.50 | Cosine similarity of normalized title + description |
| Category | 0.15 | 1 same known normalized category; 0 different |
| Subcategory | 0.15 | 1 same known meaningful subtype; 0 different |
| Location | 0.10 | 1 same, 0.5 overlapping area, 0 conflicting |
| Time | 0.10 | max(0, 1 - hours apart / 24), latest relevant related activity; use UTC |

Score = 100 × sum(weight × value for available signals) / sum(available weights). Drop unknown optional evidence from both sums; never treat unavailable text/service evidence as confirmation. A known nonmatch is a 0, not omitted. If no usable evidence, mark manual review rather than dividing by zero. The example (0.86 cosine, same category/subcategory, overlapping location, 0.90 time) produces 87. Use unrounded values for thresholds.

- Score >= 85: strong suggestion, eligible for human-confirmed bulk review if no conflict or ambiguity.
- 65 <= score < 85: individual review.
- Score < 65: keep independent; manual search/link still available to authorized support.
- Missing text, conflicting service identity, or top candidates separated by less than five points require individual review, not automatic linking. Show top five sorted score descending then stable candidate ID, and provide manual search. Scores are similarity suggestions, not probability of matching or proof of same root cause.
- Store score components, availability flags, method/rule version, candidate snapshot/evidence fingerprint, evaluation time and human decision (confirm/reject with actor and reason; allow corrected decisions). Keep review decisions durable in Frappe; rejected unchanged pairs suppressed until meaningful evidence changes. Do not store sensitive or duplicative raw payloads in audit logs. On evaluator failure, show pending + manual search, preserve ticket, allow bounded retry.

```mermaid
flowchart TD
    A["Committed independent ticket"] --> B["Active candidate snapshot"]
    B --> C["Normalize and TF-IDF"]
    C --> D["Weighted context score + evidence flags"]
    D --> E{"Missing / conflicting / ambiguous?"}
    E -->|Yes| F["Individual support review"]
    E -->|No| G{"Score band"}
    G -->|"85+"| H["Strong suggestion: selectable group"]
    G -->|"65–under 85"| F
    G -->|"Under 65"| I["Independent; manual search available"]
    H --> J["Authorized human confirmation"]
    F --> J
    J -->|"Confirm"| K["Link ticket to one incident"]
    J -->|"Reject"| L["Save reason and suppress unchanged pair"]
    K --> M["Recompute unique reporter count and priority"]
```

### 5.2 Review workflow and special cases

- Support review queue includes unmatched tickets awaiting review, ranked suggestions, evidence breakdown, candidate ID/service, revision, location and relevant times. View private details only under authorized support access. Group several related standalone reports into an incident (name/service/owner); preview exact selected IDs and revision/conflicts, explicitly confirm. A same-text report from another user remains an independent ticket. One active incident per ticket at most.
- For a pre-existing active incident, select independent tickets, review the match, link in a Frappe transaction checking incident state, ticket state, membership/revision and actor. Use stable operation IDs. Lock in a consistent order; return explicit accepted/rejected per item for bulk review, never show all succeeded if partial. Resolve conflicts via reload and re-review. Do not link a ticket to two incidents or to a frozen/resolved incident and do not silently link automatically.
- Unlink with reason, preserve ticket status/history and original owner, recalculate both affected priority and confirmed unique reporter count. Keep independent status if previously In Progress; do not revert to Open. Record review/reassignment audit, invalidate candidates as appropriate.
- If one report spans two problems, retain original ticket and create a separately authorized report/follow-up as appropriate with a reference; do not silently generate data on behalf of a requester or split/merge without consent and valid ownership. Recurrent issue after resolution becomes a new independent ticket or linked follow-up; never reopen resolved ticket or auto-associate with a resolved incident.
- If matching unavailable, continue manual search. If candidates change after preview, reject stale commands (409) or clearly return per-item conflict results.
- Test labeled incident families with paraphrase, misclassified reports, different root cause with same symptom, negation, acronym, overlapping locations, old/resolved candidates, repeated reporter, ambiguity, and failure. Split development and held-out groups by incident family; compare precision, recall, top-five hit rate and counts on held-out data; do not tune on holdout or invent measurements. Score thresholds are not accuracy claims. Zero denominator = unavailable.
- Provide optional fictional 300-reporter fixture. Verify 300 independent reports can be represented and reviewed/linked to one incident while related and unrelated evidence remains distinct; record measured time/memory only if actually tested. Do not automatically classify all 300 merely because textual similarity is high.

## 6. Dynamic priority: complete standalone and incident behavior

This section explicitly fills the priority gap in the original synopsis. Use one deterministic pure Python scorer in Django, one versioned policy configuration, and one Frappe persistence contract. Do not maintain two different algorithms. All operational priority inputs, outputs, overrides and audit records belong in Frappe. The default values and queue tie-breaker below are proposed implementation clarifications; they implement the existing policy without changing the weights.

### 6.1 Exact policy from the synopsis

Inputs on a 0–100 scale:

| Component | Weight | Rule |
|---|---:|---|
| Severity S | 30% | Minor inconvenience 20; degraded 50; blocked 80; complete outage 100 |
| Criticality C | 25% | Ordinary app 30; shared lab 60; campus identity or live examination system 100 |
| Impact I | 25% | 100 × min(1, ln(1 + distinct reporters) / ln(301)) |
| Urgency U | 10% | Routine 20; deadline within a day 60; active exam/critical deadline 100 |
| Age A | 10% | min(100, max(0, elapsed open hours) / 48 × 100) |

Base score = 0.30S + 0.25C + 0.25I + 0.10U + 0.10A. Use natural logarithm, bounded input values, one UTC evaluation timestamp, unrounded comparisons and rounded display only. Impact is reported impact, not estimated total affected population. Count distinct immutable requester UUIDs from confirmed membership, not submissions, views, votes, files or arbitrary score. For a standalone ticket count 1 distinct requester; impact ~12.15 (not zero).

| Raw score band | Threshold |
|---|---|
| Urgent | >= 80 |
| High | >= 60 and < 80 |
| Medium | >= 35 and < 60 |
| Low | < 35 |

- Apply age floors to unresolved incidents and, as explicit standalone clarification, unresolved standalone tickets: at >= 48 hours minimum Medium and >= 96 hours minimum High.
- Critical floor: blocked live examination is Urgent even with one report. Apply critical floor last. Determine live-exam context from verified service policy and support-entered context, not only a word in a complaint.
- Manual override requires active support/admin, reason, actor, timestamp and finite future expiry; record old/new values and separate computed from effective band. The recommended policy is to preserve mandatory minimum age and critical floors even when an override attempts to lower them: override can never bypass the floor. Expired overrides ignored automatically at evaluation. Audit override create/change/clear and expiration when materialized; never mutate historical scores silently. If implemented override policy differs, reconcile explicitly before change.
- Original example: S=80, C=100, I for 12 distinct UUIDs ~44.94, U=100, A=0 gives raw ~70.24 (High), raised to Urgent because blocked live exam.
- An independent blocked live exam ticket with N=1 has I ~12.15, S=80, C=100, U=100, A=0 → raw ~62.04, effective Urgent. It must be visible as urgent **without** creating an incident.

### 6.2 Inputs, defaults, persistence and lifecycle

- Manual severity/urgency triage by authorized support from factual report context using fixed enumerations. Requesters supply category/subcategory and plain description, never a trusted priority or override. If existing implementation already defines defaults, preserve compatible defaults. Otherwise use provisional severity 20 and urgency 20 until reviewed, flag as untriaged, derive criticality from configured affected service mapping, do not imply a default is a verified assessment. Known critical services should be prominent on review. The category alone should not automatically classify every academic ticket as live exam or outage.
- Map catalogue/subcategories/affected service through one server policy: live examinations and campus identity can be 100, shared lab services 60, ordinary/unrecognized service 30 pending support correction. Other services can use existing policy entries/overrides, audited. Maintain service identity separately from category if needed; multiple categories may relate to the same service. Persist actual triage and verification context; do not use student/staff identity alone as priority weight.
- For standalone age use immutable ticket creation timestamp; for incident use a stable first confirmed detection/earliest relevant report reference as existing incident policy defines. Record chosen reference on creation and never reset age simply by reassignment, category change or adding a late report. If evidence justifies correcting incident reference, audit it. Unknown timestamps must be handled explicitly. Resolved records retain final score snapshot, are excluded from active queue and do not keep aging.
- Add or reconcile Frappe fields for ticket/incident priority inputs, score, raw/computed band, effective band, floor reasons, policy version, evaluated_at, triage state and override details. Reuse compatible native priority field only if its allowed values correspond to the four exact bands; map correctly and never let competing fields drift. Prefer custom campus_* fields or an existing compatible priority DocType; migrations additive, idempotent and backfilled without destroying historic records. Verify native field names. Django must not persist a competing authoritative score table.
- Calculation is pure Django code with a well-defined input snapshot, not a second Frappe implementation. Persist through a restricted Frappe command with expected ticket/incident revision and matching input snapshot/version. On concurrent change, re-read and recompute. If Frappe becomes unavailable show explicit stale/unavailable data and never report fabricated priority.
- When unlinked, standalone ticket's score and own triage/override apply. For linked tickets maintain own triage and local scoring, but display the active incident's effective priority and source in support views while linked. Do not persist duplicate authoritative incident score copies unnecessarily. If own evidence suggests greater severity/urgency, surface the discrepancy for support to review the incident's inputs or unlink; do not hide a critical independent report. When unlinking, recompute its standalone score immediately. Resolved ticket presentation may retain the latest effective score snapshot for audit. Do not change ticket state merely because priority changed. No score details exposed in requester response per baseline.
- Incident inputs: severity/urgency and service criticality are reviewed incident context, impact from distinct confirmed linked reporters (including already resolved member reports when relevant to confirmed incident history; exclude unlinked/duplicate UUIDs). Treat zero confirmed reporters as I=0 and flag empty incident for review. Preserve confirmed reporter counts for finalized reports; distinguish unique reporters from number of linked tickets. Do not double-count a follow-up from the same UUID.

### 6.3 Recalculation triggers and queue consistency

| Trigger | Required recalculation / action |
|---|---|
| New ticket | Calculate initial standalone priority or mark pending visibly if unavailable |
| Support triage/service/category update | Recalculate affected ticket; if linked, flag incident context review and recalculate incident when its inputs change |
| Confirm link/unlink/reassignment of membership | Recount distinct UUIDs, recompute affected incident and newly independent ticket; audit |
| Severity/urgency/criticality policy change | Recompute affected active items; audit version |
| Override create/change/remove/expiry | Recompute effective band and record explanation |
| Time/age threshold/queue refresh | Same scorer, same UTC evaluation; refresh stale active snapshots |
| Resolve | Freeze relevant final score/result, exclude from active work |

- Ensure eventual fresh ordering without computing every score on every browser request. Reuse queue refresh/service and optional existing scheduler; maintain evaluated_at and refresh stale active items in bounded pages. Explicit foreground refresh/polling (no new queue technology) may invoke authorized, idempotent recompute operation; ordinary reads are side-effect free or delegate bounded refresh by existing agreed mechanism. If stale while refreshing, show last evaluated time and stale/pending indicator. Reconcile failed post-commit score refresh without losing or rolling back accepted ticket/membership; never hide an item because score failed.
- Dashboards sort active work by effective band descending (Urgent, High, Medium, Low), then unrounded raw score descending, then oldest creation/detection time and stable ID ascending. Include pending/untriaged items explicitly rather than dropping them. Keep original newest-first ticket-list default to satisfy assignment; priority ordering is a separate explicit support queue/sort mode. Apply authorization and sorting before pagination. Never sort a single fetched page in UI and claim global priority. For mixed incident + independent queue, use one row per active incident and one row per unresolved standalone ticket, not 300 linked tickets crowding out other outages.
- Tests: formula worked examples, score thresholds exactly 35/60/80, age 48/96, one reporter, zero, 12 and 300 reporters, repeated reports by same UUID, >300 saturation, linked/unlinked recalculation, severity changes, unknown inputs, expired override, critical floor, stale revision and ties stable across pages. Verify persistence after reload and unauthorized writes rejected. Show explanation in support detail (input contributions, raw score, computed/effective bands, rule version, floor/override reason, evaluated time), not just a colored badge.

```mermaid
flowchart TD
    E["Create / triage / link / unlink / refresh"] --> V["Validated snapshot"]
    V --> N{"Entity"}
    N -->|"Standalone"| T["1 reporter; ticket age and triage"]
    N -->|"Incident"| I["Distinct confirmed UUIDs; incident age/triage"]
    T --> P["Same pure priority formula"]
    I --> P
    P --> B["Raw score and band"]
    B --> O["Eligible override"]
    O --> F["Enforce age and live-exam floors"]
    F --> S["Persist through Frappe with revision"]
    S --> Q["Global support queue and explanation"]
```

## 7. Incident management, collective resolution and recoverable Redis processing

### 7.1 Ownership and state management

Each incident records stable ID, title, private description, affected service/category/location, state, revision, assignee UUID, assigner UUID/time, detection/verified restoration/completion times, scoring details, distinct reporter count, and relevant audit events. Use native DocType links or existing campus model. One incident may have many private tickets; one ticket only one active incident. Do not erase membership history. Support confirms candidate links and chooses an active authorized support agent. Reassignment requires revision, reason, actor and time, does not reset age or change status.

```mermaid
stateDiagram-v2
    [*] --> Open
    Open --> InProgress: Assign and start
    InProgress --> Resolving: Preflight, freeze membership and durable batch
    Resolving --> Resolving: Resume / reconcile incomplete or failed items
    Resolving --> Resolved: All eligible items succeeded; finalize once
    Resolved --> [*]
```

Incidents may internally use Resolving; ticket states remain strictly Open, In Progress, Resolved. Do not expose an internal Resolving label as a ticket status. No membership changes while resolving. New reports during freeze remain independent and can be reviewed for follow-up/new incident if issue persists. The finalization condition is durable evidence, not a Redis job completion flag.

### 7.2 Start, resolve and retries

- Individual operation: support may start/resolve a standalone ticket using ordinary status transition method. Linked tickets use the same method subject to incident/batch constraints; no bypass through native direct edits. Starting an incident transitions linked Open tickets to In Progress through ordinary helper; for 300 reports use durable start batch as needed. Late confirmed membership of active In Progress incident must also bring newly linked Open ticket to In Progress via same validated transition, with recoverable execution if async; do not claim transition complete until committed.
- Before resolving: require nonblank shared user-facing note (sanitized; do not copy internal private notes), valid revision, authorized agent, preview member count and exact eligible/blocked/already-resolved records. Every eligible member must be In Progress. Finish start work first for Open tickets; already resolved tickets aren't rewritten.
- Lock incident/membership with consistent lock order, check expected revisions and one active batch, snapshot immutable batch items with ticket ID, expected revision, stable operation ID, target and resolution context. Persist batch in Frappe and set Resolving in same transaction. Enqueue only after commit. Return 202 + durable batch ID; retry with same command key retrieves original result. Queue/cache loss cannot cause loss of batch intent.
- Use Frappe workers with site's actual Redis queues. Apply one recoverable per-ticket unit of work (existing worker batching/chunking is fine if each item's commit remains independent). Lock and recheck ticket/incident membership/revision and operation ID; atomically save state, history, replay result and item success. On exception roll back partial mutation; record safe failure/attempt state separately after rollback. Do not swallow errors and mark success.
- Durable results pending, in-progress/running if tracked, failed, completed/succeeded; totals derived from persisted items, not Redis counters. Work item unique per batch and ticket; stable operation ID; same item replay no duplicate history. Retry transient failures with bounded backoff and same IDs. For stale/invalid membership or revision, show explicit blocker; support resolves through authorized workflow, never force an illegal transition. Keep batch visible and membership frozen until valid completion/recovery; don't falsely mark incident resolved.
- Reconcile command/endpoint identifies committed pending or retryable items after enqueue failure/crash, resumes safely; check operation records before assuming failure. One finalizer locks batch+incident, verifies all required outcomes and final state, sets completion/restored timestamps only when verified; no duplicates on replay. If canceled/irreparable operation is encountered, report and require review rather than invent a new status contrary to selected policy.
- Example: 185 of 300 items succeeded before worker stopped; restart detects 115 outstanding; committed events remain exactly once. Demonstrate on disposable fixture. If limited hardware/time, run smaller interruption test first and separately report whether 300-case was actually run. Poll progress through Django; stop on navigation/completion; display last checked time and Retry only if permitted.

```mermaid
sequenceDiagram
    actor Support
    participant Django
    participant Frappe
    participant DB as Frappe DB
    participant Redis
    participant Worker
    Support->>Django: Resolve incident + note + key + revision
    Django->>Frappe: Authorized resolution command
    Frappe->>DB: Lock, snapshot durable items, set Resolving, commit
    Frappe->>Redis: Enqueue after commit
    Frappe-->>Django: 202 + batch ID
    Redis->>Worker: Work ID
    Worker->>DB: Per-ticket transaction: status + event + success
    Support->>Django: Poll progress / retry when needed
    Django->>Frappe: Get durable item totals
    Worker->>DB: Verify all required outcomes; finalize once
```

## 8. Notices and resolved incident reports

Keep one shared publication schema with kind Notice or Report, ID, title/body, audience, optional department + incident, notice type, draft/published/archived state, pin, optional expiry, author/publisher UUID, published/updated timestamp, revision and audit trail. Use existing compatible Frappe schema rather than separate overlapping models.

### 8.1 Notice workflow

Support creates draft, selects one of announcement, outage, maintenance, investigation update, restoration update, urgent alert; title, user-facing content, audience (All / Students / Staff / specific department), optional linked incident, pin, optional expiry. Review preview, explicitly publish, correct with audit, archive. A notice may be independent or published during an active incident. Require title and body, valid audience, valid department if department-only, expiry after publication; server determines membership. Hide drafts, expired and archived posts from readers. Unknown department must not pass department visibility. Pinned active notices first, then published_at desc and stable ID. No email/SMS and no upvote/comments. Students/staff remain free to file own complaints despite notices.

### 8.2 Resolved incident report

Support drafts a report tied to a genuinely Resolved incident, can prefill **safe verified facts** (service, location, confirmed unique reporter count, verified times), and reviews before publish. Report requires resolved incident at publish time, not simply an enqueued batch or marked recovered. Template: user-facing issue summary, affected service/areas, unique reported impact, verified start/restoration times (unknown explicitly if not verified; first complaint time is not necessarily outage start), confirmed root cause or unknown, resolution actions, preventive steps/follow-up advice. No automatic publication of resolution notes, screenshots, requester identities/emails, raw complaint text, agent-only findings, credentials, logs or private evidence. No AI-generated root cause. Use allowlisted public fields and escaped text. Corrections require audit and updated timestamp; preserve internal history.

### 8.3 UI and validation

Requester routes /notices and /reports list and detail safe audience-specific publications; clear empty/loading/error states and relevant times in IST or user locale while DB stays UTC. Support /support/publications shows drafts, audience controls, kind, optional incident, preview, explicit Publish and Archive, edit/correction confirmation and revision conflict handling. Test draft/expired/archived visibility, audience/department differences, unauthorized mutation, report publish before resolved rejected, preview/reload, and safe public output. Support/authorized admin may inspect draft via separate controlled path, never reveal drafts through requester feed.

## 9. Frontend completion: complete navigation and operational dashboard

Do not recreate existing proprietary UI. Use an original monochrome light design inspired by clean conversational-app principles: white canvas #FFFFFF, soft sidebar #F7F7F7, hover #EFEFEF, divider #E4E4E4, text #171717 and secondary #595959; dark primary button with white text, outline secondary actions, status labels plus symbols (never color alone). Preserve existing compatible styling and reusable components. Use system sans, clear readable hierarchy, max content around 1180px, forms around 720px, spacing scale 4/8/12/16/24/32px, responsive sidebar (collapse below ~900px, stack fields/cards below ~640px), keyboard navigation and visible focus, target size around 44px, quick 150–200ms transitions with reduced-motion support. Avoid decorative filler and complex charts. No requirement to replicate ChatGPT.

### 9.1 Navigation map

```mermaid
flowchart TD
    L["Login"] --> R["Requester shell: Student / Staff"]
    L --> S["Support shell"]
    L --> A["Admin capabilities"]
    R --> New["Report issue"]
    R --> My["My tickets → Ticket detail + history"]
    My --> Follow["Create follow-up"]
    R --> Notice["Notices → Notice detail"]
    R --> Report["Reports → Report detail"]
    S --> Dash["Support dashboard / priority queue"]
    S --> Tickets["All tickets → Ticket detail / classification"]
    S --> Review["Duplicates / Review queue"]
    S --> Inc["Incidents → Detail / Members / Batch progress"]
    S --> Pub["Publications → Draft / Preview / Publish / Archive"]
    A --> Admin["Django Admin / accounts and groups"]
    A --> S
```

Every route requires proper server authorization, not UI-only guards. Use actual existing navigation rather than competing shells. Default requester route /tickets; support /support (or existing /support/dashboard); authorized administrators can access operational workspace and /admin/. Support and admin may act as requesters for their own tickets with clear navigation. Provide sign-out and account identity. Avoid dead-end pages or links that go nowhere.

### 9.2 Required screens and behaviors

| Screen / proposed route | Information and actions |
|---|---|
| Login /accounts/login/ or existing React-connected entry | Django-backed CSRF-safe login, error, appropriate redirect |
| Report /tickets/new | Title, description, category/subcategory dependent selection, optional location, read-only account email, optional image picker, submit/load/error/confirmed ticket ID and per-file retries |
| My tickets /tickets | Own items only, newest first, search, combined category/status filters, pagination and detail link |
| Ticket detail /tickets/{id} | Current exact status, history oldest to newest, note, evidence previews, category, follow-up only if resolved; no internal matching/score |
| Notices /notices | Audience-scoped active published notices, pin ordering, detail, empty/failure state |
| Reports /reports | Audience-scoped published resolved-incident reports, detail, follow-up instructions |
| Support dashboard /support | Live operational counts and prioritized work queue (below), quick links to all tickets, review, incidents, publications |
| Support tickets /support/tickets | All authorized tickets, default newest first, filters status/category/incident/priority, explicit priority sort, owner/created/status/type, detail |
| Support ticket detail | Private evidence, timeline, current effective score + explanation, classify, triage, Start/Resolve as allowed, incident/duplicate review link, stale conflict prompt |
| Duplicates /support/review | Ranked candidates, top five, component scores, ambiguity flags, manual search, multi-select and preview, confirm/reject/unlink with reasons, pending matching state |
| Incidents /support/incidents | List by state/owner/priority; create from reviewed tickets; details show incident owner, priority reasoning, distinct reporters, member history, assignment and start/resolve |
| Incident detail /support/incidents/{id} | Member links, impact, assignment, priority override, eligible/blocked preview, resolution note, progress counts and safe retry/reconcile, create notice/report links |
| Publications /support/publications | Draft list/editor, preview, audience, expiry, pin, publish/correct/archive, report incident link |
| Django Admin /admin/ | Existing authorized Admin users/groups/deactivation; customized for clarity; no replica in React |

### 9.3 Dashboard — implement basic real operational summary, not advanced analytics

Proposed wireframe (use real data, never hard-code the sample numbers):

```text
+----------------------+---------------------------------------------+
| Campus Helpdesk      | Support dashboard        Refresh  Profile |
| Dashboard            | [Open tickets]     [Active incidents]      |
| Tickets              | [Pending reviews]  [Resolved today]        |
| Duplicate review     |                                             |
| Incidents            | Priority work queue                         |
| Publications         | [Search] [Priority] [Category] [Owner]      |
| (Admin if permitted) | Title / Type / Priority / Reporters / Owner |
|                      | Exam portal       Incident  Urgent   ...    |
| Sign out             | Login failure     Ticket    High     ...    |
|                      | ...                    [Prev] [Next]        |
+----------------------+---------------------------------------------+
```

- Open tickets = number of HD Tickets with exact Open status (distinct tickets, including linked). Active incidents = incident states Open, In Progress or Resolving. Pending reviews = distinct independent unresolved tickets with actionable unreviewed suggestions (including manual/pending ambiguity if flagged), not number of suggestion pairs; separately identify scoring unavailable/pending if needed. Resolved today = distinct tickets whose successful Resolved event falls inside today's displayed local timezone interval (define Asia/Kolkata for demo, convert to UTC bounds). All are support-authorized current counts, not seeded constants. Show definitions with useful label/tooltip, not extra filler. Show separate failed/stalled work alert when needed; no advanced historical analytics.
- Priority work queue combines one active incident per row and unresolved standalone tickets per row. Include ID/type, title, category/service, effective priority band and raw score when available, link count vs unique reporters, assigned agent or Unassigned, current status, age, evaluated time, review/batch flags, actionable detail link. Do not represent each of 300 incident-linked complaints as a separate work-queue incident. All tickets remain available under Tickets. Sort by §6.3, with safe filters/page size. Use server-side pagination and stable sorting; if support cannot fetch real counts, display unavailable/error with last successful data timestamp, not 0 or fake counts. Empty dashboard is valid. Reuse existing Frappe query methods; avoid N+1 and fetching all records to the browser for summary.
- Basic counts and queue are operational, not an analytics subsystem. Prefer one small support-only endpoint for summary/work queue where existing endpoints can't supply them. Use shared row/card/list components and filters. Keep keyboard focus, responsive layout, readable badges/text, explicit loading/error/empty/denied states and no fake metrics.
- Keep priority data and internal notes out of requester UI/cache/responses; never rely on hiding rows client-side. Frontend should handle stale revision (reload, show conflict, do not silently overwrite), 400 field messages, unavailable services, file retry, expired session, route guards, pending score, partial batch and confirmation with real selected count. Poll only while batch is active; cancel on leaving. Use URL filters; functions in backend enforce ownership before search/paging. No new design system library unless approved.

## 10. Granular requirement catalogue and traceability (mandatory reconciliation)

Each ID below inherits the relevant original requirement (R01–R06, E01–E06) and is a checkable task, not a claim already implemented. Use this table to create/update a traceability section in the existing `docs/PROGRESS.md` or existing requirements tracker. No new duplicate documentation hierarchy. Record actual file path(s), test IDs/commands, result (VERIFIED/PARTIAL/MISSING/BLOCKED/UNVERIFIED), blocker and next action for **every ID**. Milestone is the natural dependency owner; if already passed, schedule only missing corrections. A requirement is VERIFIED only when relevant observed checks pass. All tests listed here are additional/subdivisions of T01–T10 baseline.

| ID | Required implementation / acceptance evidence | Baseline / milestone | Tests |
|---|---|---|---|
| ENV-01 | Inspect host/ports/resources; repeatable Compose/health startup, no destructive actions | R05/R06 · M0 | U01 |
| ENV-02 | Pin tested Framework/Helpdesk/dependencies, site bootstrap and safe env; record observed versions | R06 · M0 | U01 |
| ENV-03 | MariaDB isolated DB/users, Redis service, persistent files/volumes and restart proof | R05/R06 · M0 | U01,U12 |
| ENV-04 | Verify real Frappe read/write through Python, readiness/recovery; no mock fallback | R05 · M0/M1 | U01,U05 |
| AUTH-01 | Django login/logout, session + CSRF; role redirect and /me | E01 · M1 | U02 |
| AUTH-02 | Student/Staff/Support/Admin capability checks, stable UUID/email, active check | E01 · M1 | U02,U03 |
| AUTH-03 | Owner-only list/detail/history/files/follow-ups; role restriction before pagination | E01 · M1/M4 | U03,U06 |
| ADM-01 | Admin usable account list/search/filter/forms/branding; no campus staff privilege confusion | E01 · M1/M5 | U02,U11 |
| ADM-02 | Safe account deactivation, protected UUID, restricted groups, permissions | E01 · M1/M5 | U02,U03 |
| CAT-01 | Canonical catalogue/HD Ticket Type mapping, idempotent seeds and category API | R01 · M0/M1 | U04 |
| CAT-02 | Requester selects valid category/subcategory; dependent selector and Python validation | R01 · M1/M5 | U04,U11 |
| CAT-03 | Authorized reclassification with reason/revision, audit, priority/review invalidation | E03/E04 · M3 | U04,U07,U08 |
| TKT-01 | Create real Open HD Ticket, required/email validation, first event | R01/R04 · M1/M2 | U04,U05 |
| TKT-02 | DB-backed idempotent create and collision/retry/concurrency handling | R01/R04 · M1/M2 | U05 |
| TKT-03 | Newest first, q + combined status/category filters, stable pagination, scoped list/detail | R02 · M1 | U03,U04 |
| TKT-04 | Only Open → In Progress → Resolved; nonblank note | R03 · M2 | U05 |
| TKT-05 | One atomic Frappe transition+event; operation ID/revision/rollback proof, history persists | R04 · M2 | U05 |
| TKT-06 | Follow-up creates new linked Open ticket after resolution; no reopen | E01/R03 · M2/M5 | U05 |
| IMG-01 | Private evidence picker/validation/limit/re-encode | E02 · M4/M5 | U06,U11 |
| IMG-02 | Stable per-file retry, authorized serving, persistence and mismatched ID rejection | E02 · M4 | U03,U06,U12 |
| DUP-01 | Paged active snapshot; deterministic candidates, cross-category fallback, exclude invalid | E03 · M3 | U07 |
| DUP-02 | Full TF-IDF/context weights, correct normalization/thresholds/explanations | E03 · M3 | U07 |
| DUP-03 | Human review/confirm/reject, reasoned decision, ambiguity, stale conflict, manual search | E03 · M3/M5 | U07,U09 |
| DUP-04 | Persist decision/version, unlink/invalidate, failed scoring pending, held-out metrics | E03 · M3 | U07,U09 |
| PRI-01 | Exact pure five-factor algorithm and testable versioned policy | E04 · M3 | U08 |
| PRI-02 | Standalone ticket scoring, triage/default and critical floor without incident | E04 · M3 | U08 |
| PRI-03 | Incident distinct reporter scoring, link/unlink and effective priority presentation | E04 · M3 | U08,U09 |
| PRI-04 | Age floors, refresh, deterministic timestamps, override expiry and audit | E04 · M3 | U08 |
| PRI-05 | Durable scores/explanations, global queue order and pending stale states | E04 · M3/M5 | U08,U11 |
| INC-01 | Incident create/assign/reassign, private membership, state/revision and audit | E05 · M3 | U09 |
| INC-02 | Start with shared ticket transition logic, late join, no membership duplication | E05 · M3/M4 | U09 |
| INC-03 | Resolve preview, freeze and durable batch, 202 ID and after-commit enqueue | E05 · M4 | U09 |
| INC-04 | Atomic per-ticket outcomes, retry/reconcile, correct progress/finalize exactly once | E05 · M4 | U09 |
| INC-05 | 300-reporter scenario/optional stress fixture and interrupted worker evidence | E05 · M4/M5 | U09 |
| PUB-01 | Draft/publish/correct/archive notice and audience controls, pin/expiry | E06 · M4 | U10 |
| PUB-02 | Resolved incident report only, verified facts, human preview and publish | E06 · M4 | U10 |
| PUB-03 | Sanitized scoped requester notice/report view, no private evidence | E06 · M4/M5 | U03,U10 |
| API-01 | Narrow Django API, one Frappe adapter, relative Axios, error/timeout/idempotency semantics | R05 · M1/M2 | U02,U05 |
| API-02 | Authorized counts/priority/work queue/filter/paging; no N+1 or browser-only sorting | E03/E04 · M5 | U08,U11 |
| AUD-01 | Actor/time/reasons with allowlisted fields for transition/classification/assignment/link/override/publication | R04/E01–E06 · M2–M4 | U05,U07,U08,U09,U10 |
| UI-01 | Shared original monochrome shell and role navigation, JS only, loading/error/empty/keyboard | R05/E01 · M5 | U11 |
| UI-02 | Requester screens including evidence/follow-ups/notices/reports | R01/R02/E01/E02/E06 · M5 | U06,U10,U11 |
| UI-03 | Complete support dashboard, live counts/queue, all operational screens, score/triage/batch actions | E03–E06 · M5 | U08,U09,U10,U11 |
| OPS-01 | Health/error/recovery, measured resource use, safe backup/restore/reconcile | R04/R06 · M0/M4/M6 | U01,U05,U09,U12 |
| DOC-01 | Real progress/risks, version pins and updated README/env/seed instructions | R06 · All | U12 |
| DOC-02 | Genuine AI usage with programming and research example; human judgment/evidence | R06 · All/M6 | U12 |
| DOC-03 | Clean-clone verification/regression, reviewer path and 20-min demo preparation | R06 · M6 | U12 |

## 11. API, data model and failure contract reconciliation

Keep working baseline endpoints and field names when compatible. The following is a contract checklist, not permission to rewrite all APIs or introduce duplicates. Implement missing functionality by extending the existing serializers/services or adding narrow endpoints only as necessary. Record any changed payload/route with compatibility notes and update UI/tests together. All application writes require authorized session + CSRF as applicable and expected revision/operation key when replayable. Use opaque string IDs, UTC ISO8601 timestamps, integer revisions, JSON except multipart. Keep request_id for debugging.

| Existing/proposed route under /api/ unless stated | Required contract |
|---|---|
| GET/POST /accounts/login/, POST /accounts/logout/ | Existing Django forms or compatible bridge, CSRF and safe redirect |
| GET me/ | uuid, email, name, groups/capabilities, allowed safe profile fields |
| GET categories/ | Canonical active types/subtypes, no unknown client value |
| POST tickets/ | Idempotency-Key, title/description/category/subcategory/location/email and optional follow_up_of. 201 on creation, 200 replay |
| GET tickets/ | q, status, category, authorized priority/incident/sort, page default 1/page_size default 20 cap 100; items + has_more; owner before pagination; newest default |
| GET tickets/{id}/ and history/ | Scoped detail/evidence summary, ordered persisted events; safe requester view vs support fields |
| PATCH tickets/{id}/status/ | status, expected_revision, resolution_note and operation key; returns committed result/event |
| POST tickets/{id}/files/, GET tickets/{id}/files/{file_id}/ | Stable upload_id multipart, authorized streaming |
| GET tickets/{id}/matches/ | Support-only candidates, component breakdown, flags, scorer version, pending state |
| PATCH tickets/{id}/classification/ | category, subtype, location, reason, revision, operation key; audit/recalc |
| PATCH tickets/{id}/priority/ (or existing equivalent) | Support-only triage/override; inputs reason+expiry+revision+key, server formula; computed/effective reason response |
| GET/POST incidents/, GET/PATCH incidents/{id}/ | Authorized list/filter/create/detail, assignment/service/triage/override, scores, revisions, membership references |
| POST incidents/{id}/members/ | link/unlink/reject IDs with actor derived, reason, revision, key, per-item result |
| POST incidents/{id}/start/, POST incidents/{id}/resolve/ | Shared transition, revision+key, preview/required note, 202 batch if async; do not report success early |
| GET batches/{id}/, POST batches/{id}/retry/ | Durable item totals, allowed retryable items; authorized poll and reconcile |
| GET/POST publications/, PATCH publications/{id}/ | Reader scope or authorized draft access; kind filter; create/edit/preview/publish/correct/archive with revision/audience validation |
| GET support/dashboard/ (or existing equivalent) | Support-only real counts, evaluated time, bounded health/stale flags |
| GET support/queue/ (or existing equivalent) | Support-only incident + standalone queue, q/priority/category/assignee filters, global stable order/pagination; explicit pending/stale |
| Existing authorized score refresh/reconcile command or narrow POST | Safe bounded idempotent recompute/reconcile; no unsafe read-triggered mutation or arbitrary input paths |
| GET health/ or existing liveness/readiness | Bounded dependency check with sanitized response, no credentials or internal hostnames |

Use 400 invalid, 401/403 per session/permission convention, 404 inaccessible object, 409 conflict/replay mismatch, 413 size, 429 throttle, 503 dependency unavailable, 504 upstream timeout. Error body consistent with current baseline e.g. error.code, error.message, request_id, allowlisted field errors. No raw upstream stacktrace, tokens or secret-bearing URLs. Reconcile ambiguous writes using stable keys. Use explicit serializer input validation and response allowlists, bounded timeouts, no arbitrary proxy, no excessive retries or schema field guesses. Preserve authorization before counts / sort / page. Treat Frappe remote errors distinctly from invalid user data.

### 11.1 Data model checklist (map to installed metadata, don't blindly create)

| Owner | Entity / fields / constraints to reconcile |
|---|---|
| Django | Account: native PK + immutable UUID, normalized unique email, active, department, groups; Django sessions. No operational copy. |
| Frappe | Native HD Ticket Type + catalogue mapping; safe additive seed. |
| Frappe | HD Ticket: subject, description, raised_by, ticket_type, status, creation; campus requester UUID, submission key/digest, revision, subtype/location/service, incident, follow_up_of, triage/priority metadata. Unique requester UUID + key. |
| Frappe | Ticket Event: ticket link, sequence, from/to, actor UUID, UTC, note, operation ID. Unique (ticket,sequence), (ticket,operation ID). Append-only. |
| Frappe | Private File link ticket/native file, client upload ID, private metadata. Unique per ticket/upload ID. |
| Frappe | Incident: title, description/service/category/location, state, revision, active assignee UUID, assignment metadata, detection/restored/completed timestamps, priority inputs/snapshot and override. Confirmed membership via ticket link/association and audit. |
| Frappe | Review Decision: ticket, candidate type/ID, snapshot/fingerprint, scores/flags/version, decision/reason/reviewer/time. |
| Frappe | Batch and Batch Item: durable operation key, incident, target, actor, shared note, state; item ticket, expected revision, operation ID, result, attempts, safe error. Unique (batch,ticket), one active batch/incident. |
| Frappe | Publication: kind, type, body/audience/department, status, pin/expiry/incident, author/publisher, timestamps, revision. |
| Frappe | Audit event/operation replay: entity ID/action/actor/before-after allowlist/reason/op/time, durable replay result, no sensitive payload dump. Reuse native history where sufficient. |

Index only justified query paths: requester UUID + creation, type/status + creation when useful, active incident + status, event ticket + sequence, batch + item result, publication status/audience/time, revision/operation uniqueness. Add indexes after inspecting actual schema/query plan, not excessive redundant indexes. Document safe migration/backfill, run backup and repeat setup, keep old records readable and tests on a disposable site. Avoid cross-database foreign keys.

```mermaid
erDiagram
    ACCOUNT ||--o{ TICKET : "requester UUID"
    TICKET_TYPE ||--o{ TICKET : classifies
    INCIDENT o|--o{ TICKET : groups
    TICKET ||--o{ TICKET_EVENT : owns
    TICKET ||--o{ PRIVATE_FILE : evidence
    TICKET ||--o{ REVIEW_DECISION : reviewed
    TICKET o|--o{ TICKET : follow_up
    INCIDENT ||--o{ BATCH : controls
    BATCH ||--o{ BATCH_ITEM : contains
    TICKET ||--o{ BATCH_ITEM : targeted
    INCIDENT o|--o{ PUBLICATION : relates
```

Logical relationships only. UUID references cross separate Django/Frappe databases through API/policy, not SQL FK. General notice may have no incident; published report must reference Resolved incident.

## 12. Environment, operational risks and remaining architectural decisions

### 12.1 Host and repeatable Compose environment

Ayush uses Fedora 43, limited laptop resources and may work from ChatGPT/Codex app, CLI or Antigravity rather than VS Code. Do not assume access to his physical laptop or an existing cloud-hosted session. Distinguish the current executor from his host. If remote, state the environment and what remains for him to run locally. Inspect current repository/containers first; preserve a working setup. For a clean Fedora host, relevant preflight commands (execute only available/non-sensitive checks; don't dump environment variables):

```bash
pwd
git status --short
cat /etc/os-release
uname -m
free -h
nproc
df -h .
git --version
docker version
docker compose version
systemctl is-active docker
podman --version
ss -ltn | grep -E ':(8080|8081|8082|3306|6379)\b'
```

A missing command or grep no match is not itself a deployment failure. Inspect Docker access and existing services. If Docker is missing, provide Ayush the official Fedora Engine + Compose installation guidance (https://docs.docker.com/engine/install/fedora/); ask before system package installs, enabling host services, adding a user to Docker group (root-equivalent privileges), removing Podman/conflicting packages or using remote credentials. Do not install dependencies globally if containerized, disable host security, or require Docker Desktop. Avoid putting host Node/Python versions at risk. Prefer current working environment if it follows approved architecture.

| Component | Expected target / operational boundary |
|---|---|
| React | JS/JSX and Vite, Axios, Router, Tailwind; port 8080 localhost |
| Django | 5.2 LTS, DRF, requests, mysqlclient, Pillow, scikit-learn as needed; isolated compatible Python (3.12 proposed if not already pinned), port 8081 |
| Frappe + Helpdesk | Matching version-16 compatible releases/commits proposed; verify actual app dependency and exact versions before pinning, port 8082 |
| Frappe runtime | Baseline target Python 3.14 and Node 24 for v16, verify chosen image/build documentation; not assumed installed/tested |
| MariaDB | Target 11.8 verified against chosen Framework and Django; one server two logical databases with restricted separate DB users |
| Redis | Compatible pinned version for actual Frappe image/cache/queue; 6+ baseline target, internal only |
| Host/runtime | Docker Engine + Compose V2, Git; no extra desktop platform needed |

Actual version pins discovered and validated in M0 are evidence. Do not upgrade already compatible releases just because a proposed version differs; document smallest compatible change, ask if architecture or selected major version conflicts. Inspect official references from synopsis §27 and installed apps. Use internal service names and ports, expose browser-facing ports only on loopback during development. Django Admin shares 8081 and the same origin proxy; MariaDB 3306/Redis 6379 are internal. Avoid remote/public deployment. Set up DNS/site Host routing correctly; avoid hard-coding a developer-specific address into source.

**Persistence decision requiring confirmation if relevant:** local MariaDB in Docker still uses the host disk for its named volumes, though logically it is a database server rather than a local SQLite file. The prior discussion expressed a desire not to store DB on the local device. Keep current approved persistent configuration if it works; clarify whether Ayush intended a remote MariaDB/site file host before moving data or provisioning one. Do not silently switch to SQLite, a cloud service or remote DB. Remote persistence requires explicit permission, secure connectivity and backup plan; no new public deployment.

Startup order: (1) validate config and secrets supplied without printing them; (2) DB and Redis health; (3) bootstrap/upgrade Frappe site and install Helpdesk/custom app with actual dependencies; (4) verify app metadata, In Progress, Open default, categories, restricted service credential; (5) start Frappe web/socket-related upstream services as required, workers and scheduler sharing site/code; (6) Django DB migrations/seed accounts; (7) Django health and restricted Frappe read/write; (8) React proxy/session/CSRF and actual browser ticket path; (9) verify persistence after a normal restart, and use bench app/version evidence. Reuse idempotent setup commands, not repeated initialization that wipes records. Don't use `docker compose down -v` to restart.

Keep actual commands in README and .env.example, e.g. use `docker compose ps`, `docker compose logs --tail=100 <service>`, `docker stats --no-stream` and appropriate health probes. Do not dump secret-bearing logs; sanitize. Use .env.example placeholders for DJANGO_SECRET_KEY, DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD, FRAPPE_BASE_URL, FRAPPE_API_KEY, FRAPPE_API_SECRET and actual site/port/init variables. Ensure .env, site keys, backups, credentials and uploaded evidence ignored; frontend config no secrets. Verify clean-clone reproducibility with isolated Compose project/volumes, separate port mapping as needed. Preserve previous working site.

### 12.2 Risk register — document what actually mitigates each challenge

| Risk | Priority | Required mitigation and verification |
|---|---|---|
| High resource consumption on laptop | High | Docker Engine instead of Desktop, one MariaDB server, only necessary Frappe services/workers, avoid extra platforms, measure idle/build/batch RAM/CPU with docker stats; bound page/chunk/TF-IDF work; no arbitrary unmeasured resource guarantees |
| Frappe dependency | High | Readiness, bounded timeouts, clear 503/504, retry keys and reconciliation, no local fallback or duplicate record; demonstrate downtime/recovery |
| Data consistency / partial writes | High | Frappe single transaction status/history/replay; durable batch item status atomically; forced rollback and concurrent revision tests |
| Concurrent changes and stale data | High | Consistent locks, revision checks, stable keys, stale UI reload, audit; test two agents and repeated retries |
| Multiple authentication layers | Medium | Django policy + narrow private integration credential; UUID actor; restricted role/capabilities, private file permission test, no browser Frappe token |
| Added network latency | Medium | Narrow response fields, pagination, bounded upstream calls, no per-row N+1, safe polling, measure actual timings if feasible |
| Shared database outage | Medium | Separate logical users/DBs, private network, persistent volumes, backup/restore procedure and dependency error, disclose shared fault domain |
| Version compatibility | Medium | Validate actual Frappe/Helpdesk branches, image and MariaDB/Python/Node/Django support, pin working revisions, record installation evidence |
| Deployment/debug complexity | Medium | Repeatable Compose, ordered setup, health checks, sanitized logs with request IDs, progress tracking; do not assume local ports/service names |
| Redis enqueue/worker outage | High | Commit durable intent before enqueue; restart/reconcile same IDs; no Redis-only outcome; demonstrate interrupted processing |
| False duplicate links | High | Context score + human review, ambiguity flag, reject/unlink and audit, calibration; no automatic irreversible merge |
| Priority bias/failure or stale score | High | Distinct UUID impact, critical and age floors, one deterministic scorer, explainable overrides, pending flag, verify standalone and repeated reporters |
| Privacy of evidence/reports | High | Ownership checks, private file validation and authorized streaming, sanitized publication explicitly reviewed, audience tests |
| Deadline / incomplete optional work | High | Mandatory path + backend differentiators first; simplify polish and automation, freeze feature scope before delivery, disclose blockers and observed tests |

### 12.3 Decision register (AD-01 through AD-12 from research)

| ID | Resolved implementation policy | Verification anchor |
|---|---|---|
| AD-01 Authentication/session | Django sessions, CSRF and Groups; no parallel auth | U02 |
| AD-02 Ownership | Stable requester UUID plus validated account email; owner filters | U03 |
| AD-03 Lifecycle | Exact ticket state machine, explicit incident states; atomic path | U05,U09 |
| AD-04 Idempotency | Stable keys, uniqueness and uncertain-write recovery | U05,U06,U09 |
| AD-05 Accountability | Active agent assignment, logged reassignment/human actor | U09 |
| AD-06 Post-resolution | New linked follow-up ticket; preserve original history | U05 |
| AD-07 Audit | Essential actor/timestamp/reason/events, native logs where sufficient | U05,U07–U10 |
| AD-08 API/error | Narrow adapter, sanitized contracts, bounded timeouts | U01,U05 |
| AD-09 Search/page/sort | Server filters, stable order/pagination, explicit support priority queue | U04,U11 |
| AD-10 Backup/recovery | Persistent DB/site files, backup/restore and durable reconcile | U12 |
| AD-11 Testing | Baseline T01–T10 plus coverage U01–U12 below | All |
| AD-12 Reproducibility | Environment examples/locked revisions/idempotent seed/clean clone | U01,U12 |

Backup before changes: use installed bench site backup with files, separate Django database dump using the real host/service and safe credential handling, preserve necessary site keys and protected backups away from live volumes. Restore into isolated disposable environment; verify identity UUIDs, ticket/event history, attachments and jobs reconciled. Never restore over the existing live project without explicit approval. Record actual observed recovery, not a theoretical success.

## 13. Verification plan: no skipped feature, no invented result

Retain the original T01–T10 tests and assignment manual walkthrough. The following U01–U12 are grouped acceptance checks for this addendum. Add focused automated unit/integration tests using existing project tools, and manually verify browser/admin if necessary. Isolated test doubles can help pure code tests but are not a substitute for real end-to-end Frappe persistence. Use fictional data and a disposable test site for fault injection/restoration. Record exact test commands, exit code, expected vs observed outcome, relevant file path, run date, environment/version, unrun cases and reason. Do not put fabricated output, credentials or personal data in docs.

| Test | Required procedure / acceptance |
|---|---|
| U01 Environment (T05,T10) | Host/Compose/ports; installed app/commit/version proof; restricted DB users, status/type fixtures, health and real Frappe read/write, normal restart persistence; stop dependency and inspect bounded readiness/error. Distinguish verified container runtime from user host. |
| U02 Auth/admin (T06) | Login correct/incorrect, logout, session expiry/inactive, CSRF unsafe write rejection, actual role group/permission matrix, Staff not Admin, Support cannot manage identities, Admin account search/filter/deactivation/password safety, /me allowlist. |
| U03 Ownership (T02,T06,T09) | Two requesters and at least one department separation; attempt direct foreign ticket/detail/history/file/follow-up, count and paging; support authorized read; requester denied score/review/dashboard mutations and drafts; admin scope verified. |
| U04 Classification/browse (T01,T02) | Validate missing fields, invalid email/category/subtype, Other, type mapped on actual HD Ticket, seed twice stable, support reasoned correction/revision/audit; requester denied reclassification. Combined filters/newest-first >20 records, q and page stability, category changes invalidate match/score where applicable. |
| U05 Life/replay/transactions (T01,T03–T05) | Create valid Open + initial event. Same key identical returns one record, changed payload 409, concurrent requests stable. Reject illegal skip/reverse/repeat/blank note; transition through shared helper, force event insertion failure and verify old status/history unchanged via independent read. Race revision, timeout/reconcile key, persisted timeline after reload; new follow-up references resolved original without modifying it. All ticket traffic via Django. |
| U06 Evidence (T06) | Valid private file, wrong decoded type, malformed/animated/excess pixels, >5 MiB/sixth file, wrong ticket/file ID, owner/support authorization, partial upload failure and same-ID retry, no duplicate ticket/file, safe metadata removal and restart persistence. |
| U07 Duplicate engine (T07) | Test 87 score and >=85 / >=65 boundaries; missing evidence/zero vocab/conflicting service; top-five ties, ambiguity, exclusion and wrong classification. Held-out families and metrics with actual counts; human confirm/reject/review invalidation, unlink and failed matcher with accepted independent ticket. No silent linking. |
| U08 Priority (T07) | Standalone score 1 reporter; critical exam floor without incident; 12-report example; 0, 300 and >300, distinct UUID vs duplicates. Boundary/age 48/96, overrides expiry/floors, refresh/revision; link/unlink context, score persistence/reload, stable global order/filter/page, no requester leakage. |
| U09 Incident/Redis (T08) | Create, assign only active agent, link one incident, audit rejected/stale/unlink; start and late-join use exact transition. Attempt resolve with Open member/blank note; freeze membership and preview; lost enqueue/worker interruption, resume same work IDs, exact one event per transition, partial failures and counters, finalize only after all eligible items. Optional 300-report fixture; precisely indicate whether large fixture executed. |
| U10 Publications (T09) | Notice draft/preview/publish, audience groups/dept, pin order, expiry/archived, authorized correction audit, report before Resolved rejected, valid resolved report publication; no raw notes/private evidence/identities in public response. Student can still submit ticket. |
| U11 Browser/support queue (T02,T06–T09) | All navigation/routes role guards with backend denial, CSRF proxy/Axios, actual create/upload/history, real operational dashboard counts/timezone and mixed queue, pending/unavailable state, filters/pages, review/triage/incident actions/polling/publications, narrow display, keyboard/focus/reduced motion, no project TS or fake metrics. |
| U12 Delivery/recovery (T10) | Repeat idempotent seed, safe backup/restore isolated environment if feasible, fresh clone with README/.env.example and actual pins, run required smoke/regression and record all unrun tests. AI examples grounded in actual decisions, reviewer access and demo readiness; no false recordings/submissions. |

### 13.1 Minimum end-to-end scenarios to demonstrate before sign-off

1. Login student01. Submit independent issue (with optional evidence); use selection catalogue; check Open timeline and Frappe record. Retry same form key without duplicating; try invalid category/email direct API. Another student cannot see its record/file.
2. Login support01. Filter tickets and show standalone priority, including one urgent live-exam case without an incident. Start, reject blank note, resolve correctly, reload and see every event. Student can submit a new follow-up to original resolved record. Record atomic rollback evidence.
3. Seed independent related and unrelated fictional tickets and distinct students/staff. Show match score components, choose correct candidate, reject wrong one, link confirmed items to incident, assign agent. Distinct reporter count and priority update; if 300 separate fictional reporters complain, they keep 300 private tickets and one work-queue incident. Unlink mistaken association and check priority and history. Demonstrate early/new reports don't auto-close.
4. Preview/start/resolve incident, show recoverable durable batch and progress, simulate interruption or enqueue failure in test site, prove resume and no duplicate history. Present resolved incident report only after all required members succeed; publish ongoing notice and final reviewed report; other audience/private fields denied.
5. Login admin and manage seeded groups safely through native Admin, without giving campus Staff admin rights. Show repository instructions, tested versions, actual health/restart and true AI usage. No live student data or secrets in recording.

## 14. Implementation order, live monitoring, and final delivery

### 14.1 Preserve existing M0–M6; fill gaps in dependency order

```mermaid
flowchart LR
    A["Audit existing project"] --> M0["M0 infrastructure / type fixtures"]
    M0 --> M1["M1 identity / API / creation"]
    M1 --> M2["M2 atomic lifecycle / history"]
    M2 --> M3["M3 matching / classification / priority"]
    M3 --> M4["M4 incident batch / evidence / publications"]
    M4 --> M5["M5 integrated UI / dashboard"]
    M5 --> M6["M6 reproducibility / docs / demo"]
```

- Audit first, then resume earliest missing prerequisite; don't rerun successful infrastructure setup destructively or reimplement already verified paths. If Codex was in the middle of a milestone, inspect unfinished work and finish it safely before dependent changes.
- M0 validates environment, actual site/app pins, statuses, types and private read/write. M1 completes sessions, Groups/Admin basics, categories API, creation/list/detail and thin React smoke path. M2 completes atomic state/event/replay and follow-up. Standalone assignment path must pass before incident-dependent steps.
- M3 prioritizes precise category correction, full matcher, pure priority (standalone and incident), review, assignment and membership decisions. Test algorithms independently without waiting on all UI. M4 completes private files, durable start/resolve batch recovery, notices/reports and permissions. M5 integrates existing pages, actual dashboard/queue, requester and support flows, Admin usability, browser checks and regression. M6 delivers clean clone, docs, demo prep and necessary fixes. Map remaining work to actual remaining time, not a new four-day clock.
- Prefer reuse and small fixes, one migration/feature at a time. Avoid new frameworks, one-off local database or extra dashboards. If prerequisite fails, record observed blocker and safe next action; complete only independent work while blocked. Never label unfinished extension complete because baseline is working. Do not trade away transaction safety, authorization, full scoring, or original mandatory requirements to claim delivery.
- Before feature freeze or deadline, communicate all missing/partial requirements with risks and concrete options. Trim decorative UI, optional scheduled automation or additional polish first. Any decision to defer accepted scope must be explicit from Ayush, recorded with impact. The last day is for verification, documentation and video; fixes only unless he approves otherwise.

### 14.2 Continuous progress and context handoff

Maintain existing `docs/PROGRESS.md` as durable state. Add/maintain `docs/LIVE_PROGRESS.md` (or existing equivalent) for concise current milestone / subtask, timestamp (include timezone), current operation, verified completions, changed files, commands/tests with actual outcome, errors/blockers and next action. Update after significant meaningful steps, not every token or every read. Never expose secret-bearing commands, credentials or private data. Avoid repeated long progress dumps or wasting tokens. Register this addendum as permanent context in AGENTS.md and mention in milestone checklist so a different agent resumes without rereading chat or starting again.

When Codex runs against Ayush's **same local checkout**, he may inspect progress in a separate terminal:

```bash
watch -n 2 cat docs/LIVE_PROGRESS.md
watch -n 2 'git status --short && git diff --stat'
docker compose ps
docker stats
```

These are illustrative read-only monitoring commands; they do not observe a different cloud checkout. In a cloud session report progress via the active Codex interface and committed/provided logs; do not claim direct access to his device. If using multiple IDE agents, let one modify files at a time or independent worktrees with explicit merge review.

### 14.3 Real AI usage record and documentation clock

Keep the existing `AI_USAGE.md` and `docs/RESEARCH_LOG.md`. Preserve the already documented research phase and human decisions; append actual evidence of this reconciliation/addendum and subsequent implementation when it happens. Do not invent Ayush's conversations, prompt text, judgment calls, time saved or tests. The research phase is the genuine non-programming example (assignment analysis, architecture trade-offs, elimination of social feeds/automatic classification/etc., straight dependency-ordered build). Add a genuine programming example from observed coding work: representative prompt, generated proposal/changes, what Ayush accepted/corrected/rejected, paths, actual verification and limitation. At least one meaningful human judgment must be real; ask Ayush for missing evidence. Do not turn this addendum alone into proof of coding or measured time savings.

- Each session: update PROGRESS, traceability results, live progress, actual AI usage/redacted evidence, approved decisions.
- During implementation: README exact commands as they succeed, actual dependency pins/app revisions and configuration, data model/migration explanation, state/atomic consistency and exception cases, score policy and calibration limits, resource measurements if run, backup/recovery, local and reviewer setup, safe seed accounts.
- Before feature freeze: tests and regression with actual outputs, explain known gaps, verify the 300-report fixture only if executed, review source (no secrets), prepare demo path and screenshots if useful. Keep code straightforward enough for oral explanation, especially unfamiliar JavaScript/Axios and algorithm implementation.
- Final delivery: one repo (no new versioned repo or second deliverable), README, source, Frappe configuration/additive migrations, example env, idempotent fictional sample data, manual verification checklist, AI_USAGE. Check clean clone with isolated data. User controls recording/submission/reviewer sharing; never publish, push without authorization, or claim delivered externally. Prepare a 20-minute recording plan (5 setup/live Frappe, 3 workflow including rejected action, 3 code trace/atomicity, 4 AI examples, remaining ~5 advanced differentiators & docs), but the original brief's live agenda may total 25 minutes including Q&A; confirm format and deadline separately. Use only working demonstrated facts, hide secrets. Leave time for Q&A if requested.

### 14.4 Required final report from Codex (completion gate)

Do not finish with a generic “implemented everything.” Produce:

1. **Audit summary:** milestone and observed starting state, which requirements were verified before edits, which were missing/incomplete, any conflicts and approved decisions.
2. **Changes:** requirement IDs mapped to actual paths/changes and migration/compatibility impact; no unrelated rewrites.
3. **Tests:** per requirement or test group, exact command and observed outcome (pass/fail/unrun), test environment, evidence. Report failed and skipped tests explicitly. Include baseline regressions, concurrency/rollback, algorithm examples, real Frappe persistence, access denial, interrupted worker and actual fixture size.
4. **Traceability:** every ID in §10 accounted for as VERIFIED/PARTIAL/MISSING/BLOCKED/UNVERIFIED. Do not mark a feature or milestone complete solely because source exists. Keep this durable in PROGRESS.
5. **Operations:** measured service/port/version status, known limitations, safe run/recovery commands, unresolved storage decision if relevant.
6. **Documentation:** updated actual AGENTS reference, README, progress/build/research/AI records, examples and final review status; preserve original documents as baseline. List blockers and next concrete action; if a feature is deferred, specify owner/decision and consequence.
7. **Stop criteria:** either all selected requirements verified with evidence, or remaining items explicitly reported and user decision needed. Never silently omit an ID, pretend code/tests ran, change requirements to pass tests, or declare full assignment delivery before actual verification.

**Core instruction:** modify and extend the existing Campus Helpdesk project in place to satisfy this addendum and original baseline. Use evidence to avoid duplicating work; finish the missing pieces in dependency order, verify each, and maintain the context for the next coding session. Preserve the complexity that matters to the backend while protecting the deadline and the assignment rules.

