"""
lilyp.ai Relationship Tracker

Voice dump or text note → Claude → structured Airtable contact record.

Usage:
  python -m tracker.tracker add "met Sarah Chen at PropTech Vancouver..."
  python -m tracker.tracker event "PropTech Vancouver April 2026"
  python -m tracker.tracker digest
  python -m tracker.tracker status
  python -m tracker.tracker done "Sarah Chen" --notes "Sent her the Claude article"
  python -m tracker.tracker snooze "Sarah Chen" --days 7
  python -m tracker.tracker send-reminders --dry-run
  python -m tracker.tracker send-reminders --to you@example.com
  python -m tracker.tracker voice-setup
  python -m tracker.tracker setup --create
"""

import json
import os
import sys
from datetime import date
from pathlib import Path

import click

sys.path.insert(0, str(Path(__file__).parent.parent))

from tracker.parser import parse_contact_dump
from tracker.followup import generate_digest, format_status_summary
from tracker.config import DORMANCY_THRESHOLD_DAYS


@click.group()
def cli():
    """lilyp.ai Relationship Tracker - voice dump to structured Airtable record."""
    pass


@cli.command()
@click.argument("dump")
@click.option("--event", default=None, help="Event name to link this contact to.")
@click.option("--dry-run", is_flag=True, help="Parse only - do not write to Airtable.")
def add(dump: str, event: str | None, dry_run: bool):
    """
    Parse a voice dump or text note and create a Contact record in Airtable.

    DUMP is the raw text - voice transcript or sparse notes about a person you met.
    """
    click.echo(f"\nParsing contact dump...")

    result = parse_contact_dump(raw_input=dump, dry_run=dry_run)
    contact = result.primary

    click.echo(f"\n-- Parsed: {contact.name} --")
    if contact.company:
        click.echo(f"  Company:    {contact.company}")
    if contact.role:
        click.echo(f"  Role:       {contact.role}")
    click.echo(f"  How met:    {contact.how_met} on {contact.met_on}")
    if contact.tags:
        click.echo(f"  Tags:       {', '.join(contact.tags)}")
    click.echo(f"\n  Notes:      {contact.conversation_notes}")
    click.echo(f"\n  Follow-up:  {contact.context_for_followup}")
    click.echo(f"  In:         {contact.suggested_followup_days} days via {contact.primary_channel}")

    if result.additional_contacts:
        click.echo(f"\n  Also mentioned ({len(result.additional_contacts)} skeleton contact(s) to create):")
        for ac in result.additional_contacts:
            role_str = f", {ac.role}" if ac.role else ""
            company_str = f" at {ac.company}" if ac.company else ""
            click.echo(f"    • {ac.name}{company_str}{role_str}")

    if dry_run:
        click.echo("\n[DRY RUN] No records written.")
        return

    from tracker.airtable_sync import (
        create_contact, create_interaction, create_skeleton_contact,
        create_event, link_contact_to_event,
    )

    # Resolve or create event
    event_id: str | None = None
    if event:
        click.echo(f"\nLinking to event: {event}")
        event_id = create_event(name=event, event_date=date.today().isoformat())

    # Create primary contact
    contact_id = create_contact(contact, event_id=event_id)
    click.echo(f"\n+ Contact created: {contact.name} ({contact_id})")

    # Log initial interaction
    create_interaction(
        contact_id=contact_id,
        notes=contact.conversation_notes,
        interaction_type="Voice Note Logged",
    )

    # Link to event if provided
    if event_id:
        link_contact_to_event(contact_id, event_id)

    # Create skeleton contacts
    for skeleton in result.additional_contacts:
        skeleton_id = create_skeleton_contact(skeleton, referred_by_id=contact_id)
        click.echo(f"+ Skeleton contact created: {skeleton.name} ({skeleton_id})")

    click.echo(f"\nFollow-up scheduled in {contact.suggested_followup_days} days via {contact.primary_channel}.")


@cli.command()
@click.argument("event_name")
@click.option("--date", "event_date", default=None, help="Event date YYYY-MM-DD. Defaults to today.")
@click.option("--type", "event_type", default="Meetup", help="Event type (Conference, Meetup, etc.)")
@click.option("--location", default="", help="Event location.")
@click.option("--dry-run", is_flag=True, help="Do not write to Airtable.")
def event(event_name: str, event_date: str | None, event_type: str, location: str, dry_run: bool):
    """
    Create an Event record and enter batch-add mode for contacts met there.

    After creating the event, enter contact dumps one at a time.
    All contacts created will be linked to this event.
    """
    today_str = date.today().isoformat()
    resolved_date = event_date or today_str

    click.echo(f"\nEvent: {event_name} ({resolved_date})")

    if dry_run:
        click.echo("[DRY RUN] Event mode - no records will be written.")
    else:
        from tracker.airtable_sync import create_event as _create_event
        event_id = _create_event(
            name=event_name,
            event_date=resolved_date,
            event_type=event_type,
            location=location,
        )
        click.echo(f"+ Event record created ({event_id})")

    click.echo("\nBatch mode: enter a contact dump for each person you met.")
    click.echo("Type 'done' on its own line to finish.\n")

    contact_count = 0
    while True:
        click.echo(f"Contact {contact_count + 1} (or 'done' to finish):")
        dump = click.get_text_stream("stdin").readline().strip()

        if dump.lower() == "done" or not dump:
            break

        result = parse_contact_dump(raw_input=dump, dry_run=dry_run)
        contact = result.primary
        click.echo(f"  → {contact.name} ({contact.how_met}) - follow-up in {contact.suggested_followup_days}d")

        if not dry_run:
            from tracker.airtable_sync import (
                create_contact, create_interaction, create_skeleton_contact,
                link_contact_to_event,
            )
            cid = create_contact(result.primary, event_id=event_id)
            create_interaction(cid, contact.conversation_notes, "Voice Note Logged")
            link_contact_to_event(cid, event_id)

            for skeleton in result.additional_contacts:
                skeleton_id = create_skeleton_contact(skeleton, referred_by_id=cid)
                click.echo(f"    + skeleton: {skeleton.name} ({skeleton_id})")

        contact_count += 1

    click.echo(f"\n{contact_count} contact(s) added to {event_name}.")


@cli.command()
@click.option("--days", default=7, help="Lookahead window in days for upcoming follow-ups.")
def digest(days: int):
    """Print the follow-up queue digest to stdout."""
    from tracker.airtable_sync import get_due_followups, get_dormant_contacts

    due = get_due_followups()
    dormant = get_dormant_contacts(threshold_days=DORMANCY_THRESHOLD_DAYS)

    output = generate_digest(
        due_contacts=due,
        dormant_contacts=dormant,
        lookahead_days=days,
    )
    click.echo(f"\n{output}")


@cli.command()
def status():
    """Print a brief count of contacts, pending follow-ups, and dormant alerts."""
    from tracker.airtable_sync import (
        _table, get_due_followups, get_dormant_contacts,
    )
    from tracker.config import TABLE_CONTACTS

    all_contacts = _table(TABLE_CONTACTS).all()
    due = get_due_followups()
    dormant = get_dormant_contacts(threshold_days=DORMANCY_THRESHOLD_DAYS)

    summary = format_status_summary(
        total_contacts=len(all_contacts),
        pending_count=len(due),
        dormant_count=len(dormant),
    )
    click.echo(f"\n{summary}")


@cli.command()
@click.argument("question")
@click.option("--limit", default=40, help="Max contacts to include in context.")
def query(question: str, limit: int):
    """
    Ask a plain-language question about your network.

    QUESTION is a natural language question like "who should I warm before my internship search?"
    Claude reads your contact history and returns a specific, strategic answer.
    """
    from tracker.airtable_sync import _table
    from tracker.config import (
        TABLE_CONTACTS, F_NAME, F_COMPANY, F_ROLE, F_TAGS,
        F_RELATIONSHIP_STRENGTH, F_CONTEXT_FOLLOWUP, F_LAST_CONTACTED,
        F_NEXT_FOLLOWUP_DATE, F_FOLLOWUP_STATUS, F_CONVERSATION_NOTES,
        F_REFERRED_BY,
    )
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from scripts.claude_client import call_claude, FAST_MODEL

    click.echo("\nQuerying your network...")

    records = _table(TABLE_CONTACTS).all()[:limit]

    if not records:
        click.echo("No contacts in your network yet. Add some with: tracker add \"...\"")
        return

    # Build a compact network summary for Claude
    lines = []
    for r in records:
        f = r.get("fields", {})
        name = f.get(F_NAME, "Unknown")
        company = f.get(F_COMPANY, "")
        role = f.get(F_ROLE, "")
        tags = ", ".join(f.get(F_TAGS, []))
        strength = f.get(F_RELATIONSHIP_STRENGTH, "New")
        context = f.get(F_CONTEXT_FOLLOWUP, "")
        notes = f.get(F_CONVERSATION_NOTES, "")
        last = f.get(F_LAST_CONTACTED, "")
        next_date = f.get(F_NEXT_FOLLOWUP_DATE, "")
        status = f.get(F_FOLLOWUP_STATUS, "")

        summary = f"- {name}"
        if company: summary += f" ({company}"
        if role: summary += f", {role}"
        if company: summary += ")"
        summary += f" | {strength}"
        if tags: summary += f" | Tags: {tags}"
        if last: summary += f" | Last contacted: {last}"
        if next_date and status == "Pending": summary += f" | Follow-up due: {next_date}"
        if context: summary += f"\n  Context: {context}"
        if notes and not context: summary += f"\n  Notes: {notes[:200]}"
        lines.append(summary)

    network_context = "\n".join(lines)
    today = date.today().isoformat()

    system_prompt = f"""You are a strategic relationship advisor with access to a person's full networking history.

Today is {today}.

Your job is to answer a specific question about the person's network by reasoning over their contact data.
Be specific, direct, and actionable. Name specific people and explain exactly why they are relevant.
Prioritize contacts with the highest strategic relevance to the question.
Surface non-obvious insights -- referral chains, dormant relationships worth reviving, timing considerations.
Do not list every contact. Focus on the 2-4 most relevant ones and explain each clearly.
Keep your answer under 400 words."""

    user_message = f"""My network:

{network_context}

My question: {question}"""

    answer = call_claude(
        system_prompt=system_prompt,
        user_message=user_message,
        model=FAST_MODEL,
        max_tokens=600,
    )

    click.echo(f"\nNETWORK QUERY -- {today}")
    click.echo(f"\nQuestion: {question}\n")
    click.echo(answer)
    click.echo("")


@cli.command()
@click.argument("name")
@click.option("--notes", default="", help="What you sent or discussed.")
@click.option("--type", "interaction_type", default="Message Sent", help="Interaction type.")
def done(name: str, notes: str, interaction_type: str):
    """
    Mark a contact's follow-up as done and schedule the next one.

    NAME is a partial name match (case-insensitive).
    """
    from tracker.airtable_sync import find_contact_by_name, mark_followup_done

    contact = find_contact_by_name(name)
    if not contact:
        click.echo(f"No contact found matching '{name}'.")
        sys.exit(1)

    mark_followup_done(
        contact_id=contact["id"],
        logged_notes=notes or f"Follow-up completed on {date.today().isoformat()}.",
        interaction_type=interaction_type,
    )
    click.echo(f"+ Follow-up logged for {contact.get('Name')}. Next date scheduled.")


@cli.command()
@click.argument("name")
@click.option("--days", required=True, type=int, help="Number of days to snooze.")
def snooze(name: str, days: int):
    """
    Push a contact's follow-up date forward by N days.

    NAME is a partial name match (case-insensitive).
    """
    from tracker.airtable_sync import find_contact_by_name, snooze_followup

    contact = find_contact_by_name(name)
    if not contact:
        click.echo(f"No contact found matching '{name}'.")
        sys.exit(1)

    new_date = snooze_followup(contact["id"], days)
    click.echo(f"+ {contact.get('Name')} snoozed. New follow-up date: {new_date}.")


@cli.command("send-reminders")
@click.option("--to", "recipient", default=None, help="Email address. Falls back to TRACKER_REMINDER_EMAIL env var.")
@click.option("--dry-run", is_flag=True, help="Print the email instead of sending it.")
@click.option("--date", "today", default=None, help="Override today's date (YYYY-MM-DD) for testing.")
def send_reminders_cmd(recipient: str | None, dry_run: bool, today: str | None):
    """
    Find contacts due for follow-up today, draft outreach messages, send reminder email.

    Loads voice_profile.md if it exists in tracker/ to personalize drafted messages.
    Without a voice profile, messages are still contextually correct but not voice-matched.
    Run 'voice-setup' to build your voice profile.
    """
    from tracker.reminders import send_reminders

    if dry_run:
        click.echo("\nDry run -- printing email to stdout (not sending).")
    else:
        click.echo("\nFinding due contacts and drafting outreach messages...")

    result = send_reminders(recipient=recipient, dry_run=dry_run, today=today)

    if not dry_run:
        found = result["contacts_found"]
        sent = result["sent"]
        if found == 0:
            click.echo("No contacts due today.")
        elif sent:
            click.echo(f"+ Reminder sent: {result['subject']}")
        else:
            click.echo(f"[!] Draft built ({found} contact(s)) but email send failed.")


@cli.command("voice-setup")
@click.option("--output", default=None, help="Output path for voice_profile.md. Defaults to tracker/voice_profile.md.")
def voice_setup(output: str | None):
    """
    Print the voice profile questionnaire.

    Answer the 9 questions, then paste your answers into Claude.ai with the
    synthesis instruction at the bottom. Save the output as voice_profile.md
    in the tracker/ folder (or the path you specify with --output).

    Once saved, all reminder emails will draft outreach messages in your voice.
    """
    questionnaire_path = Path(__file__).parent / "prompts" / "voice_questionnaire.md"
    profile_path = Path(output) if output else Path(__file__).parent / "voice_profile.md"

    if not questionnaire_path.exists():
        click.echo(f"[!] Questionnaire not found at {questionnaire_path}")
        sys.exit(1)

    content = questionnaire_path.read_text(encoding="utf-8")
    click.echo(content)
    click.echo(f"\n-- Save your voice_profile.md to: {profile_path}")
    click.echo("   Once saved, reminder emails will draft in your voice automatically.")


@cli.command()
@click.option("--create", is_flag=True, help="Create the Airtable base automatically.")
def setup(create: bool):
    """
    Set up the Airtable base for the Relationship Tracker.

    Without --create, prints manual setup instructions.
    With --create, builds the full base automatically: three tables,
    all fields, linked record fields. Writes TRACKER_BASE_ID to
    config/secrets.env when done.

    Requires AIRTABLE_PAT in config/secrets.env.
    Run once per installation.
    """
    if create:
        _run_create_setup()
        return

    instructions = """
== RELATIONSHIP TRACKER - AIRTABLE SETUP ==

Tip: run with --create to do this automatically.

  python -m tracker.tracker setup --create

Or set it up by hand:

1. Go to airtable.com and create a new base called "Relationship Tracker"

2. Create these three tables:

   TABLE 1: Contacts
   Fields to add (beyond the default Name field):
     Company               - Single line text
     Role                  - Single line text
     LinkedIn URL          - URL
     How We Met            - Single select: Event, Coffee Chat, Online, Intro, Conference, Cold Outreach, Other
     Met On                - Date
     Tags                  - Multiple select: CRE, AI/Tech, Creator Economy, Mentor, Peer, Potential Collab, Warm Lead, Student, Investor
     Relationship Strength - Single select: New, Warming, Strong, Dormant
     Raw Dump              - Long text
     Conversation Notes    - Long text
     Context for Follow-Up - Long text
     Next Follow-Up Date   - Date
     Follow-Up Interval (days) - Number
     Follow-Up Status      - Single select: Pending, Done, Snoozed, No Action Needed
     Last Contacted        - Date
     Follow-Up Count       - Number
     Primary Contact Channel - Single select: Email, LinkedIn, Text, In Person
     Notes History         - Long text
     Source                - Single select: Voice Dump, Text Note, Manual, Event Batch
     Referred By           - Link to Contacts

   TABLE 2: Interactions
   Fields:
     Contact        - Link to Contacts
     Date           - Date
     Type           - Single select: Coffee Chat, Message Sent, Message Received, LinkedIn Comment, Email, Met In Person, Voice Note Logged, Zoom Call
     Notes          - Long text
     Follow-Up Needed - Checkbox

   TABLE 3: Events
   Fields:
     Date           - Date
     Location       - Single line text
     Type           - Single select: Conference, Meetup, Workshop, Online Event, Coffee Series, Other
     Notes          - Long text
     Contacts Met   - Link to Contacts

3. Copy the base ID from the URL (starts with "app")

4. Add to config/secrets.env:
   TRACKER_BASE_ID=appYOURBASEID

5. Create this view in the Contacts table (optional but useful):
   - View name: "Follow-Up Queue"
   - Filter: Follow-Up Status is Pending AND Next Follow-Up Date is on or before today
   - Sort: Next Follow-Up Date ascending
   - Hidden fields: Raw Dump, Notes History

That's it. Run: python -m tracker.tracker status
"""
    click.echo(instructions)


def _run_create_setup() -> None:
    """Handle the --create flow: create the base, report results."""
    from tracker.setup_base import create_tracker_base

    click.echo("\nBuilding your Relationship Tracker base in Airtable...")
    click.echo("This takes about 10 seconds.\n")

    try:
        base_id = create_tracker_base(progress_callback=lambda msg: click.echo(f"  {msg}"))
    except ValueError as e:
        click.echo(f"\n[!] Setup failed: {e}")
        click.echo("\nMake sure AIRTABLE_PAT is set in config/secrets.env.")
        click.echo("Full walkthrough: lilyp.ai/library/connect-airtable-to-claude")
        sys.exit(1)
    except RuntimeError as e:
        click.echo(f"\n[!] Airtable API error: {e}")
        click.echo("\nCheck that your PAT has these scopes: schema.bases:write, schema.bases:read")
        sys.exit(1)

    click.echo(f"\n+ Base created: {base_id}")
    click.echo(f"+ TRACKER_BASE_ID written to config/secrets.env")
    click.echo("\nOpen Airtable — you should see a new base called 'Relationship Tracker'.")
    click.echo("\nNext: log your first contact.")
    click.echo('  python -m tracker.tracker add "Met [name] at [event]. They work at [company]. We talked about [topic]."')


if __name__ == "__main__":
    cli()
