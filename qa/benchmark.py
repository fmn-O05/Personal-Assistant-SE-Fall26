"""Benchmark the merged dashboard using a disposable SQLite database."""
from datetime import datetime, timedelta
from time import perf_counter
from browser_check import run
from main import build_app
from pathlib import Path
from tempfile import TemporaryDirectory
from clock import FakeClock
from models import Appointment, Event, Task, Goal, Budget, Expense

start = datetime(2026, 12, 1, 9)
clock = FakeClock(start)
def seed(path):
  app = build_app(path, clock)
  store = app.extensions["assistant"]["store"]
  auth = app.extensions["assistant"]["controllers"]["auth"]
  user = auth.register("Ali", "ali@example.org", "Password@1")
  user.apply_currency("EGP")
  store.save_user(user)
  owner = user.user_id
  for i in range(100):
    key = str(i)
    dt = start + timedelta(hours=i)
    category = "Food" if not i else "Group " + key
    store.save_appointment(Appointment(key, owner, "Visit " + key, dt, dt + timedelta(minutes=20)))
    store.save_event(Event(key, owner, "Event " + key, dt))
    store.save_task(Task(key, owner, "Report " + key, dt.date(), "High"))
    store.save_goal(Goal(key, owner, "Read " + key, progress=i))
    store.save_budget(Budget(key, owner, 100, start.date(), start.date().replace(day=31), 80, category))
    store.save_expense(Expense(key, owner, "12.25", start.date(), category, today=start.date()))
  return app


def measure(page, url):
  page.set_default_timeout(8000)
  page.goto(url + "/login")
  for operation in ("dashboard", "activity", "financial", "goal"):
    values = []
    for i in range(5):
      if operation == "dashboard":
        if i:
          page.click("header button")
        page.fill("#email", "ali@example.org")
        page.fill("#password", "Password@1")
        selector = "main button"
      else:
        selector = f'#{operation}-summary button[value="filter"]'
        if operation == "financial":
          page.check("#financial_all_dates")
          page.fill("#financial_category", " food ")
        if operation == "goal":
          page.select_option("#goal_filter", "All")
      button = page.locator(selector)
      button.scroll_into_view_if_needed()
      t = perf_counter()
      with page.expect_navigation(wait_until="load") as nav:
        button.click()
      assert nav.value.status == 200
      page.wait_for_selector("#goal-summary li")
      page.evaluate("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done(true))))")
      values.append(round(1000 * (perf_counter() - t), 1))
      assert "Tasks (100)" in page.inner_text("#activity-summary")
      assert page.locator("#goal-summary li").count() == 100
      if operation in ("financial", "goal"):
        assert "12.25" in page.inner_text("#financial-summary") and page.locator("#financial-summary li").count() == 1
    print(operation, values, flush=True)


if __name__ == "__main__":
  with TemporaryDirectory() as folder:
    app = seed(Path(folder) / "benchmark.db")
    try:
      run(app, measure)
    finally:
      app.extensions["assistant"]["store"].close()
