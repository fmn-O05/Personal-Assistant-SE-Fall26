from __future__ import annotations

import uuid
from contextlib import nullcontext
from datetime import date
from decimal import Decimal
from typing import Optional

from controllers.base_controller import BaseController
from interfaces import Clock, FinanceRepository, UserRepository
from models import Budget, BudgetAlert, Expense, NotFoundError, Session, ValidationError


class FinanceController(BaseController):
    def __init__(
        self, finance_repo: FinanceRepository, user_repo: UserRepository, clock: Clock
    ) -> None:
        self._finance_repo = finance_repo
        self._user_repo = user_repo
        self._clock = clock

    def _transaction(self):
        if hasattr(self._finance_repo, "transaction"):
            return self._finance_repo.transaction()
        return nullcontext()

    def _check_currency(self, owner_id: str) -> None:
        user = self._user_repo.get_by_id(owner_id)
        if user is None or user.currency is None:
            raise ValidationError({"currency": "Please select a currency in your profile first."})

    def _get_budget(self, session: Session, budget_id: str) -> Budget:
        budget = self._finance_repo.get_budget(budget_id)
        if budget is None:
            raise NotFoundError("Record not found.")
        self.require_owner(session, budget.owner_id)
        return budget

    def _get_expense(self, session: Session, expense_id: str) -> Expense:
        expense = self._finance_repo.get_expense(expense_id)
        if expense is None:
            raise NotFoundError("Record not found.")
        self.require_owner(session, expense.owner_id)
        return expense

    def list_budgets(self, session: Optional[Session]) -> list[dict]:
        session = self.require_active_session(session)
        budgets = self._finance_repo.list_budgets_by_owner(session.user_id)
        expenses = self._finance_repo.list_expenses_by_owner(session.user_id)
        result = []
        for budget in budgets:
            result.append(
                {
                    "budget": budget,
                    "total_spent": budget.calculate_total(expenses),
                    "remaining": budget.get_remaining(expenses),
                }
            )
        return result

    def _save_budget(self, budget: Budget) -> tuple[Budget, list[BudgetAlert]]:
        for other in self._finance_repo.list_budgets_by_owner(budget.owner_id):
            if budget.overlaps_with(other):
                raise ValidationError(
                    {
                        "category": "Overlapping budget already exists for this category and date range."
                    }
                )

        expenses = self._finance_repo.list_expenses_by_owner(budget.owner_id)
        alerts = budget.evaluate_alerts(expenses)
        self._finance_repo.save_budget(budget)
        return budget, alerts

    def add_budget(
        self,
        session: Optional[Session],
        amount: str | int | Decimal,
        start_date: date,
        end_date: date,
        threshold_percent: int,
        category: Optional[str] = "",
    ) -> tuple[Budget, list[BudgetAlert]]:
        session = self.require_active_session(session)
        with self._transaction():
            self._check_currency(session.user_id)
            budget = Budget(
                uuid.uuid4().hex,
                session.user_id,
                amount,
                start_date,
                end_date,
                threshold_percent,
                category,
            )
            return self._save_budget(budget)

    def edit_budget(
        self,
        session: Optional[Session],
        budget_id: str,
        amount: str | int | Decimal,
        start_date: date,
        end_date: date,
        threshold_percent: int,
        category: Optional[str] = "",
    ) -> tuple[Budget, list[BudgetAlert]]:
        session = self.require_active_session(session)
        with self._transaction():
            budget = self._get_budget(session, budget_id)
            self._check_currency(session.user_id)
            budget.edit_details(amount, start_date, end_date, threshold_percent, category)
            return self._save_budget(budget)

    def delete_budget(self, session: Optional[Session], budget_id: str) -> None:
        session = self.require_active_session(session)
        budget = self._get_budget(session, budget_id)
        self._finance_repo.delete_budget(budget.budget_id)

    def list_expenses(self, session: Optional[Session]) -> list[Expense]:
        session = self.require_active_session(session)
        return self._finance_repo.list_expenses_by_owner(session.user_id)

    def _update_alerts(self, owner_id: str) -> list[BudgetAlert]:
        # Moving an expense can affect both its old and new budgets.
        budgets = self._finance_repo.list_budgets_by_owner(owner_id)
        expenses = self._finance_repo.list_expenses_by_owner(owner_id)
        alerts = []
        for budget in budgets:
            alerts.extend(budget.evaluate_alerts(expenses))
            self._finance_repo.save_budget(budget)
        return alerts

    def add_expense(
        self,
        session: Optional[Session],
        amount: str | int | Decimal,
        expense_date: date,
        category: str,
        description: Optional[str] = "",
    ) -> tuple[Expense, list[BudgetAlert]]:
        session = self.require_active_session(session)
        with self._transaction():
            self._check_currency(session.user_id)
            expense = Expense(
                uuid.uuid4().hex,
                session.user_id,
                amount,
                expense_date,
                category,
                description,
                today=self._clock.today(),
            )
            self._finance_repo.save_expense(expense)
            return expense, self._update_alerts(session.user_id)

    def edit_expense(
        self,
        session: Optional[Session],
        expense_id: str,
        amount: str | int | Decimal,
        expense_date: date,
        category: str,
        description: Optional[str] = "",
    ) -> tuple[Expense, list[BudgetAlert]]:
        session = self.require_active_session(session)
        with self._transaction():
            expense = self._get_expense(session, expense_id)
            self._check_currency(session.user_id)
            expense.edit_details(
                amount, expense_date, category, description, today=self._clock.today()
            )
            self._finance_repo.save_expense(expense)
            return expense, self._update_alerts(session.user_id)

    def delete_expense(self, session: Optional[Session], expense_id: str) -> None:
        session = self.require_active_session(session)
        with self._transaction():
            expense = self._get_expense(session, expense_id)
            self._finance_repo.delete_expense(expense.expense_id)
            self._update_alerts(session.user_id)
