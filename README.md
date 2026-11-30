# Nutrition Expert System

Nutrition Expert System is a Windows-oriented desktop application built with Python and PySide6. It brings together personal nutrition profiles, food composition data, rule-based decision support, meal recording, planning, and historical nutrition summaries. Calculations and recommendations are intended to support general dietary decisions; they are not diagnoses or medical prescriptions.

> **Windows installer:** [Download NutritionExpertSystem-Setup.exe from the latest GitHub Release](https://github.com/huzaifa-ml/Nutrition-Expert-System/releases/latest/download/NutritionExpertSystem-Setup.exe). The single installer selects the ARM64 or x64-compatible application bundle for the Windows system. Python is not required when using the installer.

## Table of Contents

- [Project Overview](#project-overview)
- [Features](#features)
- [Screenshots](#screenshots)
- [Technology Stack](#technology-stack)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Installation and Setup](#installation-and-setup)
- [Running the Application](#running-the-application)
- [Database Design](#database-design)
- [Expert-System Design](#expert-system-design)
- [Nutrition Calculations and Safety](#nutrition-calculations-and-safety)
- [Authentication, Privacy, and Security](#authentication-privacy-and-security)
- [Testing](#testing)
- [Known Limitations](#known-limitations)
- [Future Improvements](#future-improvements)
- [Contributing and Development](#contributing-and-development)
- [License](#license)
- [Project Information](#project-information)

## Project Overview

The application helps a user record profile details and dietary constraints, assess estimated nutrition needs, explore foods, receive goal-aware food suggestions, keep daily meal records, generate meal plans, and review nutrition summaries. The services use the authenticated user's profile and data, while food and nutrition reference records are shared application data.

Typical use begins with onboarding and account registration or login. The user can then maintain a personal profile, browse foods, record meals, request recommendations or meal plans, and view dashboard, insight, and date-range report pages. The main window provides navigation among these pages.

## Features

### Accounts and profile

- Account registration and username/password login.
- Password recovery using configured security questions, with recovery-attempt limits and lockout handling.
- Profile fields for age, sex, height, weight, activity level, and nutrition goal.
- Dietary preferences and recorded allergies.
- Account deletion after password confirmation; user-associated records are removed through the authentication service.
- Persistent local session restoration by account ID; passwords are not stored in application settings.

### Nutrition assessment and recommendations

- BMI, basal metabolic rate (BMR), estimated total daily energy expenditure (TDEE), and goal-based calorie target estimates.
- A database-driven rules engine that can produce recommendations, inferred facts, flags, alerts, and referrals with rule explanations.
- Food suggestions use the user's assessment, food nutrient records, serving quantity, goal-aware ranking, and dietary, allergy, and halal eligibility filters.
- Unverified halal status is treated as unknown; the eligibility filter does not treat missing evidence as verified.

### Food and meal management

- Food catalog search with category, preparation, dietary classification, nutrient, allergen, and evidence-backed halal fields where available.
- Date-specific breakfast, lunch, dinner, and snack entries, with quantity and update/delete operations.
- Daily meal tracking and nutrition summaries based on logged foods and available nutrient measurements.
- Daily and weekly meal-plan generation, saved plans, serving adjustments, and food replacement flows. Plans are stored separately from actual meal logs.

### Monitoring and reporting

- Dashboard with profile metrics, daily summaries, date selection, progress, and charts.
- Nutrition Insights with food-group quantities, nutrient summaries, and charts when data is sufficient.
- Date-range Reports & Analytics with calorie and nutrient trends, meal distribution, food-group summaries, and tracking-data quality information.
- Incomplete measurements are reported as incomplete/unavailable rather than fabricated as zero-valued nutrients.

## Screenshots

No curated, non-personal application screenshots are currently stored in the repository. Add approved images under a documentation directory (for example, `docs/screenshots/`) and link them here when available. Screenshots should use demonstration data and should not expose personal profile or meal information.

## Technology Stack

| Technology | Use in this project |
|---|---|
| Python 3.13 (current development environment) | Application and service implementation. No minimum Python version is declared in project metadata. |
| PySide6 / Qt | Desktop windows, forms, navigation, dialogs, and application settings. |
| SQLite (`sqlite3`) | Local persistence, schema creation, constraints, and transactions. |
| Matplotlib | Dashboard, insight, and report charts embedded in Qt pages. |
| NumPy and Pandas | Listed as pinned requirements; direct imports were not found in the application source during README review. |
| `unittest` | Test cases under `tests/`; they can also be collected by pytest if pytest is installed. |

Dependency versions are pinned in [`requirements.txt`](requirements.txt).

## Architecture

The application uses a layered Python structure:

- **UI (`ui/`)** — PySide6 windows and pages for onboarding, authentication, dashboard, profile, food search, meal logging/tracking/planning, recommendations, insights, and reports. UI components call services for domain operations.
- **Services (`services/`)** — Application operations including authentication, profile and preference management, allergies, nutrition assessment, recommendation filtering/ranking, meal logging, meal planning, daily summaries, and reports.
- **Core (`core/`)** — `SessionManager`, which maintains the authenticated profile in memory and stores only the active account ID in `QSettings`.
- **Database (`database/`)** — `DatabaseManager` creates the SQLite schema and connections; food-management and seed modules maintain reference data, rules, and assertions.
- **Engine (`engine/`)** — `InferenceEngine`, which loads enabled database rules, checks conditions against known facts, executes matching actions, and repeats while new facts are inferred.

At startup, `main.py` creates the Qt application and splash screen, initializes the database schema in a worker thread, constructs authentication/session services, and routes to onboarding, login, or the dashboard based on onboarding settings and saved-session validation. The `--preview-onboarding` option opens the existing onboarding flow after the splash without reading or updating saved onboarding/session state.

## Project Structure

```text
NutritionExpertSystem/
├── main.py
├── requirements.txt
├── requirements-build.txt
├── README.md
├── assets/
│   ├── icons/                 # Navigation and dashboard SVG icons
│   ├── images/                # Branding, onboarding, auth, and page artwork
│   └── theme.qss              # Shared Qt stylesheet
├── scripts/
│   ├── dev_run.py             # Development launcher
│   └── seed_pakistani_non_vegetarian_foods.py
├── src/nutrition_expert/
│   ├── core/                  # Session management
│   ├── database/              # SQLite schema, food tools, and seed modules
│   ├── engine/                # Rule inference engine
│   ├── services/              # Domain and application services
│   ├── ui/                    # PySide6 windows and pages
├── tests/                     # unittest-based service and UI tests
├── docs/                      # Project documentation
└── nutrition.db               # Source-run local database; not distributed by Git
```

The source-run `nutrition.db` is created in the project root. Packaged installations use the current Windows user's `%LOCALAPPDATA%\NutritionExpertSystem\nutrition.db`. Neither database is included in the repository or installer; the installer and application preserve existing per-user data.

## Installation and Setup

### Prerequisites

- Windows ARM64 or x64-compatible desktop environment (AMD/Intel x64).
- For the packaged application, use the single Windows installer linked above; Python and development tools are not required.
- Python with a compatible PySide6 wheel. The current project environment uses Python 3.13; the repository does not declare a formal minimum version.
- Git, if cloning from the repository.

### Install the Windows application

Download `NutritionExpertSystem-Setup.exe` from the latest release and run it. The installer detects ARM64 versus x64-compatible Windows and installs the matching build. It creates Start Menu and Desktop shortcuts and does not require Python. Existing user data is kept in the per-user AppData directory across upgrades and uninstallation.

### Clone and install

```powershell
git clone https://github.com/huzaifa-ml/Nutrition-Expert-System.git
cd Nutrition-Expert-System
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks virtual-environment activation due to its local execution policy, use the Python executable directly instead:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Database initialization and reference data

When run from source, the application creates its SQLite database at the project-root `nutrition.db`; a packaged installation uses `%LOCALAPPDATA%\NutritionExpertSystem\nutrition.db`. Startup initializes the schema. A newly created packaged database also receives the bundled default reference data. For a new development database, run the supported seeders explicitly from the repository root to populate the reference catalog and rules:

> **Important:** These commands target the source-run project-root `nutrition.db`. Run them only on a new or backed-up development database. They add or update shared reference data and rules; do not run them against an existing database unless you intend to update its catalog.

```powershell
python -m src.nutrition_expert.database.seed_data
python -m src.nutrition_expert.database.seed_foods
python -m src.nutrition_expert.database.seed_rules
python scripts/seed_pakistani_non_vegetarian_foods.py
python -m src.nutrition_expert.database.seed_assertions
```

The packaged first-run initializer performs the reference-data seeding sequence for a new database. The Pakistani non-vegetarian extension skips foods already present by exact name; it does not overwrite those entries. Run it before `seed_assertions` when seeding a development database. The installer does not distribute an initialized database.

## Running the Application

From the project root:

```powershell
python main.py
```

Startup displays the splash screen, initializes the schema, and then follows the saved session and onboarding state. A valid saved session opens the dashboard; a previously onboarded but logged-out installation opens login; an installation that has not completed onboarding opens onboarding. To preview onboarding without reading or changing saved session/onboarding state:

```powershell
python main.py --preview-onboarding
```

## Database Design

The application uses SQLite with foreign-key enforcement enabled on connections. `DatabaseManager.initialize_database()` creates schema objects and indexes in a transaction; no external migration framework was found.

Important tables include:

| Area | Tables |
|---|---|
| Shared food reference data | `foods`, `nutrients`, `food_nutrients`, `sources`, `food_halal_assessments`, `food_allergens`, `food_allergen_assessments`, `allergies` |
| Rule knowledge base | `assertions`, `rules`, `rule_conditions`, `rule_actions` |
| Accounts and profile | `user_profiles`, `user_credentials`, `user_security_questions`, `password_recovery_attempts`, `email_verification_codes` |
| User constraints | `user_allergies`, `user_dietary_preferences` |
| User activity | `meal_logs`, `meal_plans`, `meal_plan_items`, `saved_meal_plans`, `saved_meal_plan_items`, `recommendations` |

Food, nutrient, source, assertion, and rule records are shared reference data. Account profiles, preferences, allergies, meal logs, plans, and saved recommendations are associated with a user ID. Services check the active session's ownership before user-scoped operations. Foreign keys and delete policies maintain references between records; account deletion is handled transactionally by the authentication service.

The `email_verification_codes` table and `email_verified` credential field are schema scaffolding only. The current authentication flow does not send or verify email codes.

## Expert-System Design

The expert-system knowledge base is represented in SQLite. Assertions store subject/predicate/object-style facts with optional source attribution. Rules are stored separately with JSON conditions and actions plus category, priority, enabled state, and explanation text.

`InferenceEngine` implements **forward chaining**:

1. Load enabled rules in priority order, along with their conditions/actions.
2. Validate rule structures and supported operators/actions.
3. Evaluate conditions against the initial fact set.
4. Execute matching actions, which may add inferred facts or produce recommendations, flags, alerts, or referrals.
5. Repeat evaluation while new facts are inferred, while avoiding firing the same rule more than once in a run.

The assessment service combines calculator-produced facts with profile and nutrition data before invoking the inference engine. Rule outputs provide knowledge-based guidance and explanations; they are distinct from numeric estimates such as BMI and calorie requirements. Rule/assertion totals are not listed because they depend on the database's seed state and may change.

## Nutrition Calculations and Safety

The calculator implements:

- **BMI:** `weight_kg / height_m²`.
- **BMR:** Mifflin–St Jeor form, `(10 × weight_kg) + (6.25 × height_cm) − (5 × age) + adjustment`, where adjustment is `+5` for male and `−161` for female.
- **TDEE:** BMR multiplied by the selected activity factor: sedentary `1.2`, light `1.375`, moderate `1.55`, very active `1.725`, or extra active `1.9`.
- **Calorie target:** maintenance and sports nutrition use TDEE; weight gain adds 300 kcal; weight loss subtracts 400 kcal when permitted by the implemented BMI safety check.

The calculator documents an adult age scope of 18–60. It blocks a weight-loss deficit calculation when BMI is below 18.5. Other safety rules can return alerts or referrals through the assessment engine. Nutrient totals use logged serving quantities and the nutrient basis recorded for each food; incomplete nutrient data is surfaced as incomplete rather than assumed to be zero.

These are estimates for general decision support and do not replace care from a qualified clinician or dietitian.

## Authentication, Privacy, and Security

- Passwords and security answers are hashed with PBKDF2-HMAC-SHA256 using per-value random salts; the configured password hash uses 600,000 iterations.
- Login and account operations use the authentication service; recovery attempts are limited and can trigger a time-based lockout.
- `SessionManager` stores only the active user ID in local Qt settings, never the password, and revalidates the account against the database when restoring a session.
- User-scoped services authorize requested user IDs against the authenticated session.
- Account deletion verifies the current password and uses a database transaction to remove account-associated data.

These measures describe the implementation; they are not a claim of independent security certification or regulatory compliance. The database is stored locally and should be protected by the operating-system account and appropriate backup practices.

## Testing

Tests are organized as `unittest.TestCase` modules under `tests/`, covering authentication and sessions, database behavior, calculator and assessment logic, inference, recommendations, meal operations, reports, and UI flows. Run the suite from the repository root:

```powershell
python -m unittest discover -s tests -v
```

`pytest` can also collect these tests when installed, but it is not listed in `requirements.txt`. This README does not assert a current pass count; run the suite in the environment being evaluated.

## Known Limitations

- A newly created database contains the schema but no full reference food/rule dataset until the relevant seed scripts are run.
- Food nutrient coverage and food-group classification vary by catalog entry. Some summaries and charts therefore remain incomplete or unavailable for certain foods and dates.
- Halal status is evidence-based; missing assessment data is unknown and can exclude foods from eligible recommendation results.
- The calorie calculator is scoped in its implementation to adults aged 18–60 and a binary male/female equation input.
- A complete meal-plan generation depends on an available calorie target and eligible foods with usable energy values. Generated plans are estimates and do not represent logged consumption.
- Email verification is not implemented; email-related database fields are currently unused by the authentication flow.
- The release installer has ARM64 and x64-compatible application bundles. Native builds are produced separately for each architecture; compatibility on other hardware should not be inferred from the installer alone.

## Future Improvements

Potential future work, not currently claimed as implemented:

- Provide one documented, validated fresh-database bootstrap process and clearer reference-data provenance.
- Expand and review nutrient and food-group coverage.
- Add a verified report export workflow if needed.
- Declare and test a formal minimum Python version and supported platform matrix.
- Add curated screenshots using non-personal demonstration data.

## Contributing and Development

- Keep business rules and persistence operations in services rather than UI widgets.
- Preserve session ownership checks for all user-specific reads and writes.
- Use database transactions and foreign-key relationships for related changes.
- Avoid converting unavailable nutrient data into fabricated numeric values.
- Add or update focused tests when changing calculations, security, data access, or navigation.
- Follow the existing charcoal-and-gold Qt theme and accessibility conventions.

## License

No license file or license declaration is present in the repository. Usage, modification, and redistribution permissions should be clarified by the project owner before external reuse.

## Project Information

The repository does not currently identify an author, maintainer contact, project URL, or institutional affiliation. Those details can be added by the project owner when ready.
