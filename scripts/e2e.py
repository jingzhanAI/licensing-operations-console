"""Browser test: one application from intake to license, as three different people.

    pip install playwright && playwright install chromium
    DEMO_PASSWORD=... python scripts/e2e.py [--shots DIR]

Needs a running app with demo data (APP_URL, default http://localhost:8080). It adds one
application and one renewal to that database.
"""

import argparse
import os
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

URL = os.environ.get("APP_URL", "http://localhost:8080")
PASSWORD = os.environ["DEMO_PASSWORD"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=Path, help="save screenshots to this folder")
    shots = parser.parse_args().shots
    if shots:
        shots.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        problems: list[str] = []

        def sign_in(username: str, **context) -> Page:
            page = browser.new_context(
                **({"viewport": {"width": 1360, "height": 860}} | context)
            ).new_page()
            page.on("pageerror", lambda error: problems.append(str(error)))
            page.goto(URL)
            page.get_by_label("Username").fill(username)
            page.get_by_label("Password").fill(PASSWORD)
            page.get_by_role("button", name="Sign in").click()
            expect(page.get_by_role("heading", name="Overview")).to_be_visible()
            page.wait_for_load_state("networkidle")
            return page

        def shoot(page: Page, name: str) -> None:
            if shots:
                page.wait_for_load_state("networkidle")
                page.screenshot(path=shots / f"{name}.png")

        def open_application(page: Page, name: str) -> None:
            page.get_by_label("Sections", exact=True).get_by_text("Applications").click()
            page.get_by_label("Search by name or number").fill(name)
            page.get_by_role("button", name=name).first.click()
            expect(page.get_by_role("dialog")).to_be_visible()

        # Intake submits the application and records the fee.
        intake = sign_in("intake")
        expect(intake.get_by_text("Audit log")).to_have_count(0)
        intake.get_by_role("button", name="New application").click()
        intake.get_by_label("License type").select_option(label="Sales Agent")
        intake.get_by_label("First name").fill("Wren")
        intake.get_by_label("Last name").fill("Testcase")
        intake.get_by_label("Email").fill("wren@example.com")
        shoot(intake, "new-application")
        intake.get_by_role("button", name="Submit application").click()
        expect(intake.get_by_role("heading", name="Wren Testcase")).to_be_visible()
        intake.get_by_label("Paid").check()
        intake.get_by_role("button", name="Save checks").click()
        expect(intake.get_by_text("Fee paid: no → yes")).to_be_visible()

        # The reviewer cannot recommend until the checks are met.
        reviewer = sign_in("reviewer")
        open_application(reviewer, "Wren Testcase")
        reviewer.get_by_role("button", name="Start review").click()
        recommend = reviewer.get_by_role("button", name="Recommend approval")
        expect(recommend).to_be_disabled()
        expect(reviewer.get_by_text("Education hours are short: 0 of 180.")).to_be_visible()
        shoot(reviewer, "review-blocked")
        reviewer.get_by_label("Education hours").fill("180")
        reviewer.get_by_label("Background check").select_option("CLEAR")
        reviewer.get_by_role("button", name="Save checks").click()
        recommend.click()
        expect(reviewer.get_by_role("dialog").get_by_text("Recommended", exact=True)).to_be_visible()

        # The supervisor approves, which issues the license.
        supervisor = sign_in("supervisor")
        shoot(supervisor, "overview")
        open_application(supervisor, "Wren Testcase")
        shoot(supervisor, "decision")
        supervisor.get_by_role("button", name="Deny").click()
        expect(supervisor.get_by_text("A comment is required for this action.")).to_be_visible()
        supervisor.get_by_role("button", name="Approve").click()
        expect(supervisor.get_by_text("License AGT-")).to_be_visible()
        shoot(supervisor, "approved")
        supervisor.keyboard.press("Escape")
        expect(supervisor.get_by_role("dialog")).to_have_count(0)

        sections = supervisor.get_by_label("Sections", exact=True)
        sections.get_by_text("Licenses").click()
        supervisor.get_by_role("button", name="Run renewal batch").click()
        expect(supervisor.get_by_text("Batch finished: 0 licenses expired")).to_be_visible()
        shoot(supervisor, "licenses")
        supervisor.get_by_role("button", name="Start renewal for").first.click()
        # Either it opens the renewal or explains that one is already in progress.
        opened = supervisor.get_by_role("dialog").get_by_text("renewal")
        refused = supervisor.get_by_text("already in progress")
        expect(opened.or_(refused).first).to_be_visible()
        if opened.count():
            supervisor.keyboard.press("Escape")
        sections.get_by_text("Notifications").click()
        supervisor.get_by_text("Your Sales Agent application is approved").first.click()
        shoot(supervisor, "notifications")
        sections.get_by_text("Audit log").click()
        expect(supervisor.get_by_text("Issue license").first).to_be_visible()
        shoot(supervisor, "audit-log")

        phone = sign_in("supervisor", viewport={"width": 390, "height": 844})
        overflow = phone.evaluate("document.documentElement.scrollWidth - innerWidth")
        assert overflow <= 0, f"page is {overflow}px too wide on a phone"
        shoot(phone, "mobile-overview")
        phone.get_by_role("table").get_by_role("button").first.click()
        shoot(phone, "mobile-application")

        assert not problems, problems
        browser.close()
    print("Browser test passed.")


if __name__ == "__main__":
    main()
