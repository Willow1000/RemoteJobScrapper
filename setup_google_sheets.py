import os
import sys

ENV_PATH = os.path.join(os.path.dirname(__file__), ".env")
DEFAULT_HEADERS = [
    "Job Posting URL",
    "Job Title",
    "Company Name",
    "Location",
    "Job Description",
    "LLM Outreach Message",
    "Remote?",
    "English Required?",
    "Date Found",
    "Source",
]

SERVICE_ACCOUNT_HELP = """
Don't have a service account key yet? Here's the one-time setup (takes ~3 minutes):

  1. Go to https://console.cloud.google.com/ and create (or pick) a project.
  2. In the search bar, enable the "Google Sheets API" and the "Google Drive API"
     for that project (Drive API is needed so the script can create/share sheets).
  3. Go to IAM & Admin -> Service Accounts -> Create Service Account.
     Any name is fine, e.g. "ea-outreach-bot".
  4. Open the new service account -> Keys -> Add Key -> Create new key -> JSON.
     This downloads a .json file.
  5. Move that file into this project folder (e.g. rename it service_account.json).

Come back and re-run this script once you have that file.
"""


def _read_existing_env() -> dict:
    values = {}
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    values[k.strip()] = v.strip()
    return values


def _write_env(values: dict) -> None:
    with open(ENV_PATH, "w", encoding="utf-8") as f:
        for k, v in values.items():
            f.write(f"{k}={v}\n")


def _ensure_packages():
    try:
        import gspread  # noqa
        from google.oauth2.service_account import Credentials  # noqa
    except ImportError:
        print("Installing gspread and google-auth...")
        os.system(f"{sys.executable} -m pip install gspread google-auth --break-system-packages -q")


def main():
    print("=" * 60)
    print("EA Outreach Automation -- Google Sheets setup")
    print("=" * 60)

    existing = _read_existing_env()
    default_key_path = existing.get("GOOGLE_SERVICE_ACCOUNT_FILE", "account.json")
    default_sheet_name = existing.get("GOOGLE_SHEET_NAME", "EA Job Outreach Pipeline")

    key_path = input(f"\nPath to your service account JSON key file [{default_key_path}]: ").strip() or default_key_path

    if not os.path.exists(key_path):
        print(f"\nCouldn't find a file at '{key_path}'.")
        print(SERVICE_ACCOUNT_HELP)
        return

    _ensure_packages()
    import gspread
    from google.oauth2.service_account import Credentials
    import json as _json

    with open(key_path, "r", encoding="utf-8") as f:
        key_data = _json.load(f)
    service_account_email = key_data.get("client_email", "")

    sheet_name = input(f"\nName for the Google Sheet [{default_sheet_name}]: ").strip() or default_sheet_name
    your_email = input("\nYour Google account email (so the sheet is shared with you): ").strip()

    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = Credentials.from_service_account_file(key_path, scopes=scopes)
    client = gspread.authorize(creds)

    print(f"\nConnecting as service account: {service_account_email}")

    try:
        sheet = client.open(sheet_name).sheet1
        print(f"Found an existing sheet named '{sheet_name}' -- connecting to it.")
        spreadsheet = client.open(sheet_name)
    except gspread.SpreadsheetNotFound:
        print(f"No sheet named '{sheet_name}' found yet -- creating it now...")
        spreadsheet = client.create(sheet_name)
        sheet = spreadsheet.sheet1
        if your_email:
            spreadsheet.share(your_email, perm_type="user", role="writer")
            print(f"Created and shared it with {your_email} as an Editor.")
        else:
            print("Created it, but no email was given to share it with -- "
                  "you'll need to share it manually from the service account's Drive, "
                  "or re-run this script and provide your email.")

    existing_header = sheet.row_values(1)
    if existing_header != DEFAULT_HEADERS:
        sheet.update("A1", [DEFAULT_HEADERS])
        print("Header row written.")

    existing["GOOGLE_SHEET_NAME"] = sheet_name
    existing["GOOGLE_SERVICE_ACCOUNT_FILE"] = key_path
    _write_env(existing)

    print("\nGoogle Sheets is connected and saved to .env.")
    print(f"Sheet URL: {spreadsheet.url}")
    print("Run 'python main.py' whenever you're ready -- it will append new")
    print("validated jobs to this sheet automatically, skipping duplicates.")


if __name__ == "__main__":
    main()
