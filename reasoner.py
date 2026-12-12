"""Reasoning layer for the Smart IT Help Desk app.

The ontology file is the single source of truth. For every page the app:

1. reads the SWRL rules that are written inside the ontology file,
2. loads the ontology into a private owlready2 world,
3. registers those rules (owlready2's OWL/XML reader skips SWRL axioms, so the
   rules are taken from the same file and registered verbatim),
4. adds the stored tickets as individuals - these are the only facts the app writes,
5. runs HermiT,
6. reads back what HermiT inferred: assigned team, priority and ticket classes.

The ontology file is only ever read, never written.
"""

from __future__ import annotations

import os
import time
from xml.etree import ElementTree

from owlready2 import Imp, OwlReadyInconsistentOntologyError, World, sync_reasoner_hermit
from owlready2.class_construct import EXACTLY, HAS_SELF, MAX, MIN, ONLY, SOME, VALUE

HERE = os.path.dirname(os.path.abspath(__file__))
ONTOLOGY_PATH = os.path.join(HERE, "ontology", "SmartITHelpDesk.owl")

SERVICE_TIERS = ("CriticalService", "ImportantService", "StandardService")
STATUS_CLASSES = ("OpenTicket", "ActiveTicket")


class ReasoningError(RuntimeError):
    """Raised when the reasoner cannot produce a result."""


# --------------------------------------------------------------------------- #
# SWRL rules, read straight out of the ontology file
# --------------------------------------------------------------------------- #

def _local(iri: str) -> str:
    return (iri or "").rsplit("#", 1)[-1]


def _tag(elem) -> str:
    """Local name of an element. Protégé writes SWRL atoms in the owl namespace,
    other tools use the swrl namespace, so namespaces are ignored on purpose."""
    return elem.tag.split("}")[-1]


def _term(elem) -> str:
    tag = _tag(elem)
    if tag == "Variable":
        return "?" + _local(elem.get("IRI"))
    if tag == "NamedIndividual":
        return _local(elem.get("IRI"))
    if tag == "Literal":
        return '"%s"' % (elem.text or "")
    raise ReasoningError("Unsupported SWRL term <%s> in the ontology file" % tag)


def _atom(elem) -> str:
    tag = _tag(elem)
    children = list(elem)
    if tag == "ClassAtom":
        return "%s(%s)" % (_local(children[0].get("IRI")), _term(children[1]))
    if tag in ("ObjectPropertyAtom", "DataPropertyAtom"):
        return "%s(%s, %s)" % (_local(children[0].get("IRI")), _term(children[1]), _term(children[2]))
    if tag == "BuiltInAtom":
        iri = children[0].get("IRI") or children[0].get("abbreviatedIRI") or ""
        args = ", ".join(_term(child) for child in children[1:])
        return "swrlb:%s(%s)" % (_local(iri), args)
    raise ReasoningError("Unsupported SWRL atom <%s> in the ontology file" % tag)


def read_rules(path: str = ONTOLOGY_PATH):
    """Return the SWRL rules stored in the ontology file as owlready2 rule strings."""
    root = ElementTree.parse(path).getroot()
    rules = []
    for rule in root.iter():
        if _tag(rule) != "DLSafeRule":
            continue
        label = ""
        body = head = None
        for child in rule:
            name = _tag(child)
            if name == "Annotation":
                parts = list(child)
                if parts and (parts[0].get("abbreviatedIRI") or "").endswith("label") and len(parts) > 1:
                    label = (parts[1].text or "").strip()
            elif name == "Body":
                body = child
            elif name == "Head":
                head = child
        if body is None or head is None:
            continue
        rules.append(
            {
                "label": label or "SWRL rule",
                "text": ", ".join(_atom(a) for a in body) + " -> " + ", ".join(_atom(a) for a in head),
            }
        )
    return rules


# --------------------------------------------------------------------------- #
# Small helpers for turning the model into readable strings
# --------------------------------------------------------------------------- #

def short_priority(label: str) -> str:
    """'Priority High' -> 'High'. Display only: the ontology label is kept in full_label."""
    return label[len("Priority "):] if label.startswith("Priority ") else label


def label_of(entity) -> str:
    labels = getattr(entity, "label", None)
    if labels:
        return str(labels[0])
    return getattr(entity, "name", str(entity))


def _value_name(value) -> str:
    if isinstance(value, str):
        return '"%s"' % value
    return getattr(value, "name", str(value))


def render_construct(expr) -> str:
    """Render a class expression with plain names, e.g. Ticket ⊓ hasAffectedService some PrintingService."""
    kind = type(expr).__name__
    if kind in ("And", "Or"):
        joiner = " ⊓ " if kind == "And" else " ⊔ "
        other = "Or" if kind == "And" else "And"
        parts = []
        for child in expr.Classes:
            text = render_construct(child)
            if type(child).__name__ == other:
                text = "(%s)" % text
            parts.append(text)
        return joiner.join(parts)
    if kind == "Not":
        return "not " + render_construct(expr.Class)
    if kind == "Restriction":
        prop = expr.property.name
        value = _value_name(expr.value)
        if expr.type == SOME:
            return "%s some %s" % (prop, value)
        if expr.type == ONLY:
            return "%s only %s" % (prop, value)
        if expr.type == VALUE:
            return "%s value %s" % (prop, value)
        if expr.type == HAS_SELF:
            return "%s Self" % prop
        if expr.type == EXACTLY:
            return "%s exactly %s %s" % (prop, expr.cardinality, value)
        if expr.type == MIN:
            return "%s min %s %s" % (prop, expr.cardinality, value)
        if expr.type == MAX:
            return "%s max %s %s" % (prop, expr.cardinality, value)
    if hasattr(expr, "name"):
        return expr.name
    return str(expr)


def definition_of(cls) -> str:
    """The equivalent-class definition of a defined class, as a readable string."""
    try:
        equivalents = list(cls.equivalent_to)
    except Exception:  # pragma: no cover - defensive
        return ""
    if not equivalents:
        return ""
    return "%s ≡ %s" % (cls.name, " , ".join(render_construct(e) for e in equivalents))


# --------------------------------------------------------------------------- #
# Reading the ontology's own facts for the form
# --------------------------------------------------------------------------- #

def _has_type(ind, cls_name: str) -> bool:
    """True when the individual is (directly or indirectly) of that class."""
    for current in ind.is_a:
        if not hasattr(current, "ancestors"):
            continue
        if current.name == cls_name:
            return True
        if any(getattr(a, "name", None) == cls_name for a in current.ancestors()):
            return True
    return False


def describe_ontology(onto) -> dict:
    services = []
    for ind in onto.individuals():
        tiers = [c for c in ind.is_a if getattr(c, "name", None) in SERVICE_TIERS]
        if not tiers:
            continue
        teams = list(getattr(ind, "isSupportedBy", []) or [])
        services.append(
            {
                "name": ind.name,
                "label": label_of(ind),
                "tier": tiers[0].name,
                "tier_label": label_of(tiers[0]),
                "team": teams[0].name if teams else None,
                "team_label": label_of(teams[0]) if teams else "",
            }
        )
    services.sort(key=lambda s: s["label"])

    issue_types = sorted(
        (
            {"name": i.name, "label": label_of(i)}
            for i in onto.individuals()
            if any(_has_type(i, name) for name in ("HardwareIssue", "NetworkIssue", "SoftwareIssue", "AccountIssue"))
        ),
        key=lambda i: i["label"],
    )

    reporters = sorted(
        (
            {"name": i.name, "label": label_of(i), "role": "Student" if any(getattr(c, "name", None) == "Student" for c in i.is_a) else "Staff"}
            for i in onto.individuals()
            if _has_type(i, "Student") or _has_type(i, "Staff")
        ),
        key=lambda i: i["label"],
    )

    teams = sorted(
        ({"name": i.name, "label": label_of(i)} for i in onto.individuals() if _has_type(i, "SupportTeam")),
        key=lambda t: t["label"],
    )

    statuses = []
    for rng in onto.ticketStatus.range:
        values = getattr(rng, "value", None)
        if values:
            statuses = [str(v) for v in values]
            break
    if not statuses:
        statuses = ["Open", "In Progress", "Resolved", "Closed"]

    return {"services": services, "issue_types": issue_types, "reporters": reporters, "teams": teams, "statuses": statuses}


# --------------------------------------------------------------------------- #
# The reasoning run
# --------------------------------------------------------------------------- #

def _explain(ind, ticket, model, rules) -> list:
    """Build the 'why' notes from what is actually in the model."""
    notes = []
    service = model[ticket["service"]]
    team = ind.assignedTo[0] if ind.assignedTo else None
    priority = ind.hasPriority
    status = ind.ticketStatus

    supporting_team = service.isSupportedBy[0] if service.isSupportedBy else None
    if team is not None and supporting_team is not None:
        notes.append(
            "Team: %s hasAffectedService %s, and %s isSupportedBy %s. "
            "The property chain hasAffectedService o isSupportedBy -> assignedTo turns those two facts "
            "into assignedTo %s." % (ind.name, service.name, service.name, supporting_team.name, team.name)
        )

    tier = next((c for c in service.is_a if getattr(c, "name", None) in SERVICE_TIERS), None)
    if tier is not None and priority is not None:
        rule = next((r for r in rules if tier.name in r["text"]), None)
        if rule:
            notes.append(
                "Priority: %s has the service tier %s. %s: %s, which gives hasPriority(%s, %s)."
                % (service.name, tier.name, rule["label"], rule["text"], ind.name, priority.name)
            )

    if status:
        status_hits = [c for c in ind.is_a if getattr(c, "name", None) in STATUS_CLASSES]
        if status_hits:
            cls = status_hits[0]
            notes.append(
                'Status: the app wrote ticketStatus "%s" (a fact, not an inference). '
                "The defined class %s is %s, so HermiT puts the ticket in %s."
                % (status, cls.name, definition_of(cls).split(" ≡ ", 1)[-1], cls.name)
            )
    return notes


def _ticket_result(ind, ticket, model, rules, class_objects) -> dict:
    inferred_classes = []
    for cls in ind.is_a:
        if cls not in class_objects or cls.name == "Ticket":
            continue
        inferred_classes.append(
            {"name": cls.name, "label": label_of(cls), "definition": definition_of(cls)}
        )
    inferred_classes.sort(key=lambda c: c["label"])

    team = ind.assignedTo[0] if ind.assignedTo else None
    priority = ind.hasPriority
    service = model[ticket["service"]]

    return {
        "id": ticket["id"],
        "individual": ind.name,
        "status": ind.ticketStatus,
        "team": {"name": team.name, "label": label_of(team)} if team is not None else None,
        "priority": (
            {"name": priority.name, "label": short_priority(label_of(priority)), "full_label": label_of(priority)}
            if priority is not None
            else None
        ),
        "classes": inferred_classes,
        "notes": _explain(ind, ticket, model, rules),
        "facts": {
            "service": label_of(service),
            "service_name": service.name,
            "issue_type": label_of(model[ticket["issue_type"]]),
            "reporter": label_of(model[ticket["reporter"]]),
            "description": ticket["description"],
            "status": ticket["status"],
        },
    }


def reason(tickets, ontology_path: str = ONTOLOGY_PATH) -> dict:
    """Run HermiT over the ontology plus the given tickets and return the inferences."""
    started = time.perf_counter()

    rules = read_rules(ontology_path)
    if not rules:
        raise ReasoningError(
            "No SWRL rules were found in %s, so the priority cannot be inferred." % ontology_path
        )

    world = World()
    onto = world.get_ontology("file://" + os.path.abspath(ontology_path)).load()
    options = describe_ontology(onto)
    model = {ind.name: ind for ind in onto.individuals()}

    with onto:
        for rule in rules:
            Imp().set_as_rule(rule["text"])

    with onto:
        individuals = {}
        for ticket in tickets:
            name = "Ticket_%s" % ticket["id"]
            while name in model:
                name = "%s_app" % name
            ind = onto.Ticket(name)
            model[name] = ind
            ind.ticketID = int(ticket["id"])
            ind.issueDescription.append(ticket["description"])
            ind.ticketStatus = ticket["status"]
            ind.hasAffectedService.append(model[ticket["service"]])
            ind.hasIssueType.append(model[ticket["issue_type"]])
            ind.reportedBy.append(model[ticket["reporter"]])
            individuals[ticket["id"]] = ind

    load_seconds = time.perf_counter() - started
    reason_started = time.perf_counter()
    try:
        with onto:
            sync_reasoner_hermit(world, infer_property_values=True, debug=0)
    except OwlReadyInconsistentOntologyError as exc:
        raise ReasoningError("HermiT reports the ontology as inconsistent: %s" % exc)
    reason_seconds = time.perf_counter() - reason_started

    class_objects = set(onto.classes())
    results = {}
    for ticket in tickets:
        ind = individuals[ticket["id"]]
        results[ticket["id"]] = _ticket_result(ind, ticket, model, rules, class_objects)

    return {
        "tickets": results,
        "options": options,
        "rules": rules,
        "timing": {
            "count": len(tickets),
            "load_seconds": load_seconds,
            "reason_seconds": reason_seconds,
            "total_seconds": time.perf_counter() - started,
        },
    }
