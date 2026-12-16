from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Optional

from interfaces import (
    FinanceRepository,
    ProductivityRepository,
    ScheduleRepository,
    UserRepository,
)
from models import (
    Appointment,
    Budget,
    Event,
    Expense,
    Goal,
    Reminder,
    ReminderOption,
    Task,
    User,
    normalize_email,
)


def _timestamp(value: Optional[datetime]) -> Optional[str]:
    return value.isoformat(timespec="seconds") if value is not None else None


def _user(row: sqlite3.Row) -> User:
    return User(
        row["user_id"],
        row["full_name"],
        row["email"],
        row["password_hash"],
        row["password_salt"],
        role=row["role"],
        phone=row["phone"],
        currency=row["currency"],
    )


def _appointment(row: sqlite3.Row) -> Appointment:
    return Appointment(
        row["item_id"],
        row["owner_id"],
        row["title"],
        datetime.fromisoformat(row["start_time"]),
        datetime.fromisoformat(row["end_time"]),
    )


_EVENT_SELECT = """
    SELECT e.*, r.reminder_id, r.option, r.scheduled_time, r.delivered
    FROM events AS e LEFT JOIN reminders AS r ON r.event_id = e.item_id
"""


def _event(row: sqlite3.Row) -> Event:
    start = datetime.fromisoformat(row["start_time"])
    end = datetime.fromisoformat(row["end_time"]) if row["end_time"] else None
    reminder = None
    if row["reminder_id"] is not None:
        scheduled = row["scheduled_time"]
        reminder = Reminder(
            row["reminder_id"],
            row["item_id"],
            row["option"],
            event_start=start,
            scheduled_time=datetime.fromisoformat(scheduled) if scheduled else None,
            delivered=bool(row["delivered"]),
        )
    return Event(row["item_id"], row["owner_id"], row["title"], start, end, reminder)


def _task(row: sqlite3.Row) -> Task:
    return Task(
        row["task_id"],
        row["owner_id"],
        row["title"],
        date.fromisoformat(row["due_date"]),
        row["priority"],
        row["status"],
    )


def _goal(row: sqlite3.Row) -> Goal:
    target = date.fromisoformat(row["target_date"]) if row["target_date"] else None
    return Goal(row["goal_id"], row["owner_id"], row["title"], target, row["progress"])


def _budget(row: sqlite3.Row) -> Budget:
    return Budget(
        row["budget_id"],
        row["owner_id"],
        Decimal(row["amount"]),
        date.fromisoformat(row["start_date"]),
        date.fromisoformat(row["end_date"]),
        row["threshold_percent"],
        row["category"],
        threshold_alert_triggered=bool(row["threshold_alert_triggered"]),
        over_budget_alert_triggered=bool(row["over_budget_alert_triggered"]),
    )


def _expense(row: sqlite3.Row) -> Expense:
    return Expense(
        row["expense_id"],
        row["owner_id"],
        Decimal(row["amount"]),
        date.fromisoformat(row["date"]),
        row["category"],
        row["description"],
    )


class SQLiteStore(UserRepository, ScheduleRepository, ProductivityRepository, FinanceRepository):
    def __init__(
        self,
        db_path: str | Path = "data/assistant.db",
        schema_path: Optional[str | Path] = None,
    ) -> None:
        self._path = str(db_path)
        self._memory_db = None
        self._active_db = None
        self._lock = threading.RLock()

        if schema_path is None:
            schema_path = Path(__file__).resolve().parent.parent / "schema.sql"
        schema = Path(schema_path).read_text(encoding="utf-8")

        if self._path == ":memory:":
            self._memory_db = sqlite3.connect(":memory:", check_same_thread=False)
        else:
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)

        try:
            with self.transaction(write=False) as db:
                db.executescript(schema)
        except sqlite3.Error:
            self.close()
            raise

    def close(self) -> None:
        with self._lock:
            if self._memory_db is not None:
                self._memory_db.close()
                self._memory_db = None

    @contextmanager
    def transaction(self, write: bool = True):
        """Nested operations share the same transaction."""
        with self._lock:
            if self._active_db is not None:
                yield self._active_db
                return

            if self._path == ":memory:":
                if self._memory_db is None:
                    raise RuntimeError("In-memory store is closed.")
                db = self._memory_db
            else:
                db = sqlite3.connect(self._path)

            try:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA foreign_keys = ON")
                if self._path != ":memory:":
                    db.execute("PRAGMA journal_mode = DELETE")
                self._active_db = db
                with db:
                    if write:
                        db.execute("BEGIN IMMEDIATE")
                    yield db
            finally:
                self._active_db = None
                if self._path != ":memory:":
                    db.close()

    def _execute(self, query: str, *params: object) -> None:
        with self.transaction() as db:
            db.execute(query, params)

    def _one(self, query: str, *params: object) -> Optional[sqlite3.Row]:
        with self.transaction(write=False) as db:
            return db.execute(query, params).fetchone()

    def _rows(self, query: str, owner_id: str) -> list[sqlite3.Row]:
        with self.transaction(write=False) as db:
            return db.execute(query, (owner_id,)).fetchall()

    def get_by_id(self, user_id: str) -> Optional[User]:
        row = self._one("SELECT * FROM users WHERE user_id = ?", user_id)
        return _user(row) if row else None

    def get_by_email(self, email: str) -> Optional[User]:
        row = self._one("SELECT * FROM users WHERE email = ?", normalize_email(email))
        return _user(row) if row else None

    def save_user(self, user: User) -> None:
        password_hash, password_salt = user.credentials_for_storage()
        # REPLACE would delete the user's records through ON DELETE CASCADE.
        self._execute(
            """INSERT INTO users
               (user_id, full_name, email, phone, password_hash, password_salt, role, currency)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(user_id) DO UPDATE SET
                   full_name=excluded.full_name, email=excluded.email, phone=excluded.phone,
                   password_hash=excluded.password_hash, password_salt=excluded.password_salt,
                   role=excluded.role, currency=excluded.currency""",
            user.user_id,
            user.full_name,
            user.email,
            user.phone,
            password_hash,
            password_salt,
            user.role.value if user.role else None,
            user.currency.value if user.currency else None,
        )

    def save_appointment(self, appointment: Appointment) -> None:
        self._execute(
            """INSERT INTO appointments (item_id, owner_id, title, start_time, end_time)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(item_id) DO UPDATE SET
                   title=excluded.title, start_time=excluded.start_time, end_time=excluded.end_time""",
            appointment.item_id,
            appointment.owner_id,
            appointment.title,
            _timestamp(appointment.start_time),
            _timestamp(appointment.end_time),
        )

    def get_appointment(self, item_id: str) -> Optional[Appointment]:
        row = self._one("SELECT * FROM appointments WHERE item_id = ?", item_id)
        return _appointment(row) if row else None

    def list_appointments_by_owner(self, owner_id: str) -> list[Appointment]:
        rows = self._rows(
            "SELECT * FROM appointments WHERE owner_id = ? ORDER BY start_time ASC, item_id",
            owner_id,
        )
        return [_appointment(row) for row in rows]

    def delete_appointment(self, item_id: str) -> None:
        self._execute("DELETE FROM appointments WHERE item_id = ?", item_id)

    def save_event(self, event: Event) -> None:
        with self.transaction():
            self._execute(
                """INSERT INTO events (item_id, owner_id, title, start_time, end_time)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(item_id) DO UPDATE SET
                       title=excluded.title, start_time=excluded.start_time,
                       end_time=excluded.end_time""",
                event.item_id,
                event.owner_id,
                event.title,
                _timestamp(event.start_time),
                _timestamp(event.end_time),
            )
            if event.reminder is None:
                self.delete_reminder_for_event(event.item_id)
            else:
                self.save_reminder(event.reminder)

    def get_event(self, item_id: str) -> Optional[Event]:
        row = self._one(_EVENT_SELECT + " WHERE e.item_id = ?", item_id)
        return _event(row) if row else None

    def list_events_by_owner(self, owner_id: str) -> list[Event]:
        rows = self._rows(
            _EVENT_SELECT + " WHERE e.owner_id = ? ORDER BY e.start_time ASC, e.item_id",
            owner_id,
        )
        return [_event(row) for row in rows]

    def delete_event(self, item_id: str) -> None:
        self._execute("DELETE FROM events WHERE item_id = ?", item_id)

    def save_reminder(self, reminder: Reminder) -> None:
        if reminder.option == ReminderOption.NONE:
            self.delete_reminder_for_event(reminder.event_id)
            return
        self._execute(
            """INSERT INTO reminders (reminder_id, event_id, option, scheduled_time, delivered)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(event_id) DO UPDATE SET
                   reminder_id=excluded.reminder_id, option=excluded.option,
                   scheduled_time=excluded.scheduled_time, delivered=excluded.delivered""",
            reminder.reminder_id,
            reminder.event_id,
            reminder.option.value,
            _timestamp(reminder.scheduled_time),
            int(reminder.delivered),
        )

    def delete_reminder_for_event(self, event_id: str) -> None:
        self._execute("DELETE FROM reminders WHERE event_id = ?", event_id)

    def save_task(self, task: Task) -> None:
        self._execute(
            """INSERT INTO tasks (task_id, owner_id, title, due_date, priority, status)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(task_id) DO UPDATE SET
                   title=excluded.title, due_date=excluded.due_date,
                   priority=excluded.priority, status=excluded.status""",
            task.task_id,
            task.owner_id,
            task.title,
            task.due_date.isoformat(),
            task.priority.value,
            task.status.value,
        )

    def get_task(self, task_id: str) -> Optional[Task]:
        row = self._one("SELECT * FROM tasks WHERE task_id = ?", task_id)
        return _task(row) if row else None

    def list_tasks_by_owner(self, owner_id: str) -> list[Task]:
        rows = self._rows(
            "SELECT * FROM tasks WHERE owner_id = ? ORDER BY due_date ASC, task_id",
            owner_id,
        )
        return [_task(row) for row in rows]

    def delete_task(self, task_id: str) -> None:
        self._execute("DELETE FROM tasks WHERE task_id = ?", task_id)

    def save_goal(self, goal: Goal) -> None:
        self._execute(
            """INSERT INTO goals (goal_id, owner_id, title, target_date, progress)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(goal_id) DO UPDATE SET
                   title=excluded.title, target_date=excluded.target_date, progress=excluded.progress""",
            goal.goal_id,
            goal.owner_id,
            goal.title,
            goal.target_date.isoformat() if goal.target_date else None,
            goal.progress,
        )

    def get_goal(self, goal_id: str) -> Optional[Goal]:
        row = self._one("SELECT * FROM goals WHERE goal_id = ?", goal_id)
        return _goal(row) if row else None

    def list_goals_by_owner(self, owner_id: str) -> list[Goal]:
        rows = self._rows("SELECT * FROM goals WHERE owner_id = ? ORDER BY rowid", owner_id)
        return [_goal(row) for row in rows]

    def delete_goal(self, goal_id: str) -> None:
        self._execute("DELETE FROM goals WHERE goal_id = ?", goal_id)

    def save_budget(self, budget: Budget) -> None:
        self._execute(
            """INSERT INTO budgets
               (budget_id, owner_id, amount, start_date, end_date, threshold_percent, category,
                threshold_alert_triggered, over_budget_alert_triggered)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(budget_id) DO UPDATE SET
                   amount=excluded.amount, start_date=excluded.start_date,
                   end_date=excluded.end_date, threshold_percent=excluded.threshold_percent,
                   category=excluded.category,
                   threshold_alert_triggered=excluded.threshold_alert_triggered,
                   over_budget_alert_triggered=excluded.over_budget_alert_triggered""",
            budget.budget_id,
            budget.owner_id,
            format(budget.amount, "f"),
            budget.start_date.isoformat(),
            budget.end_date.isoformat(),
            budget.threshold_percent,
            budget.category,
            int(budget.threshold_alert_triggered),
            int(budget.over_budget_alert_triggered),
        )

    def get_budget(self, budget_id: str) -> Optional[Budget]:
        row = self._one("SELECT * FROM budgets WHERE budget_id = ?", budget_id)
        return _budget(row) if row else None

    def list_budgets_by_owner(self, owner_id: str) -> list[Budget]:
        rows = self._rows(
            "SELECT * FROM budgets WHERE owner_id = ? ORDER BY start_date ASC, rowid",
            owner_id,
        )
        return [_budget(row) for row in rows]

    def delete_budget(self, budget_id: str) -> None:
        self._execute("DELETE FROM budgets WHERE budget_id = ?", budget_id)

    def save_expense(self, expense: Expense) -> None:
        self._execute(
            """INSERT INTO expenses (expense_id, owner_id, amount, date, category, description)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(expense_id) DO UPDATE SET
                   amount=excluded.amount, date=excluded.date, category=excluded.category,
                   description=excluded.description""",
            expense.expense_id,
            expense.owner_id,
            format(expense.amount, "f"),
            expense.date.isoformat(),
            expense.category,
            expense.description,
        )

    def get_expense(self, expense_id: str) -> Optional[Expense]:
        row = self._one("SELECT * FROM expenses WHERE expense_id = ?", expense_id)
        return _expense(row) if row else None

    def list_expenses_by_owner(self, owner_id: str) -> list[Expense]:
        rows = self._rows(
            "SELECT * FROM expenses WHERE owner_id = ? ORDER BY date ASC, rowid",
            owner_id,
        )
        return [_expense(row) for row in rows]

    def delete_expense(self, expense_id: str) -> None:
        self._execute("DELETE FROM expenses WHERE expense_id = ?", expense_id)

    def has_financial_records(self, owner_id: str) -> bool:
        row = self._one(
            """SELECT EXISTS(SELECT 1 FROM budgets WHERE owner_id = ?)
                    OR EXISTS(SELECT 1 FROM expenses WHERE owner_id = ?) AS has_records""",
            owner_id,
            owner_id,
        )
        return bool(row["has_records"])
