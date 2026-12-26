from __future__ import annotations

import re
import sqlite3
import time
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from clock import FakeClock
from controllers import (
    AppointmentController,
    AuthController,
    DashboardController,
    EventController,
    FinanceController,
    TaskGoalController,
)
from main import build_app
from models import (
    BudgetAlertType,
    GoalFilter,
    ReminderOption,
    Role,
    TaskPriority,
    TaskStatus,
    ValidationError,
)
from persistence import SQLiteStore
from security import FastTestHasher, Pbkdf2PasswordHasher
from views.web_app import create_app


_CSRF_RE = re.compile(r'name="_csrf"\s+value="([^"]+)"')
_VALID_PASS = "Strong!1A"


def _query(db_path: Path, sql: str, params: tuple = ()):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def _csrf(client, path: str = "/login") -> str:
    resp = client.get(path)
    match = _CSRF_RE.search(resp.get_data(as_text=True))
    assert match is not None, f"Missing CSRF token on {path}"
    return match.group(1)


def _register_and_login(
    client,
    email: str = "omar@uni.edu",
    password: str = _VALID_PASS,
    full_name: str = "Omar Walid",
) -> None:
    tok = _csrf(client, "/register")
    resp = client.post(
        "/register",
        data={"_csrf": tok, "full_name": full_name, "email": email, "password": password},
    )
    assert resp.status_code == 303

    tok = _csrf(client, "/login")
    resp = client.post("/login", data={"_csrf": tok, "email": email, "password": password})
    assert resp.status_code == 303


def _make_fast_app(db_path: Path, now: datetime):
    store = SQLiteStore(db_path)
    clock = FakeClock(now)
    hasher = FastTestHasher()
    controllers = {
        "auth": AuthController(store, hasher, clock),
        "appointment": AppointmentController(store),
        "event": EventController(store, clock),
        "task_goal": TaskGoalController(store),
        "finance": FinanceController(store, clock),
        "dashboard": DashboardController(store, store, store, clock),
    }
    app = create_app(controllers=controllers, clock=clock, secret_key="test-secret")
    app.config["TESTING"] = True
    return app, store, clock, controllers


def test_account_auth_profile_and_isolation(tmp_path: Path):
    """Core flows (AT-01..AT-06, NFR02): registration, hashing, profile delegation, CSRF, isolation."""
    db_path = tmp_path / "auth.db"
    clock = FakeClock(datetime(2026, 10, 10, 9, 0))
    app, store = build_app(db_path=db_path, clock=clock, secret_key="auth-secret")
    app.config["TESTING"] = True

    try:
        alice = app.test_client()
        bob = app.test_client()

        # Sign-up with PBKDF2 hashing (NFR02) and session cookie hardening
        _register_and_login(alice, email="alice@uni.edu", full_name="Alice One")
        row = _query(
            db_path,
            "SELECT password_hash, password_salt FROM users WHERE email = ?",
            ("alice@uni.edu",),
        )[0]
        assert row["password_hash"] != _VALID_PASS
        assert Pbkdf2PasswordHasher().verify(_VALID_PASS, row["password_hash"], row["password_salt"])
        cols = {r["name"] for r in _query(db_path, "PRAGMA table_info(users)")}
        assert "currency" not in cols

        # Duplicate email rejected (422) and store IntegrityError maps to ValidationError
        tok = _csrf(bob, "/register")
        dup = bob.post(
            "/register",
            data={"_csrf": tok, "full_name": "Bob Dup", "email": "ALICE@uni.edu", "password": _VALID_PASS},
        )
        assert dup.status_code == 422
        with pytest.raises(ValidationError) as exc_info:
            from models import User

            dup_user = User("u-dup", "Dup User", "alice@uni.edu", "h", "s")
            store.save_user(dup_user)
        assert "email" in exc_info.value.field_errors

        # Profile page has no currency selector; updates via User.update_profile -> Person.update_contact
        profile_html = alice.get("/profile").get_data(as_text=True)
        assert "EGP" in profile_html
        assert "/profile/currency" not in profile_html
        assert 'name="currency"' not in profile_html
        assert alice.post("/profile/currency", data={"_csrf": _csrf(alice, "/profile"), "currency": "USD"}).status_code == 404

        tok = _csrf(alice, "/profile")
        resp = alice.post(
            "/profile",
            data={"_csrf": tok, "full_name": "Alice Updated", "role": Role.STUDENT.value, "phone": "+201001234567"},
        )
        assert resp.status_code == 303
        assert alice.post(
            "/profile",
            data={"_csrf": _csrf(alice, "/profile"), "full_name": "", "role": "InvalidRole", "phone": "bad"},
        ).status_code == 422
        reloaded = alice.get("/profile").get_data(as_text=True)
        assert "Alice Updated" in reloaded
        assert "+201001234567" in reloaded

        # Password change, logout protection, cookie flags unconditionally on login, and new password login
        assert alice.post(
            "/profile/password",
            data={"_csrf": _csrf(alice, "/profile"), "current_password": _VALID_PASS, "new_password": "NewPass!2B"},
        ).status_code == 303
        assert alice.post("/logout", data={"_csrf": _csrf(alice, "/profile")}).status_code == 303
        assert alice.get("/dashboard").status_code == 302
        assert alice.post(
            "/login",
            data={"_csrf": _csrf(alice, "/login"), "email": "alice@uni.edu", "password": _VALID_PASS},
        ).status_code == 401
        login_resp = alice.post(
            "/login",
            data={"_csrf": _csrf(alice, "/login"), "email": "alice@uni.edu", "password": "NewPass!2B"},
        )
        assert login_resp.status_code == 303
        set_cookie = login_resp.headers.get("Set-Cookie", "")
        assert "SameSite=Lax" in set_cookie
        assert "HttpOnly" in set_cookie

        # Unified CSRF returns 400 across ALL 5 blueprints when _csrf is omitted
        for protected_post in (
            "/profile",
            "/summaries/activity",
            "/appointments/add",
            "/tasks/add",
            "/budgets/add",
        ):
            r = alice.post(protected_post, data={})
            assert r.status_code == 400, f"Expected 400 CSRF rejection on {protected_post}, got {r.status_code}"

        # Cross-account isolation (IDOR blocked)
        _register_and_login(bob, email="bob@uni.edu", full_name="Bob Two")
        assert bob.post(
            "/tasks/add",
            data={"_csrf": _csrf(bob, "/productivity"), "title": "Bob Secret", "due_date": "2026-10-12", "priority": "High"},
        ).status_code == 303
        bob_task_id = _query(db_path, "SELECT task_id FROM tasks WHERE title = 'Bob Secret'")[0]["task_id"]
        assert alice.post(
            f"/tasks/{bob_task_id}/delete",
            data={"_csrf": _csrf(alice, "/productivity")},
        ).status_code == 403
        assert "Bob Secret" not in alice.get("/productivity").get_data(as_text=True)
        assert _query(db_path, "SELECT COUNT(*) FROM tasks WHERE task_id = ?", (bob_task_id,))[0][0] == 1

        # Signed-in user visiting /login redirects to dashboard
        assert bob.get("/login").status_code == 302
    finally:
        store.close()


def test_appointments_ordering_and_conflict_recheck(tmp_path: Path):
    """Core flows (AT-07..AT-09, NFR03): sorting, touching boundary, 409 confirm, re-check on edited time."""
    db_path = tmp_path / "appt.db"
    app, store, _clock, _ctrls = _make_fast_app(db_path, datetime(2026, 10, 10, 9, 0))
    client = app.test_client()
    try:
        _register_and_login(client)

        # Timezone-aware ISO string rejected (A02 local naive only)
        tz_resp = client.post(
            "/appointments/add",
            data={
                "_csrf": _csrf(client, "/schedule"),
                "title": "TZ Test",
                "start_time": "2026-10-11T10:00+02:00",
                "end_time": "2026-10-11T11:00+02:00",
            },
        )
        assert tz_resp.status_code == 422

        # Add two touching appointments (10:00-11:00 and 11:00-12:00) in reverse order
        for title, st, en in (
            ("Second", "2026-10-11T11:00", "2026-10-11T12:00"),
            ("First", "2026-10-11T10:00", "2026-10-11T11:00"),
        ):
            r = client.post(
                "/appointments/add",
                data={"_csrf": _csrf(client, "/schedule"), "title": title, "start_time": st, "end_time": en},
            )
            assert r.status_code == 302

        html = client.get("/schedule").get_data(as_text=True)
        assert html.index("First") < html.index("Second")

        # Overlapping appointment returns 409 with hidden confirmed_* values
        warn = client.post(
            "/appointments/add",
            data={
                "_csrf": _csrf(client, "/schedule"),
                "title": "Overlap",
                "start_time": "2026-10-11T10:30",
                "end_time": "2026-10-11T11:30",
            },
        )
        assert warn.status_code == 409
        warn_html = warn.get_data(as_text=True)
        assert 'name="confirmed_start_time" value="2026-10-11T10:30"' in warn_html
        assert 'name="confirmed_end_time" value="2026-10-11T11:30"' in warn_html

        # Changing time while submitting action=confirm MUST re-warn (409), NOT save blindly
        recheck = client.post(
            "/appointments/add",
            data={
                "_csrf": _csrf(client, "/schedule"),
                "title": "Overlap",
                "start_time": "2026-10-11T10:45",
                "end_time": "2026-10-11T11:45",
                "confirmed_start_time": "2026-10-11T10:30",
                "confirmed_end_time": "2026-10-11T11:30",
                "action": "confirm",
            },
        )
        assert recheck.status_code == 409
        assert "Overlap" not in client.get("/schedule").get_data(as_text=True)

        # Cancel discards overlap; exact confirm saves it
        assert client.post(
            "/appointments/add",
            data={"_csrf": _csrf(client, "/schedule"), "action": "cancel"},
        ).status_code == 302
        confirmed = client.post(
            "/appointments/add",
            data={
                "_csrf": _csrf(client, "/schedule"),
                "title": "Overlap",
                "start_time": "2026-10-11T10:30",
                "end_time": "2026-10-11T11:30",
                "confirmed_start_time": "2026-10-11T10:30",
                "confirmed_end_time": "2026-10-11T11:30",
                "action": "confirm",
            },
        )
        assert confirmed.status_code == 302

        # Edit and delete appointment
        appt_id = _query(db_path, "SELECT item_id FROM appointments WHERE title = 'Overlap'")[0]["item_id"]
        assert client.post(
            f"/appointments/{appt_id}/edit",
            data={
                "_csrf": _csrf(client, "/schedule"),
                "title": "Overlap Edited",
                "start_time": "2026-10-11T14:00",
                "end_time": "2026-10-11T15:00",
            },
        ).status_code == 302
        assert "Overlap Edited" in client.get("/schedule").get_data(as_text=True)
        assert client.post(
            f"/appointments/{appt_id}/delete",
            data={"_csrf": _csrf(client, "/schedule")},
        ).status_code == 302
        assert "Overlap Edited" not in client.get("/schedule").get_data(as_text=True)
    finally:
        store.close()


def test_tasks_and_goals_lifecycles(tmp_path: Path):
    """Core flows (AT-10..AT-15): task status transitions (incl. Done -> To do), goal progress & blank target."""
    db_path = tmp_path / "prod.db"
    app, store, _clock, _ctrls = _make_fast_app(db_path, datetime(2026, 10, 10, 9, 0))
    client = app.test_client()
    try:
        _register_and_login(client)

        # Task starts To do; edit preserves status; all 6 transitions incl. Done -> To do work
        assert client.post(
            "/tasks/add",
            data={
                "_csrf": _csrf(client, "/productivity"),
                "title": "Write report",
                "due_date": "2026-10-15",
                "priority": TaskPriority.HIGH.value,
            },
        ).status_code == 303
        task_id = _query(db_path, "SELECT task_id FROM tasks")[0]["task_id"]
        for status in (
            TaskStatus.IN_PROGRESS,
            TaskStatus.DONE,
            TaskStatus.TO_DO,
            TaskStatus.DONE,
            TaskStatus.IN_PROGRESS,
            TaskStatus.TO_DO,
        ):
            r = client.post(
                f"/tasks/{task_id}/status",
                data={"_csrf": _csrf(client, "/productivity"), "status": status.value},
            )
            assert r.status_code == 303
            db_status = _query(db_path, "SELECT status FROM tasks WHERE task_id = ?", (task_id,))[0]["status"]
            assert db_status == status.value

        client.post(
            f"/tasks/{task_id}/status",
            data={"_csrf": _csrf(client, "/productivity"), "status": TaskStatus.IN_PROGRESS.value},
        )
        client.post(
            f"/tasks/{task_id}/edit",
            data={
                "_csrf": _csrf(client, "/productivity"),
                "title": "Write final report",
                "due_date": "2026-10-16",
                "priority": TaskPriority.LOW.value,
            },
        )
        row = _query(db_path, "SELECT title, status FROM tasks WHERE task_id = ?", (task_id,))[0]
        assert (row["title"], row["status"]) == ("Write final report", TaskStatus.IN_PROGRESS.value)
        assert client.post(f"/tasks/{task_id}/delete", data={"_csrf": _csrf(client, "/productivity")}).status_code == 303

        # Goal with target date -> clear date -> invalid progress -> 80 -> 100 Completed -> 85 Active
        assert client.post(
            "/goals/add",
            data={
                "_csrf": _csrf(client, "/productivity?tab=goals"),
                "title": "Read 5 books",
                "target_date": "2026-12-31",
            },
        ).status_code == 303
        goal_id = _query(db_path, "SELECT goal_id FROM goals")[0]["goal_id"]
        assert client.post(
            f"/goals/{goal_id}/edit",
            data={"_csrf": _csrf(client, "/productivity?tab=goals"), "title": "Read 5 books", "target_date": ""},
        ).status_code == 303
        assert _query(db_path, "SELECT target_date FROM goals WHERE goal_id = ?", (goal_id,))[0]["target_date"] is None

        assert client.post(
            f"/goals/{goal_id}/progress",
            data={"_csrf": _csrf(client, "/productivity?tab=goals"), "progress": "105"},
        ).status_code == 422

        for prog, expected_label in ((80, "Active"), (100, "Completed"), (85, "Active")):
            assert client.post(
                f"/goals/{goal_id}/progress",
                data={"_csrf": _csrf(client, "/productivity?tab=goals"), "progress": str(prog)},
            ).status_code == 303
            goals_html = client.get("/productivity?tab=goals").get_data(as_text=True)
            assert expected_label in goals_html
    finally:
        store.close()


def test_events_and_reminder_delivery_lifecycle(tmp_path: Path):
    """Core flows (AT-16..AT-19): optional end time, save-time/poll/sign-in delivery once, reschedule reset, cascade delete."""
    db_path = tmp_path / "events.db"
    app, store, clock, _ctrls = _make_fast_app(db_path, datetime(2026, 10, 10, 9, 0))
    client = app.test_client()
    try:
        _register_and_login(client)

        # Save event starting in 30m with 1-hour reminder -> due immediately at save time
        r = client.post(
            "/events/add",
            data={
                "_csrf": _csrf(client, "/schedule"),
                "title": "Quick Sync",
                "start_time": "2026-10-10T09:30",
                "end_time": "",
                "reminder_option": ReminderOption.ONE_HOUR.value,
            },
        )
        assert r.status_code == 302
        follow_html = client.get("/schedule").get_data(as_text=True)
        assert '<div class="banner reminder">Reminder: &#39;Quick Sync&#39; starts at 2026-10-10 09:30.</div>' in follow_html
        assert client.get("/api/reminders/due").get_json()["reminders"] == []

        # Event 2: 24-hour reminder delivered once when clock advances
        assert client.post(
            "/events/add",
            data={
                "_csrf": _csrf(client, "/schedule"),
                "title": "SE Midterm",
                "start_time": "2026-10-12T10:00",
                "end_time": "2026-10-12T12:00",
                "reminder_option": ReminderOption.TWENTY_FOUR_HOURS.value,
            },
        ).status_code == 302
        ev_id = _query(db_path, "SELECT item_id FROM events WHERE title = 'SE Midterm'")[0]["item_id"]

        clock.set_now(datetime(2026, 10, 11, 10, 5))
        due = client.get("/api/reminders/due").get_json()["reminders"]
        assert len(due) == 1 and due[0]["title"] == "SE Midterm"
        assert client.get("/api/reminders/due").get_json()["reminders"] == []

        # Title-only edit preserves delivered=True
        assert client.post(
            f"/events/{ev_id}/edit",
            data={
                "_csrf": _csrf(client, "/schedule"),
                "title": "SE Midterm Hall 3",
                "start_time": "2026-10-12T10:00",
                "end_time": "2026-10-12T12:00",
                "reminder_option": ReminderOption.TWENTY_FOUR_HOURS.value,
            },
        ).status_code == 302
        assert _query(db_path, "SELECT delivered FROM reminders WHERE event_id = ?", (ev_id,))[0]["delivered"] == 1

        # Rescheduling resets delivered=False; delivers again on next poll when due
        assert client.post(
            f"/events/{ev_id}/edit",
            data={
                "_csrf": _csrf(client, "/schedule"),
                "title": "SE Midterm Hall 3",
                "start_time": "2026-10-13T10:00",
                "end_time": "2026-10-13T12:00",
                "reminder_option": ReminderOption.TWENTY_FOUR_HOURS.value,
            },
        ).status_code == 302
        assert _query(db_path, "SELECT delivered FROM reminders WHERE event_id = ?", (ev_id,))[0]["delivered"] == 0

        # Sign-out / clock advance / sign-in delivers pending reminder via dashboard check
        client.post("/logout", data={"_csrf": _csrf(client, "/schedule")})
        clock.set_now(datetime(2026, 10, 12, 10, 5))
        client.post(
            "/login",
            data={"_csrf": _csrf(client, "/login"), "email": "omar@uni.edu", "password": _VALID_PASS},
        )
        dash_html = client.get("/dashboard").get_data(as_text=True)
        assert '<div class="banner reminder">Reminder: &#39;SE Midterm Hall 3&#39; starts at 2026-10-13 10:00.</div>' in dash_html
        assert client.get("/api/reminders/due").get_json()["reminders"] == []

        # Deleting event cascades reminder row
        assert client.post(f"/events/{ev_id}/delete", data={"_csrf": _csrf(client, "/schedule")}).status_code == 302
        assert _query(db_path, "SELECT COUNT(*) FROM reminders WHERE event_id = ?", (ev_id,))[0][0] == 0
    finally:
        store.close()


def test_budgets_expenses_and_alert_transitions(tmp_path: Path):
    """Core flows (AT-20..AT-24): EGP-only, general+category coexistence, overlap rejection, alerts once/reset, keep expenses."""
    app, store, _clock, ctrls = _make_fast_app(tmp_path / "finance.db", datetime(2026, 10, 10, 9, 0))
    client = app.test_client()
    try:
        _register_and_login(client)
        session = ctrls["auth"].sign_in("omar@uni.edu", _VALID_PASS)[0]
        finance = ctrls["finance"]

        # General + category budgets coexist in EGP without any currency step
        gen, _ = finance.add_budget(session, "1000.00", date(2026, 10, 1), date(2026, 10, 31), 80, "")
        cat, _ = finance.add_budget(session, "1000.00", date(2026, 10, 1), date(2026, 10, 31), 80, "Food")

        # Overlapping same-category budget rejected (case-insensitive)
        with pytest.raises(ValidationError):
            finance.add_budget(session, "500.00", date(2026, 10, 15), date(2026, 11, 5), 80, "food")

        # Exact Decimal jump from 0 -> 750 (no alert) -> 1050 (simultaneous threshold + over-budget)
        exp1, alerts0 = finance.add_expense(session, "750.00", date(2026, 10, 5), "Food", "Groceries")
        assert alerts0 == []
        exp2, alerts_jump = finance.add_expense(session, "300.00", date(2026, 10, 6), "Food", "Dinner")
        types_for_cat = {a.alert_type for a in alerts_jump if a.budget_id == cat.budget_id}
        assert types_for_cat == {BudgetAlertType.THRESHOLD, BudgetAlertType.OVER_BUDGET}

        # Another expense does NOT re-trigger already fired flags
        _, alerts_repeat = finance.add_expense(session, "0.01", date(2026, 10, 7), "Food", "Mint")
        assert alerts_repeat == []
        assert finance.list_budgets(session)[0]["total_spent"] == Decimal("1050.01")

        # Dropping spending resets flags so crossing threshold again fires once
        finance.delete_expense(session, exp2.expense_id)
        reloaded = {row["budget"].budget_id: row["budget"] for row in finance.list_budgets(session)}
        assert not reloaded[cat.budget_id].threshold_alert_triggered
        assert not reloaded[cat.budget_id].over_budget_alert_triggered

        # Deleting budget keeps expenses intact
        finance.delete_budget(session, gen.budget_id)
        assert len(finance.list_expenses(session)) == 2
        assert "1,050" not in client.get("/finance").get_data(as_text=True)
        assert "EGP" in client.get("/finance").get_data(as_text=True)
        assert exp1.expense_id in {e.expense_id for e in finance.list_expenses(session)}
    finally:
        store.close()


def test_dashboard_overview_and_independent_filters(tmp_path: Path):
    """Core flows (AT-25..AT-26): 7-day/current-month overview, PRG 303, All dates default, 422 preservation, independent reset."""
    app, store, clock, ctrls = _make_fast_app(tmp_path / "dash.db", datetime(2026, 10, 10, 9, 0))
    client = app.test_client()
    try:
        _register_and_login(client)
        session = ctrls["auth"].sign_in("omar@uni.edu", _VALID_PASS)[0]
        ctrls["appointment"].add_appointment(
            session, "Today Appt", datetime(2026, 10, 10, 14, 0), datetime(2026, 10, 10, 15, 0)
        )
        ctrls["finance"].add_expense(session, "120.00", date(2026, 10, 5), "Transport", "Metro")
        ctrls["finance"].add_expense(session, "300.00", date(2026, 8, 15), "Books", "Old book")
        g_done = ctrls["task_goal"].add_goal(session, "Done Goal", date(2026, 10, 20))
        ctrls["task_goal"].update_goal_progress(session, g_done.goal_id, 100)
        ctrls["task_goal"].add_goal(session, "Active Goal", None)

        # Default dashboard overview shows current month (120.00 EGP) not August (300.00 EGP)
        html = client.get("/dashboard").get_data(as_text=True)
        assert "Today Appt" in html
        assert "120.00 EGP" in html
        assert "420.00 EGP" not in html

        # Financial All dates checked -> PRG 303 -> includes August (420.00 EGP)
        r = client.post(
            "/summaries/financial",
            data={"_csrf": _csrf(client, "/dashboard"), "financial_all_dates": "1", "financial_category": ""},
        )
        assert r.status_code == 303
        assert "420.00 EGP" in client.get("/dashboard").get_data(as_text=True)

        # Unchecking All dates with blank fields restores current month default (120.00 EGP)
        r = client.post(
            "/summaries/financial",
            data={"_csrf": _csrf(client, "/dashboard"), "financial_start_date": "", "financial_end_date": ""},
        )
        assert r.status_code == 303
        assert "120.00 EGP" in client.get("/dashboard").get_data(as_text=True)

        # Reversed activity dates return 422 and preserve submitted values
        bad = client.post(
            "/summaries/activity",
            data={
                "_csrf": _csrf(client, "/dashboard"),
                "activity_start_date": "2026-10-20",
                "activity_end_date": "2026-10-10",
            },
        )
        assert bad.status_code == 422
        bad_html = bad.get_data(as_text=True)
        assert 'value="2026-10-20"' in bad_html and 'value="2026-10-10"' in bad_html

        # Goal filter Completed hides Active Goal; resetting Goal filter keeps Financial filter
        r = client.post(
            "/summaries/goals",
            data={"_csrf": _csrf(client, "/dashboard"), "goal_filter": GoalFilter.COMPLETED.value},
        )
        assert r.status_code == 303
        r = client.post(
            "/summaries/financial",
            data={"_csrf": _csrf(client, "/dashboard"), "financial_all_dates": "1", "financial_category": "Books"},
        )
        assert r.status_code == 303
        assert client.post(
            "/summaries/goals",
            data={"_csrf": _csrf(client, "/dashboard"), "action": "clear"},
        ).status_code == 303
        dash_after = client.get("/dashboard").get_data(as_text=True)
        assert "300.00 EGP" in dash_after
        assert "Active Goal" in dash_after
    finally:
        store.close()


def test_persistence_reopen_and_nfr01_performance(tmp_path: Path):
    """NFR01, NFR03, NFR04: SQLite reopen integrity, flags persisted, 500-record dashboard < 2.0s."""
    db_path = tmp_path / "perf.db"
    start_now = datetime(2026, 10, 10, 9, 0)
    app, store, clock, ctrls = _make_fast_app(db_path, start_now)
    try:
        user = ctrls["auth"].register("Perf User", "perf@uni.edu", _VALID_PASS)
        session, _ = ctrls["auth"].sign_in("perf@uni.edu", _VALID_PASS)

        # Reminder + budget flags persisted across reopen
        ev, _ = ctrls["event"].add_event(
            session, "Launch Day", start_now + timedelta(minutes=30), None, ReminderOption.ONE_HOUR
        )
        ctrls["finance"].add_budget(session, "1000.00", date(2026, 10, 1), date(2026, 10, 31), 80, "")
        for i in range(125):
            day = date(2026, 10, 1 + (i % 10))
            ctrls["appointment"].add_appointment(
                session,
                f"Appt {i}",
                datetime(2026, 10, 1 + (i % 28), 8 + (i % 10), 0),
                datetime(2026, 10, 1 + (i % 28), 8 + (i % 10), 30),
                confirm_conflict=True,
            )
            ctrls["task_goal"].add_task(session, f"Task {i}", day, TaskPriority.MEDIUM)
            ctrls["task_goal"].add_goal(session, f"Goal {i}", day)
            ctrls["finance"].add_expense(session, "10.00", day, f"Cat{i % 5}", f"Item {i}")
    finally:
        store.close()

    # Reopen database and verify integrity + persisted state + NFR01 (< 2.0s)
    app2, store2, _clock2, ctrls2 = _make_fast_app(db_path, start_now)
    try:
        conn = sqlite3.connect(db_path)
        try:
            assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        finally:
            conn.close()

        session2, _ = ctrls2["auth"].sign_in("perf@uni.edu", _VALID_PASS)
        assert ctrls2["event"].get_event(session2, ev.item_id).reminder.delivered is True
        budget_row = ctrls2["finance"].list_budgets(session2)[0]["budget"]
        assert budget_row.threshold_alert_triggered is True
        assert budget_row.over_budget_alert_triggered is True

        client = app2.test_client()
        tok = _csrf(client, "/login")
        client.post("/login", data={"_csrf": tok, "email": "perf@uni.edu", "password": _VALID_PASS})

        t0 = time.perf_counter()
        assert client.get("/dashboard").status_code == 200
        assert client.post(
            "/summaries/financial",
            data={"_csrf": _csrf(client, "/dashboard"), "financial_all_dates": "1", "financial_category": "Cat2"},
        ).status_code == 303
        assert client.get("/dashboard").status_code == 200
        elapsed = time.perf_counter() - t0
        assert elapsed < 2.0, f"Dashboard load + filter took {elapsed:.3f}s (NFR01 limit: 2.0s)"
    finally:
        store2.close()
