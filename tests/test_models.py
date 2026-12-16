from __future__ import annotations

import sqlite3
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from clock import FakeClock, SystemClock
from controllers.base_controller import BaseController
from models import (
    Appointment,
    AuthorizationError,
    Budget,
    BudgetAlertType,
    Currency,
    DashboardSummary,
    Event,
    Expense,
    Goal,
    GoalFilter,
    NotFoundError,
    Person,
    Reminder,
    ReminderOption,
    Role,
    ScheduleItem,
    Session,
    Task,
    TaskPriority,
    TaskStatus,
    User,
    ValidationError,
    parse_money,
    validate_email,
    validate_password_strength,
)
from security import FastTestHasher, Pbkdf2PasswordHasher


def test_email_and_password_validation_rules():
    assert validate_email("  Ali@Uni.EDU ") == "ali@uni.edu"

    for bad in [
        "",
        "   ",
        "ali",
        "ali@uni",
        "ali@@uni.edu",
        "ali @uni.edu",
        "@uni.edu",
        "ali@.edu",
    ]:
        with pytest.raises(ValidationError) as exc_info:
            validate_email(bad)
        assert "email" in exc_info.value.field_errors

    validate_password_strength("Password@1")
    for weak in ["short@1", "password@1", "Password@", "Password1", "Password?1"]:
        with pytest.raises(ValidationError) as exc_info:
            validate_password_strength(weak)
        assert "password" in exc_info.value.field_errors


def test_user_inheritance_encapsulation_and_multi_field_errors():
    with pytest.raises(ValidationError) as exc_info:
        User(
            user_id="u1",
            full_name="   ",
            email="bad-email",
            password_hash="h",
            password_salt="s",
            role="Admin",
            currency="EUR",
        )
    errors = exc_info.value.field_errors
    assert {"full_name", "email", "role", "currency"} <= set(errors.keys())

    hasher = FastTestHasher()
    h1, s1 = hasher.hash_password("Password@1")
    h2, s2 = hasher.hash_password("Password@1")
    assert h1 != h2
    assert s1 != s2

    user = User("u1", "Ali Hassan", " Ali@Uni.Edu ", h1, s1)
    assert isinstance(user, Person)
    assert user.email == "ali@uni.edu"
    assert user.verify_password("Password@1", hasher) is True
    assert user.verify_password("Wrong@1", hasher) is False
    assert h1 not in repr(user) and s1 not in repr(user)
    assert "password_hash" not in user.to_profile_dict()
    assert user.credentials_for_storage() == (h1, s1)

    user.update_profile("Ali Omar", role="Student", phone="01012345678")
    assert user.role == Role.STUDENT
    assert user.phone == "01012345678"

    # Optional fields can be cleared cleanly (AT-05)
    user.update_profile("Ali Omar", role="", phone="   ")
    assert user.role is None
    assert user.phone is None

    # Failed profile update leaves previous valid state untouched
    with pytest.raises(ValidationError):
        user.update_profile("", role="Student", phone="0100")
    assert user.full_name == "Ali Omar"
    assert user.role is None
    assert user.phone is None


def test_pbkdf2_hasher_salts_and_verifies():
    hasher = Pbkdf2PasswordHasher(iterations=10_000)
    h1, s1 = hasher.hash_password("Secret@9")
    h2, s2 = hasher.hash_password("Secret@9")
    assert h1 != h2 and s1 != s2
    assert hasher.verify("Secret@9", h1, s1) is True
    assert hasher.verify("Other@9", h1, s1) is False


def test_session_and_base_controller_authorization():
    now = datetime(2026, 12, 16, 10, 0)
    session = Session("s1", "user-a", now)
    assert BaseController.require_active_session(session) is session
    assert BaseController.require_owner(session, "user-a") is session

    with pytest.raises(AuthorizationError):
        BaseController.require_owner(session, "user-b")

    session.close()
    assert session.is_active() is False
    assert session.authorize_owner("user-a") is False
    with pytest.raises(AuthorizationError):
        BaseController.require_active_session(session)
    with pytest.raises(AuthorizationError):
        BaseController.require_active_session(None)

    assert str(NotFoundError()) == "Record not found."


def test_schedule_abstraction_polymorphism_and_appointment_overlap():
    with pytest.raises(TypeError):
        ScheduleItem("x", "u1", "Abstract", datetime(2026, 12, 16, 9, 0))

    a1 = Appointment(
        "a1",
        "u1",
        "Lab",
        datetime(2026, 12, 16, 10, 0),
        datetime(2026, 12, 16, 11, 0),
    )
    a_touching = Appointment(
        "a2",
        "u1",
        "Lecture",
        datetime(2026, 12, 16, 11, 0),
        datetime(2026, 12, 16, 12, 0),
    )
    a_overlap = Appointment(
        "a3",
        "u1",
        "Meeting",
        datetime(2026, 12, 16, 10, 30),
        datetime(2026, 12, 16, 11, 30),
    )
    a_other_user = Appointment(
        "a4",
        "u2",
        "Other User Meeting",
        datetime(2026, 12, 16, 10, 30),
        datetime(2026, 12, 16, 11, 30),
    )
    ev_no_end = Event("e1", "u1", "Tech Talk", datetime(2026, 12, 16, 15, 0))

    assert a1.validate_time_range() is True
    assert ev_no_end.validate_time_range() is True
    assert a1.overlaps_with(a_touching) is False
    assert a1.overlaps_with(a_overlap) is True
    assert a1.overlaps_with(a_other_user) is False
    assert a1.overlaps_with(a1) is False

    # Title-only edit does not trigger time_changed (FR06)
    assert a1.edit_details("Physics Lab", a1.start_time, a1.end_time) is False
    assert a1.edit_details("Physics Lab", a1.start_time, datetime(2026, 12, 16, 11, 30)) is True

    # Reversed range errors attach to end_time (AT-09)
    with pytest.raises(ValidationError) as exc_info:
        Appointment(
            "bad", "u1", "Invalid", datetime(2026, 12, 16, 12, 0), datetime(2026, 12, 16, 11, 0)
        )
    assert "end_time" in exc_info.value.field_errors

    # Polymorphic 7-day window check (A10 excludes already-started items)
    now = datetime(2026, 12, 16, 12, 0)
    window_end = datetime(2026, 12, 23, 0, 0)
    items: list[ScheduleItem] = [a1, a_touching, ev_no_end]
    upcoming = [item.item_id for item in items if item.is_upcoming(now, window_end)]
    assert upcoming == ["e1"]


def test_event_and_reminder_lifecycle():
    start = datetime(2026, 12, 16, 15, 0)
    event = Event("e1", "u1", "Demo", start)
    rem = event.set_reminder(ReminderOption.ONE_HOUR, reminder_id="r1")
    assert rem is not None
    assert rem.scheduled_time == datetime(2026, 12, 16, 14, 0)
    assert rem.is_due(datetime(2026, 12, 16, 13, 59)) is False
    assert rem.is_due(datetime(2026, 12, 16, 14, 15)) is True

    rem.mark_delivered()
    assert rem.is_due(datetime(2026, 12, 16, 14, 20)) is False

    # Title-only and end-time-only edits preserve delivery state (AT-26)
    assert event.edit_details("Final Demo", start, datetime(2026, 12, 16, 16, 30)) is False
    assert event.reminder is rem
    assert event.reminder.delivered is True
    assert event.set_reminder(ReminderOption.ONE_HOUR) is rem
    assert rem.delivered is True

    # Changing start_time resets reminder schedule (AT-26)
    new_start = datetime(2026, 12, 17, 15, 0)
    assert event.edit_details("Final Demo", new_start, None) is True
    assert rem.delivered is False
    assert rem.scheduled_time == datetime(2026, 12, 17, 14, 0)

    # Setting none cancels reminder
    assert event.set_reminder(ReminderOption.NONE) is None
    assert event.reminder is None
    assert rem.option == ReminderOption.NONE
    assert rem.scheduled_time is None

    # Whitespace reminder_id falls back cleanly to generated ID
    rem_auto = event.set_reminder(ReminderOption.ONE_HOUR, reminder_id="   ")
    assert rem_auto is not None and len(rem_auto.reminder_id) > 0

    # Invalid reminder type or mismatched event_id rejected in Event.__init__
    with pytest.raises(ValidationError) as exc_info:
        Event("e2", "u1", "Bad", start, reminder="invalid")
    assert "reminder" in exc_info.value.field_errors

    wrong_rem = Reminder("rx", "other-event", ReminderOption.ONE_HOUR, start)
    with pytest.raises(ValidationError) as exc_info:
        Event("e2", "u1", "Bad", start, reminder=wrong_rem)
    assert "reminder" in exc_info.value.field_errors

    none_rem = Reminder("r0", "e2", ReminderOption.NONE)
    ev_norm = Event("e2", "u1", "No Reminder", start, reminder=none_rem)
    assert ev_norm.reminder is None


def test_task_free_transitions_and_edit_preservation():
    with pytest.raises(ValidationError) as exc_info:
        Task("t1", "u1", "Report", datetime(2026, 12, 20, 10, 0), TaskPriority.HIGH)
    assert "due_date" in exc_info.value.field_errors

    task = Task("t1", "u1", "Submit Report", date(2026, 12, 5), TaskPriority.MEDIUM)
    assert task.status == TaskStatus.TO_DO
    assert task.is_pending() is True

    task.update_status(TaskStatus.IN_PROGRESS)
    task.edit_details("Updated Report", date(2026, 12, 6), TaskPriority.HIGH)
    assert task.status == TaskStatus.IN_PROGRESS  # FR07.3 / AT-16

    # All direct transitions including Done -> To do (A04 / AT-18)
    task.update_status(TaskStatus.DONE)
    assert task.is_pending() is False
    task.update_status(TaskStatus.TO_DO)
    assert task.status == TaskStatus.TO_DO
    task.update_status(TaskStatus.DONE)
    task.update_status(TaskStatus.IN_PROGRESS)
    assert task.status == TaskStatus.IN_PROGRESS


def test_goal_validation_and_derived_completion():
    goal = Goal("g1", "u1", "Read 5 Books")
    assert goal.progress == 0
    assert goal.is_active() is True
    assert goal.is_completed() is False

    for bad in [True, False, -1, 101, 50.5, "80"]:
        with pytest.raises(ValidationError) as exc_info:
            goal.update_progress(bad)
        assert "progress" in exc_info.value.field_errors

    assert goal.update_progress(100) is True
    assert goal.is_completed() is True
    assert goal.is_active() is False

    assert goal.update_progress(85) is False  # AT-23
    assert goal.is_active() is True

    goal.edit_details("Read 6 Books", date(2026, 12, 31))
    assert goal.target_date == date(2026, 12, 31)
    goal.edit_details("Read 6 Books", None)  # AT-21 clear target_date
    assert goal.target_date is None


def test_parse_money_and_decimal_roundtrip():
    assert parse_money("50.25") == Decimal("50.25")
    assert parse_money(100) == Decimal("100")

    # Scientific notation Decimal round-trips cleanly through SQLite TEXT format (no '1E+3')
    val = parse_money(Decimal("1E+3"))
    assert val == Decimal("1000")
    formatted = format(val, "f")
    assert formatted == "1000"
    assert parse_money(formatted) == Decimal("1000")

    for bad in [
        True,
        False,
        10.5,
        0,
        -5,
        "0",
        "10.999",
        "10.000",
        "1E+3",
        "١٠٠",
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
        Decimal("10.999"),
    ]:
        with pytest.raises(ValidationError) as exc_info:
            parse_money(bad)
        assert "amount" in exc_info.value.field_errors


def test_budget_overlap_and_exact_alert_transitions():
    b_food = Budget("b1", "u1", "1000", date(2026, 11, 1), date(2026, 11, 30), 80, "Food")
    b_general = Budget("b2", "u1", "2000", date(2026, 11, 1), date(2026, 11, 30), 80, "   ")
    b_food_overlap = Budget("b3", "u1", "500", date(2026, 11, 15), date(2026, 12, 15), 80, " food ")

    b_other_user = Budget("b4", "u2", "500", date(2026, 11, 1), date(2026, 11, 30), 80, "Food")

    assert b_food.overlaps_with(b_general) is False
    assert b_food.overlaps_with(b_food_overlap) is True  # AT-30 inclusive + normalized category
    assert b_food.overlaps_with(b_other_user) is False
    assert b_food.overlaps_with(b_food) is False

    with pytest.raises(ValidationError) as exc_info:
        b_food.is_current(datetime(2026, 11, 15, 10, 0))
    assert "today" in exc_info.value.field_errors

    expenses = [
        Expense("x1", "u1", "750", date(2026, 11, 10), "  FOOD "),
        Expense("x2", "u1", "300", date(2026, 11, 30), "food"),
    ]
    alerts = b_food.evaluate_alerts(expenses)
    assert [a.alert_type for a in alerts] == [
        BudgetAlertType.THRESHOLD,
        BudgetAlertType.OVER_BUDGET,
    ]
    assert b_food.calculate_total(expenses) == Decimal("1050")
    assert b_food.get_remaining(expenses) == Decimal("-50")  # AT-38

    # Re-evaluating without crossing produces no duplicate alerts (AT-39)
    assert b_food.evaluate_alerts(expenses) == []

    # Dropping back below threshold resets flags so later crossing triggers again (A09)
    reduced = [Expense("x1", "u1", "750", date(2026, 11, 10), "Food")]
    assert b_food.evaluate_alerts(reduced) == []
    assert b_food.threshold_alert_triggered is False
    assert b_food.over_budget_alert_triggered is False

    # Future expense rejected when today is provided (AT-34)
    with pytest.raises(ValidationError) as exc_info:
        Expense("x3", "u1", "10.999", date(2026, 12, 17), "", today=date(2026, 12, 16))
    assert {"amount", "date", "category"} <= set(exc_info.value.field_errors.keys())

    # Passing datetime instead of pure date as today raises ValidationError cleanly
    with pytest.raises(ValidationError) as exc_info:
        Expense("x4", "u1", "20", date(2026, 12, 16), "Food", today=datetime(2026, 12, 16, 9, 0))
    assert "today" in exc_info.value.field_errors

    exp_ok = Expense("x4", "u1", "20", date(2026, 12, 16), "Food")
    with pytest.raises(ValidationError) as exc_info:
        exp_ok.edit_details("25", date(2026, 12, 16), "Food", today=datetime(2026, 12, 16, 9, 0))
    assert "today" in exc_info.value.field_errors


def test_dashboard_summary_filters_and_reset_isolation():
    today = date(2026, 12, 16)
    summary = DashboardSummary("u1", today)
    assert summary.activity_start_date == date(2026, 12, 16)
    assert summary.activity_end_date == date(2026, 12, 22)
    assert summary.financial_start_date == date(2026, 12, 1)
    assert summary.financial_end_date == date(2026, 12, 31)
    assert summary.goal_filter == GoalFilter.ACTIVE

    summary.set_activity_filter(date(2026, 12, 1), date(2026, 12, 7))
    with pytest.raises(ValidationError) as exc_info:
        summary.set_activity_filter(date(2026, 12, 10), date(2026, 12, 5))
    assert "end_date" in exc_info.value.field_errors
    # Previous valid filter remains intact (AT-41)
    assert summary.activity_start_date == date(2026, 12, 1)
    assert summary.activity_end_date == date(2026, 12, 7)

    summary.set_financial_filter(all_dates=True, category=" food ")
    summary.set_goal_filter(GoalFilter.COMPLETED)
    summary.clear_financial(today)  # AT-44
    assert summary.financial_all_dates is False
    assert summary.financial_start_date == date(2026, 12, 1)
    assert summary.financial_end_date == date(2026, 12, 31)
    assert summary.financial_category == ""
    assert summary.goal_filter == GoalFilter.COMPLETED

    # Read-only properties protect filter encapsulation
    with pytest.raises(AttributeError):
        summary.activity_end_date = date(1999, 1, 1)
    with pytest.raises(AttributeError):
        summary.goal_filter = GoalFilter.ALL


def test_fake_clock_and_system_clock():
    fake = FakeClock(datetime(2026, 12, 16, 14, 0))
    assert fake.today() == date(2026, 12, 16)
    assert fake.advance(minutes=15) == datetime(2026, 12, 16, 14, 15)
    fake.set_now(datetime(2026, 12, 17, 8, 0))
    assert fake.today() == date(2026, 12, 17)

    sys_clock = SystemClock()
    assert isinstance(sys_clock.now(), datetime)
    assert isinstance(sys_clock.today(), date)


def test_schema_sql_cascade_and_decimal_storage():
    schema_text = (PROJECT_ROOT / "schema.sql").read_text(encoding="utf-8")
    conn = sqlite3.connect(":memory:")
    try:
        conn.executescript(schema_text)
        conn.execute(
            "INSERT INTO users (user_id, full_name, email, phone, password_hash, password_salt, role, currency) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("u1", "Ali", "ali@uni.edu", None, "hash1", "salt1", "Student", "EGP"),
        )
        # Case-insensitive email uniqueness enforced in users table
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO users (user_id, full_name, email, phone, password_hash, password_salt, role, currency) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                ("u2", "Ali 2", "ALI@UNI.EDU", None, "hash2", "salt2", None, None),
            )

        conn.execute(
            "INSERT INTO events (item_id, owner_id, title, start_time, end_time) VALUES (?, ?, ?, ?, ?)",
            ("e1", "u1", "Talk", "2026-12-16T15:00:00", None),
        )
        # 'none' reminder option is rejected at DB level (canceled reminders delete their row)
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO reminders (reminder_id, event_id, option, scheduled_time, delivered) "
                "VALUES (?, ?, ?, ?, ?)",
                ("r0", "e1", "none", None, 0),
            )
        conn.execute(
            "INSERT INTO reminders (reminder_id, event_id, option, scheduled_time, delivered) "
            "VALUES (?, ?, ?, ?, ?)",
            ("r1", "e1", "1 hour", "2026-12-16T14:00:00", 0),
        )
        # Deleting event cascades to its reminder (AT-27)
        conn.execute("DELETE FROM events WHERE item_id = ?", ("e1",))
        rem_count = conn.execute("SELECT COUNT(*) FROM reminders").fetchone()[0]
        assert rem_count == 0

        # Invalid CHECK constraint rejected
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO tasks (task_id, owner_id, title, due_date, priority, status) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                ("t1", "u1", "Bad", "2026-12-16", "High", "InvalidStatus"),
            )

        # Decimal round-trip stored via format(val, "f")
        amount = parse_money(Decimal("1E+3"))
        conn.execute(
            "INSERT INTO expenses (expense_id, owner_id, amount, date, category, description) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            ("x1", "u1", format(amount, "f"), "2026-12-16", "Food", ""),
        )
        stored_amt = conn.execute(
            "SELECT amount FROM expenses WHERE expense_id = ?", ("x1",)
        ).fetchone()[0]
        assert parse_money(stored_amt) == Decimal("1000")
    finally:
        conn.close()


def test_no_flask_or_sqlite_imports_in_core_architecture():
    target_files = (
        list((PROJECT_ROOT / "models").glob("*.py"))
        + list((PROJECT_ROOT / "controllers").glob("*.py"))
        + [
            PROJECT_ROOT / "interfaces.py",
            PROJECT_ROOT / "security.py",
            PROJECT_ROOT / "clock.py",
        ]
    )
    forbidden_prefixes = ("import flask", "from flask", "import sqlite3", "from sqlite3")
    for path in target_files:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            assert not line.startswith(forbidden_prefixes), f"{path} has forbidden import: {line}"
