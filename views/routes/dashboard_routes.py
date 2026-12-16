from __future__ import annotations

from datetime import date
from typing import Optional

from flask import Blueprint, flash, render_template, request

from models.exceptions import ValidationError
from views.web_app import (
    get_clock,
    get_controllers,
    get_current_session,
    get_current_summary,
    login_required,
)

dashboard_bp = Blueprint("dashboard", __name__)


def _parse_required_date(raw: str, field: str, label: str, errors: dict[str, str]) -> Optional[date]:
    if not raw or not raw.strip():
        errors[field] = f"{label} is required."
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        errors[field] = f"Enter a valid {label.lower()}."
        return None


def _render_dashboard(
    *,
    activity_errors: Optional[dict[str, str]] = None,
    financial_errors: Optional[dict[str, str]] = None,
    goal_errors: Optional[dict[str, str]] = None,
    check_reminders: bool = False,
    status_code: int = 200,
):
    active = get_current_session()
    summary = get_current_summary()
    controllers = get_controllers()
    dash_ctrl = controllers["dashboard"]
    event_ctrl = controllers.get("event")

    if check_reminders and event_ctrl is not None and active is not None:
        for ev in event_ctrl.check_due_reminders(active):
            flash(
                f"Reminder: '{ev.title}' starts at {ev.start_time.strftime('%Y-%m-%d %H:%M')}.",
                "reminder",
            )

    overview = dash_ctrl.get_dashboard(active)
    activity_summary = dash_ctrl.get_activity_summary(active, summary)
    financial_summary = dash_ctrl.get_financial_summary(active, summary)
    goal_summary = dash_ctrl.get_goal_summary(active, summary)

    return (
        render_template(
            "dashboard.html",
            overview=overview,
            summary=summary,
            activity_summary=activity_summary,
            financial_summary=financial_summary,
            goal_summary=goal_summary,
            activity_errors=activity_errors or {},
            financial_errors=financial_errors or {},
            goal_errors=goal_errors or {},
        ),
        status_code,
    )


@dashboard_bp.get("/")
@dashboard_bp.get("/dashboard")
@login_required
def index():
    return _render_dashboard(check_reminders=True)


@dashboard_bp.post("/summaries/activity")
@login_required
def filter_activity():
    summary = get_current_summary()
    if request.form.get("action") == "clear":
        summary.clear_activity(get_clock().today())
        return _render_dashboard()

    errors: dict[str, str] = {}
    start_dt = _parse_required_date(
        request.form.get("activity_start_date", ""), "start_date", "Start date", errors
    )
    end_dt = _parse_required_date(
        request.form.get("activity_end_date", ""), "end_date", "End date", errors
    )
    if errors or start_dt is None or end_dt is None:
        return _render_dashboard(activity_errors=errors, status_code=422)

    try:
        summary.set_activity_filter(start_dt, end_dt)
    except ValidationError as exc:
        return _render_dashboard(activity_errors=exc.field_errors, status_code=422)

    return _render_dashboard()


@dashboard_bp.post("/summaries/financial")
@login_required
def filter_financial():
    summary = get_current_summary()
    if request.form.get("action") == "clear":
        summary.clear_financial(get_clock().today())
        return _render_dashboard()

    all_dates = request.form.get("financial_all_dates") in {"1", "true", "on", "yes"}
    category = request.form.get("financial_category", "")
    errors: dict[str, str] = {}
    start_dt: Optional[date] = None
    end_dt: Optional[date] = None

    if not all_dates:
        start_dt = _parse_required_date(
            request.form.get("financial_start_date", ""), "start_date", "Start date", errors
        )
        end_dt = _parse_required_date(
            request.form.get("financial_end_date", ""), "end_date", "End date", errors
        )
        if errors or start_dt is None or end_dt is None:
            return _render_dashboard(financial_errors=errors, status_code=422)

    try:
        summary.set_financial_filter(
            start_date=start_dt,
            end_date=end_dt,
            all_dates=all_dates,
            category=category,
        )
    except ValidationError as exc:
        return _render_dashboard(financial_errors=exc.field_errors, status_code=422)

    return _render_dashboard()


@dashboard_bp.post("/summaries/goals")
@login_required
def filter_goals():
    summary = get_current_summary()
    if request.form.get("action") == "clear":
        summary.clear_goal()
        return _render_dashboard()

    goal_filter = request.form.get("goal_filter", "")
    try:
        summary.set_goal_filter(goal_filter)
    except ValidationError as exc:
        return _render_dashboard(goal_errors=exc.field_errors, status_code=422)

    return _render_dashboard()
