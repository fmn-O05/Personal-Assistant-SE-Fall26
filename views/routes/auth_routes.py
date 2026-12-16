"""Account views and shared Flask session helpers. See README for wiring."""
from functools import wraps
from secrets import compare_digest, token_urlsafe

from flask import (
  Blueprint, abort, current_app, flash, g, redirect, render_template,
  request, session, url_for,
)

from models.dashboard import DashboardSummary
from models.enums import Currency, Role
from models.exceptions import AuthenticationError, AuthorizationError, ValidationError

bp = Blueprint("auth", __name__)


def services():
  return current_app.extensions["assistant"]


def csrf_token():
  if "_csrf" not in session:
    session["_csrf"] = token_urlsafe(32)
  return session["_csrf"]


@bp.before_app_request
def load_session():
  g.active = None
  g.summary = None
  if request.endpoint == "static":
    return
  pair = services()["session_store"].get(session.get("session_id"))
  if pair and pair[0].is_active():
    g.active, g.summary = pair
  if request.blueprint in ("auth", "tasks_goals") and request.method == "POST":
    token = request.form.get("_csrf", "")
    if not token.isascii() or not token or not compare_digest(token, session.get("_csrf", "")):
      abort(400, "Form expired. Reload the page and try again.")


@bp.app_context_processor
def layout():
  return {"csrf_token": csrf_token, "endpoints": current_app.view_functions}


@bp.after_app_request
def private_response(response):
  if request.endpoint != "static":
    response.cache_control.no_store = True
  return response


def signed_in(view):
  @wraps(view)
  def checked(*args, **kwargs):
    if not g.active:
      flash("Please sign in to continue.", "error")
      return redirect(url_for("auth.login"), 303)
    try:
      return view(*args, **kwargs)
    except AuthorizationError:
      flash("Access denied.", "error")
      return redirect(url_for("auth.home"), 303)
  return checked


@bp.get("/")
def home():
  if not g.active:
    return redirect(url_for("auth.login"))
  default = "dashboard.index" if "dashboard.index" in current_app.view_functions else "tasks_goals.tasks"
  endpoint = services().get("landing", default)
  return redirect(url_for(endpoint))


def account_page(mode, errors=None, profile=None, action=None):
  return render_template(
    "auth_profile.html", mode=mode, errors=errors or {}, profile=profile,
    action=action, roles=Role, currencies=Currency,
  )


@bp.route("/register", methods=["GET", "POST"])
def register():
  if g.active:
    return redirect(url_for("auth.home"))
  if request.method == "POST":
    form = request.form
    try:
      services()["auth"].register(
        full_name=form.get("full_name", ""), email=form.get("email", ""),
        password=form.get("password", ""),
      )
    except ValidationError as exc:
      return account_page("register", exc.field_errors), 422
    flash("Account created. Sign in to continue.", "success")
    return redirect(url_for("auth.login"), 303)
  return account_page("register")


@bp.route("/login", methods=["GET", "POST"])
def login():
  if g.active:
    return redirect(url_for("auth.home"))
  if request.method == "POST":
    app = services()
    try:
      active = app["auth"].sign_in(request.form.get("email", ""), request.form.get("password", ""))
    except (AuthenticationError, ValidationError):
      flash("Invalid email or password.", "error")
      return account_page("login"), 401
    summary = DashboardSummary(active.user_id, app["clock"].today())
    session.clear()
    session.permanent = False
    session["session_id"] = active.session_id
    app["session_store"][active.session_id] = (active, summary)
    return redirect(url_for("auth.home"), 303)
  return account_page("login")


@bp.post("/logout")
@signed_in
def logout():
  services()["auth"].sign_out(g.active)
  services()["session_store"].pop(session["session_id"], None)
  session.clear()
  return redirect(url_for("auth.login"), 303)


@bp.route("/profile", methods=["GET", "POST"])
@signed_in
def profile():
  auth = services()["auth"]
  if request.method == "GET":
    return account_page("profile", profile=auth.get_profile(g.active))
  form = request.form
  action = form.get("action")
  try:
    if action == "profile":
      auth.update_profile(
        g.active, full_name=form.get("full_name", ""),
        role=form.get("role") or None, phone=form.get("phone") or None,
      )
    elif action == "currency":
      auth.set_currency(g.active, form.get("currency", ""))
    elif action == "password":
      auth.change_password(g.active, form.get("current_password", ""), form.get("new_password", ""))
    else:
      abort(400)
  except (ValidationError, AuthenticationError) as exc:
    errors = getattr(exc, "field_errors", {"current_password": "Incorrect current password."})
    if action == "password" and "password" in errors:
      errors["new_password"] = errors.pop("password")
    return account_page("profile", errors, auth.get_profile(g.active), action), 422
  flash(f"{action.capitalize()} updated.", "success")
  return redirect(url_for("auth.profile"), 303)
