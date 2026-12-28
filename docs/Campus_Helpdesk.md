# Campus Helpdesk — project synopsis and implementation guide
Ayush · 27 December 2026 · v1.0 · Design baseline
Start with sections 1–2. Implement the milestones in section 24 using the handoff in section 25.
## 1. Project brief
A student reports an examination portal error. Within minutes, hundreds of people describe the same symptom. Support needs one investigation, while each requester still needs a private record, evidence, an accurate status and a resolution note.

### Abstract

Campus Helpdesk is a browser application for reporting campus software issues and coordinating support. React sends every ticket operation to Django. Django validates the request, applies access rules and calls Frappe Helpdesk. Frappe owns each HD Ticket and its history. A small campus extension links related reports to incidents without merging personal data.

### Problem and objectives

|Problem|Observable outcome|
|---|---|
|Repeated submissions|A lost response can be retried with the same key. Exactly one ticket exists.|
|Many people report one fault|Support reviews ranked candidates, links reports and tracks one incident. Each requester keeps a private timeline.|
|Urgent issues with few reporters|Service criticality and urgency can outweigh volume. Agents see the score and can explain an override.|
|Partial writes|A failed history insert leaves the previous ticket status intact. Interrupted bulk work can resume.|
|Users need updates|Support publishes reviewed notices and incident reports without exposing private evidence.|

### Expected product

A shared requester interface serves students and staff. A support workspace handles tickets, matching, incident ownership and publication. Django Admin handles accounts. The demonstration uses fictional data and a local setup.

> Read this as a build specification. All screens, IDs, scores and outcomes are design examples. Nothing in this document certifies a running deployment.

## 2. Scope and acceptance
The internship brief [1] governs the submission. The four-day schedule is Ayush's internal target. The brief allows one week from receipt. Confirm the actual deadline independently.

### Required baseline

|ID|Definition of done|
|---|---|
|R01  Create|Python validates title, description, category and requester email. A valid request creates an Open HD Ticket. Category maps to HD Ticket Type.|
|R02  Browse|List newest first. Filter by status and category together. Open a detail page with current status and persisted history.|
|R03  Resolve|Allow only Open to In Progress to Resolved. Reject a skipped step, reverse step or blank resolution note in Python.|
|R04  Integrity|Every application status change records time and any note in Frappe. A failed write cannot separate status from history.|
|R05  Integration|React uses specific Django endpoints. Return only the fields each screen needs. Frappe remains available as the normal backend.|
|R06  Delivery|One repository, fictional seed loader, private configuration instructions, fresh-clone check, version evidence, README and AI_USAGE.md.|

### Selected extensions

E01 covers authenticated roles and ownership. E02 covers image evidence. E03 covers ranked duplicate review. E04 covers dynamic priority. E05 covers assignment and collective resolution. E06 covers notices and reports. Each extension must allow a standalone ticket to finish without incident membership.

### Excluded from this release

Public registration, password recovery, email or SMS, chat, social feeds, voting, advanced analytics, custom React WebSockets, generative complaint analysis, Kubernetes, separate cloud file storage, advanced SLA rules, PostgreSQL and public deployment. AI remains part of development and verification.

## 3. System architecture
Use a single repository and independently runnable services. Only the Django application authenticates browser users for this workflow. All ports below are proposed development mappings.

- React + Axios / :8080 → Django API / :8081 → Frappe / :8082

- Django sessions → campus_auth → Users and groups

- Frappe site → Site database → Tickets and events

- Frappe queue → Redis → Python workers

### Component boundaries

|Component|Contract|
|---|---|
|React + Vite|JavaScript and JSX only. Tailwind for styling, React Router for pages and Axios for same-origin requests. Proxy /api/, /admin/, /accounts/ and Django static paths.|
|Django 5.2 LTS|DRF, mysqlclient, requests, Pillow and scikit-learn. Run in a separate Python environment. Store accounts, groups and sessions in MariaDB. [5, 6]|
|Frappe + Helpdesk|Target matching version-16 branches. Start with Python 3.14, Node 24 and MariaDB 11.8 for Frappe. Record tested commits and app dependencies after installation. [2, 3]|
|Storage|One MariaDB server with two restricted users and databases. Mount site files and database data persistently. Keep internal Redis and database ports private.|

### Deployment boundary

Use the Fedora host with Docker Compose as the proposed target. Inside containers use service names and internal ports. Map Helpdesk to a free host port if its example configuration already uses 8080. Keep the Frappe Desk accessible locally for setup and inspection.

> Local Docker volumes still use the host disk. If device-local persistence is unacceptable, place MariaDB and site storage on an approved remote host and repeat the setup checks there.

## 4. Backend logic architecture
Treat Django as the browser-facing policy layer. Keep operations that must commit together inside a Frappe request or a Frappe worker. A Django database transaction cannot roll back a remote HTTP request.

- DRF view → Role and ownership → Serializer

- Validated command → Domain service → Frappe client

- Frappe method → Lock and recheck → Write and commit

### Module contracts

|Module|Inputs, outputs and responsibilities|
|---|---|
|accounts|Session to principal containing UUID, email and allowed actions. Resolve current permissions on the server. Never accept a client-supplied role.|
|tickets|Validate input, map category, check version, create or transition, return an explicit response schema. Handle follow-ups and private files.|
|matching|Pure Python functions take normalized complaints and candidate metadata. Return ranked IDs, component scores and rule version.|
|priority|Pure function of impact, service policy, severity, urgency and time. Return score, band, applied floor and override explanation.|
|incidents|Authorize assignment, membership and batch commands. Persist decisions, version changes and progress in Frappe.|
|publications|Validate audience, content and publication state. Return an explicit sanitized public view.|
|core/frappe_client|One private base URL, fixed operation paths, service credentials, bounded timeouts and error translation. Never proxy arbitrary paths.|

### Where the code lives

Keep upstream apps unchanged. Install campus_ops as a separate Frappe app with migrations, fixtures, whitelisted methods, DocTypes and job functions. Keep scoring functions free of framework imports so tests can run without the full stack.

## 5. Data flow diagrams
Each arrow carries the named data from left to right. D1 is the Django identity store. D2 is the Frappe site database. D3 is private file storage. Q1 is the Redis queue.

### Level 0   /   Context

- Requester → Report or filter → Campus Helpdesk

- Campus Helpdesk → Own ticket and updates → Requester

- Support agent → Decision or publication → Campus Helpdesk

- Campus Helpdesk → Queue and outcomes → Support agent

### Level 1   /   Processes and stores

- Session cookie → P1 Check identity → D1 session lookup

- P1 principal + form → P2 Create HD Ticket → D2 ticket + event

- Ticket ID + image → P3 Validate evidence → D3 file + D2 link

- D2 active reports → P4 Rank candidates → Support review

- Confirmed links → P5 Score incident → D2 links + score

- Resolution request → P6 Record batch → D2 work items

- Q1 job ID → P7 Apply transition → D2 event + result

- D2 approved text → P8 Filter audience → Reader dashboard

### Data returned to the browser

P2 returns the committed ID and version through Django. P6 queues work only after its batch record commits. React polls Django for progress. P8 reads only published entries in scope. Matching and priority data never enter a requester's private ticket response.

> Every D2 and D3 operation above runs through Frappe. The diagram compresses intermediate HTTP hops to show ownership of each data flow.

## 6. Database architecture
The following relationships are logical. An arrow reads left to right. UUID references cross the Django and Frappe boundary without cross-database foreign keys. Physical custom field names use a campus prefix.

- Django account → 1 to many via UUID → HD Ticket

- HD Ticket Type → 1 to many → HD Ticket

- Campus Incident → 1 to many optional → HD Ticket

- HD Ticket → 1 to many → Ticket Event

- HD Ticket → 1 to many → Private File

- Campus Incident → 1 to many → Batch Item

- Campus Incident → 1 to many → Publication

### Core data dictionary

|Record|Keys and constraints|
|---|---|
|Account|Internal PK, immutable unique UUID, unique normalized email, active flag, optional department and Django groups. Deactivate accounts to preserve identity.|
|HD Ticket|Native name, subject, description, raised_by, ticket_type, status and creation. Add requester_uuid, submission_key, payload_digest, revision, subcategory, location, incident and follow_up_of.|
|Ticket Event|Ticket link, sequence, from_status, to_status, UTC time, actor UUID, resolution note, operation ID. Unique (ticket, sequence) and (ticket, operation ID). Append only.|
|File|Native private File associated with HD Ticket name. Track client upload UUID per ticket for retries. Store file bytes in the persistent site volume.|

### Query plan

Enforce unique (requester_uuid, submission_key) in Frappe. Index requester UUID with creation, incident with status, and event ticket with sequence. Check actual generated indexes and query plans before adding more. Use a distinct database user for each application.

## 7. Operational records
These records belong to campus_ops. The mapping is a logical schema. Use native Frappe Link, Select, Datetime, Data and text fields where appropriate. Keep migrations repeatable.

|Record|Required fields and rules|
|---|---|
|Campus Incident|Name, title, internal description, service, category, location, state, revision, assignee UUID, assigned_by, assigned_at, detected_at, restored_at and completed_at. Store priority inputs, score, band, rule version and override.|
|Review decision|Ticket, candidate kind and ID, score breakdown, rule version, outcome, reviewer UUID and timestamp. Suppress a rejected pair until relevant evidence changes.|
|Batch|ID, incident, target status, operation key, actor, note, created_at and state. One active batch per incident. Derive totals from items.|
|Batch Item|Batch, ticket, expected revision, stable operation ID, result, attempts and safe error code. Unique (batch, ticket). No raw stack traces in public responses.|
|Publication|Kind Notice or Report, title, body, audience, optional department, pin, status, optional expiry, incident, author, publisher, timestamps and revision. Reports require a resolved incident.|
|Audit event|Entity type, ID, action, actor, before/after allowlisted values, reason, operation ID and timestamp. Use for links, assignment, overrides and publications. Keep internal.|

### Cardinality and deletion

One ticket has zero or one active incident. Multiple follow-ups may point to one resolved original. Keep links and ownership intact when a user changes email. Count distinct requester UUIDs from confirmed membership. Never derive impact from file counts, votes or the number of submissions alone.

> A shared integration user obscures the human actor in native logs. Pass the authenticated actor UUID from Django and record it in each application event.

## 8. Identity and permissions
Use Django sessions, Groups and DRF SessionAuthentication. Protect the login form with Django's CSRF validation and send the current token on unsafe Axios requests. Proxy the application and Admin through the same browser origin. [5, 6]

### Permissions by role

|Action|Student / Staff|Support|Admin|
|---|---|---|---|
|Create and track own ticket|Yes|Yes|Yes|
|Read another user's ticket or file|No|Yes|Yes|
|Change status and classify|No|Yes|Yes|
|Link, assign and resolve incidents|No|Yes|Yes|
|Read published updates|In audience|In audience|All|
|Manage notices and reports|No|Yes|Yes|
|Manage identities and roles|No|No|Yes|

### Keep campus Staff separate from Django is_staff

Student and Staff are requester groups. Django is_staff controls Admin access. Only designated administrators receive it and the corresponding model permissions. Seed at least two independent requesters for access tests. Use the same session for authorized Admin navigation.

### Request boundary

Use POST login and logout, an HttpOnly session cookie and a CSRF token supplied through Django's standard mechanism. Use Secure cookies under HTTPS. Return only public account fields and capabilities from /api/me/. Reject inactive accounts and invalidate access on logout.

Apply requester filtering before pagination. Check the parent ticket for detail, history, upload, download and follow-up requests, including direct URL access. A guessed foreign ID returns 404. A known prohibited operation returns 403. Never trust a client filter to establish ownership.

> Keep the Frappe API secret on the server. Restrict the integration account to approved DocTypes and methods. Keep admin credentials separate from demo requester accounts.

## 9. Creation and private evidence
### Ticket submission

React creates a submission UUID once per form attempt. Validate and trim title, description and category. Show the account email as a read-only required field. Django validates email syntax and equality with the authenticated account. Set the owner UUID server-side. Reject unknown categories and incompatible subcategories.

Map title to subject, email to raised_by and category to ticket_type. Verify the installed metadata and any required contact fields on Day 1. Treat input as plain text and escape before writing to rich text fields. Create an Open HD Ticket and its first event together.

### When a response is lost

- Same user and key → Same payload → Return original ticket

- Same user and key → Changed payload → 409 key conflict

- New submission → New UUID → Create independently

Compute the digest from a stable serialization of normalized core fields, excluding attachments. Enforce uniqueness in the database. After a concurrent uniqueness conflict, roll back the failed attempt and read the committed winner in a fresh transaction. Never create a second ticket on an ambiguous timeout.

### Optional image evidence

After creation, send one multipart upload per image through Django. Use a stable upload ID and a maximum of five files per ticket, each up to 5 MiB. Accept single-frame JPEG, PNG and WebP. Check file and request limits, decoded type, pixel count and dimensions. Proposed ceiling is 20 megapixels. Reject malformed files, strip metadata and re-encode safely. [9, 10]

Use private Frappe File records. Recheck ownership and count under lock before attaching. Serve through Django using the ticket and file IDs. Reject files belonging to another ticket. Show failed uploads separately with Retry. Never retry the whole ticket for an attachment error.

> Warn requesters to remove passwords and personal details from screenshots. Do not publish attachments in notices or incident reports.

## 10. Ticket state and write integrity
### Configure Helpdesk first

In HD Ticket Status, enable or create the exact agent label In Progress with the Open status category. Verify Open and Resolved, set the creation default to Open and check for overrides. Preserve other framework-required statuses. Restrict this application to the three exposed labels. Export the configuration or supply a repeatable patch. [4]

- Open → Start work → In Progress

- In Progress → Nonblank note → Resolved

- Resolved → Issue persists → New linked ticket

### A single transition operation

|Step|Required behavior|
|---|---|
|1   Authorize|Django checks support access, ticket scope, submitted revision and target format. Trim whitespace. Reject an empty resolution note before calling the write method. Frappe checks current state while holding the ticket lock.|
|2   Lock|Call one private Frappe POST. Lock the ticket row and reload the current revision. Check operation ID before rejecting a stale retry. Return the stored result for an identical replay.|
|3   Validate|Recheck expected revision, allowed transition, incident batch ownership and note inside the transaction. Reject all other edges, including self-transitions.|
|4   Write|Use the document save path. Increment revision, append the event and persist the operation result together. Include the actor UUID, timestamp and final note.|
|5   Commit|Return success only after Frappe accepts the transaction. Let exceptions propagate for rollback. Never commit between the ticket save and event insertion. [7]|

### Reconciliation

An ambiguous timeout requires a fresh read by operation ID. If the latest event and ticket disagree, block further application changes and alert support. Investigate external edits. Never silently fabricate a past event. The demo uses the application for all status changes.

## 11. Duplicate detection
A retry repeats one operation. Two independent complaints may describe one incident. Keep both records and their private timelines. The matching engine suggests links only to authorized reviewers.

### Candidate selection

Compare an incoming report with unresolved standalone tickets and active incidents. Start with the same service, category or location. Include a recent cross-category text search to catch misclassification. For the demo, evaluate all active candidates in pages when feasible. Exclude self, rejected unchanged pairs and resolved incidents. Rank once per incident.

### Reproducible ranking rule   /   v1

Normalize Unicode and whitespace, lowercase text and standardize Wi-Fi variants. Preserve error codes, negations and meaningful building names. Fit TF-IDF word unigrams and bigrams on a fixed candidate snapshot, then transform the query. Use cosine similarity on normalized vectors. Empty vocabulary yields no text evidence. [11]

|Signal|Weight|Value between 0 and 1|
|---|---|---|
|Text similarity|0.50|Cosine of title and description vectors|
|Category|0.15|1 for same normalized type, otherwise 0|
|Subcategory|0.15|1 for same known subtype, otherwise 0|
|Location|0.10|1 same, 0.5 overlapping area, 0 conflicting|
|Time|0.10|max(0, 1 - hours apart / 24) using latest related activity|

Compute 100 times the weighted sum divided by the sum of available weights. Drop unknown optional evidence from both sums. Missing text or conflicting service identity always requires human review. Record input values and model version.

> At 85 or higher, suggest bulk confirmation. At 65 to under 85, request review. Below 65, keep separate with manual search available. These starting thresholds are uncalibrated scores, never probabilities.

## 12. Review and calibration
### Worked example

A student reports a portal 503 error. The existing exam portal incident has an illustrative cosine score of 0.86, the same category and subtype, a partly overlapping location and a time score of 0.90.

> 100 × (0.50 × 0.86 + 0.15 + 0.15 + 0.10 × 0.50 + 0.10 × 0.90) = 87

The reviewer sees the five contributions, previews the candidate privately and confirms or rejects the association. A matching score cannot authorize another user's data or close a complaint.

### Review queue behavior

|Condition|Action|
|---|---|
|No incident yet|Review a cluster of similar standalone tickets. Select representatives, name the incident and confirm membership in one action.|
|Multiple strong candidates|Show the top five, tie-break by stable ID. Flag a gap under five points for individual review. Never link to both.|
|A match is wrong|Unlink with a reason. Preserve the ticket's current status and history. Recompute distinct reporter count and priority.|
|A complaint spans two problems|Keep the current issue on its ticket. Create a second authorized ticket for the other issue and retain a reference.|
|Scoring is unavailable|Keep the accepted ticket. Mark scoring pending, retry on refresh and preserve manual search.|

### How to test quality

Create fictional groups covering paraphrases, wrong categories, a shared symptom with different causes, negation, repeated locations, acronyms and unrelated lookalikes. Label expected incident IDs before tuning. Split by incident family to avoid the same outage leaking into both sets.

Report precision = correct suggested pairs / all suggested pairs. Recall = correct suggested pairs / all known related pairs. Also report top-five hit rate, sample counts and missed cases. Mark a zero denominator unavailable. Tune on development examples and evaluate the held-out groups once.

## 13. Dynamic priority calculation
Calculate priority in Django from five inputs on a 0 to 100 scale. Keep the input policy in one versioned configuration file. Return the explanation alongside the result.

|Input|Weight|Initial scoring rule|
|---|---|---|
|Severity S|30%|Minor inconvenience 20, degraded 50, blocked 80, complete outage 100|
|Criticality C|25%|Ordinary application 30, shared lab 60, campus identity or live exam system 100|
|Impact I|25%|100 × min(1, ln(1 + distinct reporters) / ln(301))|
|Urgency U|10%|Routine 20, deadline within a day 60, active exam or critical deadline 100|
|Age A|10%|min(100, elapsed open hours / 48 × 100)|

> Base = 0.30S + 0.25C + 0.25I + 0.10U + 0.10A

### Mapping and overrides

Use the unrounded score. Urgent starts at 80, High at 60, Medium at 35 and Low below 35. For a blocked live examination, enforce Urgent. Raise unresolved incidents after 48 hours to at least Medium and after 96 hours to at least High. These floors prevent age from becoming irrelevant.

Recompute when membership or severity changes and on queue refresh using a single UTC timestamp. A scheduled refresh may call the same scoring service later. Persist changed decisions with expected revision. Manual overrides require actor, reason and expiry. Apply the critical floor last. Preserve both computed and effective bands.

### Example with twelve reporters

S = 80, C = 100, I = 44.94, U = 100 and A = 0 yield approximately 70.24. The live-exam floor raises High to Urgent. Twelve reporters can represent a wider disruption. The formula measures reported impact only.

> The weights, age floors and 300-reporter saturation point are proposed defaults. Test boundary values and obtain support-team feedback before real-world use.

## 14. Incident ownership and bulk work
### Incident workflow

- Open → Assign and start → In Progress

- In Progress → Freeze membership → Resolving

- Resolving → All items succeeded → Resolved

A support member confirms a new incident, records the affected service and selects an active agent. Log reassignment with actor and time. A ticket can join only an Open or In Progress incident. Starting work transitions linked Open tickets through the ordinary transition service. Do the same for late joins to an active investigation.

### Safe collective resolution

|Phase|Behavior|
|---|---|
|Preflight|Check a nonblank note and preview affected tickets. Require every eligible member to be In Progress. If any are Open, finish Start work first. Exclude previously resolved records without rewriting history.|
|Snapshot|Lock incident and membership changes, compare revision, persist the item list and stable IDs, set Resolving and enqueue after commit. Return 202 and batch ID. [8]|
|Execute|Use a Frappe job per ticket with the shared transition logic. Lock, recheck membership and revision, then commit ticket, event and success marker atomically. Keep failed attempts separately after rollback.|
|Reconcile|Count committed outcomes. Requeue missing work and retry transient errors with the same item IDs. Require review for stale or invalid records. Expose pending, failed and completed counts.|
|Complete|Lock the batch, verify all items succeeded and finalize once. A failed batch stays visible. New complaints stay independent during resolution. Offer follow-ups for recurring symptoms.|

### Recovery example

If 185 of 300 items committed before a worker stopped, restart from persisted outcomes. Recheck the other 115 before retrying. A replay of a committed item must create no second event. Use a reconciliation command if the Redis enqueue failed after database commit.

## 15. Notices and incident reports
The support workspace publishes service information to authenticated campus users. Individual complaints remain private. A notice can describe an ongoing outage. A report explains a resolved incident.

### Publication contract

|Field or action|Rule|
|---|---|
|Kind|Notice or Report. Notice types cover announcements, outages, maintenance, investigation updates, restoration and urgent alerts.|
|Audience|All, Students, Staff or a specific department. Match the current server-side identity. Hide department-only posts when membership is unknown.|
|Draft|Support may create, edit and preview. Prefill service, title, report count and timestamps from the authorized incident response.|
|Publish|Require a reviewed title, body and audience. A report needs a resolved incident. Require publisher and publication time. Validate optional expiry after publication time.|
|Archive|Hide expired or archived entries on read. Pin selected active notices above other entries. Corrections preserve an audit record and show an updated timestamp.|

### Report template

Include a user-facing summary, affected services and areas, unique reporter count, verified start and restoration times, cause if confirmed, work performed and preventive steps. Show unknown times explicitly. The first complaint time is not automatically the outage start.

### Example of a safe update

> Exam portal access was restored at 11:20 IST. Students can sign in again. If the error continues, open your ticket and select Create follow-up. The cause is still under investigation.

Build the public response from an explicit field list. Exclude identities, screenshots, internal logs, credentials, private agent comments and sensitive diagnostic details. Require preview and explicit publication. Never publish raw resolution notes automatically.

## 16. API contract   /   tickets
Proposed browser contract v1. All /api/ routes require an active session. Use JSON except for multipart files. Represent IDs as strings, timestamps as UTC ISO 8601 and revisions as integers. Encode query parameters. Never expose the raw upstream document.

|Method and path|Input and output|
|---|---|
|GET /accounts/login/|Render CSRF-protected Django login. POST the form here. On success redirect to the role's default page. POST /accounts/logout/ ends the session.|
|GET /api/me/|Return uuid, email, display_name, groups and capabilities. Include no secret or password fields.|
|GET /api/categories/|Return allowed type names and valid subcategories, including Other. Use the same catalog in the serializer.|
|POST /api/tickets/|Require Idempotency-Key. Return 201 for creation or 200 on identical replay. Optional follow_up_of requires ownership of a resolved ticket.|
|GET /api/tickets/|Accept q, status, category, priority, incident, page and page_size. Default 20, cap 100. Return items and has_more. Default creation descending then ID descending. [12]|
|GET /api/tickets/{id}/|Return title, plain description, category, subtype, location, status, requester email, revision and evidence summaries. Check access first.|
|GET /api/tickets/{id}/history/|Return items in ascending sequence and a consistent flag. Events expose the revision, statuses, time and user-facing note.|
|PATCH /api/tickets/{id}/status/|Support sends status, expected_revision and resolution_note, plus operation key. Return updated status, revision and event.|
|POST /api/tickets/{id}/files/|Multipart file and upload_id. Return private attachment ID. GET /api/tickets/{id}/files/{file_id}/ streams authorized content.|

> Translate only approved filters and sorts. Use Frappe's limit_start and limit_page_length. Apply the ownership condition before fetching a page or counting results.

## 17. API contract   /   operations
Paths below are relative to /api/. Only authorized support or administrators can mutate operational records. Require expected_revision for updates and a stable operation key for replayable commands.

|Method and path|Contract|
|---|---|
|GET tickets/{id}/matches/|Ranked candidates, component breakdown, confidence band and scorer version. Support only.|
|PATCH tickets/{id}/classification/|Category, subtype, location and reason. Revalidate, audit and invalidate prior recommendations.|
|GET or POST incidents/|List by state, owner and priority or create from reviewed tickets. Accept title, service, severity, urgency and selected IDs.|
|GET or PATCH incidents/{id}/|Read detail or change assignee, severity, urgency or priority override. Return effective priority, source and revision.|
|POST incidents/{id}/members/|Send action link, unlink or reject, ticket IDs and reason. Validate membership while holding the incident lock. Return results per ID.|
|POST incidents/{id}/start/|Assign and begin work. Apply only allowed ticket transitions. Return progress reference for queued work.|
|POST incidents/{id}/resolve/|Supply resolution_note and expected_revision. Return 202 with batch_id. GET batches/{id}/ reads totals. POST batches/{id}/retry/ retries eligible unfinished work.|
|GET or POST publications/|Readers see audience-scoped published notices or reports. Support may request drafts or create one. Filter by kind.|
|PATCH publications/{id}/|Edit draft, publish, correct or archive. Validate state and permissions. Return current revision and timestamps.|
|GET health/|Return readiness without credentials, internal hostnames or raw errors. Use a bounded authenticated Frappe check.|

### Error vocabulary

Use 400 for invalid fields, 403 for denied session access or CSRF failure, 404 for inaccessible resources, 409 for stale state or key collision, 413 for oversized uploads, 429 for throttling and 503 for unavailable dependencies. Translate timeouts to 504 and reconcile uncertain writes.

## 18. Contract examples and failure paths
### Create an independent ticket

> POST /api/tickets/    Idempotency-Key: 7be8fe64-4c67-4d06-8f10-c302b503b8e9

> {"title":"Exam portal returns 503","description":"Sign-in fails in Lab 2","category":"Academic Systems","subcategory":"Examination portal","location":"Lab 2","requester_email":"student01@example.com"}

> 201   {"id":"101","status":"Open","revision":1}

The browser generates the key and retains it while retrying the same attempt. The server derives the requester UUID. Images are uploaded after this step. The requester can immediately see the saved ticket.

### Change status twice

> PATCH /api/tickets/101/status/   {"status":"In Progress","expected_revision":1}

> PATCH /api/tickets/101/status/   {"status":"Resolved","expected_revision":2,"resolution_note":"Verified portal access from Lab 2."}

Use a different operation key for each distinct command. On success the latest revision is 3 and the timeline contains creation, start and resolution. A fresh browser session must see the same sequence.

### Reject an invalid request

> 409   {"error":{"code":"INVALID_TRANSITION","message":"Start work before resolving this ticket.","request_id":"req-1024"}}

|Failure|Client and server behavior|
|---|---|
|Two agents edit revision 2|One update wins. The other receives 409 and reloads before making another decision.|
|Frappe unavailable|Preserve the form in memory. Show a retry message. Do not store a fallback ticket in Django.|
|File upload fails|Show the saved ticket ID, identify failed files and retry those IDs only.|
|Queue stalls|Show the last persisted totals and the time checked. Resume through reconciliation. Never display speculative completion.|

## 19. Frontend design system
Use an original monochrome light interface with a quiet sidebar, generous spacing, legible typography and one obvious primary action per screen. Dense support tables and a focused requester form share the same visual language.

|Token|Implementation target|
|---|---|
|Canvas / surfaces|White #FFFFFF, sidebar #F7F7F7, hover #EFEFEF. Dividers #E4E4E4. Use darker outlines for essential controls.|
|Text and actions|Primary #171717, secondary #595959. Black primary button with white label. Outline secondary actions. Use visible text and symbols for errors and state.|
|Typography|System sans-serif. Page heading 28/36 px, section 20/28, body 16/24, table 14/20. Use tabular numerals for scores and counts.|
|Layout|Desktop rail 224 px, content max 1180 px, form max 720 px, spacing 4/8/12/16/24/32 px, 10 px controls and 14 px panels.|
|Interaction|150 ms hover and focus changes, 200 ms drawer transitions. Honor reduced motion. Keep targets at least 44 px high. Restore focus after closing dialogs.|
|Responsive|Below 900 px collapse navigation. Below 640 px stack fields, use list cards and full-screen detail. Preserve status and primary actions without horizontal scrolling.|

### Shared components

AppShell, RoleNavigation, TicketForm, FilePicker, FilterBar, TicketList, HistoryTimeline, ScoreBreakdown, ReviewDrawer, BatchProgress, PublicationEditor and ConfirmDialog. Build reusable empty, loading, permission-denied and retry states.

### Client rules

Keep filters in the URL, transient form state in React and session data in context. Use an Axios instance with relative /api/ base, CSRF header and timeouts. Cancel stale searches. Never automatically retry POST without an operation key. Clear private state on logout.

## 20. Requester experience
Wireframe: left navigation | title, category, subtype, description, image picker, account email | Submit ticket

### Report an issue

Route /tickets/new. Keep the email visible and read-only. Validate category and dependent subtype together. A file picker supports keyboard input, drop, previews and removal. Show upload progress per file. The user can report an issue even if an incident notice already exists.

### Track a ticket

Route /tickets lists only owned tickets, newest first. Keep applied filters when opening /tickets/{id} and returning. Show title, description, current state, private image previews, status changes and the user-facing resolution note. For a resolved ticket, offer Create follow-up with a visible parent reference.

### Read campus updates

Routes /notices and /reports show applicable published entries. Pin active notices above older ones. Display a clear empty state if none apply. Never expose other requesters' ticket lists, attachments or complaint text.

## 21. Support experience
Wireframe: left navigation | incident summary, ranked ticket rows, score breakdown | Reject or confirm link

### Review and decide

Route /support/review. Show ranked candidate incidents and unmatched tickets. Allow preview of component scores, reasoned rejection and multi-select confirmation. Show counts of all selected items and conflicts before saving. Make Unlink available for incorrect associations.

### Investigate and resolve

Route /support/incidents/{id}. Show owner, priority components, distinct reporters, linked tickets and activity. Preview the exact number of eligible and blocked tickets. Confirm the shared resolution note before starting. Poll batch progress while active and stop on completion or navigation.

### Publish or administer

Use /support/publications for notice and report drafts, audience selection, preview and publishing. Link administrators to /admin/ for account and role management. Use a branded header and optimized search fields there. Keep support actions inside React.

## 22. Deployment and recovery
### Day 1 compatibility checks

Start from the upstream Helpdesk instructions and Frappe Docker examples [2, 3, 13]. Inspect the actual dependency list, image tags and site host routing. Pin matching Framework and Helpdesk commits. Build the custom app into the environment used by both web and workers. Record build and install commands as executed.

|Check|Evidence to capture|
|---|---|
|Host|On Fedora check Docker Compose, CPU, free memory, disk and port availability. Measure with docker stats at idle and during batch work. No GPU requirement or measured minimum RAM is assumed.|
|Bootstrap|Bring up MariaDB and Redis. Initialize the site, install Helpdesk and campus_ops with their dependencies, migrate and verify the installed app list. Start workers and scheduler with the same site configuration.|
|Access|Run Django migrations in campus_auth only. Configure a private least-privilege integration credential and demonstrate one authenticated HD Ticket read and write.|
|Configuration|Capture bench version, installed site apps, git revisions, dependency locks and image digests. Verify In Progress and demo categories after re-running setup.|

### Environment contract

Keep DJANGO_SECRET_KEY, DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD, FRAPPE_BASE_URL, FRAPPE_API_KEY and FRAPPE_API_SECRET in server-side environment files. Supply empty placeholders and setup instructions in .env.example. Exclude .env, site secrets, backups and uploaded evidence from Git.

### Persistence and restore

Back up the site using bench --site campus.local backup --with-files and separately dump campus_auth with mariadb-dump. Keep protected copies away from live volumes, including required configuration keys. Restore both into a disposable environment, verify user UUIDs, ticket events and a private file, then reconcile pending work. [14]

## 23. Verification matrix
Use independent fictional accounts and a disposable Frappe site. Record observed results, commands, versions and failures. The rows below are expected outcomes. Manual review is sufficient for the assignment. Automate backend invariants first.

|Test / scope|Procedure and pass condition|
|---|---|
|T01   R01|Create a valid ticket and read it in Helpdesk. Confirm Open, type and requester. Submit missing fields and invalid email directly to Django. Expect 400 and no record.|
|T02   R02|Load more than 20 tickets. Combine category and status filters. Verify newest first, stable paging, details and ownership.|
|T03   R03|Try Open to Resolved, then start properly and submit spaces as a note. Both invalid calls leave status and history unchanged. Resolve with a note.|
|T04   R04|Force event insertion failure in a test transaction after the status save. Read again independently. Neither change persists. Retry successfully, then race two updates at the same revision. One event wins.|
|T05   R05|Use browser Network tools. All ticket requests, including files, go through Django. Stop Frappe. Expect a bounded error, no fabricated ticket. Retry a lost response with the same key.|
|T06   E01/E02|Second student tries another ticket and its file. Deny both. Check a support account can inspect them. Reject bad content, a sixth file and excessive dimensions.|
|T07   E03/E04|Run held-out labeled pairs, log misses and component scores. Test exact band cutoffs, duplicate reporters, age floors, override expiry and an urgent exam.|
|T08   E05|Stop a worker mid-batch and resume. Verify one valid event per transition and reconcile totals. Reject link changes during Resolving.|
|T09   E06|Try to read a draft, expired post and another department's notice as a student. Verify no private evidence in published output.|
|T10   R06|Clone into a clean directory with fresh volumes. Follow only README. Seed twice, verify stable counts and complete T01 through T05.|

## 24. Implementation roadmap
Protect the last day for verification, documentation and recording. The estimates assume three coding days and an available development environment. Stop adding polish if an exit check fails.

### Day 1   /   Prove the full ticket path

M0. Bring up Frappe, confirm versions, configure statuses and categories, create a ticket and read it back. Capture setup evidence. Do this before committing to unverified native field names.

M1. Add Django groups, UUIDs, sessions, role checks and a private Frappe adapter. Implement create, list, filters and details. Add one minimal React form immediately to expose proxy and CSRF issues.

M2. Implement the atomic transition method, persisted history and replay behavior. Exit when T01-T05 pass for a standalone ticket. Keep the two invalid action examples for the video.

### Day 2   /   Build the backend differentiators

M3. Implement and test matching and dynamic priority as independent Python functions. Add review decisions, assignment and membership. Save the scoring breakdown and sample data.

M4. Add durable batch items, workers and reconciliation. Integrate private uploads, one shared publication schema and permission checks. Exit after a reviewed incident survives an interrupted batch without duplicate events.

### Day 3   /   Connect and rehearse

M5. Finish requester and support screens using the same components. Add image retry, notice and report views, Admin navigation and progress polling. Run the role matrix and full regression. Freeze features before the final evening.

### Day 4   /   Deliver

M6. Verify a fresh clone early, document exact commands, finish both AI entries, rehearse, record, review the video and verify repository access. Leave time for setup fixes.

> If M0 slips, reduce styling and automation first. Preserve the required workflow, authorization, both scoring algorithms and write integrity. Document any unfinished enhancement honestly.

## 25. Coding model handoff
Store this Markdown specification under docs/ in the project. Keep a short docs/PROGRESS.md containing last successful milestone, version pins, current blockers, changed contracts and test evidence. Never present planned files as already implemented.

### Repository map

|Location|Ownership|
|---|---|
|frontend/src/|api/, components/, pages/, auth/, styles/ and routes. JavaScript and JSX only. Commit package-lock.json.|
|backend/|manage.py, config/, accounts/, core/, tickets/, incidents/, publications/ and tests/. Keep the HTTP adapter in core/ and pure scorers in incidents/.|
|frappe_extension/campus_ops/|Versioned installable Frappe app, DocTypes, field fixtures, setup patches, API methods, transaction helpers, jobs and integration tests.|
|scripts/ and root|Bootstrap, fictional seed, reconciliation and backup helpers. Include compose.yaml, .env.example, README.md, AI_USAGE.md and docs/.|

### Reusable prompt for each step

> Read this synopsis, the assignment, existing repository and progress log. Implement only the next incomplete milestone. Identify its requirement IDs and acceptance tests. Inspect installed Frappe metadata before changing field mappings. Keep all ticket writes in Frappe and browser calls in Django. Preserve JavaScript, Axios, the role boundaries and both scoring formulas. Run the relevant tests. Report changed files, commands, observed outcomes, unresolved risks and the next milestone. Update the progress log. Do not invent a passing test or replace Frappe with mock persistence.

### Decision control

Use the assignment for mandatory behavior, then this spec for selected enhancements. If an installed dependency conflicts with a proposal, document the evidence and smallest compatible change. Maintain the tested version map. Keep sample payloads, migrations and tests synchronized with every approved contract change.

## 26. Delivery and demonstration
### Fictional seed scenario

Create student01, student02, staff01, support01 and admin01 accounts with example.com addresses. Include two departments, multiple types, all three ticket states, an independent login issue, several portal paraphrases, an unrelated Wi-Fi fault, one draft and one published notice. Supply an optional 300-reporter fixture for bulk tests. Seed by stable keys so reruns are safe.

### Twenty-minute recording plan

|Time|What to show|
|---|---|
|00:00-05:00|Show running services, Frappe versions, In Progress configuration, categories and the Django connection. Hide all secrets.|
|05:00-08:00|Create, filter and open a ticket. Demonstrate a rejected transition, start work, reject a blank note, resolve and refresh the timeline.|
|08:00-11:00|Trace the browser request through Django to Frappe. Explain the atomic write and show rollback evidence.|
|11:00-15:00|Explain both AI examples, actual prompts, what changed and how each outcome was verified.|
|15:00-19:00|Show private evidence, duplicate review, priority reasons, collective progress and published updates. Show only working features.|
|19:00-20:00|Point to the README, seed command and limitations. Summarize the main trade-off.|

### Submission checks

Submit one accessible GitHub repository. Include source, Frappe configuration, sample loader, setup and run instructions, actual versions, consistency explanation and reviewer checklist. Verify private access if applicable. Keep screenshots, recordings and commits free of credentials.

AI_USAGE.md needs one programming and one non-programming example. Record representative prompts, accepted or changed outputs, relevant paths and verification. Include an actual judgment call. A useful candidate is correcting a two-write status update after a rollback test.

> The brief labels the session 20 minutes but its segments total 25 including Q&A. This recording outline is a proposal. Confirm whether a recording is accepted and remain ready for discussion.

## 27. Research and decision index
The assignment governs scope. Official documentation informs implementation. Scores, ports, scheduling, limits and custom records are project decisions. Verify behavior against the installed commits before relying on it.

1. [Assignment / Software Developer Internship 2026-27](https://docs.google.com/document/d/1Wx2sUH9kY9iD32wm2a5tHspoQs5Z6GMeWVdb6O8xIyk/edit)

2. [Frappe Framework / installation matrix](https://docs.frappe.io/framework/user/en/installation)

3. [Frappe Helpdesk / setup and branch compatibility](https://github.com/frappe/helpdesk)

4. [Helpdesk / ticket status labels and categories](https://docs.frappe.io/helpdesk/ticket-status)

5. [Django 5.2 / accounts, groups and sessions](https://docs.djangoproject.com/en/5.2/topics/auth/default/)

6. [Django REST Framework / session authentication and CSRF](https://www.django-rest-framework.org/api-guide/authentication/)

7. [Frappe Framework / database transactions](https://docs.frappe.io/framework/user/en/api/database)

8. [Frappe Framework / background jobs and enqueue after commit](https://docs.frappe.io/framework/user/en/api/background_jobs)

9. [Frappe Framework / file attachments](https://docs.frappe.io/framework/user/en/desk/attachments)

10. [OWASP / file upload controls](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)

11. [Scikit-learn / TF-IDF vectorizer](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html)

12. [Frappe Framework / REST filters and pagination](https://docs.frappe.io/framework/user/en/api/rest)

13. [Frappe Docker / MariaDB service configuration](https://github.com/frappe/frappe_docker/blob/main/overrides/compose.mariadb.yaml)

14. [Frappe Bench / backup including site files](https://docs.frappe.io/framework/user/en/bench/reference/backup)

### Final decision register

AD-01 and AD-02 cover sessions and ownership. AD-03 and AD-04 cover state transitions and replay. AD-05 and AD-06 cover assignment and follow-ups. AD-07 and AD-08 cover actor-aware events and API errors. AD-09 and AD-10 cover paging and recovery. AD-11 and AD-12 cover testing and reproducibility.


## Appendix A — Service connections

```mermaid
flowchart TD
React["React"] -->|"Axios /api/"| Django["Django"]
Adminbrowser["Admin browser"] -->|"/admin/"| Django["Django"]
Django["Django"] -->|"Accounts + sessions"| Djangodatabase["Django database"]
Django["Django"] -->|"Private requests"| FrappeAPI["Frappe API"]
FrappeAPI["Frappe API"] -->|"Document writes"| Sitedatabase["Site database"]
FrappeAPI["Frappe API"] -->|"Evidence"| Privatefiles["Private files"]
FrappeAPI["Frappe API"] -->|"After commit"| Redis["Redis"]
Redis["Redis"] -->|"Job ID"| Frappeworker["Frappe worker"]
Frappeworker["Frappe worker"] -->|"Status + event"| Sitedatabase["Site database"]
```

The browser uses one origin. Django validates each request and calls the private Frappe integration. Browser responses return through Django.
The two database nodes share one MariaDB server. Each application uses separate credentials. The worker shares the Frappe site and code version.
Redis carries jobs. Frappe stores the durable work list. A reconciliation command can enqueue unfinished items after an interruption.

## Appendix B — Entity relationships

```mermaid
flowchart TD
Account["Account"] -->|"1 : N requester"| Ticket["Ticket"]
TicketType["Ticket Type"] -->|"1 : N category"| Ticket["Ticket"]
Incident["Incident"] -->|"0..1 : N group"| Ticket["Ticket"]
Ticket["Ticket"] -->|"1 : N"| Event["Event"]
Ticket["Ticket"] -->|"1 : N"| File["File"]
Ticket["Ticket"] -->|"follow-up"| Ticket["Ticket"]
Incident["Incident"] -->|"0..1 : N"| Publication["Publication"]
Incident["Incident"] -->|"1 : N"| Batch["Batch"]
Batch["Batch"] -->|"1 : N"| Item["Item"]
Ticket["Ticket"] -->|"1 : N"| Item["Item"]
Ticket["Ticket"] -->|"1 : N"| Review["Review"]
```

Account belongs to Django. The requester UUID is an application reference. It survives email changes and must be retained when restoring accounts.
Each ticket may belong to one active incident. A report always references an incident. A general notice may stand alone. Follow-up links reference resolved parent tickets.
Each batch item relates one ticket to one batch. Enforce a unique pair. Preserve historical events independently of subsequent incident reassignment.
