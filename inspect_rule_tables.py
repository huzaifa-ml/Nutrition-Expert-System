import sqlite3

connection = sqlite3.connect("nutrition.db")
connection.row_factory = sqlite3.Row

query = """
SELECT
    r.rule_id,
    r.rule_name,
    r.priority,
    rc.fact_name,
    rc.operator,
    rc.expected_value,
    ra.action_type,
    ra.action_payload
FROM rules r
JOIN rule_conditions rc ON rc.rule_id = r.rule_id
JOIN rule_actions ra ON ra.rule_id = r.rule_id
WHERE r.is_enabled = 1
AND (
    rc.fact_name LIKE 'meal_tracking.%'
    OR rc.fact_name LIKE 'intake.%_available'
)
ORDER BY r.rule_id
"""

for row in connection.execute(query):
    print(dict(row))

connection.close()
