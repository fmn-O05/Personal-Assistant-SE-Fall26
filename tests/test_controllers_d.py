from __future__ import annotations

import copy
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Optional

import pytest
from jinja2 import ChoiceLoader, DictLoader

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from clock import FakeClock
from controllers.appointment_controller import AppointmentController
from controllers.auth_controller import AuthController
from controllers.dashboard_controller import DashboardController
from controllers.event_controller import EventController
from interfaces import (
    FinanceRepository,
    ProductivityRepository,
    ScheduleRepository,
    UserRepository,
)
from models import (
    Appointment,
    AuthenticationError,
    AuthorizationError,
    Budget,
    ConflictError,
    Currency,
    DashboardSummary,
    Event,
    Expense,
    Goal,
    GoalFilter,
    NotFoundError,
    Reminder,
    ReminderOption,
    Role,
    Task,
    TaskPriority,
    TaskStatus,
    User,
    ValidationError,
    normalize_email,
)
from security import FastTestHasher
from views.web_app import create_app, end_user_session


class InMemoryStore(UserRepository, ScheduleRepository, ProductivityRepository, FinanceRepository):
    def __init__(self) -> None:
        self.users: dict[str, User] = {}
        self.appointments: dict[str, Appointment] = {}
        self.events: dict[str, Event] = {}
        self.reminders: dict[str, Reminder] = {}
        self.tasks: dict[str, Task] = {}
        self.goals: dict[str, Goal] = {}
        self.budgets: dict[str, Budget] = {}
        self.expenses: dict[str, Expense] = {}

    def get_by_id(self, user_id: str) -> Optional[User]:
        u = self.users.get(user_id)
        return copy.deepcopy(u) if u else None

    def get_by_email(self, email: str) -> Optional[User]:
        target = normalize_email(email)
        for u in self.users.values():
            if u.email == target:
                return copy.deepcopy(u)
        return None

    def save_user(self, user: User) -> None:
        self.users[user.user_id] = copy.deepcopy(user)

    def save_appointment(self, appointment: Appointment) -> None:
        self.appointments[appointment.item_id] = copy.deepcopy(appointment)

    def get_appointment(self, item_id: str) -> Optional[Appointment]:
        a = self.appointments.get(item_id)
        return copy.deepcopy(a) if a else None

    def list_appointments_by_owner(self, owner_id: str) -> list[Appointment]:
        return sorted(
            [copy.deepcopy(a) for a in self.appointments.values() if a.owner_id == owner_id],
            key=lambda x: x.start_time,
        )

    def delete_appointment(self, item_id: str) -> None:
        self.appointments.pop(item_id, None)

    def save_event(self, event: Event) -> None:
        self.events[event.item_id] = copy.deepcopy(event)
        if event.reminder is not None:
            self.reminders[event.item_id] = copy.deepcopy(event.reminder)
        else:
            self.reminders.pop(event.item_id, None)

    def get_event(self, item_id: str) -> Optional[Event]:
        ev = self.events.get(item_id)
        if ev is None:
            return None
        cloned = copy.deepcopy(ev)
        rem = self.reminders.get(item_id)
        if rem is not None:
            cloned._reminder = copy.deepcopy(rem)
        else:
            cloned._reminder = None
        return cloned

    def list_events_by_owner(self, owner_id: str) -> list[Event]:
        res = []
        for item_id, ev in self.events.items():
            if ev.owner_id == owner_id:
                loaded = self.get_event(item_id)
                if loaded is not None:
                    res.append(loaded)
        return sorted(res, key=lambda x: x.start_time)

    def delete_event(self, item_id: str) -> None:
        self.events.pop(item_id, None)
        self.reminders.pop(item_id, None)

    def save_reminder(self, reminder: Reminder) -> None:
        self.reminders[reminder.event_id] = copy.deepcopy(reminder)

    def delete_reminder_for_event(self, event_id: str) -> None:
        self.reminders.pop(event_id, None)

    def save_task(self, task: Task) -> None:
        self.tasks[task.task_id] = copy.deepcopy(task)

    def get_task(self, task_id: str) -> Optional[Task]:
        t = self.tasks.get(task_id)
        return copy.deepcopy(t) if t else None

    def list_tasks_by_owner(self, owner_id: str) -> list[Task]:
        return sorted(
            [copy.deepcopy(t) for t in self.tasks.values() if t.owner_id == owner_id],
            key=lambda x: x.due_date,
        )

    def delete_task(self, task_id: str) -> None:
        self.tasks.pop(task_id, None)

    def save_goal(self, goal: Goal) -> None:
        self.goals[goal.goal_id] = copy.deepcopy(goal)

    def get_goal(self, goal_id: str) -> Optional[Goal]:
        g = self.goals.get(goal_id)
        return copy.deepcopy(g) if g else None

    def list_goals_by_owner(self, owner_id: str) -> list[Goal]:
        return [copy.deepcopy(g) for g in self.goals.values() if g.owner_id == owner_id]

    def delete_goal(self, goal_id: str) -> None:
        self.goals.pop(goal_id, None)

    def save_budget(self, budget: Budget) -> None:
        self.budgets[budget.budget_id] = copy.deepcopy(budget)

    def get_budget(self, budget_id: str) -> Optional[Budget]:
        b = self.budgets.get(budget_id)
        return copy.deepcopy(b) if b else None

    def list_budgets_by_owner(self, owner_id: str) -> list[Budget]:
        return [copy.deepcopy(b) for b in self.budgets.values() if b.owner_id == owner_id]

    def delete_budget(self, budget_id: str) -> None:
        self.budgets.pop(budget_id, None)

    def save_expense(self, expense: Expense) -> None:
        self.expenses[expense.expense_id] = copy.deepcopy(expense)

    def get_expense(self, expense_id: str) -> Optional[Expense]:
        e = self.expenses.get(expense_id)
        return copy.deepcopy(e) if e else None

    def list_expenses_by_owner(self, owner_id: str) -> list[Expense]:
        return sorted(
            [copy.deepcopy(e) for e in self.expenses.values() if e.owner_id == owner_id],
            key=lambda x: x.date,
        )

    def delete_expense(self, expense_id: str) -> None:
        self.expenses.pop(expense_id, None)

    def has_financial_records(self, owner_id: str) -> bool:
        return any(b.owner_id == owner_id for b in self.budgets.values()) or any(
            e.owner_id == owner_id for e in self.expenses.values()
        )


def _setup(now: Optional[datetime] = None):
    store = InMemoryStore()
    clock = FakeClock(now or datetime(2026, 12, 16, 10, 0))
    hasher = FastTestHasher()
    auth = AuthController(store, store, hasher, clock)
    appt = AppointmentController(store)
    event = EventController(store, clock)
    dash = DashboardController(store, store, store, clock)
    return store, clock, auth, appt, event, dash


def test_auth_controller_register_signin_profile_currency_password():
    store, _, auth, _, _, _ = _setup()

    user = auth.register("Ali", " Ali@Uni.Edu ", "Password@1")
    assert user.email == "ali@uni.edu"
    assert user.role is None and user.phone is None

    # AT-01 duplicate email + weak password reports both field errors together
    with pytest.raises(ValidationError) as exc_info:
        auth.register("Ali 2", "ali@uni.edu", "weak")
    assert {"email", "password"} <= set(exc_info.value.field_errors.keys())

    # Blank name or invalid role still preserves duplicate email check
    with pytest.raises(ValidationError) as exc_info:
        auth.register("   ", "ALI@UNI.EDU", "weak")
    assert {"full_name", "email", "password"} <= set(exc_info.value.field_errors.keys())

    with pytest.raises(ValidationError) as exc_info:
        auth.register("Ali 2", "ali@uni.edu", "weak", role="Admin")
    assert {"role", "email", "password"} <= set(exc_info.value.field_errors.keys())

    # AT-02 wrong password raises generic AuthenticationError
    with pytest.raises(AuthenticationError):
        auth.sign_in("ali@uni.edu", "Wrong@1")

    # sign_in returns (Session, User)
    session, signed_user = auth.sign_in("ALI@uni.edu", "Password@1")
    assert session.is_active() is True
    assert signed_user.user_id == user.user_id

    # AT-05 edit profile & clear optional fields
    auth.update_profile(session, "Ali Hassan", role=Role.STUDENT, phone="010123")
    updated = auth.update_profile(session, "Ali Hassan", role=None, phone="  ")
    assert updated.role is None and updated.phone is None

    # AT-06 currency lock once expense exists
    auth.set_currency(session, Currency.EGP)
    store.save_expense(Expense("x1", user.user_id, "25", date(2026, 12, 16), "Food"))
    with pytest.raises(ValidationError) as exc_info:
        auth.set_currency(session, Currency.USD)
    assert "currency" in exc_info.value.field_errors

    # AT-07 password change requires valid current and strong new password
    with pytest.raises(ValidationError) as exc_info:
        auth.change_password(session, "Wrong@1", "weak")
    assert {"current_password", "new_password"} <= set(exc_info.value.field_errors.keys())

    auth.change_password(session, "Password@1", "NewPass@2")
    with pytest.raises(AuthenticationError):
        auth.sign_in("ali@uni.edu", "Password@1")
    new_session, _ = auth.sign_in("ali@uni.edu", "NewPass@2")
    assert new_session.is_active() is True

    # AT-03 sign out closes session immediately
    auth.sign_out(new_session)
    assert new_session.is_active() is False


def test_appointment_controller_crud_conflicts_and_isolation():
    _, _, auth, appt_ctrl, _, _ = _setup()
    auth.register("User A", "a@uni.edu", "Password@1")
    auth.register("User B", "b@uni.edu", "Password@1")
    sess_a, _ = auth.sign_in("a@uni.edu", "Password@1")
    sess_b, _ = auth.sign_in("b@uni.edu", "Password@1")

    # AT-09 reversed range rejected
    with pytest.raises(ValidationError) as exc_info:
        appt_ctrl.add_appointment(
            sess_a, "Bad", datetime(2026, 12, 16, 12, 0), datetime(2026, 12, 16, 11, 0)
        )
    assert "end_time" in exc_info.value.field_errors

    # AT-10 sorted order + AT-13 touching allowed
    a_late = appt_ctrl.add_appointment(
        sess_a, "Afternoon", datetime(2026, 12, 16, 14, 0), datetime(2026, 12, 16, 15, 0)
    )
    a_early = appt_ctrl.add_appointment(
        sess_a, "Morning", datetime(2026, 12, 16, 10, 0), datetime(2026, 12, 16, 11, 0)
    )
    a_touch = appt_ctrl.add_appointment(
        sess_a, "Touching", datetime(2026, 12, 16, 11, 0), datetime(2026, 12, 16, 12, 0)
    )
    assert [a.item_id for a in appt_ctrl.list_appointments(sess_a)] == [
        a_early.item_id,
        a_touch.item_id,
        a_late.item_id,
    ]

    # Overlap raises ConflictError without saving until confirmed
    with pytest.raises(ConflictError) as conflict_exc:
        appt_ctrl.add_appointment(
            sess_a, "Clash", datetime(2026, 12, 16, 10, 30), datetime(2026, 12, 16, 11, 30)
        )
    assert len(conflict_exc.value.conflicts) == 2

    saved_clash = appt_ctrl.add_appointment(
        sess_a,
        "Clash",
        datetime(2026, 12, 16, 10, 30),
        datetime(2026, 12, 16, 11, 30),
        confirm_conflict=True,
    )
    assert saved_clash.title == "Clash"

    # AT-11 failed/cancelled edit keeps original unchanged
    with pytest.raises(ConflictError):
        appt_ctrl.edit_appointment(
            sess_a,
            a_late.item_id,
            "Moved",
            datetime(2026, 12, 16, 10, 15),
            datetime(2026, 12, 16, 10, 45),
        )
    unchanged = appt_ctrl.get_appointment(sess_a, a_late.item_id)
    assert unchanged.title == "Afternoon" and unchanged.start_time == datetime(2026, 12, 16, 14, 0)

    # FR06 title-only edit does not trigger conflict even when overlapping
    renamed = appt_ctrl.edit_appointment(
        sess_a, a_early.item_id, "Morning Updated", a_early.start_time, a_early.end_time
    )
    assert renamed.title == "Morning Updated"

    # AT-08 cross-account and missing checks
    with pytest.raises(AuthorizationError):
        appt_ctrl.get_appointment(sess_b, a_early.item_id)
    with pytest.raises(NotFoundError):
        appt_ctrl.get_appointment(sess_a, "missing-id")

    appt_ctrl.delete_appointment(sess_a, saved_clash.item_id)
    with pytest.raises(NotFoundError):
        appt_ctrl.get_appointment(sess_a, saved_clash.item_id)


def test_event_controller_lifecycle_and_due_reminders():
    store, clock, auth, _, event_ctrl, _ = _setup(datetime(2026, 12, 16, 14, 15))
    auth.register("User A", "a@uni.edu", "Password@1")
    sess_a, _ = auth.sign_in("a@uni.edu", "Password@1")

    # AT-24 optional end_time + AT-28 due immediately upon save
    ev, due = event_ctrl.add_event(
        sess_a,
        "Tech Talk",
        datetime(2026, 12, 16, 15, 0),
        reminder_option=ReminderOption.ONE_HOUR,
    )
    assert due is not None and due.item_id == ev.item_id
    assert ev.reminder is not None and ev.reminder.delivered is True
    assert store.get_event(ev.item_id).reminder.delivered is True

    # AT-26 title-only edit keeps delivered=True
    ev_title, due2 = event_ctrl.edit_event(
        sess_a,
        ev.item_id,
        "Tech Talk v2",
        ev.start_time,
        datetime(2026, 12, 16, 17, 0),
        reminder_option=ReminderOption.ONE_HOUR,
    )
    assert due2 is None
    assert ev_title.reminder is not None and ev_title.reminder.delivered is True

    # AT-29 overdue reminder while signed out delivered once at next check
    future_ev, future_due = event_ctrl.add_event(
        sess_a,
        "Evening Event",
        datetime(2026, 12, 16, 19, 0),
        reminder_option=ReminderOption.ONE_HOUR,
    )
    assert future_due is None
    auth.sign_out(sess_a)

    clock.set_now(datetime(2026, 12, 16, 18, 30))
    sess_a2, _ = auth.sign_in("a@uni.edu", "Password@1")
    due_list = event_ctrl.check_due_reminders(sess_a2)
    assert [e.item_id for e in due_list] == [future_ev.item_id]
    assert event_ctrl.check_due_reminders(sess_a2) == []

    # AT-27 deleting event deletes reminder
    event_ctrl.delete_event(sess_a2, future_ev.item_id)
    assert store.reminders.get(future_ev.item_id) is None

    # Simultaneous blank title + invalid reminder_option reported together (and edit stays atomic)
    with pytest.raises(ValidationError) as exc_info:
        event_ctrl.add_event(
            sess_a2, "   ", datetime(2026, 12, 16, 20, 0), reminder_option="5 minutes"
        )
    assert {"title", "option"} <= set(exc_info.value.field_errors.keys())

    with pytest.raises(ValidationError) as exc_info:
        event_ctrl.edit_event(
            sess_a2,
            ev.item_id,
            "   ",
            datetime(2026, 12, 16, 20, 0),
            reminder_option="5 minutes",
        )
    assert {"title", "option"} <= set(exc_info.value.field_errors.keys())
    assert event_ctrl.get_event(sess_a2, ev.item_id).title == "Tech Talk v2"


def test_dashboard_controller_overview_and_three_summaries():
    now = datetime(2026, 12, 16, 11, 0)
    store, _, auth, appt_ctrl, event_ctrl, dash_ctrl = _setup(now)
    auth.register("User A", "a@uni.edu", "Password@1")
    sess_a, user_a = auth.sign_in("a@uni.edu", "Password@1")
    uid = user_a.user_id

    # Already-started appointment (excluded from dashboard, included in today's activity summary)
    appt_ctrl.add_appointment(
        sess_a, "Morning", datetime(2026, 12, 16, 9, 0), datetime(2026, 12, 16, 10, 0)
    )
    # Upcoming within 7-day window
    appt_ctrl.add_appointment(
        sess_a, "Afternoon", datetime(2026, 12, 18, 14, 0), datetime(2026, 12, 18, 15, 0)
    )
    # Day +7 excluded from 7-day dashboard window
    event_ctrl.add_event(sess_a, "Next Week", datetime(2026, 12, 23, 9, 0))
    event_ctrl.add_event(sess_a, "Tomorrow Event", datetime(2026, 12, 17, 16, 0))

    store.save_task(Task("t1", uid, "Pending Task", date(2026, 12, 19), TaskPriority.HIGH))
    store.save_task(
        Task("t2", uid, "Done Task", date(2026, 12, 17), TaskPriority.LOW, TaskStatus.DONE)
    )
    store.save_goal(Goal("g1", uid, "Active Goal", progress=40))
    store.save_goal(Goal("g2", uid, "Completed Goal", progress=100))

    store.save_budget(Budget("b1", uid, "1000", date(2026, 12, 1), date(2026, 12, 31), 80, "Food"))
    store.save_expense(Expense("x1", uid, "250.50", date(2026, 12, 10), " food "))
    store.save_expense(Expense("x2", uid, "100", date(2026, 11, 15), "Food"))

    overview = dash_ctrl.get_dashboard(sess_a)
    assert [a.title for a in overview["upcoming_appointments"]] == ["Afternoon"]
    assert [e.title for e in overview["upcoming_events"]] == ["Tomorrow Event"]
    assert [t.title for t in overview["pending_tasks"]] == ["Pending Task"]
    assert [g.title for g in overview["active_goals"]] == ["Active Goal"]
    assert len(overview["current_budgets"]) == 1
    assert overview["current_budgets"][0]["total_spent"] == Decimal("250.50")
    assert overview["current_budgets"][0]["remaining"] == Decimal("749.50")

    # AT-41 Activity Summary returns appointments, events, AND tasks
    summary = DashboardSummary(uid, now.date())
    act = dash_ctrl.get_activity_summary(sess_a, summary)
    assert [a.title for a in act["appointments"]] == ["Morning", "Afternoon"]
    assert [e.title for e in act["events"]] == ["Tomorrow Event"]
    assert [t.title for t in act["tasks"]] == ["Done Task", "Pending Task"]

    # AT-42 Financial Summary with all_dates + category
    dash_ctrl.update_financial_filter(sess_a, summary, all_dates=True, category=" FOOD ")
    fin = dash_ctrl.get_financial_summary(sess_a, summary)
    assert len(fin["expenses"]) == 2
    assert fin["total"] == Decimal("350.50")

    # AT-43 Goal Summary Active / Completed / All
    assert [g.title for g in dash_ctrl.get_goal_summary(sess_a, summary)["goals"]] == [
        "Active Goal"
    ]
    dash_ctrl.update_goal_filter(sess_a, summary, GoalFilter.COMPLETED)
    assert [g.title for g in dash_ctrl.get_goal_summary(sess_a, summary)["goals"]] == [
        "Completed Goal"
    ]
    dash_ctrl.update_goal_filter(sess_a, summary, GoalFilter.ALL)
    assert len(dash_ctrl.get_goal_summary(sess_a, summary)["goals"]) == 2

    # AT-44 Clear financial only leaves Goal filter unchanged
    dash_ctrl.clear_financial_filter(sess_a, summary)
    assert summary.financial_all_dates is False
    assert summary.goal_filter == GoalFilter.ALL


def test_flask_web_app_dashboard_and_schedule_routes():
    now = datetime(2026, 12, 16, 14, 15)
    store, clock, auth, appt_ctrl, event_ctrl, dash_ctrl = _setup(now)
    controllers = {
        "auth": auth,
        "appointment": appt_ctrl,
        "event": event_ctrl,
        "dashboard": dash_ctrl,
    }
    app = create_app(controllers, clock, secret_key="test-secret")
    app.config["TESTING"] = True

    # Fallback base.html only when Mohamed Alaa's PR #8 hasn't merged yet
    if not (PROJECT_ROOT / "views" / "templates" / "base.html").exists():
        app.jinja_loader = ChoiceLoader(
            [
                app.jinja_loader,
                DictLoader(
                    {
                        "base.html": (
                            "<!doctype html><html><body>"
                            "{% for c, m in get_flashed_messages(with_categories=true) %}"
                            "<div class='banner {{ c }}'>{{ m }}</div>{% endfor %}"
                            "{% block content %}{% endblock %}</body></html>"
                        )
                    }
                ),
            ]
        )

    client = app.test_client()

    # Logged-out /api/reminders/due returns 200 with empty list
    resp = client.get("/api/reminders/due")
    assert resp.status_code == 200
    assert resp.get_json() == {"reminders": []}

    auth.register("Ali", "ali@uni.edu", "Password@1")
    auth.register("Other", "other@uni.edu", "Password@1")
    sess_ali, _ = auth.sign_in("ali@uni.edu", "Password@1")
    sess_other, _ = auth.sign_in("other@uni.edu", "Password@1")
    other_appt = appt_ctrl.add_appointment(
        sess_other, "Secret", datetime(2026, 12, 16, 16, 0), datetime(2026, 12, 16, 17, 0)
    )

    # Seed browser cookie session for Ali
    with client.session_transaction() as flask_sess:
        flask_sess["session_id"] = sess_ali.session_id
    app.extensions["assistant"]["session_store"][sess_ali.session_id] = (
        sess_ali,
        DashboardSummary(sess_ali.user_id, clock.today()),
    )

    # Due event reminder shows once via /api/reminders/due
    event_ctrl.add_event(
        sess_ali,
        "Evening Seminar",
        datetime(2026, 12, 16, 16, 0),
        reminder_option=ReminderOption.NONE,
    )
    due_ev, _ = event_ctrl.add_event(
        sess_ali,
        "Quiz Soon",
        datetime(2026, 12, 16, 15, 0),
        reminder_option=ReminderOption.ONE_HOUR,
    )
    assert due_ev.reminder.delivered is True

    # Add an overdue undelivered reminder to simulate missed alert
    missed = Event("ev-missed", sess_ali.user_id, "Lab Check", datetime(2026, 12, 16, 15, 0))
    missed.set_reminder(ReminderOption.ONE_HOUR)
    store.save_event(missed)

    r_api = client.get("/api/reminders/due")
    assert r_api.status_code == 200
    assert r_api.get_json()["reminders"] == [
        {"event_id": "ev-missed", "title": "Lab Check", "start_time": "2026-12-16 15:00"}
    ]
    assert client.get("/api/reminders/due").get_json() == {"reminders": []}

    # GET /schedule delivers due reminder AND renders its status as Delivered (not Scheduled)
    sched_due = Event(
        "ev-sched-due", sess_ali.user_id, "Due On Load", datetime(2026, 12, 16, 15, 0)
    )
    sched_due.set_reminder(ReminderOption.ONE_HOUR)
    store.save_event(sched_due)
    r_sched = client.get("/schedule")
    assert r_sched.status_code == 200
    assert b"Reminder: &#39;Due On Load&#39;" in r_sched.data or b"Due On Load" in r_sched.data
    assert b"(Delivered)" in r_sched.data
    assert b"(Scheduled)" not in r_sched.data

    # Blank title + reversed range returns both field errors together (NFR06)
    r_multi = client.post(
        "/appointments/add",
        data={"title": "   ", "start_time": "2026-12-16T12:00", "end_time": "2026-12-16T11:00"},
    )
    assert r_multi.status_code == 422
    assert b"Title cannot be blank." in r_multi.data
    assert b"End time must be after start time." in r_multi.data

    # Appointment conflict flow: 409 warning -> confirm saves
    client.post(
        "/appointments/add",
        data={"title": "Base", "start_time": "2026-12-16T10:00", "end_time": "2026-12-16T11:00"},
    )
    r_conflict = client.post(
        "/appointments/add",
        data={"title": "Overlap", "start_time": "2026-12-16T10:30", "end_time": "2026-12-16T11:30"},
    )
    assert r_conflict.status_code == 409
    assert len(appt_ctrl.list_appointments(sess_ali)) == 1

    r_confirm = client.post(
        "/appointments/add",
        data={
            "title": "Overlap",
            "start_time": "2026-12-16T10:30",
            "end_time": "2026-12-16T11:30",
            "action": "confirm",
        },
        follow_redirects=True,
    )
    assert r_confirm.status_code == 200
    assert len(appt_ctrl.list_appointments(sess_ali)) == 2

    # Cross-account access returns generic denial (no existence leak)
    r_cross = client.post(f"/appointments/{other_appt.item_id}/delete", follow_redirects=True)
    assert b"Access denied." in r_cross.data

    # Dashboard renders user currency and clears/preserves filters via DashboardController
    auth.set_currency(sess_ali, Currency.EGP)
    store.save_expense(Expense("exp-1", sess_ali.user_id, "50.00", date(2026, 12, 16), "Food"))
    r_dash = client.get("/dashboard")
    assert r_dash.status_code == 200
    assert b"50.00 EGP" in r_dash.data

    client.post(
        "/summaries/activity",
        data={"activity_start_date": "2026-12-01", "activity_end_date": "2026-12-07"},
    )
    r_bad = client.post(
        "/summaries/activity",
        data={"activity_start_date": "2026-12-10", "activity_end_date": "2026-12-05"},
    )
    assert r_bad.status_code == 422
    saved_summary = app.extensions["assistant"]["session_store"][sess_ali.session_id][1]
    assert saved_summary.activity_start_date == date(2026, 12, 1)
    assert saved_summary.activity_end_date == date(2026, 12, 7)

    r_clear = client.post("/summaries/activity", data={"action": "clear"})
    assert r_clear.status_code == 200
    assert saved_summary.activity_start_date == date(2026, 12, 16)
    assert saved_summary.activity_end_date == date(2026, 12, 22)

    # Signing out via end_user_session clears session store
    with app.test_request_context():
        from flask import session as flask_session

        flask_session["session_id"] = sess_ali.session_id
        end_user_session()
        assert sess_ali.session_id not in app.extensions["assistant"]["session_store"]
