# Personal Assistant

Software Engineering · Fall 2026 · Phase 3 · TA Hassan Mourad  
[Team repository](https://github.com/fmn-O05/Personal-Assistant-SE-Fall26) · [Design](docs/refined_design.md) · [Verification log](docs/manual_qa_nfr_log.md)

Personal Assistant brings appointments, events, reminders, tasks, goals, budgets, and expenses into one local web application for students and university staff. Each signed-in user manages their own records, while financial amounts are entered manually without external bank connections.

## Quick start

Run from the repository root with Python 3.10 or newer:

```sh
python -m pip install -r requirements.txt
python main.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000), register an account, sign in, and select a currency in **Profile** to enable Finance. Stop the server with `Ctrl+C`.

## Installation and tests

From the repository root, use Python 3.10 or newer (SQLite is included in standard Python installations).

```sh
python -m venv .venv
```

Activate the virtual environment using the command for your shell:

| Shell | Command |
|---|---|
| Windows PowerShell | `.\.venv\Scripts\Activate.ps1` |
| Windows Git Bash | `source .venv/Scripts/activate` |
| Linux or macOS | `source .venv/bin/activate` |

```sh
python -m pip install -r requirements.txt
python -m pytest -v
```

The 53 automated tests cover domain rules and invariants (`tests/test_models.py`), controller and schedule route behavior (`tests/test_controllers_d.py`), end-to-end acceptance scenarios with `SQLiteStore` (`tests/test_acceptance.py`), and four integrated multi-blueprint HTTP and database recovery tests via `main.py` (`tests/test_app_integration.py`).

## Running the application

Start the local server from the repository root:

```sh
python main.py
```

Open [Personal Assistant](http://127.0.0.1:5000). The server runs on localhost (`127.0.0.1:5000`) with debugging and the reloader disabled. Stop it with `Ctrl+C`.

1. Register with a full name, unique email, and password of at least 8 characters including an uppercase letter, a digit, and a symbol from `!@#$%^&*`.
2. Sign in to open the dashboard. Open **Profile** to update personal details, change your password, or select a currency (`EGP` or `USD`) before creating budgets or expenses.
3. Use **Schedule** to manage appointments (with overlap conflict warnings) and events with reminders (`none`, `1 hour`, or `24 hours`).
4. Use **Tasks & goals** to add tasks and track goals (`0–100%`), **Finance** to track category/general budgets and expenses, and **Dashboard** to view and filter activity, financial, and goal summaries. Sign out when finished.

Persistent application data is stored locally in `data/assistant.db` with `PRAGMA foreign_keys = ON` and `PRAGMA journal_mode = DELETE`. Stop the application before backing up or restoring the database file, and keep database backups outside Git. Active sessions and dashboard filter selections are kept in memory only, so a server restart requires signing in again.

## Architecture and routes

- **Models (`models/`):** Domain validation, exact decimal money handling (`Decimal` and integer cross-multiplication), conflict detection, reminder state, budget alerts, and `DashboardSummary` filters. `ScheduleItem` defines the shared base for `Appointment` and `Event`; `User` extends `Person`.
- **Interfaces (`interfaces.py`, `clock.py`, `security.py`):** Repository ABCs, `Clock` (`SystemClock` / `FakeClock`), and `PasswordHasher` (`Pbkdf2PasswordHasher` / `FastTestHasher`).
- **Controllers (`controllers/`):** Application use cases and strict session/owner authorization checks (`AuthController`, `AppointmentController`, `EventController`, `TaskGoalController`, `FinanceController`, `DashboardController`).
- **Persistence (`persistence/sqlite_store.py`, `schema.sql`):** Implements all four repository interfaces in SQLite using parameterized queries and `ON CONFLICT ... DO UPDATE` upserts.
- **Views (`views/`, `main.py`):** Composition root in `main.py`, shared Flask factory and session store in `views/web_app.py`, five Flask blueprints (`auth`, `dashboard`, `schedule`, `tasks_goals`, `finance`), Jinja templates, and `views/static/style.css`.

| Blueprint | Routes and behavior |
|---|---|
| `auth` | `/register`, `/login`, POST `/logout`, `/profile`, POST `/profile/currency`, POST `/profile/password` |
| `dashboard` | `/` and `/dashboard`, POST `/summaries/activity`, POST `/summaries/financial`, POST `/summaries/goals` |
| `schedule` | `/schedule`, POST `/appointments/add`, `/appointments/<id>/edit`, `/appointments/<id>/delete`, POST `/events/add`, `/events/<id>/edit`, `/events/<id>/delete`, GET `/api/reminders/due` |
| `tasks_goals` | `/productivity`, POST `/tasks/add`, `/tasks/<id>/edit`, `/tasks/<id>/status`, `/tasks/<id>/delete`, POST `/goals/add`, `/goals/<id>/edit`, `/goals/<id>/progress`, `/goals/<id>/delete` |
| `finance` | `/finance`, POST `/budgets/add`, `/budgets/<id>/edit`, `/budgets/<id>/delete`, POST `/expenses/add`, `/expenses/<id>/edit`, `/expenses/<id>/delete` |

## Team responsibilities

| Member | ID | Assigned work |
|---|---|---|
| Mohamed Alaaeldin | 20220542 | Account and productivity routes, shared layout and CSS, templates, PR review, QA log, and README |
| Mohamed Ashraf El-Nafati | 20243064 | Authentication, appointment, event, and dashboard controllers; schedule routes and template |
| Abdelrahman Hazem Youssef | 20220440 | `SQLiteStore` persistence, task/goal and finance controllers, finance routes/template, acceptance test suite |
| Hamed Nader Ayada | 20230592 | Joint B+C ownership of domain models, interfaces, schema, refined design, unit tests, Flask integration, dashboard, `main.py` |
| Omar Walid Mohamed | 20240823 | Joint B+C ownership of domain models, interfaces, schema, refined design, unit tests, Flask integration, dashboard, `main.py` |
