from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Optional

from models.enums import BudgetAlertType
from models.exceptions import ValidationError
from models.person import is_pure_date, validate_non_blank

_MONEY_RE = re.compile(r"^[0-9]+(\.[0-9]{1,2})?$")


def normalize_category(category: Optional[str]) -> str:
    if category is None:
        return ""
    return category.strip().lower()


def parse_money(raw: str | int | Decimal, field: str = "amount") -> Decimal:
    """Validate positive amounts with up to 2 decimals and normalize away scientific notation."""
    if isinstance(raw, (bool, float)):
        raise ValidationError({field: "Amount must be a decimal number."})

    if isinstance(raw, str):
        text = raw.strip()
        if not _MONEY_RE.match(text):
            raise ValidationError({field: "Enter a positive amount with up to 2 decimal places."})
        val = Decimal(text)
    elif isinstance(raw, int):
        val = Decimal(raw)
    elif isinstance(raw, Decimal):
        val = raw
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


def _validate_threshold(value: int, errors: dict[str, str]) -> Optional[int]:
    if isinstance(value, bool) or not isinstance(value, int) or not (1 <= value <= 100):
        errors["threshold_percent"] = "Threshold must be a whole number from 1 to 100."
        return None
    return value


def _clean_budget_category(category: Optional[str], errors: dict[str, str]) -> str:
    if category is None:
        return ""
    if not isinstance(category, str):
        errors["category"] = "Category must be text."
        return ""
    return category.strip()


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
        cleaned_id = ""
        cleaned_owner = ""
        parsed_amount = Decimal("0")

        try:
            cleaned_id = validate_non_blank(budget_id, "budget_id", "Budget ID")
        except ValidationError as exc:
            errors.update(exc.field_errors)
        try:
            cleaned_owner = validate_non_blank(owner_id, "owner_id", "Owner ID")
        except ValidationError as exc:
            errors.update(exc.field_errors)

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

        validated_threshold = _validate_threshold(threshold_percent, errors)
        cleaned_category = _clean_budget_category(category, errors)

        if not isinstance(threshold_alert_triggered, bool):
            errors["threshold_alert_triggered"] = "Threshold alert flag must be a boolean."
        if not isinstance(over_budget_alert_triggered, bool):
            errors["over_budget_alert_triggered"] = "Over-budget alert flag must be a boolean."

        if errors or validated_threshold is None:
            raise ValidationError(errors)

        self._budget_id: str = cleaned_id
        self._owner_id: str = cleaned_owner
        self._amount: Decimal = parsed_amount
        self._start_date: date = start_date
        self._end_date: date = end_date
        self._threshold_percent: int = validated_threshold
        self._category: str = cleaned_category
        self._threshold_alert_triggered: bool = threshold_alert_triggered
        self._over_budget_alert_triggered: bool = over_budget_alert_triggered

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
        parsed_amount = self._amount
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

        validated_threshold = _validate_threshold(threshold_percent, errors)
        cleaned_category = _clean_budget_category(category, errors)

        if errors or validated_threshold is None:
            raise ValidationError(errors)

        self._amount = parsed_amount
        self._start_date = start_date
        self._end_date = end_date
        self._threshold_percent = validated_threshold
        self._category = cleaned_category

    def overlaps_with(self, other: Budget) -> bool:
        """Return True when two different budgets of the same owner share a normalized category and inclusive date range."""
        if self._owner_id != other._owner_id or self._budget_id == other._budget_id:
            return False
        same_category = self.normalized_category() == other.normalized_category()
        dates_overlap = self._start_date <= other._end_date and other._start_date <= self._end_date
        return same_category and dates_overlap

    def is_current(self, today: date) -> bool:
        if not is_pure_date(today):
            raise ValidationError({"today": "Reference date must be a valid date."})
        return self._start_date <= today <= self._end_date

    def matches_expense(self, expense: Expense) -> bool:
        if expense.owner_id != self._owner_id:
            return False
        if not (self._start_date <= expense.date <= self._end_date):
            return False
        if self.is_general():
            return True
        return self.normalized_category() == expense.get_normalized_category()

    def calculate_total(self, expenses: list[Expense]) -> Decimal:
        total = Decimal("0")
        for exp in expenses:
            if self.matches_expense(exp):
                total += exp.amount
        return total

    def get_remaining(self, expenses: list[Expense]) -> Decimal:
        return self._amount - self.calculate_total(expenses)

    def evaluate_alerts(self, expenses: list[Expense]) -> list[BudgetAlert]:
        """Recompute exact threshold/over-budget states and emit alerts only on false-to-true transitions."""
        total = self.calculate_total(expenses)
        threshold_hit = Decimal(100) * total >= Decimal(self._threshold_percent) * self._amount
        over_hit = total > self._amount

        alerts: list[BudgetAlert] = []
        label = self._category if self._category else "General"

        if threshold_hit and not self._threshold_alert_triggered:
            alerts.append(
                BudgetAlert(
                    budget_id=self._budget_id,
                    budget_label=label,
                    alert_type=BudgetAlertType.THRESHOLD,
                    total_spent=total,
                    budget_amount=self._amount,
                    threshold_percent=self._threshold_percent,
                )
            )
        if over_hit and not self._over_budget_alert_triggered:
            alerts.append(
                BudgetAlert(
                    budget_id=self._budget_id,
                    budget_label=label,
                    alert_type=BudgetAlertType.OVER_BUDGET,
                    total_spent=total,
                    budget_amount=self._amount,
                    threshold_percent=self._threshold_percent,
                )
            )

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
        cleaned_id = ""
        cleaned_owner = ""
        cleaned_category = ""
        parsed_amount = Decimal("0")

        try:
            cleaned_id = validate_non_blank(expense_id, "expense_id", "Expense ID")
        except ValidationError as exc:
            errors.update(exc.field_errors)
        try:
            cleaned_owner = validate_non_blank(owner_id, "owner_id", "Owner ID")
        except ValidationError as exc:
            errors.update(exc.field_errors)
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

        try:
            cleaned_category = validate_non_blank(category, "category", "Category")
        except ValidationError as exc:
            errors.update(exc.field_errors)

        if description is None:
            cleaned_desc = ""
        elif not isinstance(description, str):
            errors["description"] = "Description must be text."
            cleaned_desc = ""
        else:
            cleaned_desc = description.strip()

        if errors:
            raise ValidationError(errors)

        self._expense_id: str = cleaned_id
        self._owner_id: str = cleaned_owner
        self._amount: Decimal = parsed_amount
        self._date: date = expense_date
        self._category: str = cleaned_category
        self._description: str = cleaned_desc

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
        parsed_amount = self._amount
        cleaned_category = self._category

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

        try:
            cleaned_category = validate_non_blank(category, "category", "Category")
        except ValidationError as exc:
            errors.update(exc.field_errors)

        if description is None:
            cleaned_desc = ""
        elif not isinstance(description, str):
            errors["description"] = "Description must be text."
            cleaned_desc = ""
        else:
            cleaned_desc = description.strip()

        if errors:
            raise ValidationError(errors)

        self._amount = parsed_amount
        self._date = expense_date
        self._category = cleaned_category
        self._description = cleaned_desc

    def get_normalized_category(self) -> str:
        return normalize_category(self._category)

    def matches_budget(self, budget: Budget) -> bool:
        return budget.matches_expense(self)
