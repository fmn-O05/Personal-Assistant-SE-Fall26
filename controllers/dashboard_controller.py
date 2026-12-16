from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Optional

from controllers.base_controller import BaseController
from interfaces import Clock, FinanceRepository, ProductivityRepository, ScheduleRepository
from models.dashboard import DashboardSummary
from models.enums import GoalFilter
from models.person import Session
from models.schedule import Appointment, Event, ScheduleItem


class DashboardController(BaseController):
    """Handles FR15-FR16: 7-day Dashboard overview and 3 independent summary views."""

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

    def get_dashboard_data(self, session: Optional[Session]) -> dict[str, Any]:
        active_session = self.require_active_session(session)
        user_id = active_session.user_id
        now = self._clock.now()
        today = now.date()
        window_end = datetime.combine(today + timedelta(days=7), datetime.min.time())

        appointments = self._schedule_repo.list_appointments_by_owner(user_id)
        events = self._schedule_repo.list_events_by_owner(user_id)
        schedule_items: list[ScheduleItem] = [*appointments, *events]

        upcoming_schedule = sorted(
            [item for item in schedule_items if item.is_upcoming(now, window_end)],
            key=lambda item: item.start_time,
        )
        upcoming_appointments = sorted(
            [item for item in appointments if item.is_upcoming(now, window_end)],
            key=lambda item: item.start_time,
        )
        upcoming_events = sorted(
            [item for item in events if item.is_upcoming(now, window_end)],
            key=lambda item: item.start_time,
        )

        tasks = self._productivity_repo.list_tasks_by_owner(user_id)
        pending_tasks = sorted(
            [task for task in tasks if task.is_pending()],
            key=lambda task: task.due_date,
        )

        goals = self._productivity_repo.list_goals_by_owner(user_id)
        active_goals = [goal for goal in goals if goal.is_active()]

        budgets = self._finance_repo.list_budgets_by_owner(user_id)
        expenses = self._finance_repo.list_expenses_by_owner(user_id)
        current_budgets = []
        for budget in budgets:
            if budget.is_current(today):
                spent = budget.calculate_total(expenses)
                remaining = budget.get_remaining(expenses)
                current_budgets.append(
                    {
                        "budget": budget,
                        "spent": spent,
                        "remaining": remaining,
                    }
                )

        return {
            "now": now,
            "today": today,
            "window_end": window_end,
            "upcoming_schedule": upcoming_schedule,
            "upcoming_appointments": upcoming_appointments,
            "upcoming_events": upcoming_events,
            "pending_tasks": pending_tasks,
            "active_goals": active_goals,
            "current_budgets": current_budgets,
        }

    def get_summaries(
        self,
        session: Optional[Session],
        summary: DashboardSummary,
    ) -> dict[str, Any]:
        active_session = self.require_active_session(session)
        self.require_owner(active_session, summary.owner_id)
        user_id = active_session.user_id

        # 1) Activity summary (inclusive date range on start_time.date())
        appointments = self._schedule_repo.list_appointments_by_owner(user_id)
        events = self._schedule_repo.list_events_by_owner(user_id)
        filtered_appointments = sorted(
            [
                appt
                for appt in appointments
                if summary.activity_start_date <= appt.start_time.date() <= summary.activity_end_date
            ],
            key=lambda item: item.start_time,
        )
        filtered_events = sorted(
            [
                ev
                for ev in events
                if summary.activity_start_date <= ev.start_time.date() <= summary.activity_end_date
            ],
            key=lambda item: item.start_time,
        )
        activity_items: list[Appointment | Event] = sorted(
            [*filtered_appointments, *filtered_events],
            key=lambda item: item.start_time,
        )

        # 2) Financial summary (independent date range + optional category filter)
        all_expenses = self._finance_repo.list_expenses_by_owner(user_id)
        norm_cat = summary.normalized_financial_category()
        filtered_expenses = []
        for exp in sorted(all_expenses, key=lambda item: item.date):
            if not summary.financial_all_dates:
                if summary.financial_start_date is not None and exp.date < summary.financial_start_date:
                    continue
                if summary.financial_end_date is not None and exp.date > summary.financial_end_date:
                    continue
            if norm_cat and exp.get_normalized_category() != norm_cat:
                continue
            filtered_expenses.append(exp)

        financial_total = sum((exp.amount for exp in filtered_expenses), Decimal("0"))

        # 3) Goal summary (Active / Completed / All)
        all_goals = self._productivity_repo.list_goals_by_owner(user_id)
        if summary.goal_filter == GoalFilter.ACTIVE:
            filtered_goals = [goal for goal in all_goals if goal.is_active()]
        elif summary.goal_filter == GoalFilter.COMPLETED:
            filtered_goals = [goal for goal in all_goals if goal.is_completed()]
        else:
            filtered_goals = list(all_goals)

        return {
            "summary": summary,
            "activity": {
                "start_date": summary.activity_start_date,
                "end_date": summary.activity_end_date,
                "appointments": filtered_appointments,
                "events": filtered_events,
                "items": activity_items,
            },
            "financial": {
                "start_date": summary.financial_start_date,
                "end_date": summary.financial_end_date,
                "all_dates": summary.financial_all_dates,
                "category": summary.financial_category,
                "expenses": filtered_expenses,
                "total_spent": financial_total,
            },
            "goals": {
                "filter": summary.goal_filter,
                "items": filtered_goals,
            },
        }

    def update_activity_filter(
        self,
        session: Optional[Session],
        summary: DashboardSummary,
        start_date: date,
        end_date: date,
    ) -> DashboardSummary:
        active_session = self.require_active_session(session)
        self.require_owner(active_session, summary.owner_id)
        summary.set_activity_filter(start_date=start_date, end_date=end_date)
        return summary

    def clear_activity_filter(
        self,
        session: Optional[Session],
        summary: DashboardSummary,
    ) -> DashboardSummary:
        active_session = self.require_active_session(session)
        self.require_owner(active_session, summary.owner_id)
        summary.clear_activity(self._clock.today())
        return summary

    def update_financial_filter(
        self,
        session: Optional[Session],
        summary: DashboardSummary,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        all_dates: bool = False,
        category: Optional[str] = "",
    ) -> DashboardSummary:
        active_session = self.require_active_session(session)
        self.require_owner(active_session, summary.owner_id)
        summary.set_financial_filter(
            start_date=start_date,
            end_date=end_date,
            all_dates=all_dates,
            category=category,
        )
        return summary

    def clear_financial_filter(
        self,
        session: Optional[Session],
        summary: DashboardSummary,
    ) -> DashboardSummary:
        active_session = self.require_active_session(session)
        self.require_owner(active_session, summary.owner_id)
        summary.clear_financial(self._clock.today())
        return summary

    def update_goal_filter(
        self,
        session: Optional[Session],
        summary: DashboardSummary,
        goal_filter: GoalFilter | str,
    ) -> DashboardSummary:
        active_session = self.require_active_session(session)
        self.require_owner(active_session, summary.owner_id)
        summary.set_goal_filter(goal_filter)
        return summary

    def clear_goal_filter(
        self,
        session: Optional[Session],
        summary: DashboardSummary,
    ) -> DashboardSummary:
        active_session = self.require_active_session(session)
        self.require_owner(active_session, summary.owner_id)
        summary.clear_goal()
        return summary
