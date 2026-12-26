from __future__ import annotations

from datetime import date

from models.enums import TaskPriority, TaskStatus
from models.exceptions import ValidationError
from models.person import is_pure_date, parse_enum, require_text


def _validate_task_fields(title, due_date, priority, errors: dict[str, str]):
    cleaned_title = require_text(title, "title", "Title", errors)
    if not is_pure_date(due_date):
        errors["due_date"] = "Due date is required."
    parsed_priority = parse_enum(priority, TaskPriority, "priority", "Priority", errors)
    return cleaned_title, parsed_priority


class Task:
    def __init__(
        self,
        task_id: str,
        owner_id: str,
        title: str,
        due_date: date,
        priority: TaskPriority | str,
        status: TaskStatus | str = TaskStatus.TO_DO,
    ) -> None:
        errors: dict[str, str] = {}
        cleaned_id = require_text(task_id, "task_id", "Task ID", errors)
        cleaned_owner = require_text(owner_id, "owner_id", "Owner ID", errors)
        cleaned_title, parsed_priority = _validate_task_fields(title, due_date, priority, errors)
        parsed_status = parse_enum(status, TaskStatus, "status", "Status", errors)
        if errors or parsed_priority is None or parsed_status is None:
            raise ValidationError(errors)
        self._task_id = cleaned_id
        self._owner_id = cleaned_owner
        self._title = cleaned_title
        self._due_date = due_date
        self._priority = parsed_priority
        self._status = parsed_status

    @property
    def task_id(self) -> str:
        return self._task_id

    @property
    def owner_id(self) -> str:
        return self._owner_id

    @property
    def title(self) -> str:
        return self._title

    @property
    def due_date(self) -> date:
        return self._due_date

    @property
    def priority(self) -> TaskPriority:
        return self._priority

    @property
    def status(self) -> TaskStatus:
        return self._status

    def edit_details(self, title: str, due_date: date, priority: TaskPriority | str) -> None:
        errors: dict[str, str] = {}
        cleaned_title, parsed_priority = _validate_task_fields(title, due_date, priority, errors)
        if errors or parsed_priority is None:
            raise ValidationError(errors)
        self._title = cleaned_title
        self._due_date = due_date
        self._priority = parsed_priority

    def update_status(self, new_status: TaskStatus | str) -> None:
        errors: dict[str, str] = {}
        parsed_status = parse_enum(new_status, TaskStatus, "status", "Status", errors)
        if errors or parsed_status is None:
            raise ValidationError(errors)
        self._status = parsed_status

    def is_pending(self) -> bool:
        return self._status != TaskStatus.DONE
