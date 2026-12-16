# Phase 3 verification log · 16 December 2026

**Assigned owner** — Mohamed Alaaeldin, 20220542. Source of cases — Phase 2 SRS §10. Quality targets — §7.2 and C03. This is a pre-integration run. All 44 integrated manual results remain open. No human tester sign-off is claimed.

## How to read and repeat the checks

The action and expected result columns form the manual script. Start each case with its prerequisites, using disposable accounts and local time. For each integrated run replace the dash with pass/fail, date, build, actual result and issue reference. Check saved changes again after restart. Use the Phase 2 sample credentials only in isolated tests.

- **View** means the Flask test client exercised the delivered routes and templates with temporary controller substitutes. **Browser** adds Chromium interaction. **Model** means only the available domain or schema behavior was exercised. **Pending** means no relevant execution evidence yet. Read qualifiers for partial coverage.
- The base suite passed 14/14. From the project directory run `python -m pytest -q`, `python ../QA/check_views.py`, `python ../QA/check_rules.py` and `python ../QA/workload.py`. The QA scripts use assertions, so leave Python optimization disabled.
- For optional browser checks install `python -m pip install playwright` and `python -m playwright install chromium` or set CHROMIUM_PATH to a local Chromium executable. Run `python ../QA/browser_check.py` and `python ../QA/workload.py --browser`. These dependencies are for QA only.

## Accounts and ownership

| ID | Action | Expected result | Available evidence | Manual |
|---|---|---|---|---|
| AT-01 | Register Ali with padded Ali@Uni.edu and Password@1. Repeat normalized address with weak password. | One lowercase account. Both errors beside their fields. | View, browser registration | — |
| AT-02 | Try correct and wrong passwords. | Only valid login starts a session. Generic failure otherwise. | View, browser | — |
| AT-03 | Sign out and revisit profile. Separately restart the app. | Both paths require fresh login. | Browser logout, view session removal. Restart pending. | — |
| AT-04 | View Ali with EGP and unset phone and role. | Name and EGP shown, blank optional fields. | View | — |
| AT-05 | Change to Ali Hassan, select Student and clear phone. | Changes saved without changing privileges. | View fields. Permissions pending. | — |
| AT-06 | Set EGP, add an expense, try USD. | Currency error, EGP retained. | View with simulated financial lock. Actual expense pending. | — |
| AT-07 | Try wrong then correct current password with NewPass@2. | First rejected, second allows new login. | View | — |
| AT-08 | Sign in as B and access A's task and goal. | No leaked records, denied writes, original data unchanged. | View list, delete and progress probes | — |

## Appointments, tasks and goals

| ID | Action | Expected result | Available evidence | Manual |
|---|---|---|---|---|
| AT-09 | Add Lab 10–11 then 12–11. | Save first, mark end time on second. | Model | — |
| AT-10 | List 14:00 and 09:00 appointments. | 09:00 first. | Pending | — |
| AT-11 | Move B from 12–13 into A at 10:30–11:30. Cancel warning. | B stays at 12–13. | Pending | — |
| AT-12 | Delete A and reload. | A absent. | Pending | — |
| AT-13 | With A at 10–11 add 11–12 then confirm 10:30–11:30. | No warning for touching. Conflicting title and times shown before override. | Model overlap only | — |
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
| AT-24 | Add Tech Talk at 15:00 without end time. | Optional end accepted. | Model | — |
| AT-25 | List events at 18:00 and 08:00. | 08:00 first. | Pending | — |
| AT-26 | Rename delivered event then move start to tomorrow. | Rename retains delivery. Start change reschedules. | Model | — |
| AT-27 | Delete event before one-hour reminder. | Reminder deleted and never displayed. | Schema cascade only | — |
| AT-28 | At 14:15 save one-hour reminder for 15:00. | Immediate single delivery. | Model due check only | — |
| AT-29 | Miss 14:00, sign in 14:30 then 14:40. | First login delivers, second does not. | Model delivery flag only | — |
| AT-30 | With November Food add general November then padded food from Nov 15 to Dec 15. | General allowed, same normalized overlap rejected. | Model | — |
| AT-31 | View budgets. | Show limits, dates, categories and thresholds. | Pending | — |
| AT-32 | Reduce 1000 to 900 with 750 spent and 80% threshold. | Ignore self, cross threshold at 83.3%. | Model calculation only | — |
| AT-33 | Delete Food while general also covers 100 Food expense. | Food flags gone, expense still counts in general. | Pending | — |
| AT-34 | Enter Books 50.25 today, then 10.999 with tomorrow's date. | Accept first. Two field errors on second. | Model | — |
| AT-35 | List Nov 25 and Nov 10 expenses. | Nov 10 first. | Pending | — |
| AT-36 | Move 200 Food to Transport. | Food down 200, Transport up 200. | Model | — |
| AT-37 | Delete 150 expense. | Matching totals fall by 150. | Model empty-list calculation only | — |
| AT-38 | Review 1000 limit with 1050 spent. | Remaining −50, no overlapping budget double count. | Model remaining amount | — |
| AT-39 | Add 300 to 750 against 1000 at 80%, then reopen. | Two distinct alerts once. | Model transitions, UI pending | — |

## Dashboard and summaries

| ID | Action | Expected result | Available evidence | Manual |
|---|---|---|---|---|
| AT-40 | Sign in with past, current and boundary items. | From now to before day 8, all pending tasks, active goals and current budget balances. | Model time boundaries only | — |
| AT-41 | Apply Dec 1–7 2026 then Dec 10–5. | Separate activity lists. End-date error preserves previous range. | Model filter state | — |
| AT-42 | Select all dates and padded lowercase food across months. | Only matching expenses and exact total. | Pending | — |
| AT-43 | Switch Active, Completed and All for 50% and 100% goals. | First, second, both respectively. | Pending | — |
| AT-44 | Clear all-dates Food while goals show Completed. | Current month, all categories. Goals unchanged. | Model | — |

## NFR01 · synthetic timing run

Debian 13 Linux virtual machine, AMD EPYC 9V74, 9.7 GiB visible RAM, Python 3.12, Chromium 158 headless. One synthetic owner. 100 records each of appointments, events, tasks, goals, budgets and expenses plus two linked reminders. Synthetic reference time 1 Dec 2026 at midnight. Five separate local requests per operation. Times in milliseconds from browser navigation through query, HTML render, visible results and two animation frames.

| Temporary report | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|
| Dashboard | 115.5 | 59.6 | 64.5 | 63.8 | 62.3 |
| Activity | 64.4 | 111.4 | 78.5 | 66.0 | 96.1 |
| Financial | 82.0 | 62.8 | 82.4 | 63.6 | 81.9 |
| Active goals | 64.7 | 92.4 | 61.0 | 115.0 | 65.0 |

These timings cover simplified SQL and plain report pages only. NFR01 remains open. Repeat on the merged application from successful sign-in to visible dashboard and from each filter submission to visible results. Record all 20 values and verify each is below 2000 ms.

## C03 and NFR04.2 · recovery exercise

Closed the seeded SQLite connection in DELETE journal mode. Copied the file into an owner-only directory (0700), set backup mode 0600, then restored into a separate file. Byte equality, full SQL dump equality across eight tables, integrity and foreign-key checks passed. Both reminder delivery values and the budget threshold and over-limit flags survived. No live data was accessed.

A second ordinary OS account was unavailable. Verify access denial from a separate account on the deployment machine. With the merged app stopped, repeat against a disposable real application database, launch the restored copy and verify overdue undelivered reminders appear only once. Retain the original database separately. Later changes are outside the snapshot.

## Quality review and merge checks

- The source archive includes repository interfaces but no concrete store or feature controllers. The design describes the intended end state. Confirm controller method names, session lookup, ownership checks and reminder payloads against README before merge.
- The architecture tests check layer imports. Models expose structured validation errors. The expense constructor permits omitted today, so E must supply clock.today() during creation and editing to enforce AT-34. Use production PBKDF2 and keep FastTestHasher in tests only.
- NFR06 checks passed on supplied views for multiple inline errors, generic login errors, hidden password values, missing CSRF rejection, unique field IDs and no horizontal overflow at 375 and 1280 pixels. Injected reminder markup rendered as text. Test reversed ranges in teammate forms after integration.
- GitHub returned no open PRs for review. For each new PR record its number and revision, repeat tests, check changed files against ownership, inspect cross-account access and error handling, and verify no database, secret or cache files are tracked. No PR approval or merge was performed.
