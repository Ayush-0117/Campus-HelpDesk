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

The initial plan put real Frappe connectivity first, then the standalone ticket workflow, then optional incident features. It required evidence at each milestone and retained time for a fresh clone and a demo. The original planning documents are preserved in the private documentation archive. The current reviewer documents cover the implemented design and acceptance results.

- [Assignment requirements](ASSIGNMENT.md)
- [Implemented architecture](ARCHITECTURE.md)
- [Verification record](TESTING.md)
- [AI examples](../AI_USAGE.md)

## Verification status

The 27 December planning review compared the design with the brief, defined explicit acceptance criteria and separated mandatory behavior from enhancements. The planning phase made no measurement of development time saved or real-world scoring quality.

On 28 December the supplemental specification was compared with installed Frappe metadata and existing code. Proposed categories needed compatible native ticket types. On 29 December the independent 300-ticket interruption probe observed 185 committed items and 115 pending before recovery. The native database and private file restore was verified separately. [Test results and limitations](TESTING.md)
