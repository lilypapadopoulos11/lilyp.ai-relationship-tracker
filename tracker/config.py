"""
Relationship Tracker — configuration constants.

All Airtable field names and follow-up interval defaults live here.
Schema changes only need to happen in this file.
"""

from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / "config" / "secrets.env")

# ── Airtable base (separate from Content Studio) ───────────────────────────
# Set TRACKER_BASE_ID in config/secrets.env, or run tracker.py setup to create it.
TRACKER_BASE_ID_ENV_KEY = "TRACKER_BASE_ID"

# ── Table names ─────────────────────────────────────────────────────────────
TABLE_CONTACTS = "Contacts"
TABLE_INTERACTIONS = "Interactions"
TABLE_EVENTS = "Events"

# ── Contacts field names ─────────────────────────────────────────────────────
F_NAME = "Name"
F_COMPANY = "Company"
F_ROLE = "Role"
F_LINKEDIN = "LinkedIn URL"
F_HOW_MET = "How We Met"
F_MET_ON = "Met On"
F_TAGS = "Tags"
F_RELATIONSHIP_STRENGTH = "Relationship Strength"
F_RAW_DUMP = "Raw Dump"
F_CONVERSATION_NOTES = "Conversation Notes"
F_CONTEXT_FOLLOWUP = "Context for Follow-Up"
F_NEXT_FOLLOWUP_DATE = "Next Follow-Up Date"
F_FOLLOWUP_INTERVAL = "Follow-Up Interval (days)"
F_FOLLOWUP_STATUS = "Follow-Up Status"
F_LAST_CONTACTED = "Last Contacted"
F_FOLLOWUP_COUNT = "Follow-Up Count"
F_PRIMARY_CHANNEL = "Primary Contact Channel"
F_NOTES_HISTORY = "Notes History"
F_SOURCE = "Source"
F_REFERRED_BY = "Referred By"

# ── Interactions field names ──────────────────────────────────────────────────
F_INT_CONTACT = "Contact"
F_INT_DATE = "Date"
F_INT_TYPE = "Type"
F_INT_NOTES = "Notes"
F_INT_FOLLOWUP_NEEDED = "Follow-Up Needed"
F_INT_NEXT_STEP = "Next Step"

# ── Events field names ────────────────────────────────────────────────────────
F_EVT_NAME = "Event Name"
F_EVT_DATE = "Date"
F_EVT_LOCATION = "Location"
F_EVT_TYPE = "Type"
F_EVT_NOTES = "Notes"
F_EVT_CONTACTS = "Contacts Met"

# ── Follow-up interval defaults (days) ───────────────────────────────────────
FOLLOWUP_INTERVALS: dict[str, int | dict[str, int]] = {
    "New": {
        "Event": 5,
        "Conference": 5,
        "Coffee Chat": 7,
        "Intro": 10,
        "Online": 10,
        "Cold Outreach": 14,
        "Other": 14,
    },
    "Warming": 21,
    "Strong": 45,
    "Dormant": 90,
}

# Days of no interaction before a Warming/Strong contact is flagged dormant
DORMANCY_THRESHOLD_DAYS = 60

# ── Valid field values ────────────────────────────────────────────────────────
HOW_MET_VALUES = ["Event", "Coffee Chat", "Online", "Intro", "Conference", "Cold Outreach", "Other"]
TAG_VALUES = ["CRE", "AI/Tech", "Creator Economy", "Mentor", "Peer", "Potential Collab", "Warm Lead", "Student", "Investor"]
RELATIONSHIP_STRENGTH_VALUES = ["New", "Warming", "Strong", "Dormant"]
FOLLOWUP_STATUS_VALUES = ["Pending", "Done", "Snoozed", "No Action Needed"]
PRIMARY_CHANNEL_VALUES = ["Email", "LinkedIn", "Text", "In Person"]
SOURCE_VALUES = ["Voice Dump", "Text Note", "Manual", "Event Batch"]
INTERACTION_TYPE_VALUES = [
    "Coffee Chat", "Message Sent", "Message Received", "LinkedIn Comment",
    "Email", "Met In Person", "Voice Note Logged", "Zoom Call",
]
