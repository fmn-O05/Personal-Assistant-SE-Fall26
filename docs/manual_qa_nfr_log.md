# Phase 3 verification log · 16 December 2026

**Assigned owner:** Mohamed Alaaeldin (20220542).  
**Source of cases:** Phase 2 SRS Section 10 (`AT-01`–`AT-44`) and Section 7.2 / C03 quality targets.  
**Verified build:** Integrated Phase 3 application (`main.py` composition root, `SQLiteStore`, all 6 controllers, all 5 Flask blueprints).  
**Automated test run:** `python -m pytest -v` passed **53/53** tests across `tests/test_models.py`, `tests/test_controllers_d.py`, `tests/test_acceptance.py`, and `tests/test_app_integration.py`.

## How to repeat the checks

Each row in the acceptance tables records the Phase 2 test action, expected outcome, and current verification evidence. Interactive user sign-off in the Manual column remains blank (`—`) until completed manually in the browser against a fresh disposable database. Keep sample accounts isolated from real user data and stop `python main.py` before taking backups.

## Accounts and ownership (`AT-01`–`AT-08`)

| ID | Action | Expected result | Automated / integrated evidence | Manual |
|---|---|---|---|---|
| AT-01 | Register Ali with padded `Ali@Uni.edu` and `Password@1`. Repeat normalized address with weak password. | One lowercase account. Both errors beside their fields. | `test_acceptance`, Flask `/register` integration check (422) | — |
| AT-02 | Try wrong and correct passwords. | Only valid login starts a session; generic failure otherwise. | `test_acceptance`, Flask `/login` integration check (401 / 303) | — |
| AT-03 | Sign out and revisit profile. Separately restart the app. | Both paths require a fresh sign-in. | `test_acceptance`, Flask `/logout` + `build_app` reopen persistence check | — |
| AT-04 | View profile with `EGP` and unset phone/role. | Name and `EGP` shown, blank optional fields. | `test_controllers_d`, Flask `/profile` view check | — |
| AT-05 | Edit name to Ali Hassan, set `Student`, then clear role/phone. | Changes persist without altering privileges or children. | `test_acceptance` (SQLite children + credentials preserved) | — |
| AT-06 | Set `EGP`, add a financial record, attempt change to `USD`. | Currency error shown, `EGP` retained. | `test_acceptance` (both expense and budget locks), Flask check | — |
| AT-07 | Try wrong current password + weak new password, then valid `NewPass@2`. | Simultaneous errors on first; updated credentials on second. | `test_acceptance`, Flask `/profile/password` check | — |
| AT-08 | Sign in as user B and request or modify user A's records. | No leaked records; denied writes with generic error. | `test_acceptance`, `test_app_integration`, Flask cross-user 403 checks | — |

## Appointments, tasks, and goals (`AT-09`–`AT-23`)

| ID | Action | Expected result | Automated / integrated evidence | Manual |
|---|---|---|---|---|
| AT-09 | Add Lab 10–11, then reversed range 12–11. | First saved; inline error beside end time on second. | `test_models`, `test_controllers_d` | — |
| AT-10 | List 14:00 and 09:00 appointments. | Sorted chronologically (`09:00` first). | `test_controllers_d`, `SQLiteStore` `ORDER BY` check | — |
| AT-11 | Move appointment B into A's slot, then cancel conflict prompt. | B stays at original time. | `test_acceptance`, `test_controllers_d`, Flask 409 check | — |
| AT-12 | Delete A and reload. | A removed from store and schedule view. | `test_controllers_d`, Flask schedule delete | — |
| AT-13 | Add touching 11–12 after 10–11, then confirm 10:30–11:30. | No warning on touching slot; conflicting title/times shown before confirm. | `test_acceptance`, `test_app_integration` (`action=confirm`) | — |
| AT-14 | Add task `Submit Report`, due date, `High` priority. | Saved with initial status `To do`. | `test_models`, `test_app_integration` | — |
| AT-15 | Open task list. | Title, priority, due date, and status displayed. | `test_models`, Flask `/productivity` template check | — |
| AT-16 | Edit title and priority while task is `In progress`. | Existing status preserved across save. | `test_acceptance` (`SQLiteStore`), Flask edit check | — |
| AT-17 | Delete task. | Removed permanently from owner's task list. | `test_acceptance`, Flask `/tasks/<id>/delete` | — |
| AT-18 | Transition `Done` -> `To do` -> `In progress` and all pairs. | All six directed status changes persist. | `test_models`, `test_acceptance` | — |
| AT-19 | Add goal with blank target date. | Saved at `0%` progress and `None` target date. | `test_acceptance`, `SQLiteStore` check | — |
| AT-20 | Open goal list. | Exact integer percentage and title rendered. | Flask `/productivity?tab=goals` view check | — |
| AT-21 | Rename goal and clear target date. | Blank target date saved; progress retained. | `test_acceptance`, Flask edit check | — |
| AT-22 | Delete goal. | Goal removed from owner's list. | `test_acceptance`, Flask `/goals/<id>/delete` | — |
| AT-23 | Change progress 80% -> 100% -> 85%; reject invalid values. | Status toggles `Completed` <-> `Active`; invalid numbers rejected. | `test_acceptance`, `test_models` | — |

## Events, reminders, and finance (`AT-24`–`AT-39`)

| ID | Action | Expected result | Automated / integrated evidence | Manual |
|---|---|---|---|---|
| AT-24 | Add event without end time. | Optional end time accepted and persisted. | `test_controllers_d`, `test_app_integration` | — |
| AT-25 | List events at 18:00 and 08:00. | Chronological order (`08:00` first). | `test_controllers_d`, `SQLiteStore` `ORDER BY` check | — |
| AT-26 | Rename delivered event, then move start time to tomorrow. | Title edit retains `delivered=True`; start edit reschedules. | `test_acceptance`, `test_controllers_d` | — |
| AT-27 | Delete event before its one-hour reminder fires. | Reminder deleted via `ON DELETE CASCADE` and never displayed. | `test_acceptance`, `test_models` schema cascade check | — |
| AT-28 | Save one-hour reminder inside the 1-hour window. | Immediate single delivery without duplicate on next poll. | `test_acceptance`, `test_app_integration` | — |
| AT-29 | Advance clock past missed reminder, check delivery across sessions. | Delivered once on first check; silent on subsequent sign-in. | `test_acceptance` (`FakeClock`), Flask `/api/reminders/due` | — |
| AT-30 | Add `Food` budget, general budget, then overlapping ` food `. | General allowed alongside category; same normalized overlap rejected. | `test_acceptance`, `test_models` | — |
| AT-31 | View budgets on Finance page. | Limit, date range, category, threshold, spent, remaining shown. | Flask `/finance` integrated template check | — |
| AT-32 | Edit budget amount/range with preexisting 750 spent and 80% threshold. | Ignores self on overlap check; triggers threshold if crossed; rejects overlap without overwrite. | `test_acceptance` (`SQLiteStore`) | — |
| AT-33 | Delete `Food` budget while general budget remains. | `Food` budget deleted; all expenses remain intact. | `test_acceptance`, Flask `/budgets/<id>/delete` check | — |
| AT-34 | Submit valid `50.25` expense, then invalid `10.999` + tomorrow + blank category. | First saved; all three field errors rendered simultaneously (`422`). | `test_acceptance`, `test_app_integration` | — |
| AT-35 | List expenses on different dates. | Sorted chronologically (`start` -> `end`). | `test_acceptance`, `SQLiteStore` `ORDER BY` check | — |
| AT-36 | Move expense from November `Food` to December `Books`. | Both periods/categories recalculated and alert flags updated. | `test_acceptance` (`SQLiteStore`) | — |
| AT-37 | Delete expense. | Expense removed and matching budget totals decrease. | `test_acceptance`, `test_models` | — |
| AT-38 | Review general and category budgets, including over-limit remaining. | Negative remaining displayed accurately; no double counting. | `test_acceptance`, Flask `/finance` over-limit view | — |
| AT-39 | Cross 80% threshold and 100% limit together; then reset and re-arm. | Distinct threshold and over-budget alerts flashed once per transition. | `test_acceptance`, `test_app_integration` (`banner threshold`, `banner over_budget`) | — |

## Dashboard and summaries (`AT-40`–`AT-44`)

| ID | Action | Expected result | Automated / integrated evidence | Manual |
|---|---|---|---|---|
| AT-40 | Load initial dashboard after sign-in. | 7-day appointments/events (`[now, day+7]`), pending tasks, active goals, current-month budgets. | `test_controllers_d`, `test_models` | — |
| AT-41 | Apply valid Dec 1–7 filter, then invalid reversed dates. | Valid range returns matching items; invalid range keeps previous dates. | `test_acceptance`, Flask `/summaries/activity` | — |
| AT-42 | Filter financial summary with `all_dates` and padded category. | Matching expenses only and exact `Decimal` total. | `test_acceptance`, `test_app_integration` | — |
| AT-43 | Switch `Active`, `Completed`, and `All` goal filters. | Matching goal subsets displayed for each option. | `test_acceptance`, `test_app_integration` | — |
| AT-44 | Clear one summary filter after customizing all three panels. | Only the cleared panel resets to defaults; others stay unchanged. | `test_acceptance`, `test_models` | — |

## NFR01 · integrated performance benchmark (Windows + SQLite)

Measured on the target Windows machine (`Windows-10-10.0.26100-SP0`, `12th Gen Intel Core i5-12450HX`, `11.7 GB RAM`, `Python 3.11.9`) using `SQLiteStore`, `Pbkdf2PasswordHasher`, and Flask `test_client` against a real `.db` file seeded with 600 records for one user (100 appointments, 100 events, 100 tasks, 100 goals, 100 budgets, and 100 expenses). Every trial returned HTTP 200 with verified totals and fell well under the 2,000 ms (`2 s`) NFR01 limit:

| Operation (milliseconds) | Trial 1 | Trial 2 | Trial 3 | Trial 4 | Trial 5 | Max | Target |
|---|---:|---:|---:|---:|---:|---:|---:|
| Sign-in to dashboard | 104.6 | 88.8 | 88.8 | 89.0 | 86.7 | 104.6 | < 2000 |
| Activity summary filter | 20.9 | 20.2 | 27.8 | 20.0 | 20.7 | 27.8 | < 2000 |
| Financial summary filter | 19.6 | 20.5 | 19.7 | 20.3 | 19.7 | 20.5 | < 2000 |
| Goals summary filter | 20.2 | 19.8 | 19.9 | 19.4 | 20.5 | 20.5 | < 2000 |

## C03 and NFR04.2 · local backup and recovery check

Verified on a closed `SQLiteStore` file database in `DELETE` journal mode (`601` user + domain rows across all schema tables):

- After `store.close()`, only the single `.db` file remained on disk (no open `-wal` or `-shm` lock files).
- Copying the `.db` file to a separate backup directory and restoring it into a new path yielded byte-for-byte equality.
- Running `PRAGMA integrity_check` returned `ok`, `PRAGMA foreign_key_check` returned `[]`, and `PRAGMA journal_mode` returned `delete`.
- `tests/test_app_integration.py::test_finance_and_closed_database_restore` automates closed-database backup/restore verification against `build_app()` (`iterdump()` SQL equality across all eight tables, `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, fresh-login requirement after reopening with an old cookie, single delivery of overdue reminders vs silent already-delivered reminders, and persisted budget alert flags across restart).
- `tests/test_app_integration.py::test_build_app_end_to_end_and_persistence` additionally verifies persistence across closing and reopening `build_app()` against the same `.db` file (`NFR04.1`).

Note: OS-level file permission isolation against a second unprivileged Windows account should still be confirmed manually on the deployment account using restricted folder ACLs (`icacls`), keeping backup folders outside the repository.

## NFR05 · first-time user exercise

Recruit five first-time student or university staff users. Give each participant a fresh signed-in test account with `EGP` selected, one `To do` task, and no expenses. Ask them without hints to add a non-overlapping appointment, mark the existing task `Done`, record `50.25 EGP` for `Books`, and filter dashboard expenses to `Books` within 10 minutes (`>= 4/5` required). Record anonymous participant codes only.

| Participant | Appointment saved | Task Done | Expense saved | Books total 50.25 | Elapsed | Outcome |
|---|---|---|---|---|---|---|
| P1 | — | — | — | — | — | Pending |
| P2 | — | — | — | — | — | Pending |
| P3 | — | — | — | — | — | Pending |
| P4 | — | — | — | — | — | Pending |
| P5 | — | — | — | — | — | Pending |

No participant sessions have been conducted yet. Score is undetermined.
