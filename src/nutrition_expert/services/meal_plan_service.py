from datetime import date, timedelta

from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.services.nutrition_assessment_service import NutritionAssessmentService


class MealPlanService:
    """Persist safe meal plans separately from actual meal logs."""

    MEALS = ("breakfast", "lunch", "dinner", "snack")
    SHARES = {"breakfast": .25, "lunch": .35, "dinner": .30, "snack": .10}
    NUTRIENTS = ("Energy", "Protein", "Carbohydrates", "Total Fat")

    def __init__(self, database_manager=None, session_manager=None, assessment_service=None):
        if session_manager is None and assessment_service is None:
            raise ValueError("An authenticated session is required to plan meals.")
        self.database = database_manager or DatabaseManager()
        self.assessment = assessment_service or NutritionAssessmentService(
            self.database, session_manager
        )
        self.session_manager = self.assessment.session_manager

    def _assessment_and_foods(self, user_id):
        assessment = self.assessment.generate_assessment(user_id)
        calculations = assessment["calculations"]
        if (calculations["profile.goal"] == "weight_loss"
                and calculations["nutrition.calorie_target_status"] == "blocked_underweight"):
            raise ValueError("Meal planning is paused because a calorie deficit is unsafe for the current underweight profile. Update the goal with qualified nutrition guidance before generating a plan.")
        target = calculations.get("nutrition.daily_calorie_target")
        if target is None or target <= 0:
            raise ValueError("A supported daily calorie target is not available for this profile.")
        candidates = assessment["food_filter"]["combined_candidate_foods"]
        if not candidates:
            raise ValueError("No foods meet the recorded allergy, dietary, and halal filters.")
        ids = [int(item["food_id"]) for item in candidates]
        marks = ",".join("?" for _ in ids)
        connection = self.database.get_connection()
        try:
            rows = connection.execute(f"""
                SELECT f.food_id, f.name, f.category, f.preparation,
                       n.name nutrient, n.unit, fn.amount, fn.basis_grams
                FROM foods f
                LEFT JOIN food_nutrients fn ON fn.food_id=f.food_id
                LEFT JOIN nutrients n ON n.nutrient_id=fn.nutrient_id
                WHERE f.food_id IN ({marks}) AND f.is_active=1
                ORDER BY f.name COLLATE NOCASE
            """, ids).fetchall()
        finally:
            connection.close()
        foods = {}
        for row in rows:
            food = foods.setdefault(row["food_id"], {
                "food_id": row["food_id"], "name": row["name"],
                "category": row["category"], "preparation": row["preparation"],
                "nutrients": {},
            })
            if row["nutrient"] and row["amount"] is not None and row["basis_grams"]:
                food["nutrients"][row["nutrient"]] = {
                    "per_100g": float(row["amount"]) * 100 / float(row["basis_grams"]),
                    "unit": row["unit"],
                }
        foods = [food for food in foods.values()
                 if foods[food["food_id"]]["nutrients"].get("Energy", {}).get("per_100g", 0) > 0]
        if not foods:
            raise ValueError("Eligible foods do not have usable energy records, so a reliable plan cannot be generated.")
        return assessment, float(target), foods

    def generate_daily_plan(self, user_id, plan_date=None, replace=False):
        day = self._date(plan_date or date.today().isoformat())
        self.session_manager.authorize_user(user_id)
        return self._generate_day(user_id, day, "daily", replace)

    def regenerate_day(self, user_id, plan_date, granularity="daily"):
        if granularity not in {"daily", "weekly"}:
            raise ValueError("Plan view must be daily or weekly.")
        self.session_manager.authorize_user(user_id)
        return self._generate_day(
            user_id, self._date(plan_date), granularity, True
        )

    def generate_weekly_plan(self, user_id, week_start=None, replace=False):
        start = date.fromisoformat(self._date(week_start or (date.today() - timedelta(days=date.today().weekday())).isoformat()))
        self.session_manager.authorize_user(user_id)
        plans = []
        used_this_week = set()
        for offset in range(7):
            plan = self._generate_day(
                user_id,
                (start + timedelta(days=offset)).isoformat(),
                "weekly",
                replace,
                used_this_week=used_this_week,
            )
            plans.append(plan)
            if plan:
                for items in plan["meals"].values():
                    used_this_week.update(item["food_id"] for item in items)
        return {"week_start": start.isoformat(), "days": plans}

    def _generate_day(self, user_id, day, granularity, replace, used_this_week=None):
        assessment, target, foods = self._assessment_and_foods(user_id)
        self.session_manager.authorize_user(user_id)
        connection = self.database.get_connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute("SELECT plan_id FROM saved_meal_plans WHERE user_id=? AND plan_date=? AND granularity=? ORDER BY plan_id LIMIT 1", (user_id, day, granularity)).fetchone()
            if existing and not replace:
                return self.get_plan(user_id, day, granularity=granularity)
            with connection:
                if existing:
                    plan_id = existing["plan_id"]
                    connection.execute("DELETE FROM saved_meal_plan_items WHERE plan_id=?", (plan_id,))
                    connection.execute("UPDATE saved_meal_plans SET granularity=?, target_calories=?, updated_at=CURRENT_TIMESTAMP WHERE plan_id=?", (granularity, target, plan_id))
                else:
                    cur = connection.execute("INSERT INTO saved_meal_plans(user_id,plan_date,granularity,target_calories) VALUES(?,?,?,?)", (user_id, day, granularity, target))
                    plan_id = cur.lastrowid
                used = set()
                for position, meal in enumerate(self.MEALS):
                    meal_target = target * self.SHARES[meal]
                    options = []
                    for food in foods:
                        energy = food["nutrients"]["Energy"]["per_100g"]
                        grams = max(25, min(500, round(meal_target / energy * 100 / 25) * 25))
                        kcal = energy * grams / 100
                        repeat_penalty = meal_target * .04 if food["food_id"] in used else 0
                        variety_penalty = meal_target * .45 if used_this_week and food["food_id"] in used_this_week else 0
                        options.append((abs(kcal-meal_target) + repeat_penalty + variety_penalty, food["name"].casefold(), food, grams))
                    _, _, selected, grams = min(options, key=lambda item: (item[0], item[1]))
                    used.add(selected["food_id"])
                    connection.execute("INSERT INTO saved_meal_plan_items(plan_id,food_id,meal_type,quantity_grams,position) VALUES(?,?,?,?,0)", (plan_id, selected["food_id"], meal, grams))
        finally:
            connection.close()
        return self.get_plan(user_id, day, granularity=granularity)

    def get_plan(self, user_id, plan_date, granularity="daily"):
        day = self._date(plan_date)
        if granularity not in {"daily", "weekly"}:
            raise ValueError("Plan view must be daily or weekly.")
        authorized = self.session_manager.authorize_user(user_id)
        connection = self.database.get_connection()
        try:
            plan = connection.execute("SELECT * FROM saved_meal_plans WHERE user_id=? AND plan_date=? AND granularity=? ORDER BY plan_id DESC LIMIT 1", (authorized, day, granularity)).fetchone()
            if not plan:
                return None
            rows = connection.execute("""
                SELECT i.plan_item_id, i.food_id, i.meal_type, i.quantity_grams,
                       f.name, f.category, n.name nutrient, n.unit, fn.amount, fn.basis_grams
                FROM saved_meal_plan_items i JOIN foods f ON f.food_id=i.food_id
                LEFT JOIN food_nutrients fn ON fn.food_id=f.food_id
                LEFT JOIN nutrients n ON n.nutrient_id=fn.nutrient_id
                WHERE i.plan_id=? ORDER BY i.meal_type, i.position, f.name
            """, (plan["plan_id"],)).fetchall()
            meals = {meal: [] for meal in self.MEALS}
            by_id = {}
            for row in rows:
                item = by_id.setdefault(row["plan_item_id"], {
                    "plan_item_id": row["plan_item_id"], "food_id": row["food_id"],
                    "name": row["name"], "category": row["category"],
                    "meal_type": row["meal_type"], "quantity_grams": float(row["quantity_grams"]), "nutrients": {},
                })
                if row["nutrient"] and row["amount"] is not None and row["basis_grams"]:
                    item["nutrients"][row["nutrient"]] = {
                        "amount": round(float(row["amount"]) * item["quantity_grams"] / float(row["basis_grams"]), 2), "unit": row["unit"]
                    }
            for item in by_id.values(): meals[item["meal_type"]].append(item)
            totals = {}
            for item in by_id.values():
                for name, value in item["nutrients"].items():
                    totals.setdefault(name, 0.0); totals[name] += value["amount"]
            return {"plan_id": plan["plan_id"], "user_id": authorized, "plan_date": day, "granularity": plan["granularity"], "target_calories": plan["target_calories"], "meals": meals, "totals": {k: round(v,2) for k,v in totals.items()}, "macro_targets_supported": False}
        finally:
            connection.close()

    def get_week(self, user_id, week_start, granularity="weekly"):
        """Return the user's saved Monday-to-Sunday plan without mutation."""
        start = date.fromisoformat(self._date(week_start))
        if start.weekday() != 0:
            raise ValueError("Weekly plans must start on a Monday.")
        authorized = self.session_manager.authorize_user(user_id)
        return [
            self.get_plan(authorized, (start + timedelta(days=offset)).isoformat(), granularity=granularity)
            for offset in range(7)
        ]

    def update_quantity(self, user_id, plan_item_id, quantity_grams):
        self.session_manager.authorize_user(user_id)
        if isinstance(quantity_grams, bool) or not isinstance(quantity_grams, (int,float)) or quantity_grams <= 0 or quantity_grams > 5000:
            raise ValueError("Quantity must be between 0 and 5,000 grams.")
        connection=self.database.get_connection()
        try:
            with connection:
                return connection.execute("UPDATE saved_meal_plan_items SET quantity_grams=? WHERE plan_item_id=? AND plan_id IN (SELECT plan_id FROM saved_meal_plans WHERE user_id=?)", (float(quantity_grams), plan_item_id, user_id)).rowcount == 1
        finally: connection.close()

    def replace_meal(self, user_id, plan_date, meal_type, granularity="daily"):
        if meal_type not in self.MEALS: raise ValueError("Invalid meal category.")
        self.session_manager.authorize_user(user_id)
        assessment, target, foods = self._assessment_and_foods(user_id)
        plan=self.get_plan(user_id, plan_date, granularity=granularity)
        if not plan: return None
        used={item["food_id"] for m, items in plan["meals"].items() if m != meal_type for item in items}
        goal=target*self.SHARES[meal_type]
        choices=[]
        for food in foods:
            kcal100=food["nutrients"]["Energy"]["per_100g"]
            grams=max(25,min(500,round(goal/kcal100*4)*25)); kcal=kcal100*grams/100
            choices.append((abs(kcal-goal)+(goal*.04 if food["food_id"] in used else 0), food["name"].casefold(), food, grams))
        _,_,food,grams=min(choices,key=lambda x:(x[0],x[1]))
        conn=self.database.get_connection()
        try:
            with conn:
                conn.execute("DELETE FROM saved_meal_plan_items WHERE plan_id=? AND meal_type=?",(plan["plan_id"],meal_type))
                conn.execute("INSERT INTO saved_meal_plan_items(plan_id,food_id,meal_type,quantity_grams) VALUES(?,?,?,?)",(plan["plan_id"],food["food_id"],meal_type,grams))
                conn.execute("UPDATE saved_meal_plans SET updated_at=CURRENT_TIMESTAMP WHERE plan_id=?",(plan["plan_id"],))
        finally: conn.close()
        return self.get_plan(user_id,plan_date,granularity=granularity)

    @staticmethod
    def _date(value):
        try:
            parsed=date.fromisoformat(value)
        except (ValueError,TypeError): raise ValueError("Date must use YYYY-MM-DD format.")
        return parsed.isoformat()

