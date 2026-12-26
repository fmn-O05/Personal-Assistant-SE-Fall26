from __future__ import annotations

import importlib
import os
from functools import wraps
from pathlib import Path
from secrets import compare_digest, token_urlsafe
from typing import Any, Optional

from flask import (
    Flask,
    abort,
    current_app,
    flash,
    redirect,
    request,
    session as flask_session,
    url_for,
)

from interfaces import Clock
from models.dashboard import DashboardSummary
from models.exceptions import AuthorizationError, NotFoundError
from models.person import Session

_BLUEPRINT_TARGETS = (
    ("views.routes.auth_routes", "auth_bp"),
    ("views.routes.dashboard_routes", "dashboard_bp"),
    ("views.routes.schedule_routes", "schedule_bp"),
    ("views.routes.tasks_goals_routes", "tasks_goals_bp"),
    ("views.routes.finance_routes", "finance_bp"),
)


def csrf_token() -> str:
    if "_csrf" not in flask_session:
        flask_session["_csrf"] = token_urlsafe(32)
    return flask_session["_csrf"]


def get_controllers() -> dict[str, Any]:
    return current_app.extensions["assistant"]["controllers"]


def get_clock() -> Clock:
    return current_app.extensions["assistant"]["clock"]


def _get_session_store() -> dict[str, tuple[Session, DashboardSummary]]:
    return current_app.extensions["assistant"]["session_store"]


def get_current_session() -> Optional[Session]:
    sid = flask_session.get("session_id")
    if not sid:
        return None
    pair = _get_session_store().get(sid)
    if pair is None:
        return None
    user_session, _ = pair
    if not user_session.is_active():
        return None
    return user_session


def get_current_summary() -> Optional[DashboardSummary]:
    sid = flask_session.get("session_id")
    if not sid:
        return None
    pair = _get_session_store().get(sid)
    if pair is None:
        return None
    user_session, summary = pair
    if not user_session.is_active():
        return None
    return summary


def start_user_session(user_session: Session) -> DashboardSummary:
    summary = DashboardSummary(owner_id=user_session.user_id, today=get_clock().today())
    _get_session_store()[user_session.session_id] = (user_session, summary)
    flask_session.permanent = False
    flask_session["session_id"] = user_session.session_id
    return summary


def end_user_session() -> None:
    sid = flask_session.pop("session_id", None)
    if sid:
        _get_session_store().pop(sid, None)


def login_required(view_fn):
    @wraps(view_fn)
    def wrapped(*args, **kwargs):
        if get_current_session() is None:
            flash("Please sign in to continue.", "error")
            if "auth.sign_in" in current_app.view_functions:
                return redirect(url_for("auth.sign_in"))
            return "Please sign in to continue.", 401
        return view_fn(*args, **kwargs)

    return wrapped


def create_app(
    controllers: dict[str, Any],
    clock: Clock,
    secret_key: Optional[str] = None,
) -> Flask:
    views_dir = Path(__file__).resolve().parent
    app = Flask(
        __name__,
        template_folder=str(views_dir / "templates"),
        static_folder=str(views_dir / "static"),
    )
    app.secret_key = secret_key or os.urandom(24)
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.extensions["assistant"] = {
        "controllers": dict(controllers),
        "clock": clock,
        "session_store": {},
    }

    @app.before_request
    def check_csrf_token():
        if request.method != "POST":
            return
        token = request.form.get("_csrf", "")
        if not token or not token.isascii() or not compare_digest(token, flask_session.get("_csrf", "")):
            abort(400, "Form expired. Reload the page and try again.")

    @app.after_request
    def private_response(response):
        if request.endpoint != "static":
            response.cache_control.no_store = True
        return response

    @app.context_processor
    def inject_layout_context():
        current_user = None
        active = get_current_session()
        auth_ctrl = get_controllers().get("auth")
        if active is not None and auth_ctrl is not None:
            try:
                current_user = auth_ctrl.get_profile(active)
            except (AuthorizationError, NotFoundError):
                current_user = None
        return {
            "current_user": current_user,
            "endpoints": current_app.view_functions,
            "csrf_token": csrf_token,
        }

    @app.errorhandler(NotFoundError)
    @app.errorhandler(AuthorizationError)
    def handle_access_error(_error):
        return "Access denied.", 403

    for module_path, attr_name in _BLUEPRINT_TARGETS:
        try:
            module = importlib.import_module(module_path)
        except ModuleNotFoundError as exc:
            if exc.name == module_path:
                continue
            raise
        blueprint = getattr(module, attr_name, None)
        if blueprint is not None:
            app.register_blueprint(blueprint)

    return app
