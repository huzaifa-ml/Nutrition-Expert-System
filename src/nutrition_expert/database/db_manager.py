
import sqlite3
import os
from pathlib import Path
import sys
import tempfile
import time

from src.nutrition_expert.core.app_paths import user_data_directory


class DatabaseManager:
    """Manages SQLite connections, database schema, and migrations."""

    def __init__(self, database_path=None):

        if database_path is None:
            if getattr(sys, "frozen", False):
                database_path = user_data_directory() / "nutrition.db"
            else:
                project_root = Path(__file__).resolve().parents[3]
                database_path = project_root / "nutrition.db"

        self.database_path = Path(database_path)

        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        if getattr(sys, "frozen", False):
            self._migrate_legacy_database_if_needed()

    def _legacy_database_candidates(self):
        """Find an adjacent legacy database without bundling one in the app."""

        executable_directory = Path(sys.executable).resolve().parent
        candidates = [executable_directory / "nutrition.db"]

        # The local build layout is project/dist/<distribution>/<app.exe>.
        # This lets a first launch in that layout migrate the existing source
        # database while keeping it outside the distributable folder.
        dist_directory = executable_directory.parent
        project_root = dist_directory.parent
        if (
            dist_directory.name.casefold() == "dist"
            and (project_root / "main.py").is_file()
        ):
            candidates.append(project_root / "nutrition.db")

        return tuple(path for path in candidates if path.is_file())

    def _migrate_legacy_database_if_needed(self):
        """Copy an existing database into app data only when none exists."""

        if self.database_path.exists():
            return

        source = next(
            (
                path for path in self._legacy_database_candidates()
                if path.resolve() != self.database_path.resolve()
            ),
            None,
        )
        if source is None:
            return

        lock_path = self.database_path.with_suffix(".migration.lock")
        lock_file = None
        for _ in range(300):
            if self.database_path.exists():
                return
            try:
                lock_file = lock_path.open("x", encoding="utf-8")
                break
            except FileExistsError:
                time.sleep(0.1)

        if lock_file is None:
            raise RuntimeError(
                "Another app instance is still preparing the existing database."
            )

        temporary_path = None
        try:
            if self.database_path.exists():
                return

            with tempfile.NamedTemporaryFile(
                prefix="nutrition-migration-",
                suffix=".db",
                dir=self.database_path.parent,
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)

            source_uri = f"{source.as_uri()}?mode=ro"
            source_connection = sqlite3.connect(source_uri, uri=True)
            target_connection = sqlite3.connect(temporary_path)
            try:
                source_connection.backup(target_connection)
                target_connection.commit()
            finally:
                target_connection.close()
                source_connection.close()

            # os.rename is non-replacing on Windows, so an existing database
            # can never be silently replaced by this migration.
            os.rename(temporary_path, self.database_path)
            temporary_path = None
        except Exception:
            if not self.database_path.exists():
                raise
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            lock_file.close()
            lock_path.unlink(missing_ok=True)

    def get_connection(self):
        """Create a database connection with foreign keys enabled."""

        connection = sqlite3.connect(
            self.database_path,
            timeout=30
        )

        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA busy_timeout = 30000")

            return connection

        except Exception:
            connection.close()
            raise

    def initialize_database(self):
        """Create database tables, apply migrations, and create indexes."""

        connection = self.get_connection()

        try:
            # Acquire the write lock before schema changes so two application
            # instances cannot run migrations concurrently.
            connection.execute("BEGIN IMMEDIATE")

            # FOOD DATABASE

            connection.execute("""
                CREATE TABLE IF NOT EXISTS foods (
                    food_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    category TEXT,
                    preparation TEXT,
                    is_active INTEGER DEFAULT 1,
                    dietary_type TEXT NOT NULL DEFAULT 'unknown'
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS nutrients (
                    nutrient_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    unit TEXT NOT NULL
                )
            """)

            # DATA SOURCES

            connection.execute("""
                CREATE TABLE IF NOT EXISTS sources (
                    source_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    organization TEXT NOT NULL,
                    title TEXT NOT NULL,
                    url TEXT,
                    accessed_date TEXT
                )
            """)

            # FOOD HALAL VERIFICATION
            # A food is eligible only when an evidence-backed assessment
            # explicitly marks it as verified_halal. Missing rows mean unknown.
            connection.execute("""
                CREATE TABLE IF NOT EXISTS food_halal_assessments (
                    food_id INTEGER PRIMARY KEY,
                    status TEXT NOT NULL
                        CHECK (status IN ('verified_halal', 'not_halal')),
                    source_id INTEGER NOT NULL,
                    reviewed_at TEXT NOT NULL,
                    notes TEXT,
                    FOREIGN KEY (food_id)
                        REFERENCES foods(food_id) ON DELETE CASCADE,
                    FOREIGN KEY (source_id)
                        REFERENCES sources(source_id)
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS food_nutrients (
                    food_nutrient_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    food_id INTEGER NOT NULL,
                    nutrient_id INTEGER NOT NULL,
                    amount REAL NOT NULL,
                    basis_grams REAL NOT NULL DEFAULT 100,
                    source_id INTEGER,

                    FOREIGN KEY (food_id)
                        REFERENCES foods(food_id),

                    FOREIGN KEY (nutrient_id)
                        REFERENCES nutrients(nutrient_id),

                    FOREIGN KEY (source_id)
                        REFERENCES sources(source_id),

                    UNIQUE(food_id, nutrient_id, basis_grams)
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS assertions (
                    assertion_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    subject TEXT NOT NULL,
                    predicate TEXT NOT NULL,
                    object TEXT,
                    value REAL,
                    unit TEXT,
                    category TEXT NOT NULL,
                    source_id INTEGER,

                    FOREIGN KEY (source_id)
                        REFERENCES sources(source_id)
                )
            """)

            # EXPERT SYSTEM RULES

            connection.execute("""
                CREATE TABLE IF NOT EXISTS rules (
                    rule_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    category TEXT NOT NULL,
                    priority INTEGER DEFAULT 1,
                    explanation TEXT,
                    enabled INTEGER DEFAULT 1
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS rule_conditions (
                    condition_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    rule_id INTEGER NOT NULL,
                    fact_name TEXT NOT NULL,
                    operator TEXT NOT NULL,
                    expected_value TEXT NOT NULL,

                    FOREIGN KEY (rule_id)
                        REFERENCES rules(rule_id)
                        ON DELETE CASCADE
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS rule_actions (
                    action_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    rule_id INTEGER NOT NULL,
                    action_type TEXT NOT NULL,
                    output_value TEXT NOT NULL,

                    FOREIGN KEY (rule_id)
                        REFERENCES rules(rule_id)
                        ON DELETE CASCADE
                )
            """)

            # USER PROFILES

            connection.execute("""
                CREATE TABLE IF NOT EXISTS user_profiles (
                    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    age INTEGER NOT NULL,
                    sex TEXT NOT NULL,
                    height_cm REAL NOT NULL,
                    weight_kg REAL NOT NULL,
                    activity_level TEXT NOT NULL,
                    goal TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # USER AUTHENTICATION CREDENTIALS

            connection.execute("""
                CREATE TABLE IF NOT EXISTS user_credentials (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    email TEXT,
                    email_verified INTEGER NOT NULL DEFAULT 0,
                    password_hash TEXT NOT NULL,
                    password_salt TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (user_id)
                        REFERENCES user_profiles(user_id)
                        ON DELETE CASCADE
                )
            """)

            # USER SECURITY QUESTIONS

            connection.execute("""
                CREATE TABLE IF NOT EXISTS user_security_questions (
                    security_question_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    question_number INTEGER NOT NULL,
                    question_key TEXT NOT NULL,
                    answer_hash TEXT NOT NULL,
                    answer_salt TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

                    CHECK (
                        question_number BETWEEN 1 AND 3
                    ),

                    FOREIGN KEY (user_id)
                        REFERENCES user_profiles(user_id)
                        ON DELETE CASCADE,

                    UNIQUE(user_id, question_number),
                    UNIQUE(user_id, question_key)
                )
            """)

            # PASSWORD RECOVERY ATTEMPT TRACKING

            connection.execute("""
                CREATE TABLE IF NOT EXISTS password_recovery_attempts (
                    user_id INTEGER PRIMARY KEY,
                    failed_attempts INTEGER NOT NULL DEFAULT 0,
                    locked_until TEXT,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,

                    CHECK (failed_attempts >= 0),

                    FOREIGN KEY (user_id)
                        REFERENCES user_profiles(user_id)
                        ON DELETE CASCADE
                )
            """)

            # LEGACY EMAIL VERIFICATION TABLE
            # Retained for non-destructive compatibility.
            # Version 1 authentication will not use email verification.

            connection.execute("""
                CREATE TABLE IF NOT EXISTS email_verification_codes (
                    verification_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    purpose TEXT NOT NULL,
                    code_hash TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    used_at TEXT,

                    FOREIGN KEY (user_id)
                        REFERENCES user_profiles(user_id)
                        ON DELETE CASCADE
                )
            """)

            # MEAL LOGS

            connection.execute("""
                CREATE TABLE IF NOT EXISTS meal_logs (
                    meal_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    food_id INTEGER NOT NULL,
                    quantity_grams REAL NOT NULL,
                    meal_type TEXT NOT NULL,
                    meal_date TEXT NOT NULL,

                    FOREIGN KEY (user_id)
                        REFERENCES user_profiles(user_id),

                    FOREIGN KEY (food_id)
                        REFERENCES foods(food_id)
                )
            """)

            # Saved plans are separate from meal_logs, which represent
            # actual consumed food. IF NOT EXISTS keeps this migration
            # safe for existing installations.
            connection.execute("""
                CREATE TABLE IF NOT EXISTS meal_plans (
                    plan_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    plan_date TEXT NOT NULL,
                    granularity TEXT NOT NULL DEFAULT 'daily'
                        CHECK (granularity IN ('daily', 'weekly')),
                    target_calories REAL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id)
                        REFERENCES user_profiles(user_id) ON DELETE CASCADE
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS meal_plan_items (
                    plan_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    plan_id INTEGER NOT NULL,
                    food_id INTEGER NOT NULL,
                    meal_type TEXT NOT NULL CHECK (
                        meal_type IN ('breakfast', 'lunch', 'dinner', 'snack')
                    ),
                    quantity_grams REAL NOT NULL CHECK (quantity_grams > 0),
                    position INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (plan_id)
                        REFERENCES meal_plans(plan_id) ON DELETE CASCADE,
                    FOREIGN KEY (food_id)
                        REFERENCES foods(food_id)
                )
            """)
            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_meal_plans_user_date
                ON meal_plans(user_id, plan_date)
            """)
            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_meal_plan_items_plan_meal
                ON meal_plan_items(plan_id, meal_type, position)
            """)

            # Versioned plan storage allows one daily plan and one weekly
            # plan for the same date. Keep the older tables untouched: some
            # installations have a UNIQUE(user_id, plan_date) constraint.
            connection.execute("""
                CREATE TABLE IF NOT EXISTS saved_meal_plans (
                    plan_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    plan_date TEXT NOT NULL,
                    granularity TEXT NOT NULL DEFAULT 'daily'
                        CHECK (granularity IN ('daily', 'weekly')),
                    target_calories REAL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id)
                        REFERENCES user_profiles(user_id) ON DELETE CASCADE
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS saved_meal_plan_items (
                    plan_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    plan_id INTEGER NOT NULL,
                    food_id INTEGER NOT NULL,
                    meal_type TEXT NOT NULL CHECK (
                        meal_type IN ('breakfast', 'lunch', 'dinner', 'snack')
                    ),
                    quantity_grams REAL NOT NULL CHECK (quantity_grams > 0),
                    position INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (plan_id)
                        REFERENCES saved_meal_plans(plan_id) ON DELETE CASCADE,
                    FOREIGN KEY (food_id) REFERENCES foods(food_id)
                )
            """)
            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_saved_meal_plans_user_date
                ON saved_meal_plans(user_id, plan_date, granularity)
            """)
            connection.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS uq_saved_plan_owner_date_type
                ON saved_meal_plans(user_id, plan_date, granularity)
            """)
            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_saved_plan_items_plan_meal
                ON saved_meal_plan_items(plan_id, meal_type, position)
            """)

            # Preserve any plans created by an earlier version of Phase 2.
            connection.execute("""
                INSERT OR IGNORE INTO saved_meal_plans
                    (plan_id, user_id, plan_date, granularity, target_calories,
                     created_at, updated_at)
                SELECT plan_id, user_id, plan_date, granularity, target_calories,
                       created_at, updated_at
                FROM meal_plans
            """)
            connection.execute("""
                INSERT OR IGNORE INTO saved_meal_plan_items
                    (plan_item_id, plan_id, food_id, meal_type,
                     quantity_grams, position)
                SELECT i.plan_item_id, i.plan_id, i.food_id, i.meal_type,
                       i.quantity_grams, i.position
                FROM meal_plan_items i
                JOIN saved_meal_plans p ON p.plan_id = i.plan_id
            """)

            # RECOMMENDATIONS

            connection.execute("""
                CREATE TABLE IF NOT EXISTS recommendations (
                    recommendation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    rule_id INTEGER,
                    recommendation TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (user_id)
                        REFERENCES user_profiles(user_id),

                    FOREIGN KEY (rule_id)
                        REFERENCES rules(rule_id)
                )
            """)

            # ALLERGY CATALOG

            connection.execute("""
                CREATE TABLE IF NOT EXISTS allergies (
                    allergy_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    allergen_name TEXT NOT NULL UNIQUE,
                    category TEXT
                )
            """)

            # USER ALLERGIES

            connection.execute("""
                CREATE TABLE IF NOT EXISTS user_allergies (
                    user_allergy_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    allergy_id INTEGER NOT NULL,
                    severity TEXT DEFAULT 'unspecified',

                    FOREIGN KEY (user_id)
                        REFERENCES user_profiles(user_id)
                        ON DELETE CASCADE,

                    FOREIGN KEY (allergy_id)
                        REFERENCES allergies(allergy_id),

                    UNIQUE(user_id, allergy_id)
                )
            """)

            # USER DIETARY PREFERENCES

            connection.execute("""
                CREATE TABLE IF NOT EXISTS user_dietary_preferences (
                    preference_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    preference_type TEXT NOT NULL,
                    preference_value TEXT NOT NULL,

                    FOREIGN KEY (user_id)
                        REFERENCES user_profiles(user_id)
                        ON DELETE CASCADE,

                    UNIQUE(
                        user_id,
                        preference_type,
                        preference_value
                    )
                )
            """)

            # FOOD ALLERGEN MAPPINGS

            connection.execute("""
                CREATE TABLE IF NOT EXISTS food_allergens (
                    food_allergen_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    food_id INTEGER NOT NULL,
                    allergy_id INTEGER NOT NULL,

                    FOREIGN KEY (food_id)
                        REFERENCES foods(food_id)
                        ON DELETE CASCADE,

                    FOREIGN KEY (allergy_id)
                        REFERENCES allergies(allergy_id),

                    UNIQUE(food_id, allergy_id)
                )
            """)

            # EVIDENCE-BACKED FOOD / ALLERGEN ASSESSMENTS
            # A missing row means unknown, never allergen-free.
            connection.execute("""
                CREATE TABLE IF NOT EXISTS food_allergen_assessments (
                    food_id INTEGER NOT NULL,
                    allergy_id INTEGER NOT NULL,
                    status TEXT NOT NULL
                        CHECK (status IN ('contains', 'free_from')),
                    source_id INTEGER NOT NULL,
                    reviewed_at TEXT NOT NULL,
                    notes TEXT,
                    PRIMARY KEY (food_id, allergy_id),
                    FOREIGN KEY (food_id)
                        REFERENCES foods(food_id) ON DELETE CASCADE,
                    FOREIGN KEY (allergy_id)
                        REFERENCES allergies(allergy_id),
                    FOREIGN KEY (source_id)
                        REFERENCES sources(source_id)
                )
            """)

            # DATABASE MIGRATIONS

            # User profile migration

            profile_columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(user_profiles)"
                ).fetchall()
            }

            if "sex" not in profile_columns:
                connection.execute("""
                    ALTER TABLE user_profiles
                    ADD COLUMN sex TEXT
                """)

            # Food dietary classification migration

            food_columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(foods)"
                ).fetchall()
            }

            if "dietary_type" not in food_columns:
                connection.execute("""
                    ALTER TABLE foods
                    ADD COLUMN dietary_type TEXT NOT NULL DEFAULT 'unknown'
                """)

            # Food nutrient source migration

            nutrient_columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(food_nutrients)"
                ).fetchall()
            }

            if "source_id" not in nutrient_columns:
                connection.execute("""
                    ALTER TABLE food_nutrients
                    ADD COLUMN source_id INTEGER
                    REFERENCES sources(source_id)
                """)

            # Authentication migration

            credential_columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(user_credentials)"
                ).fetchall()
            }

            if "username" not in credential_columns:
                connection.execute("""
                    ALTER TABLE user_credentials
                    ADD COLUMN username TEXT
                """)

            if "email" not in credential_columns:
                connection.execute("""
                    ALTER TABLE user_credentials
                    ADD COLUMN email TEXT
                """)

            if "email_verified" not in credential_columns:
                connection.execute("""
                    ALTER TABLE user_credentials
                    ADD COLUMN email_verified INTEGER NOT NULL DEFAULT 0
                """)

            # Each food must have one canonical record per nutrient.
            # Multiple basis sizes for the same nutrient are ambiguous during
            # aggregation, so fail safely instead of silently overwriting.
            duplicate_nutrients = connection.execute("""
                SELECT food_id, nutrient_id, COUNT(*) AS record_count
                FROM food_nutrients
                GROUP BY food_id, nutrient_id
                HAVING COUNT(*) > 1
                LIMIT 10
            """).fetchall()

            if duplicate_nutrients:
                details = ", ".join(
                    f"food_id={row['food_id']}, nutrient_id={row['nutrient_id']}"
                    for row in duplicate_nutrients
                )
                raise RuntimeError(
                    "Duplicate nutrient records must be resolved before "
                    "database initialization: " + details
                )

            # DATABASE PERFORMANCE AND INTEGRITY INDEXES

            indexes = [
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_food_nutrients_one_record
                ON food_nutrients(food_id, nutrient_id)
                """,
                """
                CREATE INDEX IF NOT EXISTS idx_food_halal_source
                ON food_halal_assessments(source_id)
                """,
                """
                CREATE INDEX IF NOT EXISTS idx_food_allergen_assessment_allergy
                ON food_allergen_assessments(allergy_id, status)
                """,
                """
                CREATE INDEX IF NOT EXISTS idx_food_nutrients_nutrient
                ON food_nutrients(nutrient_id)
                """,
                """
                CREATE INDEX IF NOT EXISTS idx_meal_logs_user_date
                ON meal_logs(user_id, meal_date)
                """,
                """
                CREATE INDEX IF NOT EXISTS idx_meal_logs_food
                ON meal_logs(food_id)
                """,
                """
                CREATE INDEX IF NOT EXISTS idx_recommendations_user_date
                ON recommendations(user_id, created_at)
                """,
                """
                CREATE INDEX IF NOT EXISTS idx_recommendations_rule
                ON recommendations(rule_id)
                """,
                """
                CREATE INDEX IF NOT EXISTS idx_rule_conditions_rule
                ON rule_conditions(rule_id)
                """,
                """
                CREATE INDEX IF NOT EXISTS idx_rule_actions_rule
                ON rule_actions(rule_id)
                """,
                """
                CREATE INDEX IF NOT EXISTS idx_user_allergies_allergy
                ON user_allergies(allergy_id)
                """,
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_user_single_diet_type
                ON user_dietary_preferences(user_id)
                WHERE preference_type = 'diet_type'
                """,
                """
                CREATE INDEX IF NOT EXISTS idx_food_allergens_allergy
                ON food_allergens(allergy_id)
                """,
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_user_credentials_email
                ON user_credentials(email)
                WHERE email IS NOT NULL
                """,
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_user_credentials_username
                ON user_credentials(username COLLATE NOCASE)
                WHERE username IS NOT NULL
                """,
                """
                CREATE INDEX IF NOT EXISTS idx_email_verification_user_purpose
                ON email_verification_codes(user_id, purpose)
                """,
                """
                CREATE INDEX IF NOT EXISTS idx_security_questions_user
                ON user_security_questions(user_id)
                """,
                """
                CREATE INDEX IF NOT EXISTS idx_recovery_attempts_locked_until
                ON password_recovery_attempts(locked_until)
                """
            ]

            for index_sql in indexes:
                connection.execute(index_sql)

            connection.commit()

            print("Database initialized successfully!")
            print(f"Database location: {self.database_path}")

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()
