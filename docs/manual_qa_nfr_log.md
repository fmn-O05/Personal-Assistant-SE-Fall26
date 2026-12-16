# Phase 3 verification log · 16 December 2026

**Assigned owner** — Mohamed Alaaeldin, 20220542. Source of cases — Phase 2 SRS §10. Quality targets — §7.2 and C03. Local build combining main a943178, PR 8 at 8d76155 and PR 11 at df760e3 with the new launcher. All 44 integrated manual results remain open. No human tester sign-off is claimed.

## How to read and repeat the checks

The action and expected result columns form the manual script. Start each case with its prerequisites, using disposable accounts and local time. For each integrated run replace the dash with pass/fail, date, build, actual result and issue reference. Check saved changes again after restart. Use the Phase 2 sample credentials only in isolated tests.

- **View** and **Flask** denote HTTP tests with the real application and disposable SQLite databases. **Browser** indicates Chromium interactions. **Controller** and **Model** denote lower-level checks. A dash leaves space for the separate human run.
- Run `python -m pytest -q` from the project directory. All 52 tests passed, including 30 acceptance tests and 3 new integration tests. The new tests use the same six controllers, password hasher, views and SQLite store as main.py.
- The productivity tabs share /productivity. QA browser and timing checks run from the project directory using the optional Playwright setup in README.md.

## Accounts and ownership

| ID | Action | Expected result | Available evidence | Manual |
|---|---|---|---|---|
| AT-01 | Register Ali with padded Ali@Uni.edu and Password@1. Repeat normalized address with weak password. | One lowercase account. Both errors beside their fields. | View, browser registration | — |
| AT-02 | Try correct and wrong passwords. | Only valid login starts a session. Generic failure otherwise. | View, browser | — |
| AT-03 | Sign out and revisit profile. Separately restart the app. | Both paths require fresh login. | Browser logout and SQLite restart with stale session rejected | — |
| AT-04 | View Ali with EGP and unset phone and role. | Name and EGP shown, blank optional fields. | View | — |
| AT-05 | Change to Ali Hassan, select Student and clear phone. | Changes saved without changing privileges. | View fields. Permissions pending. | — |
| AT-06 | Set EGP, add an expense, try USD. | Currency error, EGP retained. | View with saved SQLite expense. EGP retained. | — |
| AT-07 | Try wrong then correct current password with NewPass@2. | First rejected, second allows new login. | View | — |
| AT-08 | Sign in as B and access A's task and goal. | No leaked records, denied writes, original data unchanged. | View list, delete and progress probes | — |

## Appointments, tasks and goals

| ID | Action | Expected result | Available evidence | Manual |
|---|---|---|---|---|
| AT-09 | Add Lab 10–11 then 12–11. | Save first, mark end time on second. | Flask valid save and reversed end time rejected | — |
| AT-10 | List 14:00 and 09:00 appointments. | 09:00 first. | Controller sorted a later entry inserted first | — |
| AT-11 | Move B from 12–13 into A at 10:30–11:30. Cancel warning. | B stays at 12–13. | Controller preserved B on conflict | — |
| AT-12 | Delete A and reload. | A absent. | Controller deletion | — |
| AT-13 | With A at 10–11 add 11–12 then confirm 10:30–11:30. | No warning for touching. Conflicting title and times shown before override. | Controller boundaries, Flask warning and confirm/cancel | — |
| AT-14 | Add Submit Report, 5 Dec 2026, High. | Starts To do. | View, browser | — |
| AT-15 | Open task list. | Title, priority, due date and status visible. | View, browser | — |
| AT-16 | Edit title and Medium to High while In progress. | Status preserved. | View, browser also checked Done | — |
| AT-17 | Delete task. | Removed from owner's list. | View | — |
| AT-18 | Reopen Done to To do then In progress. | All six directed changes permitted. | View, all six | — |
| AT-19 | Add Read 5 Books with blank target. | Saved at 0%. | View, browser | — |
| AT-20 | Open goal list. | Exact integer percentage and title. | View, browser | — |
| AT-21 | Rename a goal and clear 31 Dec 2026. | Blank target, progress retained. | View | — |
| AT-22 | Delete goal. | Goal removed. | View | — |
| AT-23 | Change 80% to 100% then 85%. | Completed then Active. | View, browser completion | — |

## Events and finance

| ID | Action | Expected result | Available evidence | Manual |
|---|---|---|---|---|
| AT-24 | Add Tech Talk at 15:00 without end time. | Optional end accepted. | Controller | — |
| AT-25 | List events at 18:00 and 08:00. | 08:00 first. | Controller | — |
| AT-26 | Rename delivered event then move start to tomorrow. | Rename retains delivery. Start change reschedules. | Controller | — |
| AT-27 | Delete event before one-hour reminder. | Reminder deleted and never displayed. | Controller removal and schema cascade | — |
| AT-28 | At 14:15 save one-hour reminder for 15:00. | Immediate single delivery. | Controller and SQLite reminder state checks | — |
| AT-29 | Miss 14:00, sign in 14:30 then 14:40. | First login delivers, second does not. | Flask login delivered once after missed reminder. No repeat on next login. | — |
| AT-30 | With November Food add general November then padded food from Nov 15 to Dec 15. | General allowed, same normalized overlap rejected. | SQLite acceptance test and Flask duplicate rejection | — |
| AT-31 | View budgets. | Show limits, dates, categories and thresholds. | Flask budget listing with amount, dates, category and threshold | — |
| AT-32 | Reduce 1000 to 900 with 750 spent and 80% threshold. | Ignore self, cross threshold at 83.3%. | Controller recalculation and self-exclusion | — |
| AT-33 | Delete Food while general also covers 100 Food expense. | Food flags gone, expense still counts in general. | SQLite acceptance and Flask deletion preserved both expenses | — |
| AT-34 | Enter Books 50.25 today, then 10.999 with tomorrow's date. | Accept first. Two field errors on second. | Flask invalid amount and future date errors together | — |
| AT-35 | List Nov 25 and Nov 10 expenses. | Nov 10 first. | Flask list displayed Nov 10 before Nov 25 | — |
| AT-36 | Move 200 Food to Transport. | Food down 200, Transport up 200. | SQLite category and period change checks | — |
| AT-37 | Delete 150 expense. | Matching totals fall by 150. | Flask deletion reduced general spending from 1050 to 750 | — |
| AT-38 | Review 1000 limit with 1050 spent. | Remaining −50, no overlapping budget double count. | Flask overage of 50 EGP and independent totals verified | — |
| AT-39 | Add 300 to 750 against 1000 at 80%, then reopen. | Two distinct alerts once. | Chromium one-budget double crossing, Flask two budgets, no repeat on refresh | — |

## Dashboard and summaries

| ID | Action | Expected result | Available evidence | Manual |
|---|---|---|---|---|
| AT-40 | Sign in with past, current and boundary items. | From now to before day 8, all pending tasks, active goals and current budget balances. | Model boundaries and controller pending task | — |
| AT-41 | Apply Dec 1–7 2026 then Dec 10–5. | Separate activity lists. End-date error preserves previous range. | Fixed in main. Flask included Dec 1 and 7, excluded Dec 8 and retained the range after 422. | — |
| AT-42 | Select all dates and padded lowercase food across months. | Only matching expenses and exact total. | Flask, 12.25 + 7.75 = 20.00, Rent excluded | — |
| AT-43 | Switch Active, Completed and All for 50% and 100% goals. | First, second, both respectively. | Flask, all three filters | — |
| AT-44 | Clear all-dates Food while goals show Completed. | Current month, all categories. Goals unchanged. | Flask | — |

## NFR01 · SQLite dashboard performance

Debian 13 Linux VM, AMD EPYC 9V74, 9.7 GiB visible RAM, Python 3.12, Chromium 158 headless. One signed-in account, 100 records of each of the six types. The clock was fixed to 1 December 2026 at 09:00. The test used the actual Flask pages and SQLite file, with no live user data. It measured from clicking submit through page load, visible results and two animation frames. Dashboard trials include password verification. Reproduce with `python qa/benchmark.py`.

| Operation (milliseconds) | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|
| Sign-in to dashboard | 311.5 | 262.8 | 247.6 | 216.0 | 265.6 |
| Activity, Dec 1–7 | 231.5 | 230.9 | 164.4 | 165.2 | 182.8 |
| Financial, Food across dates | 182.2 | 181.8 | 163.0 | 232.0 | 181.2 |
| Goals, All | 181.3 | 289.7 | 215.1 | 198.6 | 216.1 |

All 20 timings met the under-two-second target on this machine. The script checked 100 matching tasks, 100 goals and one matching expense for 12.25. Results may vary on other machines.

## C03 and NFR04.2 · recovery exercise

The integration test `test_finance_and_closed_database_restore` used a temporary, populated assistant.db and closed storage before copying it. It left the source intact and restored to a separate file. The copy was stored under a directory created with mode 0700 and file mode 0600 on Linux.

| Check | Observed result |
|---|---|
| One closed database file without a journal | Passed |
| Byte equality, SQL dump of all eight tables, integrity and foreign key checks | Passed |
| Reopen restored copy with old session cookie | Fresh sign-in required |
| Two budgets with saved threshold and over-budget flags | Both states preserved |
| Previously delivered and newly overdue reminders | Only the overdue reminder displayed, once |
| Attempt to read the protected folder as another ordinary OS user | Pending on target computer |

For the remaining check, use two separate ordinary OS accounts and a disposable database. Verify that the second account cannot list the backup directory or read the backup. Record the OS, permissions, result and date. Protect real backups separately from source control.

## NFR05 · first-time user exercise

Recruit five first-time student or university staff users. Give each a fresh signed-in test account with EGP selected, one To do task and no expenses. Start the timer when each participant receives the instructions. No hints during the run. Ask them to add a non-overlapping appointment, mark the existing task Done, record 50.25 EGP for Books and filter expenses to Books. Stop when the correct filtered total appears. Reload to verify all three saved changes. Count success only when all checks pass independently in under 10 minutes. At least four of five must succeed. Record anonymous participant codes only.

| Participant | Appointment saved | Task Done | Expense saved | Books total 50.25 | Elapsed | Outcome |
|---|---|---|---|---|---|---|
| P1 | — | — | — | — | — | Pending |
| P2 | — | — | — | — | — | Pending |
| P3 | — | — | — | — | — | Pending |
| P4 | — | — | — | — | — | Pending |
| P5 | — | — | — | — | — | Pending |

No participant sessions have been conducted. Score is undetermined.

## Integration review

- The new entry point constructs the SQLite repository, local clock, PBKDF2 hasher and all six controllers. PR 11 supplies the task, goal and finance implementations. All five blueprints run together.
- Integration tests confirmed missing and foreign task deletes receive identical denials, task and goal updates persist, the activity summary includes both date boundaries, and clearing a financial filter preserves the goal filter.
- Chromium tested registration, sign-in, task editing, completion, currency selection, budgeting, expense entry, alerts, refresh and sign-out. The dashboard, schedule, finance and productivity screens and profile passed width and ID checks at 375 and 1280 pixels. Reminder text escaping used a controlled payload. Separate Flask tests used the actual reminder service.
- Human acceptance walkthroughs, a second OS account permission check and five independent usability sessions remain open. The automated evidence above is recorded separately.
