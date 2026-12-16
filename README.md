# Personal Assistant

Software Engineering · Fall 2026 · Phase 3 · TA Hassan Mourad
[Team repository](https://github.com/fmn-O05/Personal-Assistant-SE-Fall26) · [Design](docs/refined_design.md) · [Manual test plan and results](docs/manual_qa_nfr_log.md)

Personal Assistant brings appointments, reminders, tasks, goals and spending into one local web app for students and staff. Each signed-in user manages their own records. Expenses are entered manually.

## Current build

This ZIP combines [main at a943178](https://github.com/fmn-O05/Personal-Assistant-SE-Fall26/commit/a943178), [PR 8 at 8d76155](https://github.com/fmn-O05/Personal-Assistant-SE-Fall26/pull/8) and [PR 11 at df760e3](https://github.com/fmn-O05/Personal-Assistant-SE-Fall26/pull/11). The local integration adds main.py, three SQLite integration tests, optional browser checks and updated documentation. The server uses all six controllers and the real SQLite store.

## Quick start

Extract the ZIP and open a terminal in the folder containing main.py. Use Python 3.10 or newer.

```sh
python -m pip install -r requirements.txt
python main.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). Create an account and choose a currency in Profile to enable Finance. The database is created on first launch. Stop the app with Ctrl+C.

## Installation and tests

From the repository root, use Python 3.10 or newer. SQLite is included with standard Python installations.

```sh
python -m venv .venv
```

Activate the environment using the command for your shell.

| Shell | Command |
|---|---|
| Windows PowerShell | `.\.venv\Scripts\Activate.ps1` |
| Windows Git Bash | `source .venv/Scripts/activate` |
| Linux or macOS | `source .venv/bin/activate` |

```sh
python -m pip install -r requirements.txt
python -m pytest -v
```

The 52 tests comprise 19 foundation and controller tests, 30 acceptance tests and 3 application integration tests. These include real HTTP form handling through the Flask test client, controller ownership, independent filters, finance alerts, restart and offline restoration with disposable SQLite files.

Optional Chromium checks use separate temporary databases and require Playwright only for these commands.

```sh
python -m pip install playwright
python -m playwright install chromium
python qa/browser_check.py
python qa/benchmark.py
```

## Running the integrated application

Run `python main.py` from the repository root. Open [Personal Assistant](http://127.0.0.1:5000). Keep debugging and the reloader off. Stop with Ctrl+C.

1. Register with a name, unique email and password of eight or more characters including an uppercase letter, a digit and a symbol from `!@#$%^&*`.
2. Sign in to open the dashboard. Use Profile to change contact details, password or currency. Choose a currency before creating financial records.
3. Open Tasks & goals to add a task with a due date and priority, update its status or track a goal from 0 to 100%. A target date is optional.
4. Use Schedule for appointments and reminders, Finance for budgets and expenses, and Dashboard for summaries. Sign out when finished.

The integrated store uses `data/assistant.db`. Stop the app before backups. Keep private databases and backups outside Git. Use an isolated test copy for recovery exercises. Sessions and summary filters are temporary. A restart requires signing in again.

## Architecture and integration

- **Models** hold validation and business rules. ScheduleItem provides the shared interface for appointments and events. User extends Person. Task status and goal progress change separately from descriptive edits.
- **Controllers** enforce session and owner checks. They depend on the repository, clock and password-hasher interfaces. The production hasher uses salted PBKDF2. Reserve the fast hasher for tests.
- **Persistence** uses SQLite with foreign keys enabled per connection. Monetary values use decimal arithmetic. The store preserves reminder delivery and budget alert flags.
- **Views** use Flask blueprints and Jinja. The factory registers `auth_bp` and `tasks_goals_bp` alongside the dashboard, schedule and finance blueprints. The factory supplies `current_user`, controller access and the session store. The dashboard owns the root URL.
- **Forms** post a CSRF token on the account, productivity and finance blueprints. Each validation failure is shown beside its field. Missing and unauthorized records receive the same generic 403 response. UI checks complement controller ownership checks.

| Area | Routes and expected behavior |
|---|---|
| Authentication | `/register`, `/login` (auth.sign_in), POST `/logout`. Sign-in starts a session and redirects to dashboard.index. |
| Profile | `/profile` for display and edits. POST `/profile/currency` and `/profile/password` separately. |
| Productivity | `/productivity` (tasks_goals.index), with `?tab=goals` for goals. Add, edit, status/progress and delete use separate POST routes. |
| Finance | Open `/finance` to add, edit and delete budgets and expenses. Shared banners show new threshold and over-budget alerts. |
| Reminders | The signed-in layout polls `/api/reminders/due` on load and every 60 seconds. The endpoint returns a reminders array with title and start_time. The server owns delivery tracking. |

## Team responsibilities

| Member | ID | Assigned work |
|---|---|---|
| Mohamed Alaaeldin | 20220542 | Account and productivity routes, shared layout and CSS, templates, PR review, manual QA and README |
| Mohamed Ashraf El-Nafati | 20243064 | Authentication, appointment, event and dashboard controllers, schedule routes and pages |
| Abdelrahman Hazem Youssef | 20220440 | SQLite store, task and goal controller, finance controller and views, automated acceptance tests |
| Hamed Nader Ayada | 20230592 | Joint B+C ownership of models, contracts, schema, design, unit tests, Flask integration and dashboard |
| Omar Walid Mohamed | 20240823 | Joint B+C ownership of models, contracts, schema, design, unit tests, Flask integration and dashboard |

The table records assignments. The QA log distinguishes executed checks from those awaiting a complete build.
