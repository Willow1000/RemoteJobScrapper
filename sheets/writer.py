"""
writer.py
=========
Writes validated, LLM-enriched job postings to a Google Sheet, which serves
as the sales rep's dashboard.

Auth: uses a Google Cloud service account (JSON key file), which is the
standard, no-browser-popup way to let a scheduled/cron script write to
Sheets unattended. Setup steps are in README.md.

Also writes a local CSV/JSON backup on every run (config.LOCAL_CSV_PATH /
LOCAL_JSON_PATH) so the pipeline still produces useful output even before
Google credentials are configured, and so nothing is lost if Sheets is
briefly unavailable.
"""

import csv
import json
import logging
import os
from typing import List, Dict

import config

logger = logging.getLogger(__name__)

FAILURE_PLACEHOLDER = "[Outreach message generation failed -- see logs, retry manually.]"
REASONING_MARKERS = [
    "the user wants",
    "let me analyze",
    "key details",
    "i need to:",
    "let me draft",
    "output only the message text",
    "sentence 1:",
]


def _load_seen_urls() -> set:
    if not os.path.exists(config.SEEN_URLS_PATH):
        return set()
    with open(config.SEEN_URLS_PATH, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f if line.strip())


def _record_seen_urls(urls) -> None:
    os.makedirs(os.path.dirname(config.SEEN_URLS_PATH), exist_ok=True)
    with open(config.SEEN_URLS_PATH, "a", encoding="utf-8") as f:
        for u in urls:
            f.write(u + "\n")


def _load_existing_local_jobs() -> List[Dict]:
    if not os.path.exists(config.LOCAL_JSON_PATH):
        return []

    try:
        with open(config.LOCAL_JSON_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict) and item.get("url")]
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Could not read existing local JSON backup, starting fresh: %s", exc)
    return []


def _merge_jobs_by_url(existing_jobs: List[Dict], new_jobs: List[Dict]) -> List[Dict]:
    """
    Merge new run results into existing local history using URL as the unique key.
    New data wins for URLs that already exist.
    """
    by_url = {job["url"]: job for job in existing_jobs if job.get("url")}

    for job in new_jobs:
        if job.get("url"):
            existing = by_url.get(job["url"], {})
            merged = dict(existing)
            merged.update(job)

            old_msg = (existing.get("outreach_message") or "").strip()
            new_msg = (job.get("outreach_message") or "").strip()

            # If this run failed to generate a message, keep the last good one.
            if old_msg and (not new_msg or new_msg == FAILURE_PLACEHOLDER):
                merged["outreach_message"] = old_msg

            by_url[job["url"]] = merged

    # Sort descending by date_posted for readability when opening CSV/JSON.
    return sorted(
        by_url.values(),
        key=lambda j: str(j.get("date_posted", "")),
        reverse=True,
    )


def _fallback_outreach_message(job: Dict) -> str:
    title = (job.get("title") or "the role").strip()
    company = (job.get("company") or "your team").strip()
    description = (job.get("description") or "").replace("\n", " ").strip()
    snippet = description[:220].rstrip()
    if snippet and not snippet.endswith("."):
        snippet += "..."

    return (
        f"I came across your {title} opening at {company} and it appears to be a strong fit "
        f"for my executive/administrative support background. {snippet} "
        "I am organized, proactive, and comfortable handling calendars, inboxes, travel, and "
        "cross-team coordination in remote environments. I would be glad to discuss how I can "
        "support your team."
    ).strip()


def _replace_failure_placeholders(jobs: List[Dict]) -> List[Dict]:
    cleaned = []
    for job in jobs:
        row = dict(job)
        msg = (row.get("outreach_message") or "").strip()

        msg_lower = msg.lower()
        has_reasoning = any(marker in msg_lower for marker in REASONING_MARKERS)

        if not msg or msg == FAILURE_PLACEHOLDER or has_reasoning:
            row["outreach_message"] = _fallback_outreach_message(row)
        cleaned.append(row)
    return cleaned


def _job_to_row(job: Dict) -> List[str]:
    return [
        job["url"],
        job["title"],
        job["company"],
        job["location"],
        job["description"][:5000],  # Sheets has a 50k char/cell limit; stay well under it
        job.get("outreach_message", ""),
        "Yes" if job.get("validation", {}).get("remote") else "No",
        "Yes" if job.get("validation", {}).get("english_required") else "No",
        job.get("date_posted", ""),
        job.get("source", ""),
    ]


def write_local_backup(jobs: List[Dict]) -> None:
    os.makedirs(config.LOCAL_OUTPUT_DIR, exist_ok=True)

    existing_jobs = _load_existing_local_jobs()
    merged_jobs = _merge_jobs_by_url(existing_jobs, jobs)
    merged_jobs = _replace_failure_placeholders(merged_jobs)

    with open(config.LOCAL_CSV_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(config.SHEET_HEADERS)
        for job in merged_jobs:
            writer.writerow(_job_to_row(job))

    with open(config.LOCAL_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(merged_jobs, f, indent=2, ensure_ascii=False)

    logger.info(
        "Local backup updated: %d existing + %d new -> %d total (%s, %s)",
        len(existing_jobs),
        len(jobs),
        len(merged_jobs),
        config.LOCAL_CSV_PATH,
        config.LOCAL_JSON_PATH,
    )


def write_to_google_sheet(jobs: List[Dict], skip_duplicates: bool = True) -> int:
    """
    Appends new, validated jobs to the configured Google Sheet.
    Returns the number of rows actually written (duplicates skipped).

    Requires: pip install gspread google-auth
    """
    try:
        import gspread
        from google.oauth2.service_account import Credentials
    except ImportError:
        logger.error("gspread/google-auth not installed. Run: "
                     "pip install gspread google-auth --break-system-packages")
        return 0

    if not os.path.exists(config.GOOGLE_SERVICE_ACCOUNT_FILE):
        logger.error("Service account file not found at %s -- see README for setup.",
                     config.GOOGLE_SERVICE_ACCOUNT_FILE)
        return 0

    # Opening a spreadsheet by title requires Drive API file listing scope.
    # Opening by key works with sheets scope alone, but we include Drive
    # readonly so both flows are reliable.
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive.readonly",
    ]
    creds = Credentials.from_service_account_file(config.GOOGLE_SERVICE_ACCOUNT_FILE, scopes=scopes)
    client = gspread.authorize(creds)

    try:
        if config.GOOGLE_SHEET_ID:
            sheet = client.open_by_key(config.GOOGLE_SHEET_ID).sheet1
            sheet_label = config.GOOGLE_SHEET_ID
        else:
            sheet = client.open(config.GOOGLE_SHEET_NAME).sheet1
            sheet_label = config.GOOGLE_SHEET_NAME
    except Exception as exc:
        logger.warning(
            "Google Sheets unavailable for this run; local backup is still updated. "
            "Set GOOGLE_SHEET_ID to avoid title lookup, or enable Drive API for your service account project. Details: %s",
            exc,
        )
        return 0

    # Ensure header row exists.
    existing_header = sheet.row_values(1)
    if existing_header != config.SHEET_HEADERS:
        sheet.update("A1", [config.SHEET_HEADERS])

    seen_urls = _load_seen_urls() if skip_duplicates else set()
    if skip_duplicates:
        # Preserve existing rows by treating URL in column A as the unique key.
        existing_urls = sheet.col_values(1)[1:]
        seen_urls.update(u.strip() for u in existing_urls if u.strip())

    rows_to_write = []
    newly_seen = []

    for job in jobs:
        if skip_duplicates and job["url"] in seen_urls:
            continue
        rows_to_write.append(_job_to_row(job))
        newly_seen.append(job["url"])

    if rows_to_write:
        sheet.append_rows(rows_to_write, value_input_option="USER_ENTERED")
        _record_seen_urls(newly_seen)

    logger.info("Wrote %d new rows to Google Sheet '%s' (skipped %d duplicates).",
                len(rows_to_write), sheet_label, len(jobs) - len(rows_to_write))
    return len(rows_to_write)
