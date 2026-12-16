# Refined System Design (Phase 3)

## 1. MVC + Layered Structure

The prototype separates domain logic, persistence, orchestration, and HTTP views:

- **Models (`models/`)**: Pure Python domain entities implementing all 12 classes from Phase 2 Section 11 (`Person`, `User`, `Session`, `ScheduleItem`, `Appointment`, `Event`, `Reminder`, `Task`, `Goal`, `Budget`, `Expense`, `DashboardSummary`) plus enums and structured exceptions. Models have zero `flask` or `sqlite3` imports.
- **Contracts (`interfaces.py`)**: Abstract Base Classes for the four segregated repositories (`UserRepository`, `ScheduleRepository`, `ProductivityRepository`, `FinanceRepository`), `PasswordHasher`, and `Clock`.
- **Persistence (`persistence/sqlite_store.py`)**: Single SQLite implementation backed by `schema.sql` (8 tables), enabling `PRAGMA foreign_keys = ON` and `PRAGMA journal_mode = DELETE` on every connection for cascade deletion (`FR10.4`) and clean offline file backups (`C03`, `NFR04.2`). `Session` and `DashboardSummary` stay in memory per active user session (`FR02.2`, `A11`).
- **Controllers (`controllers/`)**: `BaseController` enforces active session and `owner_id` ownership (`FR04`); feature controllers inject only the repository/service interfaces they need.
- **Views (`views/`)**: Thin Flask app factory (`web_app.py`) wiring modular **Flask Blueprints** (auth/profile, schedule, tasks/goals, finance, dashboard) and Jinja2 templates for field-level inline errors (`NFR06`), budget alert flashes (`FR14.3`–`FR14.4`), and periodic reminder checks (`A06`).

## 2. SOLID Principles Applied

| Principle | Where Applied in Codebase |
| :--- | :--- |
| **Single Responsibility (SRP)** | `User` holds user attributes and profile rules; `AuthController` coordinates sign-up/sign-in; `Pbkdf2PasswordHasher` handles hashing; `SQLiteStore` handles SQL; `DashboardSummary` holds filter state only. |
| **Open/Closed (OCP)** | `ScheduleItem(ABC)`, `PasswordHasher(ABC)`, and `Clock(ABC)` allow swapping hashers (`Pbkdf2PasswordHasher` / `FastTestHasher`), clocks (`SystemClock` / `FakeClock`), or new schedule types without changing callers. |
| **Liskov Substitution (LSP)** | `User` extends `Person` preserving contact behavior; `Appointment` and `Event` both satisfy `ScheduleItem.validate_time_range()` and `is_upcoming(now, window_end)` cleanly without broken preconditions. |
| **Interface Segregation (ISP)** | Persistence contracts are split into 4 focused ABCs (`UserRepository`, `ScheduleRepository`, `ProductivityRepository`, `FinanceRepository`) so each controller depends only on the operations it uses. |
| **Dependency Inversion (DIP)** | Controllers and `User.verify_password()` depend on ABCs in `interfaces.py`, wired in `main.py` via constructor injection. |

## 3. Refined Class Diagram

```mermaid
classDiagram
    class Person {
        #full_name: str
        #email: str
        #phone: Optional~str~
        +update_contact(full_name, phone) void
    }
    class User {
        -user_id: str
        -password_hash: str
        -password_salt: str
        -role: Optional~Role~
        -currency: Optional~Currency~
        +update_profile(full_name, role, phone) void
        +apply_currency(currency) void
        +update_password_credentials(password_hash, password_salt) void
        +verify_password(plain_password, hasher) bool
        +credentials_for_storage() tuple
        +to_profile_dict() dict
    }
    Person <|-- User

    class Session {
        -session_id: str
        -user_id: str
        -started_at: datetime
        -active: bool
        +is_active() bool
        +authorize_owner(owner_id) bool
        +close() void
    }

    class ScheduleItem {
        <<abstract>>
        #item_id: str
        #owner_id: str
        #title: str
        #start_time: datetime
        +validate_time_range() bool*
        +is_upcoming(now, window_end) bool
    }
    class Appointment {
        -end_time: datetime
        +validate_time_range() bool
        +edit_details(title, start_time, end_time) bool
        +overlaps_with(other) bool
    }
    class Event {
        -end_time: Optional~datetime~
        -reminder: Optional~Reminder~
        +validate_time_range() bool
        +edit_details(title, start_time, end_time) bool
        +set_reminder(option, reminder_id) Optional~Reminder~
        +cancel_reminder() void
    }
    class Reminder {
        -reminder_id: str
        -event_id: str
        -option: ReminderOption
        -scheduled_time: Optional~datetime~
        -delivered: bool
        +is_due(now) bool
        +mark_delivered() void
        +reschedule(event_start, option) void
        +cancel() void
    }
    ScheduleItem <|-- Appointment
    ScheduleItem <|-- Event
    Event *-- "0..1" Reminder

    class Task {
        -task_id: str
        -owner_id: str
        -title: str
        -due_date: date
        -priority: TaskPriority
        -status: TaskStatus
        +edit_details(title, due_date, priority) void
        +update_status(new_status) void
        +is_pending() bool
    }
    class Goal {
        -goal_id: str
        -owner_id: str
        -title: str
        -target_date: Optional~date~
        -progress: int
        +edit_details(title, target_date) void
        +update_progress(progress) bool
        +is_completed() bool
        +is_active() bool
    }
    class Budget {
        -budget_id: str
        -owner_id: str
        -amount: Decimal
        -start_date: date
        -end_date: date
        -threshold_percent: int
        -category: str
        -threshold_alert_triggered: bool
        -over_budget_alert_triggered: bool
        +edit_details(amount, start_date, end_date, threshold_percent, category) void
        +calculate_total(expenses) Decimal
        +get_remaining(expenses) Decimal
        +evaluate_alerts(expenses) list~BudgetAlert~
        +overlaps_with(other) bool
        +is_current(today) bool
        +is_general() bool
        +matches_expense(expense) bool
        +normalized_category() str
    }
    class Expense {
        -expense_id: str
        -owner_id: str
        -amount: Decimal
        -date: date
        -category: str
        -description: str
        +edit_details(amount, expense_date, category, description, today) void
        +matches_budget(budget) bool
        +get_normalized_category() str
    }
    class DashboardSummary {
        -owner_id: str
        -activity_start_date: date
        -activity_end_date: date
        -financial_start_date: Optional~date~
        -financial_end_date: Optional~date~
        -financial_all_dates: bool
        -financial_category: str
        -goal_filter: GoalFilter
        +set_activity_filter(start_date, end_date) void
        +set_financial_filter(start_date, end_date, all_dates, category) void
        +set_goal_filter(goal_filter) void
        +clear_activity(today) void
        +clear_financial(today) void
        +clear_goal() void
    }

    User *-- "0..1" Session
    User *-- "0..*" ScheduleItem
    User *-- "0..*" Task
    User *-- "0..*" Goal
    User *-- "0..*" Budget
    User *-- "0..*" Expense
    User "1" -- "1" DashboardSummary : views
    Budget "0..*" -- "0..*" Expense : tracks
```

## 4. Implementation Refinements from Phase 2

| Area | Phase 2 Ambiguity | Phase 3 Resolution |
| :--- | :--- | :--- |
| **Time Basis (`A02`)** | `UC05` mentioned UTC while `A02` required device local time. | All dates, times, overlaps, and reminders use local time via `Clock` (`A02`). |
| **Task Transitions (`FR07.5`)** | Section 14.3 omitted direct `Done -> To do` edge; `FR07.5` and `AT-18` allow all 6 transitions. | `Task.update_status()` supports all transitions across `To do`, `In progress`, and `Done`. |
| **Registration Fields (`A01`)** | `UC01` listed optional role/phone at sign-up while `A01`, `AT-01`, and `AT-04` keep them in profile. | `User` supports optional `role`/`phone` via `update_profile()`, while registration collects name, email, and password (`FR01`). |
| **Currency Lock (`FR03.3`)** | `UC03 A1` only mentioned budgets; `A07`, `FR03.3`, and `AT-06` lock on any budget or expense. | `FinanceRepository.has_financial_records(owner_id)` checks both `budgets` and `expenses`. |
| **Reminder Delivery (`A06`, `FR11.1`)** | Figure 14.1 missed direct `Scheduled -> Due` on rescheduling and save-time checks. | `Reminder.reschedule()` recomputes schedule with `delivered=False`; controller checks `is_due(clock.now())` on save, sign-in, and periodic polls. |
| **Auth & Profile Responsibility (SRP)** | Phase 2 Class Diagram placed `register`, `signIn`, and `setCurrency` directly on `User`. | Moved repository-backed workflows to `AuthController`; `User` enforces entity invariants only. |
| **Dashboard Summary State (SRP)** | Phase 2 `DashboardSummary` combined filter state with database queries. | `DashboardSummary` holds validated filter state in session memory; `DashboardController` runs queries and aggregations. |
| **Structured Budget Alerts (SRP)** | Phase 2 `Budget.evaluateAlerts()` returned formatted UI strings. | Returns structured `BudgetAlert` objects so Flask templates control alert formatting and display. |
