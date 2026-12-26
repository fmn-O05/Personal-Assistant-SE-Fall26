from __future__ import annotations

from datetime import date
from typing import Optional

from models.exceptions import ValidationError
from models.person import is_pure_date, require_text


def _validate_progress(progress: int, errors: dict[str, str]) -> Optional[int]:
    if isinstance(progress, bool) or not isinstance(progress, int) or not (0 <= progress <= 100):
        errors["progress"] = "Progress must be a whole number from 0 to 100."
        return None
    return progress


def _validate_goal_fields(title, target_date, errors: dict[str, str]) -> str:
    cleaned_title = require_text(title, "title", "Title", errors)
    if target_date is not None and not is_pure_date(target_date):
        errors["target_date"] = "Target date must be a valid date."
    return cleaned_title


class Goal:
    def __init__(
        self,
        goal_id: str,
        owner_id: str,
        title: str,
        target_date: Optional[date] = None,
        progress: int = 0,
    ) -> None:
        errors: dict[str, str] = {}
        cleaned_id = require_text(goal_id, "goal_id", "Goal ID", errors)
        cleaned_owner = require_text(owner_id, "owner_id", "Owner ID", errors)
        cleaned_title = _validate_goal_fields(title, target_date, errors)
        validated_progress = _validate_progress(progress, errors)
        if errors or validated_progress is None:
            raise ValidationError(errors)
        self._goal_id = cleaned_id
        self._owner_id = cleaned_owner
        self._title = cleaned_title
        self._target_date = target_date
        self._progress = validated_progress

    @property
    def goal_id(self) -> str:
        return self._goal_id

    @property
    def owner_id(self) -> str:
        return self._owner_id

    @property
    def title(self) -> str:
        return self._title

    @property
    def target_date(self) -> Optional[date]:
        return self._target_date

    @property
    def progress(self) -> int:
        return self._progress

    def edit_details(self, title: str, target_date: Optional[date] = None) -> None:
        errors: dict[str, str] = {}
        cleaned_title = _validate_goal_fields(title, target_date, errors)
        if errors:
            raise ValidationError(errors)
        self._title = cleaned_title
        self._target_date = target_date

    def update_progress(self, progress: int) -> bool:
        errors: dict[str, str] = {}
        validated = _validate_progress(progress, errors)
        if errors or validated is None:
            raise ValidationError(errors)
        self._progress = validated
        return self.is_completed()

    def is_completed(self) -> bool:
        return self._progress == 100

    def is_active(self) -> bool:
        return self._progress < 100
