
from src.nutrition_expert.database.db_manager import DatabaseManager


WHO_SOURCE = "WHO Healthy Diet Fact Sheet, 26 January 2026"
DRI_SOURCE = (
    "National Academies Dietary Reference Intakes, "
    "Appendix J Summary Tables, 2019"
)
ADOLESCENT_DRI_SOURCE = (
    "National Academies Dietary Reference Intakes, "
    "ages 4-18 reference tables"
)
IRON_SOURCE = (
    "NIH Office of Dietary Supplements, Iron Fact Sheet for "
    "Health Professionals"
)
CALCIUM_SOURCE = (
    "NIH Office of Dietary Supplements, Calcium Fact Sheet "
    "for Health Professionals"
)
VITAMIN_C_SOURCE = (
    "NIH Office of Dietary Supplements, Vitamin C Fact Sheet "
    "for Health Professionals"
)

SUPPORTED_OPERATORS = {
    "exists", "is_set", "not_exists", "is_not_set",
    "is_true", "true", "is_false", "false",
    "=", "==", "equals", "equal", "!=", "not_equals",
    ">", "greater_than", ">=", "greater_equal",
    "<", "less_than", "<=", "less_equal",
    "contains", "not_contains", "in", "not_in", "between",
}

SUPPORTED_ACTIONS = {
    "recommendation", "add_fact", "infer_fact", "set_fact",
    "flag", "alert", "referral",
}


def make_rule(name, category, priority, explanation, conditions, actions):
    return {
        "name": name,
        "category": category,
        "priority": priority,
        "explanation": explanation,
        "conditions": conditions,
        "actions": actions,
    }


RULES = []


def add_rule(name, category, priority, explanation, conditions, actions):
    RULES.append(
        make_rule(
            name, category, priority, explanation, conditions, actions
        )
    )


# ============================================================
# 1. CORE WHO DIETARY GUIDELINE RULES (9)
# ============================================================

add_rule(
    "Low Carbohydrate Energy Intake",
    "dietary_guideline", 80,
    f"WHO recommends carbohydrates provide 45-75% of total daily energy. Source: {WHO_SOURCE}.",
    [("intake.carbohydrate_energy_pct", "<", "45")],
    [("recommendation", "Consider increasing carbohydrate intake through whole grains, fruits, vegetables and pulses.")],
)

add_rule(
    "High Carbohydrate Energy Intake",
    "dietary_guideline", 80,
    f"WHO recommends carbohydrates provide 45-75% of total daily energy. Source: {WHO_SOURCE}.",
    [("intake.carbohydrate_energy_pct", ">", "75")],
    [("recommendation", "Review carbohydrate portions and maintain a balanced distribution of macronutrients.")],
)

add_rule(
    "Insufficient Fruit and Vegetable Intake",
    "dietary_guideline", 80,
    f"WHO recommends at least 400 grams of fruits and vegetables daily for people older than 10 years. Source: {WHO_SOURCE}.",
    [("intake.fruits_vegetables_g", "<", "400")],
    [("recommendation", "Increase daily fruit and vegetable intake toward at least 400 grams.")],
)

add_rule(
    "Low Dietary Fiber Intake",
    "dietary_guideline", 80,
    f"WHO recommends at least 25 grams of naturally occurring dietary fiber daily for people older than 10 years. Source: {WHO_SOURCE}.",
    [("intake.fiber_g", "<", "25")],
    [("recommendation", "Include more fiber-rich foods such as lentils, chickpeas, oats, vegetables and fruits.")],
)

add_rule(
    "High Total Fat Intake",
    "dietary_guideline", 80,
    f"WHO recommends limiting total fat intake to 30% or less of total daily energy. Source: {WHO_SOURCE}.",
    [("intake.total_fat_energy_pct", ">", "30")],
    [("recommendation", "Review total fat intake and choose balanced portions of fat sources.")],
)

add_rule(
    "High Saturated Fat Intake",
    "dietary_guideline", 85,
    f"WHO recommends limiting saturated fat to 10% or less of total daily energy. Source: {WHO_SOURCE}.",
    [("intake.saturated_fat_energy_pct", ">", "10")],
    [("recommendation", "Reduce foods high in saturated fat and consider replacing them with unsaturated fat sources.")],
)

add_rule(
    "High Sodium Intake",
    "dietary_guideline", 85,
    f"WHO recommends sodium intake below 2000 mg per day for adults. Source: {WHO_SOURCE}.",
    [("intake.sodium_mg", ">=", "2000")],
    [("recommendation", "Reduce excess salt and high-sodium processed foods. WHO recommends keeping daily sodium below 2000 mg.")],
)

add_rule(
    "Low Potassium Intake",
    "dietary_guideline", 75,
    f"WHO recommends at least 3510 mg of potassium daily for adults. Source: {WHO_SOURCE}.",
    [("intake.potassium_mg", "<", "3510")],
    [("recommendation", "Include potassium-containing foods such as bananas, potatoes, lentils and vegetables.")],
)

add_rule(
    "Low Protein Energy Intake",
    "dietary_guideline", 75,
    f"WHO provides a general protein energy range of 10-15% for adults. Individual requirements vary. Source: {WHO_SOURCE}.",
    [("intake.protein_energy_pct", "<", "10")],
    [("recommendation", "Review protein intake and include suitable sources such as eggs, milk, lentils and beans.")],
)


# ============================================================
# 2. SAFETY RULES (2)
# ============================================================

add_rule(
    "Underweight BMI Warning",
    "safety", 100,
    "An adult BMI below 18.5 falls in the underweight screening category.",
    [("nutrition.bmi_category", "equals", "underweight")],
    [("alert", "Your BMI is below 18.5. Consider consulting a qualified healthcare professional for an individualized assessment.")],
)

add_rule(
    "Blocked Weight Loss Goal",
    "safety", 100,
    "The calculator blocks a weight-loss calorie deficit when BMI is below 18.5.",
    [("nutrition.calorie_target_status", "equals", "blocked_underweight")],
    [("alert", "Your requested weight-loss calorie deficit has been blocked because your BMI is below 18.5.")],
)


# ============================================================
# 3. PERSONALIZED GOAL RULES (2)
# ============================================================

add_rule(
    "Healthy Weight Gain Goal",
    "personalized_nutrition", 85,
    "A modest estimated calorie surplus may support gradual weight gain in suitable adults.",
    [
        ("profile.goal", "equals", "weight_gain"),
        ("nutrition.calorie_target_status", "equals", "calculated"),
    ],
    [("recommendation", "Consider a modest calorie surplus with balanced meals, adequate protein and nutrient-dense foods.")],
)

add_rule(
    "Weight Maintenance Goal",
    "personalized_nutrition", 80,
    "Maintenance energy intake is estimated using total daily energy expenditure.",
    [
        ("profile.goal", "equals", "maintenance"),
        ("nutrition.calorie_target_status", "equals", "calculated"),
    ],
    [("recommendation", "Aim to maintain a balanced dietary pattern around your estimated maintenance energy requirement.")],
)


# ============================================================
# 4. BMI INTERPRETATION RULES (4)
# ============================================================

add_rule(
    "Normal BMI Range",
    "personalized_nutrition", 65,
    "The calculator classifies this adult BMI as within the normal screening range.",
    [("nutrition.bmi_category", "equals", "normal_weight")],
    [("recommendation", "Continue balanced nutrition and healthy activity habits. A normal BMI does not independently establish overall health.")],
)

add_rule(
    "Overweight BMI Screening",
    "safety", 85,
    "An adult BMI of 25 or above falls into an overweight screening category.",
    [("nutrition.bmi_category", "equals", "overweight")],
    [("recommendation", "BMI is a screening measure, not a diagnosis. Consider discussing your overall health and nutrition goals with a qualified professional.")],
)

add_rule(
    "Obesity Range BMI Screening",
    "safety", 90,
    "An adult BMI of 30 or above falls into an obesity-range screening category.",
    [("nutrition.bmi_category", "equals", "obesity_range")],
    [("referral", "Consider consulting a qualified healthcare professional for an individualized assessment rather than relying on BMI alone.")],
)

add_rule(
    "Underweight Weight Gain Support",
    "personalized_nutrition", 90,
    "An underweight adult with a calculated weight-gain target may benefit from individualized nutrition support.",
    [
        ("nutrition.bmi_category", "equals", "underweight"),
        ("profile.goal", "equals", "weight_gain"),
        ("nutrition.calorie_target_status", "equals", "calculated"),
    ],
    [("recommendation", "Discuss gradual weight gain and an appropriate eating plan with a qualified nutrition professional.")],
)


# ============================================================
# 5. GOAL AND ACTIVITY PERSONALIZATION RULES (20)
# ============================================================

GOALS = {
    "maintenance": "maintenance",
    "weight_gain": "weight gain",
    "weight_loss": "weight loss",
    "sports_nutrition": "sports nutrition",
}

ACTIVITY_LEVELS = {
    "sedentary": "sedentary",
    "light": "lightly active",
    "moderate": "moderately active",
    "very_active": "very active",
    "extra_active": "extra active",
}

for goal, goal_description in GOALS.items():
    for activity, activity_description in ACTIVITY_LEVELS.items():

        if goal == "weight_loss":
            message = (
                f"For your {goal_description} goal and {activity_description} "
                "activity level, use a gradual and sustainable approach. "
                "Avoid aggressive calorie restriction."
            )
        elif goal == "weight_gain":
            message = (
                f"For your {goal_description} goal and {activity_description} "
                "activity level, focus on consistent meals, adequate energy "
                "and balanced nutrient intake."
            )
        elif goal == "sports_nutrition":
            message = (
                f"For your {goal_description} goal and {activity_description} "
                "activity level, pay attention to sufficient energy, "
                "hydration and balanced meals."
            )
        else:
            message = (
                f"For your {goal_description} goal and {activity_description} "
                "activity level, maintain a consistent and balanced dietary pattern."
            )

        add_rule(
            f"{goal.replace('_', ' ').title()} - {activity.replace('_', ' ').title()} Activity",
            "personalized_nutrition", 70,
            "Personalized guidance based on the selected nutrition goal and activity level.",
            [
                ("profile.goal", "equals", goal),
                ("profile.activity_level", "equals", activity),
                ("nutrition.calorie_target_status", "equals", "calculated"),
            ],
            [("recommendation", message)],
        )


# ============================================================
# 6. AGE- AND SEX-SPECIFIC DRI RULES
# ============================================================

# These comparisons use the relevant age-group reference values.
# They are not diagnoses of nutrient deficiency. A single day's
# intake below an RDA does not establish inadequate usual intake.

DRI_MESSAGES = {
    "carbohydrates_g": "Review carbohydrate intake and include suitable carbohydrate sources.",
    "fiber_g": "Consider more fiber-rich foods such as pulses, oats, vegetables and fruits.",
    "protein_g": "Review protein intake and include suitable protein-containing foods.",
}


def add_daily_reference_rule(
    name,
    sex,
    minimum_age,
    maximum_age,
    nutrient_fact,
    minimum,
    unit,
    source,
):
    message = (
        f"Recorded {nutrient_fact.rsplit('.', 1)[-1].replace('_', ' ')} "
        f"intake for this day is below the {minimum} {unit} reference "
        f"value for {sex} people aged {minimum_age}-{maximum_age}. "
        "This comparison does not diagnose a deficiency; usual intake "
        "over time is more informative."
    )

    add_rule(
        name,
        "dietary_reference_intake", 75,
        f"{message} Source: {source}.",
        [
            ("profile.sex", "equals", sex),
            ("profile.age", ">=", str(minimum_age)),
            ("profile.age", "<=", str(maximum_age)),
            (nutrient_fact, "<", str(minimum)),
        ],
        [
            (
                "recommendation",
                f"{message} {DRI_MESSAGES.get(nutrient_fact.rsplit('.', 1)[-1], 'Review usual dietary intake and suitable food sources.')}",
            )
        ],
    )


# Ages 18: use the 14-18 reference group.
AGE_18_DRI_VALUES = {
    "male": {
        "carbohydrates_g": ("130", "grams"),
        "fiber_g": ("38", "grams"),
        "protein_g": ("52", "grams"),
    },
    "female": {
        "carbohydrates_g": ("130", "grams"),
        "fiber_g": ("26", "grams"),
        "protein_g": ("46", "grams"),
    },
}

for sex, nutrients in AGE_18_DRI_VALUES.items():
    for nutrient, (minimum, unit) in nutrients.items():
        add_daily_reference_rule(
            f"DRI Low {nutrient.replace('_', ' ').title()} - {sex.title()} Age 18",
            sex, 18, 18,
            f"intake.{nutrient}",
            minimum, unit,
            ADOLESCENT_DRI_SOURCE,
        )


# Ages 19-50.
AGE_19_50_DRI_VALUES = {
    "male": {
        "carbohydrates_g": ("130", "grams"),
        "fiber_g": ("38", "grams"),
        "protein_g": ("56", "grams"),
    },
    "female": {
        "carbohydrates_g": ("130", "grams"),
        "fiber_g": ("25", "grams"),
        "protein_g": ("46", "grams"),
    },
}

for sex, nutrients in AGE_19_50_DRI_VALUES.items():
    for nutrient, (minimum, unit) in nutrients.items():
        add_daily_reference_rule(
            f"DRI Low {nutrient.replace('_', ' ').title()} - {sex.title()} Age 19-50",
            sex, 19, 50,
            f"intake.{nutrient}",
            minimum, unit,
            DRI_SOURCE,
        )


# Ages 51-60 fiber reference values.
for sex, minimum in (("male", "30"), ("female", "21")):
    add_daily_reference_rule(
        f"DRI Low Fiber - {sex.title()} Age 51-60",
        sex, 51, 60, "intake.fiber_g",
        minimum, "grams", DRI_SOURCE,
    )


# ============================================================
# 7. CALCIUM AND VITAMIN C REFERENCE RULES
# ============================================================

# Age 18: adolescent reference values.
# Ages 19-50 and 51-60: adult reference values.

CALCIUM_RULES = [
    ("male", 18, 18, "1300", ADOLESCENT_DRI_SOURCE),
    ("female", 18, 18, "1300", ADOLESCENT_DRI_SOURCE),
    ("male", 19, 50, "1000", CALCIUM_SOURCE),
    ("female", 19, 50, "1000", CALCIUM_SOURCE),
    ("male", 51, 60, "1000", CALCIUM_SOURCE),
    ("female", 51, 60, "1200", CALCIUM_SOURCE),
]

for sex, min_age, max_age, minimum, source in CALCIUM_RULES:
    add_daily_reference_rule(
        f"DRI Low Calcium - {sex.title()} Age {min_age}-{max_age}",
        sex, min_age, max_age,
        "intake.calcium_mg",
        minimum, "mg", source,
    )


VITAMIN_C_RULES = [
    ("male", 18, 18, "75", ADOLESCENT_DRI_SOURCE),
    ("female", 18, 18, "65", ADOLESCENT_DRI_SOURCE),
    ("male", 19, 50, "90", VITAMIN_C_SOURCE),
    ("female", 19, 50, "75", VITAMIN_C_SOURCE),
    ("male", 51, 60, "90", VITAMIN_C_SOURCE),
    ("female", 51, 60, "75", VITAMIN_C_SOURCE),
]

for sex, min_age, max_age, minimum, source in VITAMIN_C_RULES:
    add_daily_reference_rule(
        f"DRI Low Vitamin C - {sex.title()} Age {min_age}-{max_age}",
        sex, min_age, max_age,
        "intake.vitamin_c_mg",
        minimum, "mg", source,
    )


# ============================================================
# 8. IRON REFERENCE RULES
# ============================================================

# Iron reference values:
# Ages 18 (14-18 reference group): male 11 mg, female 15 mg.
# Ages 19-50: male 8 mg, female 18 mg.
# Ages 51-60: male and female 8 mg.
#
# Vegetarian adjustment: approximately 1.8 times the standard
# reference value due to lower non-heme iron bioavailability.
# Dietary preference must be explicitly recorded.

IRON_RULES = [
    # Age 18 non-vegetarian
    ("male", 18, 18, "non_vegetarian", "11", "Age 18"),
    ("female", 18, 18, "non_vegetarian", "15", "Age 18"),

    # Age 18 vegetarian (11 x 1.8 = 19.8; 15 x 1.8 = 27)
    ("male", 18, 18, "vegetarian", "19.8", "Age 18"),
    ("female", 18, 18, "vegetarian", "27", "Age 18"),

    # Ages 19-50 non-vegetarian
    ("male", 19, 50, "non_vegetarian", "8", "Age 19-50"),
    ("female", 19, 50, "non_vegetarian", "18", "Age 19-50"),

    # Ages 19-50 vegetarian
    ("male", 19, 50, "vegetarian", "14.4", "Age 19-50"),
    ("female", 19, 50, "vegetarian", "32.4", "Age 19-50"),

    # Ages 51-60 non-vegetarian
    ("male", 51, 60, "non_vegetarian", "8", "Age 51-60"),
    ("female", 51, 60, "non_vegetarian", "8", "Age 51-60"),

    # Ages 51-60 vegetarian
    ("male", 51, 60, "vegetarian", "14.4", "Age 51-60"),
    ("female", 51, 60, "vegetarian", "14.4", "Age 51-60"),
]

for sex, min_age, max_age, dietary_type, minimum, age_label in IRON_RULES:
    name = (
        f"DRI Low Iron - {dietary_type.replace('_', ' ').title()} "
        f"{sex.title()} {age_label}"
    )

    adjustment_note = (
        " The vegetarian comparison applies the approximately 1.8 "
        "adjustment described by NIH ODS."
        if dietary_type == "vegetarian"
        else ""
    )

    message = (
        f"Recorded iron intake for this day is below the {minimum} mg "
        f"reference comparison for {dietary_type.replace('_', ' ')} "
        f"{sex} people aged {min_age}-{max_age}. "
        "This does not diagnose iron deficiency; usual intake and "
        "clinical context require separate assessment."
        f"{adjustment_note}"
    )

    add_rule(
        name,
        "dietary_reference_intake", 75,
        f"{message} Source: {IRON_SOURCE}.",
        [
            ("profile.sex", "equals", sex),
            ("profile.age", ">=", str(min_age)),
            ("profile.age", "<=", str(max_age)),
            ("profile.dietary_type", "equals", dietary_type),
            ("intake.iron_mg", "<", minimum),
        ],
        [
            (
                "recommendation",
                f"{message} Review usual dietary intake and suitable "
                "iron-containing foods. Plant iron sources can be "
                "combined with vitamin C-containing foods.",
            )
        ],
    )


# ============================================================
# 9. INTAKE DATA QUALITY RULES (12)
# ============================================================

MISSING_INTAKE_MEASUREMENTS = [
    ("energy", "Energy"),
    ("protein", "Protein"),
    ("carbohydrates", "Carbohydrates"),
    ("total_fat", "Total fat"),
    ("fiber", "Dietary fiber"),
    ("sodium", "Sodium"),
    ("potassium", "Potassium"),
    ("calcium", "Calcium"),
    ("iron", "Iron"),
    ("vitamin_c", "Vitamin C"),
    ("saturated_fat", "Saturated fat"),
    ("total_sugars", "Total sugars"),
]

for fact_key, display_name in MISSING_INTAKE_MEASUREMENTS:
    add_rule(
        f"Missing {display_name} Intake Data",
        "data_quality", 60,
        (
            f"The {display_name.lower()} intake measurement is unavailable "
            "or incomplete. Missing data must not be treated as zero."
        ),
        [(f"intake.data_quality.{fact_key}_complete", "is_false", "true")],
        [("flag", f"{display_name} intake data is incomplete. Any recommendation depending on this measurement should be treated cautiously.")],
    )


# ============================================================
# 10. MEAL TRACKING AND DATA QUALITY RULES (6)
# ============================================================

MEAL_TRACKING_RULES = [
    (
        "No Meal Entries Recorded",
        "meal_tracking.has_entries",
        "is_false",
        "true",
        "No meal entries have been recorded for this date. Daily intake cannot be assessed.",
    ),
    (
        "Unclassified Meal Type",
        "meal_tracking.meal_types_valid",
        "is_false",
        "true",
        "One or more meal entries have an invalid or unclassified meal type.",
    ),
    (
        "Invalid Meal Quantity",
        "meal_tracking.quantities_valid",
        "is_false",
        "true",
        "One or more meal quantities are invalid. Review the recorded serving amounts.",
    ),
    (
        "Partial Daily Energy Total",
        "meal_tracking.energy_total_complete",
        "is_false",
        "true",
        "The daily energy total is incomplete. Calorie progress should not be interpreted as complete.",
    ),
    (
        "Unknown Logged Food",
        "meal_tracking.food_records_valid",
        "is_false",
        "true",
        "A logged food record could not be validated. Review the associated meal entry.",
    ),
    (
        "Duplicate Meal Entry Warning",
        "meal_tracking.duplicate_entries_detected",
        "is_true",
        "true",
        "Potential duplicate meal entries were detected. Review them before interpreting daily totals.",
    ),
]

for name, fact, operator, expected, message in MEAL_TRACKING_RULES:
    add_rule(
        name,
        "data_quality", 65,
        "This rule identifies a meal-tracking or daily-summary data-quality issue.",
        [(fact, operator, expected)],
        [("flag", message)],
    )


# ============================================================
# 11. FOOD GROUP DIVERSITY RULES (8)
# ============================================================

FOOD_GROUP_RULES = [
    (
        "No Whole Grain Intake Recorded",
        "intake.whole_grains_g",
        "Whole grains are among the preferred carbohydrate sources identified by WHO. Consider including suitable whole grains.",
    ),
    (
        "No Pulses Intake Recorded",
        "intake.pulses_g",
        "Pulses are a useful source of plant protein and fiber. Consider including lentils, chickpeas or beans.",
    ),
    (
        "No Fruit Intake Recorded",
        "intake.fruits_g",
        "Consider including suitable whole fruits as part of a varied dietary pattern.",
    ),
    (
        "No Vegetable Intake Recorded",
        "intake.vegetables_g",
        "Consider including a variety of vegetables in your meals.",
    ),
    (
        "No Nut Intake Recorded",
        "intake.nuts_g",
        "If suitable and not restricted by allergy, consider including an appropriate portion of nuts.",
    ),
    (
        "No Dairy Intake Recorded",
        "intake.dairy_g",
        "Review whether your dietary pattern includes suitable calcium-containing foods. Dairy is one possible source.",
    ),
    (
        "No Egg Intake Recorded",
        "intake.eggs_g",
        "Eggs are one possible source of protein. Consider suitable alternatives if eggs are not part of your diet.",
    ),
    (
        "No Vegetable Protein Intake Recorded",
        "intake.plant_protein_g",
        "Consider plant protein food sources such as lentils, chickpeas, mung beans and other suitable pulses.",
    ),
]

for name, fact, message in FOOD_GROUP_RULES:
    add_rule(
        name,
        "food_group", 55,
        (
            f"This qualitative food-group rule is based on WHO healthy-diet "
            f"principles. Source: {WHO_SOURCE}. It requires a valid recorded "
            "intake measurement."
        ),
        [
            (f"{fact}_available", "is_true", "true"),
            (fact, "equals", "0"),
        ],
        [("recommendation", message)],
    )


# ============================================================
# 12. DIETARY PREFERENCE AND ALLERGY RULES (9)
# ============================================================

DIETARY_PERSONALIZATION_RULES = [
    (
        "Vegetarian Preference Applied",
        "profile.dietary_type",
        "equals",
        "vegetarian",
        "Your food recommendations should respect your vegetarian dietary preference.",
    ),
    (
        "Non-Vegetarian Preference Applied",
        "profile.dietary_type",
        "equals",
        "non_vegetarian",
        "Your food recommendations should respect your selected non-vegetarian dietary preference.",
    ),
    (
        "Allergy Filter Applied",
        "food_filter.allergy_filter_applied",
        "is_true",
        "true",
        "Food recommendations have been filtered using the recorded allergy information.",
    ),
    (
        "Dietary Filter Applied",
        "food_filter.dietary_filter_applied",
        "is_true",
        "true",
        "Food recommendations have been filtered using the selected dietary preference.",
    ),
    (
        "No Eligible Food Recommendations",
        "food_filter.has_eligible_foods",
        "is_false",
        "true",
        "No eligible foods were found after applying the current dietary and allergy restrictions.",
    ),
    (
        "Dietary Preference Missing",
        "profile.dietary_preference_set",
        "is_false",
        "true",
        "A dietary preference has not been selected. Food recommendations may need further personalization.",
    ),
    (
        "Food Allergy Match Excluded",
        "food_filter.allergen_matches_excluded",
        "is_true",
        "true",
        "One or more foods matching recorded allergens were excluded from recommendations.",
    ),
    (
        "Food Halal Verification Applied",
        "food_filter.halal_verification_applied",
        "is_true",
        "true",
        "Food recommendations have been restricted to foods with the required halal verification.",
    ),
    (
        "No Verified Eligible Food Available",
        "food_filter.no_verified_halal_foods",
        "is_true",
        "true",
        "No suitable verified halal foods were available under the current filters. Do not assume an unverified food is halal.",
    ),
]

for name, fact, operator, expected, message in DIETARY_PERSONALIZATION_RULES:
    add_rule(
        name,
        "dietary_personalization", 75,
        "This rule supports dietary preference, allergy filtering and food eligibility.",
        [(fact, operator, expected)],
        [("recommendation", message)],
    )


# ============================================================
# 13. FOOD RECOMMENDATION AND ASSESSMENT RULES (9)
# ============================================================

RECOMMENDATION_RULES = [
    (
        "Weight Gain Assessment Ready",
        [
            ("profile.goal", "equals", "weight_gain"),
            ("nutrition.calorie_target_status", "equals", "calculated"),
            ("food_filter.has_eligible_foods", "is_true", "true"),
        ],
        "Your weight-gain assessment has a calculated calorie target and eligible foods. Review the recommendations for balanced meals.",
    ),
    (
        "Weight Maintenance Assessment Ready",
        [
            ("profile.goal", "equals", "maintenance"),
            ("nutrition.calorie_target_status", "equals", "calculated"),
            ("food_filter.has_eligible_foods", "is_true", "true"),
        ],
        "Your maintenance assessment has a calculated calorie target and eligible foods. Review the recommended food options.",
    ),
    (
        "Weight Loss Assessment Ready",
        [
            ("profile.goal", "equals", "weight_loss"),
            ("nutrition.calorie_target_status", "equals", "calculated"),
            ("food_filter.has_eligible_foods", "is_true", "true"),
        ],
        "Your weight-loss assessment has a calculated calorie target and eligible foods. Follow a gradual, sustainable approach.",
    ),
    (
        "Sports Nutrition Assessment Ready",
        [
            ("profile.goal", "equals", "sports_nutrition"),
            ("nutrition.calorie_target_status", "equals", "calculated"),
            ("food_filter.has_eligible_foods", "is_true", "true"),
        ],
        "Your sports-nutrition assessment has a calculated energy target and eligible foods. Review energy, hydration and balanced meal choices.",
    ),
    (
        "Weight Gain Recommendations Unavailable",
        [
            ("profile.goal", "equals", "weight_gain"),
            ("food_filter.has_eligible_foods", "is_false", "true"),
        ],
        "Suitable food recommendations are currently unavailable for your weight-gain goal. Review dietary restrictions and available food records.",
    ),
    (
        "Maintenance Recommendations Unavailable",
        [
            ("profile.goal", "equals", "maintenance"),
            ("food_filter.has_eligible_foods", "is_false", "true"),
        ],
        "Suitable food recommendations are currently unavailable for your maintenance goal. Review dietary restrictions and available food records.",
    ),
    (
        "Weight Loss Recommendations Unavailable",
        [
            ("profile.goal", "equals", "weight_loss"),
            ("food_filter.has_eligible_foods", "is_false", "true"),
        ],
        "Suitable food recommendations are currently unavailable for your weight-loss goal. Review dietary restrictions and available food records.",
    ),
    (
        "Sports Nutrition Recommendations Unavailable",
        [
            ("profile.goal", "equals", "sports_nutrition"),
            ("food_filter.has_eligible_foods", "is_false", "true"),
        ],
        "Suitable food recommendations are currently unavailable for your sports-nutrition goal. Review dietary restrictions and available food records.",
    ),
    (
        "Nutrition Assessment Data Complete",
        [
            ("assessment.profile_data_complete", "is_true", "true"),
            ("assessment.food_filter_complete", "is_true", "true"),
        ],
        "The required profile and food-filter information is available for this assessment.",
    ),
]

for name, conditions, message in RECOMMENDATION_RULES:
    add_rule(
        name,
        "personalized_nutrition", 70,
        "This rule evaluates the readiness and availability of personalized food recommendations.",
        conditions,
        [("recommendation", message)],
    )


# ============================================================
# CATALOGUE VALIDATION
# ============================================================

EXPECTED_RULE_COUNT = 119


def validate_rule_catalogue():
    """Validate rule count, names, conditions, operators and actions."""

    if len(RULES) != EXPECTED_RULE_COUNT:
        raise ValueError(
            f"Expected {EXPECTED_RULE_COUNT} rules, "
            f"but found {len(RULES)}."
        )

    names = [rule["name"] for rule in RULES]

    if len(names) != len(set(names)):
        raise ValueError("Duplicate rule names detected.")

    for rule in RULES:
        if not isinstance(rule["name"], str) or not rule["name"].strip():
            raise ValueError("A rule has an empty or invalid name.")

        if (
            not isinstance(rule["explanation"], str)
            or not rule["explanation"].strip()
        ):
            raise ValueError(f"Rule has no explanation: {rule['name']}")

        if not rule["conditions"]:
            raise ValueError(f"Rule has no conditions: {rule['name']}")

        if not rule["actions"]:
            raise ValueError(f"Rule has no actions: {rule['name']}")

        for condition in rule["conditions"]:
            if not isinstance(condition, (tuple, list)) or len(condition) != 3:
                raise ValueError(f"Invalid condition in rule: {rule['name']}")

            fact_name, operator, expected_value = condition

            if not isinstance(fact_name, str) or not fact_name.strip():
                raise ValueError(f"Invalid fact name in rule: {rule['name']}")

            if not isinstance(operator, str):
                raise ValueError(f"Invalid operator in rule: {rule['name']}")

            if operator.strip().lower() not in SUPPORTED_OPERATORS:
                raise ValueError(
                    f"Unsupported operator in {rule['name']}: {operator}"
                )

            if expected_value is None:
                raise ValueError(f"Missing expected value in rule: {rule['name']}")

            if operator.strip().lower() == "between":
                if not isinstance(expected_value, (list, tuple)):
                    raise ValueError(
                        f"The between operator requires two values in rule: {rule['name']}"
                    )

                if len(expected_value) != 2:
                    raise ValueError(
                        f"The between operator requires exactly two values in rule: {rule['name']}"
                    )

        for action in rule["actions"]:
            if not isinstance(action, (tuple, list)) or len(action) != 2:
                raise ValueError(f"Invalid action in rule: {rule['name']}")

            action_type, output_value = action

            if (
                not isinstance(action_type, str)
                or action_type.strip().lower() not in SUPPORTED_ACTIONS
            ):
                raise ValueError(
                    f"Unsupported action type in {rule['name']}: {action_type}"
                )

            if output_value is None:
                raise ValueError(f"Missing action output in rule: {rule['name']}")

    return True


# ============================================================
# DATABASE SEEDING
# ============================================================

def seed_rules():
    validate_rule_catalogue()

    database = DatabaseManager()
    connection = database.get_connection()

    inserted = 0
    updated = 0
    disabled = 0

    try:
        connection.execute("BEGIN")

        active_names = [rule["name"] for rule in RULES]
        placeholders = ",".join("?" for _ in active_names)

        cursor = connection.execute(
            f"""
            UPDATE rules
            SET enabled = 0
            WHERE name NOT IN ({placeholders})
            AND enabled = 1
            """,
            active_names,
        )

        disabled = cursor.rowcount

        for rule in RULES:
            existing = connection.execute(
                "SELECT rule_id FROM rules WHERE name = ?",
                (rule["name"],),
            ).fetchone()

            if existing:
                rule_id = existing["rule_id"]

                connection.execute(
                    """
                    UPDATE rules
                    SET category = ?,
                        priority = ?,
                        explanation = ?,
                        enabled = 1
                    WHERE rule_id = ?
                    """,
                    (
                        rule["category"],
                        rule["priority"],
                        rule["explanation"],
                        rule_id,
                    ),
                )

                updated += 1

            else:
                cursor = connection.execute(
                    """
                    INSERT INTO rules
                    (name, category, priority, explanation, enabled)
                    VALUES (?, ?, ?, ?, 1)
                    """,
                    (
                        rule["name"],
                        rule["category"],
                        rule["priority"],
                        rule["explanation"],
                    ),
                )

                rule_id = cursor.lastrowid
                inserted += 1

            connection.execute(
                "DELETE FROM rule_conditions WHERE rule_id = ?",
                (rule_id,),
            )

            connection.execute(
                "DELETE FROM rule_actions WHERE rule_id = ?",
                (rule_id,),
            )

            for fact_name, operator, expected_value in rule["conditions"]:
                connection.execute(
                    """
                    INSERT INTO rule_conditions
                    (rule_id, fact_name, operator, expected_value)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        rule_id,
                        fact_name,
                        operator,
                        str(expected_value),
                    ),
                )

            for action_type, output_value in rule["actions"]:
                connection.execute(
                    """
                    INSERT INTO rule_actions
                    (rule_id, action_type, output_value)
                    VALUES (?, ?, ?)
                    """,
                    (rule_id, action_type, output_value),
                )

        enabled_count = connection.execute(
            "SELECT COUNT(*) FROM rules WHERE enabled = 1"
        ).fetchone()[0]

        if enabled_count != EXPECTED_RULE_COUNT:
            raise RuntimeError(
                f"Expected exactly {EXPECTED_RULE_COUNT} enabled rules, "
                f"but database contains {enabled_count}."
            )

        connection.commit()

        print("\n========== RULE SEEDING SUMMARY ==========")
        print("Rules in catalogue:", len(RULES))
        print("New rules inserted:", inserted)
        print("Existing rules updated:", updated)
        print("Obsolete rules disabled:", disabled)
        print("Enabled rules in database:", enabled_count)
        print("Transaction: COMMITTED")
        print("==========================================")

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    print("Starting nutrition rule seeding...")
    seed_rules()
    print("Rule seeding completed!")
