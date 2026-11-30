
from src.nutrition_expert.database.db_manager import DatabaseManager


class FoodCatalogService:
    """
    Read-only access to the active food catalogue.

    Provides searchable food records, nutritional information,
    halal assessments, allergen assessments, and evidence sources.

    Missing safety assessments are represented as unknown.
    This service does not certify foods as safe.
    """

    VALID_DIETARY_TYPES = {
        "vegetarian",
        "non_vegetarian",
        "unknown",
    }

    DEFAULT_LIMIT = 100
    MAX_LIMIT = 200

    def __init__(self, database_manager=None):
        self.database = database_manager or DatabaseManager()

    def get_foods(
        self,
        search=None,
        category=None,
        dietary_type=None,
        halal_status=None,
        limit=DEFAULT_LIMIT,
        offset=0,
    ):
        """Return active foods matching the requested filters."""

        search = self._validate_optional_text(search, "Search")
        category = self._validate_optional_text(category, "Category")

        if dietary_type is not None:
            dietary_type = self._validate_optional_text(
                dietary_type,
                "Dietary type",
            ).casefold()

            if dietary_type not in self.VALID_DIETARY_TYPES:
                raise ValueError(
                    f"Invalid dietary type: {dietary_type}"
                )

        self._validate_pagination(limit, offset)

        conditions = ["f.is_active = 1"]
        parameters = []

        if search:
            escaped_search = (
                search.casefold()
                .replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )

            conditions.append(
                "LOWER(f.name) LIKE ? ESCAPE '\\'"
            )
            parameters.append(f"%{escaped_search.casefold()}%")

        if category:
            conditions.append("LOWER(f.category) = LOWER(?)")
            parameters.append(category)

        if dietary_type:
            conditions.append("LOWER(f.dietary_type) = LOWER(?)")
            parameters.append(dietary_type)

        if halal_status is not None:
            halal_status = self._validate_optional_text(
                halal_status, "Halal assessment"
            ).casefold()
            if halal_status not in {"verified_halal", "not_halal", "unknown"}:
                raise ValueError(f"Invalid halal assessment: {halal_status}")
            if halal_status == "verified_halal":
                conditions.append(
                    "EXISTS (SELECT 1 FROM food_halal_assessments ha "
                    "WHERE ha.food_id = f.food_id "
                    "AND ha.status = 'verified_halal' "
                    "AND ha.source_id IS NOT NULL "
                    "AND ha.reviewed_at IS NOT NULL)"
                )
            elif halal_status == "not_halal":
                conditions.append(
                    "EXISTS (SELECT 1 FROM food_halal_assessments ha "
                    "WHERE ha.food_id = f.food_id AND ha.status = 'not_halal')"
                )
            else:
                conditions.append(
                    "NOT EXISTS (SELECT 1 FROM food_halal_assessments ha "
                    "WHERE ha.food_id = f.food_id "
                    "AND ha.status IN ('verified_halal', 'not_halal'))"
                )

        where_clause = " AND ".join(conditions)

        connection = self.database.get_connection()

        try:
            total = connection.execute(
                f"""
                SELECT COUNT(*)
                FROM foods f
                WHERE {where_clause}
                """,
                tuple(parameters),
            ).fetchone()[0]

            rows = connection.execute(
                f"""
                SELECT
                    f.food_id,
                    f.name,
                    f.category,
                    f.preparation,
                    f.dietary_type,

                    CASE
                        WHEN ha.status = 'verified_halal'
                             AND ha.source_id IS NOT NULL
                             AND ha.reviewed_at IS NOT NULL
                        THEN 'verified_halal'

                        WHEN ha.status = 'not_halal'
                        THEN 'not_halal'

                        ELSE 'unknown'
                    END AS halal_status

                FROM foods f

                LEFT JOIN food_halal_assessments ha
                    ON ha.food_id = f.food_id

                WHERE {where_clause}

                ORDER BY f.name COLLATE NOCASE, f.food_id

                LIMIT ? OFFSET ?
                """,
                tuple(parameters) + (limit, offset),
            ).fetchall()

            return {
                "foods": [dict(row) for row in rows],
                "total_count": total,
                "limit": limit,
                "offset": offset,
                "has_more": offset + len(rows) < total,
            }

        finally:
            connection.close()

    def get_food_details(self, food_id):
        """Return complete details for one active food.

        Returns None when the food does not exist or is inactive.
        """

        self._validate_id(food_id, "Food ID")

        connection = self.database.get_connection()

        try:
            food_row = connection.execute(
                """
                SELECT
                    food_id,
                    name,
                    category,
                    preparation,
                    dietary_type
                FROM foods
                WHERE food_id = ?
                  AND is_active = 1
                """,
                (food_id,),
            ).fetchone()

            if food_row is None:
                return None

            food = dict(food_row)

            food["nutrients"] = self._get_nutrients(
                connection,
                food_id,
            )

            food["halal_assessment"] = self._get_halal_assessment(
                connection,
                food_id,
            )

            food["allergen_assessments"] = self._get_allergen_assessments(
                connection,
                food_id,
            )

            return food

        finally:
            connection.close()

    def get_categories(self):
        """Return distinct categories used by active foods."""

        connection = self.database.get_connection()

        try:
            rows = connection.execute(
                """
                SELECT DISTINCT category
                FROM foods
                WHERE is_active = 1
                  AND category IS NOT NULL
                  AND TRIM(category) != ''
                ORDER BY category COLLATE NOCASE
                """
            ).fetchall()

            return [row["category"] for row in rows]

        finally:
            connection.close()

    def get_dietary_types(self):
        """Return distinct dietary classifications in active foods."""

        connection = self.database.get_connection()

        try:
            rows = connection.execute(
                """
                SELECT DISTINCT dietary_type
                FROM foods
                WHERE is_active = 1
                ORDER BY dietary_type COLLATE NOCASE
                """
            ).fetchall()

            return [row["dietary_type"] for row in rows]

        finally:
            connection.close()

    @staticmethod
    def _get_nutrients(connection, food_id):
        rows = connection.execute(
            """
            SELECT
                n.nutrient_id,
                n.name,
                n.unit,
                fn.amount,
                fn.basis_grams,
                fn.source_id,
                s.organization AS source_organization,
                s.title AS source_title,
                s.url AS source_url,
                s.accessed_date AS source_accessed_date

            FROM food_nutrients fn

            JOIN nutrients n
                ON n.nutrient_id = fn.nutrient_id

            LEFT JOIN sources s
                ON s.source_id = fn.source_id

            WHERE fn.food_id = ?

            ORDER BY n.name COLLATE NOCASE
            """,
            (food_id,),
        ).fetchall()

        return [dict(row) for row in rows]

    @staticmethod
    def _get_halal_assessment(connection, food_id):
        row = connection.execute(
            """
            SELECT
                ha.status,
                ha.source_id,
                ha.reviewed_at,
                ha.notes,
                s.organization AS source_organization,
                s.title AS source_title,
                s.url AS source_url,
                s.accessed_date AS source_accessed_date

            FROM food_halal_assessments ha

            LEFT JOIN sources s
                ON s.source_id = ha.source_id

            WHERE ha.food_id = ?
            """,
            (food_id,),
        ).fetchone()

        if row is None:
            return {
                "status": "unknown",
                "source_id": None,
                "reviewed_at": None,
                "notes": None,
                "source_organization": None,
                "source_title": None,
                "source_url": None,
                "source_accessed_date": None,
            }

        assessment = dict(row)

        if (
            assessment["status"] == "verified_halal"
            and (
                assessment["source_id"] is None
                or not assessment["reviewed_at"]
            )
        ):
            assessment["status"] = "unknown"

        return assessment

    @staticmethod
    def _get_allergen_assessments(connection, food_id):
        rows = connection.execute(
            """
            SELECT
                a.allergy_id,
                a.allergen_name,
                a.category,
                faa.status AS assessment_status,
                faa.source_id AS assessment_source_id,
                faa.reviewed_at,
                faa.notes,
                s.organization AS source_organization,
                s.title AS source_title,
                s.url AS source_url,
                s.accessed_date AS source_accessed_date,

                CASE
                    WHEN fa.food_id IS NOT NULL THEN 1
                    ELSE 0
                END AS legacy_contains

            FROM allergies a

            LEFT JOIN food_allergen_assessments faa
                ON faa.allergy_id = a.allergy_id
               AND faa.food_id = ?

            LEFT JOIN sources s
                ON s.source_id = faa.source_id

            LEFT JOIN food_allergens fa
                ON fa.allergy_id = a.allergy_id
               AND fa.food_id = ?

            ORDER BY a.allergen_name COLLATE NOCASE
            """,
            (food_id, food_id),
        ).fetchall()

        assessments = []

        for row in rows:
            item = dict(row)

            # Positive allergen evidence always takes precedence.
            if (
                item["legacy_contains"]
                or item["assessment_status"] == "contains"
            ):
                status = "contains"

            elif (
                item["assessment_status"] == "free_from"
                and item["assessment_source_id"] is not None
                and item["reviewed_at"]
            ):
                status = "free_from"

            else:
                status = "unknown"

            item["status"] = status
            item.pop("assessment_status")

            assessments.append(item)

        return assessments

    @staticmethod
    def _validate_optional_text(value, field_name):
        if value is None:
            return None

        if not isinstance(value, str):
            raise ValueError(f"{field_name} must be text.")

        value = value.strip()

        return value or None

    @classmethod
    def _validate_pagination(cls, limit, offset):
        if (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or limit <= 0
            or limit > cls.MAX_LIMIT
        ):
            raise ValueError(
                f"Limit must be an integer between 1 and {cls.MAX_LIMIT}."
            )

        if (
            isinstance(offset, bool)
            or not isinstance(offset, int)
            or offset < 0
        ):
            raise ValueError(
                "Offset must be a non-negative integer."
            )

    @staticmethod
    def _validate_id(value, field_name):
        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or value <= 0
        ):
            raise ValueError(
                f"{field_name} must be a positive integer."
            )
