"""
Relationship Tracker — Airtable sync module.

All reads and writes to the Tracker Airtable base live here.
Uses its own pyairtable connection (separate base from Content Studio).
"""

import os
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

from pyairtable import Api

sys.path.insert(0, str(Path(__file__).parent.parent))
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / "config" / "secrets.env")

from tracker.config import (
    TRACKER_BASE_ID_ENV_KEY,
    TABLE_CONTACTS, TABLE_INTERACTIONS, TABLE_EVENTS,
    F_NAME, F_COMPANY, F_ROLE, F_HOW_MET, F_MET_ON, F_TAGS,
    F_RELATIONSHIP_STRENGTH, F_RAW_DUMP, F_CONVERSATION_NOTES,
    F_CONTEXT_FOLLOWUP, F_NEXT_FOLLOWUP_DATE, F_FOLLOWUP_INTERVAL,
    F_FOLLOWUP_STATUS, F_LAST_CONTACTED, F_FOLLOWUP_COUNT,
    F_PRIMARY_CHANNEL, F_NOTES_HISTORY, F_SOURCE, F_REFERRED_BY,
    F_INT_CONTACT, F_INT_DATE, F_INT_TYPE, F_INT_NOTES,
    F_EVT_NAME, F_EVT_DATE, F_EVT_LOCATION, F_EVT_TYPE, F_EVT_NOTES, F_EVT_CONTACTS,
    FOLLOWUP_INTERVALS,
)
from tracker.parser import ContactRecord, SkeletonContact


_api: Optional[Api] = None


def _get_api() -> Api:
    global _api
    if _api is None:
        token = os.getenv("AIRTABLE_PAT")
        if not token:
            raise ValueError("AIRTABLE_PAT not set in config/secrets.env")
        _api = Api(token)
    return _api


def _get_base_id() -> str:
    base_id = os.getenv(TRACKER_BASE_ID_ENV_KEY)
    if not base_id:
        raise ValueError(
            f"{TRACKER_BASE_ID_ENV_KEY} not set in config/secrets.env. "
            "Run: python -m tracker.tracker setup"
        )
    return base_id


def _table(name: str):
    return _get_api().table(_get_base_id(), name)


def compute_next_followup_date(
    relationship_strength: str,
    how_met: str,
    override_days: Optional[int] = None,
) -> str:
    """
    Compute the next follow-up date string (YYYY-MM-DD) based on relationship
    strength and how the contact was met.
    """
    if override_days is not None:
        days = override_days
    else:
        interval = FOLLOWUP_INTERVALS.get(relationship_strength, 14)
        if isinstance(interval, dict):
            days = interval.get(how_met, 14)
        else:
            days = interval
    return (date.today() + timedelta(days=days)).isoformat()


def create_contact(
    record: ContactRecord,
    event_id: Optional[str] = None,
) -> str:
    """
    Create a new Contact record in Airtable.

    Args:
        record: Parsed contact data.
        event_id: Optional Airtable record ID of an Event to link.

    Returns:
        The new Airtable record ID.
    """
    next_date = compute_next_followup_date(
        record.relationship_strength,
        record.how_met,
        override_days=record.suggested_followup_days,
    )

    fields: dict = {
        F_NAME: record.name,
        F_HOW_MET: record.how_met,
        F_MET_ON: record.met_on,
        F_RELATIONSHIP_STRENGTH: record.relationship_strength,
        F_RAW_DUMP: record.raw_input,
        F_CONVERSATION_NOTES: record.conversation_notes,
        F_CONTEXT_FOLLOWUP: record.context_for_followup,
        F_NEXT_FOLLOWUP_DATE: next_date,
        F_FOLLOWUP_INTERVAL: record.suggested_followup_days,
        F_FOLLOWUP_STATUS: "Pending",
        F_FOLLOWUP_COUNT: 0,
        F_PRIMARY_CHANNEL: record.primary_channel,
        F_SOURCE: record.source,
    }

    if record.company:
        fields[F_COMPANY] = record.company
    if record.role:
        fields[F_ROLE] = record.role
    if record.tags:
        fields[F_TAGS] = record.tags

    result = _table(TABLE_CONTACTS).create(fields)
    return result["id"]


def create_skeleton_contact(
    skeleton: SkeletonContact,
    referred_by_id: Optional[str] = None,
) -> str:
    """
    Create a minimal Contact record for a person mentioned in a dump.

    Args:
        skeleton: Skeleton contact data extracted from the parse result.
        referred_by_id: Airtable record ID of the contact who mentioned them.

    Returns:
        The new Airtable record ID.
    """
    next_date = compute_next_followup_date("New", "Intro")

    fields: dict = {
        F_NAME: skeleton.name,
        F_HOW_MET: "Intro",
        F_MET_ON: date.today().isoformat(),
        F_RELATIONSHIP_STRENGTH: "New",
        F_CONTEXT_FOLLOWUP: skeleton.referral_context,
        F_NEXT_FOLLOWUP_DATE: next_date,
        F_FOLLOWUP_INTERVAL: FOLLOWUP_INTERVALS["New"]["Intro"],
        F_FOLLOWUP_STATUS: "Pending",
        F_FOLLOWUP_COUNT: 0,
        F_PRIMARY_CHANNEL: "LinkedIn",
        F_SOURCE: "Manual",
        F_RAW_DUMP: f"Skeleton record — mentioned in a voice dump. Referral context: {skeleton.referral_context}",
    }

    if skeleton.company:
        fields[F_COMPANY] = skeleton.company
    if skeleton.role:
        fields[F_ROLE] = skeleton.role
    if referred_by_id:
        fields[F_REFERRED_BY] = [referred_by_id]

    result = _table(TABLE_CONTACTS).create(fields)
    return result["id"]


def create_interaction(
    contact_id: str,
    notes: str,
    interaction_type: str = "Voice Note Logged",
    next_step: Optional[str] = None,
) -> str:
    """
    Log an interaction event linked to a contact.

    Returns:
        The new Airtable Interactions record ID.
    """
    fields: dict = {
        F_INT_CONTACT: [contact_id],
        F_INT_DATE: date.today().isoformat(),
        F_INT_TYPE: interaction_type,
        F_INT_NOTES: notes,
    }
    if next_step:
        fields[F_INT_NOTES + " — Next Step"] = next_step

    result = _table(TABLE_INTERACTIONS).create(fields)
    return result["id"]


def create_event(
    name: str,
    event_date: str,
    event_type: str = "Meetup",
    location: str = "",
    notes: str = "",
) -> str:
    """
    Create an Event record to batch-attach contacts to.

    Returns:
        The new Airtable Events record ID.
    """
    fields: dict = {
        F_EVT_NAME: name,
        F_EVT_DATE: event_date,
        F_EVT_TYPE: event_type,
    }
    if location:
        fields[F_EVT_LOCATION] = location
    if notes:
        fields[F_EVT_NOTES] = notes

    result = _table(TABLE_EVENTS).create(fields)
    return result["id"]


def link_contact_to_event(contact_id: str, event_id: str) -> None:
    """Add a contact to an event's Contacts Met linked field."""
    event_record = _table(TABLE_EVENTS).get(event_id)
    existing = event_record["fields"].get(F_EVT_CONTACTS, [])
    if contact_id not in existing:
        _table(TABLE_EVENTS).update(event_id, {F_EVT_CONTACTS: existing + [contact_id]})


def get_due_followups(as_of: Optional[str] = None) -> list[dict]:
    """
    Fetch contacts where Follow-Up Status is Pending and Next Follow-Up Date
    is on or before the given date.

    Returns:
        List of Airtable record dicts (fields + id).
    """
    cutoff = as_of or date.today().isoformat()
    formula = (
        f"AND("
        f"{{Follow-Up Status}}='Pending',"
        f"IS_BEFORE({{Next Follow-Up Date}}, DATEADD('{cutoff}', 1, 'days'))"
        f")"
    )
    records = _table(TABLE_CONTACTS).all(formula=formula)
    return [{"id": r["id"], **r["fields"]} for r in records]


def get_dormant_contacts(threshold_days: int = 60) -> list[dict]:
    """
    Fetch Warming or Strong contacts with no recorded contact in threshold_days.

    Returns:
        List of Airtable record dicts.
    """
    cutoff = (date.today() - timedelta(days=threshold_days)).isoformat()
    formula = (
        f"AND("
        f"OR({{Relationship Strength}}='Warming', {{Relationship Strength}}='Strong'),"
        f"OR("
        f"  {{Last Contacted}}='',"
        f"  IS_BEFORE({{Last Contacted}}, '{cutoff}')"
        f")"
        f")"
    )
    records = _table(TABLE_CONTACTS).all(formula=formula)
    return [{"id": r["id"], **r["fields"]} for r in records]


def mark_followup_done(
    contact_id: str,
    logged_notes: str,
    interaction_type: str = "Message Sent",
) -> None:
    """
    Mark a follow-up as done: update Last Contacted, increment count,
    compute next follow-up date, log an interaction.
    """
    record = _table(TABLE_CONTACTS).get(contact_id)
    fields = record["fields"]

    strength = fields.get(F_RELATIONSHIP_STRENGTH, "New")
    how_met = fields.get(F_HOW_MET, "Other")
    count = fields.get(F_FOLLOWUP_COUNT, 0)

    next_date = compute_next_followup_date(strength, how_met)

    _table(TABLE_CONTACTS).update(contact_id, {
        F_LAST_CONTACTED: date.today().isoformat(),
        F_FOLLOWUP_COUNT: count + 1,
        F_NEXT_FOLLOWUP_DATE: next_date,
        F_FOLLOWUP_STATUS: "Pending",
    })

    create_interaction(contact_id, logged_notes, interaction_type)


def snooze_followup(contact_id: str, days: int) -> str:
    """
    Push the next follow-up date forward by the given number of days.

    Returns:
        The new follow-up date string (YYYY-MM-DD).
    """
    new_date = (date.today() + timedelta(days=days)).isoformat()
    _table(TABLE_CONTACTS).update(contact_id, {
        F_NEXT_FOLLOWUP_DATE: new_date,
        F_FOLLOWUP_STATUS: "Snoozed",
    })
    return new_date


def find_contact_by_name(name: str) -> Optional[dict]:
    """
    Look up a contact by name (case-insensitive partial match).
    Returns the first match or None.
    """
    records = _table(TABLE_CONTACTS).all(
        formula=f"FIND(LOWER('{name.lower()}'), LOWER({{Name}}))"
    )
    if records:
        return {"id": records[0]["id"], **records[0]["fields"]}
    return None
