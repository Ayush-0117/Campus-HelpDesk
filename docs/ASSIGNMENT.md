# Assignment context for offline use

Source: [Software Developer Internship Assignment_2026-27](https://docs.google.com/document/d/1Wx2sUH9kY9iD32wm2a5tHspoQs5Z6GMeWVdb6O8xIyk/edit). This is a faithful working summary of the brief shared in the planning conversation. The issuer's original controls any discrepancy.

The goal is to demonstrate how Ayush builds and explains a working campus software helpdesk and how he independently checks AI output. Students and staff report issues. Support tracks resolution. Required flow is React JS → Python API → Frappe Helpdesk. The exact functional acceptance conditions R01–R06 are in section 2 of Campus_Helpdesk.md and AGENTS.md.

## What the reviewer must receive

- One accessible GitHub repository within one week of receipt. Grant reviewers access before the deadline if private.
- React and Python source, required Frappe configuration or customizations and a repeatable way to load fictional tickets.
- README.md with versions or commits actually used for Frappe and Helpdesk, configuration, setup and run commands, consistency explanation and a short manual verification checklist. Moving branches alone are insufficient. Verify from a fresh clone.
- .env.example with placeholders and instructions for configuring private access to Frappe.
- AI_USAGE.md with two short examples, one programming and one other task. Each needs a representative prompt, decisions, verification and relevant file pointers. At least one needs a genuine instance of human judgment changing the outcome.

A single shared demo interface and manual verification are sufficient. Login, email notifications, SLA configuration, public deployment and a separate PostgreSQL database are outside requested scope. Login and roles are Ayush's extension. Keep reviewer access simple. Preserve the full standalone workflow if optional modules are empty.

## Demo and discussion

Show the local Framework and Helpdesk setup, start Helpdesk, establish readiness, demonstrate Python connectivity and use React against the live backend. Create, filter, resolve, show history and a rejected action. Trace a status update through browser, Python validation and Frappe persistence. Explain both AI decisions and their checks.

The brief says 20 minutes. Its agenda gives 5 minutes setup, 3 workflow, 3 code trace, 4 AI and 10 Q&A, totaling 25. Prepare the 15-minute core walkthrough and leave questions flexible. Ayush also plans a 20-minute video using section 26. A recording has not been confirmed as a substitute for live discussion.

## Source checked 27 December 2026

The original brief now includes a [submission link](https://docs.google.com/forms/d/1Ac_IDpyWfZSewwMwfy5AHEU_6KzTpbh6gqQmqU1zXzU/edit). This is the exact target attached to “Link” in the brief. Respondent access has not been verified. Nothing was submitted.
