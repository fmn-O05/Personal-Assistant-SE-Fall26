from __future__ import annotations

import sqlite3
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from clock import FakeClock
from controllers import (
    AppointmentController,
    AuthController,
    DashboardController,
    EventController,
    FinanceController,
    TaskGoalController,
)
from models import (
    Appointment,
    AuthenticationError,
    AuthorizationError,
    BudgetAlertType,
    ConflictError,
    Currency,
    DashboardSummary,
    Event,
    GoalFilter,
    NotFoundError,
    Role,
    Session,
    TaskStatus,
    User,
    ValidationError,
)
from persistence import SQLiteStore
from security import FastTestHasher

NOW = datetime(2026, 12, 16, 9)
TODAY = NOW.date()
FIRST = date(2026, 12, 1)
LAST = date(2026, 12, 31)
PASSWORD = "Sample123!"
THRESHOLD = BudgetAlertType.THRESHOLD
OVER = BudgetAlertType.OVER_BUDGET


def _account(store, uid="alice", currency="EGP"):
    hashed, salt = FastTestHasher().hash_password(PASSWORD)
    store.save_user(User(uid, uid.title(), f"{uid}@example.test", hashed, salt, currency=currency))
    return Session(f"session-{uid}", uid, NOW)


@pytest.fixture
def store():
    db = SQLiteStore(":memory:")
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def clock():
    return FakeClock(NOW)


@pytest.fixture
def owner(store):
    return _account(store)


@pytest.fixture
def work(store):
    return TaskGoalController(store)


@pytest.fixture
def finance(store, clock):
    return FinanceController(store, store, clock)


@pytest.fixture
def auth(store, clock):
    return AuthController(store, store, FastTestHasher(), clock)


@pytest.fixture
def appointments(store):
    return AppointmentController(store)


@pytest.fixture
def events(store, clock):
    return EventController(store, clock)


@pytest.fixture
def dashboard(store, clock):
    return DashboardController(store, store, store, clock)


def test_at05_profile_update_preserves_children_and_credentials(store, owner, work, finance):
    user = store.get_by_email("  ALICE@EXAMPLE.TEST ")
    user.update_profile("Alice", Role.STUDENT, "123")
    store.save_user(user)
    task = work.add_task(owner, "Review", TODAY, "Medium")
    item, _ = finance.add_expense(owner, "4.50", TODAY, "Bus")
    user.update_profile("Alice New", None, None)
    store.save_user(user)
    loaded = store.get_by_id(owner.user_id)
    assert loaded.full_name == "Alice New" and loaded.phone is loaded.role is None
    assert loaded.verify_password(PASSWORD, FastTestHasher())
    assert store.get_task(task.task_id).title == "Review"
    assert store.get_expense(item.expense_id).amount == Decimal("4.50")


def test_at06_currency_lock_predicate_checks_either_table(store, finance, owner):
    assert not store.has_financial_records(owner.user_id)
    expense, _ = finance.add_expense(owner, 5, TODAY, "Food")
    assert store.has_financial_records(owner.user_id)
    finance.delete_expense(owner, expense.expense_id)
    assert not store.has_financial_records(owner.user_id)
    budget, _ = finance.add_budget(owner, 100, FIRST, LAST, 75)
    assert store.has_financial_records(owner.user_id)
    finance.delete_budget(owner, budget.budget_id)
    assert not store.has_financial_records(owner.user_id)


def test_a07_currency_required_before_any_financial_write(store, finance):
    session = _account(store, currency=None)
    with pytest.raises(ValidationError) as exc:
        finance.add_budget(session, 100, FIRST, LAST, 80)
    assert "currency" in exc.value.field_errors
    with pytest.raises(ValidationError, match="currency"):
        finance.add_expense(session, 1, TODAY, "Food")
    assert not store.has_financial_records(session.user_id)


def test_at08_other_user_cannot_change_records(store, work, finance, owner):
    other = _account(store, "bob")
    task = work.add_task(owner, "Revision", TODAY, "High")
    goal = work.add_goal(owner, "Pass")
    budget, _ = finance.add_budget(owner, 100, FIRST, LAST, 80)
    expense, _ = finance.add_expense(owner, 15, TODAY, "Bus")

    with pytest.raises(AuthorizationError):
        work.edit_task(other, task.task_id, "Changed", TODAY, "Low")
    with pytest.raises(AuthorizationError):
        work.delete_goal(other, goal.goal_id)
    with pytest.raises(AuthorizationError):
        finance.delete_budget(other, budget.budget_id)
    with pytest.raises(AuthorizationError):
        finance.edit_expense(other, expense.expense_id, 1, TODAY, "Food")

    assert work.list_tasks(other) == []
    assert finance.list_budgets(other) == []
    assert store.get_task(task.task_id).title == "Revision"
    assert store.get_goal(goal.goal_id).title == "Pass"
    assert store.get_budget(budget.budget_id).amount == 100
    assert store.get_expense(expense.expense_id).amount == 15


def test_active_session_precedes_lookup_and_missing_records_fail(owner, work, finance):
    for operation in (
        work.delete_goal,
        work.delete_task,
        finance.delete_expense,
        finance.delete_budget,
    ):
        with pytest.raises(NotFoundError, match="Record not found"):
            operation(owner, "missing")
        with pytest.raises(AuthorizationError, match="sign in"):
            operation(None, "missing")
    owner.close()
    for listing in (work.list_tasks, work.list_goals, finance.list_budgets, finance.list_expenses):
        with pytest.raises(AuthorizationError):
            listing(owner)


def test_at16_task_edit_preserves_status_and_list_is_sorted(store, work, owner):
    task = work.add_task(owner, "Later", TODAY, "Medium")
    work.add_task(owner, "First", FIRST, "Low")
    work.update_task_status(owner, task.task_id, "In progress")
    work.edit_task(owner, task.task_id, "Revised", LAST, "High")
    assert [t.title for t in work.list_tasks(owner)] == ["First", "Revised"]
    assert store.get_task(task.task_id).status == TaskStatus.IN_PROGRESS
    work.delete_task(owner, task.task_id)
    assert store.get_task(task.task_id) is None


def test_at18_all_six_direct_transitions_persist(store, work, owner):
    task = work.add_task(owner, "Revision", TODAY, "High")
    for status in ("Done", "To do", "In progress", "Done", "In progress", "To do"):
        work.update_task_status(owner, task.task_id, status)
        assert store.get_task(task.task_id).status.value == status


def test_at21_remove_target_date_preserves_progress(store, work, owner):
    goal = work.add_goal(owner, "Learn", LAST)
    work.update_goal_progress(owner, goal.goal_id, 60)
    work.edit_goal(owner, goal.goal_id, "Practise", target_date=None)
    saved = store.get_goal(goal.goal_id)
    assert saved.target_date is None and saved.progress == 60
    assert saved.title == "Practise"
    work.delete_goal(owner, goal.goal_id)
    assert work.list_goals(owner) == []


def test_at23_complete_reopen_and_reject_invalid_progress(store, work, owner):
    goal = work.add_goal(owner, "Practise")
    work.update_goal_progress(owner, goal.goal_id, 100)
    assert store.get_goal(goal.goal_id).is_completed()
    work.update_goal_progress(owner, goal.goal_id, 85)
    assert store.get_goal(goal.goal_id).is_active()
    for value in (101, -1, False, 0.5):
        with pytest.raises(ValidationError):
            work.update_goal_progress(owner, goal.goal_id, value)
    assert store.get_goal(goal.goal_id).progress == 85


def test_at26_at27_event_and_reminder(store, owner):
    event = Event("e1", owner.user_id, "Meeting", NOW)
    event.set_reminder("1 hour", "r1")
    store.save_event(event)

    reminder = store.get_event("e1").reminder
    reminder.mark_delivered()
    store.save_reminder(reminder)

    event = store.get_event("e1")
    event.edit_details("New title", NOW)
    store.save_event(event)
    assert store.list_events_by_owner(owner.user_id)[0].reminder.delivered

    store.delete_event("e1")
    assert store.get_event("e1") is None

    # Reusing r1 checks that deleting the event also removed its reminder.
    second = Event("e2", owner.user_id, "Workshop", NOW)
    second.set_reminder("24 hours", "r1")
    store.save_event(second)
    second.cancel_reminder()
    store.save_event(second)
    assert store.get_event("e2").reminder is None


def test_event_and_reminder_roll_back_together_on_collision(store, owner):
    first = Event("first", owner.user_id, "First", NOW)
    first.set_reminder("1 hour", "duplicate")
    store.save_event(first)
    second = Event("second", owner.user_id, "Second", NOW)
    second.set_reminder("24 hours", "duplicate")
    with pytest.raises(sqlite3.IntegrityError):
        store.save_event(second)
    assert store.get_event("second") is None
    assert store.get_event("first").reminder.option.value == "1 hour"


def test_at30_inclusive_boundary_and_category_normalization(finance, owner):
    mid = date(2026, 12, 15)
    finance.add_budget(owner, 100, FIRST, mid, 80, "Food")
    with pytest.raises(ValidationError, match="Overlapping"):
        finance.add_budget(owner, 200, mid, LAST, 90, " food ")
    finance.add_budget(owner, 200, mid + timedelta(days=1), LAST, 90, "FOOD")
    assert len(finance.list_budgets(owner)) == 2


def test_at32_expand_self_and_reject_overlap_without_overwriting(store, finance, owner):
    budget, _ = finance.add_budget(owner, 100, FIRST, FIRST, 80)
    finance.edit_budget(owner, budget.budget_id, 120, FIRST, TODAY, 75)
    finance.add_budget(owner, 100, LAST, LAST, 80)
    with pytest.raises(ValidationError):
        finance.edit_budget(owner, budget.budget_id, 1, FIRST, LAST, 50)
    saved = store.get_budget(budget.budget_id)
    assert saved.end_date == TODAY and saved.amount == 120 and saved.threshold_percent == 75


def test_at33_deleting_budget_keeps_expenses(store, finance, owner):
    budget, _ = finance.add_budget(owner, 100, FIRST, LAST, 80)
    expense, _ = finance.add_expense(owner, 110, TODAY, "Coffee")
    finance.delete_budget(owner, budget.budget_id)
    assert finance.list_budgets(owner) == []
    assert store.get_expense(expense.expense_id).amount == 110


def test_at34_invalid_amount_future_date_and_blank_category_together(finance, owner, clock):
    with pytest.raises(ValidationError) as exc:
        finance.add_expense(owner, "2.345", TODAY + timedelta(days=1), " ")
    assert set(exc.value.field_errors) == {"amount", "date", "category"}
    assert finance.list_expenses(owner) == []
    clock.advance(days=1)
    item, _ = finance.add_expense(owner, "2.34", TODAY + timedelta(days=1), "Books")
    assert item.date == clock.today()


def test_at36_move_expense_recomputes_both_periods_and_categories(store, finance, owner):
    past, _ = finance.add_budget(owner, 100, date(2026, 11, 1), date(2026, 11, 30), 80, "Food")
    new, _ = finance.add_budget(owner, 200, FIRST, LAST, 50, "Books")
    item, _ = finance.add_expense(owner, 110, date(2026, 11, 3), "Food")
    assert store.get_budget(past.budget_id).over_budget_alert_triggered
    _, alerts = finance.edit_expense(owner, item.expense_id, 110, TODAY, "books")
    assert [(a.budget_id, a.alert_type) for a in alerts] == [(new.budget_id, THRESHOLD)]
    old = store.get_budget(past.budget_id)
    assert not old.over_budget_alert_triggered and not old.threshold_alert_triggered
    assert [entry["total_spent"] for entry in finance.list_budgets(owner)] == [0, 110]


def test_at38_general_and_specific_totals_are_independent_and_exact(finance, owner):
    finance.add_budget(owner, "100.00", FIRST, LAST, 85)
    finance.add_budget(owner, "50.00", FIRST, LAST, 75, "Food")
    finance.add_expense(owner, "0.10", TODAY, " FOOD ")
    finance.add_expense(owner, "0.20", FIRST, "Books")
    totals = {r["budget"].category: r for r in finance.list_budgets(owner)}
    assert totals[""]["total_spent"] == Decimal("0.30")
    assert totals["Food"]["total_spent"] == Decimal("0.10")
    assert totals["Food"]["remaining"] == Decimal("49.90")
    assert [x.date for x in finance.list_expenses(owner)] == [FIRST, TODAY]


def test_at39_both_alerts_once_then_reset_and_rearm(store, finance, owner):
    budget, _ = finance.add_budget(owner, 1000, FIRST, LAST, 80, "Food")
    _, alerts = finance.add_expense(owner, 750, TODAY, "Food")
    assert alerts == []
    extra, alerts = finance.add_expense(owner, 300, TODAY, "Food")
    assert [a.alert_type for a in alerts] == [THRESHOLD, OVER]
    assert finance.list_budgets(owner)[0]["remaining"] == -50
    _, duplicate = finance.edit_expense(owner, extra.expense_id, 301, TODAY, "Food")
    assert duplicate == []
    finance.delete_expense(owner, extra.expense_id)
    restored = store.get_budget(budget.budget_id)
    assert not restored.threshold_alert_triggered and not restored.over_budget_alert_triggered
    _, alerts = finance.add_expense(owner, 300, TODAY, "Food")
    assert [a.alert_type for a in alerts] == [THRESHOLD, OVER]


def test_at39_exact_limits_and_preexisting_expenses(finance, owner):
    item, _ = finance.add_expense(owner, 80, TODAY, "Food")
    budget, alerts = finance.add_budget(owner, 100, FIRST, LAST, 80)
    assert [a.alert_type for a in alerts] == [THRESHOLD]
    _, alerts = finance.edit_expense(owner, item.expense_id, 100, TODAY, "Food")
    assert alerts == []
    _, alerts = finance.edit_budget(owner, budget.budget_id, 99, FIRST, LAST, 80)
    assert [a.alert_type for a in alerts] == [OVER]


def test_nfr04_1_reopen_database(tmp_path, clock):
    path = tmp_path / "app.db"
    store = SQLiteStore(path)
    try:
        owner = _account(store)
        work = TaskGoalController(store)
        finance = FinanceController(store, store, clock)
        task = work.add_task(owner, "Study", TODAY, "High")
        goal = work.add_goal(owner, "Read")
        budget, _ = finance.add_budget(owner, 1000, FIRST, LAST, 80)
        expense, _ = finance.add_expense(owner, "1000.01", TODAY, "Food")
        store.save_appointment(
            Appointment("a1", owner.user_id, "Demo", NOW, NOW + timedelta(hours=1))
        )
        event = Event("e1", owner.user_id, "Meeting", NOW)
        event.set_reminder("1 hour").mark_delivered()
        store.save_event(event)
    finally:
        store.close()

    store = SQLiteStore(path)
    try:
        assert store.get_by_id(owner.user_id).verify_password(PASSWORD, FastTestHasher())
        assert store.get_task(task.task_id).priority.value == "High"
        assert store.get_goal(goal.goal_id).title == "Read"
        assert store.get_appointment("a1").title == "Demo"
        assert store.get_event("e1").reminder.delivered
        assert store.get_expense(expense.expense_id).amount == Decimal("1000.01")
        saved = store.get_budget(budget.budget_id)
        assert saved.threshold_alert_triggered and saved.over_budget_alert_triggered
    finally:
        store.close()


def test_at01_registration_duplicate_and_weak_password(auth, store):
    user = auth.register("New Student", "Name@example.test", PASSWORD)
    assert store.get_by_email("name@example.test").user_id == user.user_id
    with pytest.raises(ValidationError) as exc:
        auth.register("New Student", "NAME@EXAMPLE.TEST", "weak")
    assert {"email", "password"} <= set(exc.value.field_errors)


def test_at02_at03_generic_login_error_and_logout(auth, owner):
    email = "alice@example.test"
    for address in (email, "missing@example.test", "invalid"):
        with pytest.raises(AuthenticationError) as exc:
            auth.sign_in(address, "invalid")
        assert str(exc.value) == "Invalid email or password."
    session, user = auth.sign_in(email, PASSWORD)
    assert session.is_active() and user.user_id == owner.user_id
    auth.sign_out(session)
    assert not session.is_active()
    with pytest.raises(AuthorizationError):
        auth.get_profile(session)


def test_at05_profile_clears_optional_fields_through_auth(auth, owner, store):
    auth.update_profile(owner, "First", role="Student", phone="123")
    auth.update_profile(owner, "Second", role=None, phone=None)
    profile = store.get_by_id(owner.user_id)
    assert profile.full_name == "Second" and profile.phone is profile.role is None


def test_at06_currency_locked_by_expense_alone(auth, owner, finance, store):
    assert auth.set_currency(owner, "USD").currency == Currency.USD
    finance.add_expense(owner, 5, TODAY, "Travel")
    with pytest.raises(ValidationError, match="currency"):
        auth.set_currency(owner, "EGP")
    assert store.get_by_id(owner.user_id).currency == Currency.USD


def test_at07_password_validation_and_replacement(auth, owner):
    with pytest.raises(ValidationError) as exc:
        auth.change_password(owner, "incorrect", "weak")
    assert {"current_password", "new_password"} <= set(exc.value.field_errors)
    auth.change_password(owner, PASSWORD, "NewPass456!")
    with pytest.raises(AuthenticationError):
        auth.sign_in("alice@example.test", PASSWORD)
    session, _ = auth.sign_in("alice@example.test", "NewPass456!")
    assert session.user_id == owner.user_id


def test_at08_at13_touch_overlap_confirm_and_cancel(appointments, store, owner):
    t10 = NOW.replace(hour=10)
    t11, t12 = t10 + timedelta(hours=1), t10 + timedelta(hours=2)
    start, end = t10 + timedelta(minutes=30), t11 + timedelta(minutes=30)
    first = appointments.add_appointment(owner, "First", t10, t11)
    appointments.add_appointment(owner, "Second", t11, t12)
    with pytest.raises(ConflictError):
        appointments.add_appointment(owner, "Middle", start, end)
    assert len(appointments.list_appointments(owner)) == 2
    mid = appointments.add_appointment(owner, "Middle", start, end, confirm_conflict=True)
    appointments.edit_appointment(owner, mid.item_id, "Renamed", start, end)
    with pytest.raises(ConflictError):
        appointments.edit_appointment(owner, first.item_id, "Move", start, end)
    assert store.get_appointment(first.item_id).start_time == t10
    other = _account(store, "bob")
    with pytest.raises(AuthorizationError):
        appointments.delete_appointment(other, first.item_id)
    assert store.get_appointment(first.item_id).title == "First"


def test_at26_at27_at28_immediate_reminder_and_title_edit(events, owner, store):
    start = NOW + timedelta(minutes=30)
    item, due = events.add_event(owner, "Soon", start, reminder_option="1 hour")
    assert due.item_id == item.item_id and store.get_event(item.item_id).reminder.delivered
    edited, duplicate = events.edit_event(
        owner,
        item.item_id,
        "Updated",
        start,
        start + timedelta(hours=1),
        "1 hour",
    )
    assert duplicate is None and edited.reminder.delivered
    events.delete_event(owner, item.item_id)
    assert store.get_event(item.item_id) is None


def test_at28_at29_due_after_clock_advance_not_repeated_on_new_session(events, owner, store, clock):
    item, due = events.add_event(owner, "Later", NOW + timedelta(hours=2), reminder_option="1 hour")
    assert due is None and events.check_due_reminders(owner) == []
    clock.advance(hours=3)
    assert [e.item_id for e in events.check_due_reminders(owner)] == [item.item_id]
    assert store.get_event(item.item_id).reminder.delivered
    owner.close()
    other_session = Session("new-session", owner.user_id, clock.now())
    assert events.check_due_reminders(other_session) == []


def test_at41_at42_activity_range_and_exact_financial_filters(
    dashboard, owner, store, work, finance
):
    summary = DashboardSummary(owner.user_id, TODAY)
    summary.set_activity_filter(FIRST, TODAY)
    with pytest.raises(ValidationError):
        summary.set_activity_filter(LAST, FIRST)
    assert (summary.activity_start_date, summary.activity_end_date) == (FIRST, TODAY)
    store.save_appointment(Appointment("a", owner.user_id, "Meet", NOW, NOW + timedelta(hours=1)))
    store.save_event(Event("e", owner.user_id, "Event", NOW.replace(day=1)))
    work.add_task(owner, "Included", TODAY, "Low")
    work.add_task(owner, "Later", LAST, "High")
    result = dashboard.get_activity_summary(owner, summary)
    assert [a.title for a in result["appointments"]] == ["Meet"]
    assert [e.title for e in result["events"]] == ["Event"]
    assert [t.title for t in result["tasks"]] == ["Included"]
    finance.add_expense(owner, "0.20", TODAY, "food")
    finance.add_expense(owner, "0.10", FIRST, "Food")
    finance.add_expense(owner, 35, TODAY, "Bus")
    summary.set_financial_filter(FIRST, TODAY, category=" FOOD ")
    filtered = dashboard.get_financial_summary(owner, summary)
    assert filtered["total"] == Decimal("0.30")
    assert [e.date for e in filtered["expenses"]] == [FIRST, TODAY]
    summary.set_financial_filter(all_dates=True, category="Books")
    assert dashboard.get_financial_summary(owner, summary) == {"expenses": [], "total": Decimal(0)}


def test_at43_at44_goal_filter_and_independent_clear(dashboard, owner, work):
    summary = DashboardSummary(owner.user_id, TODAY)
    summary.set_activity_filter(FIRST, TODAY)
    summary.set_financial_filter(all_dates=True, category="Food")
    work.add_goal(owner, "Active")
    done = work.add_goal(owner, "Complete")
    work.update_goal_progress(owner, done.goal_id, 100)
    for selection, expected in (
        (GoalFilter.ALL, {"Active", "Complete"}),
        (GoalFilter.ACTIVE, {"Active"}),
        (GoalFilter.COMPLETED, {"Complete"}),
    ):
        summary.set_goal_filter(selection)
        result = dashboard.get_goal_summary(owner, summary)
        assert {g.title for g in result["goals"]} == expected
    summary.clear_financial(TODAY)
    assert (summary.financial_start_date, summary.financial_end_date) == (FIRST, LAST)
    assert not summary.financial_all_dates and summary.financial_category == ""
    assert summary.goal_filter == GoalFilter.COMPLETED
    assert (summary.activity_start_date, summary.activity_end_date) == (FIRST, TODAY)
