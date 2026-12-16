# Phase 3 verification log · 16 December 2026

**Assigned owner** — Mohamed Alaaeldin, 20220542. Source of cases — Phase 2 SRS §10. Quality targets — §7.2 and C03. Partial integration of main a943178 and PR 8 at 175cbfc with the updated views. All 44 integrated manual results remain open. No human tester sign-off is claimed.

## How to read and repeat the checks

The action and expected result columns form the manual script. Start each case with its prerequisites, using disposable accounts and local time. For each integrated run replace the dash with pass/fail, date, build, actual result and issue reference. Check saved changes again after restart. Use the Phase 2 sample credentials only in isolated tests.

- **View** means a Flask client exercised the updated forms with the merged authentication controller, team Flask factory, in-memory store and a task/goal substitute. **Browser** means real Chromium interactions against the same preview. **Controller** uses the merged controllers with the team’s InMemoryStore. **Model** covers domain behavior only. A dash means the integrated manual run is pending.
- Run the team suite from the repository root with `python -m pytest -q`. The merged suite passed 19/19. Additional local checks covered login and dashboard redirects, anonymous access, simultaneous field errors, six directed task transitions, goal reopening, deletion and cross-account denials. The local QA harness is separate from the repository.
- The task list and goal list are tabs on /productivity. Account tests use separate currency and password submissions. Repeat the tests against the merged build using fresh test accounts and a controlled clock for time-sensitive cases.

## Accounts and ownership

| ID | Action | Expected result | Available evidence | Manual |
|---|---|---|---|---|
| AT-01 | Register Ali with padded Ali@Uni.edu and Password@1. Repeat normalized address with weak password. | One lowercase account. Both errors beside their fields. | View, browser registration | — |
| AT-02 | Try correct and wrong passwords. | Only valid login starts a session. Generic failure otherwise. | View, browser | — |
| AT-03 | Sign out and revisit profile. Separately restart the app. | Both paths require fresh login. | Browser logout, view session removal. Restart pending. | — |
| AT-04 | View Ali with EGP and unset phone and role. | Name and EGP shown, blank optional fields. | View | — |
| AT-05 | Change to Ali Hassan, select Student and clear phone. | Changes saved without changing privileges. | View fields. Permissions pending. | — |
| AT-06 | Set EGP, add an expense, try USD. | Currency error, EGP retained. | View with a saved in-memory expense. EGP retained. | — |
| AT-07 | Try wrong then correct current password with NewPass@2. | First rejected, second allows new login. | View | — |
| AT-08 | Sign in as B and access A's task and goal. | No leaked records, denied writes, original data unchanged. | View list, delete and progress probes | — |

## Appointments, tasks and goals

| ID | Action | Expected result | Available evidence | Manual |
|---|---|---|---|---|
| AT-09 | Add Lab 10–11 then 12–11. | Save first, mark end time on second. | Model | — |
| AT-10 | List 14:00 and 09:00 appointments. | 09:00 first. | Controller sorted a later entry inserted first | — |
| AT-11 | Move B from 12–13 into A at 10:30–11:30. Cancel warning. | B stays at 12–13. | Controller preserved B on conflict | — |
| AT-12 | Delete A and reload. | A absent. | Controller deletion | — |
| AT-13 | With A at 10–11 add 11–12 then confirm 10:30–11:30. | No warning for touching. Conflicting title and times shown before override. | Controller touching and confirmed overlap | — |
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
| AT-28 | At 14:15 save one-hour reminder for 15:00. | Immediate single delivery. | Controller delivery and save call | — |
| AT-29 | Miss 14:00, sign in 14:30 then 14:40. | First login delivers, second does not. | Flask login delivered once after missed reminder. No repeat on next login. | — |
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
| AT-40 | Sign in with past, current and boundary items. | From now to before day 8, all pending tasks, active goals and current budget balances. | Model boundaries and controller pending task | — |
| AT-41 | Apply Dec 1–7 2026 then Dec 10–5. | Separate activity lists. End-date error preserves previous range. | Fixed in main. Flask included Dec 1 and 7, excluded Dec 8 and retained the range after 422. | — |
| AT-42 | Select all dates and padded lowercase food across months. | Only matching expenses and exact total. | Flask, 12.25 + 7.75 = 20.00, Rent excluded | — |
| AT-43 | Switch Active, Completed and All for 50% and 100% goals. | First, second, both respectively. | Flask, all three filters | — |
| AT-44 | Clear all-dates Food while goals show Completed. | Current month, all categories. Goals unchanged. | Flask | — |

## NFR01 · integrated dashboard with in-memory storage

Debian 13 Linux VM, AMD EPYC 9V74, 9.7 GiB visible RAM, Python 3.12, headless Chromium 158. One account with 100 appointments, tasks, goals, events, budgets and expenses each. Local reference time 1 December 2026 at 09:00. Flask served the merged app factory, controllers and dashboard templates with the team’s InMemoryStore. Records were seeded directly. Each interval starts before clicking submit and ends after page load, visible results and two animation frames. Dashboard timings include PBKDF2 authentication.

| Operation (milliseconds) | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|
| Sign-in to dashboard | 316.4 | 214.4 | 213.4 | 215.7 | 232.9 |
| Activity, Dec 1–7 | 250.9 | 232.5 | 196.3 | 182.4 | 182.5 |
| Financial, Food across dates | 178.2 | 179.8 | 198.7 | 182.1 | 165.3 |
| Goals, All | 198.6 | 215.9 | 196.8 | 215.8 | 164.8 |

All 20 trials were under two seconds in this configuration. The test checked 100 matching tasks, 100 goals and a filtered Food total of 12.25. Repeat with the final SQLite repository before sign-off.

## C03 and NFR04.2 · recovery exercise

Closed the seeded SQLite connection in DELETE journal mode. Copied the file into an owner-only directory (0700), set backup mode 0600, then restored into a separate file. Byte equality, full SQL dump equality across eight tables, integrity and foreign-key checks passed. Both reminder delivery values and the budget threshold and over-limit flags survived. No live data was accessed.

A second ordinary OS account was unavailable. Verify access denial from a separate account on the deployment machine. With the merged app stopped, repeat against a disposable real application database, launch the restored copy and verify overdue undelivered reminders appear only once. Retain the original database separately. Later changes are outside the snapshot.

## Final SQLite run worksheet

Record the build SHA, date, tester, OS, CPU and RAM. With one user and 100 appointments, 100 tasks, 100 goals, 100 events, 100 budgets and 100 expenses, measure the visible results in seconds. Check correctness before accepting any trial. Each measurement must be under two seconds.

| Operation | 1 | 2 | 3 | 4 | 5 | Result |
|---|---|---|---|---|---|---|
| Sign-in to dashboard | — | — | — | — | — | Pending |
| Activity filter | — | — | — | — | — | Pending |
| Financial filter | — | — | — | — | — | Pending |
| Goal filter | — | — | — | — | — | Pending |

| Recovery step on disposable build | Actual result |
|---|---|
| Stop the server and verify one closed database with no active journal. Save a protected copy. | Pending |
| Confirm a separate ordinary OS account cannot read the backup folder or file. | Pending |
| Move the test original aside. Restore the backup into the test app and reopen. Require a fresh sign-in. | Pending |
| Compare all rows and flags. Check a missed reminder fires once and a delivered reminder stays silent. | Pending |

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

- PRs 6, 9 and 10 supply the current controllers, shared Flask helpers and schedule/dashboard pages. Login now unpacks Session and User directly. Both access exceptions use the factory’s generic 403 response. Missing and foreign task deletes produced identical responses in the local substitute.
- The former AT-41 omission is resolved. A Flask test submitted valid and invalid filters against the actual activity template. Activity, financial and goal filters remained independent in the exercised cases.
- Chromium exercised account creation, sign-in, task editing, goal completion and logout. Dashboard, schedule, tasks, goals and profile fit 375 and 1280 pixel widths without horizontal page overflow or duplicate IDs. A mocked reminder rendered markup literally. Separate Flask checks exercised actual missed and immediately due reminders.
- Without the task/goal controller, the productivity route returns a descriptive 503 page. Recheck CRUD, authorization and saved state with the assigned implementation. Finance CRUD, final persistence, five first-time participants and the full manual run remain outstanding.
