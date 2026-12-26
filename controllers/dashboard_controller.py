from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Optional

from controllers.base_controller import BaseController
from interfaces import Clock, FinanceRepository, ProductivityRepository, ScheduleRepository
from models.dashboard import DashboardSummary
from models.enums import GoalFilter
from models.person import Session


class DashboardController(BaseController):
    def __init__(
        self,
        schedule_repo: ScheduleRepository,
        productivity_repo: ProductivityRepository,
        finance_repo: FinanceRepository,
        clock: Clock,
    ) -> None:
        self._schedule_repo = schedule_repo
        self._productivity_repo = productivity_repo
        self._finance_repo = finance_repo
        self._clock = clock

    def _authorized_summary(self, session: Optional[Session], summary: DashboardSummary) -> Session:
        active = self.require_active_session(session)
        self.require_owner(active, summary.owner_id)
        return active

    def get_dashboard(self, session: Optional[Session]) -> dict[str, Any]:
        user_id = self.require_active_session(session).user_id
        now = self._clock.now()
        today = now.date()
        window_end = datetime.combine(today + timedelta(days=7), datetime.min.time())
        expenses = self._finance_repo.list_expenses_by_owner(user_id)
        return {
            "upcoming_appointments": sorted(
                [a for a in self._schedule_repo.list_appointments_by_owner(user_id) if a.is_upcoming(now, window_end)],
                key=lambda item: item.start_time,
            ),
            "upcoming_events": sorted(
                [e for e in self._schedule_repo.list_events_by_owner(user_id) if e.is_upcoming(now, window_end)],
                key=lambda item: item.start_time,
            ),
            "pending_tasks": sorted(
                [t for t in self._productivity_repo.list_tasks_by_owner(user_id) if t.is_pending()],
                key=lambda task: task.due_date,
            ),
            "active_goals": [g for g in self._productivity_repo.list_goals_by_owner(user_id) if g.is_active()],
            "current_budgets": [
                {"budget": b, "total_spent": b.calculate_total(expenses), "remaining": b.get_remaining(expenses)}
                for b in self._finance_repo.list_budgets_by_owner(user_id)
                if b.is_current(today)
            ],
        }

    def get_activity_summary(self, session: Optional[Session], summary: DashboardSummary) -> dict[str, Any]:
        user_id = self._authorized_summary(session, summary).user_id
        start, end = summary.activity_start_date, summary.activity_end_date
        return {
            "appointments": sorted(
                [a for a in self._schedule_repo.list_appointments_by_owner(user_id) if start <= a.start_time.date() <= end],
                key=lambda item: item.start_time,
            ),
            "events": sorted(
                [e for e in self._schedule_repo.list_events_by_owner(user_id) if start <= e.start_time.date() <= end],
                key=lambda item: item.start_time,
            ),
            "tasks": sorted(
                [t for t in self._productivity_repo.list_tasks_by_owner(user_id) if start <= t.due_date <= end],
                key=lambda item: item.due_date,
            ),
        }

    def get_financial_summary(self, session: Optional[Session], summary: DashboardSummary) -> dict[str, Any]:
        user_id = self._authorized_summary(session, summary).user_id
        norm_cat = summary.normalized_financial_category()
        filtered = []
        for exp in sorted(self._finance_repo.list_expenses_by_owner(user_id), key=lambda item: item.date):
            if not summary.financial_all_dates:
                if summary.financial_start_date is not None and exp.date < summary.financial_start_date:
                    continue
                if summary.financial_end_date is not None and exp.date > summary.financial_end_date:
                    continue
            if norm_cat and exp.get_normalized_category() != norm_cat:
                continue
            filtered.append(exp)
        return {"expenses": filtered, "total": sum((e.amount for e in filtered), Decimal("0"))}

    def get_goal_summary(self, session: Optional[Session], summary: DashboardSummary) -> dict[str, Any]:
        user_id = self._authorized_summary(session, summary).user_id
        goals = self._productivity_repo.list_goals_by_owner(user_id)
        if summary.goal_filter == GoalFilter.ACTIVE:
            return {"goals": [g for g in goals if g.is_active()]}
        if summary.goal_filter == GoalFilter.COMPLETED:
            return {"goals": [g for g in goals if g.is_completed()]}
        return {"goals": list(goals)}

    def update_activity_filter(
        self, session: Optional[Session], summary: DashboardSummary, start_date: date, end_date: date,
    ) -> DashboardSummary:
        self._authorized_summary(session, summary)
        summary.set_activity_filter(start_date=start_date, end_date=end_date)
        return summary

    def clear_activity_filter(self, session: Optional[Session], summary: DashboardSummary) -> DashboardSummary:
        self._authorized_summary(session, summary)
        summary.clear_activity(self._clock.today())
        return summary

    def update_financial_filter(
        self, session: Optional[Session], summary: DashboardSummary,
        start_date: Optional[date] = None, end_date: Optional[date] = None,
        all_dates: bool = False, category: Optional[str] = "",
    ) -> DashboardSummary:
        self._authorized_summary(session, summary)
        summary.set_financial_filter(start_date=start_date, end_date=end_date, all_dates=all_dates, category=category)
        return summary

    def clear_financial_filter(self, session: Optional[Session], summary: DashboardSummary) -> DashboardSummary:
        self._authorized_summary(session, summary)
        summary.clear_financial(self._clock.today())
        return summary

    def update_goal_filter(
        self, session: Optional[Session], summary: DashboardSummary, goal_filter: GoalFilter | str,
    ) -> DashboardSummary:
        self._authorized_summary(session, summary)
        summary.set_goal_filter(goal_filter)
        return summary

    def clear_goal_filter(self, session: Optional[Session], summary: DashboardSummary) -> DashboardSummary:
        self._authorized_summary(session, summary)
        summary.clear_goal()
        return summary
