"""Smart IT Help Desk - CF321 Project 2 creativity-bonus app.

A student submits an issue. The app writes the facts into the ontology, runs
HermiT, and shows what HermiT inferred: the responsible support team, the
priority and the ticket classes. The app never decides a team or a priority
itself.

The helpers below only arrange what the reasoner already returned so the page
can show the derivation line by line (fact, then axiom, then inferred result).
They do not reason and they do not decide anything.
"""

from __future__ import annotations

import os

from flask import Flask, redirect, render_template, request, url_for

import reasoner
import store

app = Flask(__name__)

# Display keys: they pick a colour, nothing else. Unknown teams fall back to "other".
TEAM_KEYS = ("network", "hardware", "software", "account")
PRIORITY_KEYS = ("high", "medium", "low")


def _team_key(name: str) -> str:
    text = (name or "").lower()
    for key in TEAM_KEYS:
        if key in text:
            return key
    return "other"


def _priority_key(label: str) -> str:
    text = (label or "").lower()
    for key in PRIORITY_KEYS:
        if key in text:
            return key
    return "other"


def _status_key(status: str) -> str:
    return (status or "").lower().replace(" ", "-")


def _chain(result, options, rules, changed=None) -> dict:
    """The derivation as rows, in the order the ontology produces it.

    Every line is read out of data the reasoner already returned: the facts the
    app wrote, the facts and axioms that are in the ontology file, and the
    values HermiT inferred. Nothing here reasons or picks a team.
    """
    individual = result["individual"]
    service = next((s for s in options["services"] if s["name"] == result["facts"]["service_name"]), None)
    rule = next((r for r in rules if service and service["tier"] in r["text"]), None)

    groups = []
    counter = {"n": 0, "i": 0}

    def row(kind, tag, text, value="", is_changed=False, text2=""):
        counter["n"] += 1
        counter["i"] += 1
        return {
            "kind": kind,
            "tag": tag,
            "text": text,
            "text2": text2,
            "result": value,
            "changed": is_changed,
            "n": counter["n"],
            "i": counter["i"],
        }

    if service is not None and result["team"]:
        rows = [
            row(
                "asserted",
                "fact · app",
                "hasAffectedService(%s, %s)" % (individual, service["name"]),
                is_changed=(changed == "service"),
            ),
            row("axiom", "axiom · chain", "hasAffectedService \u2218 isSupportedBy \u2291 assignedTo"),
            row(
                "asserted",
                "fact · ontology",
                "isSupportedBy(%s, %s)" % (service["name"], service["team"] or "none"),
            ),
            row(
                "inferred",
                "inferred · HermiT",
                "assignedTo(%s, %s)" % (individual, result["team"]["name"]),
                value=result["team"]["label"],
            ),
        ]
        groups.append({"name": "Responsible team", "rows": rows})

    if service is not None and result["priority"]:
        rows = [
            row("asserted", "fact · ontology", "%s rdf:type %s" % (service["name"], service["tier"])),
        ]
        if rule is not None:
            body, _, head = rule["text"].partition(" -> ")
            rows.append(
                row("axiom", "rule · %s" % rule["label"], body, text2="\u21d2 " + head if head else "")
            )
        rows.append(
            row(
                "inferred",
                "inferred · HermiT",
                "hasPriority(%s, %s)" % (individual, result["priority"]["name"]),
                value=result["priority"]["label"],
            )
        )
        groups.append({"name": "Priority", "rows": rows})

    return {"groups": groups, "rule": rule["label"] if rule is not None else ""}


def _decorate(result, options, rules, changed=None, with_chain=True) -> dict:
    """Add the display keys and, for the selected ticket, the derivation rows."""
    team = result.get("team")
    priority = result.get("priority")
    status_class = next(
        (c for c in result.get("classes", []) if c["name"] in ("OpenTicket", "ActiveTicket")), None
    )
    chain = _chain(result, options, rules, changed) if with_chain else {"groups": [], "rule": ""}

    decorated = dict(result)
    decorated.update(
        {
            "team_key": _team_key(team["name"]) if team else "other",
            "priority_key": _priority_key(priority["label"]) if priority else "other",
            "status_key": _status_key(result.get("status")),
            "status_class": status_class,
            "chain": chain,
            "team_via": (
                "property chain"
                if team and next((s for s in options["services"] if s["name"] == result["facts"]["service_name"]), None)
                else ""
            ),
            "team_chain": "hasAffectedService \u2218 isSupportedBy \u2291 assignedTo",
            "priority_via": chain["rule"],
        }
    )
    return decorated


def _reason(tickets):
    """Reason over the stored tickets; returns (data, error_message)."""
    if not tickets:
        return None, None
    try:
        return reasoner.reason(tickets), None
    except reasoner.ReasoningError as exc:
        return None, str(exc)


@app.route("/")
def index():
    tickets = store.load()
    selected_id = request.args.get("ticket", type=int)
    changed = request.args.get("changed")
    if changed not in ("service", "status"):
        changed = None
    data, error = _reason(tickets)

    result = None
    results = {}
    teams = []
    if data:
        options = data["options"]
        rules = data["rules"]
        for ticket in tickets:
            results[ticket["id"]] = _decorate(
                data["tickets"][ticket["id"]], options, rules, with_chain=False
            )
        if selected_id not in data["tickets"]:
            selected_id = tickets[-1]["id"]
        result = _decorate(data["tickets"][selected_id], options, rules, changed=changed)

        queues = {}
        for ticket in tickets:
            inferred = results[ticket["id"]]
            if inferred["team"]:
                queues.setdefault(inferred["team"]["label"], []).append(ticket["id"])
        total = max(len(tickets), 1)
        teams = [
            dict(
                team,
                key=_team_key(team["name"]),
                ids=queues.get(team["label"], []),
                share=round(100 * len(queues.get(team["label"], [])) / total),
            )
            for team in options["teams"]
        ]
    else:
        options = _static_options()
        rules = reasoner.read_rules()
        teams = [dict(team, key=_team_key(team["name"]), ids=[], share=0) for team in options["teams"]]

    just_submitted = request.args.get("submitted", type=int)
    reveal = bool(
        result
        and (
            (just_submitted and just_submitted == result["id"])
            or (changed and selected_id == result["id"])
        )
    )

    return render_template(
        "index.html",
        tickets=tickets,
        result=result,
        results=results,
        options=options,
        rules=rules,
        timing=data["timing"] if data else None,
        teams=teams,
        error=error,
        just_submitted=just_submitted,
        changed=changed,
        reveal=reveal,
    )


def _static_options():
    """Fallback form options, read from the ontology file without reasoning."""
    from owlready2 import World

    world = World()
    onto = world.get_ontology("file://" + os.path.abspath(reasoner.ONTOLOGY_PATH)).load()
    return reasoner.describe_ontology(onto)


@app.post("/submit")
def submit():
    service = request.form.get("service", "")
    issue_type = request.form.get("issue_type", "")
    reporter = request.form.get("reporter", "")
    description = (request.form.get("description") or "").strip()

    options = _static_options()
    valid_services = {s["name"] for s in options["services"]}
    valid_types = {i["name"] for i in options["issue_types"]}
    valid_reporters = {r["name"] for r in options["reporters"]}

    if service not in valid_services or issue_type not in valid_types or reporter not in valid_reporters:
        return redirect(url_for("index"))
    if not description:
        return redirect(url_for("index"))

    ticket = store.add(service, issue_type, reporter, description[:300])
    return redirect(url_for("index", ticket=ticket["id"], submitted=ticket["id"]))


@app.post("/ticket/<int:ticket_id>/service")
def change_service(ticket_id: int):
    service = request.form.get("service", "")
    options = _static_options()
    if service in {s["name"] for s in options["services"]}:
        store.update(ticket_id, service=service)
    return redirect(url_for("index", ticket=ticket_id, changed="service"))


@app.post("/ticket/<int:ticket_id>/status")
def change_status(ticket_id: int):
    status = request.form.get("status", "")
    options = _static_options()
    if status in options["statuses"]:
        store.update(ticket_id, status=status)
    return redirect(url_for("index", ticket=ticket_id, changed="status"))


@app.post("/reset")
def reset():
    store.reset()
    return redirect(url_for("index"))


if __name__ == "__main__":
    print("Smart IT Help Desk running at http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, debug=False)
