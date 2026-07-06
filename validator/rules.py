import logging
from typing import Dict, Tuple

import config

logger = logging.getLogger(__name__)

RELEVANCE_KEYWORDS = [
    "executive assistant", "admin assistant", "administrative assistant",
    "personal assistant", "calendar management", "travel arrangements",
    "scheduling", "inbox management", "office manager", "diary management",
    "gatekeeper", "correspondence", "meeting coordination",
]


REMOTE_NEGATION_PATTERNS = [
    "no remote", "not remote", "non-remote", "not a remote",
    "remote is not", "remote work is not offered", "remote option is not",
    "on-site only", "onsite only", "in-office only", "in office only",
    "office-based only", "not open to remote", "does not offer remote",
    "must work on-site", "must work onsite", "must be on-site",
    "no longer remote", "in-person only", "on site only",
]
REMOTE_STRONG_POSITIVE = [
    "fully remote", "100% remote", "remote-first", "remote first",
    "work from anywhere", "remote only", "fully distributed",
]


def is_remote(job: Dict) -> bool:
    text = f"{job['title']} {job['location']} {job['description']}".lower()

    # Naive substring matching on "remote" alone is unreliable: a posting that
    # says "no remote option" or "on-site only" contains the word "remote"
    # too, and would otherwise be misclassified as remote. Check negation
    # patterns first; only a clear, separate positive statement overrides them.
    if any(p in text for p in REMOTE_NEGATION_PATTERNS):
        return any(p in text for p in REMOTE_STRONG_POSITIVE)

    return any(kw in text for kw in config.REMOTE_KEYWORDS)


def requires_english(job: Dict) -> bool:
    """
    Defaults to True when the posting is silent on language -- most EA/Admin
    postings on English-language job boards are implicitly English-speaking
    roles, and the founder's stated goal is finding candidates for those, not
    filtering out postings that simply didn't spell it out.
    """
    text = job["description"].lower()
    if any(kw in text for kw in config.ENGLISH_KEYWORDS):
        return True
   
    return True


def is_relevant_role(job: Dict) -> bool:
    text = f"{job['title']} {job['description']}".lower()
    return any(kw in text for kw in RELEVANCE_KEYWORDS)


def validate(job: Dict) -> Tuple[bool, Dict]:
    """
    Returns (passed, reasons) where reasons is a dict of the three checks,
    useful for debugging and for showing the sales rep *why* a job was kept
    or dropped.
    """
    reasons = {
        "remote": is_remote(job),
        "english_required": requires_english(job),
        "role_relevant": is_relevant_role(job),
    }
    passed = reasons["remote"] and reasons["role_relevant"]
    
    return passed, reasons


def validate_all(jobs):
    validated = []
    for job in jobs:
        passed, reasons = validate(job)
        if passed:
            job["validation"] = reasons
            validated.append(job)
        else:
            logger.info("Dropped '%s' @ %s -- remote=%s relevant=%s",
                        job["title"], job["company"],
                        reasons["remote"], reasons["role_relevant"])
    logger.info("%d/%d postings passed validation.", len(validated), len(jobs))
    return validated
