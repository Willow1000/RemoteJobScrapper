import os
import re
import logging
from typing import Dict

import config

logger = logging.getLogger(__name__)


def _normalize_message_text(text: str) -> str:
    if not text:
        return ""

    cleaned = text.strip()

    # Drop fenced code blocks if model wrapped output.
    cleaned = re.sub(r"^```[a-zA-Z0-9_-]*\n", "", cleaned)
    cleaned = re.sub(r"\n```$", "", cleaned)

    markers = [
        "Let me analyze",
        "Key details",
        "I need to:",
        "Let me draft",
        "The user wants",
        "Need to write",
        "Output only the message text",
    ]
    if any(m in cleaned for m in markers):
        if '"' in cleaned:
            quoted = re.findall(r'"([^"\n]{30,})"', cleaned, flags=re.DOTALL)
            if quoted:
                cleaned = quoted[-1].strip()

        # Fallback: take text after the last double newline and trim bullets.
        if any(m in cleaned for m in markers):
            parts = [p.strip() for p in cleaned.split("\n\n") if p.strip()]
            if parts:
                cleaned = parts[-1]

    # Remove common lead-in labels.
    cleaned = re.sub(r"^(Message:|Final message:|Draft:)\s*", "", cleaned, flags=re.IGNORECASE)

    # Normalize whitespace.
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _fallback_outreach_message(job: Dict) -> str:
    title = (job.get("title") or "the role").strip()
    company = (job.get("company") or "your team").strip()
    description = (job.get("description") or "").replace("\n", " ").strip()
    snippet = description[:220].rstrip()
    if snippet and not snippet.endswith("."):
        snippet += "..."

    return (
        f"I came across your {title} opening at {company} and it looks like a strong fit for my "
        f"executive/administrative support background. {snippet} "
        "I am organized, proactive, and comfortable managing calendars, inboxes, scheduling, and "
        "cross-team coordination in remote environments. If helpful, I would welcome a short call "
        "to discuss how I can support your team."
    ).strip()


def _resolve_provider() -> str:
    configured = (config.LLM_PROVIDER or "").strip().lower()
    if configured:
        return configured

    if os.environ.get("NVIDIA_API_KEY"):
        return "nvidia"
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"

    return "unconfigured"


def load_prompt_template(path: str = None) -> str:
    path = path or config.PROMPT_TEMPLATE_PATH
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def build_prompt(job: Dict, template: str, tone: str = "warm and genuine") -> str:
    # Truncate very long descriptions so we don't blow the context window or
    # pay for tokens on boilerplate benefits sections.
    description = job["description"][:2000]
    return template.format(
        job_title=job["title"],
        company_name=job["company"],
        job_description=description,
        tone=tone,
    )


def generate_message_anthropic(prompt: str) -> str:
    import anthropic
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    response = client.messages.create(
        model=config.ANTHROPIC_MODEL,
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}],
    )
    return _normalize_message_text(response.content[0].text)


def generate_message_openai(prompt: str) -> str:
    from openai import OpenAI
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    response = client.chat.completions.create(
        model=config.OPENAI_MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=300,
        temperature=0.7,
    )
    return _normalize_message_text(response.choices[0].message.content or "")


def generate_message_nvidia(prompt: str) -> str:
    from openai import OpenAI

    api_key = os.environ.get("NVIDIA_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise KeyError("NVIDIA_API_KEY is not set (or OPENAI_API_KEY as fallback)")

    client = OpenAI(api_key=api_key, base_url=config.NVIDIA_BASE_URL)
    response = client.chat.completions.create(
        model=config.NVIDIA_MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=300,
        temperature=0.7,
        top_p=0.95,
    )
    return _normalize_message_text(response.choices[0].message.content or "")


def generate_outreach_message(job: Dict, prompt_path: str = None, tone: str = "warm and genuine") -> str:
    template = load_prompt_template(prompt_path)
    prompt = build_prompt(job, template, tone=tone)

    try:
        provider = _resolve_provider()
        if provider == "openai":
            return generate_message_openai(prompt)
        if provider == "nvidia":
            return generate_message_nvidia(prompt)
        if provider == "anthropic":
            return generate_message_anthropic(prompt)
        if provider == "unconfigured":
            raise ValueError(
                "No LLM provider configured. Set LLM_PROVIDER plus a matching key "
                "(NVIDIA_API_KEY, OPENAI_API_KEY, or ANTHROPIC_API_KEY)."
            )
        raise ValueError(f"Unsupported LLM_PROVIDER='{config.LLM_PROVIDER}'")
    except Exception as exc:
        logger.error(
            "LLM generation failed for '%s' @ %s using provider '%s': %s",
            job["title"],
            job["company"],
            _resolve_provider(),
            exc,
        )
        return _fallback_outreach_message(job)


def generate_for_all(jobs, prompt_path: str = None, tone: str = "warm and genuine"):
    provider = _resolve_provider()
    if provider == "unconfigured":
        logger.warning(
            "LLM provider is not configured; using deterministic fallback outreach messages. "
            "Set LLM_PROVIDER + API key to use live LLM generation."
        )
        for job in jobs:
            job["outreach_message"] = _fallback_outreach_message(job)
            logger.info("Generated outreach message for '%s' @ %s", job["title"], job["company"])
        return jobs

    for job in jobs:
        job["outreach_message"] = generate_outreach_message(job, prompt_path=prompt_path, tone=tone)
        logger.info("Generated outreach message for '%s' @ %s", job["title"], job["company"])
    return jobs
