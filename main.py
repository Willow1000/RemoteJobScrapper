import argparse
import logging
import sys

import scraper
import validator
import llm
import sheets
from scheduler import run_daily_scheduler
import config


def parse_args():
    parser = argparse.ArgumentParser(description="EA/Admin Assistant job outreach automation")
    parser.add_argument("--prompt", default=None,
                         help="Path to an alternate prompt template (default: prompts/outreach_prompt.txt)")
    parser.add_argument("--tone", default="warm and genuine",
                         help="Tone descriptor injected into the prompt template")
    parser.add_argument("--skip-sheets", action="store_true",
                         help="Skip Google Sheets write; only produce local CSV/JSON")
    parser.add_argument("--dry-run", action="store_true",
                         help="Scrape and validate only -- no LLM calls, no writes")
    parser.add_argument("--schedule", choices=["daily"], default=None,
                         help="Run continuously on a schedule (currently: daily)")
    parser.add_argument("--schedule-time", default=None,
                         help="Override daily schedule time (HH:MM, 24h)")
    return parser.parse_args()


def run_pipeline(args):
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler("logs/run.log"),
        ],
    )
    log = logging.getLogger("main")

    log.info("Step 1/4: Scraping job postings...")
    raw_jobs = scraper.fetch_all_jobs()
    log.info("Found %d raw candidate postings.", len(raw_jobs))

    log.info("Step 2/4: Validating (remote / English / role relevance)...")
    validated_jobs = validator.validate_all(raw_jobs)

    if not validated_jobs:
        log.info("No postings passed validation this run. Exiting cleanly.")
        return

    if args.dry_run:
        log.info("--dry-run set: skipping LLM generation and writes.")
        for j in validated_jobs:
            print(f"- {j['title']} @ {j['company']} -> {j['url']}")
        return

    log.info("Step 3/4: Generating personalized outreach messages via LLM...")
    validated_jobs = llm.generate_for_all(validated_jobs, prompt_path=args.prompt, tone=args.tone)

    log.info("Step 4/4: Saving results...")
    sheets.write_local_backup(validated_jobs)

    if not args.skip_sheets:
        sheets.write_to_google_sheet(validated_jobs)
    else:
        log.info("--skip-sheets set: local CSV/JSON only.")

    log.info("Done. %d validated postings processed.", len(validated_jobs))


def main():
    args = parse_args()
    if args.schedule == "daily":
        run_daily_scheduler(
            task=lambda: run_pipeline(args),
            daily_time=args.schedule_time or config.SCHEDULE_DAILY_TIME,
        )
        return

    run_pipeline(args)


if __name__ == "__main__":
    main()
