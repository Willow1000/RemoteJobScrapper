import time
import logging
from typing import List, Dict

import requests

import config
from .parser import strip_html

logger = logging.getLogger(__name__)

USER_AGENT = "EA-Outreach-Automation/1.0 (contact: your-email@example.com)"


def _title_matches(title: str) -> bool:
    title_lower = title.lower()
    if any(bad in title_lower for bad in config.TITLE_EXCLUDE_KEYWORDS):
        return False
    return any(kw in title_lower for kw in config.TITLE_KEYWORDS)


def fetch_remoteok_jobs(max_retries: int = 3) -> List[Dict]:
    """
    Fetch and lightly pre-filter EA/Admin Assistant postings from RemoteOK.

    Returns a list of normalized job dicts:
        {
            "title": str,
            "company": str,
            "location": str,
            "description": str,   # HTML stripped to plain text
            "url": str,
            "source": "RemoteOK",
            "date_posted": str,
        }
    """
    headers = {"User-Agent": USER_AGENT}
    jobs = []

    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.get(config.REMOTEOK_API_URL, headers=headers, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            break
        except (requests.RequestException, ValueError) as exc:
            logger.warning("RemoteOK fetch attempt %s/%s failed: %s", attempt, max_retries, exc)
            if attempt == max_retries:
                logger.error("Giving up on RemoteOK after %s attempts.", max_retries)
                return []
            time.sleep(2 * attempt)

    # First element is always RemoteOK's legal/ToS notice, not a job -- skip it.
    for item in data[1:]:
        title = item.get("position", "") or ""
        if not _title_matches(title):
            continue

        jobs.append({
            "title": title.strip(),
            "company": (item.get("company") or "Unknown").strip(),
            "location": (item.get("location") or "Not specified").strip(),
            "description": strip_html(item.get("description", "")),
            "url": item.get("url") or item.get("apply_url", ""),
            "source": "RemoteOK",
            "date_posted": item.get("date", ""),
        })

    logger.info("RemoteOK: %d candidate EA/Admin postings found.", len(jobs))
    return jobs


def fetch_weworkremotely_jobs(feed_url: str = "https://weworkremotely.com/categories/all-other-remote-jobs.rss") -> List[Dict]:
    """
    Optional second source: We Work Remotely's public RSS feed.
    WWR explicitly publishes this feed for external consumption (they ask
    only that you attribute links back to them), so this is fully compliant
    with their terms -- no HTML scraping involved.

    Requires: pip install feedparser
    """
    try:
        import feedparser
    except ImportError:
        logger.warning("feedparser not installed; skipping We Work Remotely. "
                        "Run: pip install feedparser --break-system-packages")
        return []

    feed = feedparser.parse(feed_url)
    jobs = []
    for entry in feed.entries:
        title = entry.get("title", "")
        if not _title_matches(title):
            continue
        # WWR RSS titles are usually "Company: Job Title"
        company = title.split(":")[0].strip() if ":" in title else "Unknown"
        jobs.append({
            "title": title,
            "company": company,
            "location": "Remote",  # WWR is a remote-only board by definition
            "description": strip_html(entry.get("summary", "")),
            "url": entry.get("link", ""),
            "source": "WeWorkRemotely",
            "date_posted": entry.get("published", ""),
        })

    logger.info("We Work Remotely: %d candidate EA/Admin postings found.", len(jobs))
    return jobs


def fetch_adzuna_jobs(country: str = "gb", max_retries: int = 3) -> List[Dict]:
    """
    Third source: Adzuna Jobs API.

    Requires env vars:
      ADZUNA_APP_ID
      ADZUNA_APP_KEY
    """
    app_id = config.ADZUNA_APP_ID
    app_key = config.ADZUNA_APP_KEY
    if not app_id or not app_key:
        logger.info("Adzuna skipped: ADZUNA_APP_ID / ADZUNA_APP_KEY not configured.")
        return []

    url = config.ADZUNA_API_URL.format(country=country)
    params = {
        "app_id": app_id,
        "app_key": app_key,
        "results_per_page": config.ADZUNA_RESULTS_PER_PAGE,
        "what": "executive assistant OR administrative assistant OR personal assistant",
    }

    headers = {"User-Agent": USER_AGENT}
    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.get(url, params=params, headers=headers, timeout=20)
            resp.raise_for_status()
            payload = resp.json()
            break
        except (requests.RequestException, ValueError) as exc:
            logger.warning("Adzuna fetch attempt %s/%s failed: %s", attempt, max_retries, exc)
            if attempt == max_retries:
                logger.error("Giving up on Adzuna after %s attempts.", max_retries)
                return []
            time.sleep(2 * attempt)

    jobs = []
    for item in payload.get("results", []):
        title = (item.get("title") or "").strip()
        if not _title_matches(title):
            continue

        company = ((item.get("company") or {}).get("display_name") or "Unknown").strip()
        location = ((item.get("location") or {}).get("display_name") or "Not specified").strip()
        description = strip_html(item.get("description", ""))
        url_value = item.get("redirect_url", "")
        date_posted = item.get("created", "")

        jobs.append({
            "title": title,
            "company": company,
            "location": location,
            "description": description,
            "url": url_value,
            "source": "Adzuna",
            "date_posted": date_posted,
        })

    logger.info("Adzuna: %d candidate EA/Admin postings found.", len(jobs))
    return jobs


def fetch_arbeitnow_jobs(max_retries: int = 3) -> List[Dict]:
    """
    Fourth source: Arbeitnow public jobs API.
    """
    headers = {"User-Agent": USER_AGENT}
    params = {"page": 1}

    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.get(config.ARBEITNOW_API_URL, params=params, headers=headers, timeout=20)
            resp.raise_for_status()
            payload = resp.json()
            break
        except (requests.RequestException, ValueError) as exc:
            logger.warning("Arbeitnow fetch attempt %s/%s failed: %s", attempt, max_retries, exc)
            if attempt == max_retries:
                logger.error("Giving up on Arbeitnow after %s attempts.", max_retries)
                return []
            time.sleep(2 * attempt)

    jobs = []
    for item in payload.get("data", []):
        title = (item.get("title") or "").strip()
        if not _title_matches(title):
            continue

        company = (item.get("company_name") or "Unknown").strip()
        location = (item.get("location") or "Remote").strip()
        description = strip_html(item.get("description", ""))
        url_value = item.get("url", "")
        date_posted = item.get("created_at", "")

        jobs.append({
            "title": title,
            "company": company,
            "location": location,
            "description": description,
            "url": url_value,
            "source": "Arbeitnow",
            "date_posted": date_posted,
        })

    logger.info("Arbeitnow: %d candidate EA/Admin postings found.", len(jobs))
    return jobs


def fetch_all_jobs() -> List[Dict]:
    """Combine every configured source into a single deduplicated list."""
    all_jobs = fetch_remoteok_jobs()
    all_jobs += fetch_weworkremotely_jobs()
    all_jobs += fetch_adzuna_jobs(country=config.ADZUNA_COUNTRY)
    all_jobs += fetch_arbeitnow_jobs()

    seen_urls = set()
    deduped = []
    for job in all_jobs:
        if job["url"] and job["url"] not in seen_urls:
            seen_urls.add(job["url"])
            deduped.append(job)
    return deduped[: config.MAX_RESULTS]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    results = fetch_all_jobs()
    print(f"\nFound {len(results)} candidate postings before validation:\n")
    for j in results:
        print(f"- [{j['source']}] {j['title']} @ {j['company']} ({j['location']})")
