"""
Relationship Tracker -- email reminder module.

Finds contacts due for follow-up today, drafts a suggested outreach message
for each one, and sends a single digest email with everything in one place.

Voice profile: if tracker/voice_profile.md exists, Claude uses it to draft
messages that sound like the user. Without it, drafts are still contextually
correct -- just not voice-matched.
"""

import os
import sys
from datetime import date
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from tracker.config import (
    F_NAME, F_COMPANY, F_ROLE, F_HOW_MET, F_MET_ON,
    F_CONVERSATION_NOTES, F_CONTEXT_FOLLOWUP,
    F_RELATIONSHIP_STRENGTH, F_PRIMARY_CHANNEL,
    F_NEXT_FOLLOWUP_DATE,
)

_ROOT = Path(__file__).parent.parent
_VOICE_PROFILE_PATH = Path(__file__).parent / "voice_profile.md"
_DRAFT_PROMPT_PATH = Path(__file__).parent / "prompts" / "draft_outreach.md"

# Env key for recipient email address
REMINDER_EMAIL_ENV_KEY = "TRACKER_REMINDER_EMAIL"


def _load_voice_profile() -> Optional[str]:
    """Load voice_profile.md if it exists. Returns None if not set up yet."""
    if _VOICE_PROFILE_PATH.exists():
        content = _VOICE_PROFILE_PATH.read_text(encoding="utf-8").strip()
        return content if content else None
    return None


def _load_draft_prompt(voice_profile: Optional[str]) -> str:
    """Load the outreach drafting prompt, injecting the voice profile if available."""
    prompt = _DRAFT_PROMPT_PATH.read_text(encoding="utf-8")
    if voice_profile:
        return prompt.replace("{VOICE_PROFILE}", voice_profile)
    no_profile_note = (
        "No voice profile provided. Write something warm, direct, and human. "
        "Brief enough to feel easy to receive. Do not sound like a template."
    )
    return prompt.replace("{VOICE_PROFILE}", no_profile_note)


def draft_outreach_message(contact: dict, voice_profile: Optional[str] = None) -> str:
    """
    Draft a suggested follow-up message for a single contact.

    Args:
        contact: Airtable contact record fields dict.
        voice_profile: Optional voice profile text. Uses voice_profile.md if not passed.

    Returns:
        The drafted message as a string.
    """
    from scripts.claude_client import call_claude, FAST_MODEL

    if voice_profile is None:
        voice_profile = _load_voice_profile()

    name = contact.get(F_NAME, "this person")
    company = contact.get(F_COMPANY, "")
    role = contact.get(F_ROLE, "")
    how_met = contact.get(F_HOW_MET, "")
    met_on = contact.get(F_MET_ON, "")
    strength = contact.get(F_RELATIONSHIP_STRENGTH, "New")
    channel = contact.get(F_PRIMARY_CHANNEL, "LinkedIn")
    notes = contact.get(F_CONVERSATION_NOTES, "")
    context = contact.get(F_CONTEXT_FOLLOWUP, "")

    contact_summary = f"""Name: {name}
Company: {company}
Role: {role}
How we met: {how_met} on {met_on}
Relationship: {strength}
Preferred channel: {channel}

What we talked about: {notes}

Why I'm reaching out today: {context}"""

    system_prompt = _load_draft_prompt(voice_profile)

    return call_claude(
        system_prompt=system_prompt,
        user_message=contact_summary,
        model=FAST_MODEL,
        max_tokens=300,
    )


def build_reminder_email(
    due_contacts: list[dict],
    voice_profile: Optional[str] = None,
    today: Optional[str] = None,
) -> tuple[str, str]:
    """
    Build the subject line and plain-text body for the reminder email.

    Drafts a suggested outreach message for each contact.

    Args:
        due_contacts: List of Airtable contact record dicts.
        voice_profile: Optional voice profile text.
        today: Date string for the subject line. Defaults to today.

    Returns:
        (subject, body) tuple.
    """
    today_str = today or date.today().strftime("%B %-d, %Y")
    count = len(due_contacts)
    subject = f"Follow-up queue: {count} contact{'s' if count != 1 else ''} due today"

    lines = [
        f"FOLLOW-UP QUEUE / {today_str}",
        f"{count} contact{'s' if count != 1 else ''} due for outreach today.",
        "",
        "=" * 60,
    ]

    for i, contact in enumerate(due_contacts, 1):
        name = contact.get(F_NAME, "Unknown")
        company = contact.get(F_COMPANY, "")
        role = contact.get(F_ROLE, "")
        strength = contact.get(F_RELATIONSHIP_STRENGTH, "New")
        channel = contact.get(F_PRIMARY_CHANNEL, "LinkedIn")
        context = contact.get(F_CONTEXT_FOLLOWUP, "")

        lines.append("")
        lines.append(f"{i}. {name.upper()}")
        if company or role:
            detail = " / ".join(filter(None, [company, role]))
            lines.append(detail)
        lines.append(f"Relationship: {strength}  |  Channel: {channel}")
        if context:
            lines.append("")
            lines.append("Why today:")
            lines.append(context.split(".")[0].strip() + ".")

        lines.append("")
        lines.append("Suggested message:")
        lines.append("-" * 40)

        try:
            message = draft_outreach_message(contact, voice_profile=voice_profile)
            lines.append(message.strip())
        except Exception as exc:
            lines.append(f"[Draft unavailable: {exc}]")

        lines.append("-" * 40)

        if i < count:
            lines.append("")
            lines.append("=" * 60)

    lines.extend([
        "",
        "=" * 60,
        "",
        "Mark done when you've followed up:",
        "  python -m tracker.tracker done \"[name]\" --notes \"[what you sent]\"",
        "",
        "Snooze if the timing isn't right:",
        "  python -m tracker.tracker snooze \"[name]\" --days 7",
        "",
        "lilyp.ai Relationship Tracker",
    ])

    return subject, "\n".join(lines)


def send_reminders(
    recipient: Optional[str] = None,
    dry_run: bool = False,
    today: Optional[str] = None,
) -> dict:
    """
    Find due contacts, draft messages, send the reminder email.

    Args:
        recipient: Email address to send to. Falls back to TRACKER_REMINDER_EMAIL env var.
        dry_run: If True, print the email instead of sending it.
        today: Override today's date for testing.

    Returns:
        Dict with keys: contacts_found (int), sent (bool), subject (str).
    """
    from dotenv import load_dotenv
    load_dotenv(_ROOT / "config" / "secrets.env")

    from tracker.airtable_sync import get_due_followups

    to = recipient or os.getenv(REMINDER_EMAIL_ENV_KEY)
    if not to and not dry_run:
        raise ValueError(
            f"{REMINDER_EMAIL_ENV_KEY} not set in config/secrets.env. "
            "Add your email address or pass --to when running."
        )

    due = get_due_followups(as_of=today)

    if not due:
        return {"contacts_found": 0, "sent": False, "subject": ""}

    voice_profile = _load_voice_profile()
    subject, body = build_reminder_email(due, voice_profile=voice_profile, today=today)

    if dry_run:
        print(f"\nTO: {to or '[no recipient set]'}")
        print(f"SUBJECT: {subject}")
        print(f"\n{body}")
        return {"contacts_found": len(due), "sent": False, "subject": subject}

    # Send via Gmail
    sys.path.insert(0, str(_ROOT))
    from scripts.google_client import send_email

    # Convert plain text to minimal HTML for Gmail API compatibility
    html_body = "<pre style='font-family:monospace;font-size:13px;line-height:1.6'>"
    html_body += body.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    html_body += "</pre>"

    sent = send_email(to=to, subject=subject, body_html=html_body)
    return {"contacts_found": len(due), "sent": sent, "subject": subject}
