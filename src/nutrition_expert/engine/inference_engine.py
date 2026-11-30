
import json
import math
from typing import Any

from src.nutrition_expert.database.db_manager import DatabaseManager


class InferenceEngine:
    """
    Database-driven forward-chaining inference engine.

    Responsibilities:
    1. Load enabled rules from SQLite.
    2. Evaluate rule conditions against known facts.
    3. Execute matching rule actions.
    4. Add inferred facts for further reasoning.
    5. Generate recommendations and explanations.
    """

    SUPPORTED_OPERATORS = {
        "exists", "is_set",
        "not_exists", "is_not_set",
        "is_true", "true",
        "is_false", "false",
        "=", "==", "equals", "equal",
        "!=", "not_equals",
        ">", "greater_than",
        ">=", "greater_equal",
        "<", "less_than",
        "<=", "less_equal",
        "contains", "not_contains",
        "in", "not_in",
        "between"
    }

    SUPPORTED_ACTIONS = {
        "recommendation",
        "add_fact",
        "infer_fact",
        "set_fact",
        "flag",
        "alert",
        "referral"
    }

    def __init__(self, database_manager=None):
        self.database = database_manager or DatabaseManager()

    @staticmethod
    def _parse_value(value: Any) -> Any:
        """Convert database text values into appropriate Python values."""

        if not isinstance(value, str):
            return value

        value = value.strip()

        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            pass

        try:
            return float(value)
        except (ValueError, TypeError):
            return value

    @staticmethod
    def _compare_values(actual, expected):
        """Normalize string values for comparison."""

        if isinstance(actual, str) and isinstance(expected, str):
            return actual.strip().lower(), expected.strip().lower()

        return actual, expected

    def _evaluate_condition(self, condition, facts):
        """Evaluate one rule condition."""

        fact_name = condition["fact_name"]
        operator = condition["operator"].strip().lower()

        if not fact_name:
            raise ValueError("Rule condition has an empty fact_name.")

        if operator not in self.SUPPORTED_OPERATORS:
            raise ValueError(f"Unsupported rule operator: {operator}")

        expected = self._parse_value(condition["expected_value"])

        if operator in ("exists", "is_set"):
            return fact_name in facts and facts[fact_name] is not None

        if operator in ("not_exists", "is_not_set"):
            return fact_name not in facts or facts[fact_name] is None

        if fact_name not in facts:
            return False

        actual = facts[fact_name]

        if operator in ("is_true", "true"):
            return actual is True

        if operator in ("is_false", "false"):
            return actual is False

        actual, expected = self._compare_values(actual, expected)

        try:
            if operator in ("=", "==", "equals", "equal"):
                return actual == expected

            if operator in ("!=", "not_equals"):
                return actual != expected

            if operator in (">", "greater_than"):
                return float(actual) > float(expected)

            if operator in (">=", "greater_equal"):
                return float(actual) >= float(expected)

            if operator in ("<", "less_than"):
                return float(actual) < float(expected)

            if operator in ("<=", "less_equal"):
                return float(actual) <= float(expected)

            if operator == "contains":
                return expected in actual

            if operator == "not_contains":
                return expected not in actual

            if operator == "in":
                return actual in expected

            if operator == "not_in":
                return actual not in expected

            if operator == "between":
                if not isinstance(expected, list) or len(expected) != 2:
                    return False

                return float(expected[0]) <= float(actual) <= float(expected[1])

        except (TypeError, ValueError):
            return False

        return False

    def _evaluate_rule(self, conditions, facts):
        """All conditions in a rule must be satisfied."""

        if not conditions:
            return False

        return all(
            self._evaluate_condition(condition, facts)
            for condition in conditions
        )

    @staticmethod
    def _parse_action_payload(output_value):
        """Parse structured action output stored as JSON."""

        try:
            return json.loads(output_value)
        except (json.JSONDecodeError, TypeError):
            return output_value

    def _execute_actions(self, rule, actions, facts, result):
        """Execute actions belonging to a matching rule."""

        inferred_something = False

        for action in actions:
            action_type = action["action_type"].strip().lower()
            output = action["output_value"]

            if action_type == "recommendation":
                result["recommendations"].append({
                    "rule_id": rule["rule_id"],
                    "rule_name": rule["name"],
                    "category": rule["category"],
                    "priority": rule["priority"],
                    "recommendation": output,
                    "explanation": rule["explanation"]
                })

            elif action_type in ("add_fact", "infer_fact", "set_fact"):
                payload = self._parse_action_payload(output)

                if not isinstance(payload, dict):
                    raise ValueError(
                        f"Rule {rule['rule_id']} requires JSON "
                        "for its inferred fact action."
                    )

                fact_name = payload.get("fact_name")

                if not isinstance(fact_name, str) or not fact_name.strip():
                    raise ValueError(
                        f"Rule {rule['rule_id']} has no valid fact_name."
                    )

                if "value" not in payload:
                    raise ValueError(
                        f"Rule {rule['rule_id']} has no inferred fact value."
                    )

                value = payload["value"]

                if action_type == "set_fact" or fact_name not in facts:
                    if facts.get(fact_name) != value:
                        facts[fact_name] = value
                        inferred_something = True

            elif action_type == "flag":
                result["flags"].append({
                    "rule_id": rule["rule_id"],
                    "flag": output,
                    "explanation": rule["explanation"]
                })

            elif action_type == "alert":
                result["alerts"].append({
                    "rule_id": rule["rule_id"],
                    "message": output,
                    "explanation": rule["explanation"]
                })

            elif action_type == "referral":
                result["referrals"].append({
                    "rule_id": rule["rule_id"],
                    "message": output,
                    "explanation": rule["explanation"]
                })

            else:
                result["unhandled_actions"].append({
                    "rule_id": rule["rule_id"],
                    "action_type": action_type,
                    "output_value": output
                })

        return inferred_something

    @staticmethod
    def _validate_max_iterations(max_iterations):
        if (
            isinstance(max_iterations, bool)
            or not isinstance(max_iterations, int)
            or max_iterations <= 0
        ):
            raise ValueError(
                "max_iterations must be a positive integer."
            )

    def _validate_rule(self, rule, conditions, actions):
        """Validate stored rule definitions before inference."""

        if not rule["name"]:
            raise ValueError(
                f"Rule {rule['rule_id']} has no name."
            )

        for condition in conditions:
            fact_name = condition["fact_name"]
            operator = condition["operator"]

            if not isinstance(fact_name, str) or not fact_name.strip():
                raise ValueError(
                    f"Rule {rule['rule_id']} has an invalid fact_name."
                )

            if not isinstance(operator, str):
                raise ValueError(
                    f"Rule {rule['rule_id']} has an invalid operator."
                )

            if operator.strip().lower() not in self.SUPPORTED_OPERATORS:
                raise ValueError(
                    f"Rule {rule['rule_id']} uses unsupported operator: "
                    f"{operator}"
                )

        for action in actions:
            action_type = action["action_type"]

            if not isinstance(action_type, str) or not action_type.strip():
                raise ValueError(
                    f"Rule {rule['rule_id']} has an invalid action_type."
                )

            if action_type.strip().lower() not in self.SUPPORTED_ACTIONS:
                continue

            if action_type.strip().lower() in (
                "add_fact", "infer_fact", "set_fact"
            ):
                payload = self._parse_action_payload(
                    action["output_value"]
                )

                if not isinstance(payload, dict):
                    raise ValueError(
                        f"Rule {rule['rule_id']} has an invalid "
                        "inferred fact payload."
                    )

                fact_name = payload.get("fact_name")

                if not isinstance(fact_name, str) or not fact_name.strip():
                    raise ValueError(
                        f"Rule {rule['rule_id']} has an invalid fact_name."
                    )

                if "value" not in payload:
                    raise ValueError(
                        f"Rule {rule['rule_id']} has no inferred fact value."
                    )

    def run(self, initial_facts, max_iterations=20):
        """
        Run forward chaining until no new facts are inferred.

        Returns recommendations, fired rules, inferred facts, alerts,
        flags, referrals, and execution metadata.
        """

        self._validate_max_iterations(max_iterations)

        if not isinstance(initial_facts, dict):
            raise TypeError("initial_facts must be a dictionary.")

        facts = dict(initial_facts)

        result = {
            "final_facts": facts,
            "recommendations": [],
            "fired_rules": [],
            "flags": [],
            "alerts": [],
            "referrals": [],
            "unhandled_actions": [],
            "iterations": 0,
            "converged": False,
            "iteration_limit_reached": False
        }

        connection = self.database.get_connection()

        try:
            rules = connection.execute("""
                SELECT *
                FROM rules
                WHERE enabled = 1
                ORDER BY priority DESC, rule_id ASC
            """).fetchall()

            rule_data = []

            for rule in rules:
                conditions = connection.execute("""
                    SELECT *
                    FROM rule_conditions
                    WHERE rule_id = ?
                    ORDER BY condition_id
                """, (rule["rule_id"],)).fetchall()

                actions = connection.execute("""
                    SELECT *
                    FROM rule_actions
                    WHERE rule_id = ?
                    ORDER BY action_id
                """, (rule["rule_id"],)).fetchall()

                self._validate_rule(rule, conditions, actions)

                rule_data.append({
                    "rule": rule,
                    "conditions": conditions,
                    "actions": actions
                })

        finally:
            connection.close()

        fired_rule_ids = set()

        for iteration in range(max_iterations):
            result["iterations"] = iteration + 1
            new_facts_added = False

            for item in rule_data:
                rule = item["rule"]
                rule_id = rule["rule_id"]

                if rule_id in fired_rule_ids:
                    continue

                if not item["actions"]:
                    continue

                if self._evaluate_rule(item["conditions"], facts):
                    fired_rule_ids.add(rule_id)

                    result["fired_rules"].append({
                        "rule_id": rule_id,
                        "name": rule["name"],
                        "category": rule["category"],
                        "priority": rule["priority"],
                        "explanation": rule["explanation"]
                    })

                    inferred = self._execute_actions(
                        rule,
                        item["actions"],
                        facts,
                        result
                    )

                    if inferred:
                        new_facts_added = True

            if not new_facts_added:
                result["converged"] = True
                break

        if not result["converged"]:
            result["iteration_limit_reached"] = True

        result["final_facts"] = facts

        return result
