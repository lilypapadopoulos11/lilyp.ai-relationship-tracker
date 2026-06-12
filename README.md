# Relationship Tracker — Plain-English Setup Guide

Hey. I wrote this assuming you haven't done this kind of thing before, because most people haven't. Every step is explained. Nothing is assumed. Let's go.

**Total time: about 15 minutes.**

---

## What this actually does

Relationship Tracker turns messy networking notes into a follow-up system you actually use.

Instead of manually creating contacts, reminders, and notes, you can type (or dictate to text... my favourite!):

"Met Sarah at a CRE conference. She's a leasing manager at Oxford. We talked about tenant experience and I should follow up next month."

The tracker:

creates the contact
categorizes the relationship
schedules the follow-up
stores the context
helps draft future outreach in your voice

Think of it as a CRM built for people who hate CRMs.
---

## Before you start

You need three things:

1. **Claude Code** — download it at claude.ai/download if you don't have it
2. **Python 3.11+** — check by opening the terminal and running `python --version`. If it says "not found," download it at python.org/downloads
3. **An Airtable account** — free tier works. You'll also need a Personal Access Token (explained in step 4 below)

---

## Step 1 — Open this project in Claude Code

If you haven't already, open Claude Code and use File → Open Folder to open the `relationship-tracker` folder (or wherever you saved this project).

The terminal is the panel at the bottom of the screen. If you don't see it, press Ctrl+` (the backtick key, left of the 1 key) to open it.

---

## Step 2 — Install what the tracker needs

In the terminal, paste this and press Enter:

```
pip install -r requirements.txt
```

You'll see text scroll by — that's normal. It's downloading the packages the tracker uses. Wait until it stops and gives you a cursor back.

**What pip is:** Python's package installer — like an app store for Python tools. This command installs everything listed in `requirements.txt`.

---

## Step 3 — Copy the secrets file template

In the terminal:

```
cp config/secrets.env.example config/secrets.env
```

This creates the file where you'll store your private keys.

---

## Step 4 — Add your API keys

Open `config/secrets.env` in any text editor (you can click it in Claude Code's file browser on the left). It looks like this:

```
ANTHROPIC_API_KEY=your_anthropic_api_key_here
AIRTABLE_PAT=your_airtable_personal_access_token_here
TRACKER_BASE_ID=
```

Replace the first two placeholders. Leave `TRACKER_BASE_ID` blank — it gets filled in automatically in the next step.

**ANTHROPIC_API_KEY**
Go to console.anthropic.com → sign in → API Keys → Create new key. Copy the whole thing (starts with `sk-ant-`).

**AIRTABLE_PAT** (Personal Access Token)
Go to airtable.com/create/tokens → Create new token → name it something like "tracker" → add scopes `data.records:read`, `data.records:write`, `schema.bases:read`, and `schema.bases:write` → Create token. Copy the whole string (starts with `pat`).

The schema scopes let `setup --create` build your Airtable base automatically. Without them, you'd have to create all the tables and fields by hand.

Full walkthrough: lilyp.ai/library/connect-airtable-to-claude

Save the file when you're done.

**Note:** `secrets.env` is in `.gitignore`. Your keys will never be uploaded to GitHub.

---

## Step 5 — Build your Airtable base

This command creates your entire Airtable base automatically — all three tables, all the fields, and the Follow-Up Queue view. Nothing to set up by hand.

```
python -m tracker.tracker setup --create
```

When it finishes, open Airtable in your browser. You should see a new base called "Relationship Tracker."

---

## Step 6 — Log your first contact

You're set up. Try it with someone real:

```
python -m tracker.tracker add "Met [name] at [event]. They work at [company] as a [role]. We talked about [topic]. Should follow up [when]."
```

Replace the text in quotes with a real description. The more detail, the better the record — but even two sentences works. Claude parses it, creates the contact in Airtable, and schedules your follow-up.

Check Airtable — you should see the contact appear within a few seconds.

---

## If something breaks

**"python: command not found"**
Try `python3` instead. On some systems it's installed under that name. If that works, use `python3` everywhere.

**"Module not found" after pip install**
Make sure you're in the right folder. Run `pwd` — it should show the project directory. If not, `cd` back into it and run `pip install -r requirements.txt` again.

**Airtable authentication error**
Your `AIRTABLE_PAT` is probably off. Open `secrets.env`, check the token is pasted in full with no spaces around the `=` sign and no quotes around the value.

**Claude API error**
Check `ANTHROPIC_API_KEY` in `secrets.env`. If it's expired, generate a new one at console.anthropic.com.

**Something else**
Copy the full error message and paste it into a Claude chat. Describe what step you were on. Claude is good at reading error messages and telling you exactly what went wrong.

---

## What's next

Full command reference: `python -m tracker.tracker --help`

Build page with all features explained: lilyp.ai/builds/relationship-tracker
