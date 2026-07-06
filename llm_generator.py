import os
import logging
from typing import Dict

import config

logger = logging.getLogger(__name__)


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
    return response.content[0].text.strip()


def generate_message_openai(prompt: str) -> str:
    from openai import OpenAI
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    response = client.chat.completions.create(
        model=config.OPENAI_MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=300,
        temperature=0.7,
    )
    return response.choices[0].message.content.strip()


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
    return (response.choices[0].message.content or "").strip()


def generate_outreach_message(job: Dict, prompt_path: str = None, tone: str = "warm and genuine") -> str:
    template = load_prompt_template(prompt_path)
    prompt = build_prompt(job, template, tone=tone)

    try:
        provider = config.LLM_PROVIDER.lower().strip()
        if provider == "openai":
            return generate_message_openai(prompt)
        if provider == "nvidia":
            return generate_message_nvidia(prompt)
        if provider == "anthropic":
            return generate_message_anthropic(prompt)
        raise ValueError(f"Unsupported LLM_PROVIDER='{config.LLM_PROVIDER}'")
    except Exception as exc:
        logger.error("LLM generation failed for '%s' @ %s: %s", job["title"], job["company"], exc)
        return "[Outreach message generation failed -- see logs, retry manually.]"


def generate_for_all(jobs, prompt_path: str = None, tone: str = "warm and genuine"):
    for job in jobs:
        job["outreach_message"] = generate_outreach_message(job, prompt_path=prompt_path, tone=tone)
        logger.info("Generated outreach message for '%s' @ %s", job["title"], job["company"])
    return jobs
