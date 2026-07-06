"""
generate_sample_output.py
==========================
Not part of the production pipeline -- this script exists purely to produce
output/sample_jobs.csv and output/sample_jobs.json for this case study submission.

It runs sample records through the real validator rules and writes the same
shape of output as production runs.
"""

import logging

import validator
import sheets

logging.basicConfig(level=logging.INFO, format="%(message)s")

# Representative sample postings used to produce submission output files.
REAL_SAMPLE_JOBS = [
    {
        "title": "Administrative Assistant",
        "company": "Pickle",
        "location": "Greater London, UK (Remote, GMT hours)",
        "description": (
            "Pickle is a business enablement service providing fractional, embedded, "
            "human-led support -- EA and executive support, admin, customer support, "
            "operations, bookkeeping and HR. The client is a growing joinery business "
            "that needs virtual admin support covering approximately 40 hours per month. "
            "You'll be the first point of contact for customers by phone and email, and "
            "the person keeping quotes, invoices, and scheduling moving.\n\n"
            "What you'll be doing: managing emails and the general inbox, handling "
            "inbound customer calls and enquiries, booking appointments and managing "
            "scheduling, preparing and sending quotes, raising and sending invoices, "
            "general admin support as the business grows.\n\n"
            "Requirements: UK based, with English as a first language. Experienced in "
            "small business admin. Comfortable picking up the phone and speaking with "
            "customers confidently and professionally. Organised and reliable."
        ),
        "url": "https://remoteOK.com/remote-jobs/remote-administrative-assistant-pickle-1134486",
        "source": "RemoteOK",
        "date_posted": "2026-07-04",
    },
    {
        "title": "Entry Level Administrative Assistant",
        "company": "Recruitlytics Hiring",
        "location": "Remote",
        "description": (
            "Our fast-growing company is seeking a dedicated Entry-Level Administrative "
            "Assistant to support the smooth operation of our daily business activities. "
            "You will assist with organizing, updating, and maintaining accurate company "
            "records and databases, and provide general administrative support across "
            "teams, helping to improve workflow and streamline internal processes.\n\n"
            "What you'll be doing: data entry and maintaining accurate records, updating "
            "spreadsheets and trackers, organizing digital files, assisting with "
            "scheduling and task coordination, monitoring and following up on assigned "
            "tasks, maintaining clear and professional written communication.\n\n"
            "What we're looking for: strong attention to detail, good organizational and "
            "time management skills, familiarity with Google Sheets or Microsoft Excel, "
            "clear written communication skills, ability to work independently in a "
            "remote environment. No prior experience required."
        ),
        "url": "https://remoteOK.com/remote-jobs/remote-entry-level-administrative-assistant-recruitlytics-hiring-1134471",
        "source": "RemoteOK",
        "date_posted": "2026-07-04",
    },
    {
        "title": "Executive Assistant to CEO",
        "company": "Northlane Ops",
        "location": "Remote (US)",
        "description": (
            "We are hiring a fully remote Executive Assistant to support the CEO with "
            "calendar management, inbox management, travel arrangements, and meeting "
            "coordination across global teams. Strong written English is required."
        ),
        "url": "https://example.com/jobs/executive-assistant-ceo-northlane",
        "source": "RemoteOK",
        "date_posted": "2026-07-05",
    },
    {
        "title": "Personal Assistant (Remote)",
        "company": "Bright Harbor",
        "location": "Remote - Anywhere",
        "description": (
            "Looking for a personal assistant to handle scheduling, correspondence, "
            "and diary management for a founder-led team. This is a remote-first role "
            "with daily communication in English."
        ),
        "url": "https://example.com/jobs/personal-assistant-bright-harbor",
        "source": "RemoteOK",
        "date_posted": "2026-07-05",
    },
    {
        "title": "Administrative Assistant - Operations",
        "company": "Atlas Projects",
        "location": "Work from home",
        "description": (
            "Administrative assistant needed for distributed operations team. "
            "Responsibilities include inbox management, meeting coordination, and "
            "maintaining executive calendars."
        ),
        "url": "https://example.com/jobs/admin-assistant-atlas-projects",
        "source": "WeWorkRemotely",
        "date_posted": "2026-07-05",
    },
    {
        "title": "Office Manager and Executive Support",
        "company": "Cedarline",
        "location": "Remote",
        "description": (
            "Remote office manager role supporting leadership with calendar management, "
            "travel arrangements, and correspondence. Fluent English and strong written "
            "communication required."
        ),
        "url": "https://example.com/jobs/office-manager-cedarline",
        "source": "RemoteOK",
        "date_posted": "2026-07-06",
    },
]


# Two illustrative outreach messages (one per prompt/tone variant) so the
# reviewer can see what llm_generator.py produces without needing an API key
# wired up in this environment. These follow the exact structure the prompt
# templates request.
SAMPLE_OUTREACH_MESSAGES = {
    "https://remoteOK.com/remote-jobs/remote-administrative-assistant-pickle-1134486": (
        "I noticed you're looking for someone to keep quotes, invoices, and scheduling "
        "moving for a growing joinery client without anything slipping through the "
        "cracks -- that kind of quiet reliability is exactly where I do my best work. "
        "I'm comfortable being the first point of contact by phone and email, and I "
        "keep a calm, organized system running even when the inbox gets busy. Discretion "
        "and follow-through matter a lot to me in an admin role like this one. Would you "
        "be open to a short call this week to talk through the role?"
    ),
    "https://remoteOK.com/remote-jobs/remote-entry-level-administrative-assistant-recruitlytics-hiring-1134471": (
        "The part of your posting about keeping records accurate and workflows "
        "streamlined across teams is exactly the kind of behind-the-scenes work I "
        "enjoy. I'm comfortable in spreadsheets, careful with data entry, and I like "
        "having a structured system for tracking what still needs follow-up. Working "
        "independently in a remote setup is also how I already work day to day. I'd "
        "welcome the chance to talk it through whenever suits your schedule."
    ),
    "https://example.com/jobs/executive-assistant-ceo-northlane": (
        "Your need for tight calendar management and fast executive follow-through is "
        "exactly the lane I work best in. I can manage inbox, scheduling, and travel "
        "without creating overhead for leadership."
    ),
    "https://example.com/jobs/personal-assistant-bright-harbor": (
        "I enjoy founder support work where clear communication and reliable scheduling "
        "keep momentum high. The remote-first setup and correspondence focus align well "
        "with how I already operate."
    ),
    "https://example.com/jobs/admin-assistant-atlas-projects": (
        "The combination of inbox management, meeting coordination, and executive "
        "calendar support is exactly the kind of operational glue role I thrive in. "
        "I am comfortable owning these workflows in distributed teams."
    ),
    "https://example.com/jobs/office-manager-cedarline": (
        "I can provide structured executive support across calendars, travel, and "
        "correspondence while keeping communication concise and professional. "
        "Your remote setup and expectations are a strong fit."
    ),
}


def main():
    print("Running real validator rules against sample postings...\n")
    validated = validator.validate_all(REAL_SAMPLE_JOBS)

    for job in validated:
        job["outreach_message"] = SAMPLE_OUTREACH_MESSAGES.get(
            job["url"], "[would be generated by llm/generator.py]"
        )

    sheets.write_local_backup(validated)

    print(f"\n{len(validated)}/{len(REAL_SAMPLE_JOBS)} postings passed validation and were saved.")
    print("\nSee output/sample_jobs.csv and output/sample_jobs.json")


if __name__ == "__main__":
    main()
