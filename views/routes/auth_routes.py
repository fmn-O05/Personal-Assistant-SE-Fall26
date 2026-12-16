"""Account forms. The app factory owns sessions and controller instances."""

from secrets import compare_digest, token_urlsafe

from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from models.enums import Currency, Role
from models.exceptions import (
    AuthenticationError,
    ValidationError,
)
from views.web_app import (
    end_user_session,
    get_controllers,
    get_current_session,
    login_required,
    start_user_session,
)

auth_bp = Blueprint("auth", __name__)


def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = token_urlsafe(32)
    return session["_csrf"]


@auth_bp.app_context_processor
def layout():
    return {"csrf_token": csrf_token}


@auth_bp.before_app_request
def check_form_token():
    if request.method != "POST" or request.blueprint not in {"auth", "tasks_goals"}:
        return
    token = request.form.get("_csrf", "")
    if not token or not token.isascii() or not compare_digest(token, session.get("_csrf", "")):
        abort(400, "Form expired. Reload the page and try again.")


@auth_bp.after_app_request
def private_response(response):
    if request.endpoint != "static":
        response.cache_control.no_store = True
    return response


def account_page(mode, errors=None, action=None):
    profile = None
    if mode == "profile":
        profile = get_controllers()["auth"].get_profile(get_current_session()).to_profile_dict()
    return render_template(
        "auth_profile.html",
        mode=mode,
        errors=errors or {},
        profile=profile,
        action=action,
        roles=Role,
        currencies=Currency,
    )


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if get_current_session():
        return redirect(url_for("dashboard.index"))
    if request.method == "POST":
        form = request.form
        try:
            get_controllers()["auth"].register(
                full_name=form.get("full_name", ""),
                email=form.get("email", ""),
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
                request.form.get("email", ""),
                request.form.get("password", ""),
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


@auth_bp.post("/profile/currency")
@login_required
def currency():
    return save_profile("currency")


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
                active,
                full_name=form.get("full_name", ""),
                role=form.get("role") or None,
                phone=form.get("phone") or None,
            )
        elif action == "currency":
            auth.set_currency(active, form.get("currency", ""))
        else:
            auth.change_password(
                active, form.get("current_password", ""), form.get("new_password", "")
            )
    except ValidationError as exc:
        return account_page("profile", exc.field_errors, action), 422
    flash(f"{action.capitalize()} updated.", "success")
    return redirect(url_for("auth.profile"), 303)
