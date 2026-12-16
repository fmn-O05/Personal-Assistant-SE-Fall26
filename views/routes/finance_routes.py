from __future__ import annotations

import secrets
from datetime import date

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for

from models import AuthorizationError, BudgetAlertType, NotFoundError, ValidationError
from views.web_app import get_clock, get_controllers, get_current_session, login_required

finance_bp = Blueprint("finance", __name__)


@finance_bp.before_request
@login_required
def load_finance():
    g.finance = get_controllers()["finance"]
    g.user_session = get_current_session()
    g.today = get_clock().today()

    if request.method == "POST":
        token = request.form.get("csrf_token", "")
        if (
            not token
            or not token.isascii()
            or not secrets.compare_digest(token, session.get("finance_csrf", ""))
        ):
            abort(400, "Reload the page and try again.")
    elif "finance_csrf" not in session:
        session["finance_csrf"] = secrets.token_urlsafe(32)


@finance_bp.errorhandler(AuthorizationError)
@finance_bp.errorhandler(NotFoundError)
def access_denied(error):
    return "Access denied.", 403


def show_form(form, record_id, values, errors=None):
    return render_template(
        "finance.html",
        form=form,
        record_id=record_id,
        values=values,
        errors=errors or {},
    ), (422 if errors else 200)


@finance_bp.get("/finance")
def index():
    form = request.args.get("form", "")
    record_id = request.args.get("id")
    if not form:
        return render_template(
            "finance.html",
            form="",
            budgets=g.finance.list_budgets(g.user_session),
            expenses=g.finance.list_expenses(g.user_session),
        )

    if form in ("budget", "expense") and not record_id:
        return show_form(form, None, {"date": g.today.isoformat()})

    if not record_id:
        abort(400)
    if form in ("budget", "delete_budget"):
        for row in g.finance.list_budgets(g.user_session):
            budget = row["budget"]
            if budget.budget_id == record_id:
                return show_form(
                    form,
                    record_id,
                    {
                        "amount": budget.amount,
                        "category": budget.category,
                        "start_date": budget.start_date,
                        "end_date": budget.end_date,
                        "threshold_percent": budget.threshold_percent,
                    },
                )
    elif form in ("expense", "delete_expense"):
        for expense in g.finance.list_expenses(g.user_session):
            if expense.expense_id == record_id:
                return show_form(
                    form,
                    record_id,
                    {
                        "amount": expense.amount,
                        "date": expense.date,
                        "category": expense.category,
                        "description": expense.description,
                    },
                )
    else:
        abort(400)
    raise NotFoundError()


def saved(message, alerts=()):
    flash(message, "success")
    for alert in alerts:
        if alert.alert_type == BudgetAlertType.THRESHOLD:
            status = f"reached the {alert.threshold_percent}% threshold"
        else:
            status = "is over budget"
        flash(
            f"{alert.budget_label} {status}. Spent {alert.total_spent:.2f} of {alert.budget_amount:.2f}.",
            alert.alert_type.value,
        )
    return redirect(url_for("finance.index"), code=303)


def read_date(values, field, errors):
    try:
        return date.fromisoformat(values.get(field, ""))
    except ValueError:
        errors[field] = "Enter a valid date."
        return None


@finance_bp.post("/budgets/add")
@finance_bp.post("/budgets/<budget_id>/edit", endpoint="edit_budget")
def add_budget(budget_id=None):
    values = request.form
    errors = {}
    start = read_date(values, "start_date", errors)
    end = read_date(values, "end_date", errors)
    try:
        threshold = int(values.get("threshold_percent", ""))
    except ValueError:
        threshold = None
        errors["threshold_percent"] = "Enter a whole number from 1 to 100."

    amount = values.get("amount", "")
    category = values.get("category", "")
    try:
        if budget_id is None:
            _, alerts = g.finance.add_budget(
                g.user_session, amount, start, end, threshold, category
            )
        else:
            _, alerts = g.finance.edit_budget(
                g.user_session, budget_id, amount, start, end, threshold, category
            )
    except ValidationError as exc:
        return show_form("budget", budget_id, values, {**exc.field_errors, **errors})
    return saved("Budget saved.", alerts)


@finance_bp.post("/budgets/<budget_id>/delete")
def delete_budget(budget_id):
    g.finance.delete_budget(g.user_session, budget_id)
    return saved("Budget deleted. Your expenses have been kept.")


@finance_bp.post("/expenses/add")
@finance_bp.post("/expenses/<expense_id>/edit", endpoint="edit_expense")
def add_expense(expense_id=None):
    values = request.form.to_dict()
    values.setdefault("date", values.get("expense_date", ""))
    errors = {}
    expense_date = read_date(values, "date", errors)
    amount = values.get("amount", "")
    category = values.get("category", "")
    description = values.get("description", "")

    try:
        if expense_id is None:
            _, alerts = g.finance.add_expense(
                g.user_session, amount, expense_date, category, description
            )
        else:
            _, alerts = g.finance.edit_expense(
                g.user_session, expense_id, amount, expense_date, category, description
            )
    except ValidationError as exc:
        return show_form("expense", expense_id, values, {**exc.field_errors, **errors})
    return saved("Expense saved.", alerts)


@finance_bp.post("/expenses/<expense_id>/delete")
def delete_expense(expense_id):
    g.finance.delete_expense(g.user_session, expense_id)
    return saved("Expense deleted.")
