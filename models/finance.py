from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Optional

from models.enums import BudgetAlertType
from models.exceptions import ValidationError
from models.person import is_pure_date, require_text

_MONEY_RE = re.compile(r"^[0-9]+(\.[0-9]{1,2})?$")


def normalize_category(category: Optional[str]) -> str:
    return category.strip().lower() if category is not None else ""


def parse_money(raw: str | int | Decimal, field: str = "amount") -> Decimal:
    if isinstance(raw, (bool, float)):
        raise ValidationError({field: "Amount must be a decimal number."})
    if isinstance(raw, str):
        text = raw.strip()
        if not _MONEY_RE.match(text):
            raise ValidationError({field: "Enter a positive amount with up to 2 decimal places."})
        val = Decimal(text)
    elif isinstance(raw, (int, Decimal)):
        val = Decimal(raw) if isinstance(raw, int) else raw
    else:
        raise ValidationError({field: "Enter a valid amount."})
    if not val.is_finite() or val <= 0:
        raise ValidationError({field: "Amount must be greater than 0."})
    exp = val.as_tuple().exponent
    if not isinstance(exp, int) or exp < -2:
        raise ValidationError({field: "Amount cannot have more than 2 decimal places."})
    return Decimal(format(val, "f"))


@dataclass(frozen=True)
class BudgetAlert:
    budget_id: str
    budget_label: str
    alert_type: BudgetAlertType
    total_spent: Decimal
    budget_amount: Decimal
    threshold_percent: int


def _validate_budget_fields(amount, start_date, end_date, threshold_percent, category, errors: dict[str, str]):
    parsed_amount = Decimal("0")
    try:
        parsed_amount = parse_money(amount, "amount")
    except ValidationError as exc:
        errors.update(exc.field_errors)
    if not is_pure_date(start_date):
        errors["start_date"] = "Start date is required."
    if not is_pure_date(end_date):
        errors["end_date"] = "End date is required."
    elif is_pure_date(start_date) and end_date < start_date:
        errors["end_date"] = "End date cannot be before start date."
    if isinstance(threshold_percent, bool) or not isinstance(threshold_percent, int) or not (1 <= threshold_percent <= 100):
        errors["threshold_percent"] = "Threshold must be a whole number from 1 to 100."
        validated_threshold = None
    else:
        validated_threshold = threshold_percent
    if category is None:
        cleaned_category = ""
    elif not isinstance(category, str):
        errors["category"] = "Category must be text."
        cleaned_category = ""
    else:
        cleaned_category = category.strip()
    return parsed_amount, validated_threshold, cleaned_category


def _validate_expense_fields(amount, expense_date, category, description, today, errors: dict[str, str]):
    parsed_amount = Decimal("0")
    try:
        parsed_amount = parse_money(amount, "amount")
    except ValidationError as exc:
        errors.update(exc.field_errors)
    if not is_pure_date(expense_date):
        errors["date"] = "Expense date is required."
    if today is not None and not is_pure_date(today):
        errors["today"] = "Reference date must be a valid date."
    elif today is not None and is_pure_date(expense_date) and expense_date > today:
        errors["date"] = "Expense date cannot be in the future."
    cleaned_category = require_text(category, "category", "Category", errors)
    if description is None:
        cleaned_desc = ""
    elif not isinstance(description, str):
        errors["description"] = "Description must be text."
        cleaned_desc = ""
    else:
        cleaned_desc = description.strip()
    return parsed_amount, cleaned_category, cleaned_desc


class Budget:
    def __init__(
        self,
        budget_id: str,
        owner_id: str,
        amount: str | int | Decimal,
        start_date: date,
        end_date: date,
        threshold_percent: int,
        category: Optional[str] = "",
        threshold_alert_triggered: bool = False,
        over_budget_alert_triggered: bool = False,
    ) -> None:
        errors: dict[str, str] = {}
        cleaned_id = require_text(budget_id, "budget_id", "Budget ID", errors)
        cleaned_owner = require_text(owner_id, "owner_id", "Owner ID", errors)
        parsed_amount, validated_threshold, cleaned_category = _validate_budget_fields(
            amount, start_date, end_date, threshold_percent, category, errors
        )
        if not isinstance(threshold_alert_triggered, bool):
            errors["threshold_alert_triggered"] = "Threshold alert flag must be a boolean."
        if not isinstance(over_budget_alert_triggered, bool):
            errors["over_budget_alert_triggered"] = "Over-budget alert flag must be a boolean."
        if errors or validated_threshold is None:
            raise ValidationError(errors)
        self._budget_id = cleaned_id
        self._owner_id = cleaned_owner
        self._amount = parsed_amount
        self._start_date = start_date
        self._end_date = end_date
        self._threshold_percent = validated_threshold
        self._category = cleaned_category
        self._threshold_alert_triggered = threshold_alert_triggered
        self._over_budget_alert_triggered = over_budget_alert_triggered

    @property
    def budget_id(self) -> str:
        return self._budget_id

    @property
    def owner_id(self) -> str:
        return self._owner_id

    @property
    def amount(self) -> Decimal:
        return self._amount

    @property
    def start_date(self) -> date:
        return self._start_date

    @property
    def end_date(self) -> date:
        return self._end_date

    @property
    def threshold_percent(self) -> int:
        return self._threshold_percent

    @property
    def category(self) -> str:
        return self._category

    @property
    def threshold_alert_triggered(self) -> bool:
        return self._threshold_alert_triggered

    @property
    def over_budget_alert_triggered(self) -> bool:
        return self._over_budget_alert_triggered

    def normalized_category(self) -> str:
        return normalize_category(self._category)

    def is_general(self) -> bool:
        return self.normalized_category() == ""

    def edit_details(
        self,
        amount: str | int | Decimal,
        start_date: date,
        end_date: date,
        threshold_percent: int,
        category: Optional[str] = "",
    ) -> None:
        errors: dict[str, str] = {}
        parsed_amount, validated_threshold, cleaned_category = _validate_budget_fields(
            amount, start_date, end_date, threshold_percent, category, errors
        )
        if errors or validated_threshold is None:
            raise ValidationError(errors)
        self._amount = parsed_amount
        self._start_date = start_date
        self._end_date = end_date
        self._threshold_percent = validated_threshold
        self._category = cleaned_category

    def overlaps_with(self, other: Budget) -> bool:
        if self._owner_id != other._owner_id or self._budget_id == other._budget_id:
            return False
        return (
            self.normalized_category() == other.normalized_category()
            and self._start_date <= other._end_date
            and other._start_date <= self._end_date
        )

    def is_current(self, today: date) -> bool:
        if not is_pure_date(today):
            raise ValidationError({"today": "Reference date must be a valid date."})
        return self._start_date <= today <= self._end_date

    def matches_expense(self, expense: Expense) -> bool:
        if expense.owner_id != self._owner_id:
            return False
        if not (self._start_date <= expense.date <= self._end_date):
            return False
        return self.is_general() or self.normalized_category() == expense.get_normalized_category()

    def calculate_total(self, expenses: list[Expense]) -> Decimal:
        return sum((exp.amount for exp in expenses if self.matches_expense(exp)), Decimal("0"))

    def get_remaining(self, expenses: list[Expense]) -> Decimal:
        return self._amount - self.calculate_total(expenses)

    def evaluate_alerts(self, expenses: list[Expense]) -> list[BudgetAlert]:
        total = self.calculate_total(expenses)
        threshold_hit = Decimal(100) * total >= Decimal(self._threshold_percent) * self._amount
        over_hit = total > self._amount
        alerts: list[BudgetAlert] = []
        label = self._category or "General"
        if threshold_hit and not self._threshold_alert_triggered:
            alerts.append(BudgetAlert(self._budget_id, label, BudgetAlertType.THRESHOLD, total, self._amount, self._threshold_percent))
        if over_hit and not self._over_budget_alert_triggered:
            alerts.append(BudgetAlert(self._budget_id, label, BudgetAlertType.OVER_BUDGET, total, self._amount, self._threshold_percent))
        self._threshold_alert_triggered = threshold_hit
        self._over_budget_alert_triggered = over_hit
        return alerts


class Expense:
    def __init__(
        self,
        expense_id: str,
        owner_id: str,
        amount: str | int | Decimal,
        expense_date: date,
        category: str,
        description: Optional[str] = "",
        today: Optional[date] = None,
    ) -> None:
        errors: dict[str, str] = {}
        cleaned_id = require_text(expense_id, "expense_id", "Expense ID", errors)
        cleaned_owner = require_text(owner_id, "owner_id", "Owner ID", errors)
        parsed_amount, cleaned_category, cleaned_desc = _validate_expense_fields(
            amount, expense_date, category, description, today, errors
        )
        if errors:
            raise ValidationError(errors)
        self._expense_id = cleaned_id
        self._owner_id = cleaned_owner
        self._amount = parsed_amount
        self._date = expense_date
        self._category = cleaned_category
        self._description = cleaned_desc

    @property
    def expense_id(self) -> str:
        return self._expense_id

    @property
    def owner_id(self) -> str:
        return self._owner_id

    @property
    def amount(self) -> Decimal:
        return self._amount

    @property
    def date(self) -> date:
        return self._date

    @property
    def category(self) -> str:
        return self._category

    @property
    def description(self) -> str:
        return self._description

    def edit_details(
        self,
        amount: str | int | Decimal,
        expense_date: date,
        category: str,
        description: Optional[str] = "",
        today: Optional[date] = None,
    ) -> None:
        errors: dict[str, str] = {}
        parsed_amount, cleaned_category, cleaned_desc = _validate_expense_fields(
            amount, expense_date, category, description, today, errors
        )
        if errors:
            raise ValidationError(errors)
        self._amount = parsed_amount
        self._date = expense_date
        self._category = cleaned_category
        self._description = cleaned_desc

    def get_normalized_category(self) -> str:
        return normalize_category(self._category)
