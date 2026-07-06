import os
# Automatically load variables from a .env file in this folder (if present)
# into the environment, so you never have to manually `export` your API key
# before running anything. Just edit .env once and every script picks it up.
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
except ImportError:
    pass  # dotenv is optional -- falls back to real env vars if not installed


# Job sources
# RemoteOK's public JSON API is used as the primary source. It is explicitly
# published for programmatic/API use (no login wall, no scraping of rendered
# HTML required), which keeps this well within the site's terms of service.
# Per RemoteOK's API terms, any tool built on this feed must link back to the
# original job URL and credit "Remote OK" as the source -- both of which this
# project does automatically (see sheets/writer.py and llm/generator.py).
REMOTEOK_API_URL = "https://remoteok.com/api"
ARBEITNOW_API_URL = "https://www.arbeitnow.com/api/job-board-api"
ADZUNA_API_URL = "https://api.adzuna.com/v1/api/jobs/{country}/search/1"
ADZUNA_APP_ID = os.environ.get("ADZUNA_APP_ID", "").strip()
ADZUNA_APP_KEY = os.environ.get("ADZUNA_APP_KEY", "").strip()
ADZUNA_COUNTRY = os.environ.get("ADZUNA_COUNTRY", "gb").strip().lower()
ADZUNA_RESULTS_PER_PAGE = int(os.environ.get("ADZUNA_RESULTS_PER_PAGE", "50"))
MAX_RESULTS = int(os.environ.get("MAX_RESULTS", "100"))

# Job title keywords used to decide whether a posting is even worth reading
# in detail. Kept broad on purpose -- validator.py does the real filtering.
TITLE_KEYWORDS = [
    "executive assistant",
    "admin assistant",
    "administrative assistant",
    "personal assistant",
    "office manager",
    "ea to",  # e.g. "EA to the CEO"
    "chief of staff assistant",
]


TITLE_EXCLUDE_KEYWORDS = [
    "file clerk",
    "data entry",
    "warehouse",
    "driver",
    "dishwasher",
    "game tester",
]

# ---------------------------------------------------------------------------
# Validation rules
# ---------------------------------------------------------------------------
REMOTE_KEYWORDS = ["remote", "work from home", "wfh", "anywhere", "distributed team"]
ENGLISH_KEYWORDS = ["english", "fluent in english", "native english", "english-speaking"]

# ---------------------------------------------------------------------------
# LLM outreach message generation
# ---------------------------------------------------------------------------
# Which model/provider to call. Kept separate from the prompt text itself so
# the sales rep (or engineer) can swap providers without touching prompts.
LLM_PROVIDER = os.environ.get("LLM_PROVIDER") or os.environ.get("ll_provider", "")
ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-3.5-turbo")
NVIDIA_MODEL = os.environ.get("NVIDIA_MODEL", "nvidia/nemotron-3-ultra-550b-a55b")
NVIDIA_BASE_URL = os.environ.get("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1")

# The prompt template is a plain text file, not a Python string, precisely so
# that non-engineers (e.g. a founder testing a new tone) can edit it without
# touching code. See prompts/outreach_prompt.txt.
PROMPT_TEMPLATE_PATH = os.path.join(os.path.dirname(__file__), "prompts", "outreach_prompt.txt")

# ---------------------------------------------------------------------------
# Google Sheets
# ---------------------------------------------------------------------------
GOOGLE_SHEET_NAME = os.environ.get("GOOGLE_SHEET_NAME", "EA Job Outreach Pipeline")
GOOGLE_SHEET_ID = os.environ.get("GOOGLE_SHEET_ID", "").strip()
GOOGLE_SERVICE_ACCOUNT_FILE = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE", "account.json")
SHEET_HEADERS = [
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

# ---------------------------------------------------------------------------
# Scheduling / automation
# ---------------------------------------------------------------------------
SCHEDULE_DAILY_TIME = os.environ.get("SCHEDULE_DAILY_TIME", "08:00")

# ---------------------------------------------------------------------------
# Local output (always written, independent of Google Sheets, as a backup
# and for offline review)
# ---------------------------------------------------------------------------
LOCAL_OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")
LOCAL_CSV_PATH = os.path.join(LOCAL_OUTPUT_DIR, "sample_jobs.csv")
LOCAL_JSON_PATH = os.path.join(LOCAL_OUTPUT_DIR, "sample_jobs.json")
SEEN_URLS_PATH = os.path.join(os.path.dirname(__file__), "logs", "seen_urls.txt")
