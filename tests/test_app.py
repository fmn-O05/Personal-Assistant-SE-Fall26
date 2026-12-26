from __future__ import annotations

import re
import sqlite3
import time
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from clock import FakeClock
from main import build_app
from models import (
    Appointment,
    BudgetAlertType,
    Event,
    GoalFilter,
    ReminderOption,
    Role,
    TaskPriority,
    TaskStatus,
    User,
    ValidationError,
)
from security import Pbkdf2PasswordHasher

_CSRF_RE = re.compile(r'name="_csrf"\s+value="([^"]+)"')
_PASS = "Strong!1A"


def _query(db_path: Path, sql: str, params: tuple = ()):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def _csrf(client, path: str = "/login") -> str:
    match = _CSRF_RE.search(client.get(path).get_data(as_text=True))
    assert match is not None
    return match.group(1)


def _register_and_login(client, email: str = "omar@uni.edu", password: str = _PASS, full_name: str = "Omar Walid"):
    assert client.post(
        "/register",
        data={"_csrf": _csrf(client, "/register"), "full_name": full_name, "email": email, "password": password},
    ).status_code == 303
    resp = client.post(
        "/login",
        data={"_csrf": _csrf(client, "/login"), "email": email, "password": password},
    )
    assert resp.status_code == 303
    return resp


def test_auth_profile_csrf_and_isolation(tmp_path: Path):
    db_path = tmp_path / "auth.db"
    app, store = build_app(db_path=db_path, clock=FakeClock(datetime(2026, 10, 10, 9, 0)), secret_key="s1")
    app.config["TESTING"] = True
    try:
        alice = app.test_client()
        bob = app.test_client()
        login_resp = _register_and_login(alice, email="alice@uni.edu", full_name="Alice One")
        cookie = login_resp.headers.get("Set-Cookie", "")
        assert "HttpOnly" in cookie and "SameSite=Lax" in cookie

        row = _query(db_path, "SELECT password_hash, password_salt FROM users WHERE email = ?", ("alice@uni.edu",))[0]
        assert row["password_hash"] != _PASS
        assert Pbkdf2PasswordHasher().verify(_PASS, row["password_hash"], row["password_salt"])
        assert "currency" not in {r["name"] for r in _query(db_path, "PRAGMA table_info(users)")}

        assert alice.post("/register", data={"_csrf": _csrf(bob, "/register"), "full_name": "Dup", "email": "ALICE@uni.edu", "password": _PASS}).status_code == 400
        assert bob.post("/register", data={"_csrf": _csrf(bob, "/register"), "full_name": "Dup", "email": "ALICE@uni.edu", "password": _PASS}).status_code == 422
        with pytest.raises(ValidationError) as exc:
            store.save_user(User("u2", "Dup", "alice@uni.edu", "h", "s"))
        assert "email" in exc.value.field_errors

        profile_html = alice.get("/profile").get_data(as_text=True)
        assert "EGP" in profile_html and "/profile/currency" not in profile_html and 'name="currency"' not in profile_html
        assert alice.post("/profile/currency", data={"_csrf": _csrf(alice, "/profile"), "currency": "USD"}).status_code == 404
        assert alice.post("/profile", data={"_csrf": _csrf(alice, "/profile"), "full_name": "Alice New", "role": Role.STUDENT.value, "phone": "+201001234567"}).status_code == 303
        assert alice.post("/profile", data={"_csrf": _csrf(alice, "/profile"), "full_name": "", "role": "Invalid"}).status_code == 422
        assert "Alice New" in alice.get("/profile").get_data(as_text=True)

        assert alice.post("/profile/password", data={"_csrf": _csrf(alice, "/profile"), "current_password": _PASS, "new_password": "NewPass!2B"}).status_code == 303
        assert alice.post("/logout", data={"_csrf": _csrf(alice, "/profile")}).status_code == 303
        assert alice.get("/dashboard").status_code == 302
        assert alice.post("/login", data={"_csrf": _csrf(alice, "/login"), "email": "alice@uni.edu", "password": _PASS}).status_code == 401
        assert alice.post("/login", data={"_csrf": _csrf(alice, "/login"), "email": "alice@uni.edu", "password": "NewPass!2B"}).status_code == 303

        for path in ("/profile", "/summaries/activity", "/appointments/add", "/tasks/add", "/budgets/add"):
            assert alice.post(path, data={}).status_code == 400

        _register_and_login(bob, email="bob@uni.edu", full_name="Bob Two")
        assert bob.post("/tasks/add", data={"_csrf": _csrf(bob, "/productivity"), "title": "Bob Secret", "due_date": "2026-10-12", "priority": "High"}).status_code == 303
        bob_tid = _query(db_path, "SELECT task_id FROM tasks WHERE title = 'Bob Secret'")[0]["task_id"]
        assert alice.post(f"/tasks/{bob_tid}/delete", data={"_csrf": _csrf(alice, "/productivity")}).status_code == 403
        assert "Bob Secret" not in alice.get("/productivity").get_data(as_text=True)
    finally:
        store.close()


def test_appointments_and_conflict_recheck(tmp_path: Path):
    db_path = tmp_path / "appt.db"
    app, store = build_app(db_path=db_path, clock=FakeClock(datetime(2026, 10, 10, 9, 0)), secret_key="s2")
    app.config["TESTING"] = True
    try:
        client = app.test_client()
        _register_and_login(client)
        assert Appointment("a1", "u1", "Ok", datetime(2026, 10, 11, 10, 0), datetime(2026, 10, 11, 11, 0)).validate_time_range()
        assert Event("e1", "u1", "Ok", datetime(2026, 10, 11, 10, 0), None).validate_time_range()

        assert client.post("/appointments/add", data={"_csrf": _csrf(client, "/schedule"), "title": "TZ", "start_time": "2026-10-11T10:00+02:00", "end_time": "2026-10-11T11:00+02:00"}).status_code == 422
        assert client.post("/appointments/add", data={"_csrf": _csrf(client, "/schedule"), "title": "Second", "start_time": "2026-10-11T11:00", "end_time": "2026-10-11T12:00"}).status_code == 302
        assert client.post("/appointments/add", data={"_csrf": _csrf(client, "/schedule"), "title": "First", "start_time": "2026-10-11T10:00", "end_time": "2026-10-11T11:00"}).status_code == 302
        html = client.get("/schedule").get_data(as_text=True)
        assert html.index("First") < html.index("Second")

        warn = client.post("/appointments/add", data={"_csrf": _csrf(client, "/schedule"), "title": "Overlap", "start_time": "2026-10-11T10:30", "end_time": "2026-10-11T11:30"})
        assert warn.status_code == 409
        assert 'name="confirmed_start_time" value="2026-10-11T10:30"' in warn.get_data(as_text=True)
        assert client.post("/appointments/add", data={
            "_csrf": _csrf(client, "/schedule"), "title": "Overlap",
            "start_time": "2026-10-11T10:45", "end_time": "2026-10-11T11:45",
            "confirmed_start_time": "2026-10-11T10:30", "confirmed_end_time": "2026-10-11T11:30", "action": "confirm",
        }).status_code == 409
        assert "Overlap" not in client.get("/schedule").get_data(as_text=True)
        assert client.post("/appointments/add", data={
            "_csrf": _csrf(client, "/schedule"), "title": "Overlap",
            "start_time": "2026-10-11T10:30", "end_time": "2026-10-11T11:30",
            "confirmed_start_time": "2026-10-11T10:30", "confirmed_end_time": "2026-10-11T11:30", "action": "confirm",
        }).status_code == 302
        aid = _query(db_path, "SELECT item_id FROM appointments WHERE title = 'Overlap'")[0]["item_id"]
        assert client.post(f"/appointments/{aid}/delete", data={"_csrf": _csrf(client, "/schedule")}).status_code == 302
    finally:
        store.close()


def test_tasks_goals_and_event_reminders(tmp_path: Path):
    db_path = tmp_path / "prod_ev.db"
    clock = FakeClock(datetime(2026, 10, 10, 9, 0))
    app, store = build_app(db_path=db_path, clock=clock, secret_key="s3")
    app.config["TESTING"] = True
    try:
        client = app.test_client()
        _register_and_login(client)

        assert client.post("/tasks/add", data={"_csrf": _csrf(client, "/productivity"), "title": "Report", "due_date": "2026-10-15", "priority": TaskPriority.HIGH.value}).status_code == 303
        tid = _query(db_path, "SELECT task_id FROM tasks")[0]["task_id"]
        for st in (TaskStatus.IN_PROGRESS, TaskStatus.DONE, TaskStatus.TO_DO, TaskStatus.IN_PROGRESS):
            assert client.post(f"/tasks/{tid}/status", data={"_csrf": _csrf(client, "/productivity"), "status": st.value}).status_code == 303
        assert client.post(f"/tasks/{tid}/edit", data={"_csrf": _csrf(client, "/productivity"), "title": "Final Report", "due_date": "2026-10-16", "priority": TaskPriority.LOW.value}).status_code == 303
        assert _query(db_path, "SELECT status FROM tasks WHERE task_id = ?", (tid,))[0]["status"] == TaskStatus.IN_PROGRESS.value

        assert client.post("/goals/add", data={"_csrf": _csrf(client, "/productivity?tab=goals"), "title": "Books", "target_date": "2026-12-31"}).status_code == 303
        gid = _query(db_path, "SELECT goal_id FROM goals")[0]["goal_id"]
        assert client.post(f"/goals/{gid}/edit", data={"_csrf": _csrf(client, "/productivity?tab=goals"), "title": "Books", "target_date": ""}).status_code == 303
        assert _query(db_path, "SELECT target_date FROM goals WHERE goal_id = ?", (gid,))[0]["target_date"] is None
        assert client.post(f"/goals/{gid}/progress", data={"_csrf": _csrf(client, "/productivity?tab=goals"), "progress": "105"}).status_code == 422
        assert client.post(f"/goals/{gid}/progress", data={"_csrf": _csrf(client, "/productivity?tab=goals"), "progress": "100"}).status_code == 303
        assert "Completed" in client.get("/productivity?tab=goals").get_data(as_text=True)
        assert client.post(f"/goals/{gid}/progress", data={"_csrf": _csrf(client, "/productivity?tab=goals"), "progress": "85"}).status_code == 303
        assert "Active" in client.get("/productivity?tab=goals").get_data(as_text=True)

        assert client.post("/events/add", data={"_csrf": _csrf(client, "/schedule"), "title": "Quick Sync", "start_time": "2026-10-10T09:30", "end_time": "", "reminder_option": ReminderOption.ONE_HOUR.value}).status_code == 302
        assert '<div class="banner reminder">Reminder: &#39;Quick Sync&#39; starts at 2026-10-10 09:30.</div>' in client.get("/schedule").get_data(as_text=True)
        assert client.get("/api/reminders/due").get_json()["reminders"] == []

        assert client.post("/events/add", data={"_csrf": _csrf(client, "/schedule"), "title": "Midterm", "start_time": "2026-10-12T10:00", "end_time": "2026-10-12T12:00", "reminder_option": ReminderOption.TWENTY_FOUR_HOURS.value}).status_code == 302
        eid = _query(db_path, "SELECT item_id FROM events WHERE title = 'Midterm'")[0]["item_id"]
        clock.set_now(datetime(2026, 10, 11, 10, 5))
        assert len(client.get("/api/reminders/due").get_json()["reminders"]) == 1
        assert client.post(f"/events/{eid}/edit", data={"_csrf": _csrf(client, "/schedule"), "title": "Midterm Hall 3", "start_time": "2026-10-12T10:00", "end_time": "2026-10-12T12:00", "reminder_option": ReminderOption.TWENTY_FOUR_HOURS.value}).status_code == 302
        assert _query(db_path, "SELECT delivered FROM reminders WHERE event_id = ?", (eid,))[0]["delivered"] == 1
        assert client.post(f"/events/{eid}/edit", data={"_csrf": _csrf(client, "/schedule"), "title": "Midterm Hall 3", "start_time": "2026-10-13T10:00", "end_time": "2026-10-13T12:00", "reminder_option": ReminderOption.TWENTY_FOUR_HOURS.value}).status_code == 302
        assert _query(db_path, "SELECT delivered FROM reminders WHERE event_id = ?", (eid,))[0]["delivered"] == 0
        client.post("/logout", data={"_csrf": _csrf(client, "/schedule")})
        clock.set_now(datetime(2026, 10, 12, 10, 5))
        client.post("/login", data={"_csrf": _csrf(client, "/login"), "email": "omar@uni.edu", "password": _PASS})
        assert '<div class="banner reminder">Reminder: &#39;Midterm Hall 3&#39; starts at 2026-10-13 10:00.</div>' in client.get("/dashboard").get_data(as_text=True)
        assert client.post(f"/events/{eid}/delete", data={"_csrf": _csrf(client, "/schedule")}).status_code == 302
        assert _query(db_path, "SELECT COUNT(*) FROM reminders WHERE event_id = ?", (eid,))[0][0] == 0
    finally:
        store.close()


def test_finance_dashboard_and_persistence(tmp_path: Path):
    db_path = tmp_path / "fin_dash.db"
    now = datetime(2026, 10, 10, 9, 0)
    app, store = build_app(db_path=db_path, clock=FakeClock(now), secret_key="s4")
    app.config["TESTING"] = True
    try:
        client = app.test_client()
        _register_and_login(client)
        assert client.post("/budgets/add", data={"_csrf": _csrf(client, "/finance"), "amount": "1000.00", "start_date": "2026-10-01", "end_date": "2026-10-31", "threshold_percent": "80", "category": ""}).status_code == 303
        assert client.post("/budgets/add", data={"_csrf": _csrf(client, "/finance"), "amount": "1000.00", "start_date": "2026-10-01", "end_date": "2026-10-31", "threshold_percent": "80", "category": "Food"}).status_code == 303
        assert client.post("/budgets/add", data={"_csrf": _csrf(client, "/finance"), "amount": "500.00", "start_date": "2026-10-15", "end_date": "2026-11-05", "threshold_percent": "80", "category": "food"}).status_code == 422

        assert client.post("/expenses/add", data={"_csrf": _csrf(client, "/finance"), "amount": "750.00", "date": "2026-10-05", "category": "Food", "description": "Groceries"}).status_code == 303
        assert client.post("/expenses/add", data={"_csrf": _csrf(client, "/finance"), "amount": "300.00", "date": "2026-10-06", "category": "Food", "description": "Dinner"}).status_code == 303
        fin_html = client.get("/finance").get_data(as_text=True)
        assert "1,050.00 of 1,000.00 EGP" in fin_html and "EGP" in fin_html

        assert client.post("/expenses/add", data={"_csrf": _csrf(client, "/finance"), "amount": "200.00", "date": "2026-08-15", "category": "Books", "description": "Old"}).status_code == 303
        assert "1,050.00 EGP" in client.get("/dashboard").get_data(as_text=True)
        assert client.post("/summaries/financial", data={"_csrf": _csrf(client, "/dashboard"), "financial_all_dates": "1", "financial_category": ""}).status_code == 303
        assert "1,250.00 EGP" in client.get("/dashboard").get_data(as_text=True)
        assert client.post("/summaries/financial", data={"_csrf": _csrf(client, "/dashboard"), "financial_start_date": "", "financial_end_date": ""}).status_code == 303
        assert "1,050.00 EGP" in client.get("/dashboard").get_data(as_text=True)
        bad = client.post("/summaries/activity", data={"_csrf": _csrf(client, "/dashboard"), "activity_start_date": "2026-10-20", "activity_end_date": "2026-10-10"})
        assert bad.status_code == 422 and 'value="2026-10-20"' in bad.get_data(as_text=True)
        assert client.post("/summaries/goals", data={"_csrf": _csrf(client, "/dashboard"), "goal_filter": GoalFilter.COMPLETED.value}).status_code == 303
        assert client.post("/summaries/goals", data={"_csrf": _csrf(client, "/dashboard"), "action": "clear"}).status_code == 303

        exp_id = _query(db_path, "SELECT expense_id FROM expenses WHERE description = 'Dinner'")[0]["expense_id"]
        assert client.post(f"/expenses/{exp_id}/delete", data={"_csrf": _csrf(client, "/finance")}).status_code == 303
        flags = _query(db_path, "SELECT threshold_alert_triggered, over_budget_alert_triggered FROM budgets WHERE category = 'Food'")[0]
        assert (flags["threshold_alert_triggered"], flags["over_budget_alert_triggered"]) == (0, 0)
        food_bid = _query(db_path, "SELECT budget_id FROM budgets WHERE category = 'Food'")[0]["budget_id"]
        assert client.post(f"/budgets/{food_bid}/delete", data={"_csrf": _csrf(client, "/finance")}).status_code == 303
        assert _query(db_path, "SELECT COUNT(*) FROM expenses")[0][0] == 2
        assert _query(db_path, "SELECT amount FROM expenses WHERE description = 'Groceries'")[0]["amount"] == "750.00"
        assert Decimal("750.00") == Decimal(_query(db_path, "SELECT amount FROM expenses WHERE description = 'Groceries'")[0]["amount"])
    finally:
        store.close()

    conn = sqlite3.connect(db_path)
    try:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()

    app2, store2 = build_app(db_path=db_path, clock=FakeClock(now), secret_key="s4")
    app2.config["TESTING"] = True
    try:
        c2 = app2.test_client()
        c2.post("/login", data={"_csrf": _csrf(c2, "/login"), "email": "omar@uni.edu", "password": _PASS})
        t0 = time.perf_counter()
        assert c2.get("/dashboard").status_code == 200
        assert (time.perf_counter() - t0) < 2.0
    finally:
        store2.close()
