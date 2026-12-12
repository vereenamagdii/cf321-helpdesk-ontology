# Smart IT Help Desk - integrated application

CF321 Project 2, creativity bonus. A student reports an IT issue in a small web app.
The app writes the issue into the group's OWL ontology, runs **HermiT**, and shows
what HermiT inferred: the responsible support team, the priority, and the classes the
ticket belongs to. The app never decides a team or a priority itself.

The ontology is the one from the group project (`ontology/SmartITHelpDesk.owl`).
The app reads it and never writes to it.

## What happens when a ticket is submitted

1. The form sends four facts: issue type, affected service, reporter and a short description.
2. `reasoner.py` loads the ontology into a fresh owlready2 world.
3. The three SWRL rules that are written inside the ontology file are registered for the reasoner.
4. The ticket is added as a new individual with those facts, plus `ticketStatus "Open"`.
5. HermiT runs (`sync_reasoner_hermit`, with property-value inference on).
6. The app reads back the inferences and shows them.

Nothing is cached. Every page load reasons again over the stored tickets, so the
team and the priority on screen always come from the reasoner. `data/tickets.json`
stores only the facts that were typed in - it has no team or priority field at all.

## What is inferred, and what is not

| Shown in the app | Where it comes from |
| --- | --- |
| Responsible team (e.g. Network Team) | **Inferred.** Property chain `hasAffectedService o isSupportedBy -> assignedTo`, then the defined class `NetworkTeamTicket` |
| Priority (e.g. Priority High) | **Inferred.** The SWRL rule for the service tier of the affected service |
| Ticket classes (Network Ticket, Network Issue Ticket, Student Ticket, Open Ticket, ...) | **Inferred** from the defined classes (equivalent class axioms) |
| Issue type, affected service, reporter, description | **Typed by the user.** Asserted facts, not inferences |
| Status (Open / In Progress / Resolved / Closed) | **Set in the app.** Asserted, not inferred. `Open Ticket` and `Active Ticket` are then inferred from it |

The app has no mapping from a service to a team anywhere in the code. Change the
ontology and the app's answers change with it.

## The interface

The page is one screen of work, not a form on a page:

- **Rail** on the left: the sections, and what the page is running on (reasoner, how many
  SWRL rules were read, the ontology file).
- **Intake** on the left: the four facts, taken from the ontology, plus a note on which
  service tier feeds which priority.
- **Case file** on the right: the verdict (responsible team, priority, status) over the
  derivation that produced it, then the classes, the facts the app wrote, the two
  "change one fact" controls, and the full explanation.
- **Team queues** and the **all tickets** log below.

**The derivation is the point.** When a ticket is submitted (or a fact is changed) the case
file plays the chain in the order the ontology produces it: the fact the app wrote, the
axiom or rule that applies, then the value HermiT inferred. The team and priority cards hold
a short "reasoning" placeholder until their inferred row lands. The whole reveal is about
1.2 s of CSS, with no extra request, and the page is fully readable before and after it:
the content is already in the HTML, only the entrance is animated. It can be skipped with
the button in the case header or with Escape, and it is switched off for anyone who has
reduced motion turned on.

Team colours are fixed per team and repeat everywhere the team appears (case card, queue
card, ticket row). Priority is colour-coded. Every value carries a chip that says whether
it was **inferred** by HermiT or **set by app**, and the log marks which columns are which.

Everything ships in the folder: system font stacks, inline SVG, one stylesheet and one small
optional script. No external fonts, icon packs, CDNs or network calls, so it works offline.

## Setup and run

You need:

- Python 3.9 or newer
- Java 11 or newer (HermiT, the reasoner, runs on Java)

**Windows:** double-click `run.bat`.

**macOS / Linux:**

```bash
chmod +x run.sh
./run.sh
```

Both launchers create a virtual environment, install `requirements.txt` and start the
app. If Java is missing they stop and say so instead of failing later.

**Manual:**

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Then open <http://127.0.0.1:5000>.

## The bonus workflow, step by step

1. Open the page. The form on the left lists the services, issue types and users that
   exist in the ontology.
2. Report a WiFi issue on the Network service as Student 01. The result panel shows
   **Network Team** and **Priority High**, with the classes High Priority Ticket,
   Network Issue Ticket, Network Team Ticket, Network Ticket, Open Ticket and Student Ticket.
   The "Why the reasoner said so" list names the property chain and the SWRL rule that fired.
3. In "Change the affected service" pick **Printing Service** and press the button.
   The team becomes **Hardware Team**, the priority becomes **Priority Low**, and the
   ticket class becomes Printing Ticket. Network Issue Ticket stays, because the issue
   type is still WiFi Issue - only the service fact changed.
4. In "Set the status" pick **In Progress**. Open Ticket is replaced by Active Ticket,
   because the defined class Active Ticket covers Open and In Progress.
5. The table at the bottom lists every ticket with the team and priority inferred for it,
   and the four team cards at the bottom show each team's queue. That queue is the
   assignment the app acts on.

"Clear all tickets" empties the store so the demo can start from scratch.

## How the SWRL rules are loaded

The rules live in `SmartITHelpDesk.owl` as `DLSafeRule` axioms. owlready2's OWL/XML
reader skips SWRL axioms, so `reasoner.py` reads the rules out of the same file
(`read_rules`), turns them into owlready2 rule strings, and registers them before
reasoning. The rules are not retyped by hand and the file is not modified. If the file
had no rules, the app stops with a clear error instead of quietly showing no priority.

The rules, as read from the file:

```
Ticket(?t), hasAffectedService(?t, ?s), CriticalService(?s)  -> hasPriority(?t, Priority_High)
Ticket(?t), hasAffectedService(?t, ?s), ImportantService(?s) -> hasPriority(?t, Priority_Medium)
Ticket(?t), hasAffectedService(?t, ?s), StandardService(?s)  -> hasPriority(?t, Priority_Low)
```

## Files

```
app.py                     Flask routes: submit, change a fact, change the status
reasoner.py                loads the ontology, registers the SWRL rules, runs HermiT, reads the inferences
store.py                   the ticket store (facts only, JSON on disk)
ontology/SmartITHelpDesk.owl   the group's ontology, read-only
templates/index.html       the single page
static/style.css           styling (design tokens at the top)
static/app.js              optional: skip the reveal, mark the current section
data/tickets.json          created on the first submission
requirements.txt           Flask, owlready2
run.sh / run.bat           one-step launchers
```

## Limits worth knowing

- One reasoning run takes about 1.5-2 s, so each page load takes about that long. The
  reveal animation only starts once the page has arrived, so it never adds to that.
- The reasoner is HermiT through owlready2; the app reports a reasoner error on the
  page instead of showing a made-up answer.
- The data is fictional: the sample users are Student 01 and Staff 01, and the
  descriptions are typed by hand.
- The app does not edit the ontology. Adding a service or a team is done in Protégé,
  in the OWL file.

## What else is in this repository

| File | What it is |
| --- | --- |
| `ontology/SmartITHelpDesk.owl` | The group's ontology, hand-built in Protégé 5.6.9. Open it in Protégé to inspect the classes, the property chain and the three SWRL rules. |
| `TEST_CASES.md` | The test-case table the brief asks for: input, expected, actual, including two fact-change cases. |
| `DL_QUERIES.md` | The DL queries to run in Protégé, and how to read them with inference display on. |
| `README.md` | This file. |
