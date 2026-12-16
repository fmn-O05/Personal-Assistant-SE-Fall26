from __future__ import annotations

import re
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from main import build_app


def _csrf(html: bytes, field: str = "_csrf") -> str:
    match = re.search(rf'name="{field}"\s+value="([^"]+)"', html.decode("utf-8"))
    assert match is not None, f"Missing CSRF field {field}"
    return match.group(1)


def test_build_app_end_to_end_and_persistence(tmp_path):
    db_path = tmp_path / "assistant.db"
    today = date.today()
    month_start = today.replace(day=1)
    if today.month == 12:
        month_end = date(today.year, 12, 31)
    else:
        month_end = date(today.year, today.month + 1, 1) - timedelta(days=1)

    app, store = build_app(db_path=db_path, secret_key="integration-secret")
    app.config["TESTING"] = True
    try:
        assert sorted(app.blueprints.keys()) == [
            "auth",
            "dashboard",
            "finance",
            "schedule",
            "tasks_goals",
        ]

        client = app.test_client()

        reg_token = _csrf(client.get("/register").data)
        resp = client.post(
            "/register",
            data={
                "_csrf": reg_token,
                "full_name": "Ali Hassan",
                "email": "  Ali@Uni.edu ",
                "password": "Password@1",
            },
        )
        assert resp.status_code == 303

        login_token = _csrf(client.get("/login").data)
        resp = client.post(
            "/login",
            data={"_csrf": login_token, "email": "ALI@UNI.EDU", "password": "Password@1"},
        )
        assert resp.status_code == 303
        assert resp.headers["Location"] in ("/", "/dashboard")

        ali = store.get_by_email("ali@uni.edu")
        assert ali is not None

        prof_token = _csrf(client.get("/profile").data)
        resp = client.post(
            "/profile",
            data={"_csrf": prof_token, "full_name": "Ali Hassan", "role": "Student", "phone": "01012345678"},
        )
        assert resp.status_code == 303
        resp = client.post(
            "/profile/currency",
            data={"_csrf": prof_token, "currency": "EGP"},
        )
        assert resp.status_code == 303

        prod_token = _csrf(client.get("/productivity").data)
        resp = client.post(
            "/tasks/add",
            data={"_csrf": prod_token, "title": "Submit Report", "due_date": today.isoformat(), "priority": "High"},
        )
        assert resp.status_code == 303
        task = store.list_tasks_by_owner(ali.user_id)[0]

        resp = client.post(
            "/goals/add",
            data={"_csrf": prod_token, "title": "Read 5 Books", "target_date": month_end.isoformat()},
        )
        assert resp.status_code == 303
        goal = store.list_goals_by_owner(ali.user_id)[0]
        resp = client.post(f"/goals/{goal.goal_id}/progress", data={"_csrf": prod_token, "progress": "60"})
        assert resp.status_code == 303

        start_a = datetime.now().replace(second=0, microsecond=0) + timedelta(minutes=20)
        end_a = start_a + timedelta(hours=1)
        resp = client.post(
            "/appointments/add",
            data={
                "title": "Lab",
                "start_time": start_a.strftime("%Y-%m-%dT%H:%M"),
                "end_time": end_a.strftime("%Y-%m-%dT%H:%M"),
            },
        )
        assert resp.status_code == 302

        resp = client.post(
            "/appointments/add",
            data={
                "title": "Overlap",
                "start_time": (start_a + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M"),
                "end_time": (end_a + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M"),
            },
        )
        assert resp.status_code == 409

        resp = client.post(
            "/appointments/add",
            data={
                "title": "Overlap",
                "start_time": (start_a + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M"),
                "end_time": (end_a + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M"),
                "action": "confirm",
            },
        )
        assert resp.status_code == 302

        resp = client.post(
            "/events/add",
            data={
                "title": "Tech Talk",
                "start_time": start_a.strftime("%Y-%m-%dT%H:%M"),
                "end_time": "",
                "reminder_option": "1 hour",
            },
        )
        assert resp.status_code == 302
        event = store.list_events_by_owner(ali.user_id)[0]
        assert event.reminder is not None and event.reminder.delivered

        fin_token = _csrf(client.get("/finance?form=budget").data, field="csrf_token")
        bad_resp = client.post(
            "/expenses/add",
            data={
                "csrf_token": fin_token,
                "amount": "10.999",
                "date": (today + timedelta(days=1)).isoformat(),
                "category": "",
                "description": "",
            },
        )
        assert bad_resp.status_code == 422

        resp = client.post(
            "/budgets/add",
            data={
                "csrf_token": fin_token,
                "amount": "1000",
                "start_date": month_start.isoformat(),
                "end_date": month_end.isoformat(),
                "threshold_percent": "80",
                "category": "Food",
            },
        )
        assert resp.status_code == 303

        resp = client.post(
            "/expenses/add",
            data={
                "csrf_token": fin_token,
                "amount": "750",
                "date": today.isoformat(),
                "category": "Food",
                "description": "Groceries",
            },
            follow_redirects=True,
        )
        assert resp.status_code == 200
        assert b"banner threshold" not in resp.data

        resp = client.post(
            "/expenses/add",
            data={
                "csrf_token": fin_token,
                "amount": "300",
                "date": today.isoformat(),
                "category": "Food",
                "description": "Dinner",
            },
            follow_redirects=True,
        )
        assert resp.status_code == 200
        assert b"banner threshold" in resp.data
        assert b"banner over_budget" in resp.data

        resp = client.post(
            "/summaries/activity",
            data={
                "activity_start_date": month_start.isoformat(),
                "activity_end_date": month_end.isoformat(),
            },
        )
        assert resp.status_code == 200 and b"Submit Report" in resp.data

        resp = client.post(
            "/summaries/financial",
            data={"financial_all_dates": "1", "financial_category": " food "},
        )
        assert resp.status_code == 200 and b"1050" in resp.data

        resp = client.post("/summaries/goals", data={"goal_filter": "Active"})
        assert resp.status_code == 200 and b"Read 5 Books" in resp.data

        bob_client = app.test_client()
        bob_reg = _csrf(bob_client.get("/register").data)
        bob_client.post(
            "/register",
            data={"_csrf": bob_reg, "full_name": "Bob", "email": "bob@uni.edu", "password": "Password@1"},
        )
        bob_login = _csrf(bob_client.get("/login").data)
        bob_client.post(
            "/login",
            data={"_csrf": bob_login, "email": "bob@uni.edu", "password": "Password@1"},
        )
        bob_prod = _csrf(bob_client.get("/productivity").data)
        bob_fin = _csrf(bob_client.get("/finance?form=expense").data, field="csrf_token")
        budget_id = store.list_budgets_by_owner(ali.user_id)[0].budget_id

        assert bob_client.post(f"/tasks/{task.task_id}/delete", data={"_csrf": bob_prod}).status_code == 403
        assert bob_client.post(f"/goals/{goal.goal_id}/delete", data={"_csrf": bob_prod}).status_code == 403
        assert bob_client.post(f"/budgets/{budget_id}/delete", data={"csrf_token": bob_fin}).status_code == 403

        logout_token = _csrf(client.get("/dashboard").data)
        resp = client.post("/logout", data={"_csrf": logout_token})
        assert resp.status_code == 303
        assert "/login" in client.get("/profile").headers["Location"]
    finally:
        store.close()

    reopened_app, reopened_store = build_app(db_path=db_path, secret_key="integration-secret-2")
    try:
        reloaded = reopened_store.get_by_email("ali@uni.edu")
        assert reloaded is not None and reloaded.currency.value == "EGP"
        assert len(reopened_store.list_tasks_by_owner(reloaded.user_id)) == 1
        assert len(reopened_store.list_goals_by_owner(reloaded.user_id)) == 1
        assert len(reopened_store.list_appointments_by_owner(reloaded.user_id)) == 2
        assert len(reopened_store.list_events_by_owner(reloaded.user_id)) == 1
        saved_budget = reopened_store.list_budgets_by_owner(reloaded.user_id)[0]
        assert saved_budget.threshold_alert_triggered and saved_budget.over_budget_alert_triggered
        assert sum(x.amount for x in reopened_store.list_expenses_by_owner(reloaded.user_id)) == Decimal("1050")
    finally:
        reopened_store.close()
        del reopened_app
