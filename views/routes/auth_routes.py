"""Account forms. The app factory owns sessions, CSRF checks, and controller instances."""
from flask import (
    Blueprint, flash, redirect, render_template, request, session, url_for,
)

from models.enums import Role
from models.exceptions import AuthenticationError, ValidationError
from views.web_app import (
    end_user_session, get_controllers, get_current_session, login_required,
    start_user_session,
)

auth_bp = Blueprint("auth", __name__)


def account_page(mode, errors=None, action=None):
    profile = None
    if mode == "profile":
        profile = get_controllers()["auth"].get_profile(get_current_session()).to_profile_dict()
    return render_template(
        "auth_profile.html", mode=mode, errors=errors or {}, profile=profile,
        action=action, roles=Role,
    )


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if get_current_session():
        return redirect(url_for("dashboard.index"))
    if request.method == "POST":
        form = request.form
        try:
            get_controllers()["auth"].register(
                full_name=form.get("full_name", ""), email=form.get("email", ""),
                password=form.get("password", ""),
            )
        except ValidationError as exc:
            return account_page("register", exc.field_errors), 422
        flash("Account created. Sign in to continue.", "success")
        return redirect(url_for("auth.sign_in"), 303)
    return account_page("register")


@auth_bp.route("/login", methods=["GET", "POST"])
def sign_in():
    if get_current_session():
        return redirect(url_for("dashboard.index"))
    if request.method == "POST":
        try:
            active, _ = get_controllers()["auth"].sign_in(
                request.form.get("email", ""), request.form.get("password", ""),
            )
        except (AuthenticationError, ValidationError):
            flash("Invalid email or password.", "error")
            return account_page("login"), 401
        session.pop("_csrf", None)
        start_user_session(active)
        return redirect(url_for("dashboard.index"), 303)
    return account_page("login")


@auth_bp.post("/logout")
@login_required
def logout():
    try:
        get_controllers()["auth"].sign_out(get_current_session())
    finally:
        end_user_session()
        session.clear()
    return redirect(url_for("auth.sign_in"), 303)


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "GET":
        return account_page("profile")
    return save_profile("profile")


@auth_bp.post("/profile/password")
@login_required
def password():
    return save_profile("password")


def save_profile(action):
    auth = get_controllers()["auth"]
    active = get_current_session()
    form = request.form
    try:
        if action == "profile":
            auth.update_profile(
                active, full_name=form.get("full_name", ""),
                role=form.get("role") or None, phone=form.get("phone") or None,
            )
        else:
            auth.change_password(active, form.get("current_password", ""), form.get("new_password", ""))
    except ValidationError as exc:
        return account_page("profile", exc.field_errors, action), 422
    flash(f"{action.capitalize()} updated.", "success")
    return redirect(url_for("auth.profile"), 303)
