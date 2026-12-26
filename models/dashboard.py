from __future__ import annotations

import calendar
from datetime import date, timedelta
from typing import Optional

from models.enums import GoalFilter
from models.exceptions import ValidationError
from models.finance import normalize_category
from models.person import is_pure_date, parse_enum, require_text


def current_month_bounds(today: date) -> tuple[date, date]:
    last_day = calendar.monthrange(today.year, today.month)[1]
    return date(today.year, today.month, 1), date(today.year, today.month, last_day)


def _validate_date_range(start_date, end_date, errors: dict[str, str]) -> None:
    if not is_pure_date(start_date):
        errors["start_date"] = "Start date is required."
    if not is_pure_date(end_date):
        errors["end_date"] = "End date is required."
    elif is_pure_date(start_date) and end_date < start_date:
        errors["end_date"] = "End date cannot be before start date."


class DashboardSummary:
    def __init__(self, owner_id: str, today: date) -> None:
        errors: dict[str, str] = {}
        cleaned_owner = require_text(owner_id, "owner_id", "Owner ID", errors)
        if not is_pure_date(today):
            errors["today"] = "Reference date is required."
        if errors:
            raise ValidationError(errors)
        month_start, month_end = current_month_bounds(today)
        self._owner_id = cleaned_owner
        self._activity_start_date = today
        self._activity_end_date = today + timedelta(days=6)
        self._financial_start_date: Optional[date] = month_start
        self._financial_end_date: Optional[date] = month_end
        self._financial_all_dates = False
        self._financial_category = ""
        self._goal_filter = GoalFilter.ACTIVE

    @property
    def owner_id(self) -> str:
        return self._owner_id

    @property
    def activity_start_date(self) -> date:
        return self._activity_start_date

    @property
    def activity_end_date(self) -> date:
        return self._activity_end_date

    @property
    def financial_start_date(self) -> Optional[date]:
        return self._financial_start_date

    @property
    def financial_end_date(self) -> Optional[date]:
        return self._financial_end_date

    @property
    def financial_all_dates(self) -> bool:
        return self._financial_all_dates

    @property
    def financial_category(self) -> str:
        return self._financial_category

    @property
    def goal_filter(self) -> GoalFilter:
        return self._goal_filter

    def set_activity_filter(self, start_date: date, end_date: date) -> None:
        errors: dict[str, str] = {}
        _validate_date_range(start_date, end_date, errors)
        if errors:
            raise ValidationError(errors)
        self._activity_start_date = start_date
        self._activity_end_date = end_date

    def set_financial_filter(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        all_dates: bool = False,
        category: Optional[str] = "",
    ) -> None:
        errors: dict[str, str] = {}
        if not isinstance(all_dates, bool):
            errors["all_dates"] = "All-dates flag must be a boolean."
        if category is None:
            cleaned_cat = ""
        elif not isinstance(category, str):
            errors["category"] = "Category filter must be text."
            cleaned_cat = ""
        else:
            cleaned_cat = category.strip()
        if isinstance(all_dates, bool) and not all_dates:
            _validate_date_range(start_date, end_date, errors)
        if errors:
            raise ValidationError(errors)
        self._financial_all_dates = all_dates
        self._financial_start_date = None if all_dates else start_date
        self._financial_end_date = None if all_dates else end_date
        self._financial_category = cleaned_cat

    def set_goal_filter(self, goal_filter: GoalFilter | str) -> None:
        errors: dict[str, str] = {}
        parsed = parse_enum(goal_filter, GoalFilter, "goal_filter", "Goal filter", errors)
        if errors or parsed is None:
            raise ValidationError(errors)
        self._goal_filter = parsed

    def clear_activity(self, today: date) -> None:
        if not is_pure_date(today):
            raise ValidationError({"today": "Reference date is required."})
        self._activity_start_date = today
        self._activity_end_date = today + timedelta(days=6)

    def clear_financial(self, today: date) -> None:
        if not is_pure_date(today):
            raise ValidationError({"today": "Reference date is required."})
        self._financial_start_date, self._financial_end_date = current_month_bounds(today)
        self._financial_all_dates = False
        self._financial_category = ""

    def clear_goal(self) -> None:
        self._goal_filter = GoalFilter.ACTIVE

    def normalized_financial_category(self) -> str:
        return normalize_category(self._financial_category)
