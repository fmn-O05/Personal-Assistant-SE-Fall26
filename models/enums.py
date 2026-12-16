from __future__ import annotations

from enum import Enum


class Role(str, Enum):
    STUDENT = "Student"
    STAFF = "Staff"


class Currency(str, Enum):
    EGP = "EGP"
    USD = "USD"


class TaskStatus(str, Enum):
    TO_DO = "To do"
    IN_PROGRESS = "In progress"
    DONE = "Done"


class TaskPriority(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class ReminderOption(str, Enum):
    NONE = "none"
    ONE_HOUR = "1 hour"
    TWENTY_FOUR_HOURS = "24 hours"


class GoalFilter(str, Enum):
    ACTIVE = "Active"
    COMPLETED = "Completed"
    ALL = "All"


class BudgetAlertType(str, Enum):
    THRESHOLD = "threshold"
    OVER_BUDGET = "over_budget"
