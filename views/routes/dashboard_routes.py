from __future__ import annotations

from datetime import date
from typing import Optional

from flask import Blueprint, flash, redirect, render_template, request, url_for

from models.dashboard import current_month_bounds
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
    activity_form: Optional[dict[str, str]] = None,
    financial_form: Optional[dict[str, str]] = None,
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
            activity_form=activity_form,
            financial_form=financial_form,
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
    active = get_current_session()
    summary = get_current_summary()
    dash_ctrl = get_controllers()["dashboard"]
    if request.form.get("action") == "clear":
        dash_ctrl.clear_activity_filter(active, summary)
        return redirect(url_for("dashboard.index"), 303)

    form_data = {
        "start_date": request.form.get("activity_start_date", ""),
        "end_date": request.form.get("activity_end_date", ""),
    }
    errors: dict[str, str] = {}
    start_dt = _parse_required_date(form_data["start_date"], "start_date", "Start date", errors)
    end_dt = _parse_required_date(form_data["end_date"], "end_date", "End date", errors)
    if errors or start_dt is None or end_dt is None:
        return _render_dashboard(activity_errors=errors, activity_form=form_data, status_code=422)

    try:
        dash_ctrl.update_activity_filter(active, summary, start_dt, end_dt)
    except ValidationError as exc:
        return _render_dashboard(activity_errors=exc.field_errors, activity_form=form_data, status_code=422)

    return redirect(url_for("dashboard.index"), 303)


@dashboard_bp.post("/summaries/financial")
@login_required
def filter_financial():
    active = get_current_session()
    summary = get_current_summary()
    dash_ctrl = get_controllers()["dashboard"]
    if request.form.get("action") == "clear":
        dash_ctrl.clear_financial_filter(active, summary)
        return redirect(url_for("dashboard.index"), 303)

    all_dates = request.form.get("financial_all_dates") in {"1", "true", "on", "yes"}
    form_data = {
        "start_date": request.form.get("financial_start_date", ""),
        "end_date": request.form.get("financial_end_date", ""),
        "category": request.form.get("financial_category", ""),
        "all_dates": "1" if all_dates else "",
    }
    errors: dict[str, str] = {}
    start_dt: Optional[date] = None
    end_dt: Optional[date] = None

    if not all_dates:
        # Unchecking "All dates" with blank date fields restores the current month defaults.
        if not form_data["start_date"].strip() and not form_data["end_date"].strip():
            start_dt, end_dt = current_month_bounds(get_clock().today())
        else:
            start_dt = _parse_required_date(form_data["start_date"], "start_date", "Start date", errors)
            end_dt = _parse_required_date(form_data["end_date"], "end_date", "End date", errors)
            if errors or start_dt is None or end_dt is None:
                return _render_dashboard(financial_errors=errors, financial_form=form_data, status_code=422)

    try:
        dash_ctrl.update_financial_filter(
            active,
            summary,
            start_date=start_dt,
            end_date=end_dt,
            all_dates=all_dates,
            category=form_data["category"],
        )
    except ValidationError as exc:
        return _render_dashboard(financial_errors=exc.field_errors, financial_form=form_data, status_code=422)

    return redirect(url_for("dashboard.index"), 303)


@dashboard_bp.post("/summaries/goals")
@login_required
def filter_goals():
    active = get_current_session()
    summary = get_current_summary()
    dash_ctrl = get_controllers()["dashboard"]
    if request.form.get("action") == "clear":
        dash_ctrl.clear_goal_filter(active, summary)
        return redirect(url_for("dashboard.index"), 303)

    goal_filter = request.form.get("goal_filter", "")
    try:
        dash_ctrl.update_goal_filter(active, summary, goal_filter)
    except ValidationError as exc:
        return _render_dashboard(goal_errors=exc.field_errors, status_code=422)

    return redirect(url_for("dashboard.index"), 303)
