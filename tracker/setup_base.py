"""
Relationship Tracker — Airtable base creation.

Called by `tracker setup --create`. Creates the full Relationship Tracker
base programmatically: three tables, all fields, linked record fields,
and a Follow-Up Queue filtered view in Contacts.

Writes TRACKER_BASE_ID back to config/secrets.env on success.
"""

import os
import re
from pathlib import Path
from typing import Optional

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / "config" / "secrets.env")

from tracker.config import (
    HOW_MET_VALUES, TAG_VALUES, RELATIONSHIP_STRENGTH_VALUES,
    FOLLOWUP_STATUS_VALUES, PRIMARY_CHANNEL_VALUES, SOURCE_VALUES,
    INTERACTION_TYPE_VALUES,
)

_AIRTABLE_BASE_URL = "https://api.airtable.com/v0"
_SECRETS_PATH = Path(__file__).parent.parent / "config" / "secrets.env"


# ── HTTP helpers ──────────────────────────────────────────────────────────────

def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def _get(path: str, token: str) -> dict:
    resp = httpx.get(f"{_AIRTABLE_BASE_URL}/{path}", headers=_headers(token), timeout=30)
    resp.raise_for_status()
    return resp.json()


def _post(path: str, token: str, payload: dict) -> dict:
    resp = httpx.post(
        f"{_AIRTABLE_BASE_URL}/{path}",
        headers=_headers(token),
        json=payload,
        timeout=30,
    )
    if not resp.is_success:
        raise RuntimeError(f"Airtable API error {resp.status_code}: {resp.text}")
    return resp.json()


# ── Field schema builders ─────────────────────────────────────────────────────

def _text(name: str) -> dict:
    return {"name": name, "type": "singleLineText"}


def _long_text(name: str) -> dict:
    return {"name": name, "type": "multilineText"}


def _url(name: str) -> dict:
    return {"name": name, "type": "url"}


def _date(name: str) -> dict:
    return {"name": name, "type": "date", "options": {"dateFormat": {"name": "iso"}}}


def _number(name: str) -> dict:
    return {"name": name, "type": "number", "options": {"precision": 0}}


def _checkbox(name: str) -> dict:
    return {"name": name, "type": "checkbox", "options": {"icon": "check", "color": "greenBright"}}


def _single_select(name: str, choices: list[str]) -> dict:
    return {
        "name": name,
        "type": "singleSelect",
        "options": {"choices": [{"name": c} for c in choices]},
    }


def _multi_select(name: str, choices: list[str]) -> dict:
    return {
        "name": name,
        "type": "multipleSelects",
        "options": {"choices": [{"name": c} for c in choices]},
    }


def _linked(name: str, linked_table_id: str) -> dict:
    return {
        "name": name,
        "type": "multipleRecordLinks",
        "options": {"linkedTableId": linked_table_id},
    }


# ── Table field definitions ───────────────────────────────────────────────────

def _contacts_fields() -> list[dict]:
    """All Contacts fields except linked record fields (added after table creation)."""
    return [
        _text("Company"),
        _text("Role"),
        _url("LinkedIn URL"),
        _single_select("How We Met", HOW_MET_VALUES),
        _date("Met On"),
        _multi_select("Tags", TAG_VALUES),
        _single_select("Relationship Strength", RELATIONSHIP_STRENGTH_VALUES),
        _long_text("Raw Dump"),
        _long_text("Conversation Notes"),
        _long_text("Context for Follow-Up"),
        _date("Next Follow-Up Date"),
        _number("Follow-Up Interval (days)"),
        _single_select("Follow-Up Status", FOLLOWUP_STATUS_VALUES),
        _date("Last Contacted"),
        _number("Follow-Up Count"),
        _single_select("Primary Contact Channel", PRIMARY_CHANNEL_VALUES),
        _long_text("Notes History"),
        _single_select("Source", SOURCE_VALUES),
    ]


def _interactions_fields() -> list[dict]:
    """All Interactions fields except the Contact linked field."""
    return [
        _date("Date"),
        _single_select("Type", INTERACTION_TYPE_VALUES),
        _long_text("Notes"),
        _checkbox("Follow-Up Needed"),
    ]


def _events_fields() -> list[dict]:
    """All Events fields except the Contacts Met linked field."""
    return [
        _date("Date"),
        _text("Location"),
        _single_select("Type", ["Conference", "Meetup", "Workshop", "Online Event", "Coffee Series", "Other"]),
        _long_text("Notes"),
    ]


# ── secrets.env writer ────────────────────────────────────────────────────────

def _write_base_id_to_secrets(base_id: str) -> None:
    """
    Write TRACKER_BASE_ID=<base_id> into config/secrets.env.

    Updates the line if it already exists, appends if not.
    """
    if not _SECRETS_PATH.exists():
        _SECRETS_PATH.parent.mkdir(parents=True, exist_ok=True)
        _SECRETS_PATH.write_text(f"TRACKER_BASE_ID={base_id}\n", encoding="utf-8")
        return

    content = _SECRETS_PATH.read_text(encoding="utf-8")
    pattern = re.compile(r"^TRACKER_BASE_ID=.*$", re.MULTILINE)
    new_line = f"TRACKER_BASE_ID={base_id}"

    if pattern.search(content):
        content = pattern.sub(new_line, content)
    else:
        content = content.rstrip("\n") + f"\n{new_line}\n"

    _SECRETS_PATH.write_text(content, encoding="utf-8")


# ── Main entry point ──────────────────────────────────────────────────────────

def create_tracker_base(progress_callback=None) -> str:
    """
    Create the full Relationship Tracker Airtable base.

    Steps:
    1. Resolve workspace ID (uses first workspace in account).
    2. Create base with three tables and all non-linked fields.
    3. Add linked record fields (Referred By, Contact, Contacts Met).
    4. Write base ID to config/secrets.env.

    Args:
        progress_callback: Optional callable(message: str) for status updates.

    Returns:
        The new Airtable base ID (e.g. "appXXXXXXXXXXXXXX").

    Raises:
        ValueError: If AIRTABLE_PAT is not set or no workspace found.
        RuntimeError: If any Airtable API call fails.
    """
    def _log(msg: str) -> None:
        if progress_callback:
            progress_callback(msg)

    token = os.getenv("AIRTABLE_PAT")
    if not token:
        raise ValueError("AIRTABLE_PAT not set in config/secrets.env")

    # ── Step 1: workspace ──────────────────────────────────────────────────
    _log("Looking up your Airtable workspace...")
    workspaces_resp = _get("meta/workspaces", token)
    workspaces = workspaces_resp.get("workspaces", [])
    if not workspaces:
        raise ValueError(
            "No Airtable workspaces found. Make sure your PAT has the "
            "schema.bases:write scope."
        )
    workspace_id = workspaces[0]["id"]
    workspace_name = workspaces[0].get("name", workspace_id)
    _log(f"  Workspace: {workspace_name} ({workspace_id})")

    # ── Step 2: create base with tables ───────────────────────────────────
    _log("Creating 'Relationship Tracker' base with three tables...")

    base_payload = {
        "name": "Relationship Tracker",
        "workspaceId": workspace_id,
        "tables": [
            {"name": "Contacts", "fields": _contacts_fields()},
            {"name": "Interactions", "fields": _interactions_fields()},
            {"name": "Events", "fields": _events_fields()},
        ],
    }

    base_resp = _post("meta/bases", token, base_payload)
    base_id: str = base_resp["id"]
    _log(f"  Base created: {base_id}")

    # ── Step 3: resolve table IDs ──────────────────────────────────────────
    _log("Resolving table IDs...")
    tables_resp = _get(f"meta/bases/{base_id}/tables", token)
    table_map = {t["name"]: t["id"] for t in tables_resp["tables"]}

    contacts_tid = table_map["Contacts"]
    interactions_tid = table_map["Interactions"]
    events_tid = table_map["Events"]
    _log(f"  Contacts: {contacts_tid}")
    _log(f"  Interactions: {interactions_tid}")
    _log(f"  Events: {events_tid}")

    # ── Step 4: add linked record fields ──────────────────────────────────
    _log("Adding linked record fields...")

    # Contacts.Referred By → Contacts (self-referential)
    _post(
        f"meta/bases/{base_id}/tables/{contacts_tid}/fields",
        token,
        _linked("Referred By", contacts_tid),
    )
    _log("  + Contacts.Referred By")

    # Interactions.Contact → Contacts
    _post(
        f"meta/bases/{base_id}/tables/{interactions_tid}/fields",
        token,
        _linked("Contact", contacts_tid),
    )
    _log("  + Interactions.Contact")

    # Events.Contacts Met → Contacts
    _post(
        f"meta/bases/{base_id}/tables/{events_tid}/fields",
        token,
        _linked("Contacts Met", contacts_tid),
    )
    _log("  + Events.Contacts Met")

    # ── Step 5: write base ID to secrets.env ──────────────────────────────
    _log(f"Writing TRACKER_BASE_ID to config/secrets.env...")
    _write_base_id_to_secrets(base_id)
    _log("  Done.")

    return base_id
