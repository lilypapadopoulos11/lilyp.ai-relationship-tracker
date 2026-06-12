# Relationship Tracker

A lightweight personal CRM for people who hate CRMs.

You describe someone you met in plain English. The tracker turns it into a structured contact record, schedules your follow-up, and when the time comes, drafts the outreach in your voice.

```text
Met Sarah at a networking event. She's a product manager at a mid-size SaaS company.
We talked about AI workflows and she mentioned she's been trying to build something
similar at work. Should follow up in two weeks and send her the article we discussed.
```

That one note becomes a contact, a categorized relationship, stored conversation context, a scheduled follow-up, and eventually a draft message that sounds like you wrote it.

---

## Honest requirements

This is a working personal project, not a one-click app. Setup takes 15 to 90 minutes depending on your comfort level.

You should be okay with:

- opening a terminal
- running a few commands
- creating API keys and pasting them into a file

You will need:

- **Python 3.11 or newer**
- **Claude Code** — download at claude.ai/download
- **An Anthropic API key** — from console.anthropic.com
- **An Airtable account** — free tier works
- **An Airtable Personal Access Token** — explained in Step 5

**What this costs:**
Airtable's free tier is enough for normal use. The Anthropic API charges per use — light personal use typically costs less than $1/month. Claude Code may require a paid Anthropic plan depending on your account. The code in this repo is free.

---

## Privacy

When you add a contact, your notes are sent to the Anthropic API for parsing. Structured contact data is stored in your Airtable base, which you own and control.

Do not enter sensitive, confidential, or private information unless you are comfortable with that data being processed by Anthropic and stored in Airtable. Your API keys stay local in `config/secrets.env` and are never uploaded to GitHub.

---

## Step 1 — Find your Python command

Open a terminal and run:

```bash
python --version
```

You need 3.11 or newer. If that does not work, try `python3 --version`, or on Windows, `py --version`.

**Write down whichever one works.** Every command in this guide uses `python` — swap in your version if it is different.

If Python is not installed, download it at python.org/downloads.

---

## Step 2 — Open this project in Claude Code

Open Claude Code and use **File > Open Folder** to open the folder where you saved this project.

The terminal is the panel at the bottom. If you do not see it, press **Ctrl+`** (the backtick key, left of the 1 key) to open it.

---

## Step 3 — Install dependencies

In the terminal:

```bash
pip install -r requirements.txt
```

Text will scroll by — that is normal. Wait until you get a cursor back.

If `pip` does not work, try `python -m pip install -r requirements.txt` (using your Python command from Step 1).

---

## Step 4 — Create your secrets file

**Mac or Linux:**
```bash
cp config/secrets.env.example config/secrets.env
```

**Windows PowerShell:**
```powershell
Copy-Item config\secrets.env.example config\secrets.env
```

**No terminal option:** Open the `config` folder, duplicate `secrets.env.example`, and rename the copy `secrets.env`.

---

## Step 5 — Add your API keys

Open `config/secrets.env` in any text editor. It looks like this:

```
ANTHROPIC_API_KEY=your_anthropic_api_key_here
AIRTABLE_PAT=your_airtable_personal_access_token_here
TRACKER_BASE_ID=
```

Replace the first two placeholders. Leave `TRACKER_BASE_ID` blank — it gets filled in automatically.

**Anthropic API key:**
Go to console.anthropic.com > API Keys > Create new key. Copy the full key (starts with `sk-ant-`).

**Airtable Personal Access Token:**
Go to airtable.com/create/tokens > Create new token. Name it anything. Add these four scopes:

```
data.records:read
data.records:write
schema.bases:read
schema.bases:write
```

Create the token and copy the full string (starts with `pat`).

Save `config/secrets.env` when done.

---

## Step 6 — Build your Airtable base

```bash
python -m tracker.tracker setup --create
```

This creates your entire Airtable base automatically — all three tables, all fields, and the Follow-Up Queue view. Nothing to set up by hand.

Open Airtable in your browser. You should see a new base called **Relationship Tracker**.

---

## Step 7 — Log your first contact

```bash
python -m tracker.tracker add "Met [name] at [event/context]. They work at [company] as a [role]. We talked about [topic]. Should follow up [when]."
```

Replace the text in quotes with a real description. Two sentences is enough. Check Airtable — the contact should appear within a few seconds.

---

## Step 8 — Set up your writing voice

This is the part that makes the tracker feel like yours. Run:

```bash
python -m tracker.tracker voice-setup
```

It walks you through a short questionnaire about how you actually write professional messages — not how you think you should write them. Once done, every follow-up draft the tracker suggests will sound like you wrote it, not like a template.

---

## What to do next

Run `python -m tracker.tracker --help` to see all available commands.

The ones you will use most:

- `add` — log a new contact from a voice dump or text note
- `digest` — see everyone who needs a follow-up and suggested outreach
- `done` — mark a follow-up complete
- `snooze` — push a follow-up date back
- `event` — log multiple contacts from the same event at once

The full build page with feature explanations is at lilyp.ai/builds/relationship-tracker.

---

## Troubleshooting

**`python: command not found`**
Use whichever command worked in Step 1 (`python3` or `py`).

**`pip: command not found`**
Try `python -m pip install -r requirements.txt` instead.

**`Module not found` after installing**
Make sure you are in the right folder. Run `pwd` (Mac/Linux) or `cd` (Windows) to check — it should show the project directory.

**Airtable authentication error**
Open `config/secrets.env`. Check that your token is pasted in full, with no spaces around the `=` and no quotes around the value.

**Claude API error**
Check your `ANTHROPIC_API_KEY` in `config/secrets.env`. If it is expired, generate a new one at console.anthropic.com.

**Something else**
Copy the full error message and paste it into a Claude chat. Mention what step you were on and what OS you are using. Claude is good at reading terminal errors.
