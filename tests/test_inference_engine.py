
import unittest
import json
import tempfile
from pathlib import Path

from src.nutrition_expert.database.db_manager import DatabaseManager
from src.nutrition_expert.engine.inference_engine import InferenceEngine


class TestInferenceEngine(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.temp_directory = tempfile.TemporaryDirectory()
        database_path = Path(cls.temp_directory.name) / "inference_test.db"

        cls.database = DatabaseManager(database_path)
        cls.database.initialize_database()

    @classmethod
    def tearDownClass(cls):
        cls.temp_directory.cleanup()

    def setUp(self):
        self.connection = self.database.get_connection()
        self.test_rule_ids = []

    def tearDown(self):
        try:
            for rule_id in self.test_rule_ids:
                self.connection.execute(
                    "DELETE FROM rule_conditions WHERE rule_id = ?",
                    (rule_id,)
                )
                self.connection.execute(
                    "DELETE FROM rule_actions WHERE rule_id = ?",
                    (rule_id,)
                )
                self.connection.execute(
                    "DELETE FROM rules WHERE rule_id = ?",
                    (rule_id,)
                )

            self.connection.commit()

        finally:
            self.connection.close()

    def create_rule(
        self,
        name,
        conditions,
        actions,
        priority=50,
        enabled=1
    ):
        cursor = self.connection.execute("""
            INSERT INTO rules
            (name, category, priority, explanation, enabled)
            VALUES (?, ?, ?, ?, ?)
        """, (
            name,
            "test",
            priority,
            f"Test explanation for {name}.",
            enabled
        ))

        rule_id = cursor.lastrowid
        self.test_rule_ids.append(rule_id)

        for fact_name, operator, expected_value in conditions:
            self.connection.execute("""
                INSERT INTO rule_conditions
                (rule_id, fact_name, operator, expected_value)
                VALUES (?, ?, ?, ?)
            """, (
                rule_id,
                fact_name,
                operator,
                str(expected_value)
            ))

        for action_type, output_value in actions:
            self.connection.execute("""
                INSERT INTO rule_actions
                (rule_id, action_type, output_value)
                VALUES (?, ?, ?)
            """, (
                rule_id,
                action_type,
                output_value
            ))

        self.connection.commit()

        return rule_id

    def run_engine(self, facts, max_iterations=20):
        engine = InferenceEngine(self.database)
        return engine.run(facts, max_iterations)

    def test_forward_chaining(self):
        self.create_rule(
            "Test Weight Gain Rule",
            [("goal", "equals", "weight_gain")],
            [(
                "add_fact",
                json.dumps({
                    "fact_name": "nutrition.needs_calorie_surplus",
                    "value": True
                })
            )],
            priority=100
        )

        self.create_rule(
            "Test Calorie Surplus Recommendation",
            [(
                "nutrition.needs_calorie_surplus",
                "equals",
                "true"
            )],
            [(
                "recommendation",
                "Consider a modest calorie surplus."
            )],
            priority=90
        )

        result = self.run_engine({
            "age": 21,
            "sex": "male",
            "goal": "weight_gain"
        })

        self.assertEqual(len(result["fired_rules"]), 2)
        self.assertTrue(
            result["final_facts"]["nutrition.needs_calorie_surplus"]
        )
        self.assertEqual(len(result["recommendations"]), 1)

    def test_numeric_greater_than(self):
        self.create_rule(
            "High Sodium Test",
            [("sodium", ">", "2000")],
            [("flag", "High sodium detected.")]
        )

        result = self.run_engine({"sodium": 2500})
        self.assertEqual(len(result["flags"]), 1)

    def test_numeric_greater_equal(self):
        self.create_rule(
            "Sodium Boundary Test",
            [("sodium", ">=", "2000")],
            [("flag", "Sodium threshold reached.")]
        )

        result = self.run_engine({"sodium": 2000})
        self.assertEqual(len(result["flags"]), 1)

    def test_numeric_less_than(self):
        self.create_rule(
            "Low Fiber Test",
            [("fiber", "<", "25")],
            [("flag", "Low fiber detected.")]
        )

        result = self.run_engine({"fiber": 15})
        self.assertEqual(len(result["flags"]), 1)

    def test_numeric_less_equal(self):
        self.create_rule(
            "Fiber Boundary Test",
            [("fiber", "<=", "25")],
            [("flag", "Fiber threshold reached.")]
        )

        result = self.run_engine({"fiber": 25})
        self.assertEqual(len(result["flags"]), 1)

    def test_not_equals_operator(self):
        self.create_rule(
            "Not Vegetarian Test",
            [("diet", "!=", "vegetarian")],
            [("flag", "Non-vegetarian diet.")]
        )

        result = self.run_engine({"diet": "non_vegetarian"})
        self.assertEqual(len(result["flags"]), 1)

    def test_exists_operator(self):
        self.create_rule(
            "Fact Exists Test",
            [("age", "exists", "")],
            [("flag", "Age exists.")]
        )

        result = self.run_engine({"age": 21})
        self.assertEqual(len(result["flags"]), 1)

    def test_not_exists_operator(self):
        self.create_rule(
            "Fact Missing Test",
            [("weight", "not_exists", "")],
            [("flag", "Weight is missing.")]
        )

        result = self.run_engine({"age": 21})
        self.assertEqual(len(result["flags"]), 1)

    def test_is_true_operator(self):
        self.create_rule(
            "Boolean True Test",
            [("is_active", "is_true", "")],
            [("flag", "Active.")]
        )

        result = self.run_engine({"is_active": True})
        self.assertEqual(len(result["flags"]), 1)

    def test_is_false_operator(self):
        self.create_rule(
            "Boolean False Test",
            [("is_active", "is_false", "")],
            [("flag", "Inactive.")]
        )

        result = self.run_engine({"is_active": False})
        self.assertEqual(len(result["flags"]), 1)

    def test_missing_fact_does_not_match(self):
        self.create_rule(
            "Missing Fact Test",
            [("age", ">", "18")],
            [("flag", "Should not execute.")]
        )

        result = self.run_engine({})
        self.assertEqual(len(result["fired_rules"]), 0)

    def test_multiple_conditions_require_all(self):
        self.create_rule(
            "Multiple Conditions Test",
            [
                ("age", ">=", "18"),
                ("goal", "equals", "weight_gain")
            ],
            [("flag", "Both conditions matched.")]
        )

        result = self.run_engine({
            "age": 21,
            "goal": "maintenance"
        })

        self.assertEqual(len(result["fired_rules"]), 0)

    def test_multiple_conditions_all_match(self):
        self.create_rule(
            "All Conditions Match Test",
            [
                ("age", ">=", "18"),
                ("goal", "equals", "weight_gain")
            ],
            [("flag", "Both conditions matched.")]
        )

        result = self.run_engine({
            "age": 21,
            "goal": "weight_gain"
        })

        self.assertEqual(len(result["flags"]), 1)

    def test_between_operator(self):
        self.create_rule(
            "Between Operator Test",
            [("age", "between", "[18, 60]")],
            [("flag", "Age is within range.")]
        )

        result = self.run_engine({"age": 25})
        self.assertEqual(len(result["flags"]), 1)

    def test_contains_operator(self):
        self.create_rule(
            "Contains Operator Test",
            [("foods", "contains", "lentils")],
            [("flag", "Food found.")]
        )

        result = self.run_engine({
            "foods": ["rice", "lentils", "eggs"]
        })

        self.assertEqual(len(result["flags"]), 1)

    def test_in_operator(self):
        self.create_rule(
            "In Operator Test",
            [("goal", "in", '["weight_gain", "maintenance"]')],
            [("flag", "Valid goal.")]
        )

        result = self.run_engine({"goal": "weight_gain"})
        self.assertEqual(len(result["flags"]), 1)

    def test_rule_fires_only_once(self):
        self.create_rule(
            "Single Execution Test",
            [("goal", "equals", "maintenance")],
            [("recommendation", "Maintain your current intake.")]
        )

        result = self.run_engine({"goal": "maintenance"})

        self.assertEqual(len(result["fired_rules"]), 1)
        self.assertEqual(len(result["recommendations"]), 1)

    def test_disabled_rule_does_not_execute(self):
        self.create_rule(
            "Disabled Rule Test",
            [("goal", "equals", "weight_gain")],
            [("flag", "Should not execute.")],
            enabled=0
        )

        result = self.run_engine({"goal": "weight_gain"})
        self.assertEqual(len(result["fired_rules"]), 0)

    def test_alert_action(self):
        self.create_rule(
            "Alert Test",
            [("risk", "equals", "high")],
            [("alert", "Please seek professional advice.")]
        )

        result = self.run_engine({"risk": "high"})
        self.assertEqual(len(result["alerts"]), 1)

    def test_referral_action(self):
        self.create_rule(
            "Referral Test",
            [("risk", "equals", "critical")],
            [("referral", "Consult a qualified professional.")]
        )

        result = self.run_engine({"risk": "critical"})
        self.assertEqual(len(result["referrals"]), 1)

    def test_unknown_action_is_reported(self):
        self.create_rule(
            "Unknown Action Test",
            [("goal", "equals", "maintenance")],
            [("unknown_action", "Test payload.")]
        )

        result = self.run_engine({"goal": "maintenance"})
        self.assertEqual(len(result["unhandled_actions"]), 1)

    def test_empty_conditions_do_not_fire(self):
        self.create_rule(
            "Empty Conditions Test",
            [],
            [("flag", "Should not execute.")]
        )

        result = self.run_engine({"age": 21})
        self.assertEqual(len(result["fired_rules"]), 0)

    def test_empty_actions_do_not_fire(self):
        self.create_rule(
            "Empty Actions Test",
            [("age", ">=", "18")],
            [],
        )

        result = self.run_engine({"age": 21})
        self.assertEqual(len(result["fired_rules"]), 0)

    def test_recommendation_contains_explanation(self):
        self.create_rule(
            "Explanation Test",
            [("goal", "equals", "weight_gain")],
            [("recommendation", "Consider balanced meals.")]
        )

        result = self.run_engine({"goal": "weight_gain"})

        self.assertIn(
            "explanation",
            result["recommendations"][0]
        )

    def test_priority_order(self):
        low_rule = self.create_rule(
            "Low Priority Test",
            [("goal", "equals", "maintenance")],
            [("flag", "Low priority.")],
            priority=10
        )

        high_rule = self.create_rule(
            "High Priority Test",
            [("goal", "equals", "maintenance")],
            [("flag", "High priority.")],
            priority=100
        )

        result = self.run_engine({"goal": "maintenance"})

        self.assertEqual(
            result["fired_rules"][0]["rule_id"],
            high_rule
        )
        self.assertEqual(
            result["fired_rules"][1]["rule_id"],
            low_rule
        )

    def test_add_fact_does_not_overwrite_existing_fact(self):
        self.create_rule(
            "Add Fact Protection Test",
            [("goal", "equals", "weight_gain")],
            [(
                "add_fact",
                json.dumps({
                    "fact_name": "nutrition.target",
                    "value": 2500
                })
            )],
        )

        result = self.run_engine({
            "goal": "weight_gain",
            "nutrition.target": 2000
        })

        self.assertEqual(result["final_facts"]["nutrition.target"], 2000)

    def test_set_fact_overwrites_existing_fact(self):
        self.create_rule(
            "Set Fact Test",
            [("goal", "equals", "weight_gain")],
            [(
                "set_fact",
                json.dumps({
                    "fact_name": "nutrition.target",
                    "value": 2500
                })
            )],
        )

        result = self.run_engine({
            "goal": "weight_gain",
            "nutrition.target": 2000
        })

        self.assertEqual(result["final_facts"]["nutrition.target"], 2500)

    def test_invalid_max_iterations(self):
        engine = InferenceEngine(self.database)

        with self.assertRaises((ValueError, TypeError)):
            engine.run({}, max_iterations=0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
