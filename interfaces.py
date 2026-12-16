from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date, datetime
from typing import Optional

from models.finance import Budget, Expense
from models.goal import Goal
from models.person import User
from models.schedule import Appointment, Event, Reminder
from models.task import Task


class UserRepository(ABC):
    @abstractmethod
    def get_by_id(self, user_id: str) -> Optional[User]:
        raise NotImplementedError

    @abstractmethod
    def get_by_email(self, email: str) -> Optional[User]:
        raise NotImplementedError

    @abstractmethod
    def save_user(self, user: User) -> None:
        raise NotImplementedError


class ScheduleRepository(ABC):
    """Contract for appointments, events, and 0..1 attached event reminders.

    Implementations must sync event.reminder inside save_event (upsert via ON CONFLICT(event_id),
    or delete any prior reminder row when None) and hydrate event.reminder in get_event and
    list_events_by_owner. save_reminder upserts directly (used when marking delivered=True).
    delete_event deletes the event row and relies on ON DELETE CASCADE to remove its reminder.
    """

    @abstractmethod
    def save_appointment(self, appointment: Appointment) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_appointment(self, item_id: str) -> Optional[Appointment]:
        raise NotImplementedError

    @abstractmethod
    def list_appointments_by_owner(self, owner_id: str) -> list[Appointment]:
        raise NotImplementedError

    @abstractmethod
    def delete_appointment(self, item_id: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def save_event(self, event: Event) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_event(self, item_id: str) -> Optional[Event]:
        raise NotImplementedError

    @abstractmethod
    def list_events_by_owner(self, owner_id: str) -> list[Event]:
        raise NotImplementedError

    @abstractmethod
    def delete_event(self, item_id: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def save_reminder(self, reminder: Reminder) -> None:
        raise NotImplementedError

    @abstractmethod
    def delete_reminder_for_event(self, event_id: str) -> None:
        raise NotImplementedError


class ProductivityRepository(ABC):
    @abstractmethod
    def save_task(self, task: Task) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_task(self, task_id: str) -> Optional[Task]:
        raise NotImplementedError

    @abstractmethod
    def list_tasks_by_owner(self, owner_id: str) -> list[Task]:
        raise NotImplementedError

    @abstractmethod
    def delete_task(self, task_id: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def save_goal(self, goal: Goal) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_goal(self, goal_id: str) -> Optional[Goal]:
        raise NotImplementedError

    @abstractmethod
    def list_goals_by_owner(self, owner_id: str) -> list[Goal]:
        raise NotImplementedError

    @abstractmethod
    def delete_goal(self, goal_id: str) -> None:
        raise NotImplementedError


class FinanceRepository(ABC):
    @abstractmethod
    def save_budget(self, budget: Budget) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_budget(self, budget_id: str) -> Optional[Budget]:
        raise NotImplementedError

    @abstractmethod
    def list_budgets_by_owner(self, owner_id: str) -> list[Budget]:
        raise NotImplementedError

    @abstractmethod
    def delete_budget(self, budget_id: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def save_expense(self, expense: Expense) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_expense(self, expense_id: str) -> Optional[Expense]:
        raise NotImplementedError

    @abstractmethod
    def list_expenses_by_owner(self, owner_id: str) -> list[Expense]:
        raise NotImplementedError

    @abstractmethod
    def delete_expense(self, expense_id: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def has_financial_records(self, owner_id: str) -> bool:
        raise NotImplementedError


class PasswordHasher(ABC):
    @abstractmethod
    def hash_password(self, plain_password: str) -> tuple[str, str]:
        raise NotImplementedError

    @abstractmethod
    def verify(self, plain_password: str, password_hash: str, password_salt: str) -> bool:
        raise NotImplementedError


class Clock(ABC):
    @abstractmethod
    def now(self) -> datetime:
        raise NotImplementedError

    @abstractmethod
    def today(self) -> date:
        raise NotImplementedError
