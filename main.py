"""Compose the Personal Assistant application and launch it on localhost."""
from pathlib import Path

from flask import Flask

from clock import SystemClock
from controllers import (
  AppointmentController, AuthController, DashboardController, EventController,
  FinanceController, TaskGoalController,
)
from interfaces import Clock
from persistence.sqlite_store import SQLiteStore
from security import Pbkdf2PasswordHasher
from views.web_app import create_app

DEFAULT_DATABASE = Path(__file__).resolve().parent / "data" / "assistant.db"


def build_app(db_path: str | Path = DEFAULT_DATABASE, clock: Clock | None = None) -> Flask:
  """Share one store and one local clock across the six controllers."""
  store = SQLiteStore(db_path)
  clock = clock if clock is not None else SystemClock()
  controllers = {
    "auth": AuthController(store, store, Pbkdf2PasswordHasher(), clock),
    "appointment": AppointmentController(store),
    "event": EventController(store, clock),
    "dashboard": DashboardController(store, store, store, clock),
    "task_goal": TaskGoalController(store),
    "finance": FinanceController(store, store, clock),
  }
  app = create_app(controllers, clock)
  app.extensions["assistant"]["store"] = store
  return app


if __name__ == "__main__":
  app = build_app()
  try:
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)
  finally:
    app.extensions["assistant"]["store"].close()
