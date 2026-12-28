# Research and design decision record

Date: 27 December 2026. Phase: pre-implementation research and architecture (M-1, design baseline only). Tool: ChatGPT. This record expands the completed planning example in AI_USAGE.md; it is supporting evidence, not a third required submission example.

## Purpose and method

The assignment is a campus software helpdesk with mandatory React JS, Python API and Frappe Helpdesk. The candidate uses AI as a research and planning partner before coding, evaluates alternatives, chooses a bounded scope and converts the outcome into stable instructions for coding models. The internal four-day plan is distinct from the employer's one-week-from-receipt window. Reserve the fourth day for final verification, documentation and recording; capture evidence continuously. The official receipt date and recording acceptance remain unconfirmed.

The planning sequence was: understand the brief → identify the campus reporting problem → explore implementation alternatives → choose architecture and features → identify remaining risks → freeze contracts and acceptance criteria → create a dependency-ordered build plan → prepare persistent coding-agent instructions. This is a controlled baseline, not a ban on evidence-driven corrections.

## Human decisions and consequences

|Research area|Decision made in the discussion|Expected complexity or time effect|
|---|---|---|
|Python API|Choose Django over FastAPI; use native authentication, groups, sessions and Admin.|Avoid building separate identity and administration systems.|
|Persistence|Choose MariaDB over SQLite; use isolated logical databases on one server; Frappe is the operational system of record.|Avoid shadow ticket storage, cross-database writes and a second database server.|
|Frontend|React JavaScript, Axios; simple monochrome light design; reuse requester screens.|Limit learning overhead and UI duplication while keeping accessibility.|
|Classification|Requester selects category; support can correct it.|Avoid training and integrating an automatic classifier.|
|Duplicate detection|Retain ranked TF-IDF/context matching and human-confirmed incident association.|Preserve a meaningful backend challenge; avoid irreversible automatic merges.|
|Priority|Retain dynamic multi-factor scoring, criticality floors and explainable overrides.|Avoid popularity-only prioritization; keep scoring independently testable.|
|Social feed|Reject feeds and voting because free-riding and popularity bias could distort reports.|Remove social data models, interactions and ranking features.|
|Collective resolution|Keep distinct private tickets; coordinate via incidents and recoverable batch work.|Reuse the same transition service rather than create another write path.|
|Evidence and communication|Private image uploads; structured notices and reviewed reports; no advanced analytics or automated publishing requirement.|Use existing file handling and simple publication forms.|
|Delivery|Three development days, fourth day reserved for documentation and demo; one repo and persistent milestone context.|Reduce late documentation reconstruction and repeated explanations between coding sessions.|

The candidate specifically refused sacrificing the duplicate and priority engines to save time. The assistant's proposed resolution was to simplify frontend polish and auxiliary features instead. The chosen algorithms are provisional engineering policies, not calibrated production models.

## Remaining architectural decisions incorporated into the plan

|ID|Resolution in the design baseline|
|---|---|
|AD-01|Built-in Django sessions, CSRF and Groups.|
|AD-02|Stable requester UUID, email validation and ownership filters.|
|AD-03|Explicit ticket and incident state machines, single Frappe transactional write path.|
|AD-04|Stable operation keys and durable uniqueness constraints.|
|AD-05|Manual assignment and actor-aware history.|
|AD-06|Follow-up tickets referencing resolved originals.|
|AD-07|Native framework logs plus essential application events.|
|AD-08|Shared Frappe adapter and centralized error mapping.|
|AD-09|Native filtering, paging and ordering.|
|AD-10|Native backup/restore commands, persistent volumes and durable job reconciliation.|
|AD-11|Acceptance tests alongside implementation, with rollback and access tests prioritized.|
|AD-12|Compose configuration, pinned verified dependencies, environment placeholders and fresh-clone checks.|

## Research outputs and development control

- `Campus_Helpdesk.md`: detailed requirements, architecture, backend logic, data flows, data dictionary, API contracts, algorithms, UI, verification matrix and source links.
- `BUILD.md`: M0–M6 in dependency order. Prove live Frappe before expanding the backend; complete the standalone workflow before optional incident features; integrate UI and test before delivery.
- `AGENTS.md`: permanent assignment rules and selected architecture, documentation schedule and scope/change control.
- `ASSIGNMENT.md`: offline working summary of the original assignment; original brief controls discrepancies.
- `PROGRESS.md`: evidence-based continuity between sessions. Mark unrun tests and blockers, preserve successful commands and identify the next action.
- `AI_USAGE.md`: genuine AI interaction and human decision evidence, maintained throughout development.

The intended effect is fewer avoidable architectural changes and repeated prompts, with a straight dependency-ordered implementation path. If the actual Frappe installation or a test exposes a conflict, record the smallest compatible change, update the affected contracts and retest rather than blindly follow a broken plan. No design decision authorizes violating the employer's mandatory rules.

## Verification status

Planning review completed: the architecture was compared with the brief during the conversation, mandatory and additional scope were separated, and the design was organized around explicit acceptance criteria. The synopsis contains reference links for technical research; use the installed versions to confirm implementation details. The planning discussion does not certify compatible versions, running services, completed tests, calibrated scores or measured development savings. The employer has not approved the extensions or the proposed recording format. M0 remains the first incomplete implementation milestone.

28 December 2026. The supplemental specification was compared to the local code, installed app metadata and earlier test evidence. Its proposed category labels require compatibility with existing ticket types. The project-local database tooling includes a MariaDB client but lacks mariadb-dump. The installed mysqldump client produced the private identity database backup. Restore testing is tracked separately in PROGRESS.md.

29 December 2026. The 300-ticket verification used isolated fictional identities and an interrupted worker process. The observed 185/115 split was read from Frappe after commit. The protected database and file restore was separately checked in a socket-only MariaDB instance. PROGRESS.md records the observed outcomes.
