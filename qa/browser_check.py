"""Optional Chromium smoke test. Requires Playwright and a Chromium installation."""
import os
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import build_app


def exercise(page, url):
  page.set_default_timeout(4000)
  page.set_viewport_size({"width": 375, "height": 812})
  page.goto(url + "/register")
  page.fill("#full_name", "Ali")
  page.fill("#email", "ali@uni.edu")
  page.fill("#password", "Password@1")
  page.click("main button")
  page.fill("#email", "ali@uni.edu")
  page.fill("#password", "Password@1")
  page.route("**/api/reminders/due", lambda route: route.fulfill(json={"reminders": [{"title": "<b>Lab</b>", "start_time": "2026-12-16 15:00"}]}))
  page.click("main button")
  page.wait_for_selector(".reminder")
  assert page.inner_text(".reminder") == "<b>Lab</b> · 2026-12-16 15:00" and not page.query_selector(".reminder b")
  page.click('nav a[href="/productivity"]')
  page.click("main button")
  assert page.locator('[aria-invalid="true"]').count() == 2
  page.fill("#new-title", "Submit Report")
  page.fill("#new-due_date", "2026-12-05")
  page.select_option("#new-priority", "High")
  page.click("section button")
  page.select_option("article select[name=status]", "Done")
  page.click("article .inline button")
  assert page.inner_text(".pill") == "Done"
  page.click("summary")
  page.fill("article input[name=title]", "Study")
  page.click("details form:first-of-type button")
  assert page.inner_text("article h2") == "Study" and page.inner_text(".pill") == "Done"
  page.click(".tabs a:has-text('Goals')")
  page.fill("#new-title", "Read 5 Books")
  page.click("section button")
  page.fill("article input[type=number]", "100")
  page.click(".inline button")
  assert page.inner_text(".pill") == "Completed"
  page.click('nav a[href="/profile"]')
  page.select_option("#currency", "EGP")
  page.click('button:has-text("Save currency")')
  page.click('nav a[href="/finance"]')
  page.click('text=New budget')
  page.fill("#amount", "100")
  page.fill("#category", "Food")
  page.fill("#start_date", "2026-01-01")
  page.fill("#end_date", "2026-12-31")
  page.fill("#threshold_percent", "80")
  page.click('.finance button')
  page.click('text=Add expense')
  page.fill("#date", "2026-01-01")
  page.fill("#amount", "105.25")
  page.fill("#category", "Food")
  page.click('.finance button')
  assert page.locator(".banner.warning").count() == 2
  assert "5.25 EGP over" in page.inner_text(".finance")
  page.reload()
  assert page.locator(".banner.warning").count() == 0
  for width in (375, 1280):
    page.set_viewport_size({"width": width, "height": 850})
    for path in ("/finance", "/finance?form=budget", "/finance?form=expense", "/dashboard", "/schedule", "/productivity", "/productivity?tab=goals", "/profile"):
      page.goto(url + path)
      assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
      assert page.evaluate("new Set([...document.querySelectorAll('[id]')].map(n=>n.id)).size === document.querySelectorAll('[id]').length")
  page.click("text=Sign out")
  page.wait_for_url("**/login")
  print("Chromium form, reminder, layout and logout checks passed.")


def run(app, test):
  server = make_server("127.0.0.1", 0, app)
  thread = threading.Thread(target=server.serve_forever, daemon=True)
  thread.start()
  try:
    with sync_playwright() as playwright:
      browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
      test(browser.new_page(), f"http://127.0.0.1:{server.server_port}")
      browser.close()
  finally:
    server.shutdown()
    server.server_close()
    thread.join()


if __name__ == "__main__":
  with TemporaryDirectory() as folder:
    app = build_app(Path(folder) / "browser.db")
    try:
      run(app, exercise)
    finally:
      app.extensions["assistant"]["store"].close()
