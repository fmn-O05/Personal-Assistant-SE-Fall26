from __future__ import annotations

from contextlib import closing
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
import re
import shutil
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from clock import FakeClock
from main import build_app
from models import Expense, Goal, Task


def _csrf(html: bytes, field: str = "_csrf") -> str:
    match = re.search(rf'name="{field}"\s+value="([^"]+)"', html.decode("utf-8"))
    assert match is not None, f"Missing CSRF field {field}"
    return match.group(1)


def test_build_app_end_to_end_and_persistence(tmp_path):
    db_path = tmp_path / "assistant.db"
    today = date.today()
    month_start = today.replace(day=1)
    if today.month == 12:
        month_end = date(today.year, 12, 31)
    else:
        month_end = date(today.year, today.month + 1, 1) - timedelta(days=1)

    app, store = build_app(db_path=db_path, secret_key="integration-secret")
    app.config["TESTING"] = True
    try:
        assert sorted(app.blueprints.keys()) == [
            "auth",
            "dashboard",
            "finance",
            "schedule",
            "tasks_goals",
        ]

        client = app.test_client()

        reg_token = _csrf(client.get("/register").data)
        resp = client.post(
            "/register",
            data={
                "_csrf": reg_token,
                "full_name": "Ali Hassan",
                "email": "  Ali@Uni.edu ",
                "password": "Password@1",
            },
        )
        assert resp.status_code == 303

        login_token = _csrf(client.get("/login").data)
        resp = client.post(
            "/login",
            data={"_csrf": login_token, "email": "ALI@UNI.EDU", "password": "Password@1"},
        )
        assert resp.status_code == 303
        assert resp.headers["Location"] in ("/", "/dashboard")

        ali = store.get_by_email("ali@uni.edu")
        assert ali is not None

        prof_token = _csrf(client.get("/profile").data)
        resp = client.post(
            "/profile",
            data={
                "_csrf": prof_token,
                "full_name": "Ali Hassan",
                "role": "Student",
                "phone": "01012345678",
            },
        )
        assert resp.status_code == 303
        resp = client.post(
            "/profile/currency",
            data={"_csrf": prof_token, "currency": "EGP"},
        )
        assert resp.status_code == 303

        prod_token = _csrf(client.get("/productivity").data)
        resp = client.post(
            "/tasks/add",
            data={
                "_csrf": prod_token,
                "title": "Submit Report",
                "due_date": today.isoformat(),
                "priority": "High",
            },
        )
        assert resp.status_code == 303
        task = store.list_tasks_by_owner(ali.user_id)[0]

        resp = client.post(
            "/goals/add",
            data={
                "_csrf": prod_token,
                "title": "Read 5 Books",
                "target_date": month_end.isoformat(),
            },
        )
        assert resp.status_code == 303
        goal = store.list_goals_by_owner(ali.user_id)[0]
        resp = client.post(
            f"/goals/{goal.goal_id}/progress", data={"_csrf": prod_token, "progress": "60"}
        )
        assert resp.status_code == 303

        start_a = datetime.now().replace(second=0, microsecond=0) + timedelta(minutes=20)
        end_a = start_a + timedelta(hours=1)
        resp = client.post(
            "/appointments/add",
            data={
                "title": "Lab",
                "start_time": start_a.strftime("%Y-%m-%dT%H:%M"),
                "end_time": end_a.strftime("%Y-%m-%dT%H:%M"),
            },
        )
        assert resp.status_code == 302

        resp = client.post(
            "/appointments/add",
            data={
                "title": "Overlap",
                "start_time": (start_a + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M"),
                "end_time": (end_a + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M"),
            },
        )
        assert resp.status_code == 409

        resp = client.post(
            "/appointments/add",
            data={
                "title": "Overlap",
                "start_time": (start_a + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M"),
                "end_time": (end_a + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M"),
                "action": "confirm",
            },
        )
        assert resp.status_code == 302

        resp = client.post(
            "/events/add",
            data={
                "title": "Tech Talk",
                "start_time": start_a.strftime("%Y-%m-%dT%H:%M"),
                "end_time": "",
                "reminder_option": "1 hour",
            },
        )
        assert resp.status_code == 302
        event = store.list_events_by_owner(ali.user_id)[0]
        assert event.reminder is not None and event.reminder.delivered

        fin_token = _csrf(client.get("/finance?form=budget").data, field="csrf_token")
        bad_resp = client.post(
            "/expenses/add",
            data={
                "csrf_token": fin_token,
                "amount": "10.999",
                "date": (today + timedelta(days=1)).isoformat(),
                "category": "",
                "description": "",
            },
        )
        assert bad_resp.status_code == 422

        resp = client.post(
            "/budgets/add",
            data={
                "csrf_token": fin_token,
                "amount": "1000",
                "start_date": month_start.isoformat(),
                "end_date": month_end.isoformat(),
                "threshold_percent": "80",
                "category": "Food",
            },
        )
        assert resp.status_code == 303

        resp = client.post(
            "/expenses/add",
            data={
                "csrf_token": fin_token,
                "amount": "750",
                "date": today.isoformat(),
                "category": "Food",
                "description": "Groceries",
            },
            follow_redirects=True,
        )
        assert resp.status_code == 200
        assert b"banner threshold" not in resp.data

        resp = client.post(
            "/expenses/add",
            data={
                "csrf_token": fin_token,
                "amount": "300",
                "date": today.isoformat(),
                "category": "Food",
                "description": "Dinner",
            },
            follow_redirects=True,
        )
        assert resp.status_code == 200
        assert b"banner threshold" in resp.data
        assert b"banner over_budget" in resp.data

        resp = client.post(
            "/summaries/activity",
            data={
                "activity_start_date": month_start.isoformat(),
                "activity_end_date": month_end.isoformat(),
            },
        )
        assert resp.status_code == 200 and b"Submit Report" in resp.data

        resp = client.post(
            "/summaries/financial",
            data={"financial_all_dates": "1", "financial_category": " food "},
        )
        assert resp.status_code == 200 and b"1050" in resp.data

        resp = client.post("/summaries/goals", data={"goal_filter": "Active"})
        assert resp.status_code == 200 and b"Read 5 Books" in resp.data

        bob_client = app.test_client()
        bob_reg = _csrf(bob_client.get("/register").data)
        bob_client.post(
            "/register",
            data={
                "_csrf": bob_reg,
                "full_name": "Bob",
                "email": "bob@uni.edu",
                "password": "Password@1",
            },
        )
        bob_login = _csrf(bob_client.get("/login").data)
        bob_client.post(
            "/login",
            data={"_csrf": bob_login, "email": "bob@uni.edu", "password": "Password@1"},
        )
        bob_prod = _csrf(bob_client.get("/productivity").data)
        bob_fin = _csrf(bob_client.get("/finance?form=expense").data, field="csrf_token")
        budget_id = store.list_budgets_by_owner(ali.user_id)[0].budget_id

        assert (
            bob_client.post(f"/tasks/{task.task_id}/delete", data={"_csrf": bob_prod}).status_code
            == 403
        )
        assert (
            bob_client.post(f"/goals/{goal.goal_id}/delete", data={"_csrf": bob_prod}).status_code
            == 403
        )
        assert (
            bob_client.post(
                f"/budgets/{budget_id}/delete", data={"csrf_token": bob_fin}
            ).status_code
            == 403
        )

        logout_token = _csrf(client.get("/dashboard").data)
        resp = client.post("/logout", data={"_csrf": logout_token})
        assert resp.status_code == 303
        assert "/login" in client.get("/profile").headers["Location"]
    finally:
        store.close()

    reopened_app, reopened_store = build_app(db_path=db_path, secret_key="integration-secret-2")
    try:
        reloaded = reopened_store.get_by_email("ali@uni.edu")
        assert reloaded is not None and reloaded.currency.value == "EGP"
        assert len(reopened_store.list_tasks_by_owner(reloaded.user_id)) == 1
        assert len(reopened_store.list_goals_by_owner(reloaded.user_id)) == 1
        assert len(reopened_store.list_appointments_by_owner(reloaded.user_id)) == 2
        assert len(reopened_store.list_events_by_owner(reloaded.user_id)) == 1
        saved_budget = reopened_store.list_budgets_by_owner(reloaded.user_id)[0]
        assert saved_budget.threshold_alert_triggered and saved_budget.over_budget_alert_triggered
        assert sum(
            x.amount for x in reopened_store.list_expenses_by_owner(reloaded.user_id)
        ) == Decimal("1050")
    finally:
        reopened_store.close()
        del reopened_app


def test_account_and_productivity(tmp_path):
    app, store = build_app(tmp_path / "account.db", secret_key="test-account")
    app.config["TESTING"] = True
    try:
        client = app.test_client()
        services = app.extensions["assistant"]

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
        assert (
            user.phone is None and user.full_name == "Ali Hassan" and user.role.value == "Student"
        )
        store.save_expense(Expense("ex", user.user_id, 50, services["clock"].today(), "Food"))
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
        assert all(
            text in html for text in ("Submit Report", "2026-12-05", "High priority", "To do")
        )
        key = store.list_tasks_by_owner(user.user_id)[0].task_id
        path = "/tasks/" + key
        for status in (
            "In progress",
            "Done",
            "To do",
            "Done",
            "In progress",
            "To do",
            "In progress",
        ):
            post(path + "/status", status=status)
            assert store.get_task(key).status.value == status
        for priority in ("Medium", "High"):
            post(path + "/edit", title="Revised", priority=priority, due_date="2026-12-05")
            assert (
                store.get_task(key).status.value == "In progress"
                and store.get_task(key).priority.value == priority
            )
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
    finally:
        store.close()


def test_schedule_and_summaries(tmp_path):
    clock = FakeClock(datetime(2026, 12, 1, 14, 15))
    app, store = build_app(tmp_path / "schedule.db", clock=clock, secret_key="test-schedule")
    app.config["TESTING"] = True
    try:
        client = app.test_client()
        ctrl = app.extensions["assistant"]["controllers"]
        user = ctrl["auth"].register("Ali", "ali@example.org", "Password@1")
        uid = user.user_id
        for d in [1, 7, 8]:
            store.save_task(Task(str(d), uid, f"Assignment {d}", date(2026, 12, d), "High"))
        store.save_goal(Goal("a", uid, "Reading", progress=50))
        store.save_goal(Goal("b", uid, "Running", progress=100))
        for key, month, amount, category in [
            ("a", 11, "12.25", "FOOD"),
            ("b", 12, "7.75", "Food"),
            ("c", 12, "100", "Rent"),
        ]:
            store.save_expense(
                Expense(key, uid, amount, date(2026, month, 1), category, today=clock.today())
            )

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
        post(
            "/appointments/add",
            title="Lab",
            start_time="2026-12-02T10:00",
            end_time="2026-12-02T11:00",
        )
        post(
            "/appointments/add",
            422,
            title="Bad",
            start_time="2026-12-02T12:00",
            end_time="2026-12-02T11:00",
        )
        clash = dict(title="Study", start_time="2026-12-02T10:30", end_time="2026-12-02T11:30")
        assert "Conflict" in post("/appointments/add", 409, **clash)
        post("/appointments/add", action="cancel", **clash)
        assert len(store.list_appointments_by_owner(uid)) == 1
        post("/appointments/add", action="confirm", **clash)
        assert len(store.list_appointments_by_owner(uid)) == 2
        assert "Reminder:" in post(
            "/events/add", title="Talk", start_time="2026-12-01T15:00", reminder_option="1 hour"
        )
        assert client.get("/api/reminders/due").json["reminders"] == []
        post("/events/add", title="Next", start_time="2026-12-01T16:00", reminder_option="1 hour")
        post("/logout")
        clock.advance(hours=1, minutes=15)
        assert "Reminder:" in login()
        post("/logout")
        assert "Reminder:" not in login()
        html = post(
            "/summaries/activity", activity_start_date="2026-12-01", activity_end_date="2026-12-07"
        )
        activity = html.split('id="activity-summary"')[1].split("</article>")[0]
        assert all(
            x in activity for x in ["Assignment 1", "Assignment 7", "Lab", "Talk", "Tasks (2)"]
        )
        assert "Assignment 8" not in activity
        html = post(
            "/summaries/activity",
            422,
            activity_start_date="2026-12-10",
            activity_end_date="2026-12-05",
        )
        assert "Tasks (2)" in html and 'value="2026-12-07"' in html
        html = post("/summaries/financial", financial_all_dates="1", financial_category=" food ")
        assert "<strong>Total:</strong> 20.00" in html
        for choice, expected in [
            ("Active", (True, False)),
            ("All", (True, True)),
            ("Completed", (False, True)),
        ]:
            html = post("/summaries/goals", goal_filter=choice).split('id="goal-summary"')[1]
            assert ("Reading" in html, "Running" in html) == expected
        html = post("/summaries/financial", action="clear")
        assert "Rent" in html and 'value="Completed" selected' in html
    finally:
        store.close()


def test_finance_and_closed_database_restore(tmp_path):
    clock = FakeClock(datetime(2026, 12, 1, 14, 15))
    path = tmp_path / "assistant.db"
    app, store = build_app(path, clock=clock, secret_key="test-restore")
    app.config["TESTING"] = True
    credentials = {"email": "test@example.org", "password": "Sample@1"}

    def make_submit(client):
        def submit(url, expected=200, **fields):
            with client.session_transaction() as sess:
                fields["_csrf"] = sess.get("_csrf", "")
                fields["csrf_token"] = sess.get("finance_csrf", "")
            response = client.post(url, data=fields, follow_redirects=True)
            assert response.status_code == expected, (url, response.status_code)
            return response.get_data(as_text=True)

        return submit

    try:
        client = app.test_client()
        submit = make_submit(client)
        client.get("/register")
        submit("/register", full_name="Sam", **credentials)
        submit("/login", **credentials)
        submit("/profile/currency", currency="EGP")
        submit("/tasks/add", title="Study", due_date="2026-12-01", priority="High")
        submit("/goals/add", title="Read")
        submit(
            "/appointments/add",
            title="Lab",
            start_time="2026-12-02T10:00",
            end_time="2026-12-02T11:00",
        )
        for title, hour in [("Delivered", 15), ("Overdue", 16)]:
            submit(
                "/events/add",
                title=title,
                start_time=f"2026-12-01T{hour}:00",
                reminder_option="1 hour",
            )
        client.get("/finance")
        budget = dict(
            amount="1000", start_date="2026-11-01", end_date="2026-11-30", threshold_percent="80"
        )
        submit("/budgets/add", category="", **budget)
        html = submit("/budgets/add", category="Food", **budget)
        assert "Food" in html and "80%" in html and "2026-11-30" in html
        submit("/budgets/add", 422, category=" food ", **budget)
        html = submit("/expenses/add", 422, date="2026-12-02", category="Food", amount="10.999")
        assert "amount-error" in html and "date-error" in html
        submit("/expenses/add", amount="750", category="Food", date="2026-11-25")
        html = submit("/expenses/add", amount="300", category="Food", date="2026-11-10")
        assert html.count("banner threshold") == 2 and html.count("banner over_budget") == 2
        assert html.index("<td>2026-11-10") < html.index("<td>2026-11-25")
        assert "50.00 EGP over" in html
        finance_html = client.get("/finance").get_data(as_text=True)
        assert "banner threshold" not in finance_html and "banner over_budget" not in finance_html
        uid = store.get_by_email(credentials["email"]).user_id
        old_cookie = client.get_cookie("session").value
    finally:
        store.close()

    assert list(tmp_path.iterdir()) == [path]

    def snapshot(file):
        with closing(sqlite3.connect(file)) as db:
            assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert not db.execute("PRAGMA foreign_key_check").fetchall()
            return list(db.iterdump())

    backup_dir = tmp_path / "backup_copy"
    backup_dir.mkdir()
    backup = backup_dir / "backup.db"
    restored = tmp_path / "restored.db"
    shutil.copyfile(path, backup)
    shutil.copyfile(backup, restored)
    assert path.read_bytes() == restored.read_bytes()
    assert snapshot(path) == snapshot(restored)

    clock.advance(hours=1)
    restored_app, restored_store = build_app(restored, clock=clock, secret_key="test-restore-2")
    restored_app.config["TESTING"] = True
    try:
        restored_client = restored_app.test_client()
        submit2 = make_submit(restored_client)
        restored_client.set_cookie("session", old_cookie)
        assert restored_client.get("/dashboard").status_code == 302
        restored_client.get("/login")
        html = submit2("/login", **credentials)
        assert "Reminder: &#39;Overdue&#39;" in html and "Reminder: &#39;Delivered&#39;" not in html
        assert restored_client.get("/api/reminders/due").json == {"reminders": []}
        budgets = restored_store.list_budgets_by_owner(uid)
        assert len(budgets) == 2 and all(
            b.threshold_alert_triggered and b.over_budget_alert_triggered for b in budgets
        )
        restored_client.get("/finance")
        food = next(b for b in budgets if b.category)
        submit2(f"/budgets/{food.budget_id}/delete")
        assert len(restored_store.list_expenses_by_owner(uid)) == 2
        target = restored_store.list_expenses_by_owner(uid)[0]
        html = submit2(f"/expenses/{target.expense_id}/delete")
        assert "750.00 of 1,000.00" in html
    finally:
        restored_store.close()
