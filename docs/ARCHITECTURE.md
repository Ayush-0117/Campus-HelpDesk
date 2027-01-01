# Architecture

Campus Helpdesk has one browser origin and two application boundaries. React renders the requester and Support workspaces. Django authenticates the browser, applies the REST contract and calls real Frappe Helpdesk over a private server connection. Frappe owns work records. Django and Frappe use separate credentials and logical databases on one MariaDB server. Redis supports Frappe's worker and scheduler. The Django rate limiter can also use a separate Redis cache in the private staging profile. [System diagram](../README.md#architecture) · [Compose services](../compose.yaml)

## Browser and API

| Area | Responsibilities |
| --- | --- |
| Requester portal | `/tickets`, `/tickets/new` and `/tickets/:id` show the list, report form and private history. Students and Staff share these routes. `/notices` and `/reports` show eligible publications. |
| Support portal | `/support`, `/support/tickets`, `/support/review`, `/support/incidents` and `/support/publications` cover triage, duplicate review, incidents and publication. |
| Admin | Django Unfold serves the account and roster tools and hosts a separate React workspace at `/admin/support/`. Its `/admin/api/` routes add the Admin gate and reuse operation handlers. Admin accounts sign in at `/admin/login/`. |
| Transport and state | Axios sends same-origin requests to `/api/` or `/admin/api/` with Django's CSRF token on writes. Search, paging and filters use the URL where appropriate. Pending requests can be aborted when the route or selection changes. The submit form keeps only the pending operation UUID in per-account tab storage. Reload recovery can find the saved ticket. Images in the form need to be selected again after a reload. |
| Django REST API | Ticket serializers validate inputs, the session supplies requester identity, and each view scopes roles, objects and fields. A shared Frappe client applies bounded requests and response limits. Central error mapping returns controlled validation, conflict or unavailable responses and a request ID. |

[React routes](../frontend/src/App.jsx) · [Axios client](../frontend/src/api.js) · [Submit and recover](../frontend/src/NewTicket.jsx) · [Django routes](../backend/config/urls.py) · [Serializers](../backend/tickets/serializers.py) · [Frappe adapter](../backend/core/frappe_client.py) · [Error mapping](../backend/core/errors.py)

## Identity, data and evidence

Django stores accounts, Groups, sessions, campus UUIDs and roster eligibility. Student and Staff registration matches the exact eligible campus ID and email and creates the account and group in one database transaction. The campus Staff role grants requester access. Account administration uses Django's Admin permission. Django applies requester ownership to list, detail, history, follow-ups and files. An out-of-scope requester receives 404 for another requester's ticket. The dedicated Frappe Agent has broader native read/write permissions, so its protected credential is used only inside the Django-to-Frappe boundary. [Role checks](../backend/accounts/permissions.py) · [Roster signup](../backend/accounts/enrollment.py) · [Agent provisioning](../scripts/provision_m0.py)

| Frappe DocType | Stored data and relationships |
| --- | --- |
| `HD Ticket`, `HD Ticket Type`, `HD Ticket Status` | Native subject, description, requester email, category and status. Campus fields hold the owner UUID, owner-scoped submission key and input digest, revision, subtype, optional location, custom Other label, optional parent follow-up and incident links, triage, review state and saved priority. |
| `Campus Ticket Event` | Ticket link, sequence, old and new status, time, actor UUID, operation ID and resolution note. Unique keys on ticket/sequence and ticket/operation ID enforce event integrity and replay. |
| `File` | Private files attached to a ticket, with a source-byte digest used in retry checks. Evidence remains in Frappe's persistent private site storage. |
| `Campus Incident`, `Campus Review Decision`, `Campus Incident Audit` | An incident groups ticket links and records state, assignee, revision and priority. Review decisions retain match context and score information. Audit records preserve operational decisions and actors. |
| `Campus Batch`, `Campus Batch Item` | A batch records the incident, requested state change and progress. Items record ticket, expected revision, stable operation ID, attempts and outcome. A unique batch/ticket key prevents duplicate membership. |
| `Campus Publication` | Draft, published and archived notices or reports, with audience, optional incident link and reviewed facts. Publication actions are audited separately. |

The submission key is unique in Frappe. Workload indexes cover owner/status/creation, event status/time, incident state/time and assignee, batch outcome, and publication kind/state/pin/time. [Ticket field configuration](../scripts/m1/configure_ticket_fields.py) · [Campus Ops fields and indexes](../frappe_extension/campus_ops/install.py) · [DocType schemas](../frappe_extension/campus_ops/campus_ops/doctype/)

Django authorizes every evidence upload and download against the ticket. The upload endpoint validates and re-encodes up to five still JPEG, PNG or WebP images per ticket, at most 5 MB each. Frappe checks the upload operation ID and count under the ticket lock. The browser retrieves evidence through the scoped Django file endpoint. Published reports omit images and private notes. [Django evidence endpoints](../backend/tickets/evidence.py) · [Frappe file handling](../frappe_extension/campus_ops/files.py)

## Ticket creation

```mermaid
sequenceDiagram
    participant R as React
    participant D as Django API
    participant F as Frappe Helpdesk
    R->>D: POST tickets with CSRF and operation UUID
    D->>D: Validate fields and derive owner and email
    D->>F: Look up owner-scoped key and check ticket type
    alt New submission
        D->>F: Create Open HD Ticket and initial event
        F-->>D: Commit and return ticket ID
    else Same key and payload
        F-->>D: Return matching existing ID
    end
    D-->>R: Return ticket ID, status and revision
```

Django fingerprints validated input. Reusing the same owner-scoped key with different data returns a conflict. A missing response or a concurrent create can trigger a bounded lookup of the same key. A new report and its creation event share a Frappe transaction. Attachments use subsequent calls, so the ticket can survive an upload failure and images can be retried separately. [Create and lookup](../backend/tickets/views.py) · [Frappe creation](../frappe_extension/campus_ops/tickets.py)

## Status transition

```mermaid
sequenceDiagram
    participant R as Support UI
    participant D as Django API
    participant F as Frappe Campus Ops
    R->>D: PATCH status with revision, operation UUID and note
    D->>D: Check role, ticket scope and input
    D->>F: Invoke transition
    F->>F: Lock linked incident if present, then ticket
    alt Matching recorded operation
        F-->>D: Return stored result
    else New valid operation
        F->>F: Validate full history and revision
        F->>F: Save ticket and append event in one transaction
        F-->>D: Commit and return event
    else Conflict or write failure
        F-->>D: Reject command or roll back failed write
    end
    opt Upstream response is uncertain
        D->>F: Read result by the original operation in a private JSON body
        F-->>D: Return stored result if present
    end
    D-->>R: Project result or error
```

The allowed sequence is Open → In Progress → Resolved. Frappe checks the contiguous event chain, note consistency and expected revision under the lock. Resolution also checks the last modification used to compute final priority. Two writers using the same revision cannot both apply a new transition. Replay compares the original operation data before validating the ticket's current revision. A mismatch between native status and history blocks application writes for review. The test harness deliberately fails the history insert after the status save and reads the old state through a separate connection. [Django workflow](../backend/tickets/workflow.py) · [Frappe transaction](../frappe_extension/campus_ops/tickets.py) · [Rollback and concurrency results](TESTING.md#live-failure-and-recovery-evidence)

## Incident operations

**Duplicate ranking.** Version `match-v1` combines TF-IDF cosine similarity (50%), category (15%), subtype (15%), location (10%) and time proximity (10%). Missing evidence reweights the available components. Candidate scans are capped at 525 active incidents and 525 standalone tickets, and the UI identifies a capped snapshot. Thresholds of 65 and 85 are provisional. Support can search manually, reject a candidate or confirm a link. Confirmation preserves each reporter's ticket and history, stores score details and audits the action. [Matcher](../backend/incidents/matching.py) · [Review and incident API](../backend/incidents/views.py) · [Fictional fixture results](TESTING.md#incident-priority-and-publication-checks)

**Priority.** Version `priority-v2` weights severity, service criticality, distinct-reporter impact, urgency and age at 30%, 25%, 25%, 10% and 10%. Impact grows logarithmically. Bands begin at 35, 60 and 80 for Medium, High and Urgent. Active work retains a Medium floor at 48 hours, High at 96 hours and Urgent for a blocked live exam. Support overrides expire and respect these floors. Resolution saves a final snapshot. The board sorts and filters by saved priority for consistent paging. The incident detail also shows a current evaluation. Explicit refresh handles bounded due work and labels an estimated remaining count if a recount is unavailable. [Scorer](../backend/incidents/priority.py) · [Saved queue and due rules](../frappe_extension/campus_ops/dashboard.py)

**Batch work.** Support previews membership and confirms the start or resolution command. Frappe persists the batch and item snapshots before queueing. The worker processes up to 20 items per job and commits each successful status, history and outcome together via the individual transition path. Redis delivers work, while the batch and items in MariaDB record progress. Support can reconcile an interrupted batch, page failures, retry an item at its current revision or abort remaining work. Already committed changes stay recorded. Incident closeout also handles the case where all members were resolved individually. [Worker and recovery](../frappe_extension/campus_ops/batches.py) · [Batch UI](../frontend/src/BatchWork.jsx)

**Publications.** A report preview derives a limited set of facts from a resolved incident. Publishing validates those facts under locks, with a review token for newly reviewed content. A changed fact or edit requires another review. Recipients see the audience-filtered publication rather than underlying tickets or audit notes. [Publication rules](../frappe_extension/campus_ops/publications.py)

## Tradeoffs and operating limits

The installation is single-host. Durable records make job recovery possible after an interruption. Queue latency, site availability and backups still depend on the local operator. Batch commits are per ticket. There is no cross-database transaction between Django accounts and Frappe work records. Local HTTP over a private network is suitable for fictional demo data. The optional staging profile adds HTTPS and a production server configuration. Platform checks, fixture limits and outstanding release verification are recorded separately. [Setup and staging](SETUP.md) · [Verification limits](TESTING.md#remaining-delivery-checks)
