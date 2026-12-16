from __future__ import annotations

from datetime import date
from typing import Optional

from models.enums import TaskPriority, TaskStatus
from models.exceptions import ValidationError
from models.person import is_pure_date, validate_non_blank


def _parse_enum(value, enum_cls, field: str, label: str, errors: dict[str, str]):
    if isinstance(value, enum_cls):
        return value
    if isinstance(value, str):
        try:
            return enum_cls(value.strip())
        except ValueError:
            pass
    allowed = ", ".join(item.value for item in enum_cls)
    errors[field] = f"{label} must be one of: {allowed}."
    return None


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
        cleaned_id = ""
        cleaned_owner = ""
        cleaned_title = ""

        try:
            cleaned_id = validate_non_blank(task_id, "task_id", "Task ID")
        except ValidationError as exc:
            errors.update(exc.field_errors)
        try:
            cleaned_owner = validate_non_blank(owner_id, "owner_id", "Owner ID")
        except ValidationError as exc:
            errors.update(exc.field_errors)
        try:
            cleaned_title = validate_non_blank(title, "title", "Title")
        except ValidationError as exc:
            errors.update(exc.field_errors)

        if not is_pure_date(due_date):
            errors["due_date"] = "Due date is required."

        parsed_priority: Optional[TaskPriority] = _parse_enum(
            priority, TaskPriority, "priority", "Priority", errors
        )
        parsed_status: Optional[TaskStatus] = _parse_enum(
            status, TaskStatus, "status", "Status", errors
        )

        if errors or parsed_priority is None or parsed_status is None:
            raise ValidationError(errors)

        self._task_id: str = cleaned_id
        self._owner_id: str = cleaned_owner
        self._title: str = cleaned_title
        self._due_date: date = due_date
        self._priority: TaskPriority = parsed_priority
        self._status: TaskStatus = parsed_status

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

    def edit_details(
        self,
        title: str,
        due_date: date,
        priority: TaskPriority | str,
    ) -> None:
        errors: dict[str, str] = {}
        cleaned_title = self._title
        try:
            cleaned_title = validate_non_blank(title, "title", "Title")
        except ValidationError as exc:
            errors.update(exc.field_errors)

        if not is_pure_date(due_date):
            errors["due_date"] = "Due date is required."

        parsed_priority = _parse_enum(priority, TaskPriority, "priority", "Priority", errors)
        if errors or parsed_priority is None:
            raise ValidationError(errors)

        self._title = cleaned_title
        self._due_date = due_date
        self._priority = parsed_priority

    def update_status(self, new_status: TaskStatus | str) -> None:
        errors: dict[str, str] = {}
        parsed_status = _parse_enum(new_status, TaskStatus, "status", "Status", errors)
        if errors or parsed_status is None:
            raise ValidationError(errors)
        self._status = parsed_status

    def is_pending(self) -> bool:
        return self._status != TaskStatus.DONE
