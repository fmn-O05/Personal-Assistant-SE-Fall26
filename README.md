# Personal Assistant

Software Engineering · Fall 2026 · Phase 3 · TA Hassan Mourad  
[Team repository](https://github.com/fmn-O05/Personal-Assistant-SE-Fall26) · [Refined design](docs/refined_design.md)

Personal Assistant brings appointments, events, reminders, tasks, goals, budgets, and expenses into one local web application for students and university staff. Each signed-in user manages their own records, and all financial amounts are entered manually in `EGP` without external bank connections.

## Phase 1, Phase 2 & team contributions

| Phase | File | Description |
|---|---|---|
| Phase 1 | [Phase1_Requirements_Elicitation.pdf](Phase1/Phase1_Requirements_Elicitation.pdf) | Requirements elicitation techniques and outputs |
| Phase 1 | [Randa_Ayman_20220440_20220542_20243064_20230592_20240823_phase1.pdf](Phase1/Randa_Ayman_20220440_20220542_20243064_20230592_20240823_phase1.pdf) | Phase 1 SRS (`UR01`–`UR07`, `FR01`–`FR26`, `NFR01`–`NFR05`, RTM) |
| Phase 2 | [Hassan_Mourad_20220440_20220542_20243064_20230592_20240823_Phase2.pdf](Phase2/Hassan_Mourad_20220440_20220542_20243064_20230592_20240823_Phase2.pdf) | Phase 2 SRS & all 12 UML diagrams |
| Phase 2 | [Team_Contributions.pdf](Phase2/Team_Contributions.pdf) | Phase 2 workload division (70 pts) |
| Phase 2 | [PersonalAssistant_Phase2.vpp](Phase2/PersonalAssistant_Phase2.vpp) | Visual Paradigm source project (12 UML diagrams) |
| Phase 2 & 3 | [Team_Contributions_Phase2_Phase3.pdf](Team_Contributions_Phase2_Phase3.pdf) | Combined Phase 2 & Phase 3 team contributions |

## Quick start

Run from the repository root with Python 3.10 or newer:

```sh
python -m pip install -r requirements.txt
python main.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000), register an account, sign in, and start managing your schedule, tasks, goals, and `EGP` budgets and expenses. Stop the server with `Ctrl+C`.

## Installation and automated tests

From the repository root, create and activate a virtual environment:

```sh
python -m venv .venv
```

| Shell | Command |
|---|---|
| Windows PowerShell | `.\.venv\Scripts\Activate.ps1` |
| Windows Git Bash | `source .venv/Scripts/activate` |
| Linux or macOS | `source .venv/bin/activate` |

Install dependencies and run the lean test suite:

```sh
python -m pip install -r requirements.txt
python -m pytest -v
```

`tests/test_app.py` runs **4 automated tests** covering core flows across `AT-01`–`AT-26` (remaining edge cases are covered by the manual testing checklist below), plus `NFR01`–`NFR04`, unified CSRF protection, session cookie hardening, `409` overlap re-check, `EGP`-only persistence, and dashboard response timing (`< 2.0s`).

## Running the application

```sh
python main.py
```

1. Register with a full name, unique email, and password of at least 8 characters including an uppercase letter, a digit, and a symbol from `!@#$%^&*`.
2. Sign in to open **Dashboard**. Use **Profile** to update your full name, optional role (`Student` or `Staff`), optional phone, or password. All financial records use **`EGP`**.
3. Use **Schedule** to manage appointments (with overlap warnings) and events with reminders (`none`, `1 hour`, or `24 hours`).
4. Use **Tasks & goals** to manage tasks (`To do`, `In progress`, `Done`) and goals (`0–100%`), **Finance** to track general/category `EGP` budgets and expenses, and **Dashboard** to filter Activity, Financial, and Goal summaries independently.

Data is stored locally in `data/assistant.db` with `PRAGMA foreign_keys = ON` and `PRAGMA journal_mode = DELETE`. Active sessions and dashboard filter selections are kept in memory only, so restarting the server requires signing in again.

## Architecture and routes

- **Models (`models/`):** 12 pure Python domain entities matching Phase 2 Section 11, exact `Decimal` money arithmetic (`EGP`), overlap detection, reminder state, budget alerts, and `DashboardSummary` filters.
- **Interfaces (`interfaces.py`, `clock.py`, `security.py`):** Four repository ABCs, `Clock` (`SystemClock` / `FakeClock`), and `PasswordHasher` (`Pbkdf2PasswordHasher`).
- **Controllers (`controllers/`):** `BaseController` authorization plus `AuthController`, `AppointmentController`, `EventController`, `TaskGoalController`, `FinanceController`, and `DashboardController`.
- **Persistence (`persistence/sqlite_store.py`, `schema.sql`):** Parameterized SQLite persistence across 8 tables with cascade reminder deletion and `IntegrityError` mapping to `ValidationError`.
- **Views (`views/`, `main.py`):** App factory in `views/web_app.py` with centralized CSRF checks (`400`), `HttpOnly`/`SameSite=Lax` cookies, `Cache-Control: no-store`, five blueprints, Jinja2 templates, and `views/static/style.css`.

| Blueprint | Routes and behavior |
|---|---|
| `auth` | `/register`, `/login`, POST `/logout`, `/profile`, POST `/profile/password` |
| `dashboard` | `/` and `/dashboard`, POST `/summaries/activity`, POST `/summaries/financial`, POST `/summaries/goals` |
| `schedule` | `/schedule`, POST `/appointments/add`, `/appointments/<id>/edit`, `/appointments/<id>/delete`, POST `/events/add`, `/events/<id>/edit`, `/events/<id>/delete`, GET `/api/reminders/due` |
| `tasks_goals` | `/productivity`, POST `/tasks/add`, `/tasks/<id>/edit`, `/tasks/<id>/status`, `/tasks/<id>/delete`, POST `/goals/add`, `/goals/<id>/edit`, `/goals/<id>/progress`, `/goals/<id>/delete` |
| `finance` | `/finance`, POST `/budgets/add`, `/budgets/<id>/edit`, `/budgets/<id>/delete`, POST `/expenses/add`, `/expenses/<id>/edit`, `/expenses/<id>/delete` |

## Manual testing checklist

Walk through these checks on desktop (`1280×800`) and mobile (`390×844`) viewports before demos:

| # | Area | Manual Check | Expected Result |
|---|---|---|---|
| 1 | Registration & Login (`FR01`–`FR02`) | Register a valid account, then retry with duplicate email or weak password. | Valid sign-up redirects to login; invalid inputs show inline errors beside the field. |
| 2 | Profile & EGP Note (`FR04`–`FR05`) | Open **Profile**, update name/role/phone, and verify password change. | Profile saves cleanly; note confirms `EGP` is used with no currency selector. |
| 3 | Account Isolation (`FR06`) | Sign in as User B in a separate browser session and check lists/URLs. | User A's records never appear and direct POST/GET access is denied. |
| 4 | Appointment Conflict (`FR09`) | Add overlapping appointment (`409`), change time, press Enter, then confirm unchanged time. | Changing time re-warns (`409`); confirming exact warned time saves; cancelling discards. |
| 5 | Tasks & Status Pills (`FR10`–`FR12`) | Create task, cycle `To do` → `In progress` → `Done` → `To do`, reload. | Single-line status pills stay distinct; edits preserve status; changes persist. |
| 6 | Goals Progress (`FR13`–`FR15`) | Create goal with blank target date; set progress `100%`, then `85%`. | `100%` displays `Completed`; `85%` returns to `Active`; invalid progress shows error. |
| 7 | Event Reminders (`FR16`–`FR19`) | Save an event starting within 1 hour with `1 hour` reminder; delete event. | Reminder banner appears once; deleting the event removes its reminder cleanly. |
| 8 | Finance & Alerts (`FR20`–`FR24`) | Add `1000 EGP` budget (`80%`), add `750` then `300 EGP` expense, check mobile table. | Simultaneous threshold and over-budget alerts appear once; mobile table scrolls horizontally. |
| 9 | Dashboard & `<bdi>` (`FR25`–`FR26`) | Add Arabic/mixed expense category; filter Activity, Financial (`All dates`), and Goals. | Filters reload cleanly via PRG (`303`), reset independently, and render mixed text properly. |
| 10 | Restart Persistence (`NFR03`–`NFR04`) | Stop and restart `python main.py`, sign back in, check saved records. | All data, reminder flags, and budget alert flags persist with zero console `404`/`500` errors. |

## Team responsibilities

| Member | ID | Phase 2 & 3 Alignment |
|---|---|---|
| Abdelrahman Hazem Youssef | 20220440 | Phase 2 Use Case Diagram & SD01–SD02; Phase 3 persistence (`SQLiteStore`), task/goal & finance controllers, finance views |
| Mohamed Alaaeldin | 20220542 | Phase 2 Use Case Tables 9.1–9.8 & state review; Phase 3 auth/tasks routes, shared layout/CSS, templates, README |
| Mohamed Ashraf El-Nafati | 20243064 | Phase 2 AT-01–AT-26, SD03–SD04, Reminder State Diagram; Phase 3 auth, schedule & dashboard controllers, schedule views |
| Hamed Nader Ayada | 20230592 | Phase 2 Class Diagram (core), Activity 13.1–13.2, Budget Alert State; Phase 3 domain models, interfaces, schema, design, tests |
| Omar Walid Mohamed | 20240823 | Phase 2 Class Diagram (finance/dashboard) & `.vpp`, Activity 13.3–13.4, State consolidation; Phase 3 domain models, `main.py`, dashboard, tests |
