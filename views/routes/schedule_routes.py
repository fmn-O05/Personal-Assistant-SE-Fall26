from __future__ import annotations

from datetime import datetime
from typing import Optional

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for

from models.enums import ReminderOption
from models.exceptions import AuthorizationError, ConflictError, NotFoundError, ValidationError
from views.web_app import get_controllers, get_current_session, login_required

schedule_bp = Blueprint("schedule", __name__)


def _parse_dt(raw: Optional[str], field: str, label: str, errors: dict[str, str], required: bool = True) -> Optional[datetime]:
    if raw is None or not raw.strip():
        if required:
            errors[field] = f"{label} is required."
        return None
    try:
        parsed = datetime.fromisoformat(raw.strip())
    except ValueError:
        errors[field] = f"Enter a valid {label.lower()}."
        return None
    if parsed.tzinfo is not None:
        errors[field] = f"Enter a valid local {label.lower()}."
        return None
    return parsed


def _is_confirmed_conflict(form) -> bool:
    if form.get("action") != "confirm":
        return False
    conf_start = form.get("confirmed_start_time", "")
    conf_end = form.get("confirmed_end_time", "")
    return bool(conf_start and conf_end and form.get("start_time", "") == conf_start and form.get("end_time", "") == conf_end)


def _flash_due(ev) -> None:
    flash(f"Reminder: '{ev.title}' starts at {ev.start_time.strftime('%Y-%m-%d %H:%M')}.", "reminder")


def _render_schedule(
    *,
    appt_errors: Optional[dict[str, str]] = None,
    appt_form: Optional[dict[str, str]] = None,
    appt_conflicts: Optional[list] = None,
    appt_edit_id: Optional[str] = None,
    event_errors: Optional[dict[str, str]] = None,
    event_form: Optional[dict[str, str]] = None,
    event_edit_id: Optional[str] = None,
    status_code: int = 200,
):
    active = get_current_session()
    controllers = get_controllers()
    for ev in controllers["event"].check_due_reminders(active):
        _flash_due(ev)
    return (
        render_template(
            "schedule.html",
            appointments=controllers["appointment"].list_appointments(active),
            events=controllers["event"].list_events(active),
            reminder_options=[opt.value for opt in ReminderOption],
            appt_errors=appt_errors or {},
            appt_form=appt_form or {},
            appt_conflicts=appt_conflicts or [],
            appt_edit_id=appt_edit_id,
            event_errors=event_errors or {},
            event_form=event_form or {},
            event_edit_id=event_edit_id,
        ),
        status_code,
    )


def _save_appointment(item_id: Optional[str] = None):
    if request.form.get("action", "save") == "cancel":
        flash("Appointment update cancelled." if item_id else "Appointment creation cancelled.", "success")
        return redirect(url_for("schedule.index"))
    form_data = {
        "title": request.form.get("title", ""),
        "start_time": request.form.get("start_time", ""),
        "end_time": request.form.get("end_time", ""),
    }
    errors: dict[str, str] = {}
    start_dt = _parse_dt(form_data["start_time"], "start_time", "Start time", errors)
    end_dt = _parse_dt(form_data["end_time"], "end_time", "End time", errors)
    if errors or start_dt is None or end_dt is None:
        if not form_data["title"].strip():
            errors["title"] = "Title cannot be blank."
        return _render_schedule(appt_errors=errors, appt_form=form_data, appt_edit_id=item_id, status_code=422)
    ctrl = get_controllers()["appointment"]
    confirm = _is_confirmed_conflict(request.form)
    try:
        if item_id is None:
            ctrl.add_appointment(get_current_session(), form_data["title"], start_dt, end_dt, confirm_conflict=confirm)
            flash("Appointment saved.", "success")
        else:
            ctrl.edit_appointment(get_current_session(), item_id, form_data["title"], start_dt, end_dt, confirm_conflict=confirm)
            flash("Appointment updated.", "success")
        return redirect(url_for("schedule.index"))
    except (NotFoundError, AuthorizationError):
        flash("Access denied.", "error")
        return redirect(url_for("schedule.index"))
    except ValidationError as exc:
        return _render_schedule(appt_errors=exc.field_errors, appt_form=form_data, appt_edit_id=item_id, status_code=422)
    except ConflictError as exc:
        return _render_schedule(appt_form=form_data, appt_conflicts=exc.conflicts, appt_edit_id=item_id, status_code=409)


def _save_event(item_id: Optional[str] = None):
    form_data = {
        "title": request.form.get("title", ""),
        "start_time": request.form.get("start_time", ""),
        "end_time": request.form.get("end_time", ""),
        "reminder_option": request.form.get("reminder_option", ReminderOption.NONE.value),
    }
    errors: dict[str, str] = {}
    start_dt = _parse_dt(form_data["start_time"], "start_time", "Start time", errors)
    end_dt = _parse_dt(form_data["end_time"], "end_time", "End time", errors, required=False)
    if errors or start_dt is None:
        if not form_data["title"].strip():
            errors["title"] = "Title cannot be blank."
        return _render_schedule(event_errors=errors, event_form=form_data, event_edit_id=item_id, status_code=422)
    ctrl = get_controllers()["event"]
    try:
        if item_id is None:
            _, due_event = ctrl.add_event(get_current_session(), form_data["title"], start_dt, end_dt, form_data["reminder_option"])
            flash("Event saved.", "success")
        else:
            _, due_event = ctrl.edit_event(get_current_session(), item_id, form_data["title"], start_dt, end_dt, form_data["reminder_option"])
            flash("Event updated.", "success")
        if due_event is not None:
            _flash_due(due_event)
        return redirect(url_for("schedule.index"))
    except (NotFoundError, AuthorizationError):
        flash("Access denied.", "error")
        return redirect(url_for("schedule.index"))
    except ValidationError as exc:
        return _render_schedule(event_errors=exc.field_errors, event_form=form_data, event_edit_id=item_id, status_code=422)


@schedule_bp.get("/schedule")
@login_required
def index():
    active = get_current_session()
    controllers = get_controllers()
    appt_edit_id = request.args.get("edit_appointment") or None
    event_edit_id = request.args.get("edit_event") or None
    appt_form: dict[str, str] = {}
    event_form: dict[str, str] = {}
    try:
        if appt_edit_id:
            a = controllers["appointment"].get_appointment(active, appt_edit_id)
            appt_form = {"title": a.title, "start_time": a.start_time.strftime("%Y-%m-%dT%H:%M"), "end_time": a.end_time.strftime("%Y-%m-%dT%H:%M")}
        if event_edit_id:
            e = controllers["event"].get_event(active, event_edit_id)
            event_form = {
                "title": e.title,
                "start_time": e.start_time.strftime("%Y-%m-%dT%H:%M"),
                "end_time": e.end_time.strftime("%Y-%m-%dT%H:%M") if e.end_time else "",
                "reminder_option": e.reminder.option.value if e.reminder else ReminderOption.NONE.value,
            }
    except (NotFoundError, AuthorizationError):
        flash("Access denied.", "error")
        return redirect(url_for("schedule.index"))
    return _render_schedule(appt_form=appt_form, appt_edit_id=appt_edit_id, event_form=event_form, event_edit_id=event_edit_id)


@schedule_bp.post("/appointments/add")
@login_required
def add_appointment():
    return _save_appointment()


@schedule_bp.post("/appointments/<item_id>/edit")
@login_required
def edit_appointment(item_id: str):
    return _save_appointment(item_id)


@schedule_bp.post("/appointments/<item_id>/delete")
@login_required
def delete_appointment(item_id: str):
    try:
        get_controllers()["appointment"].delete_appointment(get_current_session(), item_id)
        flash("Appointment deleted.", "success")
    except (NotFoundError, AuthorizationError):
        flash("Access denied.", "error")
    return redirect(url_for("schedule.index"))


@schedule_bp.post("/events/add")
@login_required
def add_event():
    return _save_event()


@schedule_bp.post("/events/<item_id>/edit")
@login_required
def edit_event(item_id: str):
    return _save_event(item_id)


@schedule_bp.post("/events/<item_id>/delete")
@login_required
def delete_event(item_id: str):
    try:
        get_controllers()["event"].delete_event(get_current_session(), item_id)
        flash("Event deleted.", "success")
    except (NotFoundError, AuthorizationError):
        flash("Access denied.", "error")
    return redirect(url_for("schedule.index"))


@schedule_bp.get("/api/reminders/due")
def api_due_reminders():
    active = get_current_session()
    if active is None:
        return jsonify({"reminders": []}), 200
    payload = [
        {"event_id": ev.item_id, "title": ev.title, "start_time": ev.start_time.strftime("%Y-%m-%d %H:%M")}
        for ev in get_controllers()["event"].check_due_reminders(active)
    ]
    return jsonify({"reminders": payload}), 200
