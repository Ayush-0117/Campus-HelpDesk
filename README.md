# Campus Helpdesk

Campus Helpdesk is a web app for reporting campus problems, such as an inaccessible exam portal or a broken lab workstation, and following them through resolution. Students and staff share a requester portal where they can submit reports and view their own tickets and history. Support works across the campus queue, validates reports and records resolutions. Administrators use a separate Django Unfold workspace for account and roster management and authorized helpdesk operations.

The core internship assignment is to create, find and resolve tickets in real Frappe Helpdesk through a React interface and a Python API. The repository includes a local demo with fictional accounts and tickets. Incident coordination and private evidence are optional capabilities. [Assignment requirements](docs/ASSIGNMENT.md)

## Quick start

Install Docker Desktop with Linux containers on Windows or macOS, or Docker Engine with Compose v2 on Linux. Have Python 3 available on the host to generate local configuration. From the repository root, run the launcher for your operating system.

| Host | Command |
| --- | --- |
| Windows, Command Prompt or PowerShell | `scripts\start-windows-docker.bat` |
| macOS, Terminal | `bash scripts/start-mac-docker.command` |
| Linux, Terminal | `bash scripts/start-linux-docker.sh` |
| Fedora 45 x86-64, native alternative | `bash scripts/start-linux-native.sh` |

The Docker launcher creates a private `.env` if needed, builds the images and pinned Frappe apps, initializes the site and runs the fictional seeder. On Windows, the tested Docker Desktop / WSL2 configuration allocates **4 GB RAM and 4 GB swap** for the first-time asset build (steady-state idle across all seven containers is ~680 MiB); see the `.wslconfig` snippet in [Setup and troubleshooting](docs/SETUP.md#troubleshooting-and-private-phone-access). Later starts reuse the initialized site and images. The native launcher checks for the required host tools and prepares the local runtimes. Windows and macOS should use Docker Desktop.

Open [the local app](http://127.0.0.1:8080). Sign in as `student01@example.com` to report an issue or as `support01@example.com` to work the queue. Use `admin01@example.com` at `/admin/login/`. The generated JSON maps account names such as `student01` to passwords. With Docker, open `private/demo-accounts.json` locally. The native launcher prints its credential-file path. To stop Docker, pass `--stop` to the same launcher. Stop the native processes with Ctrl+C. Both retain stored records. [Detailed setup and troubleshooting](docs/SETUP.md)

## Architecture

```mermaid
flowchart LR
    React["React requester and Support UI"] -->|Same-origin requests| Django["Django REST API and Unfold Admin"]
    Django -->|Private server API| Frappe["Frappe Helpdesk and Campus Ops"]
    Django --> Auth[("MariaDB · Django accounts")]
    Frappe --> Site[("MariaDB · Frappe tickets and history")]
    Frappe --> Files[("Frappe private evidence storage")]
    Frappe --> Redis["Redis queues and cache"]
    Redis --> Worker["Frappe worker"]
    Worker --> Site
```

React sends every ticket and evidence request through specific Django endpoints. Django derives the requester email and ID from the authenticated session, enforces access and projects the fields needed by the page. Frappe credentials stay on the server. MariaDB hosts separate logical databases and users for Django identity and Frappe records. Frappe owns ticket state, history and private evidence. [Architecture and API contract](docs/ARCHITECTURE.md) · [OpenAPI](docs/openapi.yaml)

## Core assignment workflow

Submit a title, description, category and subtype. Django validates these fields and the signed-in requester email, then maps the category to an HD Ticket Type. Frappe creates an Open HD Ticket and its creation event. The ticket list is newest first and supports combined category and status filters. The detail view shows ticket fields, current status and the timestamped events read from Frappe.

Support moves a ticket from **Open → In Progress → Resolved**. Resolving requires a trimmed, nonempty note. The API rejects a skipped, reversed or repeated transition. An identical retry with the original operation ID returns the saved result.

## Reliability and consistency

Each status request includes the displayed ticket revision and an operation UUID. The Frappe handler locks the relevant rows, checks for an existing result, validates the history and revision, then saves the status and appends its history event in the same Frappe transaction. If the event insert fails, the transaction rolls back. A stale revision is rejected, and the same key with changed inputs conflicts. [Django status endpoint](backend/tickets/workflow.py) · [Frappe transaction](frappe_extension/campus_ops/tickets.py) · [Forced rollback probe](scripts/m2/prove_rollback.py)

If a response is lost, Django can look up the committed result using the same operation ID. The report form can recover a saved submission after a reload in the same tab. Image uploads are separately retryable. Incident batches commit individual tickets and persist per-ticket outcomes so another worker can reconcile interrupted work. [Creation and recovery endpoint](backend/tickets/views.py) · [Live replay and concurrency tests](scripts/m2/check_live.py)

## Manual reviewer checklist

1. Start the demo, confirm readiness and sign in as the first fictional student. Submit a valid report. Try a missing title or description and confirm validation feedback.
2. Find the new Open ticket in the newest-first list. Combine category and status filters and open its detail. Check the network requests go to Django on the app origin.
3. Sign in as Support. Start work, then try a whitespace-only resolution note. Enter a meaningful note and resolve.
4. Refresh the detail or sign in again as the requester. Verify Open, In Progress and Resolved events, timestamps and the saved note. A second requester should be unable to open that ticket.
5. Use the disposable live checks to verify the server rejects skipped and repeated transitions, preserves state after a forced history failure and returns the original result on replay. [Reproduction commands and results](docs/TESTING.md)

## Technology and verification

The tested Framework and Helpdesk pins are Frappe **16.68.0** (`1e59ebb8121933131de8bea83d58e8e6c80ac43b`) and Helpdesk **16.4.0** (`251c77ee432d943c5bba371a517c7b3c858e8346`). The native tests used Python 3.14.11, Django 5.2.20, MariaDB 11.8.9, Redis 7.4.2 and Node 22.23.4. The frontend pins React 19.3.1 and Vite 8.4.6.

Native Fedora and Linux x86-64 Podman have live test evidence. Windows and macOS startup commands are provided. The recorded mobile browser runs used emulation. The exact delivery revision still needs a clean-clone rehearsal. [Version pins and platforms](docs/SETUP.md#versions-and-platforms) · [Verification record](docs/TESTING.md) · [AI usage](AI_USAGE.md)

## Optional features

Requesters can attach private images and open follow-ups to resolved reports. Support can review ranked duplicate suggestions, classify reports, link tickets to incidents, assign ownership and inspect priority scores. Incident batches support recovery and individual retries. Notices and reviewed incident reports expose approved content to their intended audience. [Operational design](docs/ARCHITECTURE.md#incident-operations)

### Private HTTPS staging

The isolated staging profile has setup and backup instructions in [Setup](docs/SETUP.md#private-https-staging). Its verification status is in [Testing](docs/TESTING.md#remaining-delivery-checks).

## Academic purpose

This project was created for academic purposes as part of the Software Developer Internship Assignment 2026–27.
