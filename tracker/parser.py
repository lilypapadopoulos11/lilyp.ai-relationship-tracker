"""
Relationship Tracker — Claude parsing module.

Takes a raw voice dump or text note and returns structured contact data.
"""

import json
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent))
from scripts.claude_client import call_claude, FAST_MODEL


@dataclass
class SkeletonContact:
    """A secondary contact mentioned in a dump (referral or intro)."""
    name: str
    company: Optional[str]
    role: Optional[str]
    referral_context: str


@dataclass
class ContactRecord:
    """Fully structured contact data extracted from a raw dump."""
    name: str
    company: Optional[str]
    role: Optional[str]
    how_met: str
    met_on: str
    tags: list[str]
    conversation_notes: str
    context_for_followup: str
    suggested_followup_days: int
    primary_channel: str
    relationship_strength: str
    source: str
    raw_input: str


@dataclass
class ContactParseResult:
    """Result of a single parse operation."""
    primary: ContactRecord
    additional_contacts: list[SkeletonContact]
    model_used: str
    parse_timestamp: str


def _load_parse_prompt(today: str) -> str:
    """Load and inject today's date into the parsing prompt."""
    prompt_path = Path(__file__).parent / "prompts" / "tracker_parse.md"
    prompt = prompt_path.read_text(encoding="utf-8")
    return prompt.replace("{TODAY}", today)


def _parse_json_response(raw: str) -> dict:
    """
    Extract JSON from Claude's response.

    Handles cases where the model wraps output in markdown fencing despite instructions.
    """
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        # Drop first and last fence lines
        inner = lines[1:-1] if lines[-1].strip() == "```" else lines[1:]
        text = "\n".join(inner).strip()
    return json.loads(text)


def parse_contact_dump(
    raw_input: str,
    today: Optional[str] = None,
    dry_run: bool = False,
) -> ContactParseResult:
    """
    Parse a raw voice dump or text note into structured contact data.

    Args:
        raw_input: The unstructured text — voice transcript or sparse notes.
        today: Date string YYYY-MM-DD. Defaults to today's actual date.
        dry_run: If True, return a placeholder result without calling Claude.

    Returns:
        ContactParseResult with primary contact and any additional skeleton contacts.
    """
    from datetime import datetime

    today_str = today or date.today().isoformat()
    parse_timestamp = datetime.now().isoformat()

    if dry_run:
        contact = ContactRecord(
            name="[DRY RUN]",
            company="[DRY RUN]",
            role=None,
            how_met="Other",
            met_on=today_str,
            tags=[],
            conversation_notes="Dry run - no Claude call made.",
            context_for_followup="Dry run - no Claude call made.",
            suggested_followup_days=7,
            primary_channel="LinkedIn",
            relationship_strength="New",
            source="Text Note",
            raw_input=raw_input,
        )
        return ContactParseResult(
            primary=contact,
            additional_contacts=[],
            model_used="dry-run",
            parse_timestamp=parse_timestamp,
        )

    system_prompt = _load_parse_prompt(today_str)
    raw_response = call_claude(
        system_prompt=system_prompt,
        user_message=raw_input,
        model=FAST_MODEL,
        max_tokens=1024,
    )

    data = _parse_json_response(raw_response)

    primary = ContactRecord(
        name=data["name"],
        company=data.get("company"),
        role=data.get("role"),
        how_met=data.get("how_met", "Other"),
        met_on=data.get("met_on", today_str),
        tags=data.get("tags", []),
        conversation_notes=data.get("conversation_notes", ""),
        context_for_followup=data.get("context_for_followup", ""),
        suggested_followup_days=int(data.get("suggested_followup_days", 7)),
        primary_channel=data.get("primary_channel", "LinkedIn"),
        relationship_strength=data.get("relationship_strength", "New"),
        source=data.get("source", "Text Note"),
        raw_input=raw_input,
    )

    additional = [
        SkeletonContact(
            name=ac["name"],
            company=ac.get("company"),
            role=ac.get("role"),
            referral_context=ac.get("referral_context", ""),
        )
        for ac in data.get("additional_contacts", [])
    ]

    return ContactParseResult(
        primary=primary,
        additional_contacts=additional,
        model_used=FAST_MODEL,
        parse_timestamp=parse_timestamp,
    )
