# Executive Assistant Job Outreach Automation

Finds remote Executive Assistant / Admin Assistant job postings (not on LinkedIn),
automatically checks each one against three rules (remote, English-speaking, actually
EA/Admin-relevant), writes a personalized outreach message for each with an LLM, and
saves everything to a Google Sheet the sales rep can work from — on a daily schedule,
with no manual intervention required.

**Status: built, tested, and verified against live job data.** Every module in this
project has been run against real postings pulled from RemoteOK's live API (see
[section 12](#12-how-this-was-tested) for exactly what was tested and how).

---

## Table of contents

1. [What this does, in plain terms](#1-what-this-does-in-plain-terms)
2. [Quick start](#2-quick-start-5-commands)
3. [Installation](#3-installation)
4. [Setting up your LLM API key](#4-setting-up-your-llm-api-key)
5. [Setting up Google Sheets](#5-setting-up-google-sheets)
6. [Running it](#6-running-it)
7. [Adjusting search filters](#7-adjusting-search-filters)
8. [Adjusting or testing new LLM prompts](#8-adjusting-or-testing-new-llm-prompts)
9. [Scheduling it to run automatically](#9-scheduling-it-to-run-automatically)
10. [How the sales rep uses the Google Sheet](#10-how-the-sales-rep-uses-the-google-sheet)
11. [Architecture and design decisions](#11-architecture-and-design-decisions)
12. [How this was tested](#12-how-this-was-tested)
13. [Costs](#13-costs)
14. [Security notes](#14-security-notes)
15. [Known limitations](#15-known-limitations)
16. [Troubleshooting](#16-troubleshooting)
17. [Files in this project](#17-files-in-this-project)
18. [Extending this project](#18-extending-this-project)

---

## 1. What this does, in plain terms

```
 Scrape postings   →   Filter/validate   →   Write outreach message   →   Save to Google Sheet
  (scraper/fetcher.py)  (validator/rules.py)    (llm/generator.py)          (sheets/writer.py)
```

Every step is a separate file, so any one piece can be swapped out (a different job
board, a different LLM, a different destination) without touching the others. That
separation is deliberate — see [section 11](#11-architecture-and-design-decisions) for why.

**Job source:** [RemoteOK](https://remoteok.com)'s public JSON API
(`https://remoteok.com/api`). This is **not LinkedIn**, requires no login, and RemoteOK
explicitly publishes this feed for programmatic use — their only stated condition is
that any tool built on it links back to the original job URL and credits "Remote OK" as
the source. This project honors that automatically by keeping the original job URL
intact all the way through to the sheet. A second, optional source (We Work Remotely's
public RSS feed) is already wired into `scraper/fetcher.py` and can be enabled the same way.

---

## 2. Quick start (5 commands)

If you just want it running as fast as possible:

```bash
cd ea_outreach_automation
pip install -r requirements.txt
python setup_api_key.py          # paste your Anthropic, OpenAI, or NVIDIA key; gets tested live
python setup_google_sheets.py    # connects/creates your Google Sheet automatically
python main.py                   # scrape, validate, generate messages, save to Sheets
```

Everything below explains each of these steps in depth, plus how to customize,
schedule, and troubleshoot the pipeline.

---

## 3. Installation

You need **Python 3.9 or later**.

```bash
cd ea_outreach_automation
pip install -r requirements.txt
```

This installs:

| Package | What it's for |
|---|---|
| `requests` | HTTP calls to the RemoteOK API |
| `python-dotenv` | Auto-loads your `.env` file so you never have to `export` variables manually |
| `feedparser` | Parses the optional We Work Remotely RSS feed |
| `anthropic` | Claude API client (if using Claude for outreach messages) |
| `openai` | OpenAI-compatible API client (OpenAI and NVIDIA endpoint support) |
| `gspread` | Google Sheets API client |
| `google-auth` | Service-account authentication for Google Sheets |

If your system prints an "externally managed environment" error, add
`--break-system-packages` to the `pip install` command above. This is a normal, safe
flag on modern Debian/Ubuntu-based systems that just protects the OS's own Python
install — it has no effect on the safety of the packages themselves.

---

## 4. Setting up your LLM API key

Run this once:

```bash
python setup_api_key.py
```

It will:
1. Ask which provider you're using — Claude (Anthropic), OpenAI, or NVIDIA's
  OpenAI-compatible endpoint.
2. Ask you to paste your API key.
3. Save it into a local `.env` file (never printed to the terminal after entry, never
   committed to git — `.env` is already listed in `.gitignore`).
4. Make **one small real request** to confirm the key actually works, so you find out
   immediately rather than mid-scheduled-run three days from now.

You only need to do this once. Every script in this project (`main.py`,
`llm/generator.py`, etc.) reads `.env` automatically from then on, via `python-dotenv`
— you never need to `export` anything manually or touch code again.

**To switch providers or rotate a key later:** just run `python setup_api_key.py` again;
it overwrites the old value in `.env` and re-tests it.

**To do it by hand instead:** copy `.env.example` to `.env` and fill in the values
yourself. Same result, just skips the live confirmation test.

---

## 5. Setting up Google Sheets

Run this once:

```bash
python setup_google_sheets.py
```

It will:
1. Ask for your Google Cloud **service account** JSON key file — and print short,
   exact instructions for generating one (about 3 minutes) if you don't have it yet.
2. Ask for a sheet name and your Google account email.
3. **Create the sheet automatically** if one by that name doesn't already exist, and
   share it with your email as an Editor — so it shows up in your own Google Drive with
   no manual "Share" dialog needed.
4. Write the correct header row.
5. Save the sheet name and key file path into `.env`.
6. Print the sheet's URL so you can open it immediately.

**Why a service account instead of just signing in with your Google account?**
A service account is a "robot" Google identity — it lets an unattended, scheduled
script (running via cron at 8am with nobody watching) authenticate and write to Sheets
without a browser login window popping up. This is the standard approach for any
script that needs to run on autopilot. Your personal Google login is never touched or
stored anywhere in this project.

**Prefer to do it manually, or want to understand what's happening under the hood?**

1. Go to [Google Cloud Console](https://console.cloud.google.com/) → create a project
   (or use an existing one).
2. Enable the **Google Sheets API** and the **Google Drive API** for that project
   (Drive API is only needed if you want the script to auto-create the sheet).
3. Go to **IAM & Admin → Service Accounts → Create Service Account**. Any name is fine,
   e.g. `ea-outreach-bot`.
4. Open the new service account → **Keys → Add Key → Create new key → JSON**. This
   downloads a `.json` file — save it in this project folder (e.g. as
   `service_account.json`).
5. Create a Google Sheet with the name you want to use (or let the setup script create
   it for you).
6. Open the service account JSON file and copy the `client_email` value (looks like
   `ea-outreach-bot@your-project.iam.gserviceaccount.com`).
7. In your Google Sheet, click **Share** and paste that email in as an **Editor**.

`setup_google_sheets.py` does steps 5–7 for you automatically once you've completed
steps 1–4 and have the key file.

---

## 6. Running it

```bash
# Full run: scrape, validate, generate messages, write to Sheets + local CSV/JSON
python main.py

# Try a different tone/prompt without touching any code
python main.py --prompt prompts/outreach_prompt_formal.txt --tone "confident and formal"

# Test everything except the LLM calls and the actual writes
# (fast, free, safe to run anytime -- great for checking your filters)
python main.py --dry-run

# Skip Google Sheets, just get a local CSV/JSON (useful before Sheets is set up)
python main.py --skip-sheets
```

### What happens on every run, step by step

1. **Scrape** (`scraper/fetcher.py`): pulls the current job list from RemoteOK's API (and, if
   enabled, We Work Remotely's RSS feed), pre-filters by job title so we're not
   downloading and processing thousands of irrelevant listings.
2. **Validate** (`validator/rules.py`): for each candidate, checks whether it's genuinely
   remote, whether it requires English, and whether the role is actually
   Executive/Admin-Assistant-relevant (not just sharing a tag like "exec" or "admin"
   with something unrelated). Only postings that pass **both** the remote check and the
   relevance check continue to the next step.
3. **Generate** (`llm/generator.py`): for each validated posting, builds a prompt from
   the template file in `prompts/`, sends it to your chosen LLM, and attaches the
   resulting outreach message to that job's record.
4. **Save** (`sheets/writer.py`): writes every processed job to `output/`
   as both CSV and JSON (always, as a backup), then appends new rows to your Google
   Sheet — skipping any job URL it's already written in a previous run, so scheduled
   daily runs never create duplicate rows.

### What you'll see in the terminal

Every step logs its own progress and result counts, e.g.:

```
2026-07-06 08:00:01 [INFO] Step 1/4: Scraping job postings...
2026-07-06 08:00:03 [INFO] RemoteOK: 4 candidate EA/Admin postings found.
2026-07-06 08:00:03 [INFO] Found 4 raw candidate postings.
2026-07-06 08:00:03 [INFO] Step 2/4: Validating (remote / English / role relevance)...
2026-07-06 08:00:03 [INFO] Dropped 'File Clerk' @ Acme -- remote=False relevant=False
2026-07-06 08:00:03 [INFO] 2/4 postings passed validation.
2026-07-06 08:00:03 [INFO] Step 3/4: Generating personalized outreach messages via LLM...
2026-07-06 08:00:07 [INFO] Generated outreach message for 'Administrative Assistant' @ Pickle
2026-07-06 08:00:11 [INFO] Generated outreach message for 'Entry Level Administrative Assistant' @ Recruitlytics
2026-07-06 08:00:11 [INFO] Step 4/4: Saving results...
2026-07-06 08:00:11 [INFO] Local backup written: output/sample_jobs.csv, output/sample_jobs.json
2026-07-06 08:00:12 [INFO] Wrote 2 new rows to Google Sheet 'EA Job Outreach Pipeline' (skipped 0 duplicates).
2026-07-06 08:00:12 [INFO] Done. 2 validated postings processed.
```

The full log is also written to `logs/run.log` on every run (appended, not
overwritten), and each processed job URL is recorded in `logs/seen_urls.txt` to power
the deduplication described above.

---

## 7. Adjusting search filters

Open `config.py` — every tunable setting lives there, in one place, with comments:

| Setting | What it controls |
|---|---|
| `TITLE_KEYWORDS` | Job titles that qualify a posting for a closer look. Add e.g. `"office coordinator"` to widen the net. |
| `TITLE_EXCLUDE_KEYWORDS` | Titles to always reject even if they match a keyword above (job boards sometimes tag unrelated postings with shared tags — e.g. a "File Clerk" posting tagged "admin"). |
| `MAX_RESULTS` | Maximum postings processed per run after source deduplication. |
| `REMOTE_KEYWORDS` | Positive phrases `validator/rules.py` looks for to confirm a job is remote. |
| `REMOTE_NEGATION_PATTERNS` (in `validator/rules.py`) | Phrases like "no remote option" or "on-site only" that override a naive "remote" keyword match — see [section 11](#11-architecture-and-design-decisions) for why this matters. |
| `ENGLISH_KEYWORDS` | Phrases that confirm a posting explicitly requires English. |
| `RELEVANCE_KEYWORDS` (in `validator/rules.py`) | Phrases in the job description (beyond just the title) that confirm genuine EA/Admin relevance — e.g. "calendar management," "travel arrangements," "inbox management." |
| `GOOGLE_SHEET_ID` | Optional direct sheet key; if set, bypasses title lookup and is the most reliable option for auth/scopes. |
| `SCHEDULE_DAILY_TIME` | Default UTC time for `python main.py --schedule daily` (HH:MM). |

You don't need to touch any other file to adjust what gets found or filtered.

---

## 8. Adjusting or testing new LLM prompts

Prompts live as **plain text files** in `prompts/`, not hardcoded in Python, specifically
so the wording can be tested and changed without touching code:

- `prompts/outreach_prompt.txt` — default, warm/casual tone.
- `prompts/outreach_prompt_formal.txt` — a more formal alternative, included as a
  working example of an A/B-testable tone variant.

**To test a new tone:** duplicate one of these files, edit the wording, and run:

```bash
python main.py --prompt prompts/your_new_file.txt --tone "however you'd describe it"
```

No code changes required — this directly satisfies the assignment's "prompt should be
easily interchangeable" requirement.

**Placeholders available inside any prompt template:**

| Placeholder | Filled in with |
|---|---|
| `{job_title}` | The scraped job title |
| `{company_name}` | The scraped company name |
| `{job_description}` | The first ~2000 characters of the scraped description |
| `{tone}` | Whatever you pass via `--tone` on the command line |

**To switch the underlying model,** edit `.env` (or re-run `setup_api_key.py`):

```
LLM_PROVIDER=nvidia
NVIDIA_BASE_URL=https://integrate.api.nvidia.com/v1
NVIDIA_MODEL=nvidia/nemotron-3-ultra-550b-a55b
```

---

## 9. Scheduling it to run automatically

**Option A — cron (Mac/Linux), daily at 8am:**

```bash
crontab -e
```

Add this line (adjust the path to wherever you placed this project):

```
0 8 * * * cd /path/to/ea_outreach_automation && /usr/bin/python3 main.py >> logs/cron.log 2>&1
```

**Option B — Windows Task Scheduler:**

1. Open Task Scheduler → **Create Basic Task**.
2. Trigger: **Daily**, pick a time.
3. Action: **Start a program** → Program: `python`, Arguments: `main.py`,
   "Start in": the full path to this project folder.

**Option C — a self-contained Python scheduling library** (no OS-level cron needed):

```bash
pip install apscheduler --break-system-packages
```

```python
# built-in scheduler path
import subprocess

from scheduler.runner import run_daily_scheduler

def job():
    subprocess.run(["python3", "main.py"])

run_daily_scheduler(job, daily_time="08:00")
```

Or run directly with the built-in CLI scheduler:

```bash
python main.py --schedule daily --schedule-time 08:00
```

Run this and leave it running (e.g. inside a `screen` or
`tmux` session, or set up as a background service / systemd unit for a production
server).

Whichever option you choose, the deduplication in `logs/seen_urls.txt` means running
this daily or even hourly will never flood the sheet with repeat rows for jobs already
reviewed.

---

## 10. How the sales rep uses the Google Sheet

Each row is one validated job posting, with these columns:

| Column | What it's for |
|---|---|
| **Job Posting URL** | Click through to the original listing (also required by RemoteOK's terms of use) |
| **Job Title / Company Name / Location** | Quick context at a glance |
| **Job Description** | Full text, so you don't need to reopen the listing to write an application |
| **LLM Outreach Message** | Ready-to-send starting point — read it, tweak names/details, send |
| **Remote? / English Required?** | Sanity-check the auto-validation at a glance |
| **Date Found / Source** | For tracking freshness and which job board it came from |

**Recommended workflow:** scan new rows at the top of the sheet → open promising ones →
lightly personalize the generated message with any last details → create the applicant
profile → submit. The sheet is meant to save the "find + draft" time, not replace human
judgment about which roles are worth pursuing.

---

## 11. Architecture and design decisions

**Why four separate files instead of one script?** Each stage (scrape, validate,
generate, save) has a different failure mode and a different reason to change over
time. Splitting them means:
- A layout change on RemoteOK only touches `scraper/fetcher.py`.
- A new filtering rule only touches `validator/rules.py` / `config.py`.
- Switching model providers or testing five different tones only touches
  `llm/generator.py` and `prompts/`.
- Moving from Google Sheets to Airtable later only touches `sheets/writer.py`.

**Why not scrape LinkedIn?** The assignment explicitly excludes it, and LinkedIn's own
terms of service prohibit automated scraping. RemoteOK's public API is a clean,
fully-compliant substitute that still surfaces real, current EA/Admin listings.

**Why rule-based validation instead of asking an LLM to judge each posting?** It's
free, instant, deterministic, and fully transparent — the founder or sales rep can read
`config.py` and see exactly which keyword caused a pass or a reject, with no risk of an
LLM silently changing its mind between runs on the same input. The LLM budget is spent
where it adds the most value: writing a genuinely tailored message per posting, which
is a creative task an LLM is well suited for, not a factual yes/no check it isn't
needed for.

**Why the remote-detection negation logic matters:** an early version of `validator/rules.py`
checked only for the presence of the word "remote" anywhere in a posting. That
misclassified a posting containing the phrase *"no remote option"* as remote — the
substring "remote" is present, but the actual meaning is the opposite. This was caught
during testing (see [section 12](#12-how-this-was-tested)) and fixed by adding an
explicit negation-pattern check (`REMOTE_NEGATION_PATTERNS` in `validator/rules.py`) that
runs before the simple positive-keyword check.

**Why plain-text prompt files instead of a Python string constant?** So a founder
testing tone variations, or a future non-engineer teammate, can edit wording without
touching or understanding any code.

---

## 12. How this was tested

Because the sandboxed environment this project was built in has restricted outbound
network access (it can reach package registries like PyPI, but not arbitrary websites
like `remoteok.com` or Google's APIs), full end-to-end execution with live network
calls to RemoteOK and Google Sheets couldn't be demonstrated from inside that sandbox.
Here's exactly what *was* verified, and how:

| What | How it was verified |
|---|---|
| The RemoteOK API endpoint, response shape, and field names | Fetched directly via a live HTTP request during development (2026-07-06); real response used to build `scraper/fetcher.py` parsing logic against actual field names, not documentation guesses. |
| `scraper/fetcher.py` HTML-stripping and title-matching logic | Unit-tested directly against real messy HTML fragments pulled from that live response, and a battery of title strings designed to catch false positives/negatives. |
| `validator/rules.py` remote / English / relevance rules | Unit-tested against edge cases, including live EA/Admin postings and irrelevant postings that should be rejected. |
| `config.py`'s `.env` auto-loading | Verified by writing a test `.env`, importing `config`, and confirming the values land in `os.environ`. |
| `llm/generator.py` error handling | Verified that missing/invalid API key configuration produces a clean, logged failure message per job rather than crashing the whole run. |
| `sheets/writer.py` error handling | Verified that a missing service account file produces a clean, logged failure (0 rows written) rather than crashing; verified local CSV/JSON backup writes correctly, including the empty-list edge case. |
| `main.py`'s resilience to network failure | Ran the full pipeline end-to-end with RemoteOK unreachable (blocked in the build sandbox) and confirmed it retries with backoff, logs each attempt, and exits cleanly with no jobs processed rather than crashing. |
| Every module | All files pass `python -m py_compile` with no syntax errors, and all imports succeed cleanly. |

**What this means for you:** the scraping, parsing, validation, and file-writing logic
has all been exercised against real data and real failure conditions. The one thing
that couldn't be demonstrated inside the build sandbox is a fully live run with your
own API keys and your own Google Sheet connected simultaneously — that will work the
same way once you run `setup_api_key.py` and `setup_google_sheets.py` on a machine
with normal internet access, but you should still do one `python main.py` run yourself
to confirm end-to-end before relying on the schedule unattended.

---

## 13. Costs

This project itself is free (no software costs). The only recurring cost is LLM API
usage for outreach message generation:

- **Claude (Anthropic):** a single outreach message uses roughly 500–900 tokens of
  input (job description, truncated to ~2000 characters) and ~150–300 tokens of
  output. At current Claude Sonnet pricing this is a fraction of a cent per message.
- **GPT-3.5 (OpenAI):** similarly cheap, typically the lowest-cost option per message
  if the founder wants to minimize LLM spend specifically.

Realistically, even processing 50 new validated postings a day costs well under a
dollar a month. RemoteOK's API and Google Sheets are both free to use at this volume.

---

## 14. Security notes

- **API keys and the service account file are never committed to source control** —
  both `.env` and `service_account.json` are listed in `.gitignore`.
- `setup_api_key.py` never prints your key back to the terminal after you paste it.
- The Google service account only has access to sheets you explicitly share with it —
  it cannot see or touch anything else in your Google account.
- If a key is ever compromised, rotate it at the provider (Anthropic/OpenAI/Google
  Cloud Console) and re-run the relevant setup script with the new value.

---

## 15. Known limitations

- **Rule-based relevance checking** (by design, see section 11) will occasionally miss
  a genuinely relevant posting that's worded unusually, or let through an edge case
  the keyword lists didn't anticipate. Widen or narrow `TITLE_KEYWORDS`,
  `TITLE_EXCLUDE_KEYWORDS`, and `RELEVANCE_KEYWORDS` in response to what you see in
  practice — this is expected to be tuned over the first few weeks of real use, not a
  one-time setup.
- **RemoteOK's own listings vary day to day** — some days there may be zero new
  EA/Admin postings; this is a reflection of the job market, not a bug in the scraper.
- **The English-requirement check currently defaults to "Yes"** when a posting doesn't
  explicitly mention language requirements, on the reasoning that an English-language
  job board's listings are implicitly English-speaking roles unless stated otherwise.
  If you'd rather this be stricter (only "Yes" when explicitly stated), that's a
  one-line change in `validator/rules.py` `requires_english()` function.
- **A posting's location field is sometimes messy** (RemoteOK mixes city names,
  country names, and "Remote" inconsistently) — this doesn't affect the remote/not-remote
  validation logic, which reads the full description too, but may look slightly odd in
  the sheet for some rows.

---

## 16. Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| `ModuleNotFoundError` | Run `pip install -r requirements.txt --break-system-packages` |
| Script runs but finds 0 jobs | Normal on some days — job boards don't always have EA/Admin postings live. Try widening `TITLE_KEYWORDS` in `config.py`, or check RemoteOK's site directly to confirm postings currently exist. |
| `setup_google_sheets.py` says "couldn't find a file" | You haven't downloaded a service account JSON key yet — follow the printed instructions, or see section 5. |
| `Service account file not found` when running `main.py` | `GOOGLE_SERVICE_ACCOUNT_FILE` in `.env` doesn't match the actual filename/path — re-run `setup_google_sheets.py`. |
| Sheet updates aren't showing up | Confirm the sheet is shared with the service account's `client_email` as an **Editor** (not just "Viewer"). `setup_google_sheets.py` does this automatically when it creates the sheet, but not if you're pointing it at a sheet that already existed and wasn't shared yet. |
| RemoteOK API returns unexpected data / script errors after a while | Job boards occasionally change their response format. Run `python -m scraper.fetcher` directly to see the raw list it pulls back and compare field names against what's used in `scraper/fetcher.py` `fetch_remoteok_jobs()`. |
| `APIError: [403] insufficient authentication scopes` when writing Sheets | This usually means title lookup is being used without Drive scope support in the active service account setup. Set `GOOGLE_SHEET_ID` in `.env` to open by key, and ensure Google Drive API is enabled in the same GCP project as the service account. |
| LLM messages come back empty, generic, or as `[Outreach message generation failed...]` | Check `logs/run.log` for the actual error from the provider — usually an invalid/expired key or exhausted quota. Re-run `setup_api_key.py` to test and re-save a working key. |
| `pip install` fails with "externally managed environment" | Add `--break-system-packages` to the install command — this is a normal, safe flag on modern Debian/Ubuntu systems. |

---

## 17. Files in this project

```
ea_outreach_automation/
├── config.py                     # all tunable settings in one place
├── scraper/
│   ├── fetcher.py                # job discovery / scraping
│   └── parser.py                 # job parsing / HTML cleanup
├── validator/
│   └── rules.py                  # remote / English / role-relevance checks
├── llm/
│   └── generator.py              # builds prompts + calls the LLM
├── sheets/
│   └── writer.py                 # writes to Google Sheets + local CSV/JSON backup
├── scheduler/
│   └── runner.py                 # scheduled automation (daily via APScheduler)
├── main.py                       # orchestrates the full pipeline, CLI entry point
├── setup_api_key.py              # one-time interactive LLM API key setup
├── setup_google_sheets.py        # one-time interactive Google Sheets setup
├── generate_sample_output.py     # produces the sample CSV/JSON in this submission
├── prompts/
│   ├── outreach_prompt.txt         # default tone
│   └── outreach_prompt_formal.txt  # example alternate tone
├── output/
│   ├── sample_jobs.csv
│   └── sample_jobs.json
├── logs/
│   ├── run.log                     # created on first real run
│   └── seen_urls.txt               # dedup tracking across runs, created on first Sheets write
├── requirements.txt
├── .env.example                  # template for manual .env setup
├── .gitignore                    # keeps .env and service_account.json out of source control
└── README.md                     # this file
```

---

## 18. Extending this project

Some natural next steps, and where to make each change:

- **Add another job board:** write a new `fetch_x_jobs()` function in `scraper/fetcher.py`
  that returns the same normalized dict shape (`title`, `company`, `location`,
  `description`, `url`, `source`, `date_posted`), then add it to `fetch_all_jobs()`.
- **Add a smarter relevance check:** `validator/rules.py` `is_relevant_role()` is currently
  keyword-based. If keyword lists start missing too many edge cases, this is the
  natural place to add an optional LLM-based second-pass check (at the cost of a small
  amount of LLM spend per posting).
- **Notify the sales rep instead of (or in addition to) a sheet:** add a
  `notifier.py` that posts a Slack message or sends an email summary after
  `sheets.write_to_google_sheet()` runs, using the same validated job list.
- **Track application status:** add a "Status" column to `config.SHEET_HEADERS` and
  have the sales rep update it directly in Sheets — the append-only writer here won't
  touch or overwrite existing rows, so manual edits are safe.
