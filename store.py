"""Tiny JSON store for the tickets the app receives.

Only the facts the user typed (plus the status) are stored. The assigned team and
the priority are never stored: they are inferred again from the ontology every
time the page is rendered, so what you see always comes from the reasoner.
"""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")
DATA_FILE = os.path.join(DATA_DIR, "tickets.json")

FIRST_ID = 1001
_lock = threading.Lock()


def load() -> list:
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, encoding="utf-8") as handle:
        try:
            return json.load(handle)
        except json.JSONDecodeError:
            return []


def save(tickets) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as handle:
        json.dump(tickets, handle, indent=2)


def add(service: str, issue_type: str, reporter: str, description: str) -> dict:
    with _lock:
        tickets = load()
        next_id = max([t["id"] for t in tickets] + [FIRST_ID - 1]) + 1
        ticket = {
            "id": next_id,
            "service": service,
            "issue_type": issue_type,
            "reporter": reporter,
            "description": description,
            "status": "Open",
            "created_at": datetime.now().isoformat(timespec="seconds"),
        }
        tickets.append(ticket)
        save(tickets)
        return ticket


def get(ticket_id: int):
    for ticket in load():
        if ticket["id"] == ticket_id:
            return ticket
    return None


def update(ticket_id: int, **changes):
    with _lock:
        tickets = load()
        for ticket in tickets:
            if ticket["id"] == ticket_id:
                ticket.update(changes)
                save(tickets)
                return ticket
    return None


def reset() -> None:
    with _lock:
        save([])
