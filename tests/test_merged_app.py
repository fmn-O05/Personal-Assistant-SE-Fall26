"""HTTP integration checks using all six controllers and disposable SQLite files."""
from contextlib import closing
from datetime import datetime, date
import shutil
import sqlite3

from main import build_app
from clock import FakeClock
from models import Goal, Task, Expense


def test_account_and_productivity(tmp_path):
  app = build_app(tmp_path / "account.db")
  app.testing = True
  client = app.test_client()
  services = app.extensions["assistant"]
  store = services["store"]

  def post(path, **values):
    with client.session_transaction() as stored:
      values["_csrf"] = stored["_csrf"]
    response = client.post(path, data=values, follow_redirects=True)
    assert response.status_code in (200, 401, 403, 422), response.status_code
    return response.get_data(as_text=True)

  assert client.get("/productivity").status_code in (302, 303)
  assert client.post("/login").status_code == 400
  client.get("/register")
  email = "ali@uni.edu"
  password = "Password@1"
  post("/register", full_name="Ali", email=" Ali@Uni.edu ", password=password)
  html = post("/register", full_name="Ali2", email=email, password="weak")
  assert 'id="email-error"' in html and 'id="password-error"' in html
  assert store.get_by_email(email) is not None and 'value="weak"' not in html
  assert "Invalid email or password." in post("/login", email=email, password="wrong")
  assert not services["session_store"]
  assert "<h1>Dashboard</h1>" in post("/login", email=email, password=password)
  user = store.get_by_email(email)
  html = post("/profile/currency", currency="EGP")
  assert 'value="Ali"' in html and 'value="EGP" selected' in html
  assert user.phone is None and user.role is None
  post("/profile", full_name="Ali", phone="0123")
  post("/profile", full_name="Ali Hassan", role="Student", phone="")
  user = store.get_by_id(user.user_id)
  assert user.phone is None and user.full_name == "Ali Hassan" and user.role.value == "Student"
  store.save_expense(Expense("ex",user.user_id,50,services["clock"].today(),"Food"))
  assert "currency-error" in post("/profile/currency", currency="USD")
  assert store.get_by_id(user.user_id).currency.value == "EGP"
  new = "NewPass@2"
  html = post("/profile/password", current_password="incorrect", new_password=new)
  assert "current_password-error" in html and new not in html
  post("/profile/password", current_password=password, new_password=new)
  post("/logout")
  assert not services["session_store"] and client.get("/profile").status_code in (302, 303)
  assert "<h1>Dashboard</h1>" in post("/login", email=email, password=new)
  html = post("/tasks/add", title="", due_date="bad", priority="bad")
  assert html.count('aria-invalid="true"') == 3
  html = post("/tasks/add", title="Submit Report", due_date="2026-12-05", priority="High")
  assert all(text in html for text in ("Submit Report", "2026-12-05", "High priority", "To do"))
  key = store.list_tasks_by_owner(user.user_id)[0].task_id
  path = "/tasks/" + key
  for status in ("In progress", "Done", "To do", "Done", "In progress", "To do", "In progress"):
    post(path + "/status", status=status)
    assert store.get_task(key).status.value == status
  for priority in ("Medium", "High"):
    post(path + "/edit", title="Revised", priority=priority, due_date="2026-12-05")
    assert store.get_task(key).status.value == "In progress" and store.get_task(key).priority.value == priority
  html = post("/goals/add", title="Read 5 Books", target_date="")
  assert "0% complete" in html and "Read 5 Books" in html
  goal_id = store.list_goals_by_owner(user.user_id)[0].goal_id
  goal = "/goals/" + goal_id
  post(goal + "/progress", progress="80")
  post(goal + "/edit", title="Books", target_date="2026-12-31")
  html = post(goal + "/edit", title="Read", target_date="")
  assert "No target date" in html and "80% complete" in html
  for value in ("-1", "101", "1.5"):
    assert "progress-error" in post(goal + "/progress", progress=value)
  assert "Completed" in post(goal + "/progress", progress="100")
  assert "Active" in post(goal + "/progress", progress="85")
  post("/logout")
  post("/register", full_name="B", email="b@uni.edu", password=password)
  assert "Revised" not in post("/login", email="b@uni.edu", password=password)
  assert post(path + "/delete") == post("/tasks/missing/delete") == "Access denied."
  assert "Access denied." in post(goal + "/progress", progress="5")
  assert store.get_goal(goal_id).progress == 85 and store.get_task(key) is not None
  post("/logout")
  post("/login", email=email, password=new)
  post(path + "/delete")
  post(goal + "/delete")
  assert store.get_task(key) is None and store.get_goal(goal_id) is None


def test_schedule_and_summaries(tmp_path):
  clock = FakeClock(datetime(2026, 12, 1, 14, 15))
  app = build_app(tmp_path / "schedule.db", clock)
  app.testing = True
  store = app.extensions["assistant"]["store"]
  client = app.test_client()
  ctrl = app.extensions["assistant"]["controllers"]
  user = ctrl["auth"].register("Ali", "ali@example.org", "Password@1")
  uid = user.user_id
  for d in [1, 7, 8]:
    store.save_task(Task(str(d), uid, f"Assignment {d}", date(2026, 12, d), "High"))
  store.save_goal(Goal("a", uid, "Reading", progress=50))
  store.save_goal(Goal("b", uid, "Running", progress=100))
  for key, day, amount, category in [("a", 11, "12.25", "FOOD"), ("b", 12, "7.75", "Food"), ("c", 12, "100", "Rent")]:
    store.save_expense(Expense(key, uid, amount, date(2026, day, 1), category))

  def post(path, status=200, **data):
    with client.session_transaction() as s:
      data["_csrf"] = s.get("_csrf", "")
    response = client.post(path, data=data, follow_redirects=True)
    assert response.status_code == status, (path, response.status_code)
    return response.get_data(as_text=True)

  def login():
    client.get("/login")
    return post("/login", email=user.email, password="Password@1")

  assert "Dashboard" in login()
  assert client.get("/productivity").status_code == 200
  post("/appointments/add", title="Lab", start_time="2026-12-02T10:00", end_time="2026-12-02T11:00")
  post("/appointments/add", 422, title="Bad", start_time="2026-12-02T12:00", end_time="2026-12-02T11:00")
  clash = dict(title="Study", start_time="2026-12-02T10:30", end_time="2026-12-02T11:30")
  assert "Conflict" in post("/appointments/add", 409, **clash)
  post("/appointments/add", action="cancel", **clash)
  assert len(store.list_appointments_by_owner(uid)) == 1
  post("/appointments/add", action="confirm", **clash)
  assert len(store.list_appointments_by_owner(uid)) == 2
  assert "Reminder:" in post("/events/add", title="Talk", start_time="2026-12-01T15:00", reminder_option="1 hour")
  assert client.get("/api/reminders/due").json["reminders"] == []
  post("/events/add", title="Next", start_time="2026-12-01T16:00", reminder_option="1 hour")
  post("/logout")
  clock.advance(hours=1, minutes=15)
  assert "Reminder:" in login()
  post("/logout")
  assert "Reminder:" not in login()
  html = post("/summaries/activity", activity_start_date="2026-12-01", activity_end_date="2026-12-07")
  activity = html.split('id="activity-summary"')[1].split("</article>")[0]
  assert all(x in activity for x in ["Assignment 1", "Assignment 7", "Lab", "Talk", "Tasks (2)"])
  assert "Assignment 8" not in activity
  html = post("/summaries/activity", 422, activity_start_date="2026-12-10", activity_end_date="2026-12-05")
  assert "Tasks (2)" in html and 'value="2026-12-07"' in html
  html = post("/summaries/financial", financial_all_dates="1", financial_category=" food ")
  assert "<strong>Total:</strong> 20.00" in html
  for choice, expected in [("Active", (True, False)), ("All", (True, True)), ("Completed", (False, True))]:
    html = post("/summaries/goals", goal_filter=choice).split('id="goal-summary"')[1]
    assert ("Reading" in html, "Running" in html) == expected
  html = post("/summaries/financial", action="clear")
  assert "Rent" in html and 'value="Completed" selected' in html


def test_finance_and_closed_database_restore(tmp_path):
  clock = FakeClock(datetime(2026, 12, 1, 14, 15))
  path = tmp_path / "assistant.db"
  app = build_app(path, clock)
  app.testing = True
  client = app.test_client()
  credentials = {"email": "test@example.org", "password": "Sample@1"}

  def submit(url, expected=200, **fields):
    with client.session_transaction() as session:
      fields["_csrf"] = session.get("_csrf", "")
      fields["csrf_token"] = session.get("finance_csrf", "")
    response = client.post(url, data=fields, follow_redirects=True)
    assert response.status_code == expected, url
    return response.get_data(as_text=True)

  client.get("/register")
  submit("/register", full_name="Sam", **credentials)
  submit("/login", **credentials)
  submit("/profile/currency", currency="EGP")
  submit("/tasks/add", title="Study", due_date="2026-12-01", priority="High")
  submit("/goals/add", title="Read")
  submit("/appointments/add", title="Lab", start_time="2026-12-02T10:00", end_time="2026-12-02T11:00")
  for title, hour in [("Delivered", 15), ("Overdue", 16)]:
    submit("/events/add", title=title, start_time=f"2026-12-01T{hour}:00", reminder_option="1 hour")
  client.get("/finance")
  budget = dict(amount="1000", start_date="2026-11-01", end_date="2026-11-30", threshold_percent="80")
  submit("/budgets/add", category="", **budget)
  html = submit("/budgets/add", category="Food", **budget)
  assert "Food" in html and "80%" in html and "2026-11-30" in html
  submit("/budgets/add", 400, category=" food ", **budget)
  html = submit("/expenses/add", 400, date="2026-12-02", category="Food", amount="10.999")
  assert "amount-error" in html and "date-error" in html
  submit("/expenses/add", amount="750", category="Food", date="2026-11-25")
  html = submit("/expenses/add", amount="300", category="Food", date="2026-11-10")
  assert html.count("banner warning") == 4
  assert html.index("<td>2026-11-10") < html.index("<td>2026-11-25")
  assert "50.00 EGP over" in html
  assert "banner warning" not in client.get("/finance").get_data(as_text=True)
  store = app.extensions["assistant"]["store"]
  uid = store.get_by_email(credentials["email"]).user_id
  old_cookie = client.get_cookie("session").value
  store.close()
  assert list(tmp_path.iterdir()) == [path]

  def snapshot(file):
    with closing(sqlite3.connect(file)) as db:
      assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
      assert not db.execute("PRAGMA foreign_key_check").fetchall()
      return list(db.iterdump())

  private = tmp_path / "private"
  private.mkdir(mode=0o700)
  backup = private / "backup.db"
  restored = tmp_path / "restored.db"
  shutil.copyfile(path, backup)
  backup.chmod(0o600)
  shutil.copyfile(backup, restored)
  assert path.read_bytes() == restored.read_bytes()
  assert snapshot(path) == snapshot(restored)
  clock.advance(hours=1)
  app = build_app(restored, clock)
  app.testing = True
  client = app.test_client()
  client.set_cookie("session", old_cookie)
  assert client.get("/dashboard").status_code == 302
  client.get("/login")
  html = submit("/login", **credentials)
  assert "Reminder: &#39;Overdue&#39;" in html and "Reminder: &#39;Delivered&#39;" not in html
  assert client.get("/api/reminders/due").json == {"reminders": []}
  store = app.extensions["assistant"]["store"]
  budgets = store.list_budgets_by_owner(uid)
  assert len(budgets) == 2 and all(b.threshold_alert_triggered and b.over_budget_alert_triggered for b in budgets)
  client.get("/finance")
  food = next(b for b in budgets if b.category)
  submit(f"/budgets/{food.budget_id}/delete")
  assert len(store.list_expenses_by_owner(uid)) == 2
  target = store.list_expenses_by_owner(uid)[0]
  html = submit(f"/expenses/{target.expense_id}/delete")
  assert "750.00 of 1,000.00" in html
  store.close()
