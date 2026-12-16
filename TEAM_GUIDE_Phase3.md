# دليل التنفيذ والعقود الموحد — Phase 3 (Personal Assistant)

> **الغرض من الملف ده:** أي عضو في التيم يقدر ينسخ فرع `main` من GitHub ويقرأ الملف ده **لوحده** (أو يديه لأي مساعد برمجي معاه) ويكتب ملفاته فوراً بحيث الكل يتكامل من أول مرة بدون تضارب أو رجوع لتفاصيل متفرقة.

---

## 1. الوضع الفعلي الآن والتقنية المعتمدة

- **المشروع:** تطبيق **Personal Assistant** (Software Engineering — Fall 26 — المعيد: **حسن مراد**).
- **الريبو العام على GitHub:** `https://github.com/fmn-O05/Personal-Assistant-SE-Fall26`
- **المطلوب تسليمه في Phase 3:**
  1. نموذج كود شغال (**Working Code Prototype**) مطبّق لـ **MVC + SOLID** (`python main.py`).
  2. رابط ريبو GitHub العام متضمناً الكود + اختبارات **`pytest`** الآلية (**>= 3** ونستهدف **15+** اختبارات قبول من Section 10 للـ **+10 Bonus**).
- **التقنية الموحّدة:** **`Python 3.10+`** + **`SQLite` (`sqlite3`)** + **`Flask 3.x`** (Jinja2 HTML/CSS) + **`pytest`** (`pip install -r requirements.txt`).
- **الحالة الحقيقية على `main` الآن (`1288162`):**
  - **PR #1، PR #2، وPR #3 مدموجة بالكامل في `main`:** الأساس المعماري الكامل لـ **وحدة `B+C`** موجود ومختبر (`14 passed in pytest`) — شاملاً الـ 12 كلاس في `models/`، و`NotFoundError`، وتقييد `[0-9]` في `parse_money`، وحماية `self` في `overlaps_with`، وتوحيد `Reminder(NONE)` في `Event.__init__`، و`COLLATE NOCASE` على `users.email`، و`reminders.option CHECK ('1 hour', '24 hours')`، وعقود `interfaces.py`، و`security.py`، و`clock.py`، و`base_controller.py`، و`docs/refined_design.md`.
  - **فرع `main` مقفول بحماية + `.github/CODEOWNERS`:** ممنوع الـ `Push` المباشر على `main` لغير الـ Admin، وأي Pull Request يتطلب **موافقة واحدة من `@fmn-O05` (عمر) أو `@moa547` (محمد علاء)** قبل الدمج.
  - **كل الـ 5 أعضاء فعّالون الآن كـ Collaborators (0 دعوات معلّقة):** `fmn-O05` (`admin` — عمر)، `hamedayad` (`write` — حامد)، `moa547` (`write` — محمد علاء)، `mohamed-ashraf111` (`write` — محمد أشرف `D`)، `Abdelrahman050` (`write` — عبد الرحمن حازم `E`).

### حالة الإنجاز: ما تم إنجازه وما هو متبقي (يُحدّث مع كل PR)

**✅ ما تم إنجازه وموجود فعلاً على `main` (21 ملفاً قبل هذا الدليل — الأساس جاهز والبرنامج لم يكتمل بعد للتشغيل الكامل):**
- [x] إعداد المشروع والحماية: `.gitignore`, `requirements.txt`, `.github/CODEOWNERS`, و`README.md` مبدئي (`@fmn-O05`)
- [x] قاعدة البيانات والعقود المشتركة: `schema.sql` (8 جداول), `interfaces.py`, `security.py`, `clock.py`, `controllers/__init__.py`, `controllers/base_controller.py` (`وحدة B+C`)
- [x] كل الـ 12 كلاس + Enums + Exceptions: `models/__init__.py`, `enums.py`, `exceptions.py`, `person.py`, `schedule.py`, `task.py`, `goal.py`, `finance.py`, `dashboard.py` (`وحدة B+C`)
- [x] اختبارات الأساس وتوثيق التصميم: `tests/test_models.py` (14/14 ناجح) و`docs/refined_design.md` (`وحدة B+C`)

**⏳ ما هو متبقي حتى التسليم النهائي (حوالي 60% من التطبيق القابل للتشغيل):**
- [ ] **Wave 1 — التخزين (`@Abdelrahman050` / E):** `persistence/__init__.py`, `persistence/sqlite_store.py` *(أعلى أولوية — يفتح التكامل للكل)*
- [ ] **Wave 1 — Controllers D (`@mohamed-ashraf111` / D):** `controllers/auth_controller.py`, `appointment_controller.py`, `event_controller.py`, `dashboard_controller.py`
- [ ] **Wave 1 — قوالب الأساس (`@moa547` / علاء):** `views/static/style.css`, `views/templates/base.html`, `views/templates/auth_profile.html`, `views/templates/tasks_goals.html`
- [ ] **Wave 2 — Controllers E + اختبارات البونص (`@Abdelrahman050` / E):** `controllers/task_goal_controller.py`, `controllers/finance_controller.py`, `tests/test_acceptance.py` (`>= 15` اختبار قبول لـ `+10 Bonus`) + تحديث `controllers/__init__.py`
- [ ] **Wave 3 — واجهة Flask والتشغيل (`وحدة B+C` + الجميع):** `views/__init__.py`, `views/web_app.py`, `views/routes/__init__.py`, `dashboard_routes.py`/`dashboard.html` (`B+C`), `main.py` (`B+C`), `schedule_routes.py`/`schedule.html` (`D`), `finance_routes.py`/`finance.html` (`E`), `auth_routes.py`/`tasks_goals_routes.py` (`علاء`)
- [ ] **Wave 3 — الجودة والاختبار اليدوي (`@moa547` / علاء):** مراجعة جودة الكود للكل + `docs/manual_qa_nfr_log.md` (`AT-01..AT-44`, `NFR01`, `C03`, `NFR05`) + تحديث `README.md` الكامل + إزالة `TEAM_GUIDE_Phase3.md` بـ `git rm` قبل التسليم إن رغبتم.

---

## 2. المعمارية وشجرة المشروع (`1 File = 1 Owner`)

المشروع مقسّم بنمط **MVC** في 4 طبقات:
- **`models/`**: الكيانات وقواعد العمل (12 كلاس) — **0% `flask` و0% `sqlite3`**.
- **`persistence/`**: تخزين SQLite عبر تنفيذ عقود `interfaces.py`.
- **`controllers/`**: تنسيق العمليات وفحص السيشن والملكية (`BaseController`) — **0% `flask`**.
- **`views/`**: واجهات **Flask Blueprints** خفيفة (مصنع التطبيق ومساعدات الجلسة في `web_app.py` + ملف Route مستقل لكل مالك) — **0% Business Logic** في القوالب أو الـ Routes.

```text
Personal-Assistant-SE-Fall26/
├── main.py                              # [وحدة B+C] Composition Root: SQLiteStore + Pbkdf2PasswordHasher + SystemClock + 6 Controllers + Flask
├── interfaces.py                        # [وحدة B+C — جاهز] UserRepository, ScheduleRepository, ProductivityRepository, FinanceRepository, PasswordHasher, Clock
├── security.py                          # [وحدة B+C — جاهز] Pbkdf2PasswordHasher (NFR02) + FastTestHasher
├── clock.py                             # [وحدة B+C — جاهز] SystemClock (A02 Local Time) + FakeClock
├── schema.sql                           # [وحدة B+C — جاهز] جداول SQLite الـ 8 + PRAGMA foreign_keys = ON
├── requirements.txt                     # [وحدة B+C — جاهز] flask, pytest
├── .gitignore                           # [وحدة B+C — جاهز] __pycache__, .venv, *.db
├── .github/CODEOWNERS                   # [وحدة B+C — جاهز] * @fmn-O05 @moa547
├── TEAM_GUIDE_Phase3.md                 # [دليل تنسيق الفريق — يُحدّث أولاً بأول ويمكن حذفه قبل التسليم بـ git rm دون المساس بتاريخ الـ Commits]
│
├── models/                              # [وحدة B+C — جاهز] الـ 12 كلاس + enums + exceptions
│   ├── __init__.py                      # يعيد تصدير كل الموديلات + is_pure_date, parse_money, validate_email, validate_password_strength...
│   ├── enums.py                         # Role, Currency, TaskStatus, TaskPriority, ReminderOption, GoalFilter, BudgetAlertType
│   ├── exceptions.py                    # ValidationError(field_errors), AuthenticationError, AuthorizationError, NotFoundError, ConflictError
│   ├── person.py                        # Person, User, Session + helpers
│   ├── schedule.py                      # ScheduleItem(ABC), Appointment, Event, Reminder
│   ├── task.py                          # Task
│   ├── goal.py                          # Goal
│   ├── finance.py                       # parse_money(), BudgetAlert, Budget, Expense
│   └── dashboard.py                     # DashboardSummary
│
├── persistence/                         # [الشخص E — 5 pts]
│   ├── __init__.py
│   └── sqlite_store.py                  # SQLiteStore تنفيذ واحد للـ 4 Repository ABCs
│
├── controllers/                         # [Base: B+C | Feature Logic: D (10 pts) + E (5 pts)]
│   ├── __init__.py                      # يصدّر الـ Controllers بعد بنائها
│   ├── base_controller.py               # [وحدة B+C — جاهز] require_active_session(), require_owner()
│   ├── auth_controller.py               # [الشخص D] FR01–FR04
│   ├── appointment_controller.py        # [الشخص D] FR05–FR06
│   ├── event_controller.py              # [الشخص D] FR10–FR11
│   ├── dashboard_controller.py          # [الشخص D] FR15–FR16
│   ├── task_goal_controller.py          # [الشخص E] FR07–FR09
│   └── finance_controller.py            # [الشخص E] FR12–FR14
│
├── views/                               # [قيادة محمد علاء + Flask Blueprints بدون تعارض]
│   ├── __init__.py
│   ├── web_app.py                       # [وحدة B+C] create_app() + helpers الجلسة + تسجيل Blueprints
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── auth_routes.py               # [محمد علاء] Blueprint: auth
│   │   ├── tasks_goals_routes.py        # [محمد علاء] Blueprint: tasks_goals
│   │   ├── schedule_routes.py           # [الشخص D] Blueprint: schedule + /api/reminders/due
│   │   ├── finance_routes.py            # [الشخص E] Blueprint: finance
│   │   └── dashboard_routes.py          # [وحدة B+C] Blueprint: dashboard
│   ├── static/
│   │   └── style.css                    # [محمد علاء] CSS بسيط لأخطاء الحقول + البانرات
│   └── templates/
│       ├── base.html                    # [محمد علاء] القالب الأب + ماكرو form_field + Polling التذكير كل 60ث
│       ├── auth_profile.html            # [محمد علاء]
│       ├── tasks_goals.html             # [محمد علاء]
│       ├── schedule.html                # [الشخص D]
│       ├── finance.html                 # [الشخص E]
│       └── dashboard.html               # [وحدة B+C]
│
├── tests/
│   ├── test_models.py                   # [وحدة B+C — جاهز] 14 اختبار وحدة للموديلات وschema.sql
│   └── test_acceptance.py               # [الشخص E — +10 Bonus] >= 15 اختبار قبول E2E من Section 10
│
├── docs/
│   ├── refined_design.md                # [وحدة B+C — جاهز] توثيق MVC/SOLID وClass Diagram المحدث
│   └── manual_qa_nfr_log.md             # [محمد علاء] سجل AT-01..AT-44 + benchmark 600 سجل (NFR01) + C03 + NFR05
│
└── README.md                            # [محمد علاء] تشغيل البرنامج + أسماء التيم وجدول المساهمات النهائي
```

---

## 3. تقسيمة الـ 4 وحدات والموجات (`Waves`)

| الوحدة | الدرجات | المسؤول | النطاق الحصري | الأولوية والترتيب |
| :--- | :---: | :--- | :--- | :--- |
| **وحدة `B+C`** | **20 pts** | **عمر وليد (`@fmn-O05`) + حامد نادر (`@hamedayad`)** *(وحدة واحدة)* | الأساس (`models/`, `interfaces.py`, `schema.sql`, `security.py`, `clock.py`, `base_controller.py`, `test_models.py`, `docs/refined_design.md`) + `views/web_app.py` + `dashboard_routes.py`/`dashboard.html` + `main.py` | الأساس **منجز ومدموج**؛ يُنصح برفع هيكل `web_app.py` مبكراً في Wave 1/2 لفتح شغل الـ Blueprints |
| **الشخص `D`** | **10 pts** | **محمد أشرف (`@mohamed-ashraf111`)** | `auth_controller.py`, `appointment_controller.py`, `event_controller.py`, `dashboard_controller.py` + `schedule_routes.py`, `schedule.html` | يبدأ الـ 4 Controllers فوراً في **Wave 1**، ثم الواجهة في **Wave 3** |
| **الشخص `E`** | **10 pts + بونص +10 pts** | **عبد الرحمن حازم (`@Abdelrahman050`)** | `persistence/sqlite_store.py` (5 pts) + `task_goal_controller.py`, `finance_controller.py` (5 pts) + `finance_routes.py`, `finance.html` + `tests/test_acceptance.py` (**+10 Bonus**) | **المسار الحرج (Critical Path):** يبدأ فوراً بـ **`sqlite_store.py` في Wave 1** قبل أي حاجة تانية |
| **محمد علاء** | **10 pts** | **محمد علاء (`@moa547`)** | `base.html`, `style.css`, `auth_profile.html`, `tasks_goals.html`, `auth_routes.py`, `tasks_goals_routes.py` + مراجعة PRs (جودة الكود) + `docs/manual_qa_nfr_log.md` + `README.md` | يبدأ القوالب الأساسية في **Wave 1**، ثم routes وQA و`README.md` في **Wave 3** |

> **تنبيه توزيع أحمال (Critical Bottleneck):** **عبد الرحمن (`@Abdelrahman050` — E)** شايل 20 نقطة على المسار الحرج (`sqlite_store.py` بيفتح Wave 2 و3 لـ `D` وللاختبارات). لو احتاج تسريع، **وحدة `B+C`** (اللي خلصت Wave 1 بالفعل) تقدر ترفع هيكل `views/web_app.py` مبكراً أو تساعد في مراجعة/دعم `sqlite_store.py`.

---

## 4. العقد الكامل لـ `persistence/sqlite_store.py` (`الشخص E`)

### أ) Constructor ودورة الاتصال:
```python
class SQLiteStore(UserRepository, ScheduleRepository, ProductivityRepository, FinanceRepository):
    def __init__(self, db_path: str | Path = "data/assistant.db", schema_path: Optional[str | Path] = None) -> None: ...
    def close(self) -> None: ...
```
- **إنشاء المجلد والـ Schema تلقائياً في `__init__`:** لو `str(db_path) != ":memory:"`، أنشئ المجلد الأب (`Path(db_path).parent.mkdir(parents=True, exist_ok=True)`). اقرأ `schema.sql` (افتراضياً من `Path(__file__).resolve().parent.parent / "schema.sql"`) ونفّذ `executescript`.
- **وضع الإنتاج (ملف `.db`):** افتح Connection قصير لكل عملية وأغلقه في `try/finally`؛ نفّذ على كل Connection:
  ```sql
  PRAGMA foreign_keys = ON;
  PRAGMA journal_mode = DELETE;
  ```
  *(مهم جداً لـ `AT-27` CASCADE ولـ `C03`/`NFR04.2` ليبقى التطبيق ملفاً واحداً على القرص عند الإغلاق)*.
- **وضع الاختبارات (`":memory:"`):** احتفظ باتصال واحد مشترك مفتوح مع `check_same_thread=False` وقفل `threading.Lock()` حول كل عملية، ونفّذ عليه `PRAGMA foreign_keys = ON;`. وفي `close()` أغلقه بأمان.

### ب) 🚨 تحذير قاتل: ممنوع `INSERT OR REPLACE` نهائياً!
مع تفعيل `PRAGMA foreign_keys = ON` و`ON DELETE CASCADE` في `schema.sql`، أمر **`INSERT OR REPLACE` يحذف الصف القديم أولاً ثم يضيف الجديد**!
- لو عملت `INSERT OR REPLACE INTO users ...` عند تعديل البروفايل أو العملة أو الباسورد ← SQLite هيمسح **كل مواعيد وأحداث وتذكيرات ومهام وأهداف وميزانيات ومصروفات المستخدم**!
- لو عملت `INSERT OR REPLACE INTO events ...` عند تعديل عنوان حدث ← SQLite هيمسح الـ `Reminder` بتاعه!
- **الحل الإلزامي في كل دوال `save_*`:** استخدم **`INSERT INTO ... VALUES (...) ON CONFLICT(<pk>) DO UPDATE SET ...`**!

### ج) عقد `reminders` والأحداث:
- **`save_event(event)`:** تحفظ صف `events` بـ `ON CONFLICT(item_id) DO UPDATE SET ...` **وتزامن `reminders` في نفس العملية**:
  - لو `event.reminder is not None` ← احفظه بـ:
    ```sql
    INSERT INTO reminders (reminder_id, event_id, option, scheduled_time, delivered)
    VALUES (?, ?, ?, ?, ?)
    ON CONFLICT(event_id) DO UPDATE SET
        reminder_id = excluded.reminder_id,
        option = excluded.option,
        scheduled_time = excluded.scheduled_time,
        delivered = excluded.delivered
    ```
  - لو `event.reminder is None` ← نادِ `self.delete_reminder_for_event(event.item_id)` (اللي بتنفّذ `DELETE FROM reminders WHERE event_id = ?` — وده ضروري لأن `schema.sql` بيسمح بـ `'1 hour'` و`'24 hours'` فقط في `reminders.option`).
- **`get_event(item_id)` و`list_events_by_owner(owner_id)`:** استخدم `LEFT JOIN reminders` عشان كل `Event` يرجع ومعاه `event.reminder` محمّل لو موجود (وإلا `None`).
- **`save_reminder(reminder)`:** لو `reminder.option == ReminderOption.NONE` نادِ `self.delete_reminder_for_event(reminder.event_id)`، وإلا نفّذ نفس الـ `ON CONFLICT(event_id) DO UPDATE` فوق لتحديث `delivered = 1` سريعاً عند اللوجين أو الفحص الدوري (`FR11.2`).

### د) التحويل والترتيب (`Serialization` & `ORDER BY`):
- **الفلوس (`Decimal`):** عند الحفظ حوّل بـ **`format(val, "f")`** (ممنوع `str(val)` عشان ما يتخزنش `'1E+3'`، وممنوع `REAL`)؛ عند القراءة استرجع بـ `Decimal(row["amount"])` أو `parse_money(row["amount"])`.
- **التواريخ والأوقات (صيغة ISO 8601 موحّدة):**
  - `datetime`: يُحفظ بـ `dt.isoformat(timespec="seconds")` (`YYYY-MM-DDTHH:MM:SS` مثل `"2026-12-16T15:00:00"`) ويُقرأ بـ `datetime.fromisoformat(...)` عشان الترتيب الأبجدي في SQL يبقى دقيقاً 100%.
  - `date`: يُحفظ بـ `d.isoformat()` (`YYYY-MM-DD`) ويُقرأ بـ `date.fromisoformat(...)`.
  - القيم الفارغة الاختيارية (`phone`, `role`, `currency`, `end_time`, `target_date`, `scheduled_time`) تُحفظ `None` (`NULL`)؛ البوليان (`delivered`, flags) يُحفظ `1` / `0`.
- **`get_by_email(email)`:** عمود `users.email` مفعّل عليه `COLLATE NOCASE` بالفعل في `schema.sql`، **ومع ذلك** طبّع الإيميل داخل الدالة بـ `normalize_email(email)` قبل `WHERE email = ?`.
- **الترتيب الإلزامي:**
  - `list_appointments_by_owner` ← `ORDER BY start_time ASC` (`FR05.2`).
  - `list_events_by_owner` ← `ORDER BY start_time ASC` (`FR10.2`).
  - `list_tasks_by_owner` ← `ORDER BY due_date ASC` (`FR07.2`).
  - `list_expenses_by_owner` ← `ORDER BY date ASC` (`FR13.2`).

---

## 5. العقود الكاملة للـ 6 Controllers (`الشخص D` و`الشخص E`)

**القاعدة العامة للطبقة:** الـ Controllers تستقبل أنواع بايثون واضحة (`str`, `date`, `datetime`, `int`, `Decimal | str | int`, Enums أو نصوص صالحة لها). طبقة الـ Views هي المسئولة عن تحويل نصوص HTML إلى `date`/`datetime`/`int` ودمج أي خطأ تحويل مع `ValidationError.field_errors` قبل عرض الفورم (`NFR06`). كل دالة تتحقق أولاً من السيشن؛ وترتيب خطوات أي عملية `edit_*` / `delete_*` / `update_*` بـ ID موحّد في الـ 6 Controllers:
1. `BaseController.require_active_session(session)` أولاً.
2. جلب السجل من الـ Repository ← إذا كان `None` ارفع **`NotFoundError("Record not found.")`**.
3. `BaseController.require_owner(session, record.owner_id)` ← يرفع **`AuthorizationError("Access denied.")`** لو السجل لمستخدم آخر.
4. التحقق من صحة المدخلات ثم التنفيذ والحفظ/الحذف (ولا تُرجع أي دالة سجلات لغير `session.user_id`).

### 1) `AuthController(user_repo, finance_repo, hasher, clock)` — `[الشخص D]`
- `register(full_name: str, email: str, password: str, role=None, phone=None) -> User`
  - **مهم (`AT-01`):** افحص تطبيع الإيميل + عدم تكراره في `user_repo` **وكذلك** `validate_password_strength(password)` و`validate_non_blank(full_name)` **وجمّع كل الأخطاء معاً** في `errors: dict[str, str]` قبل ما ترفع `ValidationError(errors)` (عشان إيميل مكرر + باسورد ضعيف يطلعوا رسالتين معاً!).
- `sign_in(email: str, password: str) -> tuple[Session, User]`
  - إيميل غير موجود أو غير صحيح الصيغة أو باسورد غلط ← يرفع **`AuthenticationError("Invalid email or password.")`** (رسالة عامة بدون كشف سبب أو وجود الحساب — `AT-02`, `NFR06`).
- `sign_out(session: Optional[Session]) -> None` ← ينادي `session.close()` لو غير `None`.
- `get_profile(session: Optional[Session]) -> User` ← يطلب active session ويعيد `User` المالك.
- `update_profile(session: Optional[Session], full_name: str, role: Optional[Role | str] = None, phone: Optional[str] = None) -> User`
- `set_currency(session: Optional[Session], currency: Currency | str) -> User`
  - لو `finance_repo.has_financial_records(user.user_id)` == `True` ← يرفع `ValidationError({"currency": "Cannot change currency when budgets or expenses exist."})` (`FR03.3`, `AT-06`).
- `change_password(session: Optional[Session], current_password: str, new_password: str) -> None`
  - **مهم (`AT-07`):** تحقّق من صحة `current_password` (`verify_password`) **و**قوة `new_password` (`validate_password_strength(new_password, "new_password")`) وجمّع أخطاءهما في `ValidationError`؛ ولّد `(hash, salt)` جديدين عبر `hasher.hash_password` وحدّث ثم احفظ.

### 2) `AppointmentController(schedule_repo)` — `[الشخص D]`
- `list_appointments(session: Optional[Session]) -> list[Appointment]` (مرتبة بـ `start_time ASC`).
- `add_appointment(session: Optional[Session], title: str, start_time: datetime, end_time: datetime, confirm_conflict: bool = False) -> Appointment`
  - أنشئ `Appointment` للتحقق أولاً؛ لو فيه مواعيد لنفس المستخدم `overlaps_with(appt)` و`not confirm_conflict` ← ارفع `ConflictError(conflicts)` بدون حفظ (`FR06`, `AT-13`).
- `edit_appointment(session: Optional[Session], item_id: str, title: str, start_time: datetime, end_time: datetime, confirm_conflict: bool = False) -> Appointment`
  - طبّق خطوات الفحص الـ 4 (`require_active_session` ← جلب أو `NotFoundError` ← `require_owner` ← `appt.edit_details(...)`)؛ فقط لو `time_changed == True` افحص التعارض مع باقي مواعيد المالك (`Appointment.overlaps_with` و`Budget.overlaps_with` يستبعدان النفس `self` والمستخدمين الآخرين تلقائياً داخل الموديل!)؛ لو تعارض و`not confirm_conflict` ← ارفع `ConflictError(conflicts)` **بدون استدعاء `save_appointment`** (`FR05.3` Cancel يبقي القديم!).
- `delete_appointment(session: Optional[Session], item_id: str) -> None` (يتحقق بالخطوات الـ 4 ثم يحذف).

### 3) `EventController(schedule_repo, clock)` — `[الشخص D]`
- `list_events(session: Optional[Session]) -> list[Event]` (مرتبة بـ `start_time ASC`).
- `add_event(session: Optional[Session], title: str, start_time: datetime, end_time: Optional[datetime] = None, reminder_option: ReminderOption | str = ReminderOption.NONE) -> tuple[Event, Optional[Event]]`
  - أنشئ `Event` ثم `event.set_reminder(reminder_option)` ثم احفظ بـ `save_event(event)`.
  - **بعد الحفظ بنجاح:** لو `event.reminder` موجود و`event.reminder.is_due(clock.now())` ← استدعِ `event.reminder.mark_delivered()` واحفظه فوراً عبر `save_reminder(event.reminder)` وأرجع `(event, event)`، وإلا `(event, None)` (`FR11.1`, `AT-28`).
- `edit_event(session: Optional[Session], item_id: str, title: str, start_time: datetime, end_time: Optional[datetime] = None, reminder_option: Optional[ReminderOption | str] = None) -> tuple[Event, Optional[Event]]`
  - تحقّق من الملكية؛ عدّل بـ `event.edit_details(title, start_time, end_time)`؛ لو `reminder_option is not None` نادِ `event.set_reminder(reminder_option)` (لاحظ: لو اتبعت نفس الـ `option` وتعديل عنوان/نهاية فقط، الموديل بيحافظ على `delivered` في `AT-26` تلقائياً!)؛ احفظ بـ `save_event` ثم افحص `is_due(clock.now())` كما فوق.
- `delete_event(session: Optional[Session], item_id: str) -> None` (يتحقق من الملكية ثم يحذف).
- `check_due_reminders(session: Optional[Session]) -> list[Event]`
  - تجلب `list_events_by_owner(session.user_id)`؛ لكل حدث تذكيره `is_due(clock.now())`: تستدعي `mark_delivered()` + `save_reminder(rem)` فوراً وتضيف الحدث لقائمة الإرجاع (`FR11.2`, `AT-28`, `AT-29`). *(تُرجع كل حدث مستحق بعرض عنوانه ووقت بدايته حتى لو الحدث قد بدأ بالفعل وفق `A06`)*.

### 4) `TaskGoalController(productivity_repo)` — `[الشخص E]`
- `list_tasks(session) -> list[Task]` | `delete_task(session, task_id) -> None`
- `add_task(session, title: str, due_date: date, priority: TaskPriority | str) -> Task`
- `edit_task(session, task_id: str, title: str, due_date: date, priority: TaskPriority | str) -> Task` *(يحافظ على `status` الحالية — `FR07.3`, `AT-16`)*.
- `update_task_status(session, task_id: str, new_status: TaskStatus | str) -> Task` *(كل الـ 6 انتقالات بما فيها `Done -> To do` — `FR07.5`, `AT-18`)*.
- `list_goals(session) -> list[Goal]` | `delete_goal(session, goal_id) -> None`
- `add_goal(session, title: str, target_date: Optional[date] = None) -> Goal`
- `edit_goal(session, goal_id: str, title: str, target_date: Optional[date] = None) -> Goal` *(يدعم مسح `target_date=None` — `AT-21`)*.
- `update_goal_progress(session, goal_id: str, progress: int) -> Goal` *(`0..100`, `AT-23`)*.

### 5) `FinanceController(finance_repo, user_repo, clock)` — `[الشخص E]`
- **قاعدة مشتركة (`A07`):** في أي إنشاء/تعديل budget أو expense، اجلب `user = user_repo.get_by_id(session.user_id)`؛ لو `user is None or user.currency is None` ارفع `ValidationError({"currency": "Please select a currency in your profile first."})`.
- **حساب وإعادة حساب التنبيهات (`FR14.2`, `AT-36`, `AT-39`):** دالة داخلية تجلب `budgets = list_budgets_by_owner(owner_id)` و`expenses = list_expenses_by_owner(owner_id)`، ولكل budget تستدعي `alerts.extend(budget.evaluate_alerts(expenses))` ثم تحفظ `save_budget(budget)` لو اتغير أو لكل الميزانيات المتأثرة (حتى يعود الفلاج إلى `False` عند حذف/تقليل مصروف!).
- `list_budgets(session) -> list[dict]` *(كل عنصر: `{"budget": Budget, "total_spent": Decimal, "remaining": Decimal}`)*.
- `add_budget(session, amount, start_date: date, end_date: date, threshold_percent: int, category: Optional[str] = "") -> tuple[Budget, list[BudgetAlert]]`
  - افحص `new_budget.overlaps_with(existing)` لكل ميزانيات المالك ← لو `True` ارفع `ValidationError({"category": "Overlapping budget already exists for this category and date range."})` (`AT-30`).
  - احفظ الميزانية ثم احسب `alerts = new_budget.evaluate_alerts(owner_expenses)` واحفظ التحديث وأرجع `(new_budget, alerts)` (`FR14.2`, `A09`).
- `edit_budget(session, budget_id: str, amount, start_date: date, end_date: date, threshold_percent: int, category: Optional[str] = "") -> tuple[Budget, list[BudgetAlert]]`
  - **مهم (`AT-32`):** تحقّق من الملكية، عدّل الميزانية، وافحص التداخل ضد `other.budget_id != budget.budget_id` فقط! لو تداخل ارفع `ValidationError` بدون حفظ. بعد الحفظ أعد تقييم `evaluate_alerts(owner_expenses)` واحفظ وأرجع `(budget, alerts)`.
- `delete_budget(session, budget_id: str) -> None` *(يحذف الميزانية فقط — المصروفات تبقى محفوظة `AT-33`)*.
- `list_expenses(session) -> list[Expense]` (مرتبة `date ASC`).
- `add_expense(session, amount, expense_date: date, category: str, description: Optional[str] = "") -> tuple[Expense, list[BudgetAlert]]` *(يمرر `today=clock.today()` في `Expense` — `AT-34`)* ثم يحفظ ويعيد تقييم كل ميزانيات المالك ويرجع `(expense, alerts)`.
- `edit_expense(session, expense_id: str, amount, expense_date: date, category: str, description: Optional[str] = "") -> tuple[Expense, list[BudgetAlert]]` *(يمرر `today=clock.today()`)؛ بعد الحفظ يعيد تقييم **كل ميزانيات المالك** لتغطية الفترة/الفئة القديمة والجديدة (`AT-36`)*.
- `delete_expense(session, expense_id: str) -> None` *(يتحقق من الملكية، يحذف المصروف، ثم يعيد تقييم كل ميزانيات المالك ويحفظها لتصفير الفلاجز لو رجعت تحت الحد `A09`)*.

### 6) `DashboardController(schedule_repo, productivity_repo, finance_repo, clock)` — `[الشخص D]`
- `get_dashboard(session) -> dict`:
  - `now = clock.now()`, `today = clock.today()`, `window_end = datetime.combine(today + timedelta(days=7), time.min)`.
  - يُرجع:
    ```python
    {
        "upcoming_appointments": [a for a in appts if a.is_upcoming(now, window_end)],
        "upcoming_events": [e for e in events if e.is_upcoming(now, window_end)],
        "pending_tasks": [t for t in tasks if t.is_pending()],
        "active_goals": [g for g in goals if g.is_active()],
        "current_budgets": [
            {"budget": b, "total_spent": b.calculate_total(expenses), "remaining": b.get_remaining(expenses)}
            for b in budgets if b.is_current(today)
        ],
    }
    ```
- `get_activity_summary(session, summary: DashboardSummary) -> dict`:
  - يتأكد من `require_owner(session, summary.owner_id)`.
  - يطابق الشمول `[summary.activity_start_date, summary.activity_end_date]` على `appt.start_time.date()`, `event.start_time.date()`, `task.due_date` (`FR16.1`).
  - يُرجع **`{"appointments": list[Appointment], "events": list[Event], "tasks": list[Task]}`** (3 قوائم منفصلة).
- `get_financial_summary(session, summary: DashboardSummary) -> dict`:
  - يتأكد من `require_owner`; يفلتر مصروفات المالك بالتاريخ الشامل (أو كل التواريخ لو `summary.financial_all_dates`) وبفئة `summary.normalized_financial_category()` لو غير فارغة (`FR16.2`, `AT-42`).
  - يُرجع **`{"expenses": list[Expense], "total": Decimal}`** (مرتبة `date ASC`، ومجموعهم الدقيق بـ `Decimal("0")` عند عدم وجود مصروفات).
- `get_goal_summary(session, summary: DashboardSummary) -> dict`:
  - يفلتر حسب `summary.goal_filter` (`ACTIVE`, `COMPLETED`, `ALL` — `FR16.3`, `AT-43`) ← **`{"goals": list[Goal]}`**.

---

## 6. العقد الكامل لـ Flask Blueprints و`web_app.py` و`base.html` (`الكل في Wave 3`)

### أ) المصنع والمساعدات المشتركة في `views/web_app.py` (`وحدة B+C`):
- دالة إنشاء التطبيق:
  ```python
  def create_app(controllers: dict[str, object], clock: Clock, secret_key: Optional[str] = None) -> Flask
  ```
  حيث `controllers` يحتوي المفاتيح بالضبط: `"auth"`, `"appointment"`, `"event"`, `"task_goal"`, `"finance"`, `"dashboard"`.
- تخزن `web_app.py` في الذاكرة قاموس الجلسات `session_id -> (Session, DashboardSummary)` و`flask.session.permanent = False` (ممنوع `debug=True` أو `use_reloader=True` في `main.py` — `FR02.2`, `AT-03`).
- الدوال المساعدة المشتركة المصدرة من `views.web_app` لكل الـ Blueprints:
  - `get_controllers() -> dict[str, object]`
  - `get_clock() -> Clock`
  - `get_current_session() -> Optional[Session]` و`get_current_summary() -> Optional[DashboardSummary]`
  - `start_user_session(user_session: Session) -> DashboardSummary` (ينشئ `DashboardSummary(user_session.user_id, get_clock().today())` ويخزن الزوج في الذاكرة + يضع `session_id` في Flask session).
  - `end_user_session() -> None` (يمسح الـ `session_id` من القاموس ومن Flask session معاً).
  - `login_required(view_fn)` (ديكوريتر: لو مفيش active session يحوّل لـ `url_for("auth.sign_in")`).
  - `app.context_processor`: يمرّر **`current_user`** (كائن `User` أو `None`) تلقائياً لكل قوالب Jinja2.

### ب) أسماء الـ Blueprints والمسارات المعتمدة (`url_for` المشترك):
| الملف | المالك | اسم المتغير والـ Blueprint | المسارات الأساسية المطلوبة |
| :--- | :---: | :--- | :--- |
| `views/routes/auth_routes.py` | `علاء` | `auth_bp = Blueprint("auth", __name__)` | `/register`, `/login` (`endpoint="auth.sign_in"`), `/logout`, `/profile`, `/profile/currency`, `/profile/password` |
| `views/routes/dashboard_routes.py` | `B+C` | `dashboard_bp = Blueprint("dashboard", __name__)` | `/` & `/dashboard` (`endpoint="dashboard.index"`), `/summaries/activity`, `/summaries/financial`, `/summaries/goals` (+ مسح كل فلتر لوحده) |
| `views/routes/schedule_routes.py` | `D` | `schedule_bp = Blueprint("schedule", __name__)` | `/schedule` (`endpoint="schedule.index"`), `/appointments/add`, `/appointments/<item_id>/edit`, `/appointments/<item_id>/delete`, `/events/add`, `/events/<item_id>/edit`, `/events/<item_id>/delete`, `GET /api/reminders/due` |
| `views/routes/tasks_goals_routes.py` | `علاء` | `tasks_goals_bp = Blueprint("tasks_goals", __name__)` | `/productivity` (`endpoint="tasks_goals.index"`), `/tasks/add`, `/tasks/<task_id>/edit`, `/tasks/<task_id>/status`, `/tasks/<task_id>/delete`, `/goals/add`, `/goals/<goal_id>/edit`, `/goals/<goal_id>/progress`, `/goals/<goal_id>/delete` |
| `views/routes/finance_routes.py` | `E` | `finance_bp = Blueprint("finance", __name__)` | `/finance` (`endpoint="finance.index"`), `/budgets/add`, `/budgets/<budget_id>/edit`, `/budgets/<budget_id>/delete`, `/expenses/add`, `/expenses/<expense_id>/edit`, `/expenses/<expense_id>/delete` |

### ج) عقد `base.html` وJSON للتذكيرات (`علاء` و`D`):
- **Blocks في `base.html`:** `{% block title %}...{% endblock %}` و`{% block content %}{% endblock %}`.
- **ماكرو أخطاء الحقول (`NFR06`):**
  ```jinja
  {% macro form_field(name, label, value="", field_type="text", errors=None, required=False, options=None) %}
  ```
  يعرض `<span class="field-error">{{ errors[name] }}</span>` جنب الحقل لما `errors and name in errors`.
- **فئات الـ `flash()`:** `"success"`, `"error"` (أخطاء عامة زي اللوجين/الصلاحية), `"warning"` (Threshold / Over-budget alert banners — `FR14.3–14.4`), `"reminder"` (تذكير مستحق عند الحفظ/اللوجين).
- **Polling التذكيرات في `base.html`:** لفّ سكريبت الـ `setInterval(..., 60000)` جوه **`{% if current_user %} ... {% endif %}`** عشان ما يشتغلش على صفحات `/login` و`/register`.
- **عقد JSON للمسار `GET /api/reminders/due` (`schedule_routes.py` و`base.html` JS):**
  ```json
  {"reminders": [{"event_id": "...", "title": "Tech Talk", "start_time": "2026-12-16 15:00"}]}
  ```
  (يرجع `200` بـ `{"reminders": []}` لو مفيش سيشن أو مفيش تذكيرات مستحقة).
- **معالجة `NotFoundError` و`AuthorizationError` (`AT-08`):** كل Route يمسك **`except (NotFoundError, AuthorizationError):`** معاً ويعرض رسالة عامة موحّدة (`"Access denied."` بـ HTTP 403 أو redirect مع flash `"error"`) بدون كشف وجود السجل ومن غير HTTP 500.

---

## 7. قواعد الاختبارات الحرجة + كتالوج `tests/test_acceptance.py` (+10 Bonus)

### أ) قواعد دقيقة لا يجوز نسيانها في الكود:
1. التوقيت محلي دائماً عبر `Clock` (`A02`).
2. تجميع كل `field_errors` معاً قبل `ValidationError` (`AT-01`, `AT-34`, `NFR06`).
3. المواعيد `<` (التلامس مسموح + عنوان فقط لا يفحص التعارض `FR06` + Cancel يبقي القديم)؛ الميزانيات `<=` + `normalized_category()` (العامة `""` والمخصصة تتعايشان بدون جمع `FR14.1` + استبعاد النفس في التعديل `AT-32` + حذف الميزانية يبقي المصروفات `AT-33`).
4. قفل العملة عند وجود أي `Budget` أو `Expense` (`AT-06`), ومنع المالية بدون عملة (`A07`).
5. `Task` يدعم الـ 6 انتقالات (`Done -> To do`, `AT-18`) و`edit_details` لا يغير `status` (`AT-16`).
6. التذكيرات: مزامنة في `save_event` + فحص فوري بعد الحفظ وعند اللوجين وكل دقيقة + عرض العنوان ووقت البدء حتى لو الحدث بدأ بالفعل (`A06`, `AT-28`, `AT-29`) + الحفاظ على `delivered` عند تعديل العنوان/النهاية فقط (`AT-26`).
7. الـ Dashboard (`A10`): المواعيد/الأحداث في `[now, start_of(today + 7 days))`، **كل** المهام المعلقة، **كل** الأهداف `<100%`، الميزانيات الجارية اليوم.
8. رفض نطاق معكوس يحافظ على الفلتر الصحيح السابق (`AT-41`)، و`Clear` يصفّر الملخص الحالي فقط (`AT-44`).

### ب) أهم 16 سيناريو (تغطي 28 اختبار قبول + `NFR04.1`) في `tests/test_acceptance.py` (`الشخص E` — بـ `SQLiteStore(":memory:")` + `FakeClock` + `FastTestHasher`):
1. **`AT-01`**: تسجيل مستخدم جديد بنجاح؛ ثم تسجيل بنفس الإيميل بحروف مختلفة وباسورد ضعيف يطلع خطأين على `email` و`password` معاً.
2. **`AT-02` & `AT-03`**: لوجين بكلمة سر غلط يرجع `AuthenticationError` عام؛ لوجين صح يرجع `Session`، و`sign_out` يغلقها فوراً.
3. **`AT-05`**: تعديل البروفايل ومسح `phone` و`role` يتخزن `NULL` في SQLite ويرجع `None`.
4. **`AT-06` & `AT-07`**: تغيير العملة ينجح قبل أي مصروف ويُرفض بعد تسجيل مصروف واحد فقط؛ `change_password` يتحقق من القديمة + قوة الجديدة ويسمح بالدخول بالجديدة فقط.
5. **`AT-08`**: مستخدم B يحاول تعديل/حذف موعد أو مصروف أو مهمة لمستخدم A ← يرفع `AuthorizationError` بدون كشف السجل والبيانات تبقى كما هي.
6. **`AT-13`**: موعد `10:00–11:00` مع `11:00–12:00` ينجح بدون تعارض؛ `10:30–11:30` يرفع `ConflictError` عند `confirm_conflict=False` وينجح عند `confirm_conflict=True`؛ وتعديل عنوان الموعد فقط لا يرفع `ConflictError`.
7. **`AT-16` & `AT-18`**: `edit_task` يحافظ على `In progress`؛ والانتقال المباشر `Done -> To do` ثم `In progress` يتخزن في SQLite ويعاد قراءته بنجاح.
8. **`AT-21` & `AT-23`**: مسح `target_date=None` في الهدف يتخزن `NULL`؛ وتعديل `progress` لـ `100` يجعله `Completed` ولـ `85` يعيده `Active`.
9. **`AT-26` & `AT-27`**: تعديل عنوان أو وقت نهاية الحدث يحافظ على `delivered=True` في SQLite؛ وحذف الحدث يحذف صف `reminders` تلقائياً بـ `ON DELETE CASCADE`.
10. **`AT-28` & `AT-29`**: تذكير مستحق فور الحفظ أو عند تقديم `FakeClock` يرجع في `add_event`/`check_due_reminders` ويتخزن `delivered=1` في SQLite فلا يتكرر عند اللوجين التالي.
11. **`AT-30`, `AT-32`, `AT-33`**: تداخل ميزانيتين لنفس الفئة بتواريخ شاملة (`Nov 1..15` و`Nov 15..30`) يُرفض؛ وتعديل الميزانية نفسها مع توسيعها لا يتعارض مع نفسها؛ وحذف الميزانية يبقي مصروفاتها سليمة.
12. **`AT-34` & `AT-36`**: مصروف مستقبلي أو 3 خانات عشرية يجمع أخطاء الحقول كلها؛ وتعديل تاريخ/فئة مصروف يعيد حساب الميزانية القديمة والجديدة (بما فيها الفترات السابقة).
13. **`AT-38` & `AT-39`**: ميزانية عامة (`""`) ومخصصة (`"food"`) بنفس الفترة تتعايشان بدون جمع، وصرف `300` فوق `750/1000` (حد `80%`) يطلق تنبيهي `THRESHOLD` و`OVER_BUDGET` منفصلين مرة واحدة، وحذفه يرجّع الفلاجين إلى `False`.
14. **`AT-41` & `AT-42`**: رفض نطاق معكوس في Activity Summary يحافظ على الفلتر الصحيح السابق ويرجع الـ 3 قوائم الصحيحة؛ وFinancial Summary يحسب المجموع الدقيق بـ `Decimal`.
15. **`AT-43` & `AT-44`**: Goal Summary يفلتر `Active` / `Completed` / `All` بدقة، و`clear_financial` يعيد افتراضي الشهر الحالي بدون لمس فلاتر Activity أو Goal.
16. **استمرارية الملف الفعلي (`NFR04.1`)**: إنشاء `SQLiteStore(tmp_path / "app.db")`، حفظ بيانات، `close()`، ثم فتح `SQLiteStore` جديد على نفس الملف والتأكد من استرجاع كل السجلات والفلاجز.

### ج) بروتوكول اختبارات الجودة اليدوية (`docs/manual_qa_nfr_log.md` — `محمد علاء`):
- تنفيذ وملاحظة نتائج **`AT-01..AT-44`** على الواجهة الفعلية.
- **قياس أداء `NFR01`:** مستخدم واحد لديه **100 سجل من كل نوع من الـ 6 أنواع (`600` سجل إجمالاً)**؛ تشغيل **5 محاولات (`5 trials`)** لكل من `Dashboard` و`Activity/Financial/Goal Summary` وتسجيل زمن كل محاولة (لازم `< 2.0s` في الـ 5) مع مواصفات الجهاز (`OS / CPU / RAM`).
- **اختبار `C03` / `NFR04.2`:** إغلاق التطبيق والتأكد أن `data/assistant.db` ملف واحد نظيف، نسخه احتياطياً، حذف الأصلي، استرجاع النسخة، وإعادة فتح التطبيق، بالإضافة إلى تجربة **صلاحيات مجلد النظام**؛ واختبار **`NFR05`** (تجربة الاستخدام على 5 مستخدمين/محاولات، `>= 4/5` يكملون الـ 3 مهام الأساسية في `< 10` دقائق).

---

## 8. دليل GitHub السريع للتيم (بعد تفعيل الحماية و`CODEOWNERS`)

1. **الإعداد لأول مرة:**
   ```bash
   git clone https://github.com/fmn-O05/Personal-Assistant-SE-Fall26.git
   cd Personal-Assistant-SE-Fall26
   python -m venv .venv
   # Windows: .venv\Scripts\activate   |   Mac/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   pytest -v
   git config user.name "Your Name"
   git config user.email "your-github-email@example.com"
   ```
2. **دورة الشغل اليومية (ممنوع الـ Push على `main` مباشرة، وممنوع لمس ملفات غيرك):**
   ```bash
   git checkout main
   git pull origin main
   git checkout -b feat/your-module
   # اكتب شغلك في ملفاتك فقط في دفعات صغيرة منطقية وشغّل pytest -v
   git status
   git add path/to/your_file1.py path/to/your_file2.py
   git commit -m "feat(scope): clear short message"
   git push -u origin feat/your-module
   ```
3. **نظام المراجعة والدمج على `main` (`CODEOWNERS`):**
   - افتح الـ Pull Request على GitHub ← الـ PR لن يُفتح زرار دمجه إلا بعد **موافقة (Approve) من `@fmn-O05` (عمر) أو `@moa547` (محمد علاء)** (بصلاحية `CODEOWNERS`).
   - `.gitignore` يحمي `*.db`, `.venv/`, `__pycache__/` تلقائياً — لا ترفع ملف قاعدة بيانات أبداً.

---

## 9. الخطوات الفورية الآن (ابدأوا Wave 1 مباشرة)

1. **تأكيد ميعاد التسليم:** التأكد من المعيد **حسن مراد** من موعد/تمديد التسليم الفعلي (الورقة مطبوع فيها `16-Dec`).
2. **بدء Wave 1 الآن للجميع:** كل من **عبد الرحمن حازم (`@Abdelrahman050` — E)**، و**محمد أشرف (`@mohamed-ashraf111` — D)**، و**محمد علاء (`@moa547`)** يعمل `git pull origin main` ويبدأ ملفاته المحددة فوراً في فروع جديدة:
   - `@Abdelrahman050`: `persistence/sqlite_store.py` أولاً.
   - `@mohamed-ashraf111`: الـ 4 Controllers (`auth`, `appointment`, `event`, `dashboard`).
   - `@moa547`: `views/static/style.css`, `views/templates/base.html`, `auth_profile.html`, `tasks_goals.html`.
   *(ومع دمج أي PR جديد في `main` نحدّث خانة التقدم في القسم 1 أولاً بأول).*
