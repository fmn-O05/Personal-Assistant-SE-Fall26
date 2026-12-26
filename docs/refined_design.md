# Refined System Design (Phase 3)

Software Engineering · Fall 2026 · Phase 3 · TA Hassan Mourad

## 1. MVC + Layered Structure

The prototype separates domain logic, persistence, orchestration, and HTTP views across five layers:

- **Models (`models/`)**: Pure Python domain entities implementing all 12 classes from Phase 2 Section 11 (`Person`, `User`, `Session`, `ScheduleItem`, `Appointment`, `Event`, `Reminder`, `Task`, `Goal`, `Budget`, `Expense`, `DashboardSummary`), plus enums (`Role`, `TaskPriority`, `TaskStatus`, `ReminderOption`, `GoalFilter`, `BudgetAlertType`), `BudgetAlert`, and structured exceptions. Models have zero `flask` or `sqlite3` imports.
- **Contracts (`interfaces.py`, `clock.py`, `security.py`)**: Abstract Base Classes for the four segregated repositories (`UserRepository`, `ScheduleRepository`, `ProductivityRepository`, `FinanceRepository`), `PasswordHasher` (`Pbkdf2PasswordHasher` / `FastTestHasher`), and `Clock` (`SystemClock` / `FakeClock`).
- **Persistence (`persistence/sqlite_store.py`)**: Single SQLite implementation backed by `schema.sql` (8 tables: `users`, `appointments`, `events`, `reminders`, `tasks`, `goals`, `budgets`, `expenses`), enabling `PRAGMA foreign_keys = ON` and `PRAGMA journal_mode = DELETE` on every connection for cascade deletion (`FR17`) and clean offline backups (`C03`, `NFR04`). `Session` and `DashboardSummary` stay in memory per active session (`FR02`, `FR26`). All monetary amounts are tracked in a single currency (`EGP`, `A06`).
- **Controllers (`controllers/`)**: `BaseController` enforces active session and `owner_id` ownership (`FR06`). Six feature controllers (`AuthController(user_repo, hasher, clock)`, `AppointmentController(schedule_repo)`, `EventController(schedule_repo, clock)`, `TaskGoalController(productivity_repo)`, `FinanceController(finance_repo, clock)`, `DashboardController(schedule_repo, productivity_repo, finance_repo, clock)`) inject only the interfaces they need.
- **Views (`views/`)**: Thin Flask app factory (`views/web_app.py`) wiring five modular Flask Blueprints (`auth`, `dashboard`, `schedule`, `tasks_goals`, `finance`), Jinja2 templates, and `views/static/style.css` for inline field errors (`NFR03`, `NFR05`), budget alert flashes (`FR24`), and periodic reminder checks (`FR19`, `A05`).

## 2. SOLID Principles Applied

| Principle | Where Applied in Codebase |
| :--- | :--- |
| **Single Responsibility (SRP)** | `User` enforces profile/credential invariants; `AuthController` coordinates registration and sign-in; `Pbkdf2PasswordHasher` handles password hashing; `SQLiteStore` handles SQL; `DashboardSummary` stores validated filter state only; Flask templates format UI messages. |
| **Open/Closed (OCP)** | `ScheduleItem(ABC)`, `PasswordHasher(ABC)`, and `Clock(ABC)` allow swapping hashers (`Pbkdf2PasswordHasher` / `FastTestHasher`), clocks (`SystemClock` / `FakeClock`), or new schedule item types without modifying callers. |
| **Liskov Substitution (LSP)** | `User` extends `Person` and delegates contact validation via `super().update_contact(full_name, phone)`; `Appointment` and `Event` both satisfy `ScheduleItem.validate_time_range()` and `is_upcoming(now, window_end)`. |
| **Interface Segregation (ISP)** | Persistence contracts are split into 4 focused ABCs (`UserRepository`, `ScheduleRepository`, `ProductivityRepository`, `FinanceRepository`) so each controller depends only on the operations it actually uses. |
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
        +update_profile(full_name, role, phone) void
        +update_password(password_hash, password_salt) void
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
        +matches_expense(expense) bool
        +calculate_total(expenses) Decimal
        +get_remaining(expenses) Decimal
        +evaluate_alerts(expenses) list~BudgetAlert~
        +overlaps_with(other) bool
        +is_current(today) bool
        +is_general() bool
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
        +normalized_financial_category() str
    }

    User "1" -- "0..*" Session : authenticates
    User *-- "0..*" ScheduleItem
    User *-- "0..*" Task
    User *-- "0..*" Goal
    User *-- "0..*" Budget
    User *-- "0..*" Expense
    User "1" -- "1" DashboardSummary : holds
    Budget "0..*" -- "0..*" Expense : tracks
```

## 4. Genuine Implementation Refinements from Phase 2

Only genuine architectural, separation-of-concerns, and web-security refinements separate Phase 3 from the Phase 2 Section 11 domain model:

| Refinement | Phase 2 Baseline | Phase 3 Implementation | Principle / Requirement |
| :--- | :--- | :--- | :--- |
| **Structured Budget Alerts** | `Budget.evaluateAlerts()` returns `List<String>`. | Returns structured `BudgetAlert` objects so Flask templates control alert formatting and display (`EGP`). | SRP (`FR24`) |
| **Password Hasher Injection** | `User.verifyPassword(password)` has no explicit hasher parameter. | `User.verify_password(plain_password, hasher)` accepts the `PasswordHasher` ABC, keeping PBKDF2 hashing out of the entity. | DIP / OCP (`NFR02`, `C02`) |
| **Credential & Auth Delegation** | `User` holds password verification and profile updates alongside entity state. | `AuthController` hashes passwords and coordinates repositories, passing `(password_hash, password_salt)` to `User.update_password()`; `User.update_profile()` delegates contact validation to `super().update_contact()`. | SRP / LSP (`FR01`–`FR05`) |
| **Web Security & Overlap Re-Check** | Domain model does not model HTTP forms, cookies, or CSRF tokens. | `views/web_app.py` enforces global `_csrf` validation (`400`), `HttpOnly`/`SameSite=Lax` session cookies, and `Cache-Control: no-store`. `schedule_routes.py` validates hidden `confirmed_start_time`/`confirmed_end_time` so editing times on a `409` conflict page re-checks overlap before saving. | Security / Integrity (`FR06`, `FR09`, `A02`) |
