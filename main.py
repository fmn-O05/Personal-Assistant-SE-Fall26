from __future__ import annotations

from pathlib import Path
from typing import Optional

from flask import Flask

from clock import SystemClock
from controllers import (
    AppointmentController,
    AuthController,
    DashboardController,
    EventController,
    FinanceController,
    TaskGoalController,
)
from interfaces import Clock
from persistence import SQLiteStore
from security import Pbkdf2PasswordHasher
from views.web_app import create_app

DEFAULT_DATABASE = Path(__file__).resolve().parent / "data" / "assistant.db"


def build_app(
    db_path: str | Path = DEFAULT_DATABASE,
    clock: Optional[Clock] = None,
    secret_key: Optional[str] = None,
) -> tuple[Flask, SQLiteStore]:
    """Wire persistence, clock, hasher, controllers, and Flask blueprints."""
    store = SQLiteStore(db_path)
    active_clock = clock if clock is not None else SystemClock()
    hasher = Pbkdf2PasswordHasher()
    controllers = {
        "auth": AuthController(store, store, hasher, active_clock),
        "appointment": AppointmentController(store),
        "event": EventController(store, active_clock),
        "task_goal": TaskGoalController(store),
        "finance": FinanceController(store, store, active_clock),
        "dashboard": DashboardController(store, store, store, active_clock),
    }
    app = create_app(controllers=controllers, clock=active_clock, secret_key=secret_key)
    return app, store


def main() -> None:
    app, store = build_app()
    try:
        app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)
    finally:
        store.close()


if __name__ == "__main__":
    main()
