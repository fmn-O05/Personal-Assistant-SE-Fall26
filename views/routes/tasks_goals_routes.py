"""Productivity forms adapt HTML input to the team controller API."""

from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for

from models.enums import TaskPriority, TaskStatus
from models.exceptions import ValidationError
from views.web_app import get_controllers, get_current_session, login_required

tasks_goals_bp = Blueprint("tasks_goals", __name__)


@tasks_goals_bp.get("/productivity")
@login_required
def index():
    return page("goal" if request.args.get("tab") == "goals" else "task")


@tasks_goals_bp.before_request
def check_availability():
    if get_current_session() and get_controllers().get("task_goal") is None:
        return render_template("tasks_goals.html", unavailable=True), 503


def page(kind, errors=None, operation=None, record_id=None):
    controller = get_controllers()["task_goal"]
    active = get_current_session()
    records = controller.list_tasks(active) if kind == "task" else controller.list_goals(active)
    return render_template(
        "tasks_goals.html",
        kind=kind,
        records=list(records),
        errors=errors or {},
        operation=operation,
        selected=record_id,
        priorities=TaskPriority,
        statuses=TaskStatus,
    )


def details(kind):
    form = request.form
    field = "due_date" if kind == "task" else "target_date"
    value = form.get(field, "")
    try:
        day = date.fromisoformat(value) if value else None
    except ValueError:
        # Never interpret an invalid optional date as a request to erase it.
        errors = {field: "Enter a valid date."}
        if not form.get("title", "").strip():
            errors["title"] = "Enter a title."
        if kind == "task" and form.get("priority") not in [item.value for item in TaskPriority]:
            errors["priority"] = "Select a priority."
        raise ValidationError(errors) from None
    fields = {"title": form.get("title", ""), field: day}
    if kind == "task":
        fields["priority"] = form.get("priority", "")
    return fields


def progress_value():
    raw = request.form.get("progress", "").strip()
    if not raw.isascii() or not raw.isdigit() or len(raw) > 3:
        raise ValidationError({"progress": "Enter a whole number from 0 to 100."})
    return int(raw)


def submit(kind, action, method, record_id=None):
    """Only route functions choose the controller method and record type."""
    args = [get_current_session()]
    if record_id is not None:
        args.append(record_id)
    try:
        if action in ("add", "edit"):
            method(*args, **details(kind))
        elif action == "status":
            method(*args, request.form.get("status", ""))
        elif action == "progress":
            method(*args, progress_value())
        else:
            method(*args)
    except ValidationError as exc:
        return page(kind, exc.field_errors, action, record_id), 422
    result = "deleted" if action == "delete" else "saved"
    flash(f"{kind.capitalize()} {result}.", "success")
    return redirect(url_for("tasks_goals.index", tab=kind + "s"), 303)


@tasks_goals_bp.post("/tasks/add")
@login_required
def add_task():
    return submit("task", "add", get_controllers()["task_goal"].add_task)


@tasks_goals_bp.post("/tasks/<task_id>/edit")
@login_required
def edit_task(task_id):
    return submit("task", "edit", get_controllers()["task_goal"].edit_task, task_id)


@tasks_goals_bp.post("/tasks/<task_id>/status")
@login_required
def update_task_status(task_id):
    return submit("task", "status", get_controllers()["task_goal"].update_task_status, task_id)


@tasks_goals_bp.post("/tasks/<task_id>/delete")
@login_required
def delete_task(task_id):
    return submit("task", "delete", get_controllers()["task_goal"].delete_task, task_id)


@tasks_goals_bp.post("/goals/add")
@login_required
def add_goal():
    return submit("goal", "add", get_controllers()["task_goal"].add_goal)


@tasks_goals_bp.post("/goals/<goal_id>/edit")
@login_required
def edit_goal(goal_id):
    return submit("goal", "edit", get_controllers()["task_goal"].edit_goal, goal_id)


@tasks_goals_bp.post("/goals/<goal_id>/progress")
@login_required
def update_goal_progress(goal_id):
    return submit("goal", "progress", get_controllers()["task_goal"].update_goal_progress, goal_id)


@tasks_goals_bp.post("/goals/<goal_id>/delete")
@login_required
def delete_goal(goal_id):
    return submit("goal", "delete", get_controllers()["task_goal"].delete_goal, goal_id)
