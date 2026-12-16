"""Task and goal HTTP adapters. Controllers enforce ownership and domain rules."""
from datetime import date

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from models.enums import TaskPriority, TaskStatus
from models.exceptions import ValidationError
from .auth_routes import services, signed_in

bp = Blueprint("tasks_goals", __name__)


def page(kind, errors=None, operation=None, record_id=None):
  controller = services()["task_goal"]
  records = controller.list_tasks(g.active) if kind == "task" else controller.list_goals(g.active)
  return render_template(
    "tasks_goals.html", kind=kind, records=list(records), errors=errors or {},
    operation=operation, selected=record_id, priorities=TaskPriority, statuses=TaskStatus,
  )


@bp.get("/tasks")
@signed_in
def tasks():
  return page("task")


@bp.get("/goals")
@signed_in
def goals():
  return page("goal")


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


@bp.post("/tasks")
@bp.post("/tasks/<record_id>")
@signed_in
def save_task(record_id=None):
  return save("task", record_id)


@bp.post("/goals")
@bp.post("/goals/<record_id>")
@signed_in
def save_goal(record_id=None):
  return save("goal", record_id)


def save(kind, record_id):
  controller = services()["task_goal"]
  action = request.form.get("action")
  try:
    if action == "create" and record_id is None:
      create = controller.create_task if kind == "task" else controller.create_goal
      create(g.active, **details(kind))
    elif not record_id:
      abort(400)
    elif action == "edit":
      edit = controller.edit_task if kind == "task" else controller.edit_goal
      edit(g.active, record_id, **details(kind))
    elif action == "delete":
      delete = controller.delete_task if kind == "task" else controller.delete_goal
      delete(g.active, record_id)
    elif action == "status" and kind == "task":
      controller.update_task_status(g.active, record_id, request.form.get("status", ""))
    elif action == "progress" and kind == "goal":
      try:
        progress = int(request.form.get("progress", ""))
      except ValueError:
        raise ValidationError({"progress": "Enter a whole number from 0 to 100."}) from None
      controller.update_goal_progress(g.active, record_id, progress)
    else:
      abort(400)
  except ValidationError as exc:
    return page(kind, exc.field_errors, action, record_id), 422
  result = "deleted" if action == "delete" else "saved"
  flash(f"{kind.capitalize()} {result}.", "success")
  return redirect(url_for(f"tasks_goals.{kind}s"), 303)
